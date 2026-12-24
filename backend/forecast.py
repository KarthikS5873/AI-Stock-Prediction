"""Chronological forward adjusted return regression. Only load trusted local bundles."""

import logging
import os
from pathlib import Path

import joblib
import direction
import numpy as np
import pandas as pd
from db import Model, Session, now
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.preprocessing import StandardScaler

ROOT = Path(os.getenv("MODEL_DIR", "artifacts"))
FEATURES = [
    "return_1",
    "return_5",
    "return_20",
    "volatility_20",
    "trend_20",
    "range",
    "volume_change",
    "rsi_14",
    "atr_14",
    "volume_ratio",
    "macd",
    "band_position",
]
WINDOW = 10
registry = {}
classifier = None


def features(rows, horizon):
    df = (
        pd.DataFrame(rows).drop_duplicates("date").sort_values("date").set_index("date")
    )
    p = df.adjusted
    for n in (1, 5, 20):
        df[f"return_{n}"] = p.pct_change(n, fill_method=None)
    df["volatility_20"] = df.return_1.rolling(20).std()
    df["trend_20"] = p / p.rolling(20).mean() - 1
    df["range"] = (df.high - df.low) / df.close
    df["volume_change"] = np.log1p(df.volume).diff()
    change = p.diff()
    activity = change.abs().rolling(14).mean()
    df["rsi_14"] = (
        change.clip(lower=0).rolling(14).mean() / activity.replace(0, np.nan)
    ).where(activity != 0, 0.5)
    high, low = df.high * p / df.close, df.low * p / df.close
    spread = pd.concat(
        [high - low, (high - p.shift()).abs(), (low - p.shift()).abs()], axis=1
    ).max(axis=1)
    df["atr_14"] = spread.rolling(14).mean() / p
    df["volume_ratio"] = df.volume / df.volume.rolling(20).mean().clip(lower=1)
    df["macd"] = (
        p.ewm(span=12, adjust=False).mean() - p.ewm(span=26, adjust=False).mean()
    ) / p
    df["band_position"] = (p - p.rolling(20).mean()) / p.rolling(20).std().clip(
        lower=1e-9
    )
    df["y"] = p.shift(-horizon) / p - 1
    df["end"] = df.index.to_series().shift(-horizon)
    return df.replace([np.inf, -np.inf], np.nan).dropna(subset=FEATURES)


def segments(rows, calendar):
    """Break at missing benchmark sessions. Never interpolate a missing observation."""
    if not calendar:
        raise ValueError("Missing benchmark calendar")
    positions = {day: i for i, day in enumerate(calendar)}
    block = []
    previous = -1
    for row in rows:
        i = positions.get(row["date"])
        if i is None:
            continue
        if i != previous + 1 and block:
            yield block
            block = []
        block.append(row)
        previous = i
    if block:
        yield block


def recent(rows, calendar):
    if not rows or not calendar or rows[-1]["date"] != calendar[-1]:
        raise ValueError("Stock and index dates differ")
    block = list(segments(rows, calendar))[-1]
    if len(block) < WINDOW + 20:
        raise ValueError("Missing recent sessions")
    return block


def samples(symbol, rows, horizon, intervals=None, calendar=None):
    if calendar is not None:
        for block in segments(rows, calendar):
            if len(block) >= WINDOW + 20 + horizon:
                yield from samples(symbol, block, horizon, intervals)
        return
    df = features(rows, horizon)
    array = df[FEATURES].to_numpy()
    for i in range(WINDOW - 1, len(df) - horizon):
        day = df.index[i]
        if intervals is not None and not any(
            start <= day <= end for start, end in intervals
        ):
            continue
        yield (
            day,
            df.end.iloc[i],
            symbol,
            array[i - WINDOW + 1 : i + 1],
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
    a, b = days[int(len(days) * 0.68)], days[int(len(days) * 0.82)]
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


def walk_forward(items):
    """Expanding training windows with purged forward labels, before the final test."""
    days = sorted({v[0] for v in items})
    cuts = [days[int(len(days) * f)] for f in (0.40, 0.54, 0.68, 0.82)]
    for start, stop in zip(cuts, cuts[1:]):
        fit = [v for v in items if v[1] < start]
        check = [v for v in items if start <= v[0] and v[1] < stop]
        if len(check) < 10 or len(fit) < 30:
            raise ValueError("Insufficient walk-forward history")
        yield fit, check


def fit_scale(raw, targets, horizon, components):
    """Shrink the bounded validation slope toward the original conservative blend.

    The penalty counts overlapping horizons and the number of tuned components.
    It is a regularization heuristic, not an estimate of independent sample size.
    """
    energy = float(raw @ raw)
    if energy == 0:
        return 0.1
    slope = np.clip((raw @ targets) / energy, 0.0, 1.0)
    penalty = horizon * components * float(np.mean(np.square(targets)))
    return float((energy * slope + 0.1 * penalty) / (energy + penalty))


def interval_radius(meta, volatility):
    if "normalized_radius" not in meta:
        return meta["radius"]  # Existing fixed-width bundles.
    return meta["normalized_radius"] * np.maximum(volatility, meta["volatility_floor"])


def train(name, data, horizon=5, membership=None, quick=False, calendar=None):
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
        for v in samples(
            symbol, rows, horizon, membership[symbol] if pooled else None, calendar
        )
        if pd.notna(v[1])
    ]
    if pooled:
        missing = set(data) - {v[2] for v in items}
        if missing:
            raise ValueError(
                "No eligible observations for " + ", ".join(sorted(missing))
            )
    _, _, te = split(items)
    folds = list(walk_forward(items))
    # Last validation block is reserved for uncertainty calibration only.
    tr, va = folds.pop()
    names = sorted(set(v[2] for v in tr))
    if pooled and len(names) < 2:
        raise ValueError("Insufficient training constituents")

    def unpack(part, encoding=names):
        _, _, symbols, x, y = zip(*part)
        symbols = np.array(symbols)
        x = np.stack(x)
        return matrix(x, symbols, encoding), x, np.array(y), symbols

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
    validation = []
    for fit, check in folds:
        encoding = sorted({v[2] for v in fit})
        validation.append((unpack(fit, encoding), unpack(check, encoding)))
    targets = np.concatenate([check[2] for _, check in validation])
    out_of_fold = {}
    calibration = {}
    for label, build in builders.items():
        index = int(label == "LSTM")
        choices = []
        for depth in (3, 6):
            predictions = np.concatenate(
                [
                    build(depth).fit(fit[index], fit[2]).predict(check[index])
                    for fit, check in validation
                ]
            )
            choices.append(
                (float(mean_squared_error(targets, predictions)), depth, predictions)
            )
        losses[label], params[label], out_of_fold[label] = min(
            choices, key=lambda x: x[0]
        )
        model = build(params[label]).fit((X, S)[index], y)
        models[label] = model
        calibration[label] = model.predict((V, VS)[index])
        pred[label] = model.predict((T, TS)[index])

    inv = {k: 1 / max(v, 1e-12) for k, v in losses.items()}
    weights = {k: v / sum(inv.values()) for k, v in inv.items()}

    def blend(values):
        return sum(values[k] * w for k, w in weights.items())

    # Tune shrinkage toward zero only on earlier, out-of-fold predictions.
    raw = blend(out_of_fold)
    if pooled:
        # Many same-day stocks share a market move. Keep the pooled grid search.
        scale = min(
            (0.1, 0.25, 0.5, 1.0), key=lambda f: mean_squared_error(targets, raw * f)
        )
    else:
        scale = fit_scale(raw, targets, horizon, len(models))
    pred["Ensemble"] = blend(pred) * scale
    residuals = np.abs(vy - blend(calibration) * scale)
    vol = FEATURES.index("volatility_20")
    if pooled:
        interval = dict(radius=float(np.quantile(residuals, 0.9, method="higher")))
    else:
        floor = max(float(np.quantile(X[:, vol], 0.1)), 1e-8)
        scores = residuals / np.maximum(V[:, vol], floor)
        rank = min(len(scores), int(np.ceil(0.9 * (len(scores) + 1))))
        interval = dict(
            normalized_radius=float(np.partition(scores, rank - 1)[rank - 1]),
            volatility_floor=floor,
        )
    radii = interval_radius(interval, T[:, vol])
    coverage = float(np.mean(np.abs(ty - pred["Ensemble"]) <= radii))
    fold_metrics = []
    offset = 0
    for fit, check in folds:
        part = slice(offset, offset + len(check))
        fold_metrics.append(
            dict(
                fit_end=max(v[1] for v in fit),
                start=min(v[0] for v in check),
                end=max(v[1] for v in check),
                n=len(check),
                ensemble=metrics(targets[part], raw[part] * scale)["rmse"],
                baseline=metrics(targets[part], np.zeros(len(check)))["rmse"],
            )
        )
        offset += len(check)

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
    last_test_day = max(v[0] for v in te)
    stamp = now()
    meta = dict(
        name=name,
        version=stamp.strftime("%Y%m%dT%H%M%S%f"),
        trained=stamp.isoformat(),
        horizon=horizon,
        symbols=names,
        # New constituents share the all-zero stock encoding used in evaluation.
        eligible=(
            sorted(
                n
                for n, periods in membership.items()
                if any(start <= last_test_day <= end for start, end in periods)
            )
            if pooled
            else names
        ),
        features=FEATURES + (["stock_" + n for n in names] if pooled else []),
        weights=weights,
        scale=scale,
        folds=fold_metrics,
        calibration=[min(v[0] for v in va), max(v[1] for v in va)],
        **interval,
        mean_test_width=float(2 * np.mean(radii)),
        coverage=coverage,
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
    global classifier
    classifier = direction.load(ROOT)
    registry.clear()
    records = []
    for path in sorted(ROOT.glob("*.joblib"), reverse=True):
        if path.stem.rsplit("-", 1)[0] in registry:
            continue
        try:
            bundle = joblib.load(path)
            meta = bundle["meta"]
            if "LSTM" in bundle["models"]:
                import torch

                torch.set_num_threads(2)
            if meta["features"][: len(FEATURES)] != FEATURES:
                raise ValueError("feature schema mismatch")
            records.append(
                dict(
                    key=path.name,
                    source="training",
                    payload={k: v for k, v in meta.items() if k != "path"},
                    fetched=now(),
                )
            )
            registry[meta["name"]] = bundle
        except Exception:
            logging.exception("Cannot load %s", path.name)
    if records:
        with Session.begin() as s:
            if s.get_bind().dialect.name == "postgresql":
                from sqlalchemy.dialects.postgresql import insert
            else:
                from sqlalchemy.dialects.sqlite import insert

            existing = {
                key
                for (key,) in s.query(Model.key).filter(
                    Model.key.in_([r["key"] for r in records])
                )
            }
            pending = [r for r in records if r["key"] not in existing]
            if pending:
                s.execute(
                    insert(Model).values(pending).on_conflict_do_nothing(index_elements=["key"])
                )


def infer(symbol, rows, pooled=False, explain=None, calendar=None):
    if calendar is not None:
        rows = recent(rows, calendar)
    bundle = registry["POOLED" if pooled else symbol]
    meta = bundle["meta"]
    if symbol not in meta.get("eligible", meta["symbols"]):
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
    values["Ensemble"] = meta["scale"] * sum(
        values[k] * w for k, w in meta["weights"].items()
    )
    if not all(np.isfinite(v) for v in values.values()):
        raise ValueError("Non-finite prediction")
    center = values["Ensemble"]
    radius = float(interval_radius(meta, frame.volatility_20.iloc[-1]))
    result = dict(
        symbol=symbol,
        date=frame.index[-1],
        model=meta["name"],
        version=meta["version"],
        horizon=meta["horizon"],
        returns=values,
        interval=[center - radius, center + radius],
        coverage=meta["coverage"],
    )
    scores = meta["by_stock"].get(symbol, {})
    result["test_rmse"] = {key: val["rmse"] for key, val in scores.items()}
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
