from __future__ import annotations

import csv
from pathlib import Path


def load_query_feedback(path: Path | None) -> dict[str, float]:
    if not path or not path.exists():
        return {}

    with path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    score_by_query: dict[str, list[float]] = {}
    for row in rows:
        query = (row.get("query") or "").strip().lower()
        if not query:
            continue
        label = normalize_label(row.get("review_label", ""))
        if label is None:
            continue
        score_by_query.setdefault(query, []).append(label)

    adjustments: dict[str, float] = {}
    for query, labels in score_by_query.items():
        avg = sum(labels) / len(labels)
        adjustments[query] = round(avg * 0.12, 3)
    return adjustments


def normalize_label(value: str) -> float | None:
    normalized = value.strip().lower()
    if normalized in {"keep", "accepted", "accept", "true", "1"}:
        return 1.0
    if normalized in {"maybe", "uncertain", "review"}:
        return 0.0
    if normalized in {"drop", "rejected", "reject", "false", "0"}:
        return -1.0
    return None
