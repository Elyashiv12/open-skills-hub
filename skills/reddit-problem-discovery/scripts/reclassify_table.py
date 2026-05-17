from __future__ import annotations

import argparse
import csv
from pathlib import Path

from skills.pain_extract import classify_cluster


def matches_intent(row: dict[str, str], allowed_intents: set[str] | None) -> bool:
    if not allowed_intents:
        return True
    return row.get("intent", "").strip().lower() in allowed_intents


def reclassify(input_path: Path, output_path: Path, allowed_intents: set[str] | None = None) -> int:
    with input_path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    updated = 0
    for row in rows:
        if not matches_intent(row, allowed_intents):
            continue
        text = " ".join([row.get("exact_phrase", ""), row.get("evidence_title", "")])
        row["pain_cluster"] = classify_cluster(text)
        updated += 1

    with output_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    return updated


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Reclassify discovery table pain clusters")
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--intent-filter", type=str, default="", help="Comma-separated intents: billing, ap, reconciliation, default")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    allowed_intents = {x.strip().lower() for x in args.intent_filter.split(",") if x.strip()} or None
    count = reclassify(args.input, args.output, allowed_intents=allowed_intents)
    print(f"Reclassified rows: {count}")
    print(f"Output: {args.output.resolve()}")


if __name__ == "__main__":
    main()
