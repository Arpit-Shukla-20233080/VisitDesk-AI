import argparse
import json
from pathlib import Path

from dotenv import load_dotenv

from .batch import simulate
from .fixtures import BOOKINGS
from .graph import ASK, MENU


def main():
    load_dotenv()
    parser = argparse.ArgumentParser(description="VisitDesk | mock calls only")
    parser.add_argument("--model", choices=["local", "ollama"], default="local")
    parser.add_argument(
        "--db", action="store_true", help="Save to PostgreSQL and MongoDB"
    )
    parser.add_argument(
        "--flush",
        action="store_true",
        help="Redeliver pending audit documents and exit",
    )
    parser.add_argument(
        "--try-visit",
        choices=[x[0] for x in BOOKINGS],
        help="Override one mock conversation in memory",
    )
    parser.add_argument("--out", type=Path, default=Path("runtime/run.json"))
    args = parser.parse_args()
    if args.try_visit and args.db:
        parser.error("Interactive practice is in memory only")
    overrides = {}
    if args.try_visit:
        print(MENU)
        key = input("Key or phrase (Enter for no answer) > ").strip() or None
        turns = []
        if key in ("1", "3"):
            print(ASK)
            while line := input("Reply (Enter when done) > ").strip():
                turns.append(line)
        overrides[args.try_visit] = (key, turns)
    suppressed = set()
    if args.db or args.flush:
        from . import store

        with store.connect() as conn:
            store.init(conn)
            suppressed = store.suppression(conn)
        if args.flush:
            store.sync()
            return
    run = simulate(args.model, overrides, suppressed=suppressed)
    args.out.parent.mkdir(parents=True, exist_ok=True)

    def export():
        args.out.write_text(
            json.dumps(run, ensure_ascii=False, indent=2), encoding="utf8"
        )

    export()
    print("VisitDesk  | ", run["day"], run["batch"], args.model)
    for x in run["cases"]:
        if x["visit"] == args.try_visit:
            for event in x["log"]:
                print(event["speaker"], ">", event["text"])
            print(json.dumps(x.get("details"), ensure_ascii=False))
        print(
            x["visit"],
            x["status"].ljust(13),
            " ".join(x["slot"] or []).ljust(9),
            x["reason"],
        )
    if args.db:
        with store.connect() as conn:
            store.save(conn, run)
        run["database"] = store.sync(run["batch"])
        export()
        print(json.dumps(run["database"], ensure_ascii=False, indent=2))
    print("Saved", args.out)


if __name__ == "__main__":
    main()
