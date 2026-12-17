from fastapi import APIRouter, Depends, HTTPException, Query

from auth import current
from db import db, now, owned

router = APIRouter(dependencies=[Depends(current)])
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, Field

import forecast
import providers
from auth import limit
from db import Prediction

Symbol = Annotated[str, Field(pattern="^[A-Z0-9&-]{1,25}$")]


class RequestBody(BaseModel):
    symbol: Symbol
    pooled: bool = False
    explain: Literal["Random Forest", "LightGBM", "XGBoost", "LSTM"] | None = None


def usable(rows):
    return rows and 0 <= (now().date() - date.fromisoformat(rows[-1]["date"])).days <= 5


@router.post("/predictions", dependencies=[Depends(limit)])
def predict(body: RequestBody, s=Depends(db), u=Depends(current)):
    if ("POOLED" if body.pooled else body.symbol) not in forecast.registry:
        raise HTTPException(409, "No trained model loaded for this selection.")
    feed = providers.prices(body.symbol)
    if not usable(feed["data"]) or feed["status"] == "stale":
        raise HTTPException(503, "Recent price history unavailable.")
    try:
        result = forecast.infer(body.symbol, feed["data"], body.pooled, body.explain)
    except KeyError:
        raise HTTPException(409, "Symbol or model unavailable in this bundle.")
    except ValueError:
        raise HTTPException(422, "Insufficient observations or incompatible model.")
    s.add(Prediction(investor_id=u.id, symbol=body.symbol, result=result))
    s.commit()
    return result


@router.get("/predictions")
def history(
    offset: int = Query(0, ge=0),
    limit: int = Query(30, ge=1, le=100),
    s=Depends(db),
    u=Depends(current),
):
    return owned(s, Prediction, u).offset(offset).limit(limit).all()
