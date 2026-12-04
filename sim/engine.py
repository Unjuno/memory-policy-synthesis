"""Deterministic fixed-size anonymous-page trace replay.

Every first touch creates a dirty demand-zero page. Evicted dirty pages
require a write; refaults read backing store. No overlap, compression,
prefetch or actual time model. Costs are dimensionless assumptions.
"""
from collections import OrderedDict, defaultdict, deque
from dataclasses import dataclass
from itertools import islice
from random import Random
import hashlib
import json

@dataclass(frozen=True)
class Access:
    app: int
    page: int
    write: bool

@dataclass(frozen=True)
class Cost:
    zero: int = 1
    read: int = 8
    write: int = 4

@dataclass
class Page:
    last: int
    hits: int
    dirty: bool
    referenced: bool = True

# Fixed candidate window; positive score means evict first. All features
# are nonnegative and observable before the current demand is serviced.
WINDOW = 8
LRU = (1, 0, 0, 0)
FIXED = (1, 24, 12, 8)
MAX_WEIGHT = 64
MAX_AGE = 65535
MAX_HITS = 63

def trace(kind, seed, n=2400):
    rng = Random(seed)
    events = []
    apps = 4 if seed < 1000 else 5
    for t in range(n):
        if kind == 'switch':
            a = (t // 160) % apps
            p = rng.randrange(24) if rng.random() < .88 else rng.randrange(24, 96)
        elif kind == 'scan':
            a = (t // 200) % apps
            p = (24 + t % 128) if t % 5 < 2 else rng.randrange(24)
        elif kind == 'mixed':
            a = rng.randrange(apps) if rng.random() < .25 else (t // 100) % apps
            p = rng.randrange(16) if rng.random() < .78 else rng.randrange(16, 112)
        elif kind == 'uniform':
            a = rng.randrange(apps)
            p = rng.randrange(48)
        elif kind == 'burst':
            a = (t // (55 + seed % 23)) % apps
            p = rng.randrange(12) if rng.random() < .8 else rng.randrange(12, 96)
        else:
            raise ValueError(kind)
        events.append(Access(a, p, rng.random() < .12))
    return events

def digest(events):
    return hashlib.sha256(json.dumps([(x.app,x.page,x.write) for x in events],
                                    separators=(',',':')).encode()).hexdigest()

def score(weights, age, hits, other, dirty):
    a,b,c,d = weights
    return a*min(age,MAX_AGE) - b*min(hits,MAX_HITS) + c*other - d*dirty

def validate_weights(w):
    if len(w)!=4 or any(type(x) is not int or not 0 <= x <= MAX_WEIGHT for x in w):
        raise ValueError('four integer weights in [0,64] required')
    return tuple(w)

def replay(events, capacity, policy='lru', weights=LRU, cost=Cost(), native=None):
    if capacity < 1:
        raise ValueError('capacity must be positive')
    if policy not in ('lru','clock','fixed','score','oracle'):
        raise ValueError(policy)
    if policy == 'fixed':
        weights=FIXED
    weights=validate_weights(weights)
    resident=OrderedDict()
    backed=set()
    seen=set()
    future=defaultdict(deque)
    if policy=='oracle':
        for t,e in enumerate(events):
            future[e.app,e.page].append(t)
    faults=refaults=zeros=writes=scanned=evictions=0
    stalls=[]
    peak=0
    for t,e in enumerate(events):
        key=(e.app,e.page)
        if policy=='oracle':
            assert future[key].popleft()==t
        if key in resident:
            p=resident[key]
            p.last=t
            p.hits=min(MAX_HITS,p.hits+1)
            p.dirty |= e.write
            p.referenced=True
            if policy!='clock':
                resident.move_to_end(key)
            stalls.append(0)
            continue
        faults+=1
        stall=0
        if len(resident)==capacity:
            if policy=='lru':
                victim=next(iter(resident)); scanned+=1
            elif policy=='clock':
                while True:
                    victim=next(iter(resident)); scanned+=1
                    if not resident[victim].referenced:
                        break
                    resident[victim].referenced=False
                    resident.move_to_end(victim)
            elif policy=='oracle':
                victim=max(resident, key=lambda k: future[k][0] if future[k] else len(events))
                scanned+=len(resident)
            else:
                candidates=list(islice(resident, WINDOW))
                scanned+=len(candidates)
                features=[(t-resident[k].last,resident[k].hits,int(k[0]!=e.app),
                           int(resident[k].dirty)) for k in candidates]
                idx = native(weights,features) if native else max(
                    range(len(candidates)),key=lambda i:score(weights,*features[i]))
                if not 0<=idx<len(candidates):
                    # Fail closed to oldest resident, independent of model output.
                    idx=0
                victim=candidates[idx]
            page=resident.pop(victim); evictions+=1
            if page.dirty:
                writes+=1; stall+=cost.write; backed.add(victim)
        if key in seen:
            assert key in backed, 'anonymous data lost'
            refaults+=1; stall+=cost.read
            dirty=e.write
        else:
            seen.add(key); zeros+=1; stall+=cost.zero
            dirty=True
        resident[key]=Page(t,1,dirty)
        peak=max(peak,len(resident))
        assert len(resident)<=capacity
        stalls.append(stall)
    ordered=sorted(stalls)
    p95=ordered[max(0,(95*len(ordered)+99)//100-1)] if ordered else 0
    assert faults==refaults+zeros and sum(stalls)==zeros*cost.zero+refaults*cost.read+writes*cost.write
    return dict(accesses=len(events),faults=faults,refaults=refaults,first_touches=zeros,
                writes=writes,evictions=evictions,scanned=scanned,peak_pages=peak,
                modeled_cost=sum(stalls),p95_cost=p95)
