import forecast
import providers
from auth import current
from db import Fund, Market, News, db
from fastapi import APIRouter, Depends
from sqlalchemy import func

router = APIRouter(dependencies=[Depends(current)])


@router.get("/monitoring")
def status(s=Depends(db)):
    return dict(
        direction={
            k: forecast.classifier[k]
            for k in ("selected", "version", "horizon", "test", "metrics", "previous")
        } if forecast.classifier else None,
        sources=providers.health,
        latest={
            t.__tablename__: s.query(func.max(t.fetched)).scalar()
            for t in [Market, Fund, News]
        },
        models=[
            {k: v for k, v in bundle["meta"].items() if k not in ("path", "by_stock")}
            for bundle in forecast.registry.values()
        ],
    )
