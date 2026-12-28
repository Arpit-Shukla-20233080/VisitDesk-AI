"""Capture LangSmith RunTrees locally. Upload only on an explicit --publish."""

import argparse
import json
import os
import time
from datetime import datetime
from uuid import uuid4

from dotenv import load_dotenv
from langchain_core.tracers.run_collector import RunCollectorCallbackHandler
from langsmith import Client, tracing_context
from langsmith.run_trees import RunTree
from langsmith.utils import LangSmithNotFoundError

from .batch import input_for
from .fixtures import BOOKINGS
from .graph import build
from .language import ROOT

FOLDER = ROOT / "evidence"
FIELDS = (
    "id",
    "name",
    "trace_id",
    "dotted_order",
    "parent_run_id",
    "start_time",
    "end_time",
    "run_type",
    "inputs",
    "outputs",
    "error",
    "tags",
)


def serialize(run: RunTree):
    # Keep the useful span fields without machine paths, client settings or stack frames.
    d = {key: getattr(run, key) for key in FIELDS}
    if d["error"]:
        d["error"] = d["error"].split("Traceback")[0].split("\n")[0]
    d["child_runs"] = [serialize(r) for r in run.child_runs]
    return d


def values(obj):
    if hasattr(obj, "model_dump"):
        return obj.model_dump()
    return str(obj)


def record(mode):
    claims = {v: [t, w] for v, _, t, w, *_ in BOOKINGS}
    graph = build(mode)
    for label in ("success", "failed"):
        collector = RunCollectorCallbackHandler()
        data = input_for(BOOKINGS[8], claims)
        if label == "failed":
            # Negative contract test: a provider sends a nested object, not a digit.
            data.update(key={"digit": "1"}, turns=[])
        try:
            with tracing_context(enabled=False):
                graph.invoke(
                    data,
                    {
                        "callbacks": [collector],
                        "configurable": {"thread_id": str(uuid4())},
                    },
                )
        except ValueError as err:
            if label != "failed" or "Invalid webhook payload" not in str(err):
                raise
        run = collector.traced_runs[0]
        if label == "success" and (
            run.error or run.outputs.get("status") != "CONFIRMED"
        ):
            raise RuntimeError("Success run did not confirm. Check model availability.")
        if label == "failed" and not run.error:
            raise RuntimeError("Malformed input was accepted")
        path = FOLDER / f"{label}.json"
        path.write_text(
            json.dumps(serialize(run), default=values, ensure_ascii=False, indent=2),
            encoding="utf8",
        )
        print(label, run.id, run.error.splitlines()[0] if run.error else "CONFIRMED")


def flatten(span):
    yield {k: v for k, v in span.items() if k != "child_runs"}
    for child in span["child_runs"]:
        yield from flatten(child)


def publish():
    load_dotenv(ROOT / ".env")
    if not os.getenv("LANGSMITH_API_KEY"):
        raise SystemExit("Set LANGSMITH_API_KEY in .env")
    endpoint = os.getenv(
        "LANGSMITH_ENDPOINT", "https://api.smith.langchain.com"
    ).rstrip("/")
    # Supply the regional web host explicitly for SDK versions that default to US.
    web_url = endpoint.replace("api.smith.langchain.com", "smith.langchain.com")
    client = Client(
        api_url=endpoint,
        web_url=web_url,
        auto_batch_tracing=False,
        omit_traced_runtime_info=True,
    )
    links = []
    for label in ("success", "failed"):
        root = json.loads((FOLDER / f"{label}.json").read_text(encoding="utf8"))
        for span in flatten(root):
            for field in ("start_time", "end_time"):
                span[field] = datetime.fromisoformat(span[field])
            try:
                client.read_run(span["id"])
            except LangSmithNotFoundError:
                client.create_run(
                    **span,
                    project_name=os.getenv("LANGSMITH_PROJECT", "visitdesk-mock"),
                )
        for _ in range(12):
            try:
                saved = client.read_run(root["id"], load_child_runs=True)
                if len(saved.child_runs or []) == len(root["child_runs"]) and bool(
                    saved.error
                ) == bool(root["error"]):
                    break
            except LangSmithNotFoundError:
                pass
            time.sleep(2)
        else:
            raise RuntimeError("Trace not fully indexed. Retry --publish.")
        url = client.read_run_shared_link(root["id"]) or client.share_run(root["id"])
        links.append(f"- [{label.title()} trace]({url})")
        print(label, url)
    (FOLDER / "links.md").write_text(
        "# LangSmith\n\n" + "\n".join(links) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--model", choices=["local", "ollama"], default="ollama")
    p.add_argument("--publish", action="store_true")
    args = p.parse_args()
    publish() if args.publish else record(args.model)
