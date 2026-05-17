from __future__ import annotations

import argparse
import json
from pathlib import Path

from skills.dedupe import dedupe_posts, dedupe_signals
from skills.export_table import export_run
from skills.models import DiscoveryRun
from skills.pain_extract import extract_pain_signals
from skills.query_expand import expand_seed_queries
from skills.query_optimizer import optimize_queries
from skills.reddit_search import fetch_reddit_queries, sample_posts
from skills.versions import get_ruleset_versions
from skills.codex_review import write_review_batch, write_review_labels_template
from skills.feedback import load_query_feedback


BASE_DIR = Path(__file__).resolve().parent


def load_seed_config(path: Path) -> tuple[list[str], list[str]]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return data["seed_problems"], data.get("target_communities", [])


def run_discovery(
    seed_path: Path,
    output_dir: Path,
    cycles: int,
    limit: int,
    offline_sample: bool,
    max_workers: int,
    review_batch: bool,
    target_signals: int | None,
    max_queries: int,
    min_quality: float,
    min_confidence: float,
    feedback_csv: Path | None,
) -> DiscoveryRun:
    seed_problems, communities = load_seed_config(seed_path)
    active_queries = expand_seed_queries(seed_problems, communities=communities)
    active_queries = active_queries[:max_queries]
    all_posts = []
    all_signals = []
    query_reports = []
    feedback_adjustments = load_query_feedback(feedback_csv)

    cycle = 1
    max_cycles = max(cycles, 12) if target_signals else cycles
    while cycle <= max_cycles and (cycle <= cycles or (target_signals and len(all_signals) < target_signals and active_queries)):
        if offline_sample:
            posts = sample_posts(active_queries[:12], cycle=cycle)
        else:
            posts = fetch_reddit_queries(active_queries, limit=limit, max_workers=max_workers)

        posts = dedupe_posts(posts)
        signals = extract_pain_signals(posts)
        signals = dedupe_signals(signals)

        query_report, active_queries = optimize_queries(
            previous_queries=active_queries,
            posts=posts,
            signals=signals,
            seed_problems=seed_problems,
            communities=communities,
            min_quality=min_quality,
            min_confidence=min_confidence,
            feedback_adjustments=feedback_adjustments,
        )

        query_reports.extend(query_report)
        all_posts.extend(posts)
        all_signals.extend(signals)
        all_posts = dedupe_posts(all_posts)
        all_signals = dedupe_signals(all_signals)
        cycle += 1

    run = DiscoveryRun(
        posts=all_posts,
        pain_signals=all_signals,
        query_reports=query_reports,
        metadata={
            "seed_config": str(seed_path),
            "cycles_requested": cycles,
            "limit_per_query": limit,
            "max_workers": max_workers,
            "max_queries": max_queries,
            "min_quality": min_quality,
            "min_confidence": min_confidence,
            "ruleset_versions": get_ruleset_versions(),
        },
    )
    export_run(run, output_dir)
    if review_batch:
        write_review_batch(all_posts, output_dir / "codex_review_batch.md")
        write_review_labels_template(all_posts, output_dir / "review_labels_template.csv")
    return run


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Reddit problem discovery loop")
    parser.add_argument("--seed", type=Path, default=BASE_DIR / "config" / "seed_queries.json")
    parser.add_argument("--output", type=Path, default=BASE_DIR / "output")
    parser.add_argument("--cycles", type=int, default=2)
    parser.add_argument("--limit", type=int, default=35)
    parser.add_argument("--max-workers", type=int, default=4)
    parser.add_argument("--offline-sample", action="store_true")
    parser.add_argument("--review-batch", action="store_true", help="Write a Markdown batch for Codex to analyze directly")
    parser.add_argument("--target-signals", type=int, default=None, help="Continue cycles until at least this many unique pain signals are found")
    parser.add_argument("--max-queries", type=int, default=120, help="Cap active search queries per run")
    parser.add_argument("--min-quality", type=float, default=0.52, help="Minimum query quality to keep low-signal queries")
    parser.add_argument("--min-confidence", type=float, default=0.45, help="Minimum average signal confidence for signal-driven keep decisions")
    parser.add_argument("--feedback-csv", type=Path, default=None, help="Optional curated feedback CSV with review_label column (keep/maybe/drop)")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    run = run_discovery(
        seed_path=args.seed,
        output_dir=args.output,
        cycles=args.cycles,
        limit=args.limit,
        offline_sample=args.offline_sample,
        max_workers=args.max_workers,
        review_batch=args.review_batch,
        target_signals=args.target_signals,
        max_queries=args.max_queries,
        min_quality=args.min_quality,
        min_confidence=args.min_confidence,
        feedback_csv=args.feedback_csv,
    )
    print(f"Posts: {len(run.posts)}")
    print(f"Pain signals: {len(run.pain_signals)}")
    print(f"Query reports: {len(run.query_reports)}")
    print(f"Output: {args.output.resolve()}")


if __name__ == "__main__":
    main()
