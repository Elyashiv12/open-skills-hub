from __future__ import annotations

import re

from .intent import detect_intent
from .models import PainSignal, Post
from .persona_detect import detect_persona, detect_tool


PAIN_MARKERS = [
    "forgot",
    "not billed",
    "not invoiced",
    "wrong",
    "manual",
    "excel",
    "does not match",
    "don't match",
    "do not match",
    "doesn't sync",
    "drops transactions",
    "nothing ties out",
    "takes",
    "nightmare",
    "duplicate",
    "paid twice",
    "pending billing",
    "unbilled",
    "adjustments",
    "sox",
    "compliance",
    "audit",
    "approval",
    "control",
    "segregation",
    "fraud",
    "suspicious",
    "unauthorized",
    "fake vendor",
    "bank account change",
    "margin",
    "profitability",
    "cogs",
    "underbilled",
    "overage",
    "discount",
    "labor not billed",
]

CLUSTERS = {
    "Billing Leakage": ["forgot", "not billed", "not invoiced", "unbilled", "pending billing", "missed billing", "usage not invoiced"],
    "Manual Reconciliation": ["manual", "excel", "ties out", "match", "matching transactions", "adjustments"],
    "Close Delay": ["close", "month end", "takes", "day 12", "nightmare"],
    "Pricing Mismatch": ["wrong price", "pricing mismatch", "discount", "contract price", "invoice amount"],
    "Sync Issue": ["sync", "stripe", "qbo", "quickbooks", "netsuite", "erp", "crm"],
    "Duplicate Payment": ["duplicate", "paid twice", "vendor bill"],
    "Compliance / SOX Control": ["sox", "compliance", "audit", "approval", "control", "segregation", "policy", "documentation"],
    "Fraud / Payment Risk": ["fraud", "suspicious", "unauthorized", "fake vendor", "bank account change", "bec", "phishing"],
    "Margin Erosion": ["margin", "profitability", "cogs", "underbilled", "overage", "wrong price", "discount", "labor not billed", "pricing"],
    "Manual Close": ["month end", "month-end", "close", "closing", "accrual", "journal", "je"],
}


def extract_pain_signals(posts: list[Post]) -> list[PainSignal]:
    signals: list[PainSignal] = []
    for post in posts:
        for phrase in extract_pain_phrases(post.content()):
            cluster = classify_cluster(phrase)
            intent = detect_intent(f"{phrase} {post.query} {post.content()}")
            canonical = canonicalize_phrase(phrase)
            confidence = score_signal_confidence(phrase, post.content(), cluster)
            signals.append(
                PainSignal(
                    pain_cluster=cluster,
                    intent=intent,
                    exact_phrase=phrase,
                    canonical_phrase=canonical,
                    source=post.source,
                    community=post.community,
                    persona=detect_persona(post),
                    tool=detect_tool(post.content()),
                    query=post.query,
                    engagement=post.score * 0.3 + post.comments * 0.7,
                    confidence_score=confidence,
                    link=post.url,
                    evidence_title=post.title,
                )
            )
    return signals


def extract_pain_phrases(content: str) -> list[str]:
    sentences = split_sentences(content)
    phrases = []
    for sentence in sentences:
        normalized = sentence.lower()
        if any(marker in normalized for marker in PAIN_MARKERS):
            phrases.append(clean_phrase(sentence))
    return phrases[:4]


def split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [p.strip() for p in parts if p.strip()]


def clean_phrase(sentence: str) -> str:
    sentence = re.sub(r"\s+", " ", sentence).strip()
    return sentence[:240]


def classify_cluster(phrase: str) -> str:
    normalized = phrase.lower()
    priority_clusters = ["Fraud / Payment Risk", "Compliance / SOX Control", "Margin Erosion", "Manual Close"]
    for cluster in priority_clusters:
        if any(word in normalized for word in CLUSTERS[cluster]):
            return cluster

    scores = {
        cluster: sum(1 for word in words if word in normalized)
        for cluster, words in CLUSTERS.items()
    }
    best_cluster, best_score = max(scores.items(), key=lambda item: item[1])
    return best_cluster if best_score else "Finance Operations Pain"


def canonicalize_phrase(phrase: str) -> str:
    normalized = re.sub(r"[^a-z0-9\s]+", " ", phrase.lower())
    normalized = re.sub(r"\s+", " ", normalized).strip()
    canonical_patterns = [
        ("forgot_to_invoice", ["forgot", "invoice"]),
        ("not_invoiced", ["not", "invoic"]),
        ("pending_billing", ["pending", "billing"]),
        ("manual_reconciliation", ["manual", "reconcil"]),
        ("reconcile_mismatch", ["match"]),
        ("duplicate_payment", ["duplicate"]),
        ("paid_twice", ["paid", "twice"]),
        ("sync_issue", ["sync"]),
        ("wrong_invoice_price", ["wrong", "price"]),
        ("month_end_close_delay", ["month", "close"]),
        ("compliance_control_issue", ["compliance"]),
        ("fraud_payment_risk", ["fraud"]),
        ("margin_erosion", ["margin"]),
    ]
    for label, terms in canonical_patterns:
        if all(term in normalized for term in terms):
            return label

    tokens = [t for t in normalized.split() if len(t) > 2][:6]
    return "_".join(tokens) if tokens else "generic_finance_pain"


def score_signal_confidence(phrase: str, content: str, cluster: str) -> float:
    text = f"{phrase} {content}".lower()
    finance_terms = [
        "invoice", "billing", "payment", "vendor", "customer", "accounting", "bookkeeping",
        "reconcile", "close", "ledger", "revenue", "netsuite", "quickbooks", "stripe", "erp",
    ]
    noise_terms = ["wedding", "dog", "game", "fashion", "student", "princess", "horror"]
    urgent_terms = ["wrong", "forgot", "duplicate", "fraud", "unauthorized", "not invoiced", "pending billing"]

    score = 0.3
    score += min(0.3, sum(1 for t in finance_terms if t in text) * 0.03)
    score += min(0.25, sum(1 for t in urgent_terms if t in text) * 0.06)
    score -= min(0.4, sum(1 for t in noise_terms if t in text) * 0.15)

    if cluster in {"Fraud / Payment Risk", "Compliance / SOX Control", "Duplicate Payment", "Billing Leakage"}:
        score += 0.1

    return max(0.0, min(1.0, round(score, 3)))
