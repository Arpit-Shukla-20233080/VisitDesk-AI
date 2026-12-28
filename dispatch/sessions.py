"""One durable single-user mock desk, independent of the recorded demo batch."""

import json
import logging
import os
import sqlite3
from pathlib import Path

from .fixtures import BOOKINGS, STANDBY, tomorrow

log = logging.getLogger(__name__)


def snapshot(desk):
    return dict(
        session=desk.id,
        day=desk.day,
        results=desk.results,
        claims=desk.claims,
        freed=desk.freed,
        drafts=desk.drafts,
        revision=desk.revision,
    )


def restore(desk, saved):
    desk.id = saved["session"]
    for name in ("day", "claims", "freed", "results", "drafts", "revision"):
        setattr(desk, name, saved[name])


def version(row, previous):
    if bool(row) != bool(previous) or (
        row
        and previous
        and (row["session"], row["revision"])
        != (previous["session"], previous["revision"])
    ):
        raise ValueError("The desk changed in another window. Refresh before retrying.")


class Local:
    label = "Saved locally"

    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(exist_ok=True, parents=True)
        with sqlite3.connect(self.path) as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS desk(id INTEGER PRIMARY KEY, data TEXT NOT NULL)"
            )

    def read(self):
        with sqlite3.connect(self.path) as conn:
            row = conn.execute("SELECT data FROM desk WHERE id=1").fetchone()
            return json.loads(row[0]) if row else None

    def write(self, desk, previous):
        with sqlite3.connect(self.path) as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT data FROM desk WHERE id=1").fetchone()
            version(json.loads(row[0]) if row else None, previous)
            conn.execute(
                "INSERT OR REPLACE INTO desk VALUES(1,?)", (json.dumps(snapshot(desk)),)
            )


class Databases:
    """Postgres is authoritative. Mongo failure leaves a replayable outbox."""

    label = "PostgreSQL + MongoDB"

    def __init__(self, schema="desk_live"):
        from psycopg import sql

        from . import store

        self.schema = schema
        self.collection = schema + "_calls"
        self.search = sql.SQL("SET LOCAL search_path TO {}").format(
            sql.Identifier(schema)
        )
        with store.connect() as conn:
            conn.execute(
                sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(schema))
            )
            conn.execute(self.search)
            store.init(conn)
            conn.execute(
                "CREATE TABLE IF NOT EXISTS desk(id int PRIMARY KEY, data jsonb NOT NULL)"
            )
        self.flush()

    def read(self):
        from . import store

        with store.connect() as conn:
            conn.execute(self.search)
            row = conn.execute("SELECT data FROM desk WHERE id=1").fetchone()
            return row["data"] if row else None

    def write(self, desk, previous):
        from psycopg.types.json import Jsonb

        from . import store

        with store.connect() as conn:
            conn.execute(self.search)
            conn.execute("SELECT pg_advisory_xact_lock(5712310)")
            row = conn.execute("SELECT data FROM desk WHERE id=1 FOR UPDATE").fetchone()
            version(row["data"] if row else None, previous)
            conn.execute(
                "INSERT INTO desk VALUES(1,%s) ON CONFLICT(id) DO UPDATE SET data=excluded.data",
                (Jsonb(snapshot(desk)),),
            )
            if row and row["data"]["session"] != desk.id and not desk.results:
                # Reset is an explicit restart of the mock scenario. Never
                # touch batch tables or their independent suppression list.
                conn.execute("UPDATE customers SET do_not_call=false")
            cases = list(desk.results.values())
            for v, *_ in BOOKINGS + STANDBY:
                if v not in desk.results:
                    held = desk.claims.get(v)
                    cases.append(
                        dict(
                            visit=v,
                            status="PENDING",
                            slot=held,
                            original=held or [None, None],
                            log=desk.drafts.get(v, {}).get("messages", []),
                            human=False,
                            reason="Awaiting completion",
                        )
                    )
            store.save(
                conn, dict(batch=desk.id, day=desk.day, cases=cases), interactive=True
            )
        self.flush()

    def flush(self):
        from pymongo import MongoClient

        from . import store

        try:
            with store.connect() as conn:
                conn.execute(self.search)
                with MongoClient(
                    os.getenv("MONGO_URL", "mongodb://127.0.0.1:27039"),
                    serverSelectionTimeoutMS=1200,
                    socketTimeoutMS=3500,
                ) as client:
                    collection = client.visitdesk[self.collection]
                    collection.create_index([("batch", 1), ("decision.human", 1)])
                    store.flush(conn, collection)
            self.label = "PostgreSQL + MongoDB"
        except Exception as exc:
            self.label = "PostgreSQL · audit pending"
            log.warning(
                "Audit delivery pending (%s). Retry on next write or restart.",
                type(exc).__name__,
            )


def start(desk, storage):
    saved = storage.read()
    if saved and saved["day"] == tomorrow():
        restore(desk, saved)
    else:
        # An old day's bookings cannot silently become tomorrow's dispatches.
        if saved:
            for v, case in saved["results"].items():
                if case["status"] == "DO_NOT_CALL" and v in desk.claims:
                    desk.results[v] = dict(
                        visit=v,
                        action="suppressed",
                        status="DO_NOT_CALL",
                        human=True,
                        priority="normal",
                        reason="Stored opt-out. No new contact.",
                        log=[],
                        slot=desk.claims[v],
                        original=desk.claims[v],
                    )
        storage.write(desk, saved)
