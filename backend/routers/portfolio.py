from fastapi import APIRouter, Depends, HTTPException

from auth import current
from db import db, owned

router = APIRouter(dependencies=[Depends(current)])
from uuid import UUID

import pandas as pd
from pydantic import BaseModel, Field

import providers
from db import Holding, Portfolio, Transaction
from routers.prediction import Symbol, usable
from routers.profile import preference


class Book(BaseModel):
    name: str = Field(min_length=1, max_length=60, pattern=r".*\S.*")


class Entry(BaseModel):
    quantity: int = Field(gt=0, le=100000000)
    cost: float = Field(gt=0, le=1e9, allow_inf_nan=False)


def book(s, u, id):
    b = owned(s, Portfolio, u).filter_by(id=str(id)).first()
    if not b:
        raise HTTPException(404, "Portfolio not found")
    return b


@router.post("/portfolios", status_code=201)
def create(body: Book, s=Depends(db), u=Depends(current)):
    b = Portfolio(investor_id=u.id, name=body.name.strip())
    s.add(b)
    s.commit()
    return b


@router.get("/portfolios")
def books(s=Depends(db), u=Depends(current)):
    return owned(s, Portfolio, u).all()


@router.put("/portfolios/{id}/{symbol}")
def update(id: UUID, symbol: Symbol, body: Entry, s=Depends(db), u=Depends(current)):
    b = book(s, u, id)
    row = s.query(Holding).filter_by(portfolio_id=b.id, symbol=symbol).first()
    action = "update" if row else "add"
    if not row:
        row = Holding(portfolio_id=b.id, symbol=symbol)
        s.add(row)
    row.quantity = body.quantity
    row.cost = body.cost
    s.add(
        Transaction(
            portfolio_id=b.id, symbol=symbol, action=action, **body.model_dump()
        )
    )
    s.commit()
    return row


@router.delete("/portfolios/{id}/{symbol}", status_code=204)
def remove(id: UUID, symbol: Symbol, s=Depends(db), u=Depends(current)):
    b = book(s, u, id)
    row = s.query(Holding).filter_by(portfolio_id=b.id, symbol=symbol).first()
    if not row:
        raise HTTPException(404, "Holding not found")
    s.add(
        Transaction(
            portfolio_id=b.id,
            symbol=symbol,
            action="remove",
            quantity=row.quantity,
            cost=row.cost,
        )
    )
    s.delete(row)
    s.commit()


@router.get("/portfolios/{id}")
def valuation(id: UUID, s=Depends(db), u=Depends(current)):
    b = book(s, u, id)
    p = preference(s, u)
    holdings = s.query(Holding).filter_by(portfolio_id=b.id).all()
    transactions = (
        s.query(Transaction)
        .filter_by(portfolio_id=b.id)
        .order_by(Transaction.created_at.desc())
        .limit(100)
        .all()
    )
    s.expunge_all()
    s.rollback()
    positions = []
    series = {}
    basis = 0
    for h in holdings:
        feed = providers.prices(h.symbol)
        rows = feed.pop("data")
        basis += h.quantity * h.cost
        item = dict(symbol=h.symbol, cost=h.cost, quantity=h.quantity, **feed)
        if usable(rows) and feed["status"] != "stale":
            last = rows[-1]
            value = h.quantity * last["close"]
            item.update(date=last["date"], value=value, price=last["close"])
            series[h.symbol] = {
                r["date"]: r["adjusted"] / last["adjusted"] * value for r in rows
            }
        elif rows:
            item["status"] = "stale"
        positions.append(item)
    result = dict(positions=positions, transactions=transactions, basis=basis)
    if positions and len(series) == len(positions):
        prices = pd.DataFrame(series).sort_index().dropna()
        if not prices.empty and len({r["date"] for r in positions}) == 1:
            total = prices.sum(axis=1)
            value = float(total.iloc[-1])
            for r in positions:
                r["weight"] = r["value"] / value
            result.update(
                value=value,
                gain=value / basis - 1,
                history=[
                    dict(date=d, value=float(v / total.iloc[0] - 1))
                    for d, v in total.items()
                ],
            )
            if len(total) > 60:
                vols = prices.pct_change().tail(60).std()
                vol = total.pct_change().tail(60).std()
                result["volatility"] = float(vol * 252**0.5)
                if p is not None:
                    result["above_profile"] = bool(vol > vols.quantile(p))
    return result
