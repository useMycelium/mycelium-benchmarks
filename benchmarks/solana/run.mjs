import { LiteSVM, FailedTransactionMetadata } from 'litesvm';
import {createTransactionMessage,setTransactionMessageFeePayer,setTransactionMessageLifetimeUsingBlockhash,
 appendTransactionMessageInstructions,compileTransaction,AccountRole,getAddressCodec,lamports,pipe} from '@solana/kit';
import {readFileSync,writeFileSync,existsSync,openSync,writeSync,closeSync,rmSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {gzipSync} from 'node:zlib';
import assert from 'node:assert/strict';
import {performance} from 'node:perf_hooks';
const oracle = {
 sum:(x,y)=>x+y, multiply:(x,y)=>x*y, divide:(x,y)=>x/y, remainder:(x,y)=>x%y,
 distance:(x,y)=>x>=y?x-y:y-x,ceil_div:(x,y)=>1n+(x-1n)/y,
 and_mask:(x,y)=>x&y,or_mask:(x,y)=>x|y,toggle:(x,y)=>x^y,select_bits:(x,y,z)=>(x&z)|(y&~z),
 update_mask:(x,y,z,v)=>(v&~y)|(x&y),low12:x=>x%4096n,
 minimum:(x,y)=>x<=y?x:y,maximum:(x,y)=>x>=y?x:y,
 cap_sum:(x,y,z)=>z<x+y?z:x+y,floor_sub:(x,y,z,v)=>x>=v?0n:v-x,
 above_limit:(x,y,z)=>BigInt(z<x+y),equal:(x,y)=>BigInt(x===y),
 amm_out:(x,y,z)=>x*y/(x+z),fee_floor:(x,y)=>x*y/10000n,fee_ceil:(x,y)=>1n+(x*y-1n)/10000n,
 after_fee:(x,y)=>x-x*y/10000n,impact_bps:(x,y)=>10000n*x/(y+x),gross_up:(x,y)=>1n+(x*10000n-1n)/y,
 share_floor:(x,y,z)=>x*y/z,share_ceil:(x,y,z)=>1n+(x*y-1n)/z,vesting:(x,y,z)=>y<z?x*y/z:x,
 residual:(x,y)=>x%y,credit:(x,y,z,v)=>x+v,interest:(x,y,z,v)=>v*(10000n+y)/10000n,
 mean3:(x,y,z)=>(x+y+z)/3n, weighted_mean:(x,y,z,v)=>(x*y+v*z)/(y+z),
 norm2:(x,y,z)=>x**2n+y**2n+z**2n,moving_average:(x,y,z,v)=>(x+3n*v)/4n,
 midpoint:(x,y)=>(x+y)/2n,squared_difference:(x,y)=>(x-y)**2n,
 utilization:(x,y,z)=>10000n*x/(z+y),healthy:(x,y,z)=>BigInt(10000n*z<=x*y),
 shortfall:(x,y,z,v)=>v>=x+y?0n:x+y-v,haircut:(x,y)=>x*(10000n-y)/10000n,
 coverage_bps:(x,y,z,v)=>10000n*v/x,escrow:(x,y,z,v)=>v<x?0n:x,
 priority_fee:(x,y)=>1n+(x*y-1n)/1000000n,cu_headroom:(x,y)=>x>=y?0n:y-x,
 fits_budget:(x,y,z)=>BigInt(z>=x+y),epoch_index:(x,y,z,v)=>v/y,slot_in_epoch:(x,y,z,v)=>v%y,
 padded_bytes:x=>((x-1n)/8n+1n)*8n
};
const n=Number(process.argv[2]??1000);
assert(Number.isSafeInteger(n)&&n>=10&&n<=10000,'samples per workload must be 10–10000');
const sha=b=>createHash('sha256').update(b).digest('hex');
const build=JSON.parse(readFileSync('out/build.json'));
assert.deepEqual(Object.keys(oracle),build.ops.map(o=>o.name));
const arms=['root','rt','rs'];
const seed=20261221;

const vectors=[[1,1,1,0],[10000,10000,10000,10000],[333,30,1,1],[334,30,1,0],[1000,30,1,0],
 [1,10000,10000,1],[10000,1,1,9999],[4095,4096,4097,0],[9999,9999,1,10000],[1,2,3,4]];
while(vectors.length<n){
 const r=createHash('sha256').update(seed+'/'+vectors.length).digest();
 vectors.push([1+r.readUInt32LE(0)%10000,1+r.readUInt32LE(4)%10000,1+r.readUInt32LE(8)%10000,r.readUInt32LE(12)%10001]);
}
const bad=[[0,1,1,0],[1,0,1,0],[1,1,0,0],[10001,1,1,0],[1,10001,1,0],[1,1,10001,0],[1,1,1,10001],[2n**64n-1n,1,1,0]];
const addr=i=>getAddressCodec().decode(new Uint8Array(32).fill(i));
const payer=addr(81),state=addr(42),program=addr(92);
function reset(vm,owner=program,len=8) {
 vm.setAccount({address:state,programAddress:owner,data:new Uint8Array(len).fill(255),executable:false,lamports:lamports(2000000n),space:BigInt(len)});
}
function machine(bytes){
 const vm=new LiteSVM().withSigverify(false).withTransactionHistory(0n);
 vm.airdrop(payer,lamports(2000000000n));vm.addProgram(program,bytes);reset(vm);
 return vm;
}
function tx(vm,input,kind='valid'){
 const b=Buffer.alloc(32);input.forEach((x,i)=>b.writeBigUInt64LE(BigInt(x),i*8));
 const role=kind==='unsigned'?AccountRole.WRITABLE:kind==='readonly'?AccountRole.READONLY_SIGNER:AccountRole.WRITABLE_SIGNER;
 const ix={programAddress:program,accounts:kind==='missing'?[]:[{address:state,role}],data:kind==='short'?b.subarray(0,24):b};
 return pipe(createTransactionMessage({version:'legacy'}),m=>setTransactionMessageFeePayer(payer,m),
 m=>setTransactionMessageLifetimeUsingBlockhash({blockhash:vm.latestBlockhash(),lastValidBlockHeight:100n},m),
 m=>appendTransactionMessageInstructions([ix],m),compileTransaction);
}
function stats(ns){
 ns=ns.slice().sort((a,b)=>a-b);
 const rank=p=>ns[Math.ceil(ns.length*p)-1];
 return {n:ns.length,mean:+(ns.reduce((a,b)=>a+b,0)/ns.length).toFixed(4),p50:rank(.5),p95:rank(.95),max:ns.at(-1)};
}
function rejected(r){
 assert(r instanceof FailedTransactionMetadata,'expected rejection');
 const logs=r.meta().logs();
 assert(logs.some(x=>x.includes('Program '+program+' failed: custom program error:')),'expected explicit program rejection, saw '+logs.join(' '));
 return Number(r.meta().computeUnitsConsumed());
}
const read=p=>readFileSync(p);
const begin=performance.now();
const result={seed,count:n,node:process.version,litesvm:JSON.parse(read('node_modules/litesvm/package.json')).version,
 build:sha(read('out/build.json')),profile:build.rustProfile,lab:build.lab,vectorHash:sha(JSON.stringify(vectors)),runnerHash:sha(read('run.mjs')),operations:[],summary:{}};
const totals=arms.map(()=>({ok:[],bad:[],size:[],micros:[]}));
rmSync('results.json',{force:true});
const csv=openSync('observations.csv','w');
writeSync(csv,'workload,case,x,y,z,v,expected,rootbit_cu,rattlec_cu,rust_cu\n');
for(const {name,group,builds} of build.ops){
 const row={name,group,metrics:{}};
 const vms=arms.map((a,i)=>{
   const bytes=read('out/'+name+'/'+a+'.so');
   assert.equal(sha(bytes),builds[a].sha256);
   assert.equal(sha(read('out/'+name+'/calc.'+a)),builds[a].source);
   assert.equal(bytes.length,builds[a].bytes);
   totals[i].size.push(bytes.length);
   return machine(bytes);
 });
 const ok=[[],[],[]],fail=[[],[],[]];
 let idx=0;
 for(const vm of vms) vm.simulateTransaction(tx(vm,vectors[0]));
 for(const vector of vectors){
   const expected=oracle[name](...vector.map(BigInt));
   const cu=[];
   for(let j=0;j<3;j++){
     const i=(j+idx)%3,vm=vms[i],transaction=tx(vm,vector);
     const start=performance.now();
     const r=vm.simulateTransaction(transaction);
     totals[i].micros.push(Math.round((performance.now()-start)*1000));
     if(r instanceof FailedTransactionMetadata)throw Error(name+'/'+arms[i]+' '+vector+': '+r.toString());
     const post=r.postAccounts().find(a=>a.address===state);
     assert(post&&post.data.length===8&&post.programAddress===program&&post.lamports===2000000n&&!post.executable);
     assert.equal(Buffer.from(post.data).readBigUInt64LE(),expected,name+'/'+arms[i]+' '+vector);
     cu[i]=Number(r.meta().computeUnitsConsumed());ok[i].push(cu[i]);
   }
   writeSync(csv,[name,idx++,...vector,expected,...cu].join(',')+'\n');
 }
 for (const [kind,vector] of [...bad.map(v=>['domain',v]),...['short','missing','readonly','unsigned','wrongOwner','length'].map(k=>[k,vectors[0]])]){
    const cu=vms.map((vm,i)=>{
     if(kind==='wrongOwner')reset(vm,addr(93));
     if(kind==='length')reset(vm,program,16);
     const cost=rejected(vm.simulateTransaction(tx(vm,vector,kind)));
     if(kind==='wrongOwner'||kind==='length')reset(vm);
     fail[i].push(cost);
     return cost;
    });
    writeSync(csv,[name,kind,...vector,'reject',...cu].join(',')+'\n');
 }
 for (const [i,a] of arms.entries()){
    row.metrics[a]={accepted:stats(ok[i]),rejected:stats(fail[i]),bytes:builds[a].bytes};
    totals[i].ok.push(...ok[i]);totals[i].bad.push(...fail[i]);
 }
 result.operations.push(row);
 if(idx===n)console.log(name,...ok.map(a=>stats(a).mean));
}
closeSync(csv);
result.csvSha256=sha(read('observations.csv'));
for (const [i,a] of arms.entries())result.summary[a]={accepted:stats(totals[i].ok),rejected:stats(totals[i].bad),elfBytes:stats(totals[i].size),hostUs:stats(totals[i].micros)};
result.wallSeconds=+((performance.now()-begin)/1000).toFixed(2);
writeFileSync('results.json',JSON.stringify(result,null,2)+'\n');
console.log(JSON.stringify(result.summary),'seconds',result.wallSeconds);
if(process.env.MYC_EXPORT==='yes'){
 const chunks=gzipSync(JSON.stringify(result)).toString('base64').match(/.{1,350}/g);
 chunks.forEach((s,i)=>console.log('MYC_DATA '+i+' '+chunks.length+' '+s));
}
