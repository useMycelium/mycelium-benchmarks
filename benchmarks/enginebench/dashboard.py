"""Render the checked-in measurements without network dependencies."""
from pathlib import Path
import json
root=Path(__file__).resolve().parent
def data(name):return json.loads((root/'results'/(name+'.json')).read_text())
l,e=data('solanabench'),data('enginebench')
page=r"""<!doctype html>
<html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Mycelium — SolanaBench & EngineBench</title>
<style>
*{box-sizing:border-box}html{background:#0b0b0c;color:#f7f6f2;color-scheme:dark;font:16px/1.5 system-ui,-apple-system,sans-serif}
body{margin:auto;padding:28px clamp(18px,5vw,76px) 60px;max-width:1500px}h1{letter-spacing:-.047em;font-size:clamp(29px,4.2vw,60px);line-height:1.1;font-weight:580;margin:30px 0 12px}
b{color:#ff7632;font-weight:inherit}header,nav,.brand,.tools{display:flex;align-items:center;gap:14px;flex-wrap:wrap}header,.tools{justify-content:space-between}.brand{font-size:23px;font-weight:660;letter-spacing:-1px}
nav{gap:5px}button,select,input{border:1px solid #3d3d41;background:#19191b;color:#fff;font:inherit;border-radius:7px;padding:9px 15px;font-size:15px}
select{padding-right:40px;appearance:none;background:#19191b url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='15' height='9'%3E%3Cpath d='M1 1l6 6 6-6' fill='none' stroke='%23fff' stroke-width='1.6'/%3E%3C/svg%3E") no-repeat right 14px center}
button,select{cursor:pointer}button[aria-pressed=true]{background:#f0ede7;color:#111}button:hover{border-color:#fc793b}p,small{color:#bebec6}p{margin:0 0 24px}h2{font-size:22px;margin:16px 0;letter-spacing:-.7px}section{border-block:1px solid #373739;padding:18px 0;margin:20px 0 26px}
.row{display:grid;align-items:center;grid-template-columns:160px 1fr 100px 100px 110px 95px;gap:15px;font-size:20px;height:55px;font-variant-numeric:tabular-nums}
.row span:nth-child(n+3){text-align:right}.track{background:#252529;border-radius:3px}.bar{height:19px;border-radius:3px}.label{font-size:14px;color:#b7b7bf;height:30px}table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}td,th{padding:10px;text-align:right;border-bottom:1px solid #303034;white-space:nowrap}td:first-child,th:first-child{text-align:left}th{background:#151517;color:#d2d2dc;font-weight:500}small{font-size:14px}code{color:#ededed}mark{background:#433023;color:#ffae7d;padding:4px 8px;border-radius:4px}a{color:#ff955e}.scroll{overflow:auto}.pan{min-width:820px}.tools{margin-bottom:14px}.tools>*{max-width:100%}#headline{min-height:1.14em}.tag{font-size:12px;font-weight:500;color:#ff823f;letter-spacing:1px}footer{margin-top:32px}
@media(max-width:800px){.row{font-size:15px;grid-template-columns:112px 1fr 67px;gap:7px}.row span:nth-child(n+4){display:none}.label{font-size:12px}input{width:155px}}
#engines .scroll{height:452px}#size{width:260px}@media(max-width:800px){#method{min-height:6em!important}}
</style>
<header><div class=brand>Mycelium <span class=tag>BENCHMARKS / 2026.12</span></div>
<nav><button id=lang aria-pressed=true>SolanaBench</button><button id=host aria-pressed=false>EngineBench</button></nav></header>
<main id=programs>
<h1>Crust led on <b>47 of 48</b> workloads.</h1>
<p>192 compiled programs · 1,920,000 successful simulations · 2,688 expected rejections</p>
<section><div id=bars></div></section>
<p>Rootbit used the fewest CU on <code>residual</code> and had the smallest average binary. All four implementations matched the expected values for every valid input.</p>
<div class=tools><h2>Explore the 48 workloads</h2><nav><input id=q aria-label="Filter workloads" placeholder="Filter workloads"><select id=metric aria-label="Metric"><option value=mean>Mean CU</option><option value=p95>P95 CU</option><option value=max>Peak CU</option><option value=bytes>ELF bytes</option><option value=reject>Mean rejection CU</option></select></nav></div>
<div class=scroll><table><thead><tr><th>Workload</th><th>Crust</th><th>Rootbit</th><th>Rust / Anza</th><th>Rattlec</th></tr></thead><tbody id=operations></tbody></table></div>
<p><small>Highlights show the lowest value in each row before display rounding. Reference builds use Crust f9087a7, Rootbit 8092811, Rust Anza v1.57 and Rattlec 109dccc. LiteSVM 1.6.4, signature verification off. CU measures metered computation.</small></p></main>
<main id=engines hidden>
<h1>How quickly can we replay a change?</h1>
<p>Crust, Rootbit, Rattlec and Rust fee programs · Choose a run to compare the replay engines.</p>
<div class=tools><h2>Replay time in seconds</h2><select id=size aria-label="Environment and paired cases"></select></div>
<p id="method" style="min-height:3em" aria-live="polite"></p><section id=speed></section>
<div class=scroll><table class=pan><thead><tr><th>Engine</th><th>Round</th><th>Pairs</th><th>Replay s</th><th>Wall s</th><th>CPU s</th><th>Peak MiB</th><th>Pairs/s</th></tr></thead><tbody id=runs></tbody></table></div>
<p>Each pair simulates the same instruction on two builds. The speed test uses identical builds. A separate regression probe changes Crust rounding. All three engines detected the 334-cent payout moving from 1 to 2 cents. The reference also checks outputs, CU and expected rejection codes.</p>
<small>Timing includes VM initialization, transaction building, simulation, reading results and digest updates. Wall time also includes process startup. Results do not measure GitHub delivery latency. The 100K Modal run uses three rounds. The 1M Modal run and local results use one round each.</small>
</main>
<footer><small>Mycelium · Sampled execution only · <a href="https://github.com/useMycelium/mycelium-benchmarks">Benchmark repository ↗</a></small></footer>
<script>
const [l,e,small,large]=DATA;
const $=id=>document.getElementById(id)
const select=host=>{ $('programs').hidden=host;$('engines').hidden=!host; $('host').setAttribute('aria-pressed',host);$('lang').setAttribute('aria-pressed',!host) }
$('lang').onclick=()=>select(false);$('host').onclick=()=>select(true)
select(location.hash==='#enginebench')
const ids=['crust','root','rs','rt'],names=['Crust','Rootbit','Rust / Anza','Rattlec'],colors=['#ff722e','#f3cba6','#aab6c6','#7d8b9f']
const head=a=>'<div class="row label">'+a.map(x=>'<span>'+x+'</span>').join('')+'</div>'
const row=(label,value,max,i,rest)=>'<div class="row"><span>'+label+'</span><div class=track><div class=bar style="background:'+colors[i]+';width:'+(100*value/max)+'%"></div></div>'+rest.map(x=>'<span>'+x+'</span>').join('')+'</div>'
$('bars').innerHTML=head(['Language','Mean CU ↓','CU','P95','Avg. bytes','Wins'])+ids.map((k,i)=>{const m=l.summary[k];return row(names[i],m.accepted.mean,70,i,[m.accepted.mean.toFixed(2),m.accepted.p95,m.elfBytes.mean.toFixed(1),m.wins])}).join('')
function update(){const key=$('metric').value
$('operations').innerHTML=l.operations.filter(r=>(r.name+' '+r.group).toLowerCase().includes($('q').value.toLowerCase())).map(r=>{
const v=ids.map(k=>{const m=r.metrics[k];return key==='bytes'?m.bytes:key==='reject'?m.rejected.mean:m.accepted[key]})
return '<tr><td>'+r.name+'</td>'+v.map(n=>'<td>'+(n===Math.min(...v)?'<mark>'+num(n)+'</mark>':num(n))+'</td>').join('')+'</tr>'}).join('')||'<tr><td colspan=5>No matching workload</td></tr>'}
const num=x=>x.toLocaleString('en-US',{maximumFractionDigits:3})
$('metric').onchange=update;$('q').oninput=update;update()
const labels={js:'JS / full build',template:'JS / template',rust:'Rust / native'}
const sizes=[...new Set(e.rounds.map(r=>r.pairs))]
$('size').innerHTML=sizes.map(n=>'<option value="'+n+'">'+num(n)+' pairs · Local</option>').join('')
$('size').insertAdjacentHTML('afterbegin','<option value="million">1,000,000 pairs · Modal</option><option value="modal">100,000 pairs · Modal</option>')
$('size').value='million'
function speed(){
const m=({modal:small,million:large})[$('size').value]
const cloud=!!m
document.querySelector('#engines .scroll').scrollTop=0
const rs=cloud?m.summaries.map(r=>({engine:r.engine,replay_s:r.median_s,wall_s:r.median_wall_s,peak_rss_mib:r.max_rss_mib,pairs_per_s:r.pairs/r.median_s})):e.rounds.filter(r=>r.pairs===Number($('size').value))
$('method').textContent=m===large?'Modal CPU · One run per engine, 25 batches each. Native Rust replayed 14.95× as fast as full JS.':cloud?'Modal CPU · Median time across three rounds and maximum peak RSS. Native Rust replayed 14.67× as fast as full JS.':'Local Linux · One observation per engine at this size. Each row shows a single run.'
$('speed').innerHTML=head(['Engine','Replay time ↓','Seconds','Wall s','Peak MiB','Pairs/s'])+rs.map((r,i)=>row(labels[r.engine],r.replay_s,Math.max(...rs.map(x=>x.replay_s)),2-i,[r.replay_s.toFixed(2),r.wall_s.toFixed(2),r.peak_rss_mib.toFixed(1),num(Math.round(r.pairs_per_s))])).join('')
$('runs').innerHTML=(cloud?m.rounds:e.rounds.filter(r=>r.pairs===Number($('size').value))).map(r=>'<tr>'+[labels[r.engine],r.round,num(r.pairs),r.replay_s.toFixed(2),r.wall_s.toFixed(2),r.cpu_s.toFixed(2),r.peak_rss_mib.toFixed(1),num(Math.round(r.pairs_per_s))].map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')}
$('size').onchange=speed;speed()
</script></html>"""
(root/'Mycelium-Benchmarks.html').write_text(page.replace('=DATA;', '='+json.dumps([l,e,data('modal-100k'),data('modal-1m')],separators=(',',':')).replace('<','\\u003c')+';'),encoding='utf8')
