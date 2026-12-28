"""LangGraph call lifecycle. All slot mutations are deterministic."""

from typing import TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from .fixtures import TECHS, WINDOWS
from .language import classify, extractor, make_rag, parse_local, validated

MENU = "Press 1 to confirm tomorrow’s visit, 2 to cancel, 3 to reschedule."
ASK = "Please share the appliance problem, address landmark and preferred slot (09-11, 11-13, 14-16 or 16-18). हिंदी या English में बताएं।"


class State(TypedDict, total=False):
    visit: str
    original: list
    busy: list
    key: str | None
    turns: list[str]
    log: list
    action: str
    details: dict
    sources: list
    status: str
    reason: str
    reply: str
    slot: list | None
    human: bool
    priority: str
    alternatives: list
    reviewed: bool
    prior: list
    facts: list
    ending: bool
    ended_retry: bool
    second_attempt: bool


def say(log, speaker, text):
    log.append({"speaker": speaker, "text": text})


def calling(s):
    log = list(s.get("prior", []))
    if s.get("ending"):
        return dict(log=log, action="confirm" if s["key"] == "1" else "reschedule")
    if s.get("ended_retry"):
        return dict(log=log, action="wrong_key")
    if not log:
        say(log, "agent", MENU)
    key = s["key"]
    more = list(s["turns"])
    for attempt in range(1 if s.get("second_attempt") else 0, 2):
        say(log, "customer", key)
        if key is None:
            return dict(log=log, action="no_answer")
        if not isinstance(key, str):
            raise ValueError("Invalid webhook payload: key must be text or null")
        key = key.strip()
        intent = classify(key)
        if intent in ("opt_out", "urgent", "unavailable", "cancel", "question"):
            return dict(
                log=log, action=intent, key=key, details=parse_local(key).model_dump()
            )
        if key in ("1", "2", "3"):
            say(
                log,
                "agent",
                {
                    "1": "Thank you for confirming.",
                    "2": "I'll cancel tomorrow’s visit.",
                    "3": "Let's check a different time.",
                }[key],
            )
            return dict(
                log=log,
                action={"1": "confirm", "2": "cancel", "3": "reschedule"}[key],
                turns=more,
            )
        say(
            log,
            "agent",
            "That key isn't valid. " + MENU if not attempt else "That key isn't valid.",
        )
        if not more:
            break
        key = more.pop(0)
    return dict(log=log, action="wrong_key")


def collect(s, chain, rag):
    log = list(s["log"])
    sources = list(s.get("sources", []))
    replies = list(s.get("facts", []))
    if s["action"] == "question":
        turns = [s["key"]]
    else:
        if not s.get("ending"):
            say(log, "agent", ASK)
        turns = s["turns"]
    for turn in turns:
        if s["action"] != "question":
            say(log, "customer", turn)
        intent = classify(turn)
        if intent == "question":
            result = rag.invoke(turn)
            if result["source"] is None:
                return dict(
                    log=log,
                    action="unknown",
                    details=parse_local(turn).model_dump(),
                    sources=sources,
                )
            sources.append(result["source"])
            say(log, "agent", result["answer"])
            say(log, "agent", MENU if s["action"] == "question" else ASK)
            continue
        replies.append(turn)
        if intent in ("opt_out", "urgent", "unavailable", "cancel"):
            return dict(
                log=log,
                action=intent,
                details=parse_local(turn).model_dump(),
                sources=sources,
            )
    if s["action"] == "question":
        return dict(log=log, action="unconfirmed", sources=sources)
    reply = ", ".join(replies)
    try:
        details = validated(reply, chain) if reply else parse_local("")
    except Exception as exc:
        # Persist the raw reply for a dispatcher. Never schedule from a failed call.
        say(log, "system", "Extraction failed: " + type(exc).__name__)
        return dict(log=log, action="model_error", sources=sources)
    return dict(
        log=log,
        action=s["action"] if details.intent == "details" else details.intent,
        details=details.model_dump(),
        sources=sources,
    )


# status, review, internal reason, message (None means there was no connection)
OUTCOMES = {
    "wrong_key": (
        "HOLD",
        True,
        "Invalid key after menu prompt. No confirmation.",
        "We couldn't confirm. A dispatcher will review.",
    ),
    "no_answer": (
        "HOLD",
        True,
        "No answer. Check retry eligibility before dispatch.",
        None,
    ),
    "unavailable": (
        "RELEASED",
        True,
        "Customer withdrew availability. Arrange a new date.",
        "We won't visit tomorrow. A person will help rebook.",
    ),
    "cancel": (
        "CANCELLED",
        False,
        "Customer explicitly cancelled.",
        "Tomorrow’s visit is cancelled.",
    ),
    "urgent": (
        "URGENT",
        True,
        "Possible appliance hazard. Immediate human escalation.",
        "Please stop using the appliance and keep away. I'm escalating this immediately.",
    ),
    "opt_out": (
        "DO_NOT_CALL",
        True,
        "Suppress future calls. Verify booking without calling.",
        "Understood. We will not call again.",
    ),
    "unclear": (
        "HOLD",
        True,
        "Missing or ambiguous details. No time assumed.",
        "Please clarify the problem, landmark and exact two-hour slot with our dispatcher.",
    ),
    "unconfirmed": (
        "HOLD",
        True,
        "Question answered but no booking choice.",
        "A dispatcher will review your booking.",
    ),
    "unknown": (
        "HOLD",
        True,
        "No supported FAQ answer. Human quote required.",
        "I don't know from our FAQ or price list. I'll send your question to a human.",
    ),
    "model_error": (
        "HOLD",
        True,
        "Extraction failed. Review the saved message.",
        "I couldn't process your details. A dispatcher will review.",
    ),
}


def decide(s):
    action = s["action"]
    log = list(s["log"])
    original = s["original"]
    slot = original
    alternatives = []
    if action in OUTCOMES:
        status, human, reason, reply = OUTCOMES[action]
        if status in ("RELEASED", "CANCELLED"):
            slot = None
    else:
        requested = s["details"]["slot"]
        available = [[t, w] for w in WINDOWS for t in TECHS if [t, w] not in s["busy"]]
        match = next((x for x in available if x[1] == requested), None)
        if requested == original[1] and action == "confirm":
            status, human, reason, reply = (
                "CONFIRMED",
                False,
                "Confirmed with complete details.",
                f"Booked for tomorrow, {requested}.",
            )
        elif requested == original[1] or not match:
            alternatives = sorted({w for _, w in available if w != original[1]})
            status, human = "HOLD", True
            reason = (
                f"{requested} full. Original held for consent."
                if not match
                else "Same window requested for a move. Verify change."
            )
            reply = reason + (
                " Other times: "
                + ", ".join(alternatives)
                + ". Please choose with our dispatcher."
                if alternatives
                else " A dispatcher will assist."
            )
        else:
            slot = match
            status, human, reason, reply = (
                "MOVED",
                False,
                f"Requested {requested} available on {slot[0]}.",
                f"Moved to {requested} tomorrow.",
            )
    hazard = status == "URGENT"
    if status == "DO_NOT_CALL":
        from .policy import hazard_reported

        if hazard_reported(log[-1]["text"]):
            hazard = True
            reason = "Urgent hazard and opt-out. Escalate without calling."
            reply = "We will not call again. Please stop using the appliance and keep away. I'm escalating this immediately."
    if reply:
        say(log, "agent", reply)
    return dict(
        status=status,
        human=human,
        priority="immediate" if hazard else "normal",
        slot=slot,
        reason=reason,
        reply=reply,
        log=log,
        alternatives=alternatives,
    )


def handoff(s):
    ticket = {k: s[k] for k in ("visit", "priority", "reason", "status")}
    response = interrupt(ticket)
    if response != "acknowledge":
        raise ValueError("Dispatcher must explicitly acknowledge the ticket")
    return {"reviewed": True}


def build(mode="local", chain=None):
    chain = chain if chain is not None else extractor(mode)
    rag = make_rag(mode)
    graph = StateGraph(State)
    graph.add_node("calling", calling)
    graph.add_node("detail", lambda s: collect(s, chain, rag))
    graph.add_node("decision", decide)
    graph.add_node("human_handoff", handoff)
    graph.add_edge(START, "calling")
    graph.add_conditional_edges(
        "calling",
        lambda s: (
            "detail"
            if s["action"] in ("confirm", "reschedule", "question")
            else "decision"
        ),
        ["detail", "decision"],
    )
    graph.add_edge("detail", "decision")
    graph.add_conditional_edges(
        "decision",
        lambda s: "human_handoff" if s["human"] else END,
        ["human_handoff", END],
    )
    graph.add_edge("human_handoff", END)
    return graph.compile(checkpointer=InMemorySaver(), name="VisitDesk")
