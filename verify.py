"""Audit the three published SolanaBench runs with Python 3. No network calls."""
from pathlib import Path
from collections import Counter
import gzip, hashlib, json, sys, zipfile
ROOT=Path(__file__).resolve().parent
KIT=ROOT/'benchmarks/solana'
OUT=ROOT/'results/v0.1.0'
LABELS=('llvm-10000','anza-10','anza-10000')
ARMS=('root','rt','rs')
REPLAY='8c7579ec15383e80013f20dbbaad0f8c8249b6facb88c462cab5485616643812'
RUNNER='7e8505bec4e5265fed82387fa2e04a9d615d7dd1345a796caf7fc2b6cf3061e4'
def check(ok,msg):
    if not ok: raise ValueError(msg)
def sha(b): return hashlib.sha256(b).hexdigest()
def stats(h):
    n=sum(h.values())
    def pct(q):
        i=(n*q+99)//100
        for v in sorted(h):
            i-=h[v]
            if i<=0:return v
    return dict(n=n,mean=round(sum(k*v for k,v in h.items())/n,4),p50=pct(50),p95=pct(95),max=max(h))
def inspect(folder,raw,label,kit=KIT):
    r=json.loads((folder/'results.json').read_bytes())
    manifest=(folder/'build.json').read_bytes()
    b=json.loads(manifest)
    lab=label==LABELS[0]
    n=int(label.split('-')[1])
    baseline=json.loads((kit/'out/build.json').read_bytes())
    check(b['lab'] is lab and r['lab'] is lab and r['profile']==b['rustProfile'],'Profile mismatch')
    check(r['build']==sha(manifest) and r['build'].startswith('3c9099dc0708' if lab else 'd51007b7f3ab'),'Unexpected build')
    check(r['count']==n and r['seed']==20261221 and r['litesvm']=='1.6.4' and r['runnerHash']==RUNNER and r['originalRunnerHash']==sha((kit/'run.mjs').read_bytes()),'Unexpected configuration')
    check(r['csvSha256']==sha(raw) and (not lab or sha(raw)==REPLAY),'CSV digest mismatch for '+label)
    check(len(r['operations'])==len(b['ops'])==48,'Expected 48 workloads')
    lines=iter(raw.splitlines())
    check(next(lines)==b'workload,case,x,y,z,v,expected,rootbit_cu,rattlec_cu,rust_cu','CSV schema')
    totals={a:{k:Counter() for k in ('accepted','rejected','elfBytes')} for a in ARMS}
    paired=hashlib.sha256()
    smoke=hashlib.sha256()
    for orig,op,row in zip(baseline['ops'],b['ops'],r['operations']):
        name=orig['name']
        check(all(orig[k]==op[k]==row[k] for k in ['name','group']),'Wrong operation '+name)
        hist={a:{'accepted':Counter(),'rejected':Counter()} for a in ARMS}
        for i in range(n+14):
            line=next(lines)
            prefix,root,rt,rs=line.rsplit(b',',3)
            paired.update(line.rsplit(b',',1)[0]+b'\n')
            if i<10 or i>=n:smoke.update(line+b'\n')
            kind='accepted' if i<n else 'rejected'
            for a,v in zip(ARMS,(root,rt,rs)):
                check(v.isdigit() and len(v)<=8,'Invalid CU in '+name)
                hist[a][kind][int(v)]+=1
        for a in ARMS:
            m=op['builds'][a]
            check(m['source']==sha((kit/'out'/name/('calc.'+a)).read_bytes()),'Source changed')
            check((a=='rs' and not lab) or m==orig['builds'][a],'Frozen build changed')
            q=row['metrics'][a]
            check(q['bytes']==m['bytes'],'Size mismatch')
            totals[a]['elfBytes'][m['bytes']]+=1
            for k,h in hist[a].items():
                check(stats(h)==q[k],f'Incorrect {a} {name} {k}')
                totals[a][k].update(h)
    check(next(lines,None) is None,'Unexpected extra rows')
    check({a:{k:stats(h) for k,h in d.items()} for a,d in totals.items()}==r['summary'],'Summary mismatch')
    print('Verified',label,48*(n+14),'CSV rows')
    return paired.digest(),smoke.digest(),r
def compare(allruns):
    llvm,smoke,anza=[allruns[x] for x in LABELS]
    check(llvm[0]==anza[0] and llvm[2]['vectorHash']==anza[2]['vectorHash'],'10K inputs, expected results or frozen CU columns differ')
    check(smoke[1]==anza[1] and smoke[2]['build']==anza[2]['build'],'Anza smoke rows differ from 10K')
    print('Matched both 10K profiles on inputs, expected outputs and Rootbit/Rattlec CU. Matched all Anza smoke cases.')
def verify(assets,restore=False):
    for line in (ROOT/'SHA256SUMS').read_text().splitlines():
        digest,name=line.split('  ')
        check(sha((assets/name).read_bytes())==digest,'Changed release file '+name)
    compare({key:inspect(OUT/key,gzip.decompress((assets/(key+'.csv.gz')).read_bytes()),key) for key in LABELS})
    for key in ('llvm-10000','anza-10000'):
        with zipfile.ZipFile(assets/(key+'-sbpf.zip')) as z:
            for op in json.loads((OUT/key/'build.json').read_bytes())['ops']:
                for a,m in op['builds'].items():
                    name=op['name']+'/'+a+'.so'
                    data=z.read(name)
                    check(sha(data)==m['sha256'] and len(data)==m['bytes'],name)
                    if restore and key=='llvm-10000':
                        p=KIT/'out'/name
                        if p.exists():check(sha(p.read_bytes())==m['sha256'],'Conflicting binary '+name)
                        else:
                            with p.open('xb') as f:f.write(data)
    print('Both sBPF archives match the build manifests.')
if __name__=='__main__':
    verify(ROOT/'release', '--restore' in sys.argv)
