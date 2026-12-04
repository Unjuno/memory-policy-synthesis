"""Fixed train/held-out splits; equal-budget random vs local policy search."""
import argparse
import hashlib
import json
from pathlib import Path
from random import Random
from statistics import mean
from sim.engine import Cost, FIXED, LRU, digest, replay, trace

TRAIN = [('switch',11,64),('scan',22,64),('mixed',33,80),('uniform',44,96)]
# Never use this split to select candidates. Report all outcomes.
TEST = [(k,s,c) for k,s,c in [('switch',1001,56),('switch',1002,96),
        ('scan',1003,56),('scan',1004,96),('mixed',1005,64),('mixed',1006,96),
        ('uniform',1007,64),('burst',1008,80)]]
COSTS = [Cost(1,8,4),Cost(1,16,2),Cost(1,4,12)]

def cases(spec,n):
    return [(k,s,c,trace(k,s,n)) for k,s,c in spec]

def search(train,budget,seed,method):
    rng=Random(seed)
    baseline=[replay(e,c)['modeled_cost'] for k,s,c,e in train]
    history=[]
    best=LRU
    best_loss=float('inf')
    seen=set()
    for i in range(budget):
        if i==0:
            w=LRU
        elif i==1:
            w=FIXED
        else:
            while True:
                if method=='local' and rng.random()<.75:
                    w=list(best)
                    j=rng.randrange(4)
                    w[j]=max(0,min(64,w[j]+rng.choice([-16,-8,-4,-1,1,4,8,16])))
                    w=tuple(w)
                else:
                    w=tuple(rng.randrange(65) for _ in range(4))
                if w not in seen:
                    break
        seen.add(w)
        ratios=[replay(e,c,'score',w)['modeled_cost']/b for (k,s,c,e),b in zip(train,baseline)]
        # Mean normalized cost plus explicit guard against a >5% training regression.
        loss=mean(ratios)+2*max(0,max(ratios)-1.05)
        history.append({'weights':w,'loss':loss,'mean_ratio':mean(ratios),'worst_ratio':max(ratios)})
        if loss<best_loss:
            best_loss,best=loss,w
    return best,history

def run(budget=32,n=2400):
    train=cases(TRAIN,n)
    test=cases(TEST,n)
    chosen,lh=search(train,budget,20261205,'local')
    random_w,rh=search(train,budget,20261205,'random')
    # Only the training criterion chooses the nominated winner.
    local_wins=min(x['loss'] for x in lh)<=min(x['loss'] for x in rh)
    nominated=chosen if local_wins else random_w
    rows=[]
    for k,s,c,e in test:
        for cost in COSTS:
            policies=[('lru','lru',LRU),('clock','clock',LRU),('fixed','fixed',FIXED),
                      ('random_search','score',random_w),('local_search','score',chosen),
                      ('nominated','score',nominated),('belady_fault_oracle','oracle',LRU)]
            values={label:replay(e,c,p,w,cost) for label,p,w in policies}
            rows.append({'kind':k,'seed':s,'capacity_pages':c,'trace_sha256':digest(e),
                         'cost':cost.__dict__,'results':values})
    primary=[r for r in rows if r['cost']==COSTS[0].__dict__]
    summary={}
    for label in primary[0]['results']:
        summary[label]={
            'mean_cost_ratio_to_lru':mean(r['results'][label]['modeled_cost']/r['results']['lru']['modeled_cost'] for r in primary),
            'mean_refault_ratio_to_lru':mean(r['results'][label]['refaults']/max(1,r['results']['lru']['refaults']) for r in primary),
            'worst_cost_ratio_to_lru':max(r['results'][label]['modeled_cost']/r['results']['lru']['modeled_cost'] for r in primary),
            'wins_vs_lru':sum(r['results'][label]['modeled_cost']<r['results']['lru']['modeled_cost'] for r in primary)}
    return {'version':1,'status':'synthetic exploration, not Linux/MGLRU/SOTA evidence',
            'events_per_trace':n,'budget_per_search':budget,'seed':20261205,
            'train':[{'kind':k,'seed':s,'capacity_pages':c,'sha256':digest(e)} for k,s,c,e in train],
            'local_weights':chosen,'random_weights':random_w,'nominated_weights':nominated,
            'nomination':'local' if local_wins else 'random','local_history':lh,'random_history':rh,
            'primary_summary':summary,'heldout':rows}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--budget',type=int,default=32)
    ap.add_argument('--events',type=int,default=2400)
    ap.add_argument('--out',default='results/sim-v1.json')
    a=ap.parse_args()
    if not 2<=a.budget<=512 or not 400<=a.events<=100000:
        ap.error('budget 2..512, events 400..100000')
    report=run(a.budget,a.events)
    out=Path(a.out); out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ('nomination','nominated_weights','primary_summary')},indent=2))
if __name__=='__main__':
    main()
