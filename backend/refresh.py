import logging
import socket
import sys
from threading import Event

import providers
from db import Base, engine
from sqlalchemy import text


def refresh(stop):
    for fn in [
        providers.constituents,
        lambda: providers.prices("^NSEI"),
        providers.news,
        providers.amfi,
    ]:
        if stop.is_set():
            return
        result = fn()
        print(result["source"], result["status"], result["fetched"], flush=True)
        if fn == providers.constituents:
            stocks = result["data"] or []
    for row in stocks:
        feed = providers.prices(row["symbol"])
        print(row["symbol"], feed["status"], flush=True)
        if stop.wait(1):
            return


def run(stop, loop):
    with engine.connect() as conn, socket.socket() as guard:
        if engine.dialect.name == "sqlite":
            guard.bind(("127.0.0.1", 47892))
            Base.metadata.create_all(engine)
        elif not conn.scalar(text("SELECT pg_try_advisory_lock(192735)")):
            logging.info("Another market refresh worker holds the lock")
            return
        conn.commit()
        try:
            while not stop.is_set():
                try:
                    refresh(stop)
                except Exception:
                    if not loop:
                        raise
                    logging.exception("Market refresh failed")
                if not loop or stop.wait(600):
                    break
        finally:
            if engine.dialect.name == "postgresql":
                conn.execute(text("SELECT pg_advisory_unlock(192735)"))


if __name__ == "__main__":
    run(Event(), "--loop" in sys.argv)
