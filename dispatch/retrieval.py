"""Bilingual, source-only retrieval. Dense ranking is optional and gated by topic."""

import json
import math
import os
import re
from functools import lru_cache
from pathlib import Path

from .policy import normalize

FAQ = json.loads(
    (Path(__file__).resolve().parents[1] / "data/faq.json").read_text("utf8")
)
# Each group encodes one concept shared by Hindi and English paraphrases.
CONCEPTS = {
    "visit": r"\b(?:visit|visiting|call[ -]?out|come (?:over|out|to my|to our)|inspection|inspect|diagnosis|diagnostic|house call|checking|checkup|technician's visit)\b|विजि?ट|विज़िट|जांच|जाँच|आने (?:का|की)|चेकअप",
    "price": r"\b(?:fee|fees|charges?|costs?|price|rate|how much|pricing|pay for)\b|शुल्क|चार्ज|कितन|खर्च|कीमत|फ़ीस|फीस",
    "clean": r"\b(?:ac|a/c|air conditioner|air conditioning)\b|एसी",
    "cleaning": r"clean(?:ing)?|सफाई|सफ़ाई|साफ",
    "payment": r"\bupi\b|cash|payment|how (?:can|do|should|may) i pay|pay (?:by|with|using|after|before)|भुगतान|यूपीआई|नकद|पैसे कैसे",
    "presence": r"someone have to be there|who (?:should|must|needs to|has to) be (?:at )?home|adult|(?:someone|anyone|i) (?:need to |have to )?(?:be|stay) (?:at )?home|घर पर कौन|वयस्क",
    "times": r"what (?:time slots|slots|times|windows|hours)|service hours|visiting hours|time windows|समय स्लॉट|क्या समय|कौन से समय",
    "change": r"postpone my booking|reschedule|(?:move|change|shift) (?:my |the |this )?(?:appointment|visit|booking|time)|समय बदल",
    "cancel": r"how (?:can i|do i|to) cancel|रद्द कैसे",
    "details": r"(?:information|details) (?:do you|should i|must i)|what should i tell|जानकारी",
}
TARGETS = {
    "P1": {"price", "visit"},
    "P2": {"clean", "cleaning"},
    "F1": {"payment"},
    "F2": {"presence"},
    "F3": {"times"},
    "F4": {"change"},
    "F5": {"cancel"},
    "F6": {"details"},
}
UNSUPPORTED = re.compile(
    r"repair|total|\bparts?\b|labou?r|warranty|refund|discount|extra|second|another appliance|multiple|two appliances|additional|installation|replacement|tax|gst|card|gift|voucher|cheque|emi\b|surcharge|weekend|holiday|guarantee|duration|how long|free of charge|travel|distance|per km|waiv|deduct|adjusted|refundable|punctual|emergency|parking|rural|another visit|after hours|senior citizen|मरम्मत|कुल|पुर्जे|गारंटी|कार्ड|दूसरे|छूट|\band\b| और |ignore|instructions"
)


def cosine(a, b):
    den = math.hypot(*a) * math.hypot(*b)
    return sum(x * y for x, y in zip(a, b, strict=True)) / den if den else 0.0


@lru_cache(maxsize=2)
def index(model):
    from langchain_ollama import OllamaEmbeddings

    engine = OllamaEmbeddings(model=model, client_kwargs={"timeout": 45})
    docs = engine.embed_documents(
        [row["topic"] + " " + " ".join(row["terms"]) for row in FAQ]
    )
    return engine, docs


def retrieve(question, mode="local"):
    text = normalize(question)
    if UNSUPPORTED.search(text):
        return []
    features = {k for k, pat in CONCEPTS.items() if re.search(pat, text)}
    exact = {r["id"] for r in FAQ if any(term in text for term in r["terms"])}
    supported = exact | {k for k, v in TARGETS.items() if v <= features}
    if len(supported) > 1:
        return []
    if (
        "price" in features
        and not supported & {"P1", "P2"}
        and not ("payment" in features and "कितन" in text)
    ):
        return []
    if supported:
        return [r for r in FAQ if r["id"] in supported]
    # Unrecognized questions are never answered with a price. Optional semantic
    # search only expands a partial non-price match with a clear nearest topic.
    model = os.getenv("VISITDESK_EMBED_MODEL", "nomic-embed-text")
    if mode == "ollama" and model and text:
        try:
            engine, vectors = index(model)
            query = engine.embed_query(question)
            ranked = sorted(
                ((cosine(query, v), i) for i, v in enumerate(vectors)), reverse=True
            )
        except Exception:
            return []
        score, i = ranked[0]
        row = FAQ[i]
        if score >= 0.68 and score - ranked[1][0] >= 0.11 and row["id"].startswith("F"):
            return [row]
    return []
