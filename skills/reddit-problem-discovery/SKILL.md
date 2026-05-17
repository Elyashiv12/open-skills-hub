---
name: reddit-problem-discovery
description: General Reddit market-research workflow for discovering customer pain language, communities, personas, tools, and better search queries. Use when Codex needs to mine Reddit posts for problem discovery, summarize market signals, curate duplicate-free evidence tables, or iteratively improve search phrases from real user wording.
---

# Reddit Problem Discovery

## Overview

Use this skill to run a reusable Reddit research loop for market discovery. It helps turn founder hypotheses into evidence tables of real posts, customer-language pain phrases, communities, personas, tools, and improved search queries.

Python handles search, extraction, deduplication, and exports. Codex should remain the language analyst: review the evidence batch, identify false positives, refine queries, and write the final insight report.

## Quick Start

From this skill folder:

```powershell
cd scripts
python discovery_agent.py --seed ..\config\general_seed_queries.json --output ..\output --cycles 1 --limit 25 --max-workers 2 --max-queries 70 --review-batch
python curate_discovery.py --input ..\output\pain_posts.csv --output ..\output\curated_pain_posts.csv --limit 300
```

Strict mode + feedback-aware query tuning:

```powershell
python discovery_agent.py --seed ..\config\finance_seed_queries.json --output ..\output_strict --cycles 2 --limit 25 --max-workers 2 --max-queries 80 --min-quality 0.6 --min-confidence 0.55 --feedback-csv ..\output\curated_pain_posts_labeled.csv --review-batch
```

Generate a review batch for Codex/manual analysis:

```powershell
python discovery_agent.py --seed ..\config\general_seed_queries.json --output ..\output --cycles 1 --limit 25 --max-workers 2 --max-queries 70 --review-batch
```

Merge multiple curated runs:

```powershell
python merge_curated.py --existing ..\output\curated_pain_posts.csv --new ..\output_risk\curated_risk_posts.csv --output ..\output\merged_pain_posts.csv --limit 1000
```

## Workflow

1. Define seed hypotheses in a config JSON file.
2. List target subreddits in the same config.
3. Run `discovery_agent.py`.
4. Inspect `output/codex_review_batch.md` as the true language-model review surface.
5. Curate candidates with `curate_discovery.py`.
6. Remove duplicates and merge runs with `merge_curated.py`.
7. Write a final report that separates high-confidence insights from noisy coverage.

Optional active-learning loop:

- Add a `review_label` column to curated CSV with values `keep`, `maybe`, `drop`.
- Pass that file to `--feedback-csv` in the next run.
- Query retention gets a bonus/penalty from this historical feedback.
- When `--review-batch` is enabled, the run also writes `review_labels_template.csv` for fast labeling.

## Config Format

Configs live in `config/` and use this structure:

```json
{
  "seed_problems": [
    "manual reconciliation",
    "forgot to invoice",
    "duplicate vendor payment"
  ],
  "target_communities": [
    "Accounting",
    "QuickBooks",
    "Netsuite"
  ]
}
```

Adapt both lists for the market being researched. Good configs combine:

- founder/internal problem language
- customer wording guesses
- system/tool names
- job-to-be-done phrases
- subreddit communities where the persona actually appears

## Quality Rules

Do not treat raw search output as the final answer.

Use these tiers:

- `raw_posts.csv`: broad coverage only.
- `pain_posts.csv`: machine-extracted candidate signals.
- curated CSV: working research table.
- Codex-reviewed report: final insight layer.

Always sample rows from each cluster before trusting counts. Watch for false positives from broad terms such as `manual`, `wrong`, `duplicate`, `close`, `forgot`, `broken`, and `nightmare`.

Resilience and versioning:

- Reddit fetch uses retry/backoff and host fallback (`old.reddit.com` then `www.reddit.com`) for 429/5xx/timeout scenarios.
- Each run exports `ruleset_versions.json` so insight tables can be traced to the exact ruleset generation.

## Recommended Output Columns

The exported table should support:

- `pain_cluster`
- `intent`
- `exact_phrase`
- `source`
- `community`
- `persona`
- `tool`
- `query`
- `engagement`
- `link`
- `evidence_title`

When writing a final report, add qualitative fields if useful:

- `keep/maybe/drop`
- `why_it_matters`
- `better_search_queries`
- `buyer/persona hypothesis`
- `product wedge`

## Query Evolution

After every run, ask:

- Which exact phrases did users use instead of our internal terms?
- Which queries produced high-quality posts?
- Which queries produced irrelevant viral/noisy posts?
- Which communities generated repeated pain?
- Which tools or workflows appear repeatedly?

Keep concrete phrases. Drop abstract positioning language.

Examples:

- Prefer `forgot to invoice customer` over `revenue leakage`.
- Prefer `bank feeds don't sync` over `financial data integrity`.
- Prefer `paid same invoice twice` over `AP risk`.
- Prefer `month end close Excel checklist` over `close automation`.

## Reporting Pattern

A good final report includes:

1. Executive summary.
2. Dataset size and quality caveat.
3. Cluster distribution.
4. Community distribution.
5. Persona/tool distribution.
6. Repeated customer language.
7. Strongest communities and why.
8. Search queries that worked.
9. Search queries to prune.
10. Recommended product wedges or next research loops.

## Included Scripts

- `scripts/discovery_agent.py`: orchestrates search, extraction, query optimization, and exports.
- `scripts/curate_discovery.py`: filters and ranks candidate pain signals.
- `scripts/merge_curated.py`: merges curated datasets without duplicate `link + exact_phrase`.
- `scripts/reclassify_table.py`: reclassifies existing tables after cluster rule changes.
- `scripts/skills/*.py`: reusable modules for search, dedupe, extraction, persona/tool detection, and export.

## References

- `references/example_report_1000_en.md`: example English report format for a broad Reddit corpus.
- `references/research_playbook.md`: compact playbook for planning and reviewing runs.
