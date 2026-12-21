"""Isolated, resumable Mycelium SolanaBench for Modal 1.7.1 and Python 3.12."""
from pathlib import Path
import hashlib,io,json,os,shutil,subprocess,sys,tempfile,zipfile
import modal
app=modal.App('mycelium-solana-resume')
HERE=Path(__file__).resolve().parent
image=modal.Image.from_registry('node:24-bookworm',add_python='3.12')
if modal.is_local():
    if not (HERE/'run.mjs').exists():
        HERE=Path.home()/'Mycelium-SolanaBench/benchmarks/solana'
    if not (HERE/'run.mjs').is_file(): raise SystemExit('Place modal_resume.py alongside run.mjs in the extracted kit.')
    image=(image.add_local_file(HERE/'package.json','/bench/package.json',copy=True)
          .add_local_file(HERE/'package-lock.json','/bench/package-lock.json',copy=True)
          .run_commands('cd /bench && npm ci --ignore-scripts --no-audit --no-fund && node -e "require(\'litesvm\')"'))
def pack(folder,files):
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,'w',zipfile.ZIP_DEFLATED) as z:
        for f in files:z.write(folder/f,str(f))
    return stream.getvalue()
def unpack(data,path):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for info in z.infolist():
            if not (path/info.filename).resolve().is_relative_to(path.resolve()):raise ValueError('Unsafe path')
        z.extractall(path)
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def anza(work):
    # Same sources, using the sbpfv3 target provided by Anza instead of the lab emitter.
    import urllib.request
    tag='v1.57'
    asset='platform-tools-linux-x86_64.tar.bz2'
    api='https://api.github.com/repos/anza-xyz/platform-tools/releases/tags/'+tag
    req=urllib.request.Request(api,headers={'User-Agent':'Mycelium-SolanaBench'})
    with urllib.request.urlopen(req,timeout=40) as resp:
        meta=json.load(resp)
    item=next(a for a in meta['assets'] if a['name']==asset)
    want=item.get('digest') or ''
    if not want.startswith('sha256:'):raise ValueError('Missing platform-tools SHA-256, stopping before download.')
    tools=work/'tools'
    tools.mkdir()
    archive=tools/'platform.tbz2'
    url='https://github.com/anza-xyz/platform-tools/releases/download/'+tag+'/'+asset
    subprocess.run(['curl','-fsSL','--retry','2','--max-time','300',url,'-o',archive],check=True)
    with archive.open('rb') as f:got=hashlib.file_digest(f,'sha256').hexdigest()
    if 'sha256:'+got!=want:raise ValueError('Unexpected platform-tools digest')
    subprocess.run(['tar','xjf',archive,'-C',tools],check=True)
    rust=tools/'rust/bin'
    env=dict(os.environ,PATH=str(rust)+':'+str(tools/'llvm/bin')+':'+os.environ['PATH'],RUSTC=str(rust/'rustc'),CARGO_NET_OFFLINE='true')
    cargo=rust/'cargo'
    version=subprocess.check_output([rust/'rustc','-Vv'],env=env,text=True).strip()
    print('Anza compiler',version,flush=True)
    p=work/'out/build.json'
    m=json.loads(p.read_text())
    m.update(rustProfile='Anza platform-tools '+tag+' / sbpfv3-solana-solana',lab=False,rustc=version,platformSha256=got)
    for o in m['ops']:
        d=work/'out'/o['name']
        # Separate targets avoid reusing cached builds across operations.
        src=d/'calc.rs'
        if digest(src)!=o['builds']['rs']['source']:raise ValueError('Changed Rust source')
        (d/'Cargo.toml').write_text('[package]\nname="calc"\nversion="0.1.0"\nedition="2021"\n[lib]\ncrate-type=["cdylib"]\npath="calc.rs"\n[profile.release]\nlto="fat"\ncodegen-units=1\nopt-level=3\npanic="abort"\n')
        subprocess.run([cargo,'build','--offline','--release','--target','sbpfv3-solana-solana','--quiet'],cwd=d,env=env,check=True)
        elf=d/'rs.so'
        subprocess.run([tools/'llvm/bin/llvm-objcopy','--strip-sections',d/'target/sbpfv3-solana-solana/release/calc.so',elf],check=True)
        o['builds']['rs'].update(sha256=digest(elf),bytes=elf.stat().st_size)
    p.write_text(json.dumps(m,indent=2)+'\n')
def payload_for_run():
    sys.path.insert(0,str(HERE))
    from hf_run import stage
    with tempfile.TemporaryDirectory() as t:
        d=Path(t)
        stage(d)
        return pack(d,sorted(p.relative_to(d) for p in d.rglob('*') if p.is_file()))
import math, csv, time, platform, collections, fcntl
BASE_RUN='3ac99bf7520b9cc529b5982219245fef5cf943cd56046a93546969b7a109d04d'
BASE_BUILD='3c9099dc0708bf6bdeea7eb6d0d63e13fae0a60ff245a7cf94e9e82abc1181e3'
# Per-operation exact CSV digests, derived independently on Linux with the original replay ELFs.
REFERENCE=['f7ccaf76f5e8680ec4c2ab32aee4e6de0fbe89b5821f4ff63f9b5c69a1d9a517', '3306adf400c54aec7d6d5ed05e7eb96d070c42dddeef665ae41ff23d040ba7e8', '40c192ae1d0496e8ff71776e6c60b2a206892ed961653f21432a3425cf1ae42f', '096e074b45e087903bdf02a3b9db738c96facd1254397076a40f9696c78ef175', '1e36196a8d91c13a2e3942f7e961e7366b115e21de3f04426eb006f8bd817916', 'd26b1a1fec27978371a558ed97d2685d55ffbcc97d4d894886c41500c0b58951', 'b4c2138d90a86a4371edd35b1ca7b693a22edbd8df2931189defebc6a6d27146', '9279a6a67222604ad71645beb3a743f2ec5dc3c178b05ad3d12d4b712fa660aa', '7f1406fc8b73c46af4929b12a47e6fef20c5f70dd1f13b0db912c3f2a5e9251e', '9e8c4c31b04a64323d1b55909addde0012dd306305d28c23e46bdd5b6491603b', 'b32e020bfc9a70b373ab4c3c1bf8c198d9e674128b93aa62abbee0ab51ce9d57', '0707b41d2edffcd3ad5a112bce9f858ef40ce0ebc9618a982ed78b194b53961f', '264b29b4d03faac0b5dcdc79fe3f3b789069f6fdf94fad685346019c529579a7', 'e063fe33461fbde8b4d121c403971cc11c7f6f4c3c921eafe637fc43e915930d', '15cd6d264fc75889b8f3d6bc9b4c770da65e0c9d79f3988a3dbcf670344a29ef', 'de9b5740a38f98288f360f5871b91d8cbf4e63a6d136a1dfc57b24bdd9b26a5d', '571e5e2162f4ee10f51dd9e0d2256d950ede140aa12035f5e57dcb54cc987e29', '1e20957f83474e315a21e4877570e5bf9c703f8dbbad66ec70135749ea91a910', 'dea77f915d096c68b06acb294210a2ec1af1a51254665a4ebd04c6428568c475', '2d74c0368f0c725cd500b0b970817d378c2701536e7223d75621c2d45fb315f3', 'd608faf8a54b5bb8eb346cf766c6d5fbf8e88790669f007ded55c77151cb03c2', 'd473ab78c378c10d81a8a90c436ebc655d82a7c29e019bae8ac365e0751f3a14', 'a2f0816d64722cc62c04c3a9fc9658bc4b4e9ba30a0a6148f0c78e5920f6d1ff', '5fb3b3fed0dd92bd64095957dc9740586504a6fe1fa2073d1ef195ba4a360617', '0ba99b64292c7c448c8add558f43d0eae0e6acc80b238b18d8284cacbdea5735', 'e58cff6fc00dfc1b95351bbf78ca5267b690707c4f7da3cfa4ae88d5080bfad2', '8ad6e26a86f6748b24ce1490700b98614571af07ea3b28bcf8214bd4a0e71034', '90699f386b4326caa8fd141309ffd6bea4749d1daf1e9722fff35c1136e3e112', '68d8b6f1df4541f908c82b4b3ae4818ce6af0baed7093318cdfeadad2ab315b4', 'cf69e32e91c053142dd81aa6c4eb43353be486ca19fc47876b2c7d568744cdfc', '1fb2fbd897ceb404845003888050b2a13b573100b8e38eb023806184a19493c6', 'eeacc87a310f8eb53ba3f41858b2b71f2ba6e771d38af0104c7af892a624f88c', 'c5153ec2aaf6ba4c7eee0289a6d4f5174c1064b634bb34106989a402a93a2fe8', 'c6d7eb725c5771ed7a3c08becb4f6d58c7cf8e70e2435a000abd7856582445db', '1aeb2983732fe56fe4ba8fb87a4c33710940edc9b3fab06c03e5c6caf580c02c', 'f793d29aadb4524f867610b8879ae62f49fb8e7cf7a5976a6107c9cb26348ca6', '3a4ec9b664082af9f52eb9849d10d9bbc41c3552156d3303179cc436385938dd', '8657044230f338c98137c6ef59d7abccb2df17b3c6c4d9df3103769fe54967f2', '3554e09e3bcdaba1f9ad565dcb2e51365edf99221971269bb460d48fdb008d33', 'de24f542ed68f8fa9d468debab4714bb070778d8bf329fe5087e967ab563041e', '39bf302ff94c20cc3f5bc8275c22283f0536886d7950f9c138327aca2be0864b', '04dbebf5541b7d194ba298826ea715246c0d147c4e1960fbe542d7c63d99e3d8', '92203f08afcf05d2bdd0bb70132ffca530c2f8cb4daaeca81e01d60064565454', '177ffa61637e5f4ab607908df5b91b75f4b30c2332f5ac18bc7eebf0344353d1', 'a4bd9395cad750902ade62853546be7986d54b33bc39fe6174a2da1009855ebe', 'a990614171e185f21fcc706a888aed8c92aa15adac9fba92046ffb18450ea3ff', 'adba4d2fff8599b87662008e12b078b021b0a95c6efaf5e490b4351a1a033e09', 'a73940bd2a42b06db119fa2e4d9c1568aa55b57e324852aa6102adf329416bc8']
HEADER=b'workload,case,x,y,z,v,expected,rootbit_cu,rattlec_cu,rust_cu\n'
ARMS=('root','rt','rs')
def require(cond,msg):
    if not cond:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def atomic(path,b):
    t=path.with_suffix(path.suffix+'.partial')
    with t.open('wb') as f:
        f.write(b); f.flush(); os.fsync(f.fileno())
    t.replace(path)
def isolated(source):
    require(sha(source)==BASE_RUN,'This tool is for the original SolanaBench 0.1 runner. Check your kit.')
    old=b'of build.ops){'
    require(source.count(old)==1,'Unexpected benchmark loop.')
    return source.replace(old,b'of build.ops.slice(+process.argv[3],+process.argv[3]+1)){')
def one(data,samples,i,modules):
    with tempfile.TemporaryDirectory() as tmp:
        w=Path(tmp)
        unpack(data,w)
        (w/'node_modules').symlink_to(modules,target_is_directory=True)
        js=w/'run.mjs'
        js.write_bytes(isolated(js.read_bytes()))
        # Starting a fresh process releases ALL JS and native VM allocations after the operation.
        subprocess.run(['node','run.mjs',str(samples),str(i)],cwd=w,check=True,timeout=210,stdout=subprocess.DEVNULL)
        return pack(w,['observations.csv','results.json'])
@app.function(image=image,cpu=1.0,memory=2048,max_containers=1,retries=0,timeout=260)
def operation(data:bytes,samples:int,index:int):
    return one(data,samples,index,Path('/bench/node_modules'))
@app.function(image=image,cpu=1.0,memory=4096,max_containers=1,retries=0,timeout=1200)
def compile_anza(data:bytes):
    with tempfile.TemporaryDirectory() as tmp:
        w=Path(tmp);unpack(data,w)
        files=[p.relative_to(w) for p in w.rglob('*') if p.is_file()]
        anza(w)
        return pack(w,files)
def readzip(blob,key):
    with zipfile.ZipFile(io.BytesIO(blob)) as z:return z.read(key)
def validate(blob,index,op,n,buildid,runner,need_ref=False):
    raw=readzip(blob,'observations.csv')
    r=json.loads(readzip(blob,'results.json'))
    name=op['name']
    require(r['build']==buildid and r['count']==n and r['runnerHash']==runner and r['seed']==20261221 and r['litesvm']=='1.6.4','Run configuration mismatch')
    require(r['csvSha256']==sha(raw) and raw.startswith(HEADER) and raw.endswith(b'\n'),'Damaged CSV in '+name)
    if need_ref:require(sha(raw)==REFERENCE[index],'CSV differs from independent reference for '+name)
    require(len(r['operations'])==1 and r['operations'][0]['name']==name,'Unexpected workload')
    require(raw.count(b'\n')==n+15,'Row count error in '+name)
    for arm in ARMS:
        q=r['operations'][0]['metrics'][arm]
        require(q['accepted']['n']==n and q['rejected']['n']==14 and q['bytes']==op['builds'][arm]['bytes'],'Unexpected counts or ELF size')
    return r,raw
def stats(hist):
    count=sum(hist.values())
    def value(q):
        target=(count*q+99)//100
        for x in sorted(hist):
            target-=hist[x]
            if target<=0:return x
    return dict(n=count,mean=round(sum(x*y for x,y in hist.items())/count,4),p50=value(50),p95=value(95),max=max(hist))
def recover_legacy(path,folder,build,n,runner):
    # Only import whole blocks with independently reproduced input, output and CU bytes.
    require(n==10000 and len(REFERENCE)==48,'Recovery requires the original 10k replay kit')
    require(path.is_file() and 0<path.stat().st_size<64000000,'Missing, empty or oversized recovery CSV')
    lines=path.read_bytes().replace(b'\r\n',b'\n').splitlines(keepends=True)
    require(HEADER in lines,'No CSV header. Omit --recover to start a clean replay.')
    pos=lines.index(HEADER)+1
    found=0
    for i,op in enumerate(build['ops']):
        raw=HEADER+b''.join(lines[pos:pos+n+14])
        if sha(raw)!=REFERENCE[i]:break
        pos+=n+14
        found+=1
        p=folder/(op['name']+'.zip')
        if p.exists():continue
        values=[(collections.Counter(),collections.Counter()) for a in ARMS]
        for j,line in enumerate(raw.splitlines()[1:]):
            for k,v in enumerate(line.split(b',')[-3:]):values[k][j>=n][int(v)]+=1
        metrics={k:{'accepted':stats(values[t][0]),'rejected':stats(values[t][1]),'bytes':op['builds'][k]['bytes']} for t,k in enumerate(ARMS)}
        meta=dict(build=BASE_BUILD,count=n,seed=20261221,runnerHash=runner,csvSha256=sha(raw),node='original worker',litesvm='1.6.4',
            vectorHash='779e21bd98b610939f002b5b1ceee0db81a9e57c8c226489d901f98aaa79208e',
            operations=[dict(name=op['name'],group=op['group'],metrics=metrics)],legacy=True,originalRunnerHash=BASE_RUN,wallSeconds=None)
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
            z.writestr('observations.csv',raw);z.writestr('results.json',json.dumps(meta))
        validate(buf.getvalue(),i,op,n,BASE_BUILD,runner,True)
        atomic(p,buf.getvalue())
    print('Confirmed',found,'complete original workload(s) against independent reference hashes. Partial or differing blocks will be rerun.')
    require(found>0,'No complete matching blocks. Remove --recover to start clean.')
def merge(folder,build,n,buildid,runner,site):
    totals={a:{k:collections.Counter() for k in ('accepted','rejected','elfBytes')} for a in ARMS}
    rows=[];legacy=[];wall=0;versions=set();vec=set()
    tmp=folder/'combined.partial'
    match=0
    with tmp.open('wb') as out:
        out.write(HEADER)
        for i,op in enumerate(build['ops']):
            p=folder/(op['name']+'.zip')
            r,raw=validate(p.read_bytes(),i,op,n,buildid,runner)
            if n==10000 and buildid==BASE_BUILD and REFERENCE and r['csvSha256']==REFERENCE[i]:match+=1
            if r.get('legacy'):
                require(buildid==BASE_BUILD and n==10000 and r['csvSha256']==REFERENCE[i],'Invalid imported results')
                legacy.append(op['name'])
            versions.add(r['node']);vec.add(r['vectorHash'])
            wall+=r['wallSeconds'] or 0
            rows.extend(r['operations'])
            out.write(raw[len(HEADER):])
            for j,line in enumerate(raw.splitlines()[1:]):
                cols=line.split(b',')
                require(len(cols)==10 and cols[0].decode()==op['name'],'Bad CSV row')
                if j<n:require(int(cols[1])==j and cols[6].isdigit(),'Bad accepted case')
                else:require(cols[6]==b'reject','Bad rejection case')
                for key,value in zip(ARMS,cols[-3:]):
                    totals[key]['accepted' if j<n else 'rejected'][int(value)]+=1
            for a in ARMS:totals[a]['elfBytes'][op['builds'][a]['bytes']]+=1
    require(len(vec)==1,'Different input digests')
    result=dict(seed=20261221,count=n,profile=build['rustProfile'],lab=build['lab'],node=sorted(versions),litesvm='1.6.4',
        vectorHash=vec.pop(),runnerHash=runner,originalRunnerHash=BASE_RUN,build=buildid,operations=rows,
        wallSeconds=round(wall,3),timeScope='sum of fresh child runner durations, excluding recovered blocks and job overhead',
        recoveredOperations=legacy,site=site,summary={a:{k:stats(h) for k,h in m.items()} for a,m in totals.items()},csvSha256=digest(tmp))
    if buildid==BASE_BUILD and n==10000 and REFERENCE:
        print('Independent local CSV matches:',match,'of 48')
        result['localReferenceMatches']=match
    tmp.replace(folder/'observations.csv')
    atomic(folder/'results.json',(json.dumps(result,indent=2)+'\n').encode())
    subprocess.run([sys.executable,HERE/'report.py',folder/'results.json'],check=True)
    html=folder/'Mycelium-SolanaBench.html'
    html.write_text(html.read_text().replace('Host time ',f'{site} · {len(legacy)} recovered workloads · Sum of fresh runner times '))
    print('Results:',folder)
    for a,m in result['summary'].items():print(a,m['accepted'])
def go(samples,mode,recover,site='Modal',local=None):
    require(samples in (10,100,1000,10000) and mode in ('replay','anza'),'Expected replay or anza and 10/100/1000/10000 samples.')
    require(not recover or (mode=='replay' and samples==10000 and site=='Modal'),'Only the original Modal replay can use --recover.')
    data=payload_for_run()
    require(sha(readzip(data,'out/build.json'))==BASE_BUILD,'Expected the original SolanaBench build.')
    runner=sha(isolated(readzip(data,'run.mjs')))
    root=HERE/'runs'/'resumable'
    root.mkdir(exist_ok=True,parents=True)
    lock=(root/'job.lock').open('a')
    try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:raise SystemExit('Another resumable benchmark is running here.')
    if mode=='anza':
        cache=root/'anza-build-v1.57.zip'
        if not cache.exists():atomic(cache,compile_anza.remote(data))
        data=cache.read_bytes()
    b=readzip(data,'out/build.json')
    buildid=sha(b);build=json.loads(b)
    require(len(build['ops'])==48 and build['lab']==(mode=='replay'),'Wrong profile')
    print("Benchmark Rust profile:",build["rustProfile"])
    folder=root/f'{site}-{mode}-{samples}-{buildid[:12]}-{runner[:12]}'
    folder.mkdir(exist_ok=True)
    atomic(folder/'build.json',b)
    print('Checkpoint directory',folder,flush=True)
    if recover:recover_legacy(Path(recover).expanduser(),folder,build,samples,runner)
    for i,op in enumerate(build['ops']):
        name=op['name']
        p=folder/(name+'.zip')
        if p.exists():
            validate(p.read_bytes(),i,op,samples,buildid,runner)
            print(f'[{i+1:02}/48] {name} · saved',flush=True)
            continue
        print(f'[{i+1:02}/48] {name} · starting',flush=True)
        blob=operation.remote(data,samples,i) if local is None else local(data,samples,i)
        r,raw=validate(blob,i,op,samples,buildid,runner)
        atomic(p,blob)
        print('Saved',name,'· mean CU ·',*[(a,r['operations'][0]['metrics'][a]['accepted']['mean']) for a in ARMS],flush=True)
    merge(folder,build,samples,buildid,runner,site)
    lock.close()
@app.local_entrypoint()
def main(samples:int=10000,mode:str='replay',recover:str=''):
    go(samples,mode,recover)
