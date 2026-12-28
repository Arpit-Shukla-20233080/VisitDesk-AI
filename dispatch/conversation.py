"""Server-owned partial turns. Only the graph can commit a booking decision."""

import re

from .graph import ASK, MENU, say
from .language import classify, parse_local


def new_call():
    return dict(
        key=None,
        first=None,
        turns=[],
        retry=False,
        faq=[],
        facts=[],
        asked=0,
        messages=[{"speaker": "agent", "text": MENU}],
    )


def clarification(details):
    if not details.problem:
        return "What is wrong with the appliance? / उपकरण में क्या समस्या है?"
    if not details.landmark:
        return "What landmark is nearby? / पास में कौन सी पहचान है?"
    return "Which exact window works tomorrow? / कल कौन सा समय ठीक है? 09-11, 11-13, 14-16 or 16-18."


def advance(d, value, rag):
    """Return the graph input at a terminal turn, or None for another reply."""
    if value is not None and (
        not isinstance(value, str) or not value.strip() or len(value) > 400
    ):
        raise ValueError("Enter a reply of at most 400 characters.")
    log = d["messages"]
    intent = classify(value or "")
    if value is not None and intent == "question" and len(d["faq"]) < 6:
        hit = rag.invoke(value)
        if hit["source"]:
            if d["key"]:
                d["turns"].append(value)
            d["faq"].append({**hit, "question": value})
            say(log, "customer", value)
            say(log, "agent", hit["answer"])
            say(
                log,
                "agent",
                clarification(parse_local(", ".join(d["facts"])))
                if d["facts"]
                else ASK
                if d["key"]
                else MENU,
            )
            return None
    if not d["key"]:
        if value in ("1", "3"):
            d["key"] = value
            say(log, "customer", value)
            say(
                log,
                "agent",
                "Thank you for confirming."
                if value == "1"
                else "Let's check a different time.",
            )
            say(log, "agent", ASK)
            return None
        if value and len(value) == 1 and value in "0456789*#" and not d["retry"]:
            d.update(first=value, retry=True)
            say(log, "customer", value)
            say(log, "agent", "That key isn't valid. " + MENU)
            return None
        if d["retry"] and value is None:
            return dict(key=d["first"], turns=[], prior=log, ended_retry=True)
        if not d["retry"] and not d["faq"]:
            return dict(key=value, turns=[])
        return dict(key=value, turns=[], prior=log, second_attempt=d["retry"])
    # A safety event or withdrawal must reach the graph before a follow-up.
    if value and intent in ("details", "unclear") and d["asked"] < 3:
        prior = d.get("partial") or {}
        # A named landmark can be the entire answer to a direct question.
        if (
            prior.get("problem")
            and not prior.get("landmark")
            and intent == "details"
            and not parse_local(value).landmark
            and re.fullmatch(
                r"[\w\u0900-\u097f .'-]{1,68}(?:park|tower|mall|gate|station|temple|hospital|market|school|बाज़ार|बाजार|पार्क|मंदिर|गेट|स्टेशन)",
                value.strip(),
                re.I,
            )
        ):
            d["facts"].append("near " + value)
            say(log, "customer", value)
            value = None
        combined = parse_local(", ".join([*d["facts"], *([value] if value else [])]))
        if combined.intent == "unclear":
            if intent == "details":
                if value is not None:
                    d["facts"].append(value)
            else:
                # Do not assume a previous preference still applies after a correction.
                d["facts"] = []
            d["partial"] = parse_local(", ".join(d["facts"])).model_dump()
            d["asked"] += 1
            if value is not None:
                d["turns"].append(value)
                say(log, "customer", value)
            say(
                log,
                "agent",
                clarification(combined)
                if intent == "details"
                else "Please confirm the problem, landmark and exact time for tomorrow, or end the call for dispatcher review.",
            )
            return None
    return dict(
        key=d["key"],
        turns=[] if value is None else [value],
        prior=log,
        facts=d["facts"],
        ending=True,
    )


def options(case, claims):
    from .fixtures import TECHS

    available = {}
    for window in case.get("alternatives", []):
        for tech in TECHS:
            if [tech, window] not in claims.values():
                available[window] = tech
                break
    return available


def move(case, claims, freed, choice, consent):
    """Caller holds the session lock. Never reuse the earlier capacity check."""
    if (
        case.get("action") != "reschedule"
        or case["status"] != "HOLD"
        or not case.get("reviewed")
    ):
        raise ValueError("Acknowledge a held reschedule first.")
    if consent is not True:
        raise ValueError("The customer must accept the exact window.")
    available = options(case, claims)
    if not isinstance(choice, str) or choice not in available:
        raise ValueError(
            "Window unavailable. Refresh the schedule before asking again."
        )
    old = claims[case["visit"]]
    if old != case["original"]:
        raise ValueError("This booking changed. Refresh the page.")
    new = [available[choice], choice]
    freed.append(old)
    claims[case["visit"]] = new
    say(
        case["log"],
        "dispatcher",
        f"Customer accepted {choice} tomorrow. Capacity rechecked.",
    )
    reply = f"Moved to {choice} tomorrow."
    say(case["log"], "agent", reply)
    case.update(
        slot=new,
        status="MOVED",
        human=False,
        reply=reply,
        action="resolved",
        resolution={"accepted": choice, "previous": old, "assigned": new},
        reason=f"Dispatcher recorded consent for {choice}. Original window released.",
    )
