from __future__ import annotations

import re

from .models import PainSignal, Post


def dedupe_posts(posts: list[Post]) -> list[Post]:
    seen = set()
    unique = []
    for post in posts:
        key = post.url or normalize(post.title)
        if key not in seen:
            seen.add(key)
            unique.append(post)
    return unique


def dedupe_signals(signals: list[PainSignal]) -> list[PainSignal]:
    seen = set()
    unique = []
    for signal in sorted(signals, key=lambda item: (item.confidence_score, item.engagement), reverse=True):
        canonical = signal.canonical_phrase or normalize(signal.exact_phrase)
        key = (canonical, signal.link)
        if key not in seen:
            seen.add(key)
            unique.append(signal)
    return unique


def normalize(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()
