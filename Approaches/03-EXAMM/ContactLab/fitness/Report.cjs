// node Report.cjs <resultsDir>  ·  No browser dependencies or network requests.
'use strict';
const fs=require('node:fs'), path=require('node:path');
if(!process.argv[2])throw Error('Usage: node Report.cjs <resultsDir>');
const dir=path.resolve(process.argv[2]);
function check(ok,message){if(!ok)throw Error(message)}
// Input comes from the numeric C++ logs and Run.cjs, with unquoted identifiers.
function read(file,fields){
  const [header,...lines]=fs.readFileSync(path.join(dir,file),'utf8').replace(/^\uFEFF/,'').trim().split(/\r?\n/);
  const keys=header.split(','), columns=fields.split(' ');
  check(lines.length&&columns.every(k=>keys.includes(k)),file+' has missing columns or data');
  return lines.map((line,n)=>{
    const cells=line.split(','),row={};
    check(cells.length===keys.length,file+' malformed row '+(n+2));
    for(const key of columns){
      const value=cells[keys.indexOf(key)].trim();
      if(key==='run'||key==='mode'||key==='model'){
        check(/^[\w .+-]+$/.test(value),'Bad identifier in '+file);
        row[key]=value;
      }else if(!value&&key==='gpu_us'&&file==='heldout.csv')row[key]=null;
      else{
        check(value&&Number.isFinite(+value),file+' invalid '+key+' at row '+(n+2));
        row[key]=+value;
      }
    }
    return row;
  });
}
const runs=read('summary.csv','run seed mode seconds candidates best_id');
const seeds=[...new Set(runs.map(r=>r.seed))], budget=runs[0].candidates;
const audit=read('heldout.csv','run split cases failures gains energy penetration stability worst_ratio peak_um velocity_error spin_error force_mae_mN shear_mae_mN gpu_us state_bytes parameters');
for(const seed of seeds)for(const mode of ['force','physics'])
  check(runs.filter(r=>r.seed===seed&&r.mode===mode).length===1,'Incomplete seed pair '+seed);
for(const run of runs){
  check(run.run===run.mode+'-'+run.seed&&run.candidates===budget,'Expected equal paired budgets');
  const rows=read(run.run+'/candidates.csv','order id best_id selection validation_mse combined energy penetration stability failures gains gpu_us bytes live_params');
  check(rows.length===budget&&rows.at(-1).best_id===run.best_id,'Invalid winner or budget for '+run.run);
  const seen=new Map();
  run.history=[];
  // Preserve the actual population leader, compressing unchanged intervals.
  for(const [i,r] of rows.entries()){
    seen.set(r.id,r);
    check(r.order===i+1&&seen.has(r.best_id),'Invalid candidate order for '+run.run);
    if(run.history.at(-1)?.id!==r.best_id)run.history.push({...seen.get(r.best_id),at:r.order});
  }
}
for(const name of new Set([...runs,...audit].map(r=>r.run)))for(const split of [1,2]){
  const rows=audit.filter(r=>r.run===name&&r.split===split);
  check(rows.length===1&&rows[0].cases===128&&rows[0].failures+rows[0].gains<=128,'Missing or inconsistent impacts for '+name+' split '+split);
}

const staticRows=read('sustained.csv','model case openings failed settled max_excess');
const loadTable=[...new Set(staticRows.map(r=>r.model))].map(model=>{
  const items=staticRows.filter(r=>r.model===model);
  check(items.length===48 && new Set(items.map(r=>r.case)).size===48,'Expected 48 loads for '+model);
  return [model,items.filter(r=>r.settled).length,items.filter(r=>r.openings>0).length,items.filter(r=>r.max_excess>.001).length,items.filter(r=>r.failed).length];
});
function display({runs,seeds,budget,audit,loadTable}){
  const el=id=>document.getElementById(id), modes=['force','physics'];
  const label={force:'Force only',physics:'Physics'}, ink={force:'#ad522e',physics:'#126e66'};
  const fmt=(v,d=3)=>v==null?'—':v.toFixed(d);
  const metrics={
    stability:['Stability loss',3,'Exit velocity, spin and duration errors with a penalty for every failed collision.'],
    failures:['Failures',0,'Impacts that timed out or crossed a numerical safety limit.'],
    gains:['Energy gains',0,'Completed impacts whose final kinetic energy exceeded the initial value by more than one part per million. Check failures alongside this count.'],
    energy:['Energy loss score',3,'Error in dissipation relative to the analytical law, with an extra penalty for energy creation.'],
    penetration:['Overlap loss',3,'Relative error in peak compression against the analytical reference.'],
    worst_ratio:['Worst energy ratio',3,'Largest ratio of exit to initial kinetic energy among completed impacts. Values above one indicate net energy creation.'],
    peak_um:['Peak overlap · µm',2,'Largest observed compression. A shallower contact can also be inaccurate.'],
    velocity_error:['Velocity error · m/s',5,'Mean speed of the velocity difference at separation, excluding failed impacts.'],
    spin_error:['Spin error · rad/s',2,'Mean absolute error in angular velocity at separation, excluding failed impacts.'],
    force_mae_mN:['Normal MAE · mN',3,'Mean absolute normal force error on prescribed test contacts. Independent of the impact suite.'],
    shear_mae_mN:['Shear MAE · mN',3,'Mean absolute tangential force error on prescribed test contacts. Independent of the impact suite.'],
    gpu_us:['GPU time · µs',3,'Time per update of 131,072 resident pair slots. Excludes pair discovery and integration.'],
    state_bytes:['State · B/pair',0,'Recurrent memory retained for each active pair.'],
    parameters:['Parameters',0,'Stored parameter count includes inactive weights. Count alone cannot predict GPU latency.']
  };
  const traces={stability:metrics.stability,validation_mse:['Force MSE',6],combined:['Combined score',3],energy:metrics.energy,penetration:metrics.penetration,failures:metrics.failures,gains:metrics.gains,gpu_us:metrics.gpu_us,bytes:metrics.state_bytes};
  const options=obj=>Object.entries(obj).map(([key,[name]])=>'<option value="'+key+'">'+name+'</option>').join('');
  el('metric').innerHTML=options(metrics);
  el('trace').innerHTML=options(traces);
  el('seed').innerHTML=seeds.map(s=>'<option value="'+s+'">Seed '+s+'</option>').join('');
  const endpoint=['velocity_error','spin_error','worst_ratio'];
  const value=(r,k)=>endpoint.includes(k)&&r.failures===r.cases?null:r[k];
  const cell=(r,k)=>fmt(value(r,k),metrics[k][1]);
  const row=(cells,head=false)=>'<tr>'+cells.map((c,i)=>head||i===0?'<th scope="'+(head?'col':'row')+'">'+c+'</th>':'<td>'+c+'</td>').join('')+'</tr>';
  const badge=m=>'<b class="'+m+'">'+label[m]+'</b>';
  const table=(heads,body)=>'<thead>'+row(heads,true)+'</thead><tbody>'+body+'</tbody>';
  function impacts(){
    const k=el('metric').value, split=+el('split').value;
    const rows=audit.filter(r=>r.split===split);
    const pairs=seeds.map(seed=>modes.map(m=>rows.find(r=>r.run===m+'-'+seed)));
    const max=Math.max(...pairs.flat().map(r=>value(r,k)??0))||1;
    let lower=0,higher=0,tied=0;
    el('pairs').innerHTML=pairs.map(([a,b],i)=>{
      const x=value(a,k), y=value(b,k);
      if(x!=null&&y!=null){if(y<x)lower++;else if(y>x)higher++;else tied++}
      return '<section><strong>Seed '+seeds[i]+'</strong>'+[a,b].map((r,j)=>
        '<div class="band">'+badge(modes[j])+'<div class="rail"><div style="background:'+ink[modes[j]]+';width:'+(100*(value(r,k)??0)/max)+'%"></div></div><code>'+cell(r,k)+'</code></div>').join('')+'</section>';
    }).join('');
    el('result').textContent='Physics scored lower in '+lower+' of '+pairs.length+' pairs, higher in '+higher+' and tied in '+tied+'. '+metrics[k][2];
    const name=r=>{
      const run=runs.find(t=>t.run===r.run);
      return run?badge(run.mode)+' · '+run.seed:r.run;
    };
    const ordered=[...pairs.flat(),...rows.filter(r=>!runs.some(t=>t.run===r.run))];
    const keys=[...new Set([k,'failures','gains','worst_ratio','stability','force_mae_mN','shear_mae_mN','gpu_us','state_bytes'])];
    const short={failures:'Failed',gains:'Gains',worst_ratio:'Max ratio',stability:'Stability',force_mae_mN:'Normal mN',shear_mae_mN:'Shear mN',gpu_us:'GPU µs',state_bytes:'B/pair'};
    el('held').innerHTML=table(['Resolver',...keys.map(q=>short[q]||metrics[q][0])],ordered.map(r=>row([name(r),...keys.map(q=>cell(r,q))])).join(''));
  }
  const slider=el('budget');
  slider.max=budget;slider.value=budget;
  function history(){
    const n=+slider.value, k=el('trace').value, pair=modes.map(m=>runs.find(r=>r.mode===m&&r.seed===+el('seed').value));
    const peak=Math.max(...pair.flatMap(r=>r.history.map(h=>h[k])))||1;
    const x=t=>86+775*(t-1)/(budget-1), y=v=>184-164*v/peak;
    const text=(a,b,t)=>'<text text-anchor="middle" x="'+a+'" y="'+b+'">'+t+'</text>';
    let plot='';
    for(const f of [0,.5,1]){
      plot+='<path d="M86 '+y(f*peak)+'H861" stroke="#dbe4df"/>'+text(39,y(f*peak)+5,Number((f*peak).toPrecision(3)))+text(x(1+f*(budget-1)),210,Math.round(1+f*(budget-1)));
    }
    plot+='<path d="M'+x(n)+' 10V190" stroke="#3e5658" stroke-dasharray="4 4"/>';
    el('count').textContent=n+' / '+budget+' candidates';
    const columns=[...new Set([k,'validation_mse','combined','failures','gains','gpu_us','bytes'])];
    const rows=pair.map(r=>{
      const h=r.history, best=h.filter(t=>t.at<=n).at(-1), color=ink[r.mode];
      const d='M'+x(1)+' '+y(h[0][k])+h.slice(1).map(t=>'H'+x(t.at)+'V'+y(t[k])).join('')+'H861';
      plot+='<path d="'+d+'" fill="none" stroke="'+color+'" stroke-width="3" '+(r.mode==='force'?'stroke-dasharray="7 4"':'')+'/><circle cx="'+x(n)+'" cy="'+y(best[k])+'" r="5" fill="'+color+'" stroke="white"/>';
      return row([badge(r.mode),'#'+best.id,...columns.map(q=>fmt(best[q],traces[q][1])),fmt(r.seconds,1)]);
    });
    el('chart').innerHTML=plot;
    el('leaders').innerHTML=table(['Leader','ID',...columns.map(q=>traces[q][0]),'Full run s'],rows.join(''));
  }
  el('chart').onclick=e=>{
    const rect=el('chart').getBoundingClientRect();
    const p=((e.clientX-rect.left)*900/rect.width-86)/775;
    slider.value=1+Math.round(Math.max(0,Math.min(1,p))*(budget-1));
    history();
  };
  el('metric').onchange=el('split').onchange=impacts;
  el('trace').onchange=el('seed').onchange=slider.oninput=history;
  el('loadTable').innerHTML=table(['Resolver','Settled','Opened','Excess energy','Failed'],loadTable.map(r=>row(r)).join(''));
  impacts();history();
}
const script='('+display.toString()+')('+JSON.stringify({runs,seeds,budget,audit,loadTable}).replaceAll('<','\\u003c')+');';
new Function(script);
const html=`<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sift · Choosing a contact model</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f0f0e9;color:#153a3c;font:16px/1.55 "Segoe UI",sans-serif}
main{max-width:1180px;margin:auto;padding:44px 4%}header,.tag{font-size:12px;letter-spacing:2px;color:#266962;font-weight:700}
h1,h2{letter-spacing:-.035em;line-height:1.15;margin:12px 0}h1{font-size:clamp(34px,5vw,56px)}h2{font-size:28px}p{max-width:850px;margin:10px 0 16px}
article{background:#fffefa;margin:24px 0;padding:clamp(16px,3vw,32px);border-radius:20px}
.bar,#pairs{display:flex;gap:12px;align-items:center;flex-wrap:wrap}.bar{justify-content:space-between}
select{max-width:100%;padding:9px 12px;font:600 15px "Segoe UI",sans-serif;color:#153a3c;background:#e9efe9;border:0;border-radius:8px}
section{flex:1 1 245px;background:#f1f4ee;padding:15px;border-radius:12px}.band{display:flex;align-items:center;gap:8px;font-size:14px;margin-top:9px}
.rail{flex:1;background:#dce3db;border-radius:3px}.rail div{height:9px;border-radius:3px}.band b{width:73px}.band code{min-width:55px;text-align:right}
.force{color:#a24724}.physics,a{color:#126960}small,footer,.note{color:#415e60;font-size:14px}
.scroll{overflow:auto;margin:14px 0}table{border-collapse:collapse;text-align:right;width:100%;white-space:nowrap;font:14px Consolas,monospace}
th,td{padding:9px;border-bottom:1px solid #e3e8e0}th{font:600 13px "Segoe UI",sans-serif}thead{color:#496968;background:#f2f5ef}
th:first-child{text-align:left;position:sticky;left:0;background:#fffefa}tbody td:first-of-type{font-weight:bold}tbody tr:hover td{background:#f3f5ef}
svg{width:100%;min-width:540px;display:block;font:14px Consolas,monospace;fill:#446262;cursor:crosshair}input{width:100%;accent-color:#126960}footer a{margin-right:18px}
</style><main>
<header>SIFT &nbsp; / &nbsp; EXAMM &nbsp; / &nbsp; CONTACT LAB</header>
<h1>Which contacts stay stable?</h1>
<p>Each seed starts two searches with the same candidate budget. One ranks networks by force error alone. The other adds collision outcomes and measured GPU time. Both choose a winner before the test collisions begin.</p>
<article>
<div class="tag">01 &nbsp; / &nbsp; FROZEN WINNERS</div>
<div class="bar"><h2>Free impacts</h2><select id="split" aria-label="Collision suite"><option value="1">Fresh suite · 128 impacts</option><option value="2">Original suite · 128 impacts</option></select><select id="metric" aria-label="Impact comparison metric"></select></div>
<p class="note">Each suite contains 64 independent draws and their mirrors. Forces drive the next step of motion. All paired bars start at zero and share a scale.</p>
<div id="pairs"></div><p aria-live="polite" id="result"></p>
<div class="scroll"><table id="held" aria-label="Held-out comparison"></table></div>
<small>Gains count completed impacts only. A dash indicates an unavailable measurement. Normal and shear errors are mean absolute errors over 512 prescribed test samples. The remaining reference models were trained separately.</small>
</article>
<article>
<div class="tag">02 &nbsp; / &nbsp; VALIDATION DURING SEARCH</div>
<div class="bar"><h2>Who led at each budget?</h2><select id="seed" aria-label="Training seed"></select><select id="trace" aria-label="Search history metric"></select></div>
<p class="note">Each line tracks the current leader on eight validation histories and twelve validation impacts. A change in leader can improve its ranking score while worsening another metric. Select a point or move the slider to inspect both leaders.</p>
<div class="bar"><span><b class="force">┄ Force only</b> &nbsp; <b class="physics">━ Physics</b></span><strong id="count"></strong></div>
<div class="scroll"><svg id="chart" viewBox="0 0 900 226" role="img" aria-label="Validation metric of each current leader by candidate count"></svg></div>
<input type="range" id="budget" min="1" step="1" aria-label="Inspect candidate budget">
<div class="scroll"><table id="leaders" aria-label="Selected candidates at this budget"></table></div>
<small>Force only minimizes normalized force MSE. Physics minimizes the combined score, which also penalizes energy errors, overlap errors, unstable exits, energy gains and inference cost. Compare the two networks within each column. Full run time includes training and evaluation.</small>
<details class="note"><summary>How the networks were ranked</summary>
<p>The combined score adds 1,000 × force MSE, 2.5 × energy loss score, 2 × overlap loss, 2 × stability loss, 2 × the fraction of trials with energy gains and 0.04 × GPU time in µs capped at 40 µs. Each failed trial contributes 5 to each collision loss. A CPU–GPU discrepancy of 0.001 or more disqualifies a candidate in either search.</p>
<p>Each arm uses its own objective to choose the next leader. The trace selector changes only the metric displayed. The test results above always describe the final winners.</p></details>
</article>
<article>
<div class="tag">03 &nbsp; / &nbsp; SUSTAINED LOAD</div>
<h2>Do resting contacts settle?</h2>
<p>We pressed 48 pairs of grains together for 8,000 steps each. Settling requires continuous contact in the final 4 ms, low speed and compression close to the analytical equilibrium. This test had no influence on training or selection.</p>
<div class="scroll"><table id="loadTable" aria-label="Sustained contact stability"></table></div>
<small>Counts can overlap. Opened includes any loss of contact. Excess energy flags kinetic energy above external work by more than 0.1% of the reference spring energy. Failed counts incomplete runs. <a href="sustained.csv">Load records</a></small>
</article>
<footer><p>Two synthetic spheres · 2 µs timestep · GPU timings cover one update of 131,072 resident contact slots. Full simulation costs and litter calibration remain open.</p>
<a href="heldout.csv">Held-out results</a><a href="summary.csv">Run summary</a><a href="impacts.csv">Impact records</a></footer></main>
<script>${script}</script></html>`;
fs.writeFileSync(path.join(dir,'Comparison.html'),html);
console.log('Comparison.html generated for '+seeds.length+' seed pairs, '+budget+' candidates per run and '+audit.length+' audit rows.');
