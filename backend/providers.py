import csv
import io
import json
import logging
import math
import re
import threading
import time
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from functools import lru_cache
from urllib.parse import quote, urlparse
from urllib.request import Request, urlopen

import httpx
import pandas as pd
import yfinance as yf
from db import Fund, Market, News, Session, now
from defusedxml.ElementTree import fromstring

yf.set_tz_cache_location("data/yfinance")

locks = [threading.Lock() for _ in range(97)]
health = {}
retry_after = {}


def cached(table, key, source, ttl, fetch):
    with locks[hash(key) % len(locks)], Session() as s:
        row = s.query(table).filter_by(key=key).first()

        def wrap(status):
            return dict(
                data=row.payload if row else None,
                source=source,
                status=status,
                fetched=row.fetched.replace(tzinfo=timezone.utc).isoformat()
                if row
                else None,
            )

        if (
            row
            and (now() - row.fetched.replace(tzinfo=timezone.utc)).total_seconds() < ttl
        ):
            return wrap("cached")
        s.rollback()
        if retry_after.get(key, 0) > time.monotonic():
            return wrap("stale" if row else "unavailable")
        for attempt in range(2):
            try:
                result = fetch()
                if key.startswith("price:") and row and result:
                    previous = row.payload
                    if (
                        result[-1]["date"] < previous[-1]["date"]
                        or len(result) < len(previous) * 0.95
                    ):
                        raise ValueError("Regressed market snapshot")
                if not result:
                    raise ValueError("empty")
                break
            except Exception as e:
                logging.warning("provider=%s error=%s", source, type(e).__name__)
                if attempt:
                    retry_after[key] = time.monotonic() + 60
                    health[source] = {"state": "failed", "at": now()}
                    return wrap("stale" if row else "unavailable")
                time.sleep(0.5)
        if not row:
            row = table(key=key, source=source)
            s.add(row)
        row.payload = result
        row.fetched = now()
        s.commit()
        health[source] = {"state": "ok", "at": now()}
        return wrap("retrieved")


def get(url, **params):
    return httpx.get(
        url,
        params=params,
        follow_redirects=True,
        timeout=8,
        headers={"User-Agent": "Mozilla/5.0"},
    ).raise_for_status()


def parse_constituents(content):
    rows = {}
    for r in csv.DictReader(io.StringIO(content.lstrip("\ufeff"))):
        symbol = (r.get("Symbol") or "").strip()
        if r.get("Series") == "EQ" and re.fullmatch(r"[A-Z0-9&-]{1,25}", symbol):
            rows[symbol] = dict(
                symbol=symbol, name=r["Company Name"], sector=r["Industry"]
            )
    if len(rows) != 50 or any(not r["name"] for r in rows.values()):
        raise ValueError("Incomplete NIFTY 50 list")
    return list(rows.values())


def constituents():
    def fetch():
        for url in (
            "https://nsearchives.nseindia.com/content/indices/ind_nifty50list.csv",
            "https://www.niftyindices.com/IndexConstituent/ind_nifty50list.csv",
        ):
            try:
                return parse_constituents(get(url).text)
            except (httpx.HTTPError, KeyError, ValueError, csv.Error):
                continue
        raise ValueError("No complete constituent list")

    return cached(Market, "nifty", "NSE Indices", 86400, fetch)


IST = timezone(timedelta(hours=5, minutes=30))


def completed(day):
    local = now().astimezone(IST)
    return day < local.date() or (day == local.date() and local.hour >= 16)


def benchmark_rows():
    feed = prices("^NSEI")
    rows = feed["data"]
    if feed["status"] == "stale" or not rows or not usable(rows):
        raise ValueError("Recent NIFTY sessions unavailable")
    dates = [row["date"] for row in rows]
    if dates != sorted(set(dates)) or any(
        (datetime.fromisoformat(b) - datetime.fromisoformat(a)).days > 7
        for a, b in zip(dates, dates[1:])
    ):
        raise ValueError("Incomplete index history")
    return rows


def calendar():
    return [row["date"] for row in benchmark_rows()]


def usable(rows):
    if not rows:
        return False
    day = datetime.fromisoformat(rows[-1]["date"]).date()
    return completed(day) and (now().astimezone(IST).date() - day).days <= 5


def chart(ticker):
    url = "https://query1.finance.yahoo.com/v8/finance/chart/" + quote(ticker, safe="")
    req = Request(
        url + "?interval=1d&range=5y&events=div%2Csplits",
        headers={"User-Agent": "Mozilla/5.0"},
    )
    with urlopen(req, timeout=10) as response:
        result = json.load(response)["chart"]["result"][0]
    if result["meta"]["symbol"] != ticker:
        raise ValueError("Unexpected symbol")
    fields = result["indicators"]
    index = pd.to_datetime(result["timestamp"], unit="s", utc=True).tz_convert(IST)
    df = pd.DataFrame(fields["quote"][0], index=index).rename(columns=str.title)
    df["Adj Close"] = fields["adjclose"][0]["adjclose"]
    for event, column in (("dividends", "Dividends"), ("splits", "Stock Splits")):
        events = result.get("events", {}).get(event, {}).values()
        actions = {
            datetime.fromtimestamp(e["date"], IST).date(): e["amount"]
            if event == "dividends"
            else e["numerator"] / e["denominator"]
            for e in events
        }
        df[column] = [actions.get(day, 0) for day in index.date]
    return df


@lru_cache(maxsize=3)
def daily_equities(day):
    stamp = day.strftime("%d%m%Y")
    url = f"https://nsearchives.nseindia.com/products/content/sec_bhavdata_full_{stamp}.csv"
    with urlopen(
        Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=8
    ) as response:
        content = response.read().decode("utf-8-sig")
    return {
        row["SYMBOL"]: row
        for row in csv.DictReader(io.StringIO(content), skipinitialspace=True)
        if row["SERIES"] == "EQ" and row["DATE1"].strip() == day.strftime("%d-%b-%Y")
    }


def official_close(symbol, day, previous):
    # Only a terminal close can use the unadjusted price as the adjustment anchor.
    row = daily_equities(day)[symbol]
    if not (
        math.isclose(float(row["PREV_CLOSE"]), previous["close"], abs_tol=0.005)
        and math.isclose(previous["close"], previous["adjusted"], abs_tol=0.005)
    ):
        return None
    opening, high, low, close, volume = [
        float(row[k])
        for k in (
            "OPEN_PRICE",
            "HIGH_PRICE",
            "LOW_PRICE",
            "CLOSE_PRICE",
            "TTL_TRD_QNTY",
        )
    ]
    if not (
        all(map(math.isfinite, [opening, high, low, close, volume]))
        and 0 < low <= min(opening, close) <= max(opening, close) <= high
        and volume > 0
    ):
        return None
    return dict(
        date=day.isoformat(),
        open=opening,
        high=high,
        low=low,
        close=close,
        adjusted=close,
        volume=volume,
        source="NSE bhavcopy",
    )


def prices(symbol, refresh=False):
    def fetch():
        ticker = "^NSEI" if symbol == "^NSEI" else symbol + ".NS"
        try:
            df = chart(ticker)
        except (OSError, KeyError, IndexError, ValueError, TypeError):
            df = yf.Ticker(ticker).history(
                period="5y", auto_adjust=False, timeout=10, raise_errors=True
            )
        cols = [
            "Open",
            "High",
            "Low",
            "Close",
            "Adj Close",
            "Volume",
            "Dividends",
            "Stock Splits",
        ]
        df_original = df
        sessions = [stamp for stamp in df.sort_index().index if completed(stamp.date())]
        df = df[cols].dropna().sort_index()
        rows = {}
        for stamp, values in df.iterrows():
            day = stamp.date().isoformat()
            if (
                completed(stamp.date())
                and all(math.isfinite(v) for v in values)
                and min(values.iloc[:5]) > 0
                and values.Volume >= 0
                and values.High >= max(values.Open, values.Close)
                and values.Low <= min(values.Open, values.Close)
            ):
                rows[day] = dict(
                    date=day,
                    **dict(
                        zip(
                            [
                                "open",
                                "high",
                                "low",
                                "close",
                                "adjusted",
                                "volume",
                                "dividend",
                                "split",
                            ],
                            map(float, values),
                        )
                    ),
                )
        history = list(rows.values())
        if (
            symbol != "^NSEI"
            and len(sessions) >= 2
            and history
            and history[-1]["date"] == sessions[-2].date().isoformat()
            and pd.isna(df_original.loc[sessions[-1], "Close"])
        ):
            try:
                extra = official_close(symbol, sessions[-1].date(), history[-1])
                if extra:
                    history.append(extra)
            except (KeyError, OSError, ValueError, csv.Error):
                logging.warning("NSE daily close unavailable for %s", symbol)
        return history

    feed = cached(
        Market, "price:" + symbol, "Yahoo Finance", 0 if refresh else 3600, fetch
    )
    if feed["data"] and feed["data"][-1].get("source"):
        feed["source"] += " + " + feed["data"][-1]["source"]
    return feed


def statements(symbol):
    fields = {
        "annualTotalRevenue": "Revenue",
        "annualNetIncome": "Net income",
        "annualBasicEPS": "Basic EPS",
        "annualTotalDebt": "Debt",
        "annualStockholdersEquity": "Equity",
    }

    def fetch():
        ticker = symbol + ".NS"
        end = int(time.time())
        url = "https://query1.finance.yahoo.com/ws/fundamentals-timeseries/v1/finance/timeseries/"
        data = get(
            url + quote(ticker, safe=""),
            symbol=ticker,
            type=",".join(fields),
            period1=end - 730 * 86400,
            period2=end,
        ).json()
        values = []
        for entry in data["timeseries"]["result"]:
            if ticker not in entry["meta"]["symbol"]:
                continue
            for key, label in fields.items():
                reports = [
                    r
                    for r in entry.get(key, [])
                    if r
                    and r.get("currencyCode")
                    and r.get("periodType") == "12M"
                    and r.get("asOfDate")
                    and isinstance(r.get("reportedValue", {}).get("raw"), (int, float))
                    and math.isfinite(r["reportedValue"]["raw"])
                ]
                if reports:
                    r = max(reports, key=lambda report: report["asOfDate"])
                    values.append(
                        dict(
                            label=label,
                            date=r["asOfDate"],
                            currency=r["currencyCode"],
                            value=r["reportedValue"]["raw"],
                        )
                    )
        return values

    return cached(Market, "statements:" + symbol, "Yahoo Finance", 86400, fetch)


def fundamentals(symbol):
    def fetch():
        info = yf.Ticker(symbol + ".NS").get_info()
        return {
            k: info[k]
            for k in ["marketCap", "trailingPE", "priceToBook", "dividendYield"]
            if isinstance(info.get(k), (int, float)) and math.isfinite(info[k])
        }

    return cached(Market, "info:" + symbol, "Yahoo Finance", 86400, fetch)


def summary(rows):
    series = pd.Series([r["adjusted"] for r in rows])
    return dict(
        price=rows[-1]["close"],
        date=rows[-1]["date"],
        change=float(series.pct_change().iloc[-1]) if len(rows) > 1 else None,
        volatility=float(series.pct_change().tail(60).std() * 252**0.5)
        if len(rows) > 60
        else None,
        sma20=float(series.tail(20).mean()) if len(rows) >= 20 else None,
    )


def amfi():
    def fetch():
        result = {}
        for line in (
            get("https://portal.amfiindia.com/spages/NAVAll.txt")
            .content.decode("cp1252", errors="replace")
            .splitlines()
        ):
            fields = line.split(";")
            if len(fields) not in (6, 8) or not fields[0].isdigit():
                continue
            try:
                nav = float(fields[-2])
                day = datetime.strptime(fields[-1].strip(), "%d-%b-%Y").date()
                if math.isfinite(nav) and nav > 0:
                    result[fields[0]] = dict(
                        code=fields[0],
                        name=" · ".join(filter(None, fields[3:-2])),
                        nav=nav,
                        date=str(day),
                    )
            except ValueError:
                continue
        return list(result.values())

    return cached(Fund, "amfi", "AMFI", 21600, fetch)


def fund(code):
    def fetch():
        raw = get("https://api.mfapi.in/mf/" + code).json()
        meta = raw["meta"]
        if str(meta["scheme_code"]) != code:
            raise ValueError()
        rows = {}
        for r in raw["data"]:
            try:
                day = datetime.strptime(r["date"], "%d-%m-%Y").date()
                nav = float(r["nav"])
                if math.isfinite(nav) and nav > 0:
                    rows[day] = nav
            except (KeyError, TypeError, ValueError):
                continue
        series = pd.Series(rows, dtype=float).sort_index()
        last = series.index[-1]

        def trailing(days):
            past = series[series.index <= last - pd.Timedelta(days=days)]
            if past.empty or (last - past.index[-1]).days > days + 10:
                return None
            return float(series.iloc[-1] / past.iloc[-1] - 1)

        return dict(
            code=code,
            name=meta["scheme_name"],
            category=meta.get("scheme_category"),
            house=meta.get("fund_house"),
            nav=series.iloc[-1],
            date=str(last),
            month=trailing(30),
            year=trailing(365),
            volatility=float(series.pct_change().tail(252).std() * 252**0.5)
            if len(series) >= 61
            else None,
            history=[{"date": str(d), "nav": n} for d, n in series.items()],
        )

    return cached(Fund, "mf:" + code, "MFAPI.in", 21600, fetch)


def sentiment(title):
    words = set(re.findall("[a-z]+", title.lower()))
    return len(
        words
        & set("rise rises gain gains rally profit growth surge jumps record".split())
    ) - len(words & set("fall falls loss losses slump crash decline drops cut".split()))


def news(symbol="NIFTY"):
    def fetch():
        xml = get(
            "https://news.google.com/rss/search",
            q=symbol + " India stock market when:7d",
            hl="en-IN",
            gl="IN",
            ceid="IN:en",
        ).content
        stories = {}
        for item in fromstring(xml).findall(".//item"):
            title = item.findtext("title")
            link = item.findtext("link")
            if not title or not link or urlparse(link).scheme != "https":
                continue
            try:
                published = parsedate_to_datetime(item.findtext("pubDate")).isoformat()
            except (TypeError, ValueError):
                continue
            stories[link] = dict(
                title=title, link=link, published=published, score=sentiment(title)
            )
            if len(stories) >= 10:
                break
        return list(stories.values())

    return cached(News, "news:" + symbol, "Google News RSS", 900, fetch)
