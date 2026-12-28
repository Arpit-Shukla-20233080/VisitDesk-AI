"""Render the actual LangSmith span trees without a network connection."""

import json
from datetime import datetime
from html import escape
from pathlib import Path

folder = Path(__file__).resolve().parents[1] / "evidence"


def branch(span, depth=0):
    elapsed = (
        datetime.fromisoformat(span["end_time"])
        - datetime.fromisoformat(span["start_time"])
    ).total_seconds()
    nodes = "".join(branch(child, depth + 1) for child in span["child_runs"])
    info = json.dumps(
        {
            key: span[key]
            for key in (
                "id",
                "parent_run_id",
                "start_time",
                "end_time",
                "inputs",
                "outputs",
                "error",
            )
        },
        ensure_ascii=False,
        indent=2,
    )
    kind = "error" if span["error"] else "success"
    expanded = "open" if nodes else ""
    return f"""<details {expanded}>
    <summary class="{kind}">{escape(span["name"])} <em>{escape(span["run_type"])}</em>
    <span>{elapsed * 1000:.1f} ms</span></summary>
    <details class="io"><summary>Inspect input, output and error</summary>
    <pre>{escape(info)}</pre></details>{nodes}</details>"""


html = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>VisitDesk | LangSmith traces</title>
<style>
body{font:16px/1.5 system-ui;color:#153249;background:#f3f6f5;max-width:1120px;margin:32px auto;padding:0 20px}
section{background:white;border-radius:16px;padding:12px 28px 28px;margin-bottom:22px}
details{margin:8px 0 8px 18px;border-left:2px solid #d2e4dd;padding-left:10px}
summary{cursor:pointer;padding:6px 10px;overflow-wrap:anywhere;font-weight:600}
.success{color:#006a5b;background:#ebfaf4}.error{color:#a24021;background:#fff0ea}
em,span{font-size:13px;font-weight:400;margin-left:10px}span{float:right}
.io{font-size:14px;color:#435e6a}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#122e42;color:white;padding:18px;border-radius:12px}
a{color:#006a5b}code{overflow-wrap:anywhere}
</style><h1>VisitDesk &nbsp; / &nbsp; LangSmith</h1>
<p>Two exported RunTree records from the simulator. Expand any step to inspect what crossed the boundary.</p>
<p><a href="#success">Confirmed visit</a> &nbsp; · &nbsp; <a href="#failed">Rejected event</a></p>"""
for label, title, caption in [
    (
        "success",
        "Confirmed visit",
        "A price-list hit and Hindi reply reach the decision node.",
    ),
    (
        "failed",
        "Rejected event",
        "The calling node rejects an object in the key field before any booking change.",
    ),
]:
    span = json.loads((folder / f"{label}.json").read_text(encoding="utf8"))
    html += f'<section id="{label}"><h2>{title}</h2><p>{caption}</p><p><code>{span["trace_id"]}</code> · <a href="{label}.json">View JSON</a></p>{branch(span)}</section>'
(folder / "traces.html").write_text(html + "</html>", encoding="utf8")
