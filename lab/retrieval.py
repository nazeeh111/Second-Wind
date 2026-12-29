"""Evaluate text retrieval without distributing third-party literature or fitting on its labels."""
from collections import Counter,defaultdict
from hashlib import sha256
from math import log
from pathlib import Path
from statistics import fmean
import argparse
import csv
import json

from secondwind.language import describe,dot,match,tokens

REVISION="5a793828a6894856123819cefa637b3e21bd5477"
BASE="https://raw.githubusercontent.com/Anikethh/Methodology-Inspiration-Retrieval/"+REVISION+"/data/"
ROOT=Path(__file__).resolve().parents[1]
NAMES=("bm25","literal","mechanism")


def clean(t):
    return " ".join(t.casefold().split())


def corpus(src):
    questions={}
    papers={}
    annotations=defaultdict(set)
    count=0
    with src.open(encoding="utf-8-sig",newline="") as f:
        for row in csv.DictReader(f):
            p,q=row["cited_paper_id"],row["actual_ids"]
            problem,abstract=row["proposal"],row["cited_paper_abstracts"]
            if not p or not q or not problem or not abstract:
                raise ValueError("Missing ID or text")
            if clean(questions.setdefault(q,problem))!=clean(problem):
                raise ValueError("Several proposals under one ID")
            if clean(papers.setdefault(p,abstract))!=clean(abstract):
                raise ValueError("Several abstracts under one ID")
            annotations[q,p].add(int(row["inspirational"]))
            count+=1
    labels={q:set() for q in questions}
    for (q,p),values in annotations.items():
        if 1 in values:
            labels[q].add(p)
    return questions,papers,labels,dict(rows=count,proposals=len(questions),papers=len(papers),
         mixed=sum(len(x)>1 for x in annotations.values()),edges=len(annotations),
         no_positives=sum(not x for x in labels.values()),
         duplicate_abstracts=len(papers)-len({clean(t) for t in papers.values()}),
         digest=sha256(src.read_bytes()).hexdigest())


def summarise(orders):
    totals=defaultdict(list)
    for ordered,good in orders:
        found=[i for i,k in enumerate(ordered,1) if k in good]
        totals["first"].append(bool(found and found[0]==1))
        totals["any5"].append(bool(found and found[0]<=5))
        totals["recall5"].append(len(good & set(ordered[:5]))/len(good))
        totals["mrr"].append(1/found[0] if found else 0)
    return {k:round(fmean(v),6) for k,v in totals.items()}


def run_split(src,exclude):
    questions,papers,labels,stats=corpus(src)
    qids=[q for q in questions if labels[q] and clean(questions[q]) not in exclude]
    stats.update(scored=len(qids),seen_proposals=sum(clean(q) in exclude for q in questions.values()))
    count=len(papers)
    vectors={p:describe(s,"remedy") for p,s in papers.items()}
    bags={k:Counter(tokens(s)) for k,s in papers.items()}
    dfs=Counter(t for bag in bags.values() for t in bag)
    avg=fmean(sum(b.values()) for b in bags.values())
    periods={k:1.2*(.25+.75*sum(b.values())/avg) for k,b in bags.items()}
    ranks=defaultdict(list)
    eligibles=[]
    for q in qids:
        query=questions[q]
        left=describe(query,"failure")
        idf={t:log(1+(count-dfs[t]+.5)/(dfs[t]+.5)) for t in sorted(set(tokens(query)))}
        scores={name:{} for name in NAMES}
        eligible=[]
        for key,right in vectors.items():
            s,role,overlap=match(left,right)
            scores["literal"][key]=dot(left[0],right[0])
            scores["mechanism"][key]=s
            if s>=.18 and (role or len(overlap)>=2 or s>=.32):
                eligible.append(key)
            tf=bags[key]
            scores["bm25"][key]=sum(w*tf[t]*2.2/(tf[t]+periods[key]) for t,w in idf.items() if t in tf)
        for name,scoring in scores.items():
            ranks[name].append((sorted(papers,key=lambda k:(-scoring[k],k)),labels[q]))
        eligibles.append((sorted(eligible,key=lambda k:(-scores["mechanism"][k],k))[:5],labels[q]))
    stats["expected_random_recall5"]=round(5/count,6)
    stats["scores"]={k:summarise(v) for k,v in ranks.items()}
    stats["displayed_queries"]=sum(bool(v) for v,_ in eligibles)
    stats["displayed_hits"]=sum(bool(set(v)&pos) for v,pos in eligibles)
    stats["visible_recall5"]=summarise(eligibles)["recall5"]
    stats["mechanism_changes_top5"]=sum(a[:5]!=b[:5] for (a,_),(b,_) in zip(ranks["literal"],ranks["mechanism"]))
    return stats,{clean(v) for v in questions.values()}


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--folder",type=Path,default=ROOT/".work")
    cli.add_argument("--download",action="store_true",help="Fetch evaluation-only MIR CSVs after reviewing the upstream terms")
    opts=cli.parse_args()
    out=dict(revision=REVISION)
    seen=set()
    for part in ("dev","test"):
        src=opts.folder/("mir."+part)
        if opts.download and not src.exists():
            from urllib.request import urlopen
            opts.folder.mkdir(exist_ok=True,parents=True)
            with urlopen(BASE+part+"_chronological_df.csv",timeout=90) as reply:
                raw=reply.read(10_000_000)
            src.write_bytes(raw)
        out[part],seen=run_split(src,seen)
        print(part,json.dumps(out[part],indent=2))
    (ROOT/"results"/"retrieval.json").write_text(json.dumps(out,indent=2)+"\n")
