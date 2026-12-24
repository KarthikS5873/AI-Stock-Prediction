"""Classify adjusted returns separately from their magnitude."""

import logging
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


def load(root):
    path = root / "direction" / "classifier.joblib"
    if path.is_file():
        try:
            return joblib.load(path)
        except Exception:
            logging.exception("Could not load optional direction classifier")
    return None


def indexed(rows):
    frame = pd.DataFrame(rows).set_index("date")
    if not frame.index.is_unique or not frame.index.is_monotonic_increasing:
        raise ValueError("Expected unique ascending sessions")
    return frame


def features(rows, market):
    """Features at the close. Stock gaps remain missing on the index calendar."""
    benchmark = indexed(market).adjusted
    data = indexed(rows).reindex(benchmark.index)
    price = data.adjusted
    daily = price.pct_change(fill_method=None)
    index_daily = benchmark.pct_change(fill_method=None)
    excess = daily - index_daily
    vol = daily.rolling(20).std().clip(lower=1e-6)
    relative_vol = excess.rolling(20).std().clip(lower=1e-6)
    x = {}
    for n in (1, 2, 5, 10, 20):
        change = price.pct_change(n, fill_method=None)
        move = benchmark.pct_change(n, fill_method=None)
        x[f"momentum_{n}"] = change / (vol * np.sqrt(n))
        x[f"relative_{n}"] = (change - move) / (relative_vol * np.sqrt(n))
        x[f"index_{n}"] = move
    span = (data.high - data.low).clip(lower=1e-8)
    location = (2 * data.close - data.high - data.low) / span
    turnover = np.log1p(data.volume)
    x.update(
        volatility=vol,
        volatility_ratio=daily.rolling(5).std() / vol,
        relative_volatility=relative_vol,
        index_volatility=index_daily.rolling(20).std(),
        close_location=location,
        pressure=location.rolling(5).mean(),
        intraday_range=span / data.close / vol,
        volume_shock=turnover - turnover.rolling(20).mean(),
        relative_pressure=np.sign(excess).rolling(5).mean(),
        drawdown=price / price.rolling(20).max() - 1,
        rebound=price / price.rolling(20).min() - 1,
    )
    return pd.DataFrame(x, index=benchmark.index).replace([np.inf, -np.inf], np.nan)


def examples(symbol, rows, market, horizon):
    frame = features(rows, market)
    price = indexed(rows).adjusted.reindex(frame.index)
    frame["symbol"] = symbol
    frame["end"] = frame.index.to_series().shift(-horizon)
    complete = price.rolling(horizon).count().shift(-horizon)
    frame["target"] = (price.shift(-horizon) / price - 1).where(complete == horizon)
    return frame.dropna()


def members(frame, periods):
    mask = np.zeros(len(frame), dtype=bool)
    for start, end in periods:
        mask |= (frame.index >= start) & (frame.index <= end)
    return frame.loc[mask]


def folds(panel):
    days = panel.index.unique().sort_values()
    if len(days) < 100:
        raise ValueError("Too few dates to validate direction")
    cuts = [days[int(len(days) * f)] for f in (0.4, 0.6, 0.8)]
    for start, stop in zip(cuts, [*cuts[1:], None]):
        fit = panel[panel.end < start]
        validation = panel[panel.index >= start]
        if stop is not None:
            validation = validation[validation.end < stop]
        if fit.empty or validation.empty:
            raise ValueError("Insufficient purged direction observations")
        yield fit, validation


def score(target, calls):
    truth = np.sign(np.asarray(target))
    calls = np.asarray(calls)
    if (
        len(truth) == 0 or truth.shape != calls.shape
        or not np.isfinite(truth).all() or not np.isin(calls, (-1, 1)).all()
    ):
        raise ValueError("Expected one direction for every observation")
    hits = truth == calls
    recalls = [hits[truth == k].mean() for k in (-1, 1) if np.any(truth == k)]
    return dict(
        n=len(truth), flat=int((truth == 0).sum()), accuracy=float(hits.mean()),
        balanced=float(np.mean(recalls)) if len(recalls) == 2 else None,
        up_calls=float((calls > 0).mean()),
    )


def stock_features(rows, market):
    x = features(rows, market)
    index = indexed(market).adjusted
    data = indexed(rows).reindex(index.index)
    p = data.adjusted
    daily = p.pct_change(fill_method=None)
    market_daily = index.pct_change(fill_method=None)
    for n in (60, 120):
        x[f"move_{n}"] = p.pct_change(n, fill_method=None)
        x[f"index_{n}"] = index.pct_change(n, fill_method=None)
        x[f"excess_{n}"] = x[f"move_{n}"] - x[f"index_{n}"]
        x[f"trend_{n}"] = p / p.rolling(n).mean() - 1
        x[f"indextrend_{n}"] = index / index.rolling(n).mean() - 1
    x["beta"] = daily.rolling(60).cov(market_daily) / market_daily.rolling(60).var()
    x["correlation"] = daily.rolling(60).corr(market_daily)
    x["risk_ratio"] = daily.rolling(20).std() / daily.rolling(120).std()
    intraday = data.close / data.open - 1
    overnight = (1 + daily) / (1 + intraday) - 1
    for n in (1, 5, 20):
        x[f"gap_{n}"] = overnight.rolling(n).sum()
        x[f"day_{n}"] = intraday.rolling(n).sum()
    x["trend_slope"] = p.rolling(20).mean() / p.rolling(60).mean() - 1
    x["change_volume"] = data.volume.rolling(5).mean() / data.volume.rolling(60).mean() - 1
    dates = pd.DatetimeIndex(x.index)
    x["weekday"] = dates.weekday
    x["monthend"] = dates.days_in_month - dates.day
    return x.replace([np.inf, -np.inf], np.nan)


def fit_stock(fit):
    fit = fit[fit.target != 0]
    x = fit.drop(columns=["target", "end"])
    y = (fit.target > 0).astype(int)
    if y.nunique() < 2 or len(x) < 65:
        raise ValueError("Need 65 non-flat targets with both directions")
    models = {
        "Stock logistic": make_pipeline(
            StandardScaler(), LogisticRegression(C=0.005, class_weight="balanced")
        ),
        "Stock Extra Trees": ExtraTreesClassifier(
            n_estimators=100, min_samples_leaf=15, max_depth=6,
            class_weight="balanced", random_state=19,
        ),
        "Stock boosting": HistGradientBoostingClassifier(
            max_leaf_nodes=5, max_iter=35, learning_rate=0.06, l2_regularization=10,
            min_samples_leaf=40, early_stopping=False, class_weight="balanced",
            random_state=19,
        ),
        "Stock neighbors": make_pipeline(StandardScaler(), KNeighborsClassifier(n_neighbors=65)),
    }
    return {name: model.fit(x, y) for name, model in models.items()}


def stock_calls(models, x):
    votes = {k: m.predict_proba(x)[:, 1] for k, m in models.items()}
    votes["Stock vote"] = np.mean(list(votes.values()), axis=0)
    votes["Stock trend"] = (x[["momentum_20", "move_60", "move_120"]] > 0).mean(axis=1).values
    return {k: np.where(v >= 0.5, 1, -1) for k, v in votes.items()}


def predict(bundle, symbol, rows, market, horizon):
    if not bundle or horizon != bundle["horizon"] or symbol not in bundle["models"]:
        return None
    # Require 121 consecutive actual prices for 120 daily returns.
    if len(rows) < 121 or len(market) < 121:
        return None
    if any(not row.get("open") for row in rows[-121:]):
        return None
    if [r["date"] for r in rows[-121:]] != [r["date"] for r in market[-121:]]:
        return None
    x = stock_features(rows[-121:], market[-121:]).tail(1)
    if x.isna().any(axis=None):
        return None
    model = bundle["models"][symbol]
    if isinstance(model, dict):
        up = stock_calls(model, x)[bundle["selected"]][0] > 0
    else:
        up = model.predict_proba(x)[0, 1] >= 0.5
    return dict(
        label="Up" if up else "Down", model=bundle["selected"], version=bundle["version"],
        **bundle["results"][symbol],
    )


def fit_models(panel):
    """Fit all transformations within one purged training window."""
    train = panel[panel.target != 0]
    inputs = train.drop(columns=["target", "end", "symbol"])
    y = (train.target > 0).astype(int)
    if y.nunique() < 2:
        raise ValueError("Both directions required")
    up_fraction = y.groupby(level=0).transform("mean")
    # Downweight market-wide moves, without using any future class frequencies.
    weights = np.where(y == 1, 1 - up_fraction, up_fraction)
    if not weights.sum():
        raise ValueError("No cross-sectional variation in direction labels")
    weights /= weights.mean()
    relative = [k for k in inputs if not k.startswith("index_")]
    models = {}
    for weighted in (False, True):
        columns = relative if weighted else list(inputs)
        X = inputs[columns]
        w = weights if weighted else None
        candidates = {
            "Logistic": make_pipeline(StandardScaler(), LogisticRegression(C=0.01)),
            "Extra Trees": ExtraTreesClassifier(
                n_estimators=100, max_depth=7, min_samples_leaf=75,
                max_features=0.6, n_jobs=2, random_state=19,
            ),
            "Boosting": HistGradientBoostingClassifier(
                learning_rate=0.06, max_iter=45, max_leaf_nodes=7,
                min_samples_leaf=100, l2_regularization=10, early_stopping=False,
                random_state=19,
            ),
        }
        for label, estimator in candidates.items():
            parameter = "logisticregression__sample_weight" if label == "Logistic" else "sample_weight"
            estimator.fit(X, y, **{parameter: w})
            name = ("Session-balanced " if weighted else "") + label
            models[name] = (columns, estimator)
    for name, columns in {
        "Close pressure": ["pressure"],
        "Short reversal": ["pressure", "relative_2", "relative_5", "momentum_5", "relative_pressure"],
    }.items():
        model = make_pipeline(StandardScaler(), LogisticRegression(C=0.01))
        model.fit(inputs[columns], y, logisticregression__sample_weight=weights)
        models[name] = (columns, model)
    return models


def predictions(models, frame):
    out = {}
    for name, (columns, model) in models.items():
        out[name] = model.predict_proba(frame[columns])[:, 1]
    for prefix in ("", "Session-balanced "):
        keys = [prefix + base for base in ("Logistic", "Extra Trees", "Boosting")]
        if all(k in models for k in keys):
            out[prefix + "Vote"] = np.mean([out[k] for k in keys], axis=0)
    return {k: np.where(v >= 0.5, 1, -1) for k, v in out.items()}


def validate(panel):
    results = []
    for fit, check in folds(panel):
        calls = predictions(fit_models(fit), check)
        results.append(dict(
            fit_end=fit.end.max(), start=check.index.min(), end=check.end.max(),
            scores={k: score(check.target, v) for k, v in calls.items()},
        ))
    return select(results), results


def select(results):
    # Reward consistency across market regimes and both directions.
    def quality(name):
        scores = [fold["scores"][name] for fold in results]
        values = [(s["accuracy"] + s["balanced"]) / 2 for s in scores]
        return min(values), np.mean(values)

    return max(results[0]["scores"], key=quality)
