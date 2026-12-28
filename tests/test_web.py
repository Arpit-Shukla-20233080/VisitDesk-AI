"""Contracts used by the browser recording. These tests require no external services."""

import pytest

from dispatch.fixtures import BOOKINGS
from dispatch.web import Desk, reference


def invoke(desk, action, **fields):
    return desk.run(dict(session=desk.id, action=action, **fields))


def test_interactive_batch_matches_saved_outcomes():
    desk = Desk()
    # The film starts with the bilingual case, then handles the exceptions.
    for i in [8, *range(8), 9]:
        v, _, _, _, key, turns = BOOKINGS[i]
        invoke(desk, "call", visit=v, key=key, turns=turns)
    invoke(desk, "fill")
    for record in reference()["run"]["cases"]:
        current = desk.results[record["visit"]]
        for field in ["status", "slot", "reason", "human"]:
            assert current[field] == record[field]
    assert len(set(map(tuple, desk.claims.values()))) == 10
    with pytest.raises(ValueError):
        invoke(desk, "fill")


def test_incomplete_batch_cannot_refill():
    with pytest.raises(ValueError):
        invoke(Desk(), "fill")


def test_ticket_resume_preserves_block():
    desk = Desk()
    invoke(desk, "call", visit="V06", key="1", turns=["Burning smell in my washer"])
    invoke(desk, "ack", visit="V06")
    case = desk.results["V06"]
    assert case["reviewed"] and case["status"] == "URGENT"
    with pytest.raises(ValueError):
        invoke(desk, "ack", visit="V06")


def test_repeated_contact_and_stale_tab_rejected():
    desk = Desk()
    args = dict(visit="V08", key="Do not call me again", turns=[])
    invoke(desk, "call", **args)
    with pytest.raises(ValueError):
        invoke(desk, "call", **args)
    old = desk.id
    invoke(desk, "reset")
    with pytest.raises(ValueError):
        desk.run(dict(action="call", session=old, **args))
    assert not desk.results


def test_preview_answer_has_no_booking_side_effect():
    desk = Desk()
    assert (
        invoke(desk, "faq", visit="V09", question="What is the visit fee?")["source"]
        == "P1"
    )
    assert (
        invoke(desk, "faq", visit="V07", question="How much will the repair cost?")[
            "source"
        ]
        is None
    )
    assert not desk.results and not desk.freed
