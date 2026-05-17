from __future__ import annotations

import csv
import json
from dataclasses import asdict
from pathlib import Path

from .models import DiscoveryRun


def export_run(run: DiscoveryRun, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)

    with (output_dir / "discovery_run.json").open("w", encoding="utf-8") as f:
        json.dump(run.to_dict(), f, ensure_ascii=False, indent=2)
    write_ruleset_versions(output_dir, run)

    write_csv(output_dir / "pain_posts.csv", [asdict(signal) for signal in run.pain_signals])
    write_csv(output_dir / "query_report.csv", [asdict(report) for report in run.query_reports])
    write_csv(output_dir / "raw_posts.csv", [asdict(post) for post in run.posts])
    write_csv(output_dir / "community_map.csv", build_community_rows(run))
    write_csv(output_dir / "intent_map.csv", build_intent_rows(run))


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8-sig")
        return
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def write_ruleset_versions(output_dir: Path, run: DiscoveryRun) -> None:
    versions = run.metadata.get("ruleset_versions", {}) if run.metadata else {}
    with (output_dir / "ruleset_versions.json").open("w", encoding="utf-8") as f:
        json.dump(versions, f, ensure_ascii=False, indent=2)


def build_community_rows(run: DiscoveryRun) -> list[dict]:
    communities: dict[str, dict] = {}
    for signal in run.pain_signals:
        row = communities.setdefault(
            signal.community,
            {
                "community": signal.community,
                "source": signal.source,
                "pain_signals": 0,
                "top_personas": set(),
                "top_clusters": set(),
                "top_intents": set(),
                "example_link": signal.link,
            },
        )
        row["pain_signals"] += 1
        row["top_personas"].add(signal.persona)
        row["top_clusters"].add(signal.pain_cluster)
        row["top_intents"].add(signal.intent)

    rows = []
    for row in communities.values():
        rows.append(
            {
                **row,
                "top_personas": ", ".join(sorted(row["top_personas"])),
                "top_clusters": ", ".join(sorted(row["top_clusters"])),
                "top_intents": ", ".join(sorted(row["top_intents"])),
            }
        )
    return sorted(rows, key=lambda item: item["pain_signals"], reverse=True)


def build_intent_rows(run: DiscoveryRun) -> list[dict]:
    intents: dict[str, dict] = {}
    for signal in run.pain_signals:
        row = intents.setdefault(
            signal.intent,
            {
                "intent": signal.intent,
                "pain_signals": 0,
                "top_communities": set(),
                "top_clusters": set(),
                "top_personas": set(),
                "example_link": signal.link,
            },
        )
        row["pain_signals"] += 1
        row["top_communities"].add(signal.community)
        row["top_clusters"].add(signal.pain_cluster)
        row["top_personas"].add(signal.persona)

    rows = []
    for row in intents.values():
        rows.append(
            {
                **row,
                "top_communities": ", ".join(sorted(row["top_communities"])),
                "top_clusters": ", ".join(sorted(row["top_clusters"])),
                "top_personas": ", ".join(sorted(row["top_personas"])),
            }
        )
    return sorted(rows, key=lambda item: item["pain_signals"], reverse=True)
