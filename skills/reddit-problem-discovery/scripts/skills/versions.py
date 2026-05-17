from __future__ import annotations


RULESET_VERSIONS = {
    "intent_ruleset": "1.1.0",
    "pain_cluster_ruleset": "1.2.0",
    "signal_confidence_ruleset": "1.1.0",
    "query_optimizer_policy": "1.2.0",
    "curation_ruleset": "1.1.0",
    "reddit_fetch_strategy": "1.1.0",
}


def get_ruleset_versions() -> dict[str, str]:
    return dict(RULESET_VERSIONS)
