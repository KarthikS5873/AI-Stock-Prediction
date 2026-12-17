from fastapi import APIRouter, Depends, Query

from auth import current
from db import db

router = APIRouter(dependencies=[Depends(current)])
import providers
from routers.profile import preference, rank


@router.get("/funds")
def funds(
    q: str = "", limit: int = Query(30, ge=1, le=100), offset: int = Query(0, ge=0)
):
    feed = providers.amfi()
    feed["data"] = [
        r
        for r in feed["data"] or []
        if q.lower() in r["name"].lower() or q == r["code"]
    ][offset : offset + limit]
    return feed


@router.get("/funds/compare")
def compare(
    codes: str = Query(pattern=r"^\d{1,10}(,\d{1,10}){0,3}$"),
    s=Depends(db),
    u=Depends(current),
):
    p = preference(s, u)
    rows = []
    for code in dict.fromkeys(codes.split(",")):
        feed = providers.fund(code)
        row = feed.pop("data") or {"code": code}
        rows.append({**row, **feed})
    return rank(rows, p)
