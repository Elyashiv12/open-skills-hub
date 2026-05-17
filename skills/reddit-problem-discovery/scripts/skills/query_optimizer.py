from __future__ import annotations

from collections import Counter, defaultdict

from .intent import detect_intent
from .models import PainSignal, Post, QueryReport
from .query_expand import expand_seed_queries

INTENT_THRESHOLDS = {
    "billing": {"min_quality": 0.56, "min_confidence": 0.5},
    "ap": {"min_quality": 0.58, "min_confidence": 0.52},
    "reconciliation": {"min_quality": 0.54, "min_confidence": 0.48},
    "default": {"min_quality": 0.52, "min_confidence": 0.45},
}


def optimize_queries(
    previous_queries: list[str],
    posts: list[Post],
    signals: list[PainSignal],
    seed_problems: list[str],
    communities: list[str],
    min_quality: float = 0.52,
    min_confidence: float = 0.45,
    feedback_adjustments: dict[str, float] | None = None,
    max_queries: int = 45,
) -> tuple[list[QueryReport], list[str]]:
    posts_by_query: dict[str, list[Post]] = defaultdict(list)
    signals_by_query: dict[str, list[PainSignal]] = defaultdict(list)
    for post in posts:
        posts_by_query[post.query].append(post)
    for signal in signals:
        signals_by_query[signal.query].append(signal)

    reports = []
    keep_queries = []
    feedback_adjustments = feedback_adjustments or {}
    for query in previous_queries:
        query_posts = posts_by_query.get(query, [])
        query_signals = signals_by_query.get(query, [])
        community_counts = Counter(p.community for p in query_posts if p.community)
        quality = score_query_quality(query_posts, query_signals)
        feedback_bonus = feedback_adjustments.get(query.lower().strip(), 0.0)
        adjusted_quality = max(0.0, min(1.0, quality + feedback_bonus))
        intent = detect_intent(query)
        intent_quality, intent_confidence = resolve_intent_thresholds(
            intent=intent,
            base_min_quality=min_quality,
            base_min_confidence=min_confidence,
        )
        keep = should_keep_query(
            query_posts,
            query_signals,
            adjusted_quality,
            min_quality=intent_quality,
            min_confidence=intent_confidence,
        )
        precision, avg_conf = estimate_precision_and_confidence(query_posts, query_signals)
        reason = build_query_reason(
            query_posts,
            query_signals,
            adjusted_quality,
            keep,
            intent=intent,
            min_quality=intent_quality,
            min_confidence=intent_confidence,
        )
        reports.append(
            QueryReport(
                query=query,
                results=len(query_posts),
                pain_signals=len(query_signals),
                communities=", ".join(c for c, _ in community_counts.most_common(3)),
                keep=keep,
                quality_score=adjusted_quality,
                precision_estimate=precision,
                avg_confidence=avg_conf,
                reason=reason,
            )
        )
        if keep:
            keep_queries.append(query)

    strong_signals = sorted(signals, key=lambda s: (s.confidence_score, s.engagement), reverse=True)
    learned_phrases = [signal.exact_phrase for signal in strong_signals[:35]]
    learned_queries = build_queries_from_phrases(learned_phrases)
    baseline = expand_seed_queries(seed_problems, communities=communities)
    next_queries = keep_queries + learned_queries + baseline[:10]
    return reports, unique_keep_order(next_queries)[:max_queries]


def build_queries_from_phrases(phrases: list[str]) -> list[str]:
    queries = []
    candidate_terms = [
        "forgot to invoice",
        "not billed",
        "not invoiced",
        "pending billing",
        "nothing ties out",
        "manual adjustments",
        "reconciling in Excel",
        "does not sync",
        "paid twice",
        "duplicate vendor payment",
        "wrong price on invoice",
        "close takes",
    ]
    for phrase in phrases:
        normalized = phrase.lower()
        for term in candidate_terms:
            if term in normalized:
                queries.append(term)
    return queries


def score_query_quality(posts: list[Post], signals: list[PainSignal]) -> float:
    if not posts and not signals:
        return 0.0

    post_count = len(posts)
    signal_count = len(signals)
    unique_communities = len({p.community for p in posts if p.community})
    avg_confidence = sum(s.confidence_score for s in signals) / signal_count if signal_count else 0.0

    coverage_score = min(1.0, post_count / 8)
    signal_score = min(1.0, signal_count / 5)
    diversity_score = min(1.0, unique_communities / 3)
    confidence_score = avg_confidence

    quality = (
        0.25 * coverage_score
        + 0.35 * signal_score
        + 0.15 * diversity_score
        + 0.25 * confidence_score
    )
    return round(quality, 3)


def should_keep_query(
    posts: list[Post],
    signals: list[PainSignal],
    quality: float,
    min_quality: float,
    min_confidence: float,
) -> bool:
    avg_conf = sum(s.confidence_score for s in signals) / max(1, len(signals))
    if len(signals) >= 2:
        return avg_conf >= min_confidence
    if len(posts) >= 4 and quality >= max(0.38, min_quality - 0.14):
        return True
    return quality >= min_quality


def estimate_precision_and_confidence(posts: list[Post], signals: list[PainSignal]) -> tuple[float, float]:
    if not posts:
        return 0.0, 0.0
    precision = min(1.0, len(signals) / len(posts))
    avg_conf = sum(s.confidence_score for s in signals) / max(1, len(signals))
    return round(precision, 3), round(avg_conf, 3)


def build_query_reason(
    posts: list[Post],
    signals: list[PainSignal],
    quality: float,
    keep: bool,
    intent: str,
    min_quality: float,
    min_confidence: float,
) -> str:
    threshold_info = f"intent={intent}, minQ={min_quality:.2f}, minC={min_confidence:.2f}"
    if keep and signals:
        avg_conf = sum(s.confidence_score for s in signals) / max(1, len(signals))
        return f"kept: pain language found (quality={quality:.2f}, conf={avg_conf:.2f}, {threshold_info})"
    if keep:
        return f"kept: enough relevant posts (quality={quality:.2f}, {threshold_info})"
    return f"dropped: low yield (quality={quality:.2f}, {threshold_info})"


def resolve_intent_thresholds(intent: str, base_min_quality: float, base_min_confidence: float) -> tuple[float, float]:
    defaults = INTENT_THRESHOLDS.get(intent, INTENT_THRESHOLDS["default"])
    return max(base_min_quality, defaults["min_quality"]), max(base_min_confidence, defaults["min_confidence"])


def unique_keep_order(items: list[str]) -> list[str]:
    seen = set()
    output = []
    for item in items:
        key = item.lower().strip()
        if key and key not in seen:
            seen.add(key)
            output.append(item)
    return output
