import argparse
import csv
import re

from forecast import train
from providers import prices

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("symbol", help="NSE symbol or POOLED")
    parser.add_argument(
        "--membership", help="CSV with symbol,start,end (inclusive ISO dates)"
    )
    parser.add_argument("--horizon", type=int, default=5)
    args = parser.parse_args()
    membership = {}
    if args.symbol == "POOLED":
        if not args.membership:
            parser.error("Supply dated membership")
        with open(args.membership) as f:
            for row in csv.DictReader(f):
                membership.setdefault(row["symbol"], []).append(
                    (row["start"], row["end"])
                )
    data = {}
    for symbol in membership or [args.symbol]:
        if not re.fullmatch("[A-Z0-9&-]{1,25}", symbol):
            parser.error("Invalid NSE ticker")
        from db import Base, engine

        if engine.dialect.name == "sqlite":
            Base.metadata.create_all(engine)
        feed = prices(symbol)
        rows = feed["data"] if feed["status"] != "stale" else None
        if not rows:
            raise RuntimeError(
                f"Missing history for {symbol}. Resolve before training."
            )
        data[symbol] = rows
    print(train(args.symbol, data, args.horizon, membership))
