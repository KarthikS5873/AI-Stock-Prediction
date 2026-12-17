from fastapi import APIRouter, Depends

from auth import current
from db import db

router = APIRouter(dependencies=[Depends(current)])
from sqlalchemy import func

import forecast
import providers
from db import Fund, Market, News


@router.get("/monitoring")
def status(s=Depends(db)):
    return dict(
        sources=providers.health,
        latest={
            t.__tablename__: s.query(func.max(t.fetched)).scalar()
            for t in [Market, Fund, News]
        },
        models=[v["meta"] for v in forecast.registry.values()],
    )
