// Rebuild the portable comparison with Node.js 18+ using only local CSVs.
'use strict';
const fs=require('node:fs'), path=require('node:path'), vm=require('node:vm');
const assert=require('node:assert/strict');
const read=file=>fs.readFileSync(path.join(__dirname,file),'utf8').trim().split(/\r?\n/);
const labels={
  blind:['Blind strokes',{blind01:'Shake',blind02:'Reverse sweep',blind03:'Quick tip',blind04:'Dig twice'}],
  challenge:['Challenge strokes',{drain07:'Drain',shake14:'Shake',shake20:'Shake and tip',manual10:'Manual sweep',quick17:'Fast lift',double22:'Dig twice'}],
  original_test:['Original tests',{test12:'Standard scoop',test19:'Standard scoop'}],
  validation:['Validation strokes',{valid09:'Standard scoop',valid15:'Standard scoop',valid01:'Skim',valid02:'Quick tip',valid03:'Dig twice',valid04:'Shake'}]
};
const groups={};
const [head,...rows]=read('predictions.csv');
assert.equal(head,'split,file,frame,current_g,future_g,v1_g,v2_g,upstream_v2_g,v2_display_g');
for(const row of rows) {
  const [split,file,...numbers]=row.split(',');
  const [t,now,actual,v1,raw,check,display]=numbers.map(Number);
  const id=file.split('/')[1], motion=labels[split][1][id];
  assert(motion && numbers.length===7 && numbers.every(x=>x.length && Number.isFinite(+x)));
  const series=groups[id]??={split,file,id,motion,values:[]};
  assert.equal(t,series.values.length);
  assert.equal(check,raw);
  assert.equal(display,Math.min(800,Math.max(0,raw)));
  assert(now>=0 && actual>=0);
  series.values.push([actual,display,now,v1]);
}
const [columns,...records]=read('metrics.csv');
const expected=records.map(line=>Object.fromEntries(columns.split(',').map((k,i)=>[k,line.split(',')[i]])));
const data=[];
for(const [split,[name,ids]] of Object.entries(labels)){
  for(const id of Object.keys(ids)){
    const s=groups[id];
    const raw=read('../'+s.file+'.csv').slice(1).map(r=>r.split(',').map(Number));
    s.group=name;
    s.slats=raw[0][0];
    assert.equal(s.values.length,raw.length-6);
    s.values.forEach(([actual,,now],i)=>{
      assert.equal(now,raw[i][7]); assert.equal(actual,raw[i+6][7]);assert.equal(s.slats,raw[i][0]);
    });
    const ref=expected.find(r=>r.file===s.file && r.split===split);
    s.metrics=['v2_display','persist','v1'].map((key,i)=>{
      const delta=s.values.map(a=>Math.abs(a[i+1]-a[0]));
      const mean=arr=>arr.reduce((a,b)=>a+b,0)/arr.length;
      const m=[mean(delta),Math.sqrt(mean(delta.map(v=>v*v)))];
      assert(Math.abs(m[0]-ref[key+'_mae'])<1e-6 && Math.abs(m[1]-ref[key+'_rmse'])<1e-6);
      return m;
    });
    data.push(s);
  }
}
assert.equal(rows.length,4092);assert.equal(data.length,18);assert.equal(data[0].id,'blind01');
function render(data) {
  const $=id=>document.getElementById(id), sel=$('stroke'), scrub=$('scrub'), chart=$('plot');
  const tint=['#10685f','#d54924','#607380','#8563ac'];
  const names=['Measured','V2 forecast','Persistence','V1 raw'];
  const num=x=>x.toFixed(2), pos=x=>x.toFixed(3);
  let index=0,s,X,Y,keys;
  const groups=[...new Set(data.map(a=>a.group))];
  sel.innerHTML=groups.map(group=>'<optgroup label="'+group+'">'+data.map((a,i)=>a.group===group?'<option value="'+i+'">'+a.id+' · '+a.motion+' · '+a.slats+' slats</option>':'').join('')+'</optgroup>').join('');
  function inspect(){
    const i=+scrub.value,r=s.values[i],x=X(i);
    $('time').textContent=pos(i/60)+' s  →  '+pos((i+6)/60)+' s';
    $('pointer').innerHTML='<path d="M'+x+' 19V281" stroke="#204948" stroke-width="1.4" stroke-dasharray="3 3"/>'+keys.map(k=>
        '<circle cx="'+x+'" cy="'+Y(r[k])+'" r="5.2" fill="'+tint[k]+'" stroke="white" stroke-width="2"/>').join('');
    for(const k of keys)$('value'+k).textContent=r[k].toFixed(1)+' g';
    const diff=r[1]-r[0];
    $('miss').textContent='V2 error at this point  '+(diff>0?'+':'')+diff.toFixed(1)+' g';
  }
  function draw(){
    keys=$('v1').checked?[0,1,2,3]:[0,1,2];
    const vals=s.values.flatMap(r=>keys.map(k=>r[k]));
    const stride=Math.max(...vals)>500?150:Math.max(...vals)>260?100:50;
    const top=Math.max(stride,Math.ceil(Math.max(...vals)/stride)*stride);
    const base=Math.min(0,Math.floor(Math.min(...vals)/stride)*stride);
    X=i=>60+856*i/(s.values.length-1);
    Y=g=>281-262*(g-base)/(top-base);
    let svg='';
    for(let g=base;g<=top;g+=stride){
      svg+='<path d="M60 '+Y(g)+'H916" stroke="'+(g===0?'#a6bcb8':'#e0e8e4')+'"/><text x="48" y="'+(Y(g)+5)+'" text-anchor="end">'+g+'</text>';
    }
    for(let i=0;i<s.values.length;i+=30) svg+='<text x="'+X(i)+'" y="307" text-anchor="middle">'+(i/60).toFixed(1)+'s</text>';
    const line=k=>s.values.map((r,i)=>(i?'L':'M')+X(i).toFixed(2)+' '+Y(r[k]).toFixed(2)).join(' ');
    svg+='<path fill="url(#wash)" d="'+line(0)+'L916 '+Y(0)+'H60Z"/>';
    for(const k of [3,2,0,1].filter(k=>keys.includes(k))){
      svg+='<path stroke="'+tint[k]+'" stroke-width="'+(k<2?3:2.5)+'" stroke-linejoin="round" stroke-dasharray="'+['none','none','8 5','3 4'][k]+'" fill="none" d="'+line(k)+'"/>';
    }
    $('curves').innerHTML=svg;
    $('cells').innerHTML=keys.map(k=>'<div><span class="key" style="--t:'+tint[k]+'">'+names[k]+'</span><strong id="value'+k+'"></strong></div>').join('');
    $('scores').innerHTML=[1,2,3].map(k=>'<tr><th><span class="key" style="--t:'+tint[k]+'">'+names[k]+'</span></th><td>'+num(s.metrics[k-1][0])+' g</td><td>'+num(s.metrics[k-1][1])+' g</td></tr>').join('');
    const delta=s.metrics[0][0]-s.metrics[1][0];
    $('takeaway').textContent='V2 averaged '+num(Math.abs(delta))+' g '+(delta<0?'less':'more')+' absolute error than persistence on this stroke.';
    inspect();
  }
  function change(n){
    index=(n+data.length)%data.length;sel.value=String(index);s=data[index];
    $('name').textContent=s.motion;
    $('tag').textContent=s.group+'   /   '+s.id;
    $('detail').textContent=s.slats+' slats   ·   '+num(109/(s.slats+1)-3)+' mm openings   ·   '+s.values.length+' forecasts';
    scrub.max=s.values.length-1;
    scrub.value=s.values.reduce((best,r,i)=>r[0]>s.values[best][0]?i:best,0);
    draw();
  }
  chart.onpointerdown=e=>{ chart.setPointerCapture(e.pointerId); seek(e); };
  chart.onpointermove=e=>{if(e.pointerType==='mouse'||chart.hasPointerCapture(e.pointerId))seek(e);};
  function seek(e){
    const bounds=chart.getBoundingClientRect();
    const x=(e.clientX-bounds.left)*940/bounds.width;
    scrub.value=Math.max(0,Math.min(+scrub.max,Math.round((x-60)/856*scrub.max)));
    inspect();
  }
  $('prev').onclick=()=>change(index-1);
  $('next').onclick=()=>change(index+1);
  $('v1').onchange=draw;
  sel.onchange=()=>change(+sel.value);
  scrub.oninput=inspect;
  change(0);
}
const js='('+render.toString()+')('+JSON.stringify(data)+');';
const ui=new Map();
const getElementById=id=>{if(!ui.has(id))ui.set(id,{});return ui.get(id);};
vm.runInNewContext(js,{document:{getElementById}});
for(let i=0;i<data.length;i++){
  assert.equal(getElementById('name').textContent,data[i].motion);
  for(const flag of [false,true]){
    getElementById('v1').checked=flag;getElementById('v1').onchange();
    assert(!/NaN|undefined|Infinity/.test(getElementById('curves').innerHTML));
    for(const f of [0,data[i].values.length-1]) {
      getElementById('scrub').value=f; getElementById('scrub').oninput();
      assert.equal(getElementById('value1').textContent,data[i].values[f][1].toFixed(1)+' g');
    }
  }
  getElementById('next').onclick();
}
assert.equal(getElementById('stroke').value,'0');
const html=`<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sift · Scoop forecast comparison</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#183d3b;background:#eff2eb;font:16px/1.48 "Segoe UI",system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{width:min(1180px,94%);margin:30px auto}header,nav,.row{display:flex;align-items:center;justify-content:space-between;gap:16px;flex-wrap:wrap}
.brand{font-size:26px;font-weight:750;letter-spacing:-1px;display:flex;gap:11px;align-items:center}small{font:bold 12px/1.4 Consolas,monospace;letter-spacing:1.6px;text-transform:uppercase;color:#3f6a64}
h1,h2,p{margin:0}h1{font-size:clamp(28px,4vw,43px);line-height:1.1;letter-spacing:-1.6px;margin:8px 0}h2{font-size:19px;letter-spacing:-.4px}
p,label,footer{color:#4a6562;font-size:14px}header{padding-bottom:15px;border-bottom:1px solid #ccdbd3}nav{margin:23px 0}
.controls{display:flex;gap:6px;align-items:center;max-width:100%}button,select{background:#fffefa;color:#153d39;border:1px solid #c5d7cf;border-radius:11px;font:600 15px "Segoe UI",sans-serif;height:44px;padding:0 13px;cursor:pointer;min-width:0}button{background:#165b54;color:white;font-size:21px;border:0}button:hover{background:#207b6e}button:focus-visible,select:focus-visible,input:focus-visible{outline:3px solid #f38257}
section,aside{background:#fffefa;padding:23px;border:1px solid #dce5dc;border-radius:21px;min-width:0}
.grid{display:grid;grid-template-columns:minmax(0,2.4fr) minmax(315px,1fr);gap:16px}.stack{display:grid;align-content:start;gap:16px}
#plot{width:100%;height:auto;display:block;cursor:crosshair;touch-action:pan-y;margin:15px 0 2px}svg text{font:15px Consolas,monospace;fill:#566e6a}
input{accent-color:#14756a;cursor:pointer}input[type=range]{display:block;width:91%;margin:11px 0 13px 6.38%}label{display:flex;align-items:center;gap:6px}
#cells{display:flex;gap:14px;justify-content:space-between;flex-wrap:wrap;border-top:1px solid #dce4dd;padding-top:16px;margin-top:17px}.key{display:inline-flex;gap:8px;align-items:center;font-size:14px;font-weight:600}.key:before{content:"";background:var(--t);width:10px;height:10px;border-radius:50%}
strong{display:block;font-size:clamp(19px,2vw,27px);letter-spacing:-.6px}#time{font:600 14px Consolas,monospace}#miss{font-size:14px;color:#a43c21}
table{width:100%;border-collapse:collapse;margin:9px 0 13px;text-align:right;font-size:14px}td,th{padding:10px 0;border-bottom:1px solid #dde5e0;white-space:nowrap}th:first-child{text-align:left}thead th{color:#506963;font-size:12px}#takeaway{font-size:16px;font-weight:600;color:#164f47;margin:13px 0 10px}
.note{background:#153f3c;color:white;border:none}.note p,.note small{color:#d0e9e2}.note strong{color:#ffb393;font-size:29px;line-height:1.3;margin:9px 0}.note p+p{margin-top:10px}footer{margin:19px 5px 0;max-width:105ch}
@media(max-width:930px){.grid{display:block}.stack{margin-top:15px;grid-template-columns:1fr 1fr}}
@media(max-width:675px){main{margin:16px auto}.stack{grid-template-columns:1fr}nav{margin:17px 0}.controls{width:100%}select{flex:1;width:0}section,aside{padding:15px}#cells{display:grid;grid-template-columns:1fr 1fr}#plot text{font-size:22px}.row{gap:6px}small{letter-spacing:1px}.brand{font-size:22px}}
</style></head>
<body><main>
<header><div class="brand"><svg width="33" height="30" viewBox="0 0 33 30" fill="#174947" aria-hidden="true"><circle cx="5" cy="5" r="4.5"/><circle cx="16.5" cy="5" r="4.5"/><circle cx="28" cy="5" r="4.5"/><circle cx="11" cy="15" r="4.5"/><circle cx="22" cy="15" r="4.5"/><circle cx="16.5" cy="25" r="4.5" fill="#e86642"/></svg>Sift</div><small>EXAMM &nbsp; / &nbsp; 100 ms forecast</small></header>
<nav aria-label="Trajectory selection"><div><small id="tag"></small><h1 id="name"></h1><p id="detail"></p></div>
<div class="controls"><button id="prev" aria-label="Previous trajectory">‹</button><select id="stroke" aria-label="Trajectory"></select><button id="next" aria-label="Next trajectory">›</button></div></nav>
<div class="grid"><section>
<div class="row"><h2>Basket occupancy in grams</h2><label><input id="v1" type="checkbox"> Show raw V1 curve</label></div>
<p>Each forecast is aligned to the measured mass six frames later.</p>
<svg id="plot" viewBox="0 0 940 325" role="img" aria-label="Forecasts and future simulated mass in grams against time of prediction in seconds"><defs><linearGradient id="wash" x2="0" y2="1"><stop stop-color="#348e80" stop-opacity=".15"/><stop offset="1" stop-color="#348e80" stop-opacity=".015"/></linearGradient></defs><g id="curves"></g><g id="pointer"></g></svg>
<input id="scrub" type="range" min="0" step="1" aria-label="Frame of prediction">
<div class="row"><span id="time"></span><span id="miss"></span></div>
<div id="cells"></div></section>
<div class="stack"><aside><h2>Error for this stroke</h2>
<table><thead><tr><th>Forecast</th><th>MAE</th><th>RMSE</th></tr></thead><tbody id="scores"></tbody></table>
<p id="takeaway"></p>
<p>MAE averages absolute errors. RMSE gives more weight to large misses. Persistence assumes the mass stays unchanged.</p></aside>
<aside class="note"><small>All four blind strokes</small><strong>24% lower RMSE</strong>
<p>V2 reduced RMSE from 41.32 to 31.34 g. Mean absolute error barely changed, from 20.10 to 19.96 g.</p>
<p>On the six challenge strokes, persistence had a lower mean absolute error than V2.</p></aside></div></div>
<footer>Measured values come from a GPU simulation of 1,850,398 grains. Occupancy includes material inside the moving basket region, even while buried. V2 adds a predicted change to current mass and limits its display to 0–800 g. Raw V1 can predict negative mass. Both models see only observations available at the prediction time.</footer>
</main><script>${js}</script></body></html>`;
fs.writeFileSync(path.join(__dirname,'Comparison.html'),html);
console.log('Verified 4,092 pairs on 18 trajectories, metrics, V1 toggle, scrub endpoints and navigation. Wrote Comparison.html.');
