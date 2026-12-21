---
name: facebook-public-pain-research
description: Find and evaluate indexed public Facebook posts about recurring problems and workarounds. Use for public group and page discovery, not private groups, account access or personal profiling.
---

# Public Facebook pain research

Define a workflow and audience in their own language. Run two queries with a permitted external index or manual public search: a group-post query (`site:facebook.com/groups`, actor + failure phrase) and a public-page query (`site:facebook.com`, topic + workaround phrase). Try one alternate term if coverage is sparse. Do not put private names or account information in queries.

Keep post/permalink results only. Reject login pages, group homepages and list pages. Treat links and snippets as candidates. Open the original only if freely accessible and permitted; otherwise mark unavailable. Do not sign in, use cookies, enter groups, solve access challenges or collect private posts/comments. Do not automatically publish or contact anyone.

For each usable original record a URL, observed event/date, who experienced the workflow in general terms, problem, workaround, and what the evidence does not prove. Group repeats and cross-posts into one incident. Cross-check independently on another public source; a cross-post is not independent. If all results are inaccessible, report that and don't claim there is no pain.

Optional deterministic helper: [Public-source opportunity scan](../public-source-opportunity-scan/README.md) with `--source facebook`. This workflow also works standalone without that helper.
