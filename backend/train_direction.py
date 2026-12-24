"""Compare five-session directions against the installed individual return models."""
import argparse
import hashlib
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

import direction
import forecast
from db import Market, Session
from train import membership

HORIZON = 5


def current_models(symbols):
    bundles = {}
    for symbol in symbols:
        available = sorted(forecast.ROOT.glob(f"{symbol}-*.joblib"))
        if not available:
            raise ValueError(f"Train {symbol} first")
        bundles[symbol] = joblib.load(available[-1])
    return bundles


def comparison(symbol, rows, calendar, frame, bundle):
    """Replay the original ensemble and require exactly the same test observations."""
    meta = bundle["meta"]
    samples = list(forecast.samples(symbol, rows, HORIZON, calendar=calendar))
    test = [v for v in samples if v[0] >= meta["test"][0] and v[1] <= meta["test"][1]]
    actual = meta["metrics"]["Ensemble"]
    if len(test) != actual["n"] or meta["horizon"] != HORIZON or meta["name"] != symbol:
        raise ValueError(f"History or bundle mismatch for {symbol}")
    days, ends, _, windows, target = zip(*test)
    held = frame.loc[list(days)].copy()
    if list(ends) != held.end.tolist() or not np.allclose(held.target, target):
        raise ValueError(f"Unmatched test labels for {symbol}")
    sequences = np.stack(windows)
    predicted = meta["scale"] * sum(
        meta["weights"][name] * model.predict(
            sequences if name == "LSTM" else sequences[:, -1]
        )
        for name, model in bundle["models"].items()
    )
    held["Previous"] = np.sign(predicted)
    return held


def block_interval(test, selected, length=20):
    """Paired circular block bootstrap. Keep all stocks on a date together."""
    truth = np.sign(test.target)
    diff = (test[selected] == truth).astype(int) - (test.Previous == truth).astype(int)
    totals = diff.groupby(level=0).agg(["sum", "size"]).to_numpy()
    count = len(totals)
    rng = np.random.default_rng(19)
    starts = rng.integers(count, size=(2000, int(np.ceil(count / length))))
    dates = (starts[:, :, None] + np.arange(length)) % count
    samples = totals[dates.reshape(len(starts), -1)[:, :count]].sum(axis=1)
    return np.quantile(samples[:, 0] / samples[:, 1], [0.025, 0.975])


def stock_trials(histories, market, frames, symbols, cutoff):
    """Separate time series per security, without assuming past index membership."""
    data, folds = {}, [[], [], []]
    for symbol in symbols:
        x = direction.stock_features(histories[symbol], market)
        data[symbol] = x.join(frames[symbol][["end", "target"]]).dropna()
        train = data[symbol][data[symbol].end < cutoff]
        for results, (fit, check) in zip(folds, direction.folds(train)):
            calls = direction.stock_calls(direction.fit_stock(fit), check[x.columns])
            results.append({
                "fit_end": fit.end.max(), "start": check.index.min(), "end": check.end.max(),
                "scores": {k: direction.score(check.target, v) for k, v in calls.items()},
            })
    windows = []
    for group in folds:
        windows.append(dict(
            fit_end=max(row["fit_end"] for row in group),
            start=min(row["start"] for row in group), end=max(row["end"] for row in group),
            scores={
                k: {
                    metric: float(np.mean([row["scores"][k][metric] for row in group]))
                    for metric in ("accuracy", "balanced")
                }
                for k in group[0]["scores"]
            },
        ))
    return direction.select(windows), windows, data


def evaluate(histories, market, periods, bundles):
    calendar = [row["date"] for row in market]
    # A refreshed cache can shift a percentage split. Freeze the recorded boundary.
    cutoff = min(bundle["meta"]["test"][0] for bundle in bundles.values())
    frames = {
        s: direction.examples(s, rows, market, HORIZON)
        for s, rows in histories.items()
    }
    development = pd.concat([
        direction.members(frames[s], intervals) for s, intervals in periods.items()
    ]).sort_index(kind="stable")
    development = development[development.end < cutoff]
    pooled, folds = direction.validate(development)
    panel_models = direction.fit_models(development)
    selected, windows, series = stock_trials(histories, market, frames, bundles, cutoff)
    print("Selected", selected, "and", pooled, "before", cutoff, flush=True)
    records, models = [], {}
    for s, bundle in bundles.items():
        data = series[s]
        fitted = direction.fit_stock(data[data.end < cutoff])
        held = comparison(s, histories[s], calendar, frames[s], bundle)
        x = data.loc[held.index].drop(columns=["target", "end"])
        calls = direction.stock_calls(fitted, x)
        models[s] = fitted[selected] if selected in fitted else fitted
        records.append(held.assign(**calls))
    test = pd.concat(records)
    if test.index.min() < cutoff or test.index.min() <= development.end.max():
        raise ValueError("Direction training overlaps an individual holdout")
    panel_calls = direction.predictions(panel_models, test)
    test = test.assign(**panel_calls)
    test["Always up"] = 1
    test["Always down"] = -1
    names = ["Previous", "Always up", "Always down", *panel_calls, *windows[0]["scores"]]
    by_stock = {
        s: {k: direction.score(rows.target, rows[k]) for k in names}
        for s, rows in test.groupby("symbol")
    }
    overall = {k: direction.score(test.target, test[k]) for k in names}
    summary = {
        "selected": selected, "horizon": HORIZON,
        "train": [development.index.min(), development.end.max()],
        "test": [test.index.min(), test.end.max()],
        "train_n": len(development), "folds": folds, "pooled": pooled,
        "windows": windows, "cutoff": cutoff,
        "by_stock": by_stock, "overall": overall,
        "interval": block_interval(test, selected).tolist(),
    }
    return dict(meta=summary, models=models)


def report(meta):
    winner, stocks = meta["selected"], meta["by_stock"]
    total = meta["overall"]
    lo, hi = meta["interval"]
    wins = sum(r[winner]["accuracy"] > r["Previous"]["accuracy"] for r in stocks.values())
    ties = sum(r[winner]["accuracy"] == r["Previous"]["accuracy"] for r in stocks.values())
    lines = [
        "# Five-session stock direction",
        "",
        f"**{winner}** won the stock-specific validation. All training outcomes matured "
        f"before {meta['cutoff']}. The first experiment selected **{meta['pooled']}** "
        f"using {meta['train_n']:,} observations from dated NIFTY members from "
        f"{meta['train'][0]} through {meta['train'][1]}. The stock-specific experiment "
        "followed inspection of the first experiment's test results and is exploratory.",
        "",
        f"The test compares {len(stocks)} current stocks individually from "
        f"{meta['test'][0]} through {meta['test'][1]} including maturity dates. "
        f"All {total[winner]['n']:,} observations count, including {total[winner]['flat']} "
        "flat returns. Stocks with shorter histories begin later. These same historical "
        "holdouts informed earlier releases. A prospective test is still needed.",
        "",
        "## Pooled validation",
        "",
        "The three expanding windows use only labels that matured before the next window. "
        "Selection maximizes the weakest window's average of accuracy and balanced accuracy, "
        "breaking ties by the three-window mean. Each cell shows accuracy and balanced accuracy.",
        "",
        "| Model | " + " | ".join(f["start"] + " to " + f["end"] for f in meta["folds"]) + " |",
        "|---|---:|---:|---:|",
    ]
    for k in meta["folds"][0]["scores"]:
        values = [f["scores"][k] for f in meta["folds"]]
        lines.append(f"| {k} | " + " | ".join(
            f"{v['accuracy']:.2%} / {v['balanced']:.2%}" for v in values
        ) + " |")
    lines += [
        "", "## Stock-specific validation", "",
        "Each stock has three purged folds on its own timeline before the common cutoff. "
        "The same worst-window selection rule uses equal stock weights within each fold. "
        "The stocks are individual series throughout their histories, regardless of index membership.",
        "",
        "| Model | First | Second | Third |", "|---|---:|---:|---:|",
    ]
    for k in meta["windows"][0]["scores"]:
        values = [f["scores"][k] for f in meta["windows"]]
        lines.append(f"| {k} | " + " | ".join(
            f"{v['accuracy']:.2%} / {v['balanced']:.2%}" for v in values
        ) + " |")
    lines += [
        "", "## Matched test", "",
        "Previous uses the sign of the individual return ensemble. Stock mean weights "
        "the tickers equally. Overall weights the observations equally. Balanced accuracy "
        "averages up and down recall on non-flat moves.",
        "",
        "| Model | Stock mean | Overall | Balanced | Called up |",
        "|---|---:|---:|---:|---:|",
    ]
    for k, values in total.items():
        mean = np.mean([row[k]["accuracy"] for row in stocks.values()])
        lines.append(
            f"| {k} | {mean:.2%} | {values['accuracy']:.2%} | "
            f"{values['balanced']:.2%} | {values['up_calls']:.2%} |"
        )
    lines += [
        "",
        f"The selected model improved on {wins} stocks, tied on {ties} and declined on "
        f"{len(stocks)-wins-ties}. Its overall change versus Previous has an approximate "
        f"95% interval of {100*lo:+.2f} to {100*hi:+.2f} percentage points using 2,000 "
        "paired circular bootstrap samples of 20-session blocks with all stocks on each date. "
        "This measures sampling uncertainty on the historical test only.",
        "",
        "## Per-stock results", "",
        "| Stock | Observations | Previous | Selected | Change (pp) | Always up |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for s, row in sorted(stocks.items()):
        old, new = row["Previous"]["accuracy"], row[winner]["accuracy"]
        lines.append(
            f"| {s} | {row[winner]['n']} | {old:.2%} | {new:.2%} | "
            f"{100*(new-old):+.2f} | {row['Always up']['accuracy']:.2%} |"
        )
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--membership", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--install", action="store_true")
    args = parser.parse_args()
    periods = membership(args.membership)
    with Session() as session:
        universe = session.query(Market).filter_by(key="nifty").one().payload
        symbols = sorted({row["symbol"] for row in universe})
        if len(symbols) != 50:
            raise ValueError("Expected a complete NIFTY 50 snapshot")
        keys = set(symbols) | set(periods) | {"^NSEI"}
        histories = {
            row.key[6:]: row.payload for row in session.query(Market).filter(
                Market.key.in_(["price:" + s for s in keys])
            )
        }
    if set(histories) != keys:
        raise ValueError("Missing cached histories for " + ", ".join(sorted(keys - set(histories))))
    market = histories.pop("^NSEI")
    bundle = evaluate(histories, market, periods, current_models(symbols))
    output = report(bundle["meta"])
    args.report.write_text(output, encoding="utf-8")
    print(output.split("## Per-stock")[0])
    if args.install:
        meta = bundle["meta"]
        name = meta["selected"]
        test = meta["overall"]
        if test[name]["accuracy"] <= max(test[k]["accuracy"] for k in ("Previous", "Always up", "Always down")):
            raise ValueError("No gain over the baseline. Existing models unchanged.")
        deployed = dict(
            models=bundle["models"], horizon=HORIZON, selected=name, test=meta["test"],
            results={s: scores[name] for s, scores in meta["by_stock"].items()},
            metrics=test[name], previous=test["Previous"],
            version=hashlib.sha256(output.encode()).hexdigest()[:12],
        )
        path = forecast.ROOT / "direction" / "classifier.joblib"
        path.parent.mkdir(exist_ok=True)
        tmp = path.with_suffix(".tmp")
        joblib.dump(deployed, tmp)
        tmp.replace(path)


if __name__ == "__main__":
    main()
