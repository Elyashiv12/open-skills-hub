"""Topic-aware query generation and feedback scoring. No I/O."""
from __future__ import annotations
import hashlib
import math
import re
from collections import defaultdict

from sources import PROFILES, SAFE_TEXT

ANGLES = {
    "en": {
        "vocabulary": ("how do you handle", "what do you call", "what happens when", "anyone using"),
        "incident": ("we had to", "took hours", "keeps happening", "spent all day", "lost track", "never received"),
        "workaround": ("how do you track", "using a spreadsheet", "manually check", "workaround", "what do you use"),
        "proof": ("what was the cost", "what did you do", "how many times", "who handles it"),
        "tool": ("what software do you use", "tool recommendation", "alternative to", "does anyone use"),
        "customer-request": ("my customer asked", "please send an example", "looking for a recommendation"),
        "peer-advice": ("any advice", "what would you do", "what do you recommend"),
        "counter": ("already solved", "works fine", "no longer an issue", "not worth paying for", "built in"),
    },
    "he": {
        "vocabulary": ("איך אתם קוראים לזה", "איך אתם מטפלים", "מה קורה כש", "מחפש המלצה"),
        "incident": ("לקח לי שעות", "שוב קרה", "לא קיבלתי", "פספסנו", "הלך לאיבוד", "נאלצתי"),
        "workaround": ("איך אתם עוקבים", "עושה באקסל", "בודק ידנית", "איך אתם עושים", "מה אתם משתמשים"),
        "proof": ("כמה זמן לקח", "כמה עלה", "כמה פעמים", "מי מטפל"),
        "tool": ("ממליצים על כלי", "באיזו תוכנה", "יש פתרון", "חלופה ל"),
        "customer-request": ("הלקוח ביקש", "אפשר לשלוח דוגמה", "מחפש המלצה"),
        "peer-advice": ("מה הייתם עושים", "יש טיפ", "על מה אתם ממליצים"),
        "counter": ("כבר פתרנו", "עובד מצוין", "אין בעיה", "לא שווה לשלם", "קיים במערכת"),
    },
}
FORMAL = {
    "en": {"customer-request":"customer demand", "peer-advice":"industry practices", "vocabulary":"disclosure", "incident":"impairment", "workaround":"controls", "proof":"financial statements", "tool":"policy", "counter":"no material impact"},
    "he": {"customer-request":"ביקוש לקוחות", "peer-advice":"נהוג בענף", "vocabulary":"דיווח", "incident":"ירידת ערך", "workaround":"בקרות", "proof":"דוחות כספיים", "tool":"מדיניות", "counter":"ללא השפעה מהותית"},
}
MODES = {"focused":["vocabulary","incident","workaround","counter","proof","tool","customer-request","peer-advice"],
         "radar":["vocabulary","incident","counter","workaround","proof","tool","customer-request","peer-advice"],
         "product":["tool","workaround","counter","incident","proof","vocabulary","customer-request","peer-advice"]}
USEFUL = frozenset({"firsthand","workaround","counterevidence"})
LABELS = USEFUL | {"promotion","off-topic","duplicate","unavailable","background"}
GOOD_ORIGINS = ("public","authorized-local")
WORD_RE = re.compile(r"[^\W_][\w'-]*", re.UNICODE)

def term(value, maxlen=100):
    if not isinstance(value,str):
        raise ValueError("Terms must be strings.")
    value=" ".join(value.split())
    if (len(value)>maxlen or not SAFE_TEXT.fullmatch(value) or
        re.search(r"\b(?:www)\.|\.com\b|\.org\b|\d{4,}|[\r\n]", value,re.I)):
        raise ValueError("Use only generic terms, without URLs, identifiers or search operators.")
    return value

def stable_id(text):
    return hashlib.sha256(text.casefold().encode()).hexdigest()[:16]

def stats(state):
    """One attributable, reviewed incident is one vote, not one vote per repeated link."""
    out=defaultdict(lambda:{"useful":0,"reviewed":0,"coverage_errors":0})
    qmap={q["id"]:q for q in state["queries"]}
    seen=set()
    for review in state["reviews"]:
        q=qmap.get(review.get("query_id"))
        if not q or review["origin"]!="public":
            continue
        key=(q["source"],q["angle"])
        if review["label"]=="unavailable":
            out[key]["coverage_errors"]+=1
            continue
        if (not review["checked"] or review["label"]=="duplicate" or
            review.get("event_status")=="unknown"):
            continue
        group=review["group"]
        if group in seen:
            continue
        seen.add(group)
        out[key]["reviewed"]+=1
        out[key]["useful"]+=int(review["label"] in USEFUL)
    return dict(out)

def learned_phrases(state):
    """Only operator-approved, short terms from checked, dated public findings enter planning."""
    out=[]
    for r in state["reviews"]:
        value=r.get("approved_phrase","")
        if (r["origin"]=="public" and r["checked"] and r["event_status"]=="in-window" and
            r["label"] in USEFUL and value and value.casefold() not in [x.casefold() for x in out]):
            out.append(value)
    return out[:20]

def phrase_hints(text, lang):
    """Suggest local phrases for review. These are never sent to a provider automatically."""
    words=WORD_RE.findall(text[:1200])
    keys=("manual","waiting","missed","lost","hours","forgot","spreadsheet","duplicate",
          "ידנית","החזר","זיכוי","עיכוב","בזבוז","שעות","אקסל","פספסנו","לא")
    hints=[]
    for pos,word in enumerate(words):
        if len(word) < 2 or not any(x in word.casefold() for x in keys):
            continue
        phrase=" ".join(words[max(0,pos-1):pos+3])
        if not 2<=len(phrase.split())<=5 or phrase in hints:
            continue
        try:
            hints.append(term(phrase,50))
        except ValueError:
            continue
    return hints[:5]

def score(history):
    reviewed=history.get("reviewed",0)
    useful=history.get("useful",0)
    return (1+useful)/(2+reviewed) + .12/math.sqrt(reviewed+1)

def topic_terms(topic, lang):
    """Make shorter alternate terms from the submitted problem, not from looked-up identities."""
    stop={"how","do","we","can","i","the","for","with","when","what","and","from","after","are",
          "איך","אנחנו","אפשר","למה","מה","של","את","עם","אחרי","או","על","בין","שלנו"}
    tokens=[x for x in WORD_RE.findall(topic) if x.casefold() not in stop and len(x)>1]
    forms=[" ".join(tokens), " ".join(tokens[-3:]), " ".join(tokens[:3])]
    return list(dict.fromkeys(x for x in forms if x and x.casefold()!=topic.casefold() and len(x.split())>=2))

def hint_label(text, lang):
    text=text.casefold()
    marketing=("book a demo","contact sales","sponsored","sign up today","sale ends",
               "הזמינו דמו","דברו איתנו","פוסט ממומן","מבצע עד")
    if any(x in text for x in marketing):
        return "possible-promotion"
    for angle in ("counter","incident","workaround"):
        if any(x in text for x in ANGLES[lang][angle]):
            return "possible-"+angle
    return "unclassified"

def compose(config, state, limit):
    if not (len(config["sources"])<=limit<=24):
        raise ValueError("Plan budget must cover each selected source and cannot exceed 24.")
    lang=config["language"]
    learned=learned_phrases(state)
    terms=list(dict.fromkeys(learned+config["terms"]+topic_terms(config["topic"],lang)))
    reviewed=stats(state); seen={q["query"].casefold() for q in state["queries"]}
    pool=[]
    for source in config["sources"]:
        sites=PROFILES[source]
        for idx,angle in enumerate(MODES[config["mode"]]):
            history=reviewed.get((source,angle),{})
            prior=score(history)
            tails=([FORMAL[lang][angle]] if source in ("sec","tase") else ANGLES[lang][angle])
            for ti,tail in enumerate(tails):
                for j,variant in enumerate([None]+terms):
                    site=sites[(ti + int(angle in ("workaround","counter","tool")))%len(sites)]
                    core=variant or config["topic"]
                    # Explore relaxed topic matching in later variants without changing the source boundary.
                    core_query=core if ti % 2 else f'"{core}"'
                    phrase=' '.join(x for x in [f'site:{site}',core_query,
                        config.get("audience",""),config.get("market",""),f'"{tail}"'] if x)
                    if phrase.casefold() not in seen:
                        priority=prior-idx*.009-ti*.014 + (.065-min(j,10)*.002 if variant else 0)
                        pool.append(dict(id=stable_id(phrase),source=source,angle=angle,query=phrase,
                            basis="approved-vocabulary" if variant in learned else "user-term" if variant else "topic",
                            rank=round(priority,4),history=history))
    pool.sort(key=lambda q:(-q["rank"],q["source"],q["id"]))
    chosen=[]
    def add(row):
        if row and len(chosen)<limit and row["id"] not in {q["id"] for q in chosen}:
            chosen.append(row)
    # Preserve source coverage and a challenge query. A successful source may still be biased.
    for source in config["sources"]:
        add(next((q for q in pool if q["source"]==source and q["angle"]!="counter"),None))
    add(next((q for q in pool if q["angle"]=="counter"),None))
    for q in pool:
        if (q["source"],q["angle"]) not in {(s["source"],s["angle"]) for s in chosen}:
            add(q)
    for q in pool: add(q)
    return chosen
