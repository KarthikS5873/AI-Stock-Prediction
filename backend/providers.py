import csv
import io
import logging
import math
import re
import threading
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse

import httpx
import pandas as pd
import yfinance as yf
from defusedxml.ElementTree import fromstring

from db import Fund, Market, News, Session, now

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
        url, params=params, follow_redirects=True, timeout=10
    ).raise_for_status()


def constituents():
    def fetch():
        try:
            content = get(
                "https://www.niftyindices.com/IndexConstituent/ind_nifty50list.csv"
            ).text
        except httpx.HTTPError:
            content = get(
                "https://nsearchives.nseindia.com/content/indices/ind_nifty50list.csv"
            ).text
        rows = {
            r["Symbol"]: dict(
                symbol=r["Symbol"], name=r["Company Name"], sector=r["Industry"]
            )
            for r in csv.DictReader(io.StringIO(content))
            if r["Series"] == "EQ" and re.fullmatch(r"[A-Z0-9&.-]+", r["Symbol"])
        }
        if len(rows) != 50:
            raise ValueError()
        return list(rows.values())

    return cached(Market, "nifty", "NSE Indices", 86400, fetch)


def prices(symbol):
    def fetch():
        ticker = "^NSEI" if symbol == "^NSEI" else symbol + ".NS"
        df = yf.Ticker(ticker).history(
            period="2y", auto_adjust=False, timeout=10, raise_errors=True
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
        df = df[cols].dropna().sort_index()
        rows = {}
        for stamp, values in df.iterrows():
            day = stamp.date().isoformat()
            if (
                all(math.isfinite(v) for v in values)
                and min(values.iloc[:5]) > 0
                and values.Volume >= 0
                and values.High >= values.Low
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
        return list(rows.values())

    return cached(Market, "price:" + symbol, "Yahoo Finance", 3600, fetch)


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
