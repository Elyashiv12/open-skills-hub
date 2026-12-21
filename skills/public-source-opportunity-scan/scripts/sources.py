"""Search profiles and strict candidate URL parsing. No I/O."""
from __future__ import annotations
import re
from urllib.parse import parse_qs, urlencode, urlsplit, urlunsplit

PROFILES = {
    "facebook": ("facebook.com/groups", "facebook.com"),
    "reddit": ("reddit.com/r",),
    "quora": ("quora.com",),
    "forums": ("stackexchange.com/questions", "news.ycombinator.com/item"),
    "linkedin": ("linkedin.com/posts",),
    "x": ("x.com",),
    "instagram": ("instagram.com/p",),
    "tiktok": ("tiktok.com",),
    "youtube": ("youtube.com/watch",),
    "g2": ("g2.com/products",),
    "capterra": ("capterra.com",),
    "trustpilot": ("trustpilot.com/review",),
    "yelp": ("yelp.com/biz",),
    "app-stores": ("apps.apple.com", "play.google.com/store/apps"),
    "bbb": ("bbb.org/us",),
    "nextdoor": ("nextdoor.com/p",),
    "shopify": ("apps.shopify.com",),
    "chrome-store": ("chromewebstore.google.com/detail",),
    "sec": ("sec.gov/Archives/edgar/data",),
    "tase": ("mayafiles.tase.co.il",),
}
ALIASES = {
    "www.facebook.com": "facebook.com", "m.facebook.com": "facebook.com",
    "www.reddit.com": "reddit.com", "old.reddit.com": "reddit.com",
    "www.quora.com": "quora.com", "www.linkedin.com": "linkedin.com",
    "www.x.com": "x.com", "twitter.com": "x.com", "www.twitter.com": "x.com",
    "www.instagram.com": "instagram.com", "www.tiktok.com": "tiktok.com",
    "www.youtube.com": "youtube.com", "m.youtube.com": "youtube.com",
    "www.g2.com": "g2.com", "www.capterra.com": "capterra.com",
    "www.trustpilot.com": "trustpilot.com", "www.yelp.com": "yelp.com",
    "www.sec.gov": "sec.gov", "www.bbb.org": "bbb.org", "www.nextdoor.com": "nextdoor.com",
}
FORUMS = {"stackexchange.com", "superuser.com", "serverfault.com", "stackoverflow.com",
          "webapps.stackexchange.com", "workplace.stackexchange.com", "softwareengineering.stackexchange.com"}
ID = r"[A-Za-z0-9_-]+"
SAFE_TEXT = re.compile(r'[\w .,/&()+-]{1,140}', re.UNICODE)

def plan(topic, sources, audience=""):
    nt = " ".join(topic.split())
    na = " ".join(audience.split())
    if not SAFE_TEXT.fullmatch(nt) or (na and not SAFE_TEXT.fullmatch(na)):
        raise ValueError("Use 1–140 plain characters per topic or audience; no query operators or URLs.")
    if any(x in (nt + ' ' + na).casefold() for x in ("http://", "https://", "www.", "@")):
        raise ValueError("Use only generic query terms.")
    terms = f'"{nt}"' + (f' "{na}"' if na else "")
    rows = []
    for source in dict.fromkeys(sources):
        primary, *others = PROFILES[source]
        tails = ('"problem"', '"workaround"')
        if source in ("sec", "tase"):
            tails = ('"financial statements"', '"notes"')
        for i, tail in enumerate(tails):
            site = others[0] if i and others else primary
            rows.append({"source": source, "angle": ("firsthand-or-primary", "alternative")[i],
                         "query": f"site:{site} {terms} {tail}"})
    return rows

def _result(source, host, path, query=()):
    public_host = {"facebook.com": "www.facebook.com", "reddit.com": "www.reddit.com",
                   "youtube.com": "www.youtube.com", "sec.gov": "www.sec.gov",
                   "instagram.com": "www.instagram.com", "tiktok.com": "www.tiktok.com",
                   "linkedin.com": "www.linkedin.com", "g2.com": "www.g2.com",
                   "capterra.com": "www.capterra.com", "trustpilot.com": "www.trustpilot.com",
                   "quora.com": "www.quora.com", "yelp.com": "www.yelp.com"}.get(host, host)
    return source, urlunsplit(("https", public_host, path, urlencode(query), ""))

def candidate(raw):
    if not isinstance(raw, str) or len(raw) > 2048 or re.search(r"[\x00-\x20\x7f\\]", raw):
        return None
    try:
        p = urlsplit(raw)
        host = p.hostname
        if p.scheme not in ("https", "http") or not host or p.username or p.password or p.port is not None:
            return None
        path = p.path.rstrip("/")
        if "%" in path or "//" in path or any(x in (".", "..") for x in path.split("/")):
            return None
        q = parse_qs(p.query, max_num_fields=30)
    except (ValueError, UnicodeError):
        return None
    host = ALIASES.get(host, host)
    match = lambda regex: re.fullmatch(regex, path)
    if host == "facebook.com":
        matchp = match(rf"/groups/({ID})/(?:posts|permalink)/(\d+)")
        if matchp:
            return _result("facebook", host, f"/groups/{matchp[1]}/posts/{matchp[2]}")
        if path in ("/story.php", "/permalink.php"):
            story, page = q.get("story_fbid", []), q.get("id", [])
            if len(story) == len(page) == 1 and re.fullmatch(ID, story[0]) and re.fullmatch(r"\d+", page[0]):
                return _result("facebook", host, "/permalink.php", (("story_fbid", story[0]), ("id", page[0])))
        if match(rf"/{ID}/posts/{ID}") and path.split("/")[1].lower() not in {"login", "groups", "l.php", "sharer", "share"}:
            return _result("facebook", host, path)
    elif host == "reddit.com":
        m = re.match(rf"^/r/{ID}/comments/([a-z0-9]+)(?:/|$)", path, flags=re.I)
        if m: return _result("reddit", host, "/comments/" + m[1].lower())
        if match(r"/comments/[a-z0-9]+"): return _result("reddit", host, path)
    elif host == "news.ycombinator.com" and path == "/item":
        ids = q.get("id", [])
        if len(ids) == 1 and ids[0].isdigit(): return _result("forums", host, path, (("id", ids[0]),))
    elif host in FORUMS:
        m = re.match(r"^/questions/(\d+)(/|$)", path)
        if m: return _result("forums", host, "/questions/" + m[1])
    elif host in ("youtube.com", "youtu.be"):
        if host == "youtube.com" and path == "/watch":
            ids = q.get("v", [])
        elif host == "youtube.com" and match(rf"/shorts/{ID}"):
            ids = [path.split("/")[-1]]
        elif host == "youtu.be" and match(rf"/{ID}"):
            ids = [path[1:]]
        else:
            ids = []
        if len(ids) == 1 and re.fullmatch(r"[A-Za-z0-9_-]{11}", ids[0]):
            return _result("youtube", "youtube.com", "/watch", (("v", ids[0]),))
    elif host == "play.google.com" and path == "/store/apps/details":
        ids = q.get("id", [])
        if len(ids) == 1 and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)+", ids[0]):
            return _result("app-stores", host, path, (("id", ids[0]),))
    else:
        patterns = {
            "quora.com": ("quora", r"/[A-Za-z0-9]+(?:-[A-Za-z0-9]+){2,}"),
            "linkedin.com": ("linkedin", rf"/posts/{ID}|/feed/update/urn:li:activity:\d+"),
            "x.com": ("x", rf"/(?:{ID}|i/web)/status/\d+"),
            "instagram.com": ("instagram", rf"/(?:p|reel)/{ID}"),
            "tiktok.com": ("tiktok", r"/@[A-Za-z0-9_.]+/video/\d+"),
            "g2.com": ("g2", rf"/products/{ID}/reviews"),
            "capterra.com": ("capterra", rf"/p/\d+/{ID}(?:/reviews)?"),
            "trustpilot.com": ("trustpilot", r"/review/[A-Za-z0-9.-]+"),
            "yelp.com": ("yelp", rf"/biz/{ID}"),
            "apps.apple.com": ("app-stores", rf"/(?:[a-z]{{2}}/)?app/(?:{ID}/)?id\d+"),
            "bbb.org": ("bbb", r"/us/[a-z]{2}/[A-Za-z0-9_-]+/profile/[A-Za-z0-9_-]+/[A-Za-z0-9_-]+(?:/customer-reviews|/complaints)?"),
            "nextdoor.com": ("nextdoor", rf"/p/{ID}"),
            "apps.shopify.com": ("shopify", rf"/{ID}/reviews"),
            "chromewebstore.google.com": ("chrome-store", rf"/detail/{ID}/[a-p]{{32}}(?:/reviews)?"),
            "sec.gov": ("sec", r"/Archives/edgar/data/\d+/\d{18}/[A-Za-z0-9_.-]+\.(?:htm|html|txt|xml)"),
            "mayafiles.tase.co.il": ("tase", r"/rpdf/\d+-\d+/P\d+-\d+\.pdf"),
        }
        if host in patterns:
            source, pattern = patterns[host]
            if match(pattern):
                if source == "x": path = "/i/web/status/" + path.split("/")[-1]
                return _result(source, host, path)
    return None
