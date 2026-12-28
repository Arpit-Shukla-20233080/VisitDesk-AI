from uuid import uuid4

from .fixtures import BOOKINGS, STANDBY, tomorrow
from .graph import build


def input_for(row, claims):
    visit, _, tech, window, key, turns = row
    return dict(
        visit=visit,
        original=[tech, window],
        busy=list(claims.values()),
        key=key,
        turns=turns,
    )


def simulate(mode="local", overrides=None, day=None, callbacks=None, suppressed=()):
    graph = build(mode)
    claims = {v: [t, w] for v, _, t, w, *_ in BOOKINGS}
    cases = []
    freed = []
    batch = str(uuid4())
    for row in BOOKINGS:
        visit = row[0]
        data = input_for(row, claims)
        if visit in suppressed:
            result = dict(
                visit=visit,
                slot=claims[visit],
                status="DO_NOT_CALL",
                human=True,
                priority="normal",
                reason="Stored opt-out. No new contact.",
                log=[],
                action="suppressed",
                original=claims[visit],
            )
        else:
            if overrides and visit in overrides:
                data["key"], data["turns"] = overrides[visit]
            cfg = {
                "configurable": {"thread_id": batch + "-" + visit},
                "callbacks": (callbacks or {}).get(visit, []),
            }
            result = graph.invoke(data, cfg)
            paused = result.pop("__interrupt__", ())
            if paused:
                result["ticket"] = paused[0].value
            for field in ("busy", "turns", "key"):
                result.pop(field, None)
        if claims[visit] != result["slot"]:
            freed.append(claims.pop(visit))
            if result["slot"]:
                claims[visit] = result["slot"]
        cases.append(result)
    cases.extend(allocate_standby(claims, freed))
    return dict(batch=batch, day=day or tomorrow(), mode=mode, cases=cases)


def allocate_standby(claims, freed, waiting=None):
    """Claim compatible releases in queue order after all moves are complete."""
    cases = []
    for visit, _, windows, problem, landmark in STANDBY:
        if waiting is not None and visit not in waiting:
            continue
        slot = next(
            (x for x in freed if x[1] in windows and x not in claims.values()), None
        )
        if slot:
            claims[visit] = slot
        cases.append(
            dict(
                visit=visit,
                slot=slot,
                status="FILLED" if slot else "WAITING",
                human=False,
                reason=f"First compatible release at {slot[1]}. Standby consent recorded."
                if slot
                else "No remaining release fits consented windows.",
                log=[],
                details=dict(
                    problem=problem,
                    landmark=landmark,
                    slot=slot[1] if slot else None,
                    intent="details",
                ),
            )
        )
    if len({tuple(x) for x in claims.values()}) != len(claims):
        raise RuntimeError("Conflicting slot claims")
    return cases
