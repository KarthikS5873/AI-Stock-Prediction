from fastapi import APIRouter, Depends, Query

from auth import current
from db import db, now, owned

router = APIRouter(dependencies=[Depends(current)])
from datetime import timezone

import forecast
import providers as feeds
from db import Market, Watch
from routers.prediction import Symbol, usable
from routers.profile import preference, rank


@router.get("/index")
def index():
    return feeds.prices("^NSEI")


@router.get("/news")
def news(symbol: Symbol = "NIFTY"):
    return feeds.news(symbol)


@router.get("/stocks/{symbol}")
def detail(symbol: Symbol):
    feed = feeds.prices(symbol)
    if feed["data"]:
        feed["indicators"] = feeds.summary(feed["data"])
    return feed


@router.get("/stocks/{symbol}/fundamentals")
def ratios(symbol: Symbol):
    return feeds.fundamentals(symbol)


@router.get("/watchlist")
def watch(s=Depends(db), u=Depends(current)):
    return [w.symbol for w in owned(s, Watch, u)]


@router.post("/watchlist/{symbol}")
def toggle(symbol: Symbol, s=Depends(db), u=Depends(current)):
    row = owned(s, Watch, u).filter_by(symbol=symbol).first()
    if row:
        s.delete(row)
    else:
        s.add(Watch(symbol=symbol, investor_id=u.id))
    s.commit()
    return watch(s, u)


@router.get("/screener")
def screen(
    q: str = "",
    positive: bool = False,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    s=Depends(db),
    u=Depends(current),
):
    p = preference(s, u)
    s.rollback()
    feed = feeds.constituents()
    data = feed["data"] or []
    cache = {
        r.key: r
        for r in s.query(Market).filter(
            Market.key.in_(["price:" + i["symbol"] for i in data])
        )
    }
    for item in data:
        symbol = item["symbol"]
        record = cache.get("price:" + symbol)
        if not record:
            continue
        rows = record.payload
        item.update(feeds.summary(rows))
        item["fetched"] = record.fetched.replace(tzinfo=timezone.utc)
        if (now() - item["fetched"]).total_seconds() > 86400 or not usable(rows):
            item["stale"] = True
            item["volatility"] = None
            continue
        if "POOLED" in forecast.registry:
            try:
                result = forecast.infer(symbol, rows, True)
                item.update(
                    forecast=result["returns"]["Ensemble"],
                    horizon=result["horizon"],
                    version=result["version"],
                )
            except (KeyError, ValueError):
                pass
    feed["data"] = [
        r
        for r in rank(data, p)
        if q.lower() in (r["name"] + r["symbol"]).lower()
        and (not positive or r.get("forecast", 0) > 0)
    ][offset : offset + limit]
    return feed
