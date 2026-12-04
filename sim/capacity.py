"""Post-selection, exploratory effective-capacity sweep.

Fixed QoS thresholds = LRU's modeled total cost and p95 at the reference
capacity of each held-out case. No tuning, monotonicity assumption, or
physical RAM claim. Each synthetic trace is replayed at every grid point.
"""
import argparse
import json
from pathlib import Path
from statistics import mean
from sim.engine import Cost, digest, replay, trace, validate_weights
from sim.optimize import TEST

GRID=tuple(range(32,129,8))

def run(weights,events=2400):
    weights=validate_weights(weights)
    rows=[]
    for kind,seed,reference in TEST:
        e=trace(kind,seed,events)
        ref=replay(e,reference,'lru')
        threshold={k:ref[k] for k in ('modeled_cost','p95_cost')}
        def qualifies(r):
            return all(r[k]<=v for k,v in threshold.items())
        points=[]
        for capacity in sorted(set(GRID+(reference,))):
            baseline=replay(e,capacity,'lru')
            candidate=replay(e,capacity,'score',weights)
            points.append({'capacity':capacity,'lru':baseline,'candidate':candidate})
        def minimum(label):
            return next((p['capacity'] for p in points if qualifies(p[label])),None)
        a,b=minimum('lru'),minimum('candidate')
        rows.append({'kind':kind,'seed':seed,'trace_sha256':digest(e),
                     'reference_pages':reference,'threshold':threshold,'grid':points,
                     'lru_min_pages':a,'candidate_min_pages':b,
                     'page_saving_fraction':None if b is None else 1-b/a})
    savings=[r['page_saving_fraction'] for r in rows if r['page_saving_fraction'] is not None]
    return {'status':'exploratory synthetic capacity proxy; no physical-RAM or kernel claim',
            'events_per_trace':events,'weights':weights,'cost':Cost().__dict__,
            'mean_saving_fraction_successful_cases':mean(savings) if savings else None,
            'strictly_better':sum(s>0 for s in savings),'equal':sum(s==0 for s in savings),
            'worse':sum(s<0 for s in savings),'no_feasible_candidate':len(rows)-len(savings),
            'cases':rows}
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--candidate',default='sim/candidate.json')
    p.add_argument('--out',default='results/capacity-v1.json')
    p.add_argument('--events',type=int,default=2400)
    args=p.parse_args()
    if not 400<=args.events<=100000:
        p.error('events 400..100000')
    report=run(json.loads(Path(args.candidate).read_text())['weights'],args.events)
    out=Path(args.out); out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(report,indent=2)+'\n')
    for r in report['cases']:
        print(r['kind'],r['reference_pages'],r['lru_min_pages'],r['candidate_min_pages'])
    print(json.dumps({k:v for k,v in report.items() if k!='cases'},indent=2))
if __name__=='__main__':
    main()
