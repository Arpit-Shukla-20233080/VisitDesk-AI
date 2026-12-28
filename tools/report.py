"""Build a standalone keyboard-accessible walkthrough from recorded evidence."""

import json
from html import escape as esc
from pathlib import Path

root = Path(__file__).resolve().parents[1]


def read(path):
    return (root / path).read_text(encoding="utf8")


def load(path):
    return json.loads(read(path))


r = load("evidence/run.json")
c = r["cases"]
db = r["database"]
ok = load("evidence/success.json")
bad = load("evidence/failed.json")


def panel(title, html, cls=""):
    return f'<article class="{cls}"><label>{title}</label>{html}</article>'


def code(text):
    return "<pre>" + esc(text) + "</pre>"


def pretty(obj):
    return code(json.dumps(obj, indent=2, ensure_ascii=False))


def quote(text):
    return f"<blockquote>{esc(text)}</blockquote>"


def tag(text, cls=""):
    return f'<strong class="{cls}">{esc(text)}</strong>'


def line(title, text):
    return f'<div class="line"><b>{title}</b><span>{esc(text)}</span></div>'


def pair(a, b):
    return f'<div class="pair">{a}{b}</div>'


def table(headers, rows):
    return (
        "<table><thead><tr>"
        + "".join("<th>" + x + "</th>" for x in headers)
        + "</tr></thead><tbody>"
        + "".join(
            "<tr>" + "".join("<td>" + x + "</td>" for x in row) + "</tr>"
            for row in rows
        )
        + "</tbody></table>"
    )


def case(i):
    x = c[i]
    answer = " → ".join(
        str(e["text"] if e["text"] is not None else "No answer")
        for e in x["log"]
        if e["speaker"] == "customer"
    )
    return panel(
        x["visit"] + "   /   " + x["status"],
        quote(answer) + "<p>" + esc(x["reason"]) + "</p>",
        "warn" if i == 5 else "",
    )


def grid(items):
    return '<div class="grid">' + "".join(items) + "</div>"


pages = []


def add(k, t, body, foot):
    pages.append((k, t, body, foot))


add(
    "Dispatch review",
    "Who will be home tomorrow?",
    '<div class="stats">'
    + "".join(
        f"<div><em>{v}</em>{k}</div>"
        for v, k in [
            (10, "booked visits"),
            (3, "technicians"),
            (4, "on standby"),
            (len(db["schedule"]), "ready to visit"),
        ]
    )
    + "</div>"
    + panel(
        "Recorded command",
        code("python -m dispatch --model ollama --db --out evidence/run.json")
        + f"<p>Service date &nbsp; {r['day']} &nbsp; · &nbsp; Asia/Kolkata &nbsp; · &nbsp; Mock data only</p>",
        "ink",
    ),
    "A text simulation with a local model, PostgreSQL and MongoDB.",
)
add(
    "LangGraph",
    "Three agents share one visit record",
    pair(
        panel(
            "V09   /   Calling agent",
            quote(c[8]["log"][0]["text"])
            + line("1", "Confirm and collect details")
            + line("2", "Cancel and release")
            + line("3", "Check a new window"),
        ),
        panel(
            "Conditional routing",
            line("01   Calling", "Record key, text or silence.")
            + line("02   Detail", "Collect details and answer questions.")
            + line("03   Decision", "Reserve, release, move or hold.")
            + line("↳   Human", "Pause the thread with interrupt()."),
            "ink",
        ),
    ),
    "Cancellation, silence and invalid keys go straight to the decision agent.",
)
v = c[8]
add(
    "LangChain   /   V09",
    "Neha confirms in Hindi",
    pair(
        panel(
            "Customer reply",
            quote(v["log"][-2]["text"])
            + "<p>My fridge isn’t cooling. Near the metro gate, between nine and eleven.</p>"
            + tag(v["reply"]),
        ),
        panel("Validated JSON   /   Qwen 2.5 · 3B", pretty(v["details"]), "ink"),
    ),
    "Direct quotes protect the problem and landmark. An explicit time range selects the slot.",
)
add(
    "Retrieval   /   P1",
    "An inspection fee is only one price",
    pair(
        panel(
            "V09   /   " + v["sources"][0] + " · Visit fee",
            quote(v["log"][4]["text"])
            + "<p>"
            + esc(v["log"][5]["text"])
            + "</p>"
            + tag("FAQ match"),
        ),
        panel(
            "V07   /   No supported quote",
            quote(c[6]["log"][-2]["text"])
            + "<p>"
            + esc(c[6]["reply"])
            + "</p>"
            + tag("Human review", "amber"),
        ),
    ),
    "Only an approved FAQ passage can supply a price. An unknown total triggers a handoff.",
)
add(
    "Cases   /   01–04",
    "A confirmation can change",
    grid([case(i) for i in range(4)]),
    "The second reply overrides the first key. Silence and uncertainty keep capacity on hold.",
)
add(
    "Cases   /   05–08",
    "Full slots, hazards and consent",
    grid([case(i) for i in range(4, 8)]),
    "V05 saw "
    + ", ".join(c[4]["alternatives"])
    + " at request time. V06 is urgent. Stored consent blocks calls to V08.",
)
add(
    "Decision agent",
    "Two openings go to standby customers",
    panel(
        "Compatible windows   /   Queue order",
        table(
            ["Customer", "Consented windows", "Placement", "Outcome"],
            [
                [name, win, tech, tag(x["status"], "amber" if not x["slot"] else "")]
                for x, name, win, tech in zip(
                    c[10:],
                    ["W01   Maya", "W02   Noor", "W03   Hari", "W04   Sara"],
                    ["16-18", "11-13 or 16-18", "11-13", "09-11"],
                    [
                        "Dev   ·   16-18   ·   V10 cancelled",
                        "Asha   ·   11-13   ·   V03 away",
                        "No eligible opening",
                        "No eligible opening",
                    ],
                    strict=True,
                )
            ],
        ),
    ),
    "Two originally empty windows stay outside the refill pool. Only released reservations qualify.",
)
add(
    "PostgreSQL   /   Schema",
    "Each technician takes one job per window",
    pair(
        panel(
            "Relational tables   /   Key fields",
            line("customers", "id · name · do_not_call")
            + line("visits", "day · id · customer · status · reason")
            + line("technicians", "id · name")
            + line("waiting_list", "day · visit · position · windows")
            + line("call_responses", "batch · visit · turn · kind · response")
            + line("batches / outbox", "run identity · delivery state"),
        ),
        panel(
            "db/schema.sql   /   Actual constraint",
            code(
                "CREATE TABLE"
                + read("db/schema.sql")
                .split("CREATE TABLE")[-2]
                .strip()
                .removeprefix("IF NOT EXISTS")
                .replace("CHECK (slot IN", "CHECK\n    (slot IN")
            ),
            "ink small",
        ),
    ),
    "A duplicate insert raised UniqueViolation. Holds and dispatchable jobs share the same capacity constraint.",
)
add(
    "PostgreSQL   /   Result",
    "Tomorrow’s dispatch list",
    panel("db/schedule.sql", code(read("db/schedule.sql").strip()), "ink query")
    + table(
        ["Technician", "Window", "Visit", "Customer", "Decision"],
        [
            [x[k] for k in ("technician", "slot", "visit", "customer")]
            + [tag(x["status"])]
            for x in db["schedule"]
        ],
    ),
    "Three jobs are ready. Seven protected holds stay off the technician list.",
)
doc = db["document"]
add(
    "MongoDB   /   Saved document",
    "Eight cases need a human",
    pair(
        panel(
            "V06   /   Projected fields",
            code(
                json.dumps(
                    {
                        "visit": doc["visit"],
                        "transcript": [doc["transcript"][-2]],
                        "extracted": {"intent": doc["extracted"]["intent"]},
                        "decision": {
                            k: doc["decision"][k] for k in ("human", "priority")
                        },
                    },
                    indent=2,
                )
                .replace("[\n    {", "[{")
                .replace("    }\n  ]", "  }]")
                .replace('{\n    "intent": "urgent"\n  }', '{"intent": "urgent"}')
            ),
            "ink small",
        ),
        panel(
            "visitdesk.calls",
            code(
                'db.calls.find(\n  { "decision.human": true },\n  { visit: 1, "decision.priority": 1 }\n).sort({ "decision.priority": 1 })'
            )
            + line("Immediate", "V06   ·   possible hazard")
            + line("Normal", " · ".join(x["visit"] for x in db["handoffs"][1:]))
            + "<p>Full records include turns, extracted JSON, source IDs and one-line reasons.</p>",
        ),
    ),
    "The saved batch contains 17 customer events across ten calls, including silence and the wrong digit.",
)


def count(node):
    return 1 + sum(count(x) for x in node["child_runs"])


add(
    "LangSmith   /   Run trees",
    "A valid call and a rejected event",
    pair(
        panel(
            "Success   /   " + str(count(ok)) + " spans",
            code(ok["id"])
            + line("Calling", "Key 1 received")
            + line("Detail", "FAQ retrieval → ChatOllama → JSON")
            + line("Decision", ok["outputs"]["reason"])
            + tag(ok["outputs"]["status"]),
        ),
        panel(
            "Failed   /   Negative contract test",
            code(bad["id"])
            + pretty({"key": bad["inputs"]["key"]})
            + "<p>"
            + esc(bad["error"])
            + "</p>"
            + tag("Rejected before scheduling", "amber"),
            "warn",
        ),
    ),
    "The failed input deliberately sends an object where a digit or null is required.",
)
add(
    "Platform integration",
    "The booking platform keeps control",
    pair(
        panel(
            "Event path",
            line("01   Read", "Fetch tomorrow’s visits and versions.")
            + line("02   Verify", "Authenticate each callback and deduplicate.")
            + line("03   Commit", "Write slot claims and the audit outbox together.")
            + line("04   Deliver", "Upsert documents and notify the review queue."),
        ),
        panel(
            "Review package",
            "<h2>185 tests passed</h2><p>Eight required cases, bilingual extraction, consent, collision rejection and audit replay.</p>"
            + line("10 examples", "data/training.jsonl")
            + line("Full evidence", "evidence/run.json"),
            "ink",
        ),
    ),
    "See the one-page integration design for API contracts, recovery steps and ownership.",
)
css = """
*{box-sizing:border-box}body{background:#101f30;color:#142f42;font:26px/1.4 'Segoe UI',sans-serif;margin:0;overflow:hidden}main{position:absolute;left:50%;top:50%;width:1600px;height:900px;background:#f2f5f4;padding:48px 76px;transform-origin:center}header,footer,.title,.stats{display:flex;justify-content:space-between;align-items:center}header{height:58px;border-bottom:2px solid #ccd9d8;padding-bottom:26px}header b{font-size:31px;letter-spacing:-1px}i{display:inline-block;width:27px;height:27px;background:#007c70;border-radius:9px 9px 9px 0;margin-right:10px}header span,label,th{font:700 20px 'Segoe UI';color:#007366;letter-spacing:1.6px;text-transform:uppercase}label{display:block;margin-bottom:20px}h1{font-size:59px;letter-spacing:-2px;margin:24px 0 30px;line-height:1.19}h2{font-size:57px;letter-spacing:-2px;margin:18px 0}section{height:546px;display:flex;flex-direction:column;gap:22px;justify-content:center}.pair,.grid{display:grid;grid-template-columns:1fr 1fr;gap:24px;height:100%}.grid{grid-template-rows:1fr 1fr}article,.stats{border:2px solid #dce5e2;background:white;border-radius:25px;padding:35px 38px;min-width:0}article{display:flex;flex-direction:column;justify-content:center}.ink{background:#112e41;color:#f1fbfa;border-color:#112e41}.ink label,.ink b,.ink pre{color:#8ce2cf}.warn{background:#fff4e7;border-color:#f4d6b6}.warn label{color:#964d24}.line{display:grid;grid-template-columns:32% auto;padding:16px 0;border-top:1px solid #829fa275;font-size:24px;gap:12px}.line b{letter-spacing:-.6px}.line span{font-size:23px}p{margin:15px 0;line-height:1.45}pre{font:24px/1.4 Consolas,'Nirmala UI',monospace;white-space:pre-wrap;overflow-wrap:anywhere;margin:6px 0 18px}.small pre{font-size:20px;line-height:1.27}.query{padding:22px 35px}.query pre{font-size:21px;line-height:1.2;margin:0}.query label{margin-bottom:10px}blockquote{font:600 35px/1.35 'Segoe UI','Nirmala UI';margin:8px 0 22px;letter-spacing:-.6px}.grid article{padding:24px 34px}.grid blockquote{font-size:30px;margin:0}.grid p{margin:9px 0 0;font-size:24px}.stats{padding:30px 60px 40px}.stats div{width:23%;border-left:2px solid #dce5e2;padding-left:34px}em{display:block;font:600 96px/1.23 'Segoe UI';letter-spacing:-5px;color:#007366}table{border-collapse:collapse;width:100%;text-align:left}td,th{padding:17px 12px;border-bottom:2px solid #dce5e2}section>table td,section>table th{padding:8px 13px;font-size:22px}strong{font-size:22px;border-radius:9px;background:#daf5ed;color:#006858;padding:7px 16px;display:inline-block;align-self:start;margin:9px 0}.amber{background:#ffe8c9;color:#86491f}td strong{margin:0}footer{position:absolute;left:76px;bottom:36px;right:76px;border-top:2px solid #ccd9d8;padding-top:22px;font-size:22px}button{border:0;font:600 26px 'Segoe UI';padding:7px 20px;border-radius:12px;color:white;background:#123044;cursor:pointer}button:hover{background:#007366}nav{display:flex;gap:12px}aside{display:flex;gap:7px;position:absolute;bottom:0;left:0;right:0}aside button{background:#ccdcda;flex:1;padding:5px;border-radius:0}aside .on{background:#008c79}
"""
html = (
    """<!doctype html><html lang="en"><meta charset="utf-8"><title>VisitDesk · Recorded workflow</title><style>"""
    + css
    + """</style><main></main><script>
const pages="""
    + json.dumps(pages, ensure_ascii=False).replace("</", "<\\/")
    + """;
const main=document.querySelector('main'); let i=0;
function fit(){main.style.transform='translate(-50%,-50%) scale('+Math.min(innerWidth/1600,innerHeight/900)+')'}
function show(n){i=(n+pages.length)%pages.length;let [k,t,b,f]=pages[i];
main.innerHTML='<header><b><i></i>VisitDesk</b><span>'+k+'</span><b>'+String(i+1).padStart(2,'0')+' / 12</b></header><h1>'+t+'</h1><section>'+b+'</section><footer>'+f+'<nav><button aria-label="Previous" onclick="show(i-1)">←</button><button aria-label="Next" onclick="show(i+1)">→</button></nav></footer><aside>'+pages.map((p,j)=>'<button title="'+p[0]+'" onclick="show('+j+')" class="'+(j<=i?'on':'')+'"></button>').join('')+'</aside>'}
onresize=fit; onkeydown=e=>{if(e.key=='ArrowRight')show(i+1);if(e.key=='ArrowLeft')show(i-1)}; fit();show(0)
</script></html>"""
)
(root / "evidence/walkthrough.html").write_text(html, encoding="utf8")
