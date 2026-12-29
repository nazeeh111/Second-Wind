"""Two distinct questions to ask before a scarce experiment slot is spent.

This module reads only the original words and the archived negative outcome.
The new encoders are deliberately absent from the scoring path.
"""
from collections import Counter
from functools import lru_cache
from hashlib import sha256
from math import gcd,log2
from statistics import fmean
from struct import pack
import json

from .codec import validate_packet
from .retry import WEIGHTS

MISSING=-32768
NAMES=("repair","interaction","positions","scale","joint")
FEATURES=("old_minimum","gaps","runs","edge_gaps","first_gap","divisor","divisible_bits",
          "distinct","entropy","spread","absolute_peak","absolute_mean","delta_zero_fraction",
          "delta_entropy","delta_abs","delta_median","delta_tail","delta_peak","delta_scaled_abs",
          "delta_scaled_median","delta_scaled_tail","delta_scaled_peak","delta_signed_width",
          "jump_count","jump_width","variation","curvature","lag24_abs","sign_flips","flat_steps",
          "masked_edges","high_byte_entropy","rough_cost","first_value_width")


def signature(seq):
    return sha256(pack("<128h",*seq)).hexdigest()


def entropy(seq):
    n=len(seq)
    return -sum(count/n*log2(count/n) for count in Counter(seq).values())


def features(seq,old):
    words=validate_packet(seq)
    null=[x==MISSING for x in words]
    valid=[x for x in words if x!=MISSING] or [0]
    size=max(1,gcd(*valid))
    pairs=list(zip(valid,valid[1:]))
    delta=[b-a for a,b in pairs] or [0]
    jumps=sorted(abs(v) for v in delta)
    bits=[abs(v).bit_length() for v in delta]
    mean=fmean(jumps)
    peak=jumps[-1]
    median=jumps[len(jumps)//2]
    tail=jumps[int(.9*len(jumps))]
    gap_count=sum(null)
    runs=sum(x and not y for x,y in zip(null,[False]+null))
    spread=max(valid)-min(valid)
    turn=[b-a for a,b in zip(delta,delta[1:])] or [0]
    lag=[abs(b-a) for a,b in zip(valid,valid[24:])] or [0]
    cost=(sum(1+(v//size).bit_length() for v in jumps)+abs(valid[0]//size).bit_length())/8
    x=[old,gap_count,runs,int(null[0])+int(null[-1]),null.index(True) if gap_count else -1,
       size,log2(size),len(set(valid)),entropy(valid),spread,max(map(abs,valid)),fmean(map(abs,valid)),
       jumps.count(0)/len(jumps),entropy(delta),mean,median,tail,peak,mean/size,median/size,tail/size,peak/size,
       fmean(bits),sum(v>median*4 for v in jumps),max(bits)-min(bits),mean/(1+spread),
       fmean(map(abs,turn)),fmean(lag),sum(a*b<0 for a,b in zip(delta,delta[1:])),jumps.count(0),
       sum(a!=b for a,b in zip(null,null[1:])),entropy([v>>8 for v in valid]),
       cost+min(17,1+gap_count)+2*(size>1),abs(valid[0]).bit_length()]
    if len(x)!=len(FEATURES):
        raise ValueError("Unexpected feature count.")
    return x


@lru_cache
def load_policy():
    obj=json.loads((WEIGHTS/"priorities.json").read_text())
    if obj["features"]!=list(FEATURES) or obj["outcomes"]!=list(NAMES):
        raise ValueError("Unknown allocation model.")
    return obj


def priority(words,old):
    if not isinstance(old,int) or old<=96 or MISSING not in words:
        raise ValueError("This model is for originally unresolved 96-byte cases with missing readings.")
    x=features(words,old)
    predictions=[]
    for tree in load_policy()["trees"]:
        node=tree
        while len(node)==4:
            f,c,l,r=node
            node=l if x[f]<=c else r
        predictions.append(node)
    return {name:round(fmean(values),7) for name,values in zip(NAMES,zip(*predictions),strict=True)}
