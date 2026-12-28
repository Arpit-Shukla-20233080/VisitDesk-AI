"""Regression matrix for the review failures and independent paraphrases."""

import pytest

from dispatch.language import make_rag, parse_local, window
from dispatch.policy import classify
from dispatch.web import Desk


@pytest.mark.parametrize(
    "reply,expected",
    [
        ("My fridge is smoking, near City Park, 4 to 6", "URGENT"),
        (
            "The fridge is leaking, near City Park, 4 to 6, but I cannot be there tomorrow",
            "RELEASED",
        ),
        (
            "My fridge is leaking, near City Park, 4 to 6. Please take me off your calling list",
            "DO_NOT_CALL",
        ),
        ("My fridge is leaking, near City Park, 4 to 6 next month", "HOLD"),
        ("My fridge is leaking near City Park from 4 to 6", "CONFIRMED"),
        ("फ्रिज खराब है, बाजार के पास, ४ से ६ बजे", "CONFIRMED"),
        ("Washer not working, by Blue Tower, 4 pm to 6 pm", "CONFIRMED"),
        ("Fridge leaking, near City Park, 4 to 6 but I might be away", "HOLD"),
        ("Fridge leaking, near City Park, 4 to 6 tomorrow or 2 to 4", "HOLD"),
        ("I don't want to cancel my visit", "HOLD"),
        ("I am away tomorrow", "RELEASED"),
        ("I won't be at home", "RELEASED"),
        ("The washer is smoking, stop calling me", "DO_NOT_CALL"),
        ("Can I cancel my visit?", "HOLD"),
        ("I need to cancel if my train is late", "HOLD"),
        ("I would like to cancel tomorrow's visit", "CANCELLED"),
        ("मुझे फोन मत करना", "DO_NOT_CALL"),
        ("कल मैं घर पर नहीं रहूँगा", "RELEASED"),
        ("फ्रिज से धुआँ आ रहा है", "URGENT"),
        ("My oven is on fire!", "URGENT"),
    ],
)
def test_unscripted_decision(reply, expected):
    d = Desk()
    d.run(dict(action="call", session=d.id, visit="V05", key="1", turns=[reply]))
    r = d.results["V05"]
    assert r["status"] == expected
    if expected in ("URGENT", "DO_NOT_CALL", "HOLD"):
        assert r["human"] and r["slot"] == ["T1", "16-18"]
    if "smoking" in reply:
        assert r["priority"] == "immediate"


@pytest.mark.parametrize(
    "text",
    [
        "do not contact me again",
        "please don’t call this number",
        "stop ringing my phone",
        "no further calls please",
        "please unsubscribe me",
        "take me off your list",
        "remove my number from your database",
        "I do not want to receive calls",
        "please stop phoning",
        "never phone me again",
        "opt me out of calls",
        "मुझे कॉल मत कीजिए",
        "फोन न करना",
        "कॉल बंद करो",
        "call mat karna",
    ],
)
def test_suppression(text):
    assert classify(text) == "opt_out"


@pytest.mark.parametrize(
    "text",
    [
        "black smoke",
        "gas is leaking",
        "I can smell gas",
        "the plug sparks",
        "the cable is sparking",
        "the oven is overheating",
        "I got an electric shock",
        "burnt plastic smell",
        "live wire exposed",
        "there are flames",
        "चिंगारी निकल रही है",
        "करंट लग रहा है",
        "मशीन में आग लगी",
        "जलने की बदबू आ रही है",
    ],
)
def test_hazard(text):
    assert classify(text) == "urgent"


@pytest.mark.parametrize(
    "text",
    [
        "not tomorrow",
        "next month",
        "next week",
        "tonight",
        "today",
        "day after tomorrow",
        "after lunch",
        "on Tuesday",
        "on 12/01/2027",
        "on 2026-12-31",
        "on the 18th",
        "परसों",
        "आज",
        "अगले महीने",
        "perhaps",
        "I might be home",
        "not at 4",
        "instead",
        "no smoke",
        "don't stop calling",
        "not unavailable",
        "if possible",
        "not sure",
        "शायद",
    ],
)
def test_block_conflicting_or_ambiguous(text):
    assert classify("Fridge leaking, near City Park, 4 to 6, " + text) == "unclear"


@pytest.mark.parametrize(
    "text,expected",
    [
        ("9 am to 11 am", "09-11"),
        ("11 am to 1 pm", "11-13"),
        ("14:00–16:00", "14-16"),
        ("2 pm to 4 pm", "14-16"),
        ("४ बजे से ६ बजे", "16-18"),
        ("सुबह ९ से ११", "09-11"),
        ("9 pm to 11", None),
        ("11 pm to 1", None),
        ("4 am to 6", None),
        ("9:30 to 11:30", None),
        ("9 to 11 or 2 to 4", None),
        ("4 to 6 in the morning", None),
        ("रात ४ से ६", None),
        ("9 to 11 in the evening", None),
        ("4-6 or 7", None),
    ],
)
def test_window(text, expected):
    assert window(text) == expected


@pytest.mark.parametrize(
    "text,source",
    [
        ("How much do you charge to come out?", "P1"),
        ("What is the inspection charge?", "P1"),
        ("How much is a house call?", "P1"),
        ("What does a callout cost?", "P1"),
        ("What is the price of a diagnostic visit?", "P1"),
        ("जाँच का कितना खर्च आएगा?", "P1"),
        ("विज़िट का शुल्क?", "P1"),
        ("How much for air conditioner cleaning?", "P2"),
        ("एसी की सफाई का शुल्क?", "P2"),
        ("Can I pay by cash?", "F1"),
        ("Can I use UPI?", "F1"),
        ("क्या नकद भुगतान होगा?", "F1"),
        ("Who needs to be home?", "F2"),
        ("क्या घर पर कोई वयस्क चाहिए?", "F2"),
        ("What time slots are there?", "F3"),
        ("How can I move my appointment?", "F4"),
        ("How do I cancel?", "F5"),
        ("How can I cancel my visit?", "F5"),
        ("What information do you need?", "F6"),
        ("Will the visit fee be refunded?", None),
        ("Do you take cards?", None),
        ("Visit charge for a second appliance?", None),
        ("Does AC cleaning include parts?", None),
        ("What is your warranty?", None),
        ("Does the visit price include tax?", None),
        ("How much to repair a fridge?", None),
        ("What is the price of a new motor?", None),
        ("What is the visit fee and how can I pay?", None),
        ("Can I get a discount?", None),
        ("Is there a travel surcharge on the inspection fee?", None),
    ],
)
def test_answer_boundaries(text, source):
    q = make_rag("local").invoke(text)
    assert q["source"] == source
    if source is None:
        assert "₹" not in q["answer"]


def test_unpunctuated_details():
    x = parse_local("My fridge is leaking near City Park from 4 to 6")
    assert (x.problem, x.landmark, x.slot) == (
        "My fridge is leaking",
        "City Park",
        "16-18",
    )


def test_dense_fallback_and_guard(monkeypatch):
    from dispatch import retrieval

    class Engine:
        def embed_query(self, text):
            return [1.0, 0.0]

    vectors = [[0.0, 1.0] for _ in retrieval.FAQ]
    monkeypatch.setenv("VISITDESK_EMBED_MODEL", "stub")
    monkeypatch.setattr(retrieval, "index", lambda model: (Engine(), vectors))
    vectors[2] = [1.0, 0.0]
    assert retrieval.retrieve("How should I settle up?", "ollama")[0]["id"] == "F1"
    vectors[0] = [1.0, 0.0]
    assert not retrieval.retrieve("How should I settle up?", "ollama")
    vectors[2] = [0.0, 1.0]
    assert not retrieval.retrieve("How should I settle up?", "ollama")
    assert not retrieval.retrieve("Total repair cost?", "ollama")
