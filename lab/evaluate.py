"""Score frozen first choices. The function choosing a pair cannot see joint sizes."""
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from statistics import fmean
import zlib

from .prepare import packets, ROOT
from .train import BUDGETS
from secondwind.codec import SINGLES, PAIRS, label, measured
from secondwind.retry import WEIGHTS, additive, trace, load, predict, trial

OUTPUT = ROOT.parent / "results"
N = len(PAIRS)


def best(xs):
    return min(range(len(xs)), key=xs.__getitem__)


def choose(words):
    sizes, x = trace(words)
    retry = predict(load(), sizes, x)
    choices = {"interaction": best(retry), "signal": best(predict(load("signal"), sizes, x)),
               "add": best(additive(sizes)),
               "prefix": best([measured(words[:32], p) for p in PAIRS])}
    return sizes, choices, retry


def evaluate(words):
    singles, picks, predictions = choose(words)
    y = [measured(words, p) for p in PAIRS]
    return singles, picks, predictions, y


def summarize(rows, budget):
    eligible = [r for r in rows if min(r["s"]) > budget]
    result = {"packets":len(rows), "stranded":len(eligible), "budget":budget}
    fixed = load()["fixed"][str(budget)]
    result["fixed_pair"] = label(PAIRS[fixed])
    if not eligible:
        return result
    outcomes = defaultdict(list)
    distribution = Counter()
    for row in eligible:
        sizes = row["y"]
        dist = row["picks"]
        distribution[label(PAIRS[dist["interaction"]])] += 1
        for method, j in {**dist, "fixed":fixed, "oracle":best(sizes)}.items():
            outcomes[method].append((int(sizes[j] <= budget), sizes[j] - min(sizes)))
        outcomes["uniform"].append((fmean(v <= budget for v in sizes), fmean(sizes)-min(sizes)))
    possible = sum(item[0] for item in outcomes["oracle"])
    result.update(recoverable=possible, unrecoverable=len(eligible)-possible, selected=dict(distribution))
    result["scores"] = {}
    for method, values in outcomes.items():
        hits = sum(x[0] for x in values)
        result["scores"][method] = {
            "hits":round(hits,4), "misses":round(len(eligible)-hits,4),
            "rate":round(hits/len(eligible),6), "regret_bytes":round(fmean(t[1] for t in values),4),
            "fraction_of_recoverable": round(hits/possible,6) if possible else None,
            "extra_wins":sum(x[0]>y[0] for x,y in zip(outcomes["interaction"],values)) if method!="uniform" else None,
            "extra_losses":sum(x[0]<y[0] for x,y in zip(outcomes["interaction"],values)) if method!="uniform" else None}
    return result


def write_csv(path, rows):
    with path.open("w", newline="") as stream:
        out = csv.writer(stream)
        out.writerow(["site","channel","index","missing","shuffled","interaction","signal","prefix","add",
                      *["single."+".".join(x) for x in SINGLES],
                      *["joint."+".".join(x) for x in PAIRS], *["estimate."+".".join(x) for x in PAIRS]])
        for r in rows:
            out.writerow([r["site"],r["col"],r["i"],r["missing"],r["shuffle"],
                          *(r["picks"][m] for m in ("interaction","signal","prefix","add")),
                          *r["s"],*r["y"],*r["pred"]])


def evaluate_all():
    rng = Random(204)
    data = [[],[]]
    examples = {}
    for n,(site,c,i,seq) in enumerate(packets("test")):
        if n % 256 == 0:
            print("Scored test packets", n, flush=True)
        for shuffle, words in enumerate([seq, tuple(rng.sample(seq,len(seq)))]):
            singles, picks, pred, y = evaluate(words)
            row = dict(site=site,col=c,i=i,missing=words.count(-32768),shuffle=shuffle,
                       s=singles,picks=picks,pred=pred,y=y)
            data[shuffle].append(row)
            if shuffle or row["missing"]:
                continue
            key = ("already" if min(singles) <= 96 else "rescue" if y[picks["interaction"]] <= 96
                   else "miss" if min(y)<=96 else "blocked")
            # First complete example of each outcome in archive order. No best-case selection.
            if key not in examples:
                examples[key] = {"site":site,"channel":c,"index":i,"words":words,
                                 "trial":trial(words,all_pairs=True)}
    return data, examples


def run():
    for name in ("signal","interaction"):
        m = load(name)
        if m["training_cases"] != 4352:
            raise ValueError("Unexpected model")
    (base, shuffled), examples = evaluate_all()
    metrics = {"weights":{name:sha256((WEIGHTS/(name+".json")).read_bytes()).hexdigest()
                          for name in ("signal","interaction")},
               "payload": json.loads((ROOT / "packets.json").read_text())["digests"]["test"],
               "runtime_zlib":zlib.ZLIB_RUNTIME_VERSION,
               "primary":summarize(base,96), "shuffled":summarize(shuffled,96),
               "by_budget":[summarize(base,b) for b in BUDGETS]}
    for group, getter in (("site",lambda r:r["site"]),("channel",lambda r:r["col"]),
                          ("missing",lambda r:"missing" if r["missing"] else "complete")):
        buckets = defaultdict(list)
        for r in base:
            buckets[getter(r)].append(r)
        metrics["by_"+group] = {k:summarize(v,96) for k,v in buckets.items()}
    write_csv(OUTPUT / "decisions.csv", base+shuffled)
    for path, content in [(OUTPUT/"metrics.json",metrics),
                          (WEIGHTS.parent/"examples.json",examples)]:
        path.write_text(json.dumps(content, indent=2) + chr(10))
    print(json.dumps(metrics["primary"],indent=2))
    print("Examples",[(k,v["channel"],v["index"],v["trial"]["method"],
                       v["trial"]["bytes"],v["trial"]["best_single"]) for k,v in examples.items()])


if __name__ == "__main__":
    run()
