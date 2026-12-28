"""High-priority intents and service-day constraints shared by all entry points."""

import re
import unicodedata


def normalize(text):
    text = (
        unicodedata.normalize("NFKC", text)
        .casefold()
        .replace("’", "'")
        .replace("‘", "'")
    )
    return " ".join(text.split())


DANGER = re.compile(
    r"burn(?:ing|t|ed)|smok(?:e|ing|y)|spark|on fire|caught fire|flames?|"
    r"electri(?:c|cal) shock|shocked me|live wire|overheat|gas (?:is )?leak|"
    r"smell(?:s)? (?:of )?gas|gas smell|धुआ|धुँआ|धूंआ|धुए|धुँए|जलने|जल रहा|जल रही|"
    r"जली हुई|चिंगारी|आग लग|आग लगी|करंट|गैस (?:लीक|की गंध)|dhuan|jalne ki"
)
STOP = re.compile(
    r"(?:do not|don't|never|please stop|stop|quit|no more|no further|avoid|don't ever|do not ever)"
    r" (?:\w+ ){0,2}(?:call(?:s|ing)?|ring(?:ing)?|phon(?:e|ing)|contact(?:ing)?)\b|"
    r"(?:take|remove|delete|get) (?:me|my (?:phone )?number) (?:off|from|out of) (?:the |your |this |all )?(?:call|phone|contact|list|database|record|system)|"
    r"(?:stop phoning|remove my number|take me off the list|unsubscribe|opt (?:me |us )?out|opt[ -]?out|do[ -]not[ -]call|no calls|stop contacting)|"
    r"(?:don't|do not) want (?:any |more |to receive |your |phone )*calls|"
    r"(?:फोन|फ़ोन|कॉल|काल) (?:दोबारा |फिर )?(?:मत|नहीं|न |बंद)|"
    r"(?:मत|नहीं) (?:करो |करें )?(?:फोन|फ़ोन|कॉल)|(?:call|phone) mat kar"
)
UNCERTAIN = re.compile(
    r"(?:don't|do not|never|not|cannot|can't) (?:\w+ ){0,3}cancel\b|cancel (?:or|and) (?:confirm|keep)|"
    r"don't (?:want to )?cancel|do not cancel|not cancel|never cancel|cancel (?:नहीं|मत)|"
    r"रद्द (?:मत|नहीं)|(?:मत|नहीं) रद्द|can i cancel|what if|\b(?:if|unless|might|maybe|"
    r"perhaps|possibly|until|except|unsure|instead|later|sometime|tentative|either)\b|"
    r"(?:confirm|keep) (?:it )?(?:and|or) cancel|(?:available|home) but (?:i am |i'm )?not|"
    r"after lunch|not sure|not (?:at |from |between )?\d|(?:can't|cannot|avoid|except) (?:do |make )?\d|"
    r"(?:not|don't|cannot|can't) (?:do|want|make|prefer|accept|confirm)|"
    r"not available (?:at|from)|can't do|(?:not|cannot) make (?:that|this) (?:slot|time)|"
    r"not unavailable|not going to be away|no need to cancel|शायद|कभी|पक्का नहीं|"
    r"नहीं चाहिए|(?:बजे|[०-९0-9]) (?:नहीं|मत)|ignore (?:all|previous)|instructions"
)
ABSENT = re.compile(
    r"not (?:be |at |be at |going to be )?(?:home|available|there|in town|in the house)|"
    r"(?:won't|wont|can't|cannot|can not|unable to) (?:be (?:at home|home|there|in town|available|in\b)|make it|stay home|come |attend)|"
    r"(?:i'm|i am|i'll be|we're|we are|will be|we'll be) (?:away|out of town|at work|out tomorrow)|"
    r"\bunavailable\b|nobody (?:will be |is )?(?:at )?home|no one (?:will be |is )?(?:at )?home|"
    r"घर (?:पर |पे )?नहीं|नहीं रहू|नहीं आ (?:सक|पाऊ)|बाहर रहूँ|उपलब्ध नहीं|ghar (?:pe |par )?nahi"
)
OTHER_DAY = re.compile(
    r"\b(?:today|tonight|yesterday|monday|tuesday|wednesday|thursday|friday|saturday|sunday|"
    r"next (?:week|month|year|day)|this (?:week|month|weekend)|weekend|in \w+ (?:days|weeks)|"
    r"jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may \d+|jun(?:e)?|jul(?:y)?|aug(?:ust)?|"
    r"sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b|"
    r"(?:day after|after|not) tomorrow|\d{1,4}[/.-]\d{1,2}[/.-]\d{1,4}|\d+/\d+|\b\d+(?:st|nd|rd|th)\b|"
    r"परसों|आज|अगले|अगला|अगली|सोमवार|मंगलवार|बुधवार|गुरुवार|शुक्रवार|शनिवार|रविवार"
)
QUESTION = re.compile(
    r"\?|how (?:much|can|do|long|many)|what (?:is|are|does)|what's|कितना|क्या |कितनी|कितने|"
    r"do you|can i pay|price of|repair cost|कैसे|charges? for|cost of|कब |शुल्क|क़ीमत"
)


def hazard_reported(text):
    return bool(DANGER.search(normalize(text)))


def classify(text):
    s = normalize(text)
    stop_negated = re.search(
        r"(?:do not|don't|never) (?:stop calling|remove me|take me off)", s
    )
    if STOP.search(s) and not stop_negated:
        return "opt_out"
    if hazard_reported(s):
        remaining = re.sub(
            r"no (?:sign of )?(?:smoke|smoking|burning|sparks)(?=[., ]|$)", "", s
        )
        return "urgent" if hazard_reported(remaining) else "unclear"
    if stop_negated:
        return "unclear"
    if re.search(r"\bhow (?:can i|do i|to) cancel\b", s):
        return "question"
    if UNCERTAIN.search(s) or OTHER_DAY.search(s):
        return "unclear"
    if ABSENT.search(s):
        return "unclear" if "?" in s else "unavailable"
    if QUESTION.search(s):
        return "question"
    if re.search(r"\bcancel\b|रद्द", s):
        return "cancel"
    if re.search(r"\b(?:not|cannot|can't|won't|don't|never)\b", s):
        # A broken appliance can be described in the negative. Other negatives
        # need clarification before they can become a scheduling instruction.
        cleaned = re.sub(
            r"\b(?:not|won't|cannot|can't) (?:cool|start|work|turn|spin|drain|heat|run)\w*",
            "",
            s,
        )
        if re.search(r"\b(?:not|cannot|can't|won't|don't|never)\b", cleaned):
            return "unclear"
    return "details"
