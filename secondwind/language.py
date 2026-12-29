"""Two-sided sparse retrieval with reversible local corrections. No generation or remote calls."""
from collections import Counter
from functools import lru_cache
import json
from math import sqrt
import re

from .retry import WEIGHTS

STOP = set("""a about above across after again all also an and any are as at be because been before between both
but by can cannot could data did do does during each even every experiment failed fails failure first for from had
has have here high how if in into is it its just low many may method model more most much must new no nor not
of off on one only or other our out over own paper possible previous problem proposed provide real report research
result results should show shows small so some study system such take than that the their them then these they this
through time to too two under use used using very was we were what when where which while will with within without
work would yet your""".split())


def tokens(text):
    for w in re.findall(r"[^\W_]+", text.casefold()):
        if len(w) < 3 or w in STOP or w.isdecimal():
            continue
        if len(w)>6 and w.endswith("ing"):
            w = w[:-3]
        elif len(w)>5 and w.endswith("ed"):
            w = w[:-2]
        elif len(w)>4 and w.endswith("s") and not w.endswith(("ss","is","us")):
            w = w[:-1]
        if w and w not in STOP:
            yield w


@lru_cache(maxsize=1)
def model():
    return json.loads((WEIGHTS / "bridges.json").read_text())


def normalize(vector):
    length = sqrt(sum(v*v for v in vector.values())) or 1
    return {k:v/length for k,v in vector.items() if v}


def dot(x,y):
    if len(y)<len(x):
        x,y = y,x
    return sum(v*y.get(k,0) for k,v in x.items())


def describe(text, side):
    source = model()
    bag = Counter(tokens(text))
    lexical = normalize({k:(1+min(n-1,2)*.18)*source["idf"].get(k,4) for k,n in bag.items()})
    roles = {}
    for name, role in source["roles"].items():
        values = role[side]
        hit = sum(min(2,n)**.5 * values.get(t,0) for t,n in bag.items())
        # One polysemous word (e.g. "full") is too little evidence for a bridge.
        clues = sum(values.get(t,0)>=.5 for t in bag)
        if hit>0 and clues >= 2:
            roles[name] = hit / (1+0.012*len(bag))
    strongest = max(roles.values(),default=0)
    return lexical,{k:v for k,v in roles.items() if v>=max(1.25,.42*strongest)}


def original_terms(text, stems):
    words = {}
    for word in re.findall(r"[^\W_]+", text):
        for t in tokens(word):
            words.setdefault(t,word)
    return [words.get(t,t) for t in stems]


def suggestion(text):
    _, v = describe(text,"failure")
    if not v or max(v.values()) < 1.45:
        return None
    role = max(v,key=v.get)
    item = model()["roles"][role]
    cues = sorted(set(tokens(text)) & item["failure"].keys())
    if len(cues)<2:
        return None
    return dict(mechanism=role, test=item["test"], rival=item["rival"],
                cues=original_terms(text, cues[:8]))


def topic(item):
    if item["type"]=="idea":
        return " ".join([item["title"],item["observation"],item.get("cause",""),
                         " ".join(m["metric"].replace("_"," ") for m in item.get("needs",[]))])
    return item["title"]+" "+item["text"]


def match(x,y):
    a,b = x
    c,d = y
    common = sorted(a.keys() & c.keys(), key=lambda t:(-a[t]*c[t],t))
    factors = {key:(v/(2+v))*(d[key]/(2+d[key])) for key,v in b.items() if key in d}
    role = max(factors,key=factors.get) if factors else None
    lexical = dot(a,c)
    semantic = factors.get(role,0)
    return lexical + .85*semantic, role, common[:5]


class Reader:
    def __init__(self, index):
        self.index = index
        self.items = {k:describe(topic(obj),"failure" if obj["type"]=="idea" else "remedy")
                      for k,obj in index.by_id.items()
                      if obj["type"]=="idea" or obj["type"]=="evidence" and k not in index.challenges}
        self.teachers = [(q,t,useful) for (q,t),useful in index.reviews.items()
                         if q in self.items and t in self.items]

    def rank(self, idea, limit=5):
        q = idea["id"]
        left = self.items[q]
        links = []
        words = topic(idea)
        # An annotation changes future priorities for similar pairs. The entire correction
        # is recomputed from surviving records, so withdrawal does not leave a stale gradient.
        teachers = [(t, (1 if useful else -1) * (1 if q==a else dot(left[0],self.items[a][0])))
                    for a,t,useful in self.teachers]
        for item in self.index.evidence:
            key = item["id"]
            if key not in self.items or (q,key) in self.index.reviews and not self.index.reviews[q,key]:
                continue
            right = self.items[key]
            score,role,overlap = match(left,right)
            influence = sum(w*dot(right[0],self.items[t][0]) for t,w in teachers)
            delta = 0.42*influence/(1+abs(influence))
            score += delta
            pinned = self.index.reviews.get((q,key),False)
            if (score < .18 or (not role and len(overlap)<2 and score<.32)) and not pinned:
                continue
            links.append(dict(id=key,title=item["title"],date=item["date"],role=role,terms=original_terms(words,overlap),
                              review=pinned, field=item["field"],score=round(score,4),
                              learned=round(delta,4),cross_field=item["field"].casefold()!=idea["field"].casefold(),
                              source=item["source"], text=item["text"], grade=item["grade"]))
        links.sort(key=lambda x:(x["review"],x["score"],x["date"],x["id"]),reverse=True)
        return links[:limit]
