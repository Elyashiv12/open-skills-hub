from __future__ import annotations

from .models import Post


PERSONA_BY_COMMUNITY = {
    "accounting": "Accountant / Controller",
    "bookkeeping": "Bookkeeper",
    "quickbooks": "SMB Finance / Bookkeeper",
    "netsuite": "Finance Ops / ERP Admin",
    "fpanda": "FP&A / Finance Manager",
    "cfo": "CFO",
    "smallbusiness": "Founder / Operator",
    "stripe": "RevOps / Finance Ops",
    "salesforce": "RevOps / Sales Ops",
}

TOOL_KEYWORDS = {
    "NetSuite": ["netsuite"],
    "QuickBooks": ["quickbooks", "qbo"],
    "Stripe": ["stripe"],
    "Salesforce": ["salesforce", "crm"],
    "Excel": ["excel", "spreadsheet", "csv"],
    "ERP": ["erp"],
    "AP System": ["ap", "vendor bill"],
}


def detect_persona(post: Post) -> str:
    community = post.community.lower()
    if community in PERSONA_BY_COMMUNITY:
        return PERSONA_BY_COMMUNITY[community]

    content = post.content().lower()
    if "controller" in content:
        return "Controller"
    if "cfo" in content:
        return "CFO"
    if "bookkeeper" in content:
        return "Bookkeeper"
    if "accountant" in content:
        return "Accountant"
    if "revops" in content or "sales ops" in content:
        return "RevOps"
    return "Unknown finance/operator persona"


def detect_tool(content: str) -> str:
    normalized = content.lower()
    matches = [
        tool
        for tool, keywords in TOOL_KEYWORDS.items()
        if any(keyword in normalized for keyword in keywords)
    ]
    return ", ".join(matches) if matches else "Unknown"
