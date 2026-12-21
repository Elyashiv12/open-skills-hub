# Public-source opportunity scan

Python 3.10+; standard library only. Copy this whole directory into your agent project's skills directory. No accounts, credentials, provider or local setup are assumed.

**Start a learning loop:** [Adaptive campaigns](references/adaptive-campaign.md). For a two-round synthetic demonstration, run `python examples/replay_adaptive.py` from this folder. It performs no network calls and leaves no campaign file behind.

From this folder:

```bash
python scripts/scan.py --topic "equipment return credit" --source facebook --source reddit
python scripts/scan.py --topic "equipment return credit" --source facebook --import-file examples/synthetic-results.json --as-of 2026-06-01
python -m unittest discover -s tests -v
```

- **Plan:** produces plain-text query strings serialized as JSON; no network.
- **Import:** accepts a JSON list or an object with a `results` list. Each row needs `url`; `title`, `content`/ `snippet` and `publishedDate` are optional. Reports candidate links, endpoint family and date status, never a verified incident. Use a path outside the skill to save output (`--output`); the CLI refuses overwrites. Fixtures are synthetic, not evidence.
- **Optional live discovery:** pass `--searx-url https://search.example.org/search --allow-network` to send only the query text to a SearXNG instance you are authorized to use. Configure JSON results on that instance yourself. Only HTTPS or HTTP literal loopback, no embedded credentials, redirects, site fetches or automatic fallbacks. The service and its underlying public search providers may log submitted queries. The CLI has bounded selections/requests, a timeout and no retry after provider errors. Disabled by default. Facebook means indexed public group posts/pages only, never private-group contents.
- **Recency:** two years by default, based on available publication date; unknown dates are labeled and not evidence. A publication time is not necessarily the event time.
- **Reading results:** `complete` means requests completed, not that all platforms were covered or that an opportunity exists. Empty results and requests that failed are separate states. `source` indicates matching URL, not proof of public accessibility. `provider` identifies the operation, not the publisher.
