from typing import Annotated, Literal

import direction
import forecast
import providers
from auth import current, limit
from db import Market, Prediction, db, owned
from fastapi import APIRouter, Depends, HTTPException, Query
from providers import usable
from pydantic import BaseModel, Field

router = APIRouter(dependencies=[Depends(current)])


Symbol = Annotated[str, Field(pattern="^[A-Z0-9&-]{1,25}$")]


class RequestBody(BaseModel):
    symbol: Symbol
    pooled: bool = False
    explain: Literal["Random Forest", "LightGBM", "XGBoost", "LSTM"] | None = None


@router.get("/predictions/coverage")
def coverage():
    return {
        "individual": sorted(k for k in forecast.registry if k != "POOLED"),
        "pooled": sorted(
            forecast.registry.get("POOLED", {}).get("meta", {}).get("eligible", [])
        ),
    }


def benchmark():
    try:
        return providers.benchmark_rows()
    except ValueError:
        raise HTTPException(503, "Recent index sessions unavailable.")


def run(body, market):
    if (
        body.symbol == "POOLED"
        or ("POOLED" if body.pooled else body.symbol) not in forecast.registry
    ):
        raise HTTPException(409, "No trained model loaded for this selection.")
    feed = providers.prices(body.symbol)
    if not usable(feed["data"]) or feed["status"] == "stale":
        raise HTTPException(503, "Recent price history unavailable.")
    try:
        days = [r["date"] for r in market]
        result = forecast.infer(
            body.symbol, feed["data"], body.pooled, body.explain, days
        )
        result["direction"] = direction.predict(
            forecast.classifier, body.symbol, feed["data"], market, result["horizon"]
        )
        return result
    except KeyError:
        raise HTTPException(409, "Symbol or model unavailable in this bundle.")
    except ValueError:
        raise HTTPException(422, "Incomplete trading sessions or incompatible model.")


@router.post("/predictions", dependencies=[Depends(limit)])
def predict(body: RequestBody, s=Depends(db), u=Depends(current)):
    result = run(body, benchmark())
    s.add(Prediction(investor_id=u.id, symbol=body.symbol, result=result))
    s.commit()
    return result


class Batch(BaseModel):
    symbols: list[Symbol] = Field(min_length=1, max_length=10)
    pooled: bool = False


@router.post("/predictions/batch", dependencies=[Depends(limit)])
def compare(body: Batch, s=Depends(db), u=Depends(current)):
    market = benchmark()
    results, errors = [], {}
    for symbol in dict.fromkeys(body.symbols):
        try:
            results.append(run(RequestBody(symbol=symbol, pooled=body.pooled), market))
        except HTTPException as exc:
            errors[symbol] = exc.detail
    for result in results:
        s.add(Prediction(investor_id=u.id, symbol=result["symbol"], result=result))
    s.commit()
    return dict(results=results, errors=errors)


def realized(result, prices, calendar):
    day = result["date"]
    if day not in calendar:
        return None
    i = calendar.index(day) + result["horizon"]
    if i >= len(calendar) or day not in prices or calendar[i] not in prices:
        return None
    return dict(date=calendar[i], value=prices[calendar[i]] / prices[day] - 1)


@router.get("/predictions")
def history(
    offset: int = Query(0, ge=0),
    limit: int = Query(30, ge=1, le=100),
    s=Depends(db),
    u=Depends(current),
):
    logs = owned(s, Prediction, u).offset(offset).limit(limit).all()
    keys = {"price:" + r.symbol for r in logs} | {"price:^NSEI"}
    observed = {
        m.key: {r["date"]: r["adjusted"] for r in m.payload}
        for m in s.query(Market).filter(Market.key.in_(keys))
    }
    days = sorted(observed.get("price:^NSEI", {}))
    return [
        dict(
            id=r.id,
            symbol=r.symbol,
            created_at=r.created_at,
            result=r.result,
            actual=realized(r.result, observed.get("price:" + r.symbol, {}), days),
        )
        for r in logs
    ]
