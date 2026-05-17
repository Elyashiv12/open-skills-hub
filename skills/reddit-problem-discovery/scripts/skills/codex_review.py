from __future__ import annotations

import csv
from pathlib import Path

from .models import Post


def write_review_batch(posts: list[Post], path: Path, max_posts: int = 40) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Reddit Problem Discovery Review Batch",
        "",
        "Use Codex as the language-model analyst for this batch.",
        "For each relevant post, extract customer language, persona, community, tool, and better next queries.",
        "",
    ]

    for index, post in enumerate(posts[:max_posts], start=1):
        lines.extend(
            [
                f"## Post {index}",
                f"- source: {post.source}",
                f"- query: {post.query}",
                f"- community: {post.community}",
                f"- score: {post.score}",
                f"- comments: {post.comments}",
                f"- url: {post.url}",
                f"- title: {post.title}",
                "",
                "```text",
                post.text[:3000] if post.text else "(no selftext)",
                "```",
                "",
            ]
        )

    path.write_text("\n".join(lines), encoding="utf-8")


def write_review_labels_template(posts: list[Post], path: Path, max_posts: int = 200) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    seen = set()
    for post in posts:
        key = (post.url.strip(), post.query.strip().lower())
        if key in seen:
            continue
        seen.add(key)
        rows.append(
            {
                "query": post.query,
                "url": post.url,
                "community": post.community,
                "title": post.title,
                "review_label": "",
                "review_notes": "",
            }
        )
        if len(rows) >= max_posts:
            break

    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["query", "url", "community", "title", "review_label", "review_notes"])
        writer.writeheader()
        writer.writerows(rows)
