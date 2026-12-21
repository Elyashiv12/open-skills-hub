# Adaptive campaigns

Use one state file per business problem. A campaign remembers what was already queried, seen and reviewed; it does not bulk copy the original sites. The CLI plans in English or Hebrew and uses a separate vocabulary for disclosures. Generic search terms are safe to review; never put customer records, names, unpublished company details or secrets in a campaign's external query fields.

## Round one

From the repository root (replace campaign.json with a path in your private work area):

```bash
python skills/facebook-public-pain-research/scripts/run.py --state campaign.json init --topic "equipment return credit" --audience "repair shop operator"
python skills/facebook-public-pain-research/scripts/run.py --state campaign.json plan --budget 8
```

For a different source mix replace the launcher with `skills/public-source-opportunity-scan/scripts/adaptive_scan.py` and choose `--source facebook --source reddit --source forums` (or other profiles). Add `--language he`, `--mode radar` for broader discovery, or `--mode product` to assess existing tools and product-fit leads. Optionally provide up to 12 explicit `--term` aliases. For a plan, the budget is 2–24 and at least the number of configured sources. Include a counterexample and several source/angle combinations (including real customer requests and peer-advice threads), not one successful-looking phrase repeated.

## Collect results (offline by default)

- For a search done in an approved source, save the results as JSON, then run `import-hits --query-id QUERY_ID --json-file results.json`. Use the ID from the plan. Importing links does not verify the original or reach the network.
- If permitted, `run-public --searx-url https://search.example.org/search --allow-network` sends inspected public query strings to your authorized search endpoint. It does not fetch the returned pages, sign in, or scan groups behind an access wall. No repeated request for a completed query. Provider failures are logged, not interpreted as zero hits.
- Run `report` for candidate links and phrase/classification hints. Hints are unverified and do not advance a case. Open originals separately where allowed. Save only short necessary observations. For private or consented material use an opaque local reference, no outbound query or private export.

## Extract useful material without leaving your computer

For a permitted saved text or transcript, run `extract-local --text-file authorized.txt --limit 8`. This ranks short passages by the topic and problem/workaround language and includes a line number. Excerpts are unverified drafts; nothing is written into the campaign or sent externally by this command. Read them in context before manually reviewing.

## Review and improve

Provide a JSON array to `review --json-file review.json`. Example public row (substitute a real candidate and incident ID):

```json
{"query_id":"ID_FROM_PLAN","origin":"public","url":"URL_FROM_REPORT",
 "original_checked":true,"event_date":"2026-05-04","independence_group":"incident-1",
 "label":"workaround","observation":"Operator used a spreadsheet to match the credits.",
 "author_role":"operator","approved_phrase":"used a spreadsheet"}
```

For an authorized offline record use `{"origin":"authorized-local","local_ref":"opaque-1","original_checked":true,"event_date":"2026-05-04","independence_group":"incident-2","label":"firsthand","observation":"A local, permitted workflow observation."}`. This material stays in the local report only; use `report --public-only` to omit private notes. Never acquire private material without authorization or bypass a platform restriction.

Accepted labels: `firsthand`, `workaround`, `counterevidence`, `promotion`, `off-topic`, `duplicate`, `unavailable`, `background`. Use the event date, not the index result date. Unchecked/undated candidates stay unresolved. Independent useful or opposing observations increase smoothed query-family yield; duplicates do not inflate it. A reviewed public phrase of 2–5 words can be explicitly approved if it occurs in the observation. Approval means the short generic phrase may appear in later public searches; never approve an identifying or confidential phrase.

Run another `plan` and compare its rankings, reserve for counterevidence, and approved vocabulary. As long as there are new variants the loop can continue; don't run more than you can review. This is not an autonomous demand, prevalence or willingness-to-pay estimator. Evidence still needs source independence and business judgment.
