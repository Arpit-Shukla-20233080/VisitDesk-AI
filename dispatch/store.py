"""Postgres owns capacity. MongoDB is an idempotent projection via an outbox."""

import os
from pathlib import Path

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pymongo import MongoClient

from .fixtures import BOOKINGS, STANDBY, TECHS

SQL = Path(__file__).resolve().parents[1] / "db"


def connect():
    return psycopg.connect(
        os.getenv(
            "DATABASE_URL", "postgresql://dispatch:demo@127.0.0.1:55439/dispatch"
        ),
        row_factory=dict_row,
        connect_timeout=5,
    )


def init(conn):
    conn.execute((SQL / "schema.sql").read_text())


def suppression(conn):
    return {
        row["id"].removeprefix("C-")
        for row in conn.execute("SELECT id FROM customers WHERE do_not_call")
    }


def document(run, case):
    return {
        "_id": run["batch"] + "-" + case["visit"],
        "visit": case["visit"],
        "day": run["day"],
        "batch": run["batch"],
        "transcript": case["log"],
        "extracted": case.get("details"),
        "sources": case.get("sources", []),
        "decision": {
            k: case[k]
            for k in (
                "status",
                "reason",
                "slot",
                "human",
                "priority",
                "action",
                "ticket",
                "alternatives",
                "reviewed",
                "resolution",
            )
            if k in case
        },
    }


def save(conn, run, *, interactive=False):
    # Replace the current mock day atomically. Previous event history stays append-only.
    day, batch = run["day"], run["batch"]
    conn.execute("SELECT pg_advisory_xact_lock(5712309)")
    if (
        not conn.execute(
            "INSERT INTO batches VALUES (%s,%s) ON CONFLICT DO NOTHING RETURNING id",
            (batch, day),
        ).fetchone()
        and not interactive
    ):
        return
    for t, name in TECHS.items():
        conn.execute(
            "INSERT INTO technicians VALUES (%s,%s) ON CONFLICT DO NOTHING", (t, name)
        )
    if interactive:
        # Snapshot replaces only this session's derived event rows. The original
        # transcript is retained and the outbox tracks the latest revision.
        conn.execute("DELETE FROM call_responses WHERE batch_id=%s", (batch,))
    names = {row[0]: row[1] for row in BOOKINGS + STANDBY}
    conn.execute("DELETE FROM schedule WHERE service_day=%s", (day,))
    for case in run["cases"]:
        v = case["visit"]
        dnc = case["status"] == "DO_NOT_CALL"
        cust = conn.execute(
            """INSERT INTO customers VALUES (%s,%s,%s) ON CONFLICT (id)
            DO UPDATE SET do_not_call=customers.do_not_call OR excluded.do_not_call
            RETURNING do_not_call""",
            ("C-" + v, names[v], dnc),
        ).fetchone()
        if cust["do_not_call"] and not dnc:
            raise ValueError("Suppression changed. Re-read consent before running.")
        conn.execute(
            """INSERT INTO visits VALUES (%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT(service_day,id) DO UPDATE SET status=excluded.status,reason=excluded.reason""",
            (
                day,
                v,
                "C-" + v,
                *case.get("original", [None, None]),
                case["status"],
                case["reason"],
            ),
        )
        for i, event in enumerate(case["log"]):
            if event["speaker"] != "customer":
                continue
            value = event["text"]
            kind = (
                "no_answer"
                if value is None
                else ("key" if value.isdigit() else "speech_or_text")
            )
            conn.execute(
                "INSERT INTO call_responses VALUES (%s,%s,%s,%s,%s)",
                (batch, v, i, kind, value),
            )
        if case["slot"]:
            conn.execute(
                "INSERT INTO schedule VALUES (%s,%s,%s,%s,%s)",
                (
                    day,
                    *case["slot"],
                    v,
                    case["status"] in ("CONFIRMED", "MOVED", "FILLED"),
                ),
            )
        if case["status"] == "PENDING":
            continue
        doc = document(run, case)
        conn.execute(
            """INSERT INTO outbox VALUES (%s,%s,false) ON CONFLICT (id) DO UPDATE
               SET payload=excluded.payload, delivered=false WHERE outbox.payload IS DISTINCT FROM excluded.payload""",
            (doc["_id"], Jsonb(doc)),
        )
    for pos, (v, _, windows, *_) in enumerate(STANDBY, 1):
        conn.execute(
            "INSERT INTO waiting_list VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING",
            (day, v, pos, windows),
        )


def flush(conn, collection):
    for row in conn.execute(
        "SELECT id,payload FROM outbox WHERE NOT delivered FOR UPDATE SKIP LOCKED"
    ):
        collection.replace_one({"_id": row["id"]}, row["payload"], upsert=True)
        conn.execute("UPDATE outbox SET delivered=true WHERE id=%s", (row["id"],))


def sync(batch=None):
    url = os.getenv("MONGO_URL", "mongodb://127.0.0.1:27039")
    with MongoClient(url, serverSelectionTimeoutMS=4000) as client, connect() as conn:
        calls = client.visitdesk.calls
        calls.create_index([("batch", 1), ("decision.human", 1)])
        flush(conn, calls)
        if not batch:
            return
        rows = conn.execute((SQL / "schedule.sql").read_text()).fetchall()
        humans = list(
            calls.find(
                {"batch": batch, "decision.human": True},
                {"_id": 0, "visit": 1, "decision.priority": 1, "decision.reason": 1},
            ).sort("decision.priority")
        )
        return {
            "schedule": rows,
            "handoffs": humans,
            "document": calls.find_one({"batch": batch, "visit": "V06"}),
            "responses": conn.execute(
                "SELECT visit_id,kind,response FROM call_responses WHERE batch_id=%s ORDER BY visit_id,turn",
                (batch,),
            ).fetchall(),
        }
