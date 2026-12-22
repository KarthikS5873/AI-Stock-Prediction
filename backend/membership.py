"""Convert a pinned, third-party NIFTY 50 research snapshot to inclusive periods."""

import csv
from datetime import date, timedelta
from pathlib import Path
from urllib.request import urlopen

# https://github.com/marketcalls/india-index-pit-universe
URL = "https://raw.githubusercontent.com/marketcalls/india-index-pit-universe/10bd1e25f93327b8b2d5f199ffcdc23bfe4c9b97/broad/intervals/NIFTY50.csv"
FIRST = date(2023, 8, 1)
LAST = date(2026, 11, 30)
DAY = timedelta(days=1)


def intervals(rows):
    periods = []
    for r in rows:
        if r["symbol_at_entry"].startswith("DUMMY"):
            continue  # Temporary spin-off lines are not ordinary trading members.
        start = max(FIRST, date.fromisoformat(r["start"]))
        end = min(LAST, date.fromisoformat(r["end"]) - DAY if r["end"] else LAST)
        if start <= end:
            periods.append((r["current_symbol"], start, end))
    for n in range((LAST - FIRST).days + 1):
        day = FIRST + n * DAY
        names = [s for s, start, end in periods if start <= day <= end]
        if len(set(names)) != 50 or len(names) != 50:
            raise ValueError(f"Expected exactly 50 distinct regular stocks on {day}")
    return periods


if __name__ == "__main__":
    with urlopen(URL, timeout=15) as response:
        periods = intervals(
            csv.DictReader(response.read().decode("utf-8-sig").splitlines())
        )
    path = Path("data/nifty-history.csv")
    path.parent.mkdir(exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["symbol", "start", "end"])
        writer.writerows(periods)
    print(path, len(periods), "membership intervals", FIRST, LAST)
