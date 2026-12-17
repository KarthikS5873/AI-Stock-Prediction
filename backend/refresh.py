import socket
import sys
import time

from sqlalchemy import text

import providers
from db import Base, engine


def refresh():
    for fn in [
        providers.constituents,
        lambda: providers.prices("^NSEI"),
        providers.news,
        providers.amfi,
    ]:
        result = fn()
        print(result["source"], result["status"], result["fetched"], flush=True)
        if fn == providers.constituents:
            stocks = result["data"] or []
    for row in stocks:
        feed = providers.prices(row["symbol"])
        print(row["symbol"], feed["status"], flush=True)
        time.sleep(2)


if __name__ == "__main__":
    with engine.connect() as conn, socket.socket() as guard:
        if engine.dialect.name == "sqlite":
            guard.bind(("127.0.0.1", 47892))
            Base.metadata.create_all(engine)
        elif not conn.scalar(text("SELECT pg_try_advisory_lock(192735)")):
            sys.exit("Already refreshing")
        conn.commit()
        while True:
            refresh()
            if "--loop" not in sys.argv:
                break
            time.sleep(3600)
