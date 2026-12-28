"""Opt in with TEST_DATABASES=1 against disposable demo services."""

import os
import uuid

import psycopg
import pytest
from pymongo import MongoClient

from dispatch import store
from dispatch.batch import simulate

pytestmark = pytest.mark.skipif(
    os.getenv("TEST_DATABASES") != "1", reason="requires PostgreSQL + MongoDB"
)


def test_database_constraints_and_replay():
    run = simulate()
    name = "test_" + uuid.uuid4().hex
    with (
        store.connect() as conn,
        MongoClient(os.getenv("MONGO_URL", "mongodb://127.0.0.1:27039")) as mongo,
    ):
        # Roll back the entire isolated test schema, including its DDL.
        with conn.transaction(force_rollback=True):
            conn.execute(f"CREATE SCHEMA {name}")
            conn.execute(f"SET LOCAL search_path TO {name}")
            store.init(conn)
            store.save(conn, run)
            store.save(conn, run)
            assert store.suppression(conn) == {"V08"}
            assert (
                conn.execute("SELECT count(*) AS n FROM call_responses").fetchone()["n"]
                == 17
            )
            assert (
                len(conn.execute((store.SQL / "schedule.sql").read_text()).fetchall())
                == 3
            )
            with pytest.raises(psycopg.errors.UniqueViolation), conn.transaction():
                conn.execute(
                    "INSERT INTO schedule VALUES (%s,'T3','09-11','V10',true)",
                    (run["day"],),
                )
            coll = mongo.visitdesk[name]
            try:

                class Offline:
                    def replace_one(self, *args, **kwargs):
                        raise ConnectionError()

                with pytest.raises(ConnectionError):
                    store.flush(conn, Offline())
                assert (
                    conn.execute(
                        "SELECT count(*) AS n FROM outbox WHERE NOT delivered"
                    ).fetchone()["n"]
                    == 14
                )
                store.flush(conn, coll)
                conn.execute("UPDATE outbox SET delivered=false")
                store.flush(conn, coll)
                assert coll.count_documents({}) == 14
                assert coll.count_documents({"decision.human": True}) == 8
                assert (
                    coll.find_one({"visit": "V06"})["decision"]["priority"]
                    == "immediate"
                )
            finally:
                coll.drop()
