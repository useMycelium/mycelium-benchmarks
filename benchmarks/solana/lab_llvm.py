"""Experimental Linux-only baseline for bounded leaf functions. No Solana SDK.
LLVM emits raw BPF instructions. Restrict to one section without relocations and
package that section unchanged in a single executable sBPF v3 segment.
"""
import ctypes as C,os,struct,re,subprocess as sp
from pathlib import Path
def emit(ir):
    lib=Path(sp.check_output(['rustc','--print','sysroot'],text=True).strip())/'lib'
    llvm=C.CDLL(str(next(lib.glob('libLLVM.so.19*'))))
    ptr=C.c_void_p;string=C.c_char_p;i=C.c_int
    def call(n,r,*a):
        f=getattr(llvm,'LLVM'+n)
        f.argtypes=[arg[0] for arg in a];f.restype=r
        return f(*(arg[1] for arg in a))
    for s in ['TargetInfo','Target','TargetMC','AsmPrinter']:
        call('InitializeBPF'+s,None)
    ctx=call('ContextCreate',ptr)
    err=string();mod=ptr();target=ptr();obj=ptr()
    def check(rc):
        if rc:raise ValueError(err.value)
    buf=call('CreateMemoryBufferWithMemoryRangeCopy',ptr,(string,ir),(C.c_size_t,len(ir)),(string,b'calc'))
    check(call('ParseIRInContext',i,(ptr,ctx),(ptr,buf),(ptr,C.byref(mod)),(ptr,C.byref(err))))
    triple=b'bpfel-unknown-none'
    check(call('GetTargetFromTriple',i,(string,triple),(ptr,C.byref(target)),(ptr,C.byref(err))))
    machine=call('CreateTargetMachine',ptr,(ptr,target),(string,triple),(string,b'generic'),(string,b''),(i,3),(i,1),(i,0))
    call('SetTarget',None,(ptr,mod),(string,triple))
    layout=call('CreateTargetDataLayout',ptr,(ptr,machine))
    call('SetModuleDataLayout',None,(ptr,mod),(ptr,layout))
    check(call('TargetMachineEmitToMemoryBuffer',i,(ptr,machine),(ptr,mod),(i,1),(ptr,C.byref(err)),(ptr,C.byref(obj))))
    raw=C.string_at(call('GetBufferStart',ptr,(ptr,obj)),call('GetBufferSize',C.c_size_t,(ptr,obj)))
    for key,val in [('MemoryBuffer',obj),('TargetMachine',machine),('TargetData',layout),('Module',mod)]:
        call('Dispose'+key,None,(ptr,val))
    call('ContextDispose',None,(ptr,ctx))
    return raw
def build(p):
    ll=p.with_suffix('.ll')
    sp.run(['rustc','--edition=2021','--emit=llvm-ir','--crate-type=lib','-Cpanic=abort','-Copt-level=3','-Cno-vectorize-loops','-Cno-vectorize-slp',p,'-o',ll],check=True)
    ir=re.sub(r'"target-(?:cpu|features)"="[^"]*"','',ll.read_text())
    raw=emit(ir.encode())
    h=struct.unpack_from('<16sHHIQQQIHHHHHH',raw)
    if h[2]!=247:raise ValueError('Expected eBPF object')
    sections=[struct.unpack_from('<IIQQQQIIQQ',raw,h[6]+n*h[11]) for n in range(h[12])]
    code=[]
    for s in sections:
        if s[1] in (4,9) and s[5]:raise ValueError('Cannot link relocations')
        if s[2]&4 and s[5]:code.append(raw[s[4]:s[4]+s[5]])
    if len(code)!=1 or len(code[0])%8:raise ValueError('Expected a single entrypoint')
    b=code[0];addr=1<<32
    return struct.pack('<16sHHIQQQIHHHHHH',b'\x7fELF\2\1\1',3,247,1,addr,64,0,3,64,56,1,0,0,0)+struct.pack('<IIQQQQQQ',1,1,120,addr,addr,len(b),len(b),8)+b
