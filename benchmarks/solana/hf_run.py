"""Stage the fixed SolanaBench input set for a fresh worker."""
import argparse, base64, gzip, hashlib, json, os, re, shutil, subprocess, tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
os.chdir(HERE)
def require(ok,msg):
    if not ok:raise SystemExit(msg)
def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def stage(d):
    manifest=json.loads(Path('out/build.json').read_text())
    paths=['package.json','package-lock.json','run.mjs','out/build.json']
    require(len(manifest['ops'])==48,'Expected 48 operations')
    for op in manifest['ops']:
        name=op['name']
        require(re.fullmatch('[a-z0-9_]+',name),'Bad operation name')
        for lang in ('root','rt','rs'):
            a=op['builds'][lang]
            for filename,k in [(lang+'.so','sha256'),('calc.'+lang,'source')]:
                src='out/'+name+'/'+filename
                require(digest(src)==a[k],'Changed benchmark input '+src)
                paths.append(src)
    require(len(set(paths))==292,'Duplicate benchmark files')
    for src in paths:
        require((HERE/src).resolve()==HERE/src,'Unexpected symlink '+src)
        (d/src).parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(src,d/src)
    print('Input verified. 144 benchmark programs, generated sources, build metadata, npm manifest and lock, and runner.')
    print('Input profile before backend selection:',manifest['rustProfile'])
