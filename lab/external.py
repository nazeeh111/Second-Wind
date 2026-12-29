"""Stress the boundary of representation transfer. No fitting, user data or lab network."""
from pathlib import Path
from decimal import Decimal
from hashlib import sha256
import csv
import json
from math import ceil,gcd
from struct import pack,iter_unpack
from urllib.request import urlopen

from .followup import score,confirmation,OUTPUT
from .prepare import ROOT
from .triage import labels
from secondwind.triage import MISSING,priority,signature

ORIGINS={
    "embassy":("https://raw.githubusercontent.com/jbrownlee/Datasets/master/pollution.csv",
               "892e9559205d16d32623135c127a3951c12e46ea1e0b3093e107ce89a9fd60e2","pm.csv"),
    "italy":("https://raw.githubusercontent.com/asharvi1/UCI-Air-Quality-Data/master/AirQualityUCI.csv",
             "13277ae5d8581e80b7be09d47c7d3d06fe9b8e957078f2cf6e859f955e62f996","italy.csv")}
TENTHS={"CO(GT)","C6H6(GT)","T","RH"}


def assemble(folder,download=False):
    manifest={}
    for split,(url,hash_,name) in ORIGINS.items():
        path=folder/name
        if not path.exists() and download:
            folder.mkdir(parents=True,exist_ok=True)
            with urlopen(url,timeout=80) as r:
                data=r.read(3_000_000)
            if sha256(data).hexdigest()!=hash_:
                raise ValueError("External source changed")
            path.write_bytes(data)
        if sha256(path.read_bytes()).hexdigest()!=hash_:
            raise ValueError("Input source changed")
        is_italy=split=="italy"
        with path.open(newline="",encoding="utf-8-sig") as f:
            reader=csv.DictReader(f,delimiter=";" if is_italy else ",")
            rows=[row for row in reader if not is_italy or row["Date"]]
        columns=list(rows[0])[2:15] if is_italy else ["pm2.5"]
        if len(rows)!=(9357 if is_italy else 43824):
            raise ValueError("Unexpected row count")
        n=len(rows)//128
        blob=bytearray()
        scales={}
        for c in columns:
            scale=10000 if c=="AH" else 10 if c in TENTHS else 1
            scales[c]=scale
            for r in rows[:n*128]:
                s=r[c].replace(",",".")
                if s=="NA" or (is_italy and Decimal(s)==-200):
                    v=MISSING
                else:
                    v=Decimal(s)*scale
                    if v!=int(v) or not MISSING<int(v)<32768:
                        raise ValueError((s,c,scale))
                blob.extend(pack("<h",int(v)))
        manifest[split]=dict(rows=len(rows),packets_per_channel=n,columns=columns,scale=scales,
                             source=url,source_digest=hash_,sha256=sha256(blob).hexdigest())
        out=ROOT/(split+".i16")
        if out.exists() and out.read_bytes()!=blob:
            raise ValueError("External input differs.")
        if not out.exists():
            out.write_bytes(blob)
    out=ROOT/"external.json"
    if out.exists() and json.loads(out.read_text())!=manifest:
        raise ValueError("Manifest differs")
    if not out.exists():
        out.write_text(json.dumps(manifest,indent=2)+"\n")
    return manifest


def inputs():
    for split,data in json.loads((ROOT/"external.json").read_text()).items():
        data_= (ROOT/(split+".i16")).read_bytes()
        if sha256(data_).hexdigest()!=data["sha256"]:
            raise ValueError("External payload mismatch")
        source=iter_unpack("<128h",data_)
        for c in data["columns"]:
            for n in range(data["packets_per_channel"]):
                w=next(source)
                if MISSING not in w:
                    continue
                alt=tuple(v*10 if v!=MISSING and data["scale"][c]==1 else v for v in w)
                yield split,c,n,w,alt


def assess(words,entry):
    if not entry:
        return None
    p=priority(words,entry["old"])
    return dict(**entry,repair=p["repair"],interaction=p["interaction"],
                signature=signature(words),actual_repair=labels(entry)[0],actual_joint=labels(entry)[1])


def summary(eligible):
    n=len(eligible)
    trial=ceil(.1*n)
    report=dict(n=n,repairable=sum(x["actual_repair"] for x in eligible),joint_only=sum(x["actual_joint"] for x in eligible),
                slots=trial,positions=sum(x["position"]<=96 for x in eligible),scale=sum(x["scale"]<=96 for x in eligible),
                both=sum(x["joint"]<=96 for x in eligible))
    for k in ("interaction","repair"):
        ordered=sorted(eligible,key=lambda x:(-x[k],x["signature"]))[:trial]
        report[k+"_picks"]=dict(repairs=sum(x["actual_repair"] for x in ordered),
                               interactions=sum(x["actual_joint"] for x in ordered))
    return report


def run():
    cache={}
    rows={}
    compare={}
    def evaluate(w):
        if w not in cache:
            cache[w]=assess(w,score(w))
        return cache[w]
    for j,(split,c,n,base,alt) in enumerate(inputs()):
        if not j%160:
            print(split,j,flush=True)
        rows[split,c,n]=(evaluate(base),evaluate(alt))
    with (OUTPUT/"followup.csv").open(newline="") as f:
        original={(r["site"],r["channel"],int(r["index"])):{k:int(v) for k,v in r.items() if k not in ("site","split","channel")}
                  for r in csv.DictReader(f) if r["split"]=="confirmation" and int(r["missing"])>0}
    for s,c,n,w in confirmation():
        if MISSING not in w:
            continue
        before=assess(w,original.get((s,c,n)))
        if c=="CO":
            if any(v%100 for v in w if v!=MISSING):
                raise ValueError("Inexact channel normalization")
            after=evaluate(tuple(v//100 if v!=MISSING else v for v in w))
        else:
            after=before
        rows["normalized",s+"-"+c,n]=(before,after)
    for split in ("embassy","italy","normalized"):
        cases=[v for k,v in rows.items() if k[0]==split]
        shared=[v for v in cases if all(v)]
        output={"gaps":len(cases),"shared":len(shared)}
        for i,arm in enumerate(("original","changed")):
            output[arm]=summary([v[i] for v in cases if v[i]])
            output[arm]["joint_among_common"]=sum(v[i]["actual_joint"] for v in shared)
        compare[split]=output
        print(split,output,flush=True)
    with (OUTPUT/"external.csv").open("w",newline="") as out:
        f=csv.writer(out)
        f.writerow(["split","channel","index","arm","eligible","old","position","scale","joint",
                    "first","always","repair","interaction","signature"])
        for k,pair in rows.items():
            for i,r in enumerate(pair):
                f.writerow([*k,i,bool(r),*((r or {}).get(key,"") for key in
                    ("old","position","scale","joint","first","always","repair","interaction","signature"))])
    (OUTPUT/"external.json").write_text(json.dumps(compare,indent=2)+"\n")


if __name__=="__main__":
    run()
