import os
import tempfile
from pathlib import Path

tmp = tempfile.TemporaryDirectory()
os.environ.update(
    DATABASE_URL="sqlite:///" + str(Path(tmp.name) / "test.db"),
    MODEL_DIR=tmp.name,
    SUPABASE_URL="",
)
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

import forecast
import providers
from db import Response, Session, engine, now
from main import app
from routers.profile import score


def teardown_module():
    engine.dispose()
    tmp.cleanup()


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def register(c, email):
    result = c.post(
        "/api/v1/auth/register", json=dict(email=email, password="test-only-password")
    )
    assert result.status_code == 201, result.text
    return {"Authorization": "Bearer " + result.json()["token"]}


def mock_prices(symbol):
    # Deterministic fixtures used only for tests
    rows = []
    for i, day in enumerate(pd.date_range(end=now().date(), periods=245)):
        p = 100 + i * 0.1 + np.sin(i + (symbol == "B"))
        rows.append(
            dict(
                date=str(day.date()),
                adjusted=p,
                close=p,
                high=p + 1,
                low=p - 1,
                volume=i + 10,
            )
        )
    return dict(
        data=rows, source="test fixture", status="retrieved", fetched=str(now())
    )


def test_risk():
    assert [score([i] * 5)[1] for i in range(5)] == [
        "Conservative",
        "Moderate",
        "Balanced",
        "Growth",
        "Aggressive",
    ]


def test_workflow(client, monkeypatch):
    c = client
    monkeypatch.setattr(providers, "prices", mock_prices)
    api = "/api/v1"
    assert c.get(api + "/profile").status_code == 401
    a, b = [register(c, n + "@example.com") for n in ["alpha", "beta"]]
    assert (
        c.post(api + "/profile/risk", headers=a, json={"answers": [8]}).status_code
        == 422
    )
    for value in [2, 4]:
        res = c.post(api + "/profile/risk", headers=a, json={"answers": [value] * 5})
        assert res.status_code == 201 and res.json()["score"] == 25 * value
    with Session() as s:
        assert s.query(Response).count() == 2
    assert c.get(api + "/profile", headers=b).json()["risk"] is None
    book = c.post(api + "/portfolios", headers=a, json={"name": "Retirement"}).json()
    path = api + "/portfolios/" + book["id"]
    for n in [1, 2]:
        assert (
            c.put(path + "/A", headers=a, json=dict(quantity=n, cost=100)).status_code
            == 200
        )
    data = c.get(path, headers=a).json()
    assert data["basis"] == 200 and data["value"] == pytest.approx(
        2 * mock_prices("A")["data"][-1]["close"]
    )
    assert len(data["transactions"]) == 2
    assert c.get(path, headers=b).status_code == 404
    assert c.delete(path + "/A", headers=b).status_code == 404
    assert c.delete(path + "/A", headers=a).status_code == 204
    assert c.post(api + "/auth/logout", headers=a).status_code == 204
    assert c.get(api + "/profile", headers=a).status_code == 401


def test_provider_mock(monkeypatch):
    class Fake:
        content = b"123456;id;id;Example;12.25;01-Jan-2025\n123456;id;id;Example;13;02-Jan-2025\ninvalid\n234567;id;id;Second;Direct;Growth;42;02-Jan-2025"

    monkeypatch.setattr(providers, "get", lambda url: Fake())
    assert providers.amfi()["data"] == [
        dict(code="123456", name="Example", nav=13, date="2025-01-02"),
        dict(code="234567", name="Second · Direct · Growth", nav=42, date="2025-01-02"),
    ]
    assert providers.amfi()["status"] == "cached"


def test_no_leakage():
    rows = mock_prices("A")["data"]
    tr, va, te = forecast.split(
        [v for v in forecast.samples("A", rows, 5) if pd.notna(v[1])]
    )
    assert tr[-1][1] < va[0][0] and va[-1][1] < te[0][0]


def test_pool(client, monkeypatch):
    data = {k: mock_prices(k)["data"] for k in "AB"}
    meta = forecast.train(
        "POOLED", data, 5, {k: [("2000", "2099")] for k in data}, quick=True
    )
    assert sum(meta["weights"].values()) == pytest.approx(1)
    assert "Individual RF" in meta["by_stock"]["A"]
    forecast.load()
    monkeypatch.setattr(providers, "prices", mock_prices)
    a = register(client, "gamma@example.com")
    r = client.post(
        "/api/v1/predictions",
        headers=a,
        json=dict(symbol="A", pooled=True, explain="Random Forest"),
    )
    assert r.status_code == 200, r.text
    assert r.json()["shap"] and r.json()["lime"] and "Ensemble" in r.json()["returns"]
    assert len(client.get("/api/v1/predictions", headers=a).json()) == 1


def test_individual():
    pytest.importorskip("torch")
    rows = mock_prices("A")["data"]
    forecast.train("A", {"A": rows}, quick=True)
    forecast.load()
    r = forecast.infer("A", rows, explain="LSTM")
    assert len(r["returns"]) == 4 and r["ablation"]
