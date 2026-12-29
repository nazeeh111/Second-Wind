"""A second chance for packets that beat the entire original search."""
import csv
import datetime as dt
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
import json
from pathlib import Path
from struct import pack,iter_unpack

from secondwind.codec import measured,SINGLES,PAIRS
from secondwind.retry import WEIGHTS
from secondwind.transfer import prepare,propose,sizes,examine,MISSING
from .prepare import ROOT,SITES,COLUMNS,packets

OUTPUT=ROOT.parent/"results"
CONFIRM=ROOT/"confirmation.i16"


def assemble(folder):
    manifest=json.loads((ROOT/"packets.json").read_text())
    blob=bytearray()
    for site in SITES[:8]:
        path=folder/(site+".csv")
        if sha256(path.read_bytes()).hexdigest()!=manifest["stations"][site]["sha256"]:
            raise ValueError("Unexpected source")
        series={c:[] for c in COLUMNS}
        with path.open(encoding="utf-8-sig",newline="") as f:
            for row in csv.DictReader(f):
                date=dt.datetime(*(int(row[c]) for c in ("year","month","day","hour")))
                start=dt.datetime(2015,3,1)
                if not start<=date<start+dt.timedelta(hours=8704):
                    continue
                for c in COLUMNS:
                    if start+dt.timedelta(hours=len(series[c]))!=date:
                        raise ValueError("Missing hour")
                    raw=row[c]
                    v=MISSING if raw=="NA" else int((Decimal(raw)*manifest["scale"][c]).to_integral_value(rounding=ROUND_HALF_UP))
                    if not (MISSING<v<=32767 or (raw=="NA" and v==MISSING)):
                        raise ValueError("Out of range")
                    series[c].append(v)
        for c in COLUMNS:
            blob.extend(pack("<8704h",*series[c]))
    if CONFIRM.exists() and CONFIRM.read_bytes()!=blob:
        raise ValueError("Unexpected existing confirmation file")
    if not CONFIRM.exists():
        CONFIRM.write_bytes(blob)
    print(sha256(blob).hexdigest())


def confirmation():
    it=iter_unpack("<128h",CONFIRM.read_bytes())
    for site in SITES[:8]:
        for col in COLUMNS:
            for j in range(68):
                yield site,col,j,next(it)
    if next(it,None) is not None:
        raise ValueError("Long confirmation file")


def score(seq):
    base=min(min(measured(seq,k) for k in SINGLES), min(sizes(seq,0)))
    if base<=96:
        return None
    (_,arm,idx),(_,_,both)=propose(seq)
    cache={}
    grid=[]
    for a in range(4):
        key=prepare(seq,a)
        if key not in cache:
            cache[key]=sizes(seq,a)
        grid.append(cache[key])
    return dict(old=base,position=min(grid[1]),scale=min(grid[2]),joint=min(grid[3]),
                selected=arm,pair=idx,first=grid[arm][idx],fixed=grid[3][3],always=grid[3][both])


def count(rows):
    def passed(field):
        return sum(r[field]<=96 for r in rows)
    return dict(n=len(rows),positions=passed("position"),scale=passed("scale"),
                both=passed("joint"),joint_only=sum(min(r["position"],r["scale"])>96>=r["joint"] for r in rows),
                overlap=sum(max(r["position"],r["scale"])<=96 for r in rows),
                possible=sum(min(r["position"],r["scale"],r["joint"])<=96 for r in rows),
                none=sum(min(r["position"],r["scale"],r["joint"])>96 for r in rows),
                first=passed("first"),fixed=passed("fixed"),always=passed("always"),
                first_only_vs_fixed=sum(r["first"]<=96<r["fixed"] for r in rows),
                fixed_only_vs_first=sum(r["fixed"]<=96<r["first"] for r in rows),
                first_only_vs_always=sum(r["first"]<=96<r["always"] for r in rows),
                always_only_vs_first=sum(r["always"]<=96<r["first"] for r in rows))


def run():
    if sha256((WEIGHTS/"signal.json").read_bytes()).hexdigest()!=json.loads((OUTPUT/"metrics.json").read_text())["weights"]["signal"]:
        raise ValueError("Unexpected forecast model")
    summary={"confirmation_input":sha256(CONFIRM.read_bytes()).hexdigest()}
    all_rows=[]
    chosen={}
    for split,source in (("development",packets("test")),("confirmation",confirmation())):
        rows=[]
        for n,(site,col,i,seq) in enumerate(source):
            if n%512==0:
                print(split,n,flush=True)
            result=score(seq)
            if result is not None:
                row=dict(split=split,site=site,channel=col,index=i,missing=seq.count(MISSING),**result)
                rows.append(row)
                if split=="confirmation" and row["missing"]:
                    cat=("joint" if min(row["position"],row["scale"])>96>=row["joint"] else
                         "retry" if row["first"]<=96 else "unresolved")
                    if cat not in chosen:
                        chosen[cat]=dict(site=site,channel=col,index=i,words=list(seq),trial=examine(seq))
        groups={"total":n+1,"unresolved":len(rows)}
        for field,has_missing in (("gaps",True),("complete",False)):
            sub=[r for r in rows if bool(r["missing"])==has_missing]
            groups[field]=count(sub)
            groups[field+"_channels"]={c:count([r for r in sub if r["channel"]==c]) for c in COLUMNS}
        summary[split]=groups
        print(split,groups["gaps"],groups["complete"],flush=True)
        all_rows.extend(rows)
    with (OUTPUT/"followup.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(all_rows[0]))
        w.writeheader()
        w.writerows(all_rows)
    (OUTPUT/"followup.json").write_text(json.dumps(summary,indent=2)+"\n")
    (WEIGHTS.parent/"followup.json").write_text(json.dumps(chosen,indent=2)+"\n")


if __name__=="__main__":
    run()
