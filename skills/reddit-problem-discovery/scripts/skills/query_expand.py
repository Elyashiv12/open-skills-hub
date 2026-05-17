from __future__ import annotations


CUSTOMER_LANGUAGE = {
    "underbilling invoices": [
        "underbilled customer",
        "invoice amount was wrong",
        "charged less than we should have",
        "usage not invoiced",
    ],
    "missed invoices customer": [
        "forgot to invoice",
        "customer not billed",
        "delivered not invoiced",
        "shipped but not invoiced",
        "pending billing",
    ],
    "manual reconciliation accounting": [
        "manual reconciliation",
        "reconciling in Excel",
        "nothing ties out",
        "accounts do not match",
        "matching transactions manually",
    ],
    "billing errors recurring revenue": [
        "subscription billing error",
        "recurring invoice wrong",
        "wrong plan on invoice",
        "billing mistake every month",
    ],
    "revenue leakage finance": [
        "missed billing",
        "unbilled revenue",
        "money left on the table",
        "forgot to charge customer",
    ],
    "forgot to invoice client": [
        "forgot to invoice client",
        "forgot to bill client",
        "hours not billed",
        "project not invoiced",
    ],
    "pricing mismatch invoice": [
        "pricing mismatch invoice",
        "discount applied wrong",
        "wrong price on invoice",
        "contract price does not match invoice",
    ],
    "ERP billing issue": [
        "ERP and CRM do not match",
        "NetSuite billing issue",
        "QuickBooks sync issue",
        "Stripe does not sync",
    ],
    "duplicate payments AP": [
        "duplicate vendor payment",
        "paid invoice twice",
        "duplicate bill in AP",
        "vendor bill duplicate",
    ],
}


def expand_seed_queries(seed_problems: list[str], communities: list[str] | None = None) -> list[str]:
    base_queries: list[str] = []
    communities = communities or []
    for problem in seed_problems:
        base_queries.append(problem)
        base_queries.extend(CUSTOMER_LANGUAGE.get(problem, []))

    queries: list[str] = []
    precise_terms = [
        "pending billing",
        "shipped but not invoiced",
        "delivered not invoiced",
        "manual reconciliation",
        "duplicate vendor payment",
        "paid invoice twice",
        "nothing ties out",
    ]
    for phrase in base_queries:
        if phrase in precise_terms:
            queries.append(phrase)

    community_targets = communities[:10]
    for phrase in base_queries:
        for community in community_targets:
            queries.append(f"{phrase} subreddit:{community}")

    return _unique_keep_order(queries)


def _unique_keep_order(items: list[str]) -> list[str]:
    seen = set()
    unique = []
    for item in items:
        key = item.lower().strip()
        if key and key not in seen:
            seen.add(key)
            unique.append(item)
    return unique
