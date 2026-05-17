# reddit-problem-discovery

Reddit-based market/problem discovery skill for Codex and Claude Code.

## What It Does

- discovers customer pain language from Reddit posts
- classifies signals by cluster and intent (`billing`, `ap`, `reconciliation`)
- optimizes queries across cycles using quality/confidence KPIs
- exports curation-friendly evidence tables and review batches

## Install Locally

### Codex

```powershell
cd scripts
.\install_codex.ps1
```

### Claude Code

```powershell
cd scripts
.\install_claude_code.ps1
```

## Run A Research Cycle

```powershell
cd scripts
python discovery_agent.py --seed ..\config\finance_seed_queries.json --output ..\output_finance_run --cycles 2 --limit 25 --max-workers 2 --max-queries 80 --min-quality 0.6 --min-confidence 0.55 --review-batch
python curate_discovery.py --input ..\output_finance_run\pain_posts.csv --output ..\output_finance_run\curated_pain_posts.csv --limit 300
```

## Privacy Note

Do not commit generated outputs (`output*`), credentials, or local environment artifacts.
