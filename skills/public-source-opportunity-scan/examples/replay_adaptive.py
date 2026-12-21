"""Two-round synthetic replay of reviewed phrase learning. No network."""
from pathlib import Path
import json
import sys

p=Path(__file__).resolve()
sys.path.insert(0,str(p.parents[1]/"scripts"))
from adaptive_scan import add_round
from adaptive_state import import_hits, new_state, review

state=new_state(dict(topic="tracking equipment return credits",audience="repair shop",market="",
    terms=[],sources=["facebook"],language="en",mode="focused",as_of="2026-06-01",years=2))
first=add_round(state,8)
inc=next(q for q in first if q["angle"]=="incident")
url="https://facebook.com/groups/100000000000000/posts/999999999999999"
rows=[{"url":url,"title":"Synthetic account of a return credit workaround","publishedDate":"2026-05-06"}]
import_hits(state,inc["id"],rows,"fixture")
term="shared returns spreadsheet"
review(state,dict(label="workaround",original_checked=True,query_id=inc["id"],url=url,
    event_date="2026-05-05",independence_group="synthetic-incident-1",
    observation="Synthetic example: used a shared returns spreadsheet.",approved_phrase=term))
second=add_round(state,8)
assert not any(term in row["query"] for row in first)
assert any(term in row["query"] and row["basis"]=="approved-vocabulary" for row in second)
assert any(row["angle"]=="counter" for row in second)
print(json.dumps({"synthetic":True,"round_1":len(first),"round_2":len(second),
                  "learned":term,"counter_retained":True},indent=2))
