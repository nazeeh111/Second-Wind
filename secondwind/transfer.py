"""Test and reverse two changes to the representation without changing a reading."""
from math import gcd

from .codec import PAIRS, encode, decode, label, measured, validate_packet, SINGLES
from .retry import load, predict, describe
from .codec import residuals
from statistics import fmean

MISSING = -32768
ARMS = ("Original", "Missing positions", "Exact scale", "Positions + scale")


def prepare(seq, arm):
    """The return value is all side information and the transformed 128 words."""
    if arm not in range(4):
        raise ValueError("Unknown intervention")
    x = list(validate_packet(seq))
    valid = [v for v in x if v!=MISSING]
    nulls = [i for i,v in enumerate(x) if v==MISSING]
    scale = max(1,gcd(*valid)) if arm & 2 else 1
    version = 1
    side = bytearray()
    if arm & 1 and nulls:
        version += 1
        if len(nulls) < 16:
            side.extend([len(nulls),*nulls])
        else:
            side.append(16)
            side.extend(sum(1<<i for i in nulls).to_bytes(16,"little"))
        prev = valid[0] if valid else 0
        for i,v in enumerate(x):
            if v==MISSING:
                x[i]=prev
            else:
                prev=v
    if scale>1:
        version += 2
        side.extend(scale.to_bytes(2,"little"))
        x = [v//scale if v!=MISSING else v for v in x]
    return bytes([version])+side,tuple(x)


def pack_words(seq, arm, pair):
    side,words = prepare(seq,arm)
    return side+encode(words,pair)[1:]


def unpack_words(wire):
    """Reverse the wrapper on a locally produced packet."""
    arm=wire[0]-1
    if arm not in range(4):
        raise ValueError("Unknown format")
    i=1
    nulls=[]
    if arm & 1:
        n=wire[i]
        i+=1
        if not 1<=n<=16:
            raise ValueError("Invalid position count")
        if n==16:
            mask=int.from_bytes(wire[i:i+16],"little")
            nulls=[j for j in range(128) if mask & (1<<j)]
        else:
            nulls=list(wire[i:i+n])
        i+=n
    scale=1
    if arm & 2:
        scale=int.from_bytes(wire[i:i+2],"little")
        if not 1<scale<=32767:
            raise ValueError("Invalid scale")
        i+=2
    words=decode(bytes([1])+wire[i:])
    x=[v*scale if v!=MISSING else v for v in words]
    for j in nulls:
        x[j]=MISSING
    return validate_packet(x)


def forecast(words):
    """Same 15 input features as the signal-only baseline without any encoding."""
    x=describe(words)
    x.extend(fmean(abs(a) for a in residuals(words,t)[n:]) for t,n in
             (("delta",1),("day",24),("linear",2)))
    return predict(load("signal"),None,x)


def propose(seq):
    estimates=[]
    for arm in range(4):
        side,words = prepare(seq,arm)
        estimates.extend((round(p+len(side)-1,4),arm,j) for j,p in enumerate(forecast(words)))
    return min(estimates), min(t for t in estimates if t[1]==3)


def sizes(seq,arm):
    values=[]
    for key in PAIRS:
        wire=pack_words(seq,arm,key)
        if unpack_words(wire)!=tuple(seq):
            raise RuntimeError("A representation change lost data")
        values.append(len(wire))
    return values


def examine(seq,budget=96):
    """A predicted first test, then an exhaustive audit of all 80 cells."""
    seq=validate_packet(seq)
    (predicted,arm,j),(_,_,automatic)=propose(seq)
    singles=[measured(seq,k) for k in SINGLES]
    grid=[sizes(seq,a) for a in range(4)]
    winners=[min(range(len(PAIRS)), key=g.__getitem__) for g in grid]
    minima=list(map(min,grid))
    old=min(minima[0],min(singles))
    return dict(budget=budget,old=old,missing=seq.count(MISSING),
                scale=max(1,gcd(*(v for v in seq if v!=MISSING))),
                choice=ARMS[arm],method=label(PAIRS[j]),bytes=grid[arm][j],estimate=predicted,
                combined_fixed=grid[3][3],combined_signal=grid[3][automatic],
                only_joint=min(old,minima[1],minima[2])>budget>=minima[3],
                first_recovery=old>budget>=grid[arm][j],
                recovered=old>budget>=min(minima),roundtrip=True,
                arms=[dict(name=a,method=label(PAIRS[w]),bytes=n) for a,w,n in zip(ARMS,winners,minima)])
