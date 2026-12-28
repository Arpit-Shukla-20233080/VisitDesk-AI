"""Exercise a separate, random PostgreSQL schema and MongoDB collection."""

import os
from uuid import uuid4

import pytest
from psycopg import sql
from pymongo import MongoClient

from dispatch import store
from dispatch.sessions import Databases
from dispatch.web import Desk

pytestmark = pytest.mark.skipif(
    os.getenv("TEST_DATABASES") != "1", reason="requires disposable services"
)


def test_durable_handoff_and_replay(monkeypatch):
    schema = "test_desk_" + uuid4().hex
    uri = os.getenv("MONGO_URL", "mongodb://127.0.0.1:27039")
    with MongoClient(uri, serverSelectionTimeoutMS=4000) as client:
        try:
            backend = Databases(schema)
            d = Desk(storage=backend)

            def act(action, v="V05", **data):
                return d.run(dict(session=d.id, visit=v, action=action, **data))

            act("call", "V03", key="1", turns=["Actually, I will not be home"])
            act("turn", value="3")
            act("turn", value="My fridge is leaking")
            d = Desk(storage=Databases(schema))
            act("turn", value="near City Park")
            act("turn", value="9 to 11")
            d = Desk(storage=Databases(schema))
            act("ack")
            coll = client.visitdesk[backend.collection]
            doc = coll.find_one({"visit": "V05"})
            assert doc["decision"]["reviewed"] and doc["decision"]["status"] == "HOLD"
            with monkeypatch.context() as m:
                m.setenv("MONGO_URL", "mongodb://127.0.0.1:1")
                act("move", slot="11-13", consent=True)
                assert "pending" in d.storage.label
            d = Desk(storage=Databases(schema))
            assert d.results["V05"]["status"] == "MOVED"
            assert coll.count_documents({"visit": "V05"}) == 1
            doc = coll.find_one({"visit": "V05"})
            assert doc["decision"]["resolution"]["accepted"] == "11-13"
            assert doc["decision"]["ticket"]["status"] == "HOLD"
            assert doc["transcript"][-2]["speaker"] == "dispatcher"
            act("call", "V08", key="Remove me from your calling list", turns=[])
            with store.connect() as conn:
                conn.execute(backend.search)
                assert store.suppression(conn) == {"V08"}
                assert (
                    conn.execute(
                        "SELECT count(*) n FROM call_responses WHERE visit_id='V05'"
                    ).fetchone()["n"]
                    == 4
                )
                assert (
                    conn.execute(
                        "SELECT count(*) n FROM outbox WHERE NOT delivered"
                    ).fetchone()["n"]
                    == 0
                )
                ready = conn.execute(
                    (store.SQL / "schedule.sql").read_text()
                ).fetchall()
                assert [(x["visit"], x["slot"]) for x in ready] == [("V05", "11-13")]
        finally:
            with store.connect() as conn:
                conn.execute(
                    sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(
                        sql.Identifier(schema)
                    )
                )
            client.visitdesk[schema + "_calls"].drop()
