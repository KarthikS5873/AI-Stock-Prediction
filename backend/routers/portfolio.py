from typing import Literal
from uuid import UUID

import forecast
import pandas as pd
import providers
from auth import current
from db import Holding, Portfolio, Transaction, db, owned
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from routers.prediction import Symbol, usable
from routers.profile import preference

router = APIRouter(dependencies=[Depends(current)])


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


class Trade(Entry):
    side: Literal["buy", "sell"]


@router.post("/portfolios/{id}/trades/{symbol}", status_code=201)
def record_trade(
    id: UUID, symbol: Symbol, body: Trade, s=Depends(db), u=Depends(current)
):
    """Record an externally completed trade. No broker connection."""
    b = book(s, u, id)
    holding = s.query(Holding).filter_by(portfolio_id=b.id, symbol=symbol)
    n = body.quantity
    if body.side == "buy":
        total = Holding.quantity + n
        if not holding.first():
            s.add(Holding(portfolio_id=b.id, symbol=symbol, quantity=n, cost=body.cost))
        elif not holding.filter(total <= 100000000).update(
            {
                Holding.cost: (Holding.quantity * Holding.cost + n * body.cost) / total,
                Holding.quantity: total,
            },
            synchronize_session=False,
        ):
            raise HTTPException(422, "Holding exceeds quantity limit.")
    else:
        if not holding.filter(Holding.quantity >= n).update(
            {Holding.quantity: Holding.quantity - n}, synchronize_session=False
        ):
            raise HTTPException(422, "Insufficient shares.")
        holding.filter(Holding.quantity == 0).delete(synchronize_session=False)
    trade = Transaction(
        portfolio_id=b.id, symbol=symbol, action=body.side, quantity=n, cost=body.cost
    )
    s.add(trade)
    s.commit()
    return trade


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
    try:
        days = providers.calendar() if holdings else []
    except ValueError:
        days = []
    for h in holdings:
        feed = providers.prices(h.symbol)
        rows = feed.pop("data")
        basis += h.quantity * h.cost
        item = dict(symbol=h.symbol, cost=h.cost, quantity=h.quantity, **feed)
        if (
            usable(rows)
            and feed["status"] != "stale"
            and days
            and rows[-1]["date"] == days[-1]
        ):
            last = rows[-1]
            value = h.quantity * last["close"]
            item.update(date=last["date"], value=value, price=last["close"])
            item["profit"] = value - h.quantity * h.cost
            try:
                prediction = forecast.infer(
                    h.symbol, rows, h.symbol not in forecast.registry, calendar=days
                )
                item.update(
                    forecast=prediction["returns"]["Ensemble"],
                    horizon=prediction["horizon"],
                    model=prediction["model"],
                )
            except (KeyError, ValueError):
                pass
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
            covered = [r for r in positions if "forecast" in r]
            result["covered_weight"] = sum(r["weight"] for r in covered)
            if (
                len(covered) == len(positions)
                and len({r["horizon"] for r in covered}) == 1
            ):
                result["horizon"] = covered[0]["horizon"]
                result["forecast"] = sum(r["weight"] * r["forecast"] for r in covered)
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
