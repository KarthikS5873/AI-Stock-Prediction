from fastapi import APIRouter, Depends

from auth import current
from db import db, owned

router = APIRouter(dependencies=[Depends(current)])
import os
from typing import Annotated

from pydantic import BaseModel, Field

from db import Response, Risk

categories = ["Conservative", "Moderate", "Balanced", "Growth", "Aggressive"]
cuts = list(map(int, os.getenv("RISK_CUTS", "20,40,60,80").split(",")))
if len(set(cuts)) != 4 or sorted(cuts) != cuts or not 0 < cuts[0] < cuts[-1] <= 100:
    raise ValueError("Invalid RISK_CUTS")


def score(answers):
    points = sum(answers) * 5
    return points, categories[sum(points >= c for c in cuts)]


def preference(s, u):
    profile = owned(s, Risk, u).first()
    return categories.index(profile.category) / 4 if profile else None


def rank(rows, p):
    valid = sorted(
        [
            r
            for r in rows
            if r.get("volatility") is not None and r.get("status") != "stale"
        ],
        key=lambda r: r["volatility"],
    )
    for i, r in enumerate(valid):
        r["volatility_rank"] = i + 1
        if p is not None and len(valid) > 1:
            r["distance"] = abs(i / (len(valid) - 1) - p)
    return sorted(rows, key=lambda r: r.get("distance", 2))


class Answers(BaseModel):
    answers: list[Annotated[int, Field(strict=True, ge=0, le=4)]] = Field(
        min_length=5, max_length=5
    )


class Name(BaseModel):
    name: str = Field(min_length=1, max_length=80, pattern=r".*\S.*")


@router.get("/profile")
def profile(u=Depends(current), s=Depends(db)):
    return dict(name=u.name, email=u.email, risk=owned(s, Risk, u).first(), cuts=cuts)


@router.patch("/profile")
def rename(body: Name, u=Depends(current), s=Depends(db)):
    u.name = body.name.strip()
    s.commit()
    return profile(u, s)


@router.post("/profile/risk", status_code=201)
def assess(body: Answers, u=Depends(current), s=Depends(db)):
    points, category = score(body.answers)
    record = Risk(investor_id=u.id, score=points, category=category)
    s.add(record)
    s.flush()
    s.add(Response(investor_id=u.id, risk_id=record.id, answers=body.answers))
    s.commit()
    return record


@router.get("/profile/history")
def history(u=Depends(current), s=Depends(db)):
    return owned(s, Risk, u).limit(100).all()
