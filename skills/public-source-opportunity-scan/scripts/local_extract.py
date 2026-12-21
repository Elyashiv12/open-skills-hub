"""Extract candidate excerpts from authorized text without network or automatic promotion."""
from __future__ import annotations
from pathlib import Path
import re

from adaptive_queries import hint_label, phrase_hints, WORD_RE
from scan import MAX_BYTES, clean

def extract_file(path: Path, topic: str, language: str, limit: int):
    with path.open("rb") as stream:
        raw=stream.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:
        raise ValueError("Local text exceeds size limit.")
    text=raw.decode("utf-8-sig")
    terms={w.casefold() for w in WORD_RE.findall(topic) if len(w)>2}
    ranked=[]
    for index,line in enumerate(text.splitlines(),1):
        if not line.strip(): continue
        # Inspect an excerpt, not script tags or HTML attributes.
        value=clean(line,800)
        for part in re.split(r"(?<=[.!?])\s+",value):
            words={w.casefold() for w in WORD_RE.findall(part)}
            hits=terms & words
            hint=hint_label(part,language)
            if len(part)<20 or (not hits and hint=="unclassified"):
                continue
            ranked.append(dict(line=index,excerpt=part[:420],review_hint=hint,
                               phrases=phrase_hints(part,language),matched_terms=sorted(hits),
                               evidence_status="unverified_draft",rank=len(hits)*2+int(hint!="unclassified")))
    ranked.sort(key=lambda row:(-row["rank"],row["line"]))
    return dict(origin="authorized-local",excerpt_candidates=ranked[:limit],
                caution="Suggestions only. Confirm authorization, factual context, event date and independence. Not saved to campaign or sent to search.")
