// node Screen.cjs DIRECTORY
const fs=require('node:fs'), path=require('node:path'), assert=require('node:assert/strict')
const root=process.argv[2]
if(!root)throw Error('Usage: node Screen.cjs DIRECTORY')
const read=file=>fs.readFileSync(path.join(root,file),'utf8').trim()
function csv(name){
 const [head,...lines]=read(name+'.csv').split(/\r?\n/),keys=head.split(',')
 return lines.map(line=>{
  const v=line.split(',')
  assert.equal(v.length,keys.length)
  return Object.fromEntries(keys.map((k,i)=>{
   if(['path','model'].includes(k))return [k,v[i]]
   assert(v[i]!==''&&Number.isFinite(+v[i]),'Invalid '+k)
   return [k,+v[i]]
  }))
 })
}
const runs=csv('summary'),frames=csv('frames')
const names=['TRACE-Auto','EXAMM6','EXAMM7'], strokes=['straight','tilt','arc']
assert.equal(runs.length,9)
assert.equal(frames.length,9*220)
const data=strokes.map((s,j)=>names.map((model,k)=>{
 const r=runs.find(v=>v.model===model&&v.path===s)
 assert(r&&r.repeat===1&&r.order===(k-j+3)%3&&r.slats===[12,7,17][j],'Unexpected trial '+s+' '+model)
 assert(r.grains===1850398&&r.frames===220&&r.dig_pairs>0&&r.end_pairs>0)
 const a=frames.filter(v=>v.model===model&&v.path===s)
 assert.equal(a.length,r.frames)
 assert(a.every((v,i)=>v.frame===i+1&&v.repeat===1&&v.slats===r.slats&&v.order===r.order&&v.gpu_ms>0&&v.above75>=0&&v.above75<=r.grains))
 const ms=a.map(v=>v.gpu_ms).sort((x,y)=>x-y)
 assert(Math.abs(ms.reduce((x,y)=>x+y)/220-r.mean_gpu_ms)<1e-7)
 assert(Math.abs(ms[208]-r.p95_gpu_ms)<1e-7)
 assert.equal(a.at(-1).above75,r.end_above75)
 for(const key of ['evaluations','retained','overflow'])assert.equal(a.reduce((total,v)=>total+v[key],0),r[key])
 return {...r,series:a.map(v=>[v.gpu_ms,v.mean_y_mm,v.above75])}
}))
const gpu=read('device.txt').split(/\r?\n/)[0].replace(/[<>&]/g,'')
const html=`<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1">
<title>Sift · GPU screen</title>
<style>
*{box-sizing:border-box}body{margin:auto;background:#eef3f5;color:#123044;max-width:1100px;padding:22px;font:15px/1.55 system-ui;font-variant-numeric:tabular-nums}
header,section{padding:23px;background:white;border-radius:16px;margin-bottom:16px}
header{background:#122f40;color:white}small{color:#83e4cc;letter-spacing:.15em;font-weight:bold}
h1,h2,p{margin:4px 0}h1{font-size:clamp(24px,4vw,42px);letter-spacing:-.04em}h2{font-size:20px}p{color:#526875}header p{color:#c1dae2}
.row{display:flex;gap:12px;justify-content:space-between;align-items:center;flex-wrap:wrap}
button,select{font:inherit;border:1px solid #bdcbd3;background:white;color:inherit;border-radius:8px;padding:7px 12px;cursor:pointer}button[aria-pressed=true]{background:#133846;color:white}
table{width:100%;border-collapse:collapse;text-align:right;white-space:nowrap;font-size:14px}td,th{padding:10px 8px;border-bottom:1px solid #d9e4e7}td:first-child,th:first-child{text-align:left;font-weight:650}
.scroll{overflow:auto;margin:8px 0}svg{display:block;width:100%}input{width:100%;accent-color:#157d75}
#values{font-weight:600;margin-top:8px}#delta{font-size:18px;font-weight:650;color:#17394c;margin-top:14px}
@media(max-width:650px){body{padding:8px}section,header{padding:13px}button{padding:6px}}
</style>
<header><small>SIFT &nbsp; / &nbsp; NATIVE GPU SCREEN</small>
<h1>Three solvers, three scoop strokes</h1>
<p>1,850,398 grains · 220 frames per run · ${gpu}</p></header>
<section><h2>Across all strokes</h2><div id=overview class=scroll></div>
<p>Each stroke has equal weight. The 30% target uses the local TRACE solver’s mean frame time.</p>
<p id=delta></p></section>
<section><div class=row><div id=tabs><button>Straight</button> <button>Tilt</button> <button>Arc</button></div>
<select id=metric aria-label="Frame measurement"><option>GPU time · ms</option><option>Mean height · mm</option><option>Grains above 75 mm</option></select></div>
<p id=detail></p><svg id=chart role=img aria-label="Selected measurement by frame"></svg>
<input id=f type=range min=1 max=220 value=110 aria-label="Inspect frame">
<div id=values class=row></div>
<div class=scroll id=table></div>
<p>Overlap is the 99th percentile among overlapping pairs at the dig and final snapshots. The lift and end columns count all grains above 75 mm. These diagnostics have no physical reference measurements.</p></section>
<p>One run per solver and stroke, with the order rotated. These results cannot establish repeatability. GPU time covers native solver work. TRACE is the compact local DLL. The published Sand benchmark is separate.</p>
<script>
const data=${JSON.stringify(data)},$=id=>document.getElementById(id),labels=['Local TRACE','EXAMM – 6','EXAMM – 7'],colors=['#5147a5','#b35013','#007565']
function table(head,rows){return '<table><tr>'+head.map(x=>'<th>'+x+'</th>').join('')+'</tr>'+rows.map((r,i)=>'<tr style="color:'+colors[i]+'">'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</table>'}
const means=labels.map((_,i)=>data.reduce((a,d)=>a+d[i].mean_gpu_ms,0)/3),target=.7*means[0],fmt=x=>x.toFixed(2)
$('overview').innerHTML=table(['Solver','Straight · ms','Tilt · ms','Arc · ms','Mean · ms','Overflows'],labels.map((l,i)=>[l,...data.map(d=>fmt(d[i].mean_gpu_ms)),fmt(means[i]),data.reduce((s,d)=>s+d[i].overflow,0)]))
$('delta').textContent='EXAMM – 7 used '+Math.abs(100*(means[2]/means[0]-1)).toFixed(1)+'% '+(means[2]>means[0]?'more':'less')+' GPU time than local TRACE. The target is '+fmt(target)+' ms per frame.'
let s=0,dx
function inspect(){
 const i=+$('f').value-1,m=$('metric').selectedIndex
 $('marker').setAttribute('d','M'+dx(i)+' 12V220')
 $('values').innerHTML='Frame '+(i+1)+labels.map((l,k)=>'<span style="color:'+colors[k]+'">'+l+' · '+data[s][k].series[i][m].toFixed(m===2?0:2)+'</span>').join('')
}
function draw(){
 const d=data[s],m=$('metric').selectedIndex,w=Math.max(345,$('chart').clientWidth),v=d.flatMap(r=>r.series.map(a=>a[m])),lo=m===1?Math.min(...v):0,hi=Math.max(...v)
 dx=i=>60+i*(w-78)/219
 for(const [i,b] of [...$('tabs').children].entries())b.setAttribute('aria-pressed',i===s)
 $('detail').textContent=d[0].slats+' slats · Run order '+[...d].sort((x,y)=>x.order-y.order).map(r=>labels[d.indexOf(r)]).join(' → ')
 let a=''
 for(let i=0;i<=4;i++){
 const y=220-i*51
 a+='<path stroke="#dae2e5" d="M60 '+y+'H'+(w-18)+'"/><text x="52" y="'+(y+4)+'" text-anchor="end">'+(lo+(hi-lo)*i/4).toFixed(m===2?0:2)+'</text>'
 }
 for(const n of [1,55,110,165,220])a+='<text x="'+dx(n-1)+'" y="243" text-anchor="middle">'+n+'</text>'
 d.forEach((r,i)=>a+='<polyline fill="none" stroke="'+colors[i]+'" stroke-width="2" points="'+r.series.map((t,k)=>dx(k)+','+(220-204*(t[m]-lo)/(hi-lo||1))).join(' ')+'"/>')
 $('chart').setAttribute('viewBox','0 0 '+w+' 252')
 $('chart').innerHTML='<g fill="#526875" font-size="12">'+a+'</g><path id="marker" stroke="#243645"/>'
 $('table').innerHTML=table(['Solver','Mean ms','P95 ms','Dig µm','End µm','Lift','End'],d.map((r,i)=>[labels[i],fmt(r.mean_gpu_ms),fmt(r.p95_gpu_ms),fmt(r.dig_p99_um),fmt(r.end_p99_um),r.lift_above75,r.end_above75]))
 inspect()
}
Array.from($('tabs').children).forEach((b,i)=>b.onclick=()=>{s=i;draw()})
$('f').oninput=inspect;$('metric').onchange=draw;window.onresize=draw;draw()
</script></html>`
fs.writeFileSync(path.join(root,'Report.html'),html)
console.log('Verified 9 trials and 1,980 frames. Wrote Report.html.')
