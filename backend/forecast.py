"""Chronological forward adjusted return regression. Only load trusted local bundles."""

import logging
import os
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.preprocessing import StandardScaler

from db import Model, Session, now

ROOT = Path(os.getenv("MODEL_DIR", "artifacts"))
FEATURES = [
    "return_1",
    "return_5",
    "return_20",
    "volatility_20",
    "trend_20",
    "range",
    "volume_change",
]
WINDOW = 10
registry = {}


def features(rows, horizon):
    df = (
        pd.DataFrame(rows).drop_duplicates("date").sort_values("date").set_index("date")
    )
    p = df.adjusted
    for n in (1, 5, 20):
        df[f"return_{n}"] = p.pct_change(n)
    df["volatility_20"] = df.return_1.rolling(20).std()
    df["trend_20"] = p / p.rolling(20).mean() - 1
    df["range"] = (df.high - df.low) / df.close
    df["volume_change"] = np.log1p(df.volume).diff()
    df["y"] = p.shift(-horizon) / p - 1
    df["end"] = df.index.to_series().shift(-horizon)
    return df.replace([np.inf, -np.inf], np.nan).dropna(subset=FEATURES)


def samples(symbol, rows, horizon, intervals=None):
    df = features(rows, horizon)
    for i in range(WINDOW - 1, len(df)):
        day = df.index[i]
        if intervals is not None and not any(
            start <= day <= end for start, end in intervals
        ):
            continue
        yield (
            day,
            df.end.iloc[i],
            symbol,
            df[FEATURES].iloc[i - WINDOW + 1 : i + 1].to_numpy(),
            df.y.iloc[i],
        )


def metrics(y, p):
    return dict(
        mae=float(mean_absolute_error(y, p)),
        rmse=float(mean_squared_error(y, p) ** 0.5),
        r2=float(r2_score(y, p)) if len(y) > 1 else None,
        direction=float(np.mean(np.sign(y) == np.sign(p))),
        n=len(y),
    )


class Sequence:
    def __init__(self, width=16, epochs=25):
        self.width = width
        self.epochs = epochs

    def fit(self, x, y):
        import torch

        torch.manual_seed(19)
        torch.set_num_threads(2)
        self.scaler = StandardScaler().fit(x.reshape(-1, x.shape[-1]))
        self.cell = torch.nn.LSTM(x.shape[-1], self.width, batch_first=True)
        self.head = torch.nn.Linear(self.width, 1)
        opt = torch.optim.Adam(
            [*self.cell.parameters(), *self.head.parameters()], lr=0.01
        )
        data = self.tensor(x)
        target = torch.tensor(y * 100, dtype=torch.float32)
        for _ in range(self.epochs):
            opt.zero_grad()
            loss = (self.forward(data) - target).square().mean()
            loss.backward()
            opt.step()
        return self

    def tensor(self, x):
        import torch

        return torch.tensor(
            self.scaler.transform(x.reshape(-1, x.shape[-1])).reshape(x.shape),
            dtype=torch.float32,
        )

    def forward(self, x):
        return self.head(self.cell(x)[0][:, -1]).flatten()

    def predict(self, x):
        import torch

        with torch.no_grad():
            return self.forward(self.tensor(x)).numpy() / 100


def split(items):
    days = sorted({v[0] for v in items})
    if len(days) < 120:
        raise ValueError("Need at least 120 labelled dates")
    a, b = days[int(len(days) * 0.65)], days[int(len(days) * 0.82)]
    partitions = [
        [v for v in items if v[1] < a],
        [v for v in items if a <= v[0] and v[1] < b],
        [v for v in items if b <= v[0]],
    ]
    if any(len(p) < 10 for p in partitions):
        raise ValueError("Insufficient purged observations")
    return partitions


def matrix(seq, symbols, names):
    x = seq[:, -1]
    if len(names) > 1:
        x = np.column_stack([x, *[(symbols == n).astype(float) for n in names]])
    return x


def train(name, data, horizon=5, membership=None, quick=False):
    from lightgbm import LGBMRegressor
    from xgboost import XGBRegressor

    if not 1 <= horizon <= 60:
        raise ValueError("Horizon must be 1–60")
    pooled = name == "POOLED"
    if pooled and (not membership or len(data) < 2):
        raise ValueError("Dated constituents required")
    items = [
        v
        for symbol, rows in data.items()
        for v in samples(symbol, rows, horizon, membership[symbol] if pooled else None)
        if pd.notna(v[1])
    ]
    tr, va, te = split(items)
    names = sorted(set(v[2] for v in tr))
    if pooled and len(names) < 2:
        raise ValueError("Insufficient training constituents")

    def unpack(part):
        _, _, symbols, x, y = zip(*part)
        symbols = np.array(symbols)
        x = np.stack(x)
        return matrix(x, symbols, names), x, np.array(y), symbols

    X, S, y, train_stocks = unpack(tr)
    V, VS, vy, _ = unpack(va)
    T, TS, ty, stocks = unpack(te)
    common = dict(n_estimators=8 if quick else 100, n_jobs=2, random_state=19)
    builders = {
        "Random Forest": lambda d: RandomForestRegressor(max_depth=d, **common),
        "XGBoost": lambda d: XGBRegressor(max_depth=d, learning_rate=0.05, **common),
        "LightGBM": lambda d: LGBMRegressor(max_depth=d, verbosity=-1, **common),
    }
    if not pooled:
        builders["LSTM"] = lambda d: Sequence(d * 4, 2 if quick else 25)
    models = {}
    pred = {"Zero return": np.zeros_like(ty)}
    losses = {}
    params = {}
    for label, build in builders.items():
        a, b, c = (S, VS, TS) if label == "LSTM" else (X, V, T)
        choices = []
        for depth in (3, 6):
            m = build(depth).fit(a, y)
            choices.append((float(mean_squared_error(vy, m.predict(b))), depth, m))
        losses[label], params[label], models[label] = min(choices, key=lambda x: x[0])
        pred[label] = models[label].predict(c)
    weights = {}
    if pooled:
        inv = {k: 1 / max(v, 1e-12) for k, v in losses.items()}
        weights = {k: v / sum(inv.values()) for k, v in inv.items()}
        pred["Ensemble"] = sum(pred[k] * w for k, w in weights.items())

    def report(mask):
        return {k: metrics(ty[mask], p[mask]) for k, p in pred.items()}

    by_stock = {str(n): report(stocks == n) for n in set(stocks)}
    if pooled:
        # Same purged dates and features, without cross-stock training examples.
        for n in by_stock:
            fit_mask, test_mask = train_stocks == n, stocks == n
            if fit_mask.sum() >= 30:
                single = builders["Random Forest"](3).fit(S[fit_mask, -1], y[fit_mask])
                by_stock[n]["Individual RF"] = metrics(
                    ty[test_mask], single.predict(TS[test_mask, -1])
                )
    stamp = now()
    meta = dict(
        name=name,
        version=stamp.strftime("%Y%m%dT%H%M%S%f"),
        trained=stamp.isoformat(),
        horizon=horizon,
        symbols=names,
        features=FEATURES + (["stock_" + n for n in names] if pooled else []),
        weights=weights,
        period=[min(v[0] for v in tr), max(v[1] for v in tr)],
        test=[min(v[0] for v in te), max(v[1] for v in te)],
        metrics=report(slice(None)),
        by_stock=by_stock,
        validation_mse=losses,
        choices=params,
    )
    ROOT.mkdir(parents=True, exist_ok=True)
    path = ROOT / (name + "-" + meta["version"] + ".joblib")
    meta["path"] = str(path)
    tmp = path.with_suffix(".tmp")
    joblib.dump(
        dict(
            meta=meta,
            models=models,
            background=X[np.linspace(0, len(X) - 1, min(100, len(X)), dtype=int)],
        ),
        tmp,
    )
    tmp.replace(path)
    return meta


def load():
    registry.clear()
    for path in sorted(ROOT.glob("*.joblib"), reverse=True):
        if path.stem.rsplit("-", 1)[0] in registry:
            continue
        try:
            bundle = joblib.load(path)
            meta = bundle["meta"]
            if meta["features"][: len(FEATURES)] != FEATURES:
                raise ValueError("feature schema mismatch")
            with Session() as s:
                if not s.query(Model).filter_by(key=path.name).first():
                    s.add(
                        Model(
                            key=path.name,
                            source="training",
                            payload=meta,
                            fetched=now(),
                        )
                    )
                    s.commit()
            registry[meta["name"]] = bundle
        except Exception:
            logging.exception("Cannot load %s", path.name)


def infer(symbol, rows, pooled=False, explain=None):
    bundle = registry["POOLED" if pooled else symbol]
    meta = bundle["meta"]
    if symbol not in meta["symbols"]:
        raise KeyError(symbol)
    frame = features(rows, meta["horizon"])
    if len(frame) < WINDOW or frame.index[-1] != rows[-1]["date"]:
        raise ValueError("Insufficient recent observations")
    seq = frame[FEATURES].tail(WINDOW).to_numpy()[None]
    x = matrix(seq, np.array([symbol]), meta["symbols"])
    values = {
        k: float(m.predict(seq if k == "LSTM" else x)[0])
        for k, m in bundle["models"].items()
    }
    if pooled:
        values["Ensemble"] = sum(values[k] * w for k, w in meta["weights"].items())
    result = dict(
        symbol=symbol,
        date=frame.index[-1],
        model=meta["name"],
        version=meta["version"],
        horizon=meta["horizon"],
        returns=values,
    )
    result["test_rmse"] = {key: val["rmse"] for key, val in meta["metrics"].items()}
    if explain:
        model = bundle["models"][explain]
        names = meta["features"]
        if explain == "LSTM":
            zero = model.scaler.mean_
            perturbed = np.repeat(seq, len(names), axis=0)
            for i in range(len(names)):
                perturbed[i, :, i] = zero[i]
            result["ablation"] = dict(
                zip(names, map(float, values[explain] - model.predict(perturbed)))
            )
        else:
            import shap
            from lime.lime_tabular import LimeTabularExplainer

            bg = bundle["background"]
            tree = shap.TreeExplainer(model)
            result["shap"] = dict(
                zip(names, map(float, np.asarray(tree.shap_values(x)).reshape(-1)))
            )
            result["global_importance"] = dict(
                zip(names, map(float, np.abs(tree.shap_values(bg)).mean(axis=0)))
            )
            lime = LimeTabularExplainer(
                bg, feature_names=names, mode="regression", random_state=19
            )
            result["lime"] = dict(
                lime.explain_instance(
                    x[0], model.predict, num_features=len(names), num_samples=1000
                ).as_list()
            )
        result["explained"] = explain
    return result
