import os
import tempfile
from pathlib import Path

tmp = tempfile.TemporaryDirectory()
os.environ.update(
    DATABASE_URL="sqlite:///" + str(Path(tmp.name) / "test.db"),
    MODEL_DIR=tmp.name,
    SUPABASE_URL="",
    FOLIO_REFRESH="0",
    FOLIO_SUPABASE="0",
)
import forecast
import numpy as np
import pandas as pd
import providers
import pytest
from db import Response, Session, engine, now
from fastapi.testclient import TestClient
from main import app
from routers.profile import score


def setup_module():
    from db import Base

    Base.metadata.create_all(engine)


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
    for i, day in enumerate(
        pd.date_range(end=now().date() - pd.Timedelta(days=1), periods=245)
    ):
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


def test_missing_session():
    rows = mock_prices("A")["data"]
    calendar = [r["date"] for r in rows]
    broken = rows[:120] + rows[121:]
    samples = list(forecast.samples("A", broken, 5, calendar=calendar))
    assert samples and all(
        end < calendar[120] or day >= calendar[150] for day, end, *_ in samples
    )
    with pytest.raises(ValueError):
        forecast.recent(broken[:-1], calendar)


def test_constituent_fallback(monkeypatch):
    from types import SimpleNamespace

    csv = "Company Name,Industry,Symbol,Series\n" + "".join(
        f"Company {i},Tech,S{i},EQ\n" for i in range(50)
    )
    options = iter(["<html>blocked</html>", csv])
    monkeypatch.setattr(
        providers, "get", lambda url: SimpleNamespace(text=next(options))
    )
    assert len(providers.constituents()["data"]) == 50


def test_pool(client, monkeypatch):
    data = {k: mock_prices(k)["data"] for k in "AB"}
    meta = forecast.train(
        "POOLED", data, 5, {k: [("2000", "2099")] for k in data}, quick=True
    )
    assert sum(meta["weights"].values()) == pytest.approx(1)
    assert "Individual RF" in meta["by_stock"]["A"]
    assert meta["scale"] in (0.1, 0.25, 0.5, 1.0)
    assert meta["mean_test_width"] == pytest.approx(2 * meta["radius"])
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


def test_regularized_scale():
    # Overlapping targets provide less independent evidence than one-day targets.
    raw = np.array([0.02, -0.02, 0.01, -0.01] * 20)
    targets = raw * 0.6
    short = forecast.fit_scale(raw, targets, 1, 4)
    long = forecast.fit_scale(raw, targets, 5, 4)
    assert 0.1 < long < short < 0.6
    assert 0 < forecast.fit_scale(raw, -targets, 5, 4) < 0.1
    assert forecast.fit_scale(np.zeros_like(raw), targets, 5, 4) == 0.1


def test_forecast_interval_uses_origin_volatility():
    meta = {"volatility_floor": 0.01, "normalized_radius": 3.0}
    assert forecast.interval_radius(meta, 0.005) == pytest.approx(0.03)
    assert forecast.interval_radius(meta, 0.025) == pytest.approx(0.075)
    assert forecast.interval_radius({"radius": 0.04}, 0.025) == 0.04


def test_individual():
    pytest.importorskip("torch")
    rows = mock_prices("A")["data"]
    forecast.train("A", {"A": rows}, quick=True)
    forecast.load()
    r = forecast.infer("A", rows, explain="LSTM")
    assert len(r["returns"]) == 5 and r["ablation"]
    assert r["interval"][0] <= r["returns"]["Ensemble"] <= r["interval"][1]
    meta = forecast.registry["A"]["meta"]
    from db import Model

    forecast.load()
    with Session() as session:
        record = session.query(Model).filter_by(key=Path(meta["path"]).name).one()
        assert "path" not in record.payload
    assert len(meta["folds"]) == 2
    for fold in meta["folds"]:
        assert fold["fit_end"] < fold["start"] < fold["end"] < meta["calibration"][0]
    assert meta["calibration"][1] < meta["test"][0]
    vol = forecast.features(rows, 5).volatility_20.iloc[-1]
    assert np.diff(r["interval"])[0] == pytest.approx(2 * forecast.interval_radius(meta, vol))
    # Altering only the held-out prices cannot change any learned parameters.
    changed = [
        dict(row, adjusted=row["adjusted"] * 1.3)
        if row["date"] >= meta["test"][0] else row for row in rows
    ]
    second = forecast.train("A", {"A": changed}, quick=True)
    assert meta["choices"] == second["choices"]
    assert meta["volatility_floor"] == second["volatility_floor"]
    # Parallel tree prediction can sum identical terms in a different order.
    for field in ("scale", "normalized_radius", "weights"):
        assert meta[field] == pytest.approx(second[field], rel=1e-12, abs=1e-14)


def test_trades_and_batch(client, monkeypatch):
    monkeypatch.setattr(providers, "prices", mock_prices)
    owner = register(client, "records@example.com")
    other = register(client, "outsider@example.com")
    url = "/api/v1/portfolios"
    book = client.post(url, headers=owner, json={"name": "Stocks"}).json()
    path = url + "/" + book["id"]

    def trade(symbol, side, n, cost, headers=owner):
        return client.post(
            path + "/trades/" + symbol,
            headers=headers,
            json=dict(side=side, quantity=n, cost=cost),
        )

    assert trade("A", "buy", 1, 30, other).status_code == 404
    assert trade("A", "buy", 2, 100).status_code == 201
    assert trade("A", "buy", 2, 150).status_code == 201
    assert trade("A", "sell", 5, 120).status_code == 422
    assert trade("A", "sell", 1, 120).status_code == 201
    assert trade("B", "buy", 1, 80).status_code == 201

    def fake(symbol, rows, pooled=False, explain=None, calendar=None):
        if symbol not in forecast.registry:
            raise KeyError(symbol)
        return dict(
            symbol=symbol,
            date=rows[-1]["date"],
            horizon=5,
            model=symbol,
            returns={"Ensemble": 0.01 if symbol == "A" else -0.02},
        )

    monkeypatch.setattr(forecast, "infer", fake)
    monkeypatch.setattr(forecast, "registry", {"A": {}})
    partial = client.get(path, headers=owner).json()
    assert "forecast" not in partial and 0 < partial["covered_weight"] < 1
    forecast.registry["B"] = {}
    full = client.get(path, headers=owner).json()
    assert full["basis"] == 455 and len(full["transactions"]) == 4
    assert full["forecast"] == pytest.approx(
        sum(r["forecast"] * r["weight"] for r in full["positions"])
    )
    assert trade("A", "sell", 3, 90).status_code == 201
    assert client.get(path, headers=owner).json()["basis"] == 80
    endpoint = "/api/v1/predictions"
    batch = client.post(
        endpoint + "/batch", headers=owner, json={"symbols": ["A", "B", "A", "MISSING"]}
    ).json()
    assert len(batch["results"]) == 2 and "MISSING" in batch["errors"]
    assert len(client.get(endpoint, headers=owner).json()) == 2
    assert not client.get(endpoint, headers=other).json()


def test_observed_outcomes():
    from routers.prediction import realized

    result = dict(date="a", horizon=2)
    assert realized(result, {"a": 10, "b": 12}, ["a", "b"]) is None
    assert realized(result, {"a": 10, "c": 12}, ["a", "b", "c"])[
        "value"
    ] == pytest.approx(0.2)


def test_official_terminal_anchor(monkeypatch):
    from datetime import date

    monkeypatch.setattr(
        providers,
        "daily_equities",
        lambda day: {
            "A": dict(
                PREV_CLOSE=100,
                OPEN_PRICE=101,
                HIGH_PRICE=103,
                LOW_PRICE=99,
                CLOSE_PRICE=102,
                TTL_TRD_QNTY=12,
            )
        },
    )
    yesterday = dict(close=100, adjusted=100)
    assert providers.official_close("A", date.today(), yesterday)["adjusted"] == 102
    yesterday["adjusted"] = 95
    assert providers.official_close("A", date.today(), yesterday) is None


def test_close_cutoff_and_calendar(monkeypatch):
    from datetime import date, datetime, timezone

    instant = datetime(2026, 12, 22, 10, 29, tzinfo=timezone.utc)
    monkeypatch.setattr(providers, "now", lambda: instant)
    assert not providers.completed(date(2026, 12, 22))
    assert providers.completed(date(2026, 12, 21))
    instant = instant.replace(minute=30)
    assert providers.completed(date(2026, 12, 22))
    monkeypatch.setattr(
        providers,
        "prices",
        lambda _: dict(
            status="cached", data=[dict(date="2026-12-01"), dict(date="2026-12-22")]
        ),
    )
    with pytest.raises(ValueError):
        providers.calendar()


def test_price_cache_does_not_regress(monkeypatch):
    from db import Market

    key = "price:TEST"
    monkeypatch.setattr(providers.time, "sleep", lambda _: None)
    original = mock_prices("A")["data"]
    providers.cached(Market, key, "fixture", 0, lambda: original)
    feed = providers.cached(Market, key, "fixture", 0, lambda: original[:-1])
    assert feed["status"] == "stale" and feed["data"] == original


def test_hosted_token_verification(monkeypatch):
    import auth
    import jwt
    import uuid
    from cryptography.hazmat.primitives.asymmetric import ec
    from fastapi import HTTPException
    from types import SimpleNamespace

    private = ec.generate_private_key(ec.SECP256R1())
    issuer = "https://project.supabase.co/auth/v1"
    claims = dict(
        iss=issuer,
        aud="authenticated",
        role="authenticated",
        email="test@example.com",
        sub=str(uuid.uuid4()),
        exp=int(now().timestamp()) + 300,
    )
    monkeypatch.setattr(auth, "supabase", issuer[:-8])
    keys = SimpleNamespace(
        get_signing_key_from_jwt=lambda _: SimpleNamespace(key=private.public_key())
    )

    def verify(**overrides):
        token = jwt.encode(
            {**claims, **overrides}, private, algorithm="ES256", headers={"kid": "test"}
        )
        return auth.verified_user(token, keys)

    assert verify()["id"] == claims["sub"]
    for bad in [
        dict(iss="https://other.invalid"),
        dict(aud="other"),
        dict(role="anon"),
        dict(exp=1),
        dict(sub="invalid"),
    ]:
        with pytest.raises(HTTPException) as failure:
            verify(**bad)
        assert failure.value.status_code == 401


def test_supabase_pooler_tls(monkeypatch):
    import db
    import ssl

    monkeypatch.setenv("FOLIO_SUPABASE", "1")
    monkeypatch.setattr(
        db, "dotenv_values", lambda *a, **kw: dict(
            SUPABASE_URL="https://project.supabase.co",
            SUPABASE_PUBLISHABLE_KEY="test",
            SUPABASE_JWKS_URL="https://project.supabase.co/auth/v1/.well-known/jwks.json",
            SUPABASE_DB_PASSWORD="test",
            SUPABASE_DB_USER="postgres.project",
            SUPABASE_DB_HOST="pooler.supabase.com",
        )
    )
    for key in ("SUPABASE_URL", "SUPABASE_PUBLISHABLE_KEY", "SUPABASE_JWKS_URL"):
        monkeypatch.setenv(key, "")
    options = db.database_url().query
    assert options["sslmode"] == "verify-full"
    certificate = Path(options["sslrootcert"])
    assert certificate.is_absolute()
    roots = ssl.create_default_context(cafile=str(certificate)).get_ca_certs()
    assert any(
        ("commonName", "Supabase Root 2021 CA") in attr
        for root in roots for attr in root["subject"]
    )
