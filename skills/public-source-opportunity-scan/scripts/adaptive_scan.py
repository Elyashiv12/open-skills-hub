"""Offline-first adaptive research campaigns with an explicit public-search opt-in."""
from __future__ import annotations
import argparse
from datetime import date, datetime, timezone
import json
from pathlib import Path
import sys
from urllib.error import URLError

from adaptive_queries import ANGLES, MODES, compose, term
from adaptive_state import import_hits, locked, new_state, query_for, read, report, review_batch, save
from scan import endpoint, query_search, read_import
from local_extract import extract_file
from sources import PROFILES

def add_round(state, limit):
    cfg=state["config"]
    if state["round"] and not any(r.get("query_id") in {q["id"] for q in state["queries"] if q["round"]==state["round"]}
                                  for r in state["attempts"]):
        raise ValueError("Import or run at least one query from the last round before planning a new one.")
    selected=compose(cfg,state,limit)
    if not selected:
        return []
    state["round"]+=1
    out=[dict(q,round=state["round"]) for q in selected]
    state["queries"].extend(out)
    return out

def execute_public_round(state,url,allow_network,timeout,limit,fetch=query_search):
    if not allow_network:
        raise ValueError("Public network access needs explicit --allow-network.")
    url=endpoint(url)
    attempted={a["query_id"] for a in state["attempts"]}
    pending=[q for q in state["queries"] if q["round"]==state["round"] and q["id"] not in attempted]
    if not pending:
        raise ValueError("No pending queries in current round.")
    out=[]
    for q in pending:
        try:
            hits=fetch(url,q["query"],timeout,limit)
        except (OSError, ValueError, URLError):
            state["attempts"].append(dict(query_id=q["id"],status="provider_error",provider="searxng"))
        else:
            import_hits(state,q["id"],hits,"searxng")
        out.append(state["attempts"][-1])
    return out

def main(argv=None,default_source=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--state",type=Path,required=True,
                   help="Private local campaign file. Keep it outside the repository.")
    sp=p.add_subparsers(dest="cmd",required=True)
    init=sp.add_parser("init")
    init.add_argument("--topic",required=True)
    init.add_argument("--audience",default="")
    init.add_argument("--market",default="")
    init.add_argument("--mode",choices=list(MODES),default="focused")
    init.add_argument("--source",choices=sorted(PROFILES),action="append",default=[])
    init.add_argument("--language",choices=list(ANGLES),default="en")
    init.add_argument("--term",action="append",default=[],help="Optional generic alias or approved topic phrase.")
    init.add_argument("--as-of",type=date.fromisoformat,default=datetime.now(timezone.utc).date())
    init.add_argument("--years",type=int,choices=(1,2,3,4,5),default=2)
    plan=sp.add_parser("plan")
    plan.add_argument("--budget",type=int,choices=range(2,25),default=8)
    ing=sp.add_parser("import-hits")
    ing.add_argument("--query-id",required=True)
    ing.add_argument("--json-file",type=Path,required=True)
    run=sp.add_parser("run-public")
    run.add_argument("--searx-url",required=True)
    run.add_argument("--allow-network",action="store_true")
    run.add_argument("--timeout",type=int,choices=range(1,11),default=6)
    run.add_argument("--per-query",type=int,choices=range(1,21),default=6)
    review=sp.add_parser("review")
    review.add_argument("--json-file",type=Path,required=True)
    extract=sp.add_parser("extract-local")
    extract.add_argument("--text-file",type=Path,required=True)
    extract.add_argument("--limit",type=int,choices=range(1,21),default=8)
    rend=sp.add_parser("report")
    rend.add_argument("--public-only",action="store_true")
    args=p.parse_args(argv)
    status=0
    try:
        if args.cmd=="extract-local":
            cfg=read(args.state)["config"]
            result=extract_file(args.text_file,cfg["topic"],cfg["language"],args.limit)
        elif args.cmd=="report":
            result=report(read(args.state),args.public_only)
        else:
            with locked(args.state):
                if args.cmd=="init":
                    srcs=list(dict.fromkeys(args.source or ([default_source] if default_source else ["facebook","reddit","forums"])))
                    if not 1<=len(srcs)<=8 or len(args.term)>12:
                        raise ValueError("Choose 1–8 sources and at most 12 topic phrases.")
                    state=new_state(dict(topic=term(args.topic),audience=term(args.audience) if args.audience else "",
                                            market=term(args.market) if args.market else "",sources=srcs,
                                            terms=[term(x,70) for x in args.term],language=args.language,
                                            mode=args.mode,as_of=args.as_of.isoformat(),years=args.years))
                    save(args.state,state,create=True)
                    result={"initialized":True,"sources":srcs,"mode":args.mode}
                else:
                    state=read(args.state)
                    if args.cmd=="plan":
                        queries=add_round(state,args.budget)
                        result={"round":state["round"],"queries":queries,"exhausted":not queries}
                    elif args.cmd=="import-hits":
                        result=import_hits(state,args.query_id,read_import(args.json_file),"manual_import")
                    elif args.cmd=="run-public":
                        result=execute_public_round(state,args.searx_url,args.allow_network,args.timeout,args.per_query)
                        status=int(all(x["status"]=="provider_error" for x in result))
                    else:
                        result={"reviewed":review_batch(state,read_import(args.json_file))}
                    save(args.state,state)
    except (OSError, ValueError) as exc:
        p.exit(2,f"adaptive scan: {exc}\n")
    sys.stdout.write(json.dumps(result,ensure_ascii=True,indent=2)+"\n")
    return status

if __name__=="__main__":
    raise SystemExit(main())
