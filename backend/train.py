"""Prepare local bundles from observed NSE sessions, one failure per ticker."""

import argparse
import csv
import re
from datetime import date

import providers
from db import Base, engine
from forecast import recent, train


def membership(path):
    periods = {}
    with open(path, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            start, end = (
                date.fromisoformat(row[k]).isoformat() for k in ("start", "end")
            )
            if start > end:
                raise ValueError("Membership interval is reversed")
            periods.setdefault(row["symbol"], []).append((start, end))
    if len(periods) < 2:
        raise ValueError("Supply at least two dated constituents")
    return periods


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("symbols", nargs="+", help="NSE tickers, NIFTY50 or POOLED")
    parser.add_argument(
        "--membership", help="CSV with symbol,start,end inclusive ISO dates"
    )
    parser.add_argument("--horizon", type=int, default=5)
    args = parser.parse_args()
    if engine.dialect.name == "sqlite":
        Base.metadata.create_all(engine)
    symbols = list(dict.fromkeys(s.upper() for s in args.symbols))
    pooled = symbols == ["POOLED"]
    periods = {}
    if pooled:
        if not args.membership:
            parser.error("Supply dated membership")
        periods = membership(args.membership)
        symbols = list(periods)
    elif symbols == ["NIFTY50"]:
        feed = providers.constituents()
        if not feed["data"] or feed["status"] == "stale":
            parser.error("No current NIFTY list. Supply explicit symbols instead.")
        symbols = [r["symbol"] for r in feed["data"]]
    if any(
        not re.fullmatch("[A-Z0-9&-]{1,25}", s) or s in ("NIFTY50", "POOLED")
        for s in symbols
    ):
        parser.error("Invalid ticker or mixed training modes")
    calendar = providers.calendar()
    data = {}
    failed = []
    for symbol in symbols:
        try:
            feed = providers.prices(symbol)
            if (
                not pooled
                and feed["status"] == "cached"
                and feed["data"]
                and feed["data"][-1]["date"] != calendar[-1]
            ):
                feed = providers.prices(symbol, refresh=True)
            rows = feed["data"]
            if not rows or feed["status"] == "stale":
                raise ValueError("No reliable price history")
            if pooled:
                data[symbol] = rows
                continue
            recent(rows, calendar)
            meta = train(symbol, {symbol: rows}, args.horizon, calendar=calendar)
            scores = meta["metrics"]
            print(
                symbol,
                len(rows),
                meta["test"],
                "ensemble / zero RMSE",
                scores["Ensemble"]["rmse"],
                scores["Zero return"]["rmse"],
                flush=True,
            )
        except Exception as exc:
            failed.append(symbol)
            print(symbol, "failed:", exc, flush=True)
    if failed:
        raise SystemExit("Failed symbols: " + ", ".join(failed))
    if pooled:
        print(
            train("POOLED", data, args.horizon, periods, calendar=calendar)["metrics"]
        )


if __name__ == "__main__":
    main()
