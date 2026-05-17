from __future__ import annotations

import argparse
import csv
from pathlib import Path


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_rows(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def matches_intent(row: dict[str, str], allowed_intents: set[str] | None) -> bool:
    if not allowed_intents:
        return True
    return row.get("intent", "").strip().lower() in allowed_intents


def merge(existing: Path, new: Path, output: Path, limit: int, allowed_intents: set[str] | None = None) -> list[dict[str, str]]:
    rows = [row for row in (read_rows(existing) + read_rows(new)) if matches_intent(row, allowed_intents)]
    seen = set()
    merged = []
    for row in rows:
        canonical = row.get("canonical_phrase", "").strip().lower() or row.get("exact_phrase", "").lower().strip()
        key = (row.get("link", "").strip(), canonical)
        if key in seen:
            continue
        seen.add(key)
        merged.append(row)
        if len(merged) >= limit:
            break
    write_rows(output, merged)
    return merged


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Merge curated Reddit discovery tables")
    parser.add_argument("--existing", type=Path, required=True)
    parser.add_argument("--new", type=Path, action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=300)
    parser.add_argument("--intent-filter", type=str, default="", help="Comma-separated intents: billing, ap, reconciliation, default")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    allowed_intents = {x.strip().lower() for x in args.intent_filter.split(",") if x.strip()} or None
    temp_rows = read_rows(args.existing)
    for new_path in args.new:
        temp_rows.extend(read_rows(new_path))
    if allowed_intents:
        temp_rows = [row for row in temp_rows if matches_intent(row, allowed_intents)]

    seen = set()
    merged = []
    for row in temp_rows:
        canonical = row.get("canonical_phrase", "").strip().lower() or row.get("exact_phrase", "").lower().strip()
        key = (row.get("link", "").strip(), canonical)
        if key in seen:
            continue
        seen.add(key)
        merged.append(row)
        if len(merged) >= args.limit:
            break
    write_rows(args.output, merged)
    rows = merged
    print(f"Merged rows: {len(rows)}")
    print(f"Output: {args.output.resolve()}")


if __name__ == "__main__":
    main()
