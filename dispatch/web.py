"""Single-user loopback sandbox. No filesystem or credentials served to the browser."""

import argparse
import copy
import json
import logging
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import RLock
from uuid import uuid4

from dotenv import load_dotenv
from langgraph.types import Command

from . import sessions
from .batch import allocate_standby, input_for
from .conversation import advance, move, new_call, options
from .fixtures import BOOKINGS, STANDBY, TECHS, WINDOWS, tomorrow
from .graph import ASK, MENU, build
from .language import ROOT, classify, make_rag

BOOK = {v[0]: v for v in BOOKINGS}


def reference():
    def read(path):
        return (ROOT / path).read_text(encoding="utf8")

    def tree(label):
        def visit(node, level=0):
            yield {
                "name": node["name"],
                "level": level,
                "type": node["run_type"],
                "error": node["error"],
            }
            for child in node["child_runs"]:
                yield from visit(child, level + 1)

        root = json.loads(read(f"evidence/{label}.json"))
        return {"id": root["id"], "spans": list(visit(root))}

    return dict(
        faq=json.loads(read("data/faq.json")),
        run=json.loads(read("evidence/run.json")),
        schema=read("db/schema.sql"),
        sql=read("db/schedule.sql"),
        mongo=read("db/handoffs.js").split("\n", 1)[1],
        traces=[tree(label) for label in ("success", "failed")],
        links=[
            line.split("](")[1].rstrip(")")
            for line in read("evidence/links.md").splitlines()
            if "](" in line
        ],
        bookings=BOOKINGS,
        standby=STANDBY,
        techs=TECHS,
        windows=WINDOWS,
        menu=MENU,
        ask=ASK,
    )


class Desk:
    def __init__(self, mode="local", storage=None):
        self.storage = storage
        self.revision = 0
        self.drafts = {}
        self.mode = mode
        self.graph = build(mode)
        self.rag = make_rag(mode)
        self.id = str(uuid4())
        self.day = tomorrow()
        self.results = {}
        self.claims = {v: [t, w] for v, _, t, w, *_ in BOOKINGS}
        self.freed = []
        if storage:
            sessions.start(self, storage)

    def state(self):
        return dict(
            day=self.day,
            mode=self.mode,
            results=self.results,
            session=self.id,
            revision=self.revision,
            drafts=self.drafts,
            storage=self.storage.label if self.storage else "Session only",
            offers={
                v: list(options(r, self.claims))
                for v, r in self.results.items()
                if r.get("action") == "reschedule" and r["status"] == "HOLD"
            },
        )

    def run(self, data):
        if data.get("session") != self.id:
            raise ValueError("Session changed. Refresh the page.")
        if data.get("revision", self.revision) != self.revision:
            raise ValueError("This tab is out of date. Refresh the page.")
        if data["action"] == "faq":
            return self._apply(data)
        if self.day != tomorrow() and data["action"] != "reset":
            raise ValueError("The service day changed. Start a new simulation.")
        before = copy.deepcopy(sessions.snapshot(self))
        try:
            self._apply(data)
            self.revision += 1
            if self.storage:
                self.storage.write(self, before)
        except Exception:
            sessions.restore(self, before)
            # Checkpoints may have advanced before a failed commit.
            self.graph = build(self.mode)
            raise
        return self.state()

    def _apply(self, data):
        action = data["action"]
        if action == "reset":
            storage = self.storage
            self.__init__(self.mode)
            self.storage = storage
            return self.state()
        if action == "fill":
            if set(self.results) != set(BOOK):
                raise ValueError("Finish all calls before filling the standby list.")
            for case in allocate_standby(self.claims, self.freed):
                self.results[case["visit"]] = case
            return self.state()
        v = data["visit"]
        if v not in BOOK:
            raise ValueError("Unknown visit")
        cfg = {"configurable": {"thread_id": self.id + v}}
        if action == "move":
            move(
                self.results[v],
                self.claims,
                self.freed,
                data["slot"],
                data.get("consent"),
            )
            if "W01" in self.results:
                # Preserve existing standby assignments. Offer a newly
                # released slot only to customers still waiting.
                for r in allocate_standby(
                    self.claims,
                    self.freed,
                    waiting={
                        k for k, x in self.results.items() if x["status"] == "WAITING"
                    },
                ):
                    self.results[r["visit"]] = r
            return
        if action == "ack":
            case = self.results[v]
            if case.get("action") == "suppressed" and not case.get("reviewed"):
                case["reviewed"] = True
                return
            if not case.get("ticket") or case.get("reviewed"):
                raise ValueError("No pending handoff")
            if not self.graph.get_state(cfg).next:
                # Reconstruct the interrupt from the committed decision only.
                # Never recontact the customer or rerun a model after a restart.
                self.graph.update_state(cfg, case, as_node="decision")
                self.graph.invoke(None, cfg)
            result = self.graph.invoke(Command(resume="acknowledge"), cfg)
            case["reviewed"] = result["reviewed"]
            return self.state()
        if v in self.results:
            raise ValueError("This simulated call already ended. Refresh to view it.")
        if action == "faq":
            question = data["question"]
            if isinstance(question, str) and classify(question) == "question":
                return self.rag.invoke(question)
            return {"source": None}
        extra = {}
        if action == "turn":
            draft = self.drafts.setdefault(v, new_call())
            extra = advance(draft, data["value"], self.rag)
            if extra is None:
                return
            extra["sources"] = [q["source"] for q in draft["faq"]]
            data = extra
        elif action != "call" or v in self.drafts:
            raise ValueError(
                "Finish the existing conversation using the call controls."
            )
        key, turns = data["key"], data["turns"]
        if (
            (key is not None and not isinstance(key, str))
            or not isinstance(turns, list)
            or len(turns) > 10
            or not all(isinstance(t, str) for t in turns)
        ):
            raise ValueError("Invalid conversation")
        payload = input_for(BOOK[v], self.claims)
        payload.update(key=key, turns=turns)
        payload.update(extra)
        result = self.graph.invoke(payload, cfg)
        paused = result.pop("__interrupt__", ())
        if paused:
            result["ticket"] = paused[0].value
        self.drafts.pop(v, None)
        for field in (
            "busy",
            "turns",
            "key",
            "prior",
            "facts",
            "ending",
            "ended_retry",
            "second_attempt",
        ):
            result.pop(field, None)
        if self.claims[v] != result["slot"]:
            self.freed.append(self.claims.pop(v))
            if result["slot"]:
                self.claims[v] = result["slot"]
        self.results[v] = result
        return self.state()


class Handler(BaseHTTPRequestHandler):
    def respond(self, data, status=200, mime="application/json"):
        if mime == "application/json":
            data = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/state":
            with self.server.lock:
                self.respond(self.server.desk.state())
        elif self.path == "/reference":
            self.respond(self.server.reference)
        elif self.path in ("/", "/desk.css", "/desk.js", "/views.js"):
            filename, mime = {
                "/": ("index.html", "text/html"),
                "/desk.js": ("desk.js", "text/javascript"),
                "/views.js": ("views.js", "text/javascript"),
                "/desk.css": ("desk.css", "text/css"),
            }[self.path]
            self.respond((ROOT / "ui" / filename).read_bytes(), mime=mime)
        else:
            self.send_error(404)

    def do_POST(self):
        if (
            self.path != "/action"
            or self.headers.get_content_type() != "application/json"
            or self.headers.get("Origin")
            != f"http://127.0.0.1:{self.server.server_port}"
        ):
            self.send_error(403)
            return
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 16384:
                raise ValueError("Invalid message length")
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError("Expected JSON object")
            with self.server.lock:
                self.respond(self.server.desk.run(data))
        except (KeyError, ValueError, TypeError) as exc:
            self.respond({"error": str(exc)}, 400)
        except Exception as exc:
            logging.error("Operation failed (%s)", type(exc).__name__)
            self.respond(
                {
                    "error": "Operation failed. Check the local services and reload the desk."
                },
                503,
            )


def server(port=8765, mode="local", storage=None):
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    srv.lock = RLock()
    srv.desk = Desk(mode, storage)
    srv.reference = reference()
    return srv


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="VisitDesk interactive simulator")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--model", choices=["local", "ollama"], default="local")
    p.add_argument(
        "--open", action="store_true", help="Open the local desk in your browser"
    )
    group = p.add_mutually_exclusive_group()
    group.add_argument(
        "--temporary", action="store_true", help="Discard this practice desk on exit"
    )
    group.add_argument(
        "--db", action="store_true", help="Use live PostgreSQL and MongoDB demo storage"
    )
    group.add_argument(
        "--session-file", type=Path, default=ROOT / "runtime" / "desk.sqlite3"
    )
    args = p.parse_args()
    load_dotenv()
    storage = (
        None
        if args.temporary
        else sessions.Databases()
        if args.db
        else sessions.Local(args.session_file)
    )
    with server(args.port, args.model, storage) as srv:
        print(
            f"VisitDesk on http://127.0.0.1:{srv.server_port} • Ctrl+C to stop",
            flush=True,
        )
        if args.open:
            import webbrowser

            webbrowser.open_new_tab(f"http://127.0.0.1:{srv.server_port}")
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass
