"""Compare two reports from the same runner, population, VM and compiler profile."""
import argparse,json,math
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument('baseline',type=Path)
p.add_argument('candidate',type=Path)
p.add_argument('--budget',type=float,default=5,help='Allowed percent increase per workload for mean, p95, and maximum CU')
args=p.parse_args()
if not math.isfinite(args.budget) or args.budget<0:p.error('Enter a finite nonnegative percentage.')
def report(f):
    r=json.loads(f.read_text())
    if len(r['operations'])!=48 or len(set(v['name'] for v in r['operations']))!=48:raise SystemExit('Missing or duplicate operations')
    return r
a,b=report(args.baseline),report(args.candidate)
for k in ['seed','count','litesvm','profile','lab','vectorHash','runnerHash']:
    if a[k]!=b[k]:raise SystemExit('Incompatible '+k+'. Generate a new baseline with the intended configuration.')
changes=[]
for x,y in zip(a['operations'],b['operations']):
    if x['name']!=y['name']:raise SystemExit('Workloads differ')
    for key in ('rs','root','rt'):
        for kind,n in (('accepted',a['count']),('rejected',14)):
            v=x['metrics'][key][kind]
            w=y['metrics'][key][kind]
            if v['n']!=n or w['n']!=n:raise SystemExit('Invalid number of observations')
            for stat in ('mean','p95','max'):
                old=v[stat];new=w[stat]
                if not (math.isfinite(old) and math.isfinite(new) and old>0 and new>0):raise SystemExit('Invalid CU')
                if (new-old)*100>args.budget*old:
                    changes.append(f"{x['name']} {key} {kind} {stat} {old} -> {new} CU (+{(new/old-1)*100:.2f}%)")
if changes:
    print(*changes,sep='\n')
    raise SystemExit(1)
print(f'PASS. All 48 workloads stay within the configured +{args.budget:g}% CU budget.')
