from __future__ import annotations

import argparse
import csv
from pathlib import Path


TARGET_COMMUNITIES = {
    "accounting",
    "netsuite",
    "quickbooks",
    "quickbooksonline",
    "bookkeeping",
    "fpanda",
    "smallbusiness",
    "entrepreneur",
    "entrepreneurs",
    "saas",
    "odoo",
    "accountingph",
    "nonprofit",
    "fintech",
    "big4",
    "cpa",
    "charteredaccountants",
    "indianstartups",
}

DOMAIN_TERMS = [
    "invoice",
    "invoiced",
    "billing",
    "bill",
    "billed",
    "payment",
    "paid",
    "vendor",
    "customer",
    "reconcile",
    "reconciliation",
    "reconciled",
    "rec",
    "close",
    "month end",
    "month-end",
    "gl",
    "ledger",
    "accounting",
    "bookkeeper",
    "bookkeeping",
    "controller",
    "revenue",
    "deferred",
    "stripe",
    "shopify",
    "salesforce",
    "netsuite",
    "quickbooks",
    "odoo",
    "excel",
    "spreadsheet",
    "sync",
    "duplicate",
    "ap ",
    " ar ",
    "sales order",
    "payout",
]

NOISE_TERMS = [
    "horror",
    "princess",
    "dog",
    "pet",
    "homeless",
    "cheating",
    "game",
    "fashionreps",
    "epstein",
    "landlord",
    "wedding",
    "student",
    "interview",
    "cfe tips",
    "security certificate",
    "support",
]

CLUSTER_PRIORITY = {
    "Billing Leakage": 6,
    "Duplicate Payment": 5,
    "Manual Reconciliation": 4,
    "Sync Issue": 4,
    "Close Delay": 3,
    "Finance Operations Pain": 1,
}


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_rows(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8-sig")
        return
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def is_relevant(row: dict[str, str]) -> bool:
    community = row["community"].lower()
    text = " ".join(
        [
            row.get("exact_phrase", ""),
            row.get("evidence_title", ""),
            row.get("tool", ""),
            row.get("persona", ""),
        ]
    ).lower()

    if community not in TARGET_COMMUNITIES:
        return False
    if any(term in text for term in NOISE_TERMS):
        return False
    return has_strong_finance_pain(text)


def matches_intent(row: dict[str, str], allowed_intents: set[str] | None) -> bool:
    if not allowed_intents:
        return True
    return row.get("intent", "").strip().lower() in allowed_intents


def has_strong_finance_pain(text: str) -> bool:
    billing_terms = ["invoice", "invoiced", "billing", "billed", "unbilled", "bill button", "sales order", "customer", "revenue"]
    billing_problem_terms = ["forgot", "not ", "wrong", "mistake", "missing", "pending", "approve", "changed", "incorrect", "extra charge", "blank"]
    duplicate_terms = ["duplicate", "paid twice", "same vendor", "same invoice", "double paid"]
    rec_terms = ["reconcile", "reconciliation", "reconciling", "not reconcile", "nothing adds up", "nothing ties", "doesn't match", "dont match", "don't match", "manual", "copy/paste", "spreadsheet", "excel", "gl "]
    close_terms = ["month end", "month-end", "close", "closing", "day close", "days to close"]
    system_terms = ["netsuite", "quickbooks", "qbo", "odoo", "stripe", "shopify", "salesforce", "erp", "sync"]

    if any(term in text for term in duplicate_terms):
        return True
    if any(term in text for term in rec_terms) and any(term in text for term in system_terms + ["accounting", "bookkeeping", "controller", "finance"]):
        return True
    if any(term in text for term in close_terms) and any(term in text for term in ["accounting", "finance", "month", "reconcile", "excel", "gl "]):
        return True
    if any(term in text for term in billing_terms) and any(term in text for term in billing_problem_terms + system_terms):
        return True
    return False


def score(row: dict[str, str]) -> float:
    engagement = float(row.get("engagement") or 0)
    confidence = float(row.get("confidence_score") or 0.45)
    cluster_score = CLUSTER_PRIORITY.get(row.get("pain_cluster", ""), 1) * 1000
    community_score = 500 if row.get("community", "").lower() in {"accounting", "netsuite", "quickbooks", "bookkeeping", "fpanda", "odoo"} else 200
    phrase_len_score = min(len(row.get("exact_phrase", "")), 180)
    confidence_score = confidence * 300
    return cluster_score + community_score + phrase_len_score + min(engagement, 500) + confidence_score


def curate(input_path: Path, output_path: Path, limit: int, allowed_intents: set[str] | None = None) -> list[dict[str, str]]:
    rows = [row for row in read_rows(input_path) if is_relevant(row) and matches_intent(row, allowed_intents)]
    seen = set()
    unique = []
    for row in sorted(rows, key=score, reverse=True):
        canonical = row.get("canonical_phrase", "").strip().lower() or row.get("exact_phrase", "").lower()
        key = (row.get("link", ""), canonical)
        if key in seen:
            continue
        seen.add(key)
        unique.append(row)
        if len(unique) >= limit:
            break

    write_rows(output_path, unique)
    return unique


def load_exclusion_keys(paths: list[Path]) -> set[tuple[str, str]]:
    keys: set[tuple[str, str]] = set()
    for path in paths:
        if not path.exists():
            continue
        for row in read_rows(path):
            keys.add((row.get("link", "").strip(), row.get("exact_phrase", "").lower().strip()))
    return keys


def curate_excluding(
    input_path: Path,
    output_path: Path,
    limit: int,
    exclude_paths: list[Path],
    allowed_intents: set[str] | None = None,
) -> list[dict[str, str]]:
    exclude = load_exclusion_keys(exclude_paths)
    rows = [row for row in read_rows(input_path) if is_relevant(row) and matches_intent(row, allowed_intents)]
    seen = set(exclude)
    unique = []
    for row in sorted(rows, key=score, reverse=True):
        canonical = row.get("canonical_phrase", "").strip().lower() or row.get("exact_phrase", "").lower().strip()
        key = (row.get("link", "").strip(), canonical)
        if key in seen:
            continue
        seen.add(key)
        unique.append(row)
        if len(unique) >= limit:
            break
    write_rows(output_path, unique)
    return unique


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Curate Reddit discovery pain signals")
    parser.add_argument("--input", type=Path, default=Path("output/pain_posts.csv"))
    parser.add_argument("--output", type=Path, default=Path("output/curated_200_pain_posts.csv"))
    parser.add_argument("--limit", type=int, default=200)
    parser.add_argument("--exclude", type=Path, action="append", default=[])
    parser.add_argument("--intent-filter", type=str, default="", help="Comma-separated intents: billing, ap, reconciliation, default")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    allowed_intents = {x.strip().lower() for x in args.intent_filter.split(",") if x.strip()} or None
    if args.exclude:
        rows = curate_excluding(args.input, args.output, args.limit, args.exclude, allowed_intents=allowed_intents)
    else:
        rows = curate(args.input, args.output, args.limit, allowed_intents=allowed_intents)
    print(f"Curated rows: {len(rows)}")
    print(f"Output: {args.output.resolve()}")


if __name__ == "__main__":
    main()
