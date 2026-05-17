from __future__ import annotations


INTENT_KEYWORDS = {
    "billing": ["invoice", "invoic", "billing", "billed", "pricing", "underbilled", "overage", "charge"],
    "ap": ["vendor", "accounts payable", "duplicate payment", "paid twice", "ap ", "vendor bill"],
    "reconciliation": ["reconcil", "ties out", "match", "month end", "close", "ledger", "sync", "adjustments"],
}


def detect_intent(text: str) -> str:
    normalized = f" {text.lower()} "
    if any(term in normalized for term in INTENT_KEYWORDS["ap"]):
        return "ap"
    if any(term in normalized for term in INTENT_KEYWORDS["reconciliation"]):
        return "reconciliation"
    if any(term in normalized for term in INTENT_KEYWORDS["billing"]):
        return "billing"
    return "default"
