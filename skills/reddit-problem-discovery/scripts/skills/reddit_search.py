from __future__ import annotations

import json
import random
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from socket import timeout as socket_timeout

from .models import Post


HEADERS = {"User-Agent": "python:reddit.problem.discovery:v1.0 (market research)"}
BASE_SEARCH_HOSTS = ["old.reddit.com", "www.reddit.com"]


def fetch_query(query: str, limit: int = 35) -> list[Post]:
    clean_query, subreddit = split_subreddit_query(query)
    payload = fetch_query_payload(clean_query, subreddit, limit)
    if not payload:
        return []

    posts: list[Post] = []
    for item in payload.get("data", {}).get("children", []):
        data = item.get("data", {})
        posts.append(
            Post(
                source="Reddit",
                query=query,
                title=data.get("title") or "",
                community=data.get("subreddit") or "",
                url="https://reddit.com" + (data.get("permalink") or ""),
                text=data.get("selftext") or "",
                score=int(data.get("score") or 0),
                comments=int(data.get("num_comments") or 0),
                created_utc=data.get("created_utc"),
            )
        )
    return posts


def fetch_query_payload(clean_query: str, subreddit: str | None, limit: int) -> dict:
    encoded = urllib.parse.quote(clean_query)
    for host in BASE_SEARCH_HOSTS:
        url = build_search_url(host, encoded, subreddit, limit)
        payload = request_with_retry(url)
        if payload:
            return payload
    return {}


def build_search_url(host: str, encoded_query: str, subreddit: str | None, limit: int) -> str:
    if subreddit:
        return (
            f"https://{host}/r/{urllib.parse.quote(subreddit)}/search.json?"
            f"q={encoded_query}&restrict_sr=on&limit={limit}&sort=relevance"
        )
    return f"https://{host}/search.json?q={encoded_query}&limit={limit}&sort=relevance"


def request_with_retry(url: str, max_attempts: int = 4) -> dict:
    for attempt in range(1, max_attempts + 1):
        request = urllib.request.Request(url, headers=HEADERS)
        time.sleep(random.uniform(0.9, 2.2))
        try:
            with urllib.request.urlopen(request, timeout=25) as response:
                if response.status != 200:
                    if should_retry_status(response.status) and attempt < max_attempts:
                        sleep_backoff(attempt)
                        continue
                    return {}
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if should_retry_status(exc.code) and attempt < max_attempts:
                sleep_backoff(attempt)
                continue
            return {}
        except (urllib.error.URLError, socket_timeout):
            if attempt < max_attempts:
                sleep_backoff(attempt)
                continue
            return {}
        except Exception:
            return {}
    return {}


def should_retry_status(status_code: int) -> bool:
    return status_code == 429 or 500 <= status_code <= 599


def sleep_backoff(attempt: int) -> None:
    backoff_seconds = min(20.0, (2 ** attempt) + random.uniform(0.2, 1.5))
    time.sleep(backoff_seconds)


def split_subreddit_query(query: str) -> tuple[str, str | None]:
    match = re.search(r"\s+subreddit:([A-Za-z0-9_]+)\s*$", query)
    if not match:
        return query, None
    subreddit = match.group(1)
    clean_query = query[: match.start()].strip()
    return clean_query, subreddit


def fetch_reddit_queries(queries: list[str], limit: int = 35, max_workers: int = 4) -> list[Post]:
    posts: list[Post] = []
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = [executor.submit(fetch_query, query, limit) for query in queries]
        for future in as_completed(futures):
            try:
                posts.extend(future.result())
            except Exception as exc:
                print(f"Search failed: {exc}")
    return posts


def sample_posts(queries: list[str], cycle: int) -> list[Post]:
    samples = [
        ("Accounting", "Month end close still takes 12 days", "We still export everything to Excel and nothing ties out between Stripe and QBO."),
        ("Netsuite", "Shipped but not invoiced workflow", "Orders are fulfilled but not billed until someone manually checks pending billing."),
        ("QuickBooks", "Forgot to invoice a customer again", "We delivered the project but the invoice never went out because it was tracked in a spreadsheet."),
        ("Bookkeeping", "Duplicate vendor payments cleanup", "AP paid the same vendor bill twice after the sync created two records."),
        ("FPandA", "Revenue numbers do not match CRM", "Salesforce ARR and finance revenue do not match, and we do manual adjustments every month."),
        ("stripe", "Stripe sync drops transactions", "Some usage charges do not sync to accounting and we only catch it during close."),
    ]
    posts: list[Post] = []
    for idx, query in enumerate(queries):
        community, title, text = samples[(idx + cycle - 1) % len(samples)]
        posts.append(
            Post(
                source="Reddit",
                query=query,
                title=title,
                community=community,
                url=f"https://reddit.com/r/{community}/comments/sample_{cycle}_{idx}",
                text=text,
                score=10 + idx,
                comments=3 + (idx % 7),
            )
        )
    return posts
