"""Campaign state and evidence review. Local storage only."""
from __future__ import annotations
import json
from contextlib import contextmanager
from datetime import date
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

from adaptive_queries import GOOD_ORIGINS, LABELS, USEFUL, phrase_hints, hint_label, term, stats
from scan import clean, cutoff_for, publication_date, records, triage
from sources import candidate

def new_state(config):
    return dict(schema=1,config=config,round=0,queries=[],attempts=[],candidates=[],reviews=[])

def read(path):
    with path.open(encoding="utf-8") as stream:
        state=json.load(stream)
    if not isinstance(state,dict) or state.get("schema")!=1:
        raise ValueError("Not an adaptive scan campaign.")
    return state

@contextmanager
def locked(path):
    """No two mutating processes may plan or review the same campaign concurrently."""
    lock=path.with_name(path.name+".lock")
    try:
        fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    except FileExistsError as exc:
        raise ValueError("Campaign is locked. Do not remove a lock while a command is running.") from exc
    os.close(fd)
    try:
        yield
    finally:
        lock.unlink()

def save(path,state,create=False):
    if create:
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,"w",encoding="utf-8") as stream:
            json.dump(state,stream,ensure_ascii=False,indent=2)
        return
    tmp=None
    try:
        with NamedTemporaryFile(mode="w",dir=path.parent,encoding="utf-8",delete=False) as stream:
            tmp=Path(stream.name)
            json.dump(state,stream,ensure_ascii=False,indent=2)
        os.replace(tmp,path)
    finally:
        if tmp and tmp.exists():
            tmp.unlink()

def query_for(state,qid):
    q=next((q for q in state["queries"] if q["id"]==qid),None)
    if q is None:
        raise ValueError("Query does not belong to this campaign.")
    return q

def import_hits(state,qid,rows,provider):
    q=query_for(state,qid); config=state["config"]
    rows=records(rows)
    out,counts=triage(rows,[q["source"]],date.fromisoformat(config["as_of"]),config["years"],provider)
    known={(r["query_id"],r["url"]) for r in state["candidates"]}
    for result in out:
        if (qid,result["url"]) not in known:
            hints=phrase_hints(result["title"]+" "+result["snippet"],config["language"])
            state["candidates"].append(dict(result,query_id=qid,phrase_hints=hints,
                                                 review_hint=hint_label(result["title"]+" "+result["snippet"],config["language"])))
    state["attempts"].append(dict(query_id=qid,status="ok" if out else "empty",
                                  provider=provider,returned=len(rows),candidates=len(out),filtered=counts))
    return out

def review_batch(state,rows):
    rows=records(rows)
    snapshot=list(state["reviews"])
    try:
        for raw in rows:
            review(state,raw)
    except ValueError:
        state["reviews"]=snapshot
        raise
    return len(rows)

def review(state,raw):
    if not isinstance(raw,dict):
        raise ValueError("Reviews must be objects.")
    origin=raw.get("origin","public")
    label=raw.get("label")
    cid=raw.get("query_id")
    checked=raw.get("original_checked",False)
    group=raw.get("independence_group","")
    if (not isinstance(origin,str) or origin not in GOOD_ORIGINS or
        not isinstance(label,str) or label not in LABELS or not isinstance(checked,bool)):
        raise ValueError("Invalid review label/origin/original_checked.")
    if not isinstance(group,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,90}",group):
        raise ValueError("Assign a generic incident ID such as incident-1; copied incidents must share an ID.")
    if checked and label=="unavailable":
        raise ValueError("Do not mark an unavailable original checked.")
    if origin=="public":
        query_for(state,cid)
        parsed=candidate(raw.get("url"))
        if not parsed or not any(x["query_id"]==cid and x["url"]==parsed[1] for x in state["candidates"]):
            raise ValueError("A public review must reference an ingested URL and query ID.")
        ref=parsed[1]
    else:
        if cid or raw.get("url") or raw.get("approved_phrase"):
            raise ValueError("Authorized local evidence needs a local reference only and never feeds public queries.")
        ref=raw.get("local_ref","")
        if not isinstance(ref,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,90}",ref):
            raise ValueError("Use an opaque, nonidentifying local reference.")
    doc_date=publication_date(raw.get("event_date"))
    cfg=state["config"]
    as_of=date.fromisoformat(cfg["as_of"])
    if doc_date and not cutoff_for(as_of,cfg["years"])<=doc_date<=as_of:
        raise ValueError("Event outside the campaign's date window.")
    date_status="in-window" if doc_date else "unknown"
    observation=clean(raw.get("observation"),600)
    if checked and label in USEFUL and not observation:
        raise ValueError("A useful checked result requires an actual observation.")
    if "approved_phrase" in raw and raw["approved_phrase"]:
        phrase=term(raw["approved_phrase"],50)
        if (not 2<=len(phrase.split())<=5 or origin!="public" or not checked or
            not doc_date or label not in USEFUL or phrase.casefold() not in observation.casefold()):
            raise ValueError("Only a 2–5 word phrase from checked, dated public text may be approved for reuse.")
    else:
        phrase=""
    final=dict(query_id=cid,origin=origin,reference=ref,label=label,checked=checked,
        group=group,event_date=doc_date.isoformat() if doc_date else None,event_status=date_status,
        observation=observation,approved_phrase=phrase,author_role=clean(raw.get("author_role"),100),
        evidence_status=("reviewed_observation" if checked and label in USEFUL and doc_date else "needs_evidence"))
    # Re-review replaces the same observation, rather than adding another vote.
    state["reviews"]=[r for r in state["reviews"] if (r["query_id"],r["origin"],r["reference"])!=(cid,origin,ref)]
    state["reviews"].append(final)
    return final

def report(state,public_only=False):
    cfg=state["config"]
    reviews=[r for r in state["reviews"] if not public_only or r["origin"]=="public"]
    groups={}
    for r in reviews:
        if r["evidence_status"]!="reviewed_observation":
            continue
        groups.setdefault(r["group"],set()).add(r["label"])
    return dict(topic=cfg["topic"],mode=cfg["mode"],rounds=state["round"],
                planned=len(state["queries"]), attempts=state["attempts"],
                candidate_urls=len({r["url"] for r in state["candidates"]}),
                candidates=state["candidates"],observations=reviews,
                incidence_groups={k:sorted(v) for k,v in groups.items()},
                family_quality=[dict(source=k[0],angle=k[1],**v) for k,v in sorted(stats(state).items())],
                conclusion="Observed leads and evidence scope only; not prevalence, confirmed opportunity, or willingness to pay.")
