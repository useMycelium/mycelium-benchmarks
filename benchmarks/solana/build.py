"""Generate matched, single-operation sBPF programs. Run from benchmarks/solana."""
from pathlib import Path
import hashlib,json,sys,subprocess as sp,os
from urllib.request import urlopen

ROOTBIT='8092811ec5bd1f22700fc9d43f4455c65f3aeee0'
RATTLE='109dccc01e11351735b1d96b33fba8f4c6960118'
ZIP_SHA='51c6d66ffa21fd761f13efe1af85a4a09c294510d9705498b17cd966c64dc93e'
# All intermediates fit u64 for the declared domain. A tuple is (condition, then, else).
OPS={
'Arithmetic':{'sum':'x+y','multiply':'x*y','divide':'x/y','remainder':'x%y',
 'distance':('x>y','x-y','y-x'),'ceil_div':'(x+y-1)/y'},
'Bits':{'and_mask':'x&y','or_mask':'x|y','toggle':'x^y','select_bits':'(x&z)|(y&(65535^z))',
 'update_mask':'v^((v^x)&y)','low12':'x&4095'},
'Ordering':{'minimum':('x<y','x','y'),'maximum':('x>y','x','y'),
 'cap_sum':('x+y<z','x+y','z'),'floor_sub':('v>x','v-x','0'),
 'above_limit':('x+y>z','1','0'),'equal':('x==y','1','0')},
'Trading':{'amm_out':'x*y/(z+x)','fee_floor':'x*y/10000','fee_ceil':'(x*y+9999)/10000',
 'after_fee':'x-x*y/10000','impact_bps':'x*10000/(x+y)','gross_up':'(x*10000+y-1)/y'},
'Allocation':{'share_floor':'x*y/z','share_ceil':'(x*y+z-1)/z',
 'vesting':('y>=z','x','x*y/z'),'residual':'x-(x/y)*y','credit':'v+x','interest':'v+v*y/10000'},
'Statistics':{'mean3':'(x+y+z)/3','weighted_mean':'(x*y+v*z)/(y+z)','norm2':'x*x+y*y+z*z',
 'moving_average':'(v*3+x)/4','midpoint':'(x+y)/2','squared_difference':'x*x+y*y-2*x*y'},
'Risk':{'utilization':'x*10000/(y+z)','healthy':('x*y>=z*10000','1','0'),
 'shortfall':('x+y>v','x+y-v','0'),'haircut':'x*(10000-y)/10000',
 'coverage_bps':'v*10000/x','escrow':('v>=x','x','0')},
'Runtime math':{'priority_fee':'(x*y+999999)/1000000','cu_headroom':('y>x','y-x','0'),
 'fits_budget':('x+y<=z','1','0'),'epoch_index':'v/y','slot_in_epoch':'v%y',
 'padded_bytes':'((x+7)/8)*8'}}
def sha(b):return hashlib.sha256(b).hexdigest()
def rootbit():
    p=Path('cache/compiler.zip')
    if not p.exists():
        data=urlopen(f'https://raw.githubusercontent.com/SrMessiSOL/rootbit/{ROOTBIT}/docs/compiler.zip',timeout=40).read()
        if sha(data)!=ZIP_SHA:raise ValueError('Rootbit compiler download mismatch')
        p.parent.mkdir(exist_ok=True)
        p.write_bytes(data)
    if sha(p.read_bytes())!=ZIP_SHA:raise ValueError('Rootbit archive mismatch')
    sys.path.insert(0,str(p.resolve()))
    from rb import ir,compiler
    return lambda s:compiler.compile_program(ir.encode(s))[0]
def rattle_runner():
    if os.getenv('MYC_RATTLE'):return os.environ['MYC_RATTLE']
    d=Path('cache/rattlec').resolve()
    if not d.exists():
        d.mkdir(parents=True)
        sp.run(['git','init','-q'],cwd=d,check=True)
        sp.run(['git','fetch','--depth=1','https://github.com/RattleSolana/rattlec.git',RATTLE],cwd=d,check=True)
        sp.run(['git','checkout','--detach','FETCH_HEAD'],cwd=d,check=True)
    if sp.check_output(['git','rev-parse','HEAD'],cwd=d,text=True).strip()!=RATTLE:raise ValueError('Wrong rattlec revision')
    h=hashlib.sha256()
    for src in sorted((d/'compiler/src').glob('*.rs')):
        h.update(src.name.encode()+b'\0'+hashlib.sha256(src.read_bytes()).digest())
    if h.hexdigest()!='f0b3b8efd9d0614cda23ac5d6ee62c4b15618734587a28be001d9571adfb6283':raise ValueError('Unexpected rattlec compiler tree')
    if sp.check_output(['git','status','--porcelain'],cwd=d).strip():raise ValueError('Dirty rattlec cache')
    lib=Path('cache/librattlec.rlib').resolve()
    sp.run(['rustc','-O','--edition=2021','--crate-name=rattlec','--crate-type=rlib','compiler/src/lib.rs','-o',lib],env=dict(os.environ,CARGO_PKG_VERSION='0.4.0'),cwd=d,check=True)
    sp.run(['rustc','-O','--edition=2021','compile_rt.rs','--extern',f'rattlec={lib}','-o','cache/myc-rattle'],check=True)
    return 'cache/myc-rattle'
def programs(expr):
    rb='program calc\ninput x:u64 y:u64 z:u64 v:u64\naccount state signer mut owned result:u64\n'
    # Solana aligned input layout. One 8-byte account, 32 bytes of instruction data.
    rt='#![dialect(Rust)]\nuse sol::*;\n#[entrypoint]\nfn entrypoint(p: u64) -> u64 {\n'
    rs='''#![no_std]
#[cfg(target_os="solana")]
#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {loop {}}
#[no_mangle]
pub unsafe extern "C" fn entrypoint(p: *mut u8) -> u64 {
'''
    def load(off,t,lang):
        if lang=='rt':return f'load_{t}(p + {off})'
        return f'*p.add({off}).cast::<{t}>()'
    for lang in ['rt','rs']:
        s=''
        for off,t,want in [(0,'u64',1),(9,'u8',1),(10,'u8',1),(88,'u64',8),(10352,'u64',32)]+[(48+k,'u64',10392+k) for k in range(0,32,8)]:
            other=load(want,t,lang) if off in (48,56,64,72) else str(want)
            s+=f'    if {load(off,t,lang)} != {other} {{ return 1; }}\n'
        for i,label in enumerate('xyzv'):s+=f'    let {label} = {load(10360+i*8,"u64",lang)};\n'
        for name in 'xyzv':
            if name!='v':s+=f'    if {name} == 0 {{ return 2; }}\n'
            s+=f'    if {name} > 10000 {{ return 2; }}\n'
        if lang=='rt':rt+=s
        else:rs+=s
    for name in 'xyzv':
        if name!='v':rb+=f'require {name} > 0\n'
        rb+=f'require {name} <= 10000\n'
    def emit(prefix,fn,suffix):
        if isinstance(expr,str):return prefix+fn(expr)+suffix
        a,b,c=expr
        return prefix+'if '+a+' { '+fn(b)+' } else { '+fn(c)+' }'+suffix
    if isinstance(expr,str):rb+=f'state.result = {expr}\n'
    else:
        a,b,c=expr
        rb+=f'if {a}\nstate.result = {b}\nelse\nstate.result = {c}\nend\n'
    rt+=emit('    ',lambda e:'store_u64(p + 96, '+e+');','\n    0\n}\n')
    rs+=emit('    ',lambda e:'*p.add(96).cast::<u64>() = '+e+';','\n    0\n}\n')
    return {'root':rb+'accept\n','rt':rt,'rs':rs}
def cargo_build(src):
    # Build the same Rust source via the installed official Solana toolchain.
    crate=Path('out/rust-crate')
    crate.mkdir(exist_ok=True)
    (crate/'Cargo.toml').write_text('[package]\nname="calc"\nversion="0.1.0"\nedition="2021"\n[lib]\ncrate-type=["cdylib"]\npath="lib.rs"\n[profile.release]\nopt-level=3\nlto=true\ncodegen-units=1\npanic="abort"\n')
    (crate/'lib.rs').write_bytes(src.read_bytes())
    sp.run(['cargo','build-sbf','--sbf-out-dir','artifacts'],cwd=crate,check=True)
    return (crate/'artifacts/calc.so').read_bytes()
def main():
    if sys.argv[1:] not in ([],['--lab']):raise SystemExit('usage: python3 build.py [--lab]')
    lab='--lab' in sys.argv
    build=cargo_build
    if lab:from lab_llvm import build
    root=rootbit()
    runner=rattle_runner()
    def rt(src):
        out=sp.check_output([runner,'build'],input=src.encode()).decode().split()
        if out[:3]!=['MYC1',RATTLE,'build']:raise ValueError('Unexpected rattlec runner')
        return bytes.fromhex(out[3])
    out=Path('out');out.mkdir(exist_ok=True)
    (out/'build.json').unlink(missing_ok=True)
    report={'rootbit':ROOTBIT,'rattlec':RATTLE,'runnerSha256':sha(Path(runner).read_bytes()),
        'rustc':sp.check_output(['rustc','--version'],text=True).strip(),
        'rustProfile':'experimental LLVM BPF + sBPF v3' if lab else sp.check_output(['cargo','build-sbf','--version'],text=True).strip(),'lab':lab,'ops':[]}
    for group,ops in OPS.items():
        for name,expr in ops.items():
            print(name,flush=True)
            d=out/name;d.mkdir(exist_ok=True)
            row={'group':group,'name':name,'builds':{}}
            for k,src in programs(expr).items():
                p=d/('calc.'+k);p.write_text(src)
                blob=root(src) if k=='root' else rt(src) if k=='rt' else build(p)
                if not blob.startswith(b'\x7fELF'):raise ValueError(name+' invalid ELF')
                (d/(k+'.so')).write_bytes(blob)
                row['builds'][k]={'bytes':len(blob),'sha256':sha(blob),'source':sha(p.read_bytes())}
            report['ops'].append(row)
    (out/'build.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
