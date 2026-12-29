"""Fit and evaluate the predeclared allocation policy. No model is trained during evaluation."""
import argparse
from collections import Counter
from functools import lru_cache
from hashlib import sha256
from math import ceil,gcd,log2
from pathlib import Path
import csv
import json
import random
import sqlite3
from struct import pack

from .followup import confirmation,OUTPUT
from .prepare import packets
from .train import tree
from secondwind.triage import (FEATURES,NAMES,WEIGHTS,features,priority,signature,MISSING)
from secondwind.transfer import prepare,forecast

FRACTIONS=(.05,.1,.2,.5)
ORDER=("repair","interaction","smallest_miss","scale_first","frozen_repair","frozen_interaction")


def table(split):
    with (OUTPUT/"followup.csv").open(newline="") as f:
        return {(row["site"],row["channel"],int(row["index"])):
                {k:int(v) for k,v in row.items() if k not in ("site","channel","split")}
                for row in csv.DictReader(f) if row["split"]==split}


def dev_data(cache=None):
    collected=[]
    if cache:
        db=sqlite3.connect(Path(cache).resolve().as_uri()+"?mode=ro",uri=True)
    else:
        dev=table("development")
    for site,c,i,words in packets("test"):
        if MISSING not in words:
            continue
        if cache:
            raw=db.execute("SELECT answer FROM scores WHERE words=?",(pack("<128h",*words),)).fetchone()
            if raw is None:
                raise ValueError("Development results are incomplete.")
            rec=json.loads(raw[0])
        else:
            rec=dev.get((site,c,i))
        if rec:
            collected.append((words,rec))
    if cache:
        db.close()
    if len(collected)!=501:
        raise ValueError("Unexpected development boundary")
    return collected


def labels(r):
    a,b,c=[r[k]<=96 for k in ("position","scale","joint")]
    return list(map(int,(r["always"]<=96,c and not(a or b),a,b,c)))


def fit(cache):
    dev=dev_data(cache)
    x=[features(words,row["old"]) for words,row in dev]
    y=[labels(row) for words,row in dev]
    rng=random.Random(5409)
    trees=[tree(x,y,rng,rng.sample(range(len(x)),int(.85*len(x))),8) for _ in range(32)]
    model=dict(outcomes=NAMES,features=FEATURES,trees=trees,seed=5409,
               cases=len(x),sums=list(map(sum,zip(*y))),
               supervision_digest=sha256(json.dumps([x,y],separators=(",",":")).encode()).hexdigest())
    path=WEIGHTS/"priorities.json"
    path.write_text(json.dumps(model,separators=(",",":"))+"\n")
    print("outcomes",NAMES,model["sums"],"digest",sha256(path.read_bytes()).hexdigest())


def forecast_old(seq,old):
    predicted=priority(seq,old)
    divisor=max(1,gcd(*(x for x in seq if x!=MISSING)))
    scores=[]
    for arm in (1,2,3):
        side,expanded=prepare(seq,arm)
        scores.append(min(forecast(expanded))+len(side)-1)
    a,b,both=scores
    return dict(repair=predicted["repair"],interaction=predicted["interaction"],
                smallest_miss=-old,scale_first=log2(divisor),
                frozen_repair=round(-both,5),frozen_interaction=round(min(96-both,min(a,b)-96),5))


def compare(rows,fraction):
    k=ceil(len(rows)*fraction)
    if not k:
        return {"eligible":0,"slots":0}
    targets=tuple(NAMES[:2])
    totals={key:sum(r["truth"][key] for r in rows) for key in targets}
    output=dict(eligible=len(rows),slots=k,totals=totals,methods={})
    selections={}
    for key in ORDER:
        def rank(i):
            r=rows[i]
            return -r["scores"][key],r["old"] if key=="scale_first" else 0,r["signature"]
        selected=set(sorted(range(len(rows)),key=rank)[:k])
        selections[key]=selected
        hits={name:sum(rows[i]["truth"][name] for i in selected) for name in targets}
        output["methods"][key]={"hits":hits,"precision":{key:round(v/k,5) for key,v in hits.items()},
                                "misses":{key:k-v for key,v in hits.items()}}
    output["expected_uniform"]={name:round(k*v/len(rows),4) for name,v in totals.items()}
    output["overlap"]=len(selections["repair"]&selections["interaction"])
    return output


def evaluate():
    dev={signature(w) for w,_ in dev_data()}
    expected=table("confirmation")
    rows=[]
    seen=0
    for site,c,i,words in confirmation():
        rec=expected.get((site,c,i))
        if MISSING not in words or not rec:
            continue
        if signature(words) in dev:
            seen+=1
            continue
        scores=forecast_old(words,rec["old"])
        rows.append(dict(site=site,channel=c,packet=i,signature=signature(words),old=rec["old"],
                         scores=scores,truth=dict(zip(NAMES,labels(rec),strict=True))))
    unique=list({r["signature"]:r for r in rows}.values())
    report={"seen_in_development":seen,"within_test_duplicates":len(rows)-len(unique),
            "model":sha256((WEIGHTS/"priorities.json").read_bytes()).hexdigest(),
            "budgets":{str(int(q*100)):compare(rows,q) for q in FRACTIONS},
            "distinct":compare(unique,.1),
            "sites":{s:compare([r for r in rows if r["site"]==s],.1) for s in sorted({r["site"] for r in rows})}}
    print(json.dumps(report["budgets"]["10"],indent=2))
    (OUTPUT/"triage.json").write_text(json.dumps(report,indent=2)+"\n")
    with (OUTPUT/"triage.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(["site","channel","packet","signature","old",*ORDER,*["actual_"+k for k in NAMES]])
        for row in rows:
            w.writerow([*(row[k] for k in ("site","channel","packet","signature","old")),
                        *(row["scores"][k] for k in ORDER),*(row["truth"][k] for k in NAMES)])


if __name__=="__main__":
    command=argparse.ArgumentParser(description=__doc__)
    command.add_argument("action",choices=("fit","evaluate"))
    command.add_argument("--cache",type=Path)
    args=command.parse_args()
    if args.action=="fit":
        fit(args.cache)
    else:
        evaluate()
