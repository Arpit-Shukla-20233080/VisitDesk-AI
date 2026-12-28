from copy import deepcopy

import pytest

from dispatch.fixtures import BOOKINGS
from dispatch.sessions import Local
from dispatch.web import Desk


def act(d, action, v="V05", **args):
    return d.run(dict(action=action, session=d.id, visit=v, **args))


def speak(d, *values, v="V05"):
    for value in values:
        act(d, "turn", v, value=value)


def held(d):
    speak(d, "1", "Actually, I will not be home", v="V03")
    speak(d, "3", "Fridge leaking, near City Park, 09-11")
    assert d.state()["offers"]["V05"] == ["11-13", "14-16"]


def test_context_survives_reload_and_questions(tmp_path):
    path = tmp_path / "desk.sqlite3"
    d = Desk(storage=Local(path))
    speak(d, "1", "My fridge is leaking")
    assert "landmark" in d.drafts["V05"]["messages"][-1]["text"]
    d = Desk(storage=Local(path))
    speak(d, "How much do you charge to come out?", "near City Park")
    assert "window" in d.drafts["V05"]["messages"][-1]["text"]
    speak(d, "4 to 6")
    r = d.results["V05"]
    assert r["sources"] == ["P1"] and r["status"] == "CONFIRMED"
    assert [e["text"] for e in r["log"] if e["speaker"] == "customer"] == [
        "1",
        "My fridge is leaking",
        "How much do you charge to come out?",
        "near City Park",
        "4 to 6",
    ]
    assert not d.drafts


def test_restart_resume_move(tmp_path):
    storage = Local(tmp_path / "desk")
    d = Desk(storage=storage)
    held(d)
    first = d.id
    d = Desk(storage=storage)
    act(d, "ack")
    assert d.results["V05"]["status"] == "HOLD"
    act(d, "move", slot="11-13", consent=True)
    d = Desk(storage=storage)
    assert d.id == first and d.claims["V05"] == ["T1", "11-13"]
    assert d.results["V05"]["resolution"]["previous"] == ["T1", "16-18"]
    assert d.results["V05"]["ticket"]["status"] == "HOLD"
    assert ["T1", "16-18"] in d.freed
    with pytest.raises(ValueError):
        act(d, "move", slot="14-16", consent=True)


@pytest.mark.parametrize(
    "slot,consent",
    [
        ("09-11", True),
        ("11-13", False),
        ("11-13", "yes"),
        ("16-18", True),
        ("25-27", True),
    ],
)
def test_consent_and_capacity(slot, consent):
    d = Desk()
    held(d)
    with pytest.raises(ValueError):
        act(d, "move", slot=slot, consent=consent)
    act(d, "ack")
    before = deepcopy(d.state())
    with pytest.raises(ValueError):
        act(d, "move", slot=slot, consent=consent)
    assert d.state() == before


def test_slot_taken_between_offer_and_decision():
    d = Desk()
    held(d)
    act(d, "ack")
    speak(d, "3", "AC broken, near market, 11-13", v="V01")
    with pytest.raises(ValueError):
        act(d, "move", slot="11-13", consent=True)
    assert d.claims["V05"] == ["T1", "16-18"]
    act(d, "move", slot="14-16", consent=True)
    assert d.claims["V05"] == ["T3", "14-16"]
    assert len({tuple(x) for x in d.claims.values()}) == len(d.claims)


def test_after_refill_preserves_standby():
    d = Desk()
    for v, _, _, _, k, turns in BOOKINGS:
        act(d, "call", v, key=k, turns=turns)
    act(d, "fill")
    act(d, "ack")
    before = deepcopy(d.results["W01"])
    with pytest.raises(ValueError):
        act(d, "move", slot="11-13", consent=True)
    act(d, "move", slot="14-16", consent=True)
    assert before == d.results["W01"]
    assert len({tuple(x) for x in d.claims.values()}) == len(d.claims)


def test_no_override_for_urgent_case():
    d = Desk()
    speak(d, "1", "Oven smoking")
    act(d, "ack")
    with pytest.raises(ValueError):
        act(d, "move", slot="11-13", consent=True)
    assert d.results["V05"]["status"] == "URGENT"


def test_vague_then_exact():
    d = Desk()
    speak(d, "3", "Come sometime after lunch, maybe")
    assert d.drafts["V05"]["asked"] == 1 and not d.results
    speak(d, "AC noisy, near station, 2 to 4")
    assert d.results["V05"]["status"] == "MOVED"


def test_hindi_steps():
    d = Desk()
    speak(d, "1", "पंखा बंद है", "बैंक के पास", "४ से ६ बजे")
    assert d.results["V05"]["status"] == "CONFIRMED"


def test_end_after_vague_time():
    d = Desk()
    speak(d, "1", "Come sometime after lunch, maybe", None)
    assert d.results["V05"]["status"] == "HOLD"
    assert d.results["V05"]["details"]["slot"] is None


def test_bounded_clarification():
    d = Desk()
    speak(d, "1", "maybe", "not sure", "perhaps", "sometime")
    assert d.results["V05"]["action"] == "unclear"


def test_hazard_interrupts_partial_reply():
    d = Desk()
    speak(d, "3", "fridge leaking", "near park", "stop calling my fridge is smoking")
    r = d.results["V05"]
    assert r["status"] == "DO_NOT_CALL" and r["priority"] == "immediate"


def test_first_turn_question_and_retry():
    d = Desk()
    speak(
        d, "How can I pay?", "7", "1", "My fridge is leaking near City Park from 4 to 6"
    )
    r = d.results["V05"]
    assert r["sources"] == ["F1"] and r["status"] == "CONFIRMED"
    assert [e["text"] for e in r["log"] if e["speaker"] == "customer"][:3] == [
        "How can I pay?",
        "7",
        "1",
    ]


def test_stale_and_rollback(tmp_path):
    s = Local(tmp_path / "demo")
    a, b = Desk(storage=s), Desk(storage=s)
    speak(a, "1")
    with pytest.raises(ValueError):
        speak(b, "2")
    assert not b.results
    with pytest.raises(ValueError):
        act(a, "turn", value="2", revision=0)
    assert Desk(storage=s).drafts == a.drafts


def test_refresh_does_not_erase_suppression(tmp_path):
    s = Local(tmp_path / "demo")
    d = Desk(storage=s)
    speak(d, "Please take me off your list")
    with pytest.raises(ValueError):
        speak(Desk(storage=s), "1")
    assert Desk(storage=s).results["V05"]["status"] == "DO_NOT_CALL"


def test_all_eight_turns_match_batch():
    d = Desk()
    for v, _, _, _, key, turns in BOOKINGS:
        speak(d, key, *turns, v=v)
        if v in d.drafts:
            speak(d, None, v=v)
    act(d, "fill")
    assert [d.results[row[0]]["status"] for row in BOOKINGS] == [
        "HOLD",
        "HOLD",
        "RELEASED",
        "HOLD",
        "HOLD",
        "URGENT",
        "HOLD",
        "DO_NOT_CALL",
        "CONFIRMED",
        "CANCELLED",
    ]
    assert d.results["V09"]["sources"] == ["P1"]


def test_day_rollover_preserves_only_opt_out(monkeypatch, tmp_path):
    import dispatch.sessions as sessions
    import dispatch.web as web

    store = Local(tmp_path / "sessions")
    d = Desk(storage=store)
    speak(d, "2", v="V01")
    speak(d, "Take me off your calling list", v="V08")
    monkeypatch.setattr(web, "tomorrow", lambda: "2099-03-02")
    monkeypatch.setattr(sessions, "tomorrow", lambda: "2099-03-02")
    later = Desk(storage=store)
    assert later.id != d.id and list(later.results) == ["V08"]
    assert later.results["V08"]["log"] == []
    with pytest.raises(ValueError):
        speak(later, "1", v="V08")


@pytest.mark.parametrize("where", ["City Park", "Railway Station", "सिटी पार्क"])
def test_bare_landmark_in_context(where):
    d = Desk()
    speak(d, "1", "My fridge is leaking", where, "4 to 6")
    r = d.results["V05"]
    assert r["status"] == "CONFIRMED" and r["details"]["landmark"] == where
    assert [q["text"] for q in r["log"] if q["speaker"] == "customer"] == [
        "1",
        "My fridge is leaking",
        where,
        "4 to 6",
    ]


def test_question_about_cancel_does_not_cancel():
    d = Desk()
    speak(d, "How can I cancel a visit?")
    assert not d.results and d.drafts["V05"]["faq"][0]["source"] == "F5"


def test_urgent_now_despite_saved_context():
    d = Desk()
    speak(d, "3", "My AC is noisy", "How do I pay?", "the plug is sparking")
    assert d.results["V05"]["priority"] == "immediate"
