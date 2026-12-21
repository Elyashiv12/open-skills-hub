"""Plan and ingest public search candidates without visiting the result URLs."""
from __future__ import annotations
import argparse
from datetime import date, datetime, timezone
from html.parser import HTMLParser
import json
from pathlib import Path
import sys
from urllib.error import URLError
from urllib.parse import urlencode, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from sources import PROFILES, candidate, plan

MAX_BYTES = 2_000_000
MAX_ROWS = 1000

class PlainText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.skip = None
    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style") and not self.skip:
            self.skip = tag
    def handle_endtag(self, tag):
        if tag == self.skip:
            self.skip = None
    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)

def clean(value, limit):
    parser = PlainText()
    if isinstance(value, str):
        parser.feed(value[:8000])
        parser.close()
    return " ".join(" ".join(parser.parts).split())[:limit]

def cutoff_for(as_of, years):
    try:
        return as_of.replace(year=as_of.year-years)
    except ValueError:
        return as_of.replace(year=as_of.year-years, day=28)

def publication_date(raw):
    if not isinstance(raw, str):
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError:
        pass
    try:
        dt = datetime.fromisoformat(raw)
        return dt.astimezone(timezone.utc).date() if dt.tzinfo else dt.date()
    except ValueError:
        return None

def records(payload):
    if isinstance(payload, dict):
        payload = payload.get("results")
    if not isinstance(payload, list) or len(payload) > MAX_ROWS:
        raise ValueError("Expected a bounded JSON result list.")
    return payload

def triage(items, selected, as_of, years, provider):
    rows = {}
    counts = dict(invalid=0, outside_scope=0, out_of_window=0, duplicate=0)
    cutoff = cutoff_for(as_of, years)
    conflicts = set()
    for raw in items:
        if not isinstance(raw, dict) or not (result := candidate(raw.get("url"))):
            counts["invalid"] += 1
            continue
        source, url = result
        if source not in selected:
            counts["outside_scope"] += 1
            continue
        pub = publication_date(raw.get("publishedDate", raw.get("published_date")))
        normalized = pub.isoformat() if pub else None
        if pub and not cutoff <= pub <= as_of:
            counts["out_of_window"] += 1
            continue
        row = {"source": source, "provider": provider, "url": url,
               "title": clean(raw.get("title"), 200),
               "snippet": clean(raw.get("content", raw.get("snippet")), 480),
               "published_date": normalized, "date_status": "provider_reported" if pub else "unknown",
               "evidence_status": "candidate_only"}
        prev = rows.get(url)
        if prev is None:
            rows[url] = row
            continue
        counts["duplicate"] += 1
        if normalized and prev["published_date"] and normalized != prev["published_date"]:
            conflicts.add(url)
            prev.update(published_date=None, date_status="conflicting")
        elif normalized and not prev["published_date"] and url not in conflicts:
            prev.update(published_date=normalized, date_status="provider_reported")
    return list(rows.values()), counts

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def endpoint(value):
    try:
        p = urlsplit(value)
        port = p.port
    except (ValueError, UnicodeError):
        raise ValueError("Invalid search endpoint.") from None
    if (not p.hostname or p.username or p.password or p.query or p.fragment or
        any(ch.isspace() or ord(ch)<32 or ch == '\\' for ch in value) or
        p.path not in ("", "/", "/search") or port == 0):
        raise ValueError("Use an authorized endpoint with no credentials, query, fragment or extra path.")
    if p.scheme != "https" and not (p.scheme == "http" and p.hostname in {"127.0.0.1", "::1"}):
        raise ValueError("Use HTTPS or HTTP literal loopback.")
    return urlunsplit((p.scheme, p.netloc, "/search", "", ""))

def query_search(url, query, timeout, limit):
    url = url + "?" + urlencode({"format": "json", "q": query})
    req = Request(url, headers={"Accept": "application/json", "User-Agent": "public-source-opportunity-scan/1"})
    with build_opener(NoRedirect()).open(req, timeout=timeout) as response:
        if response.headers.get_content_type() != "application/json":
            raise ValueError("Provider did not return JSON.")
        raw = response.read(MAX_BYTES+1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Provider response exceeds size limit.")
    payload = json.loads(raw)
    if isinstance(payload, dict) and payload.get("unresponsive_engines"):
        raise ValueError("Provider reported unavailable upstream engines.")
    return records(payload)[:limit]

def read_import(path):
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES+1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Import exceeds size limit.")
    return records(json.loads(raw.decode("utf-8-sig")))

def run(args, fetch=query_search):
    sources = list(dict.fromkeys(args.source or ["facebook", "reddit", "forums"]))
    queries = plan(args.topic, sources, args.audience)
    if args.searx_url and (not args.allow_network or len(sources) > 4):
        raise ValueError("Live search needs --allow-network and at most four selected sources.")
    if args.allow_network and not args.searx_url:
        raise ValueError("--allow-network is only used with --searx-url.")
    mode, provider, items, attempts = "plan", None, [], []
    if args.import_file:
        mode, provider, items = "import", "manual_import", read_import(args.import_file)
    elif args.searx_url:
        mode, provider = "search", "searxng"
        url = endpoint(args.searx_url)
        for query in queries:
            try:
                got = fetch(url, query["query"], args.timeout, args.limit)
            except (OSError, ValueError, URLError):
                attempts.append({**query, "status": "provider_error", "count": None})
                continue
            attempts.append({**query, "status": "ok" if got else "empty", "count": len(got)})
            items.extend(row for row in got if isinstance(row, dict) and
                         (match := candidate(row.get("url"))) and match[0] == query["source"])
    candidates, counts = triage(items, sources, args.as_of, args.years, provider)
    errors = sum(a["status"] == "provider_error" for a in attempts)
    coverage = ("not_run" if mode == "plan" else "failed" if errors and errors == len(attempts)
                else "partial" if errors else "complete")
    return {"mode": mode, "coverage": coverage, "as_of": args.as_of.isoformat(),
            "earliest_publication": cutoff_for(args.as_of, args.years).isoformat(),
            "queries": queries, "attempts": attempts, "counts": counts, "candidates": candidates}

def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--topic", required=True)
    p.add_argument("--audience", default="")
    p.add_argument("--source", action="append", choices=sorted(PROFILES))
    group = p.add_mutually_exclusive_group()
    group.add_argument("--import-file", type=Path)
    group.add_argument("--searx-url")
    p.add_argument("--allow-network", action="store_true")
    p.add_argument("--as-of", type=date.fromisoformat, default=datetime.now(timezone.utc).date())
    p.add_argument("--years", type=int, choices=(1, 2, 3, 4, 5), default=2)
    p.add_argument("--timeout", type=int, choices=range(1, 11), default=6)
    p.add_argument("--limit", type=int, choices=range(1, 21), default=8)
    p.add_argument("--output", type=Path)
    return p

def main():
    p = parser()
    args = p.parse_args()
    try:
        report = run(args)
        result = json.dumps(report, ensure_ascii=True, indent=2) + "\n"
        if args.output:
            with args.output.open("x", encoding="utf-8") as f:
                f.write(result)
        else:
            sys.stdout.write(result)
    except (OSError, ValueError) as exc:
        p.exit(2, f"scan: {exc}\n")
    return 1 if report["coverage"] == "failed" else 0

if __name__ == "__main__":
    raise SystemExit(main())
