// node Report.cjs RESULTS [OUTPUT.html] after Score.cjs. Output opens from file://.
'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {aggregate}=require('./Score.cjs');
const root=process.argv[2];
assert(root,'node Report.cjs RESULTS [OUTPUT.html]');
const out=process.argv[3]||path.join(root,'Report.html');
assert(/\.html?$/i.test(out),'Expected an HTML output path');
const file=name=>path.join(root,name),read=name=>fs.readFileSync(file(name),'utf8').replace(/^\uFEFF/,'').trim();
function table(name){
    const [head,...rows]=read(name).split(/\r?\n/),keys=head.split(',');
    return rows.map((line,i)=>{
        const cells=line.split(',');
        assert.equal(cells.length,keys.length,name+' row '+(i+2));
        return Object.fromEntries(keys.map((k,j)=>{
            const s=cells[j];
            if(k==='model'||k==='path')return [k,s];
            if(['true','false'].includes(s))return [k,s==='true'];
            if(!s)return [k,null];
            assert(Number.isFinite(+s),name+' invalid '+k);
            return [k,+s];
        }));
    });
}
const summary=table('summary.csv'),frames=table('frames.csv'),score=table('scorecard.csv');
const decision=JSON.parse(read('decision.json'));
const verified=aggregate(summary,frames);
assert.deepEqual(decision,verified.decision,'Re-run Score.cjs on this directory');
assert.equal(score.length,verified.score.length);
for(const [i,row] of verified.score.entries())for(const key of Object.keys(row))
    assert.equal(score[i][key],row[key]??null,'Scorecard mismatch at '+key);
assert(frames.every(r=>Number.isFinite(r.mean_y_mm)),'Expected mean_y_mm in frames.csv. Use the 10 height benchmark.');
const profile=fs.existsSync(file('profile.csv'))?table('profile.csv'):[];
for(const r of profile){
    assert(['straight','tilt','arc'].includes(r.path)&&['EXAMM7','Uniform','Unsplit'].includes(r.model));
    assert(r.valid_frames>0&&['predict_grid_ms','solve_ms','extra_ms','observe_ms','copy_ms'].every(k=>Number.isFinite(r[k])&&r[k]>=0));
}
const device=fs.existsSync(file('device.txt'))?read('device.txt').split(/\r?\n/)[0]:'Direct3D 11';
const round=x=>Math.round(x*1e5)/1e5;
const trials=summary.map((r,i)=>({
    p:r.path,m:r.model,n:r.repeat,slats:r.slats,mean:r.mean_gpu_ms,p95:r.p95_gpu_ms,overflow:r.overflow,
    dig:r.dig_p99_um,end:r.end_p99_um,digSevere:r.dig_over_50pct,endSevere:r.end_over_50pct,
    lift:r.lift_above75,mid:r.mid_above75,kept:r.mid_retained,
    gpu:r.times.map(round),height:frames.slice(i*220,(i+1)*220).map(f=>round(f.mean_y_mm))
}));
const input=JSON.stringify({trials,decision,score,profile,device,grains:summary[0].grains}).replace(/</g,'\\u003c');
function show({trials,score,decision:d,profile,device,grains}){
    const $=id=>document.getElementById(id),num=(x,k=0)=>x.toLocaleString('en-US',{minimumFractionDigits:k,maximumFractionDigits:k});
    const select=$('repeat'),slider=$('frame'),names={straight:'Straight',tilt:'Tilted',arc:'Return arc'};
    const models={
        EXAMM7:['EXAMM - 7','#03796c'],'TRACE-Auto':['TRACE Auto','#cd5423'],
        EXAMM6:['EXAMM - 6','#5068ac'],Uniform:['Uniform weights','#95639b'],Unsplit:['Substeps off','#816411']
    };
    const ids=Object.keys(models),visible=new Set(ids.slice(0,2)),mean=xs=>xs.reduce((v,x)=>v+x,0)/xs.length;
    const label=m=>`<span class="key" style="--tone:${models[m][1]}">${models[m][0]}</span>`;
    let path='straight',rows=[],plots=[];
    $('device').textContent=device;
    $('about').textContent=`${num(grains)} grains   /   ${d.repeats} repeats   /   220 frames`;
    $('scope').textContent=d.enough_blocks?'Paired trials':'Preliminary screen';
    $('goals').textContent=`Across all paths, the time target ${!d.enough_blocks?'needs more repeats':d.timing_pass_all_paths?'passed':'was missed'} and the overlap check ${d.geometry_pass_all_paths?'passed':'failed'}. ${d.no_overflow?'No history overflows were recorded.':'Some contact histories overflowed. Treat those trials as invalid.'}`;
    for(let i=1;i<=d.repeats;i++)select.add(new Option('Repeat '+i,i));
    document.querySelectorAll('[data-path]').forEach(b=>b.onclick=()=>{path=b.dataset.path;render();});
    select.onchange=render;
    $('legend').innerHTML=ids.map(m=>`<button type="button" data-line="${m}">${label(m)}</button>`).join('');
    document.querySelectorAll('[data-line]').forEach(b=>b.onclick=()=>{
        const m=b.dataset.line;
        if(visible.has(m)){if(visible.size===1)return;visible.delete(m);}else visible.add(m);
        draw();
    });
    function reportRows(){
        const n=+select.value;
        return ids.map(m=>{
            const t=trials.filter(r=>r.p===path&&r.m===m&&(!n||r.n===n));
            const overall=score.find(r=>r.path===path&&r.model===m);
            const row={m,slats:t[0].slats,p95:n?t[0].p95:overall.p95_ms};
            for(const k of ['mean','dig','end','lift','mid','kept','digSevere','endSevere','overflow'])
                row[k]=mean(t.map(r=>r[k]));
            for(const k of ['gpu','height'])row[k]=t[0][k].map((_,i)=>mean(t.map(r=>r[k][i])));
            return row;
        });
    }
    const count=x=>num(x,Number.isInteger(x)?0:1);
    function render(){
        rows=reportRows();
        const [e,t]=rows,saving=100*(1-e.mean/t.mean),goal=t.mean*d.fraction_of_trace;
        document.querySelectorAll('[data-path]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.path===path));
        $('pathLabel').textContent=`${names[path]}   /   ${t.slats} slats`;
        $('speed').textContent=`${num(Math.abs(saving),1)}% ${saving>=0?'less':'more'}`;
        $('means').textContent=`${num(e.mean,2)} vs ${num(t.mean,2)} ms per frame`;
        $('budget').textContent=`30% goal ≤ ${num(goal,2)} ms`;
        $('overlap').textContent=num(e.dig,1)+' µm';
        $('against').textContent=`TRACE ${num(t.dig,1)} µm at frame 74`;
        $('severe').textContent=`${count(e.digSevere)} severe pairs`;
        $('retained').textContent=e.mid?num(100*e.kept/e.mid,1)+'%':'—';
        $('kept').textContent=`${count(e.kept)} of ${count(e.mid)} grains`;
        $('end').textContent=`TRACE ${t.mid?num(100*t.kept/t.mid,1)+'%':'—'} over the same interval`;
        $('warning').hidden=!rows.some(r=>r.overflow);
        $('comparison').innerHTML=rows.map(r=>`<tr><th scope="row">${label(r.m)}</th>
            <td>${num(r.mean,2)}</td><td>${num(r.p95,2)}</td><td>${num(r.dig,1)}</td><td>${num(r.end,1)}</td>
            <td>${count(r.digSevere)}</td><td>${count(r.endSevere)}</td>
            <td>${count(r.lift)}</td><td>${count(r.kept)}</td></tr>`).join('');
        const columns=['predict_grid_ms','solve_ms','extra_ms','observe_ms','copy_ms'];
        const current=profile.filter(r=>r.path===path);
        $('profile').hidden=!current.length;
        $('kernels').innerHTML=current.map(r=>`<tr><th scope="row">${label(r.model)}</th>${columns.map(k=>`<td>${num(r[k],3)}</td>`).join('')}<td>${r.valid_frames}</td></tr>`).join('');
        $('repeatNote').textContent=+select.value?'Selected repeat':'Mean at each frame across repeats';
        draw();
    }
    function chart(key){
        const el=$(key),width=Math.max(290,Math.floor(el.clientWidth)),height=185,left=55,right=16,top=27,bottom=156;
        const live=rows.filter(r=>visible.has(r.m)),all=live.flatMap(r=>r[key]);
        const bias=key==='height',max=Math.max(...all),min=bias?Math.min(...all):0;
        const pad=Math.max((max-min)*.07,.002),low=bias?min-pad:0,high=max+pad;
        const x=i=>left+i*(width-left-right)/219,y=v=>bottom-(bottom-top)*(v-low)/(high-low);
        const line=(i,j)=>`<line x1="${i}" y1="${top}" x2="${i}" y2="${bottom}" stroke="#bfcac4" stroke-dasharray="${j}"/>`;
        let s=`<rect x="${x(41)}" y="${top}" width="${x(73)-x(41)}" height="${bottom-top}" fill="#f8f0e1"/>
          <rect x="${x(99)}" y="${top}" width="${x(219)-x(99)}" height="${bottom-top}" fill="#eef5f0"/>`;
        for(let i=0;i<=4;i++){
            const v=low+(high-low)*i/4;
            s+=`<line x1="${left}" x2="${width-right}" y1="${y(v)}" y2="${y(v)}" stroke="#dce3dd"/>
                <text x="${left-7}" y="${y(v)+4}" text-anchor="end">${num(v,bias?(high-low<.1?3:2):1)}</text>`;
        }
        for(const i of [0,41,73,99,159,219])s+=`<text x="${x(i)}" y="175" text-anchor="middle">${i+1}</text>`;
        s+=`${line(x(73),3)}${line(x(99),3)}
            <text x="${x(57)}" y="16" text-anchor="middle">Dig</text>
            <text x="${x(159)}" y="16" text-anchor="middle">Hold</text>`;
        for(const r of [...live].reverse())s+=`<polyline points="${r[key].map((v,i)=>x(i).toFixed(1)+','+y(v).toFixed(2)).join(' ')}"
            fill="none" stroke="${models[r.m][1]}" stroke-linejoin="round" stroke-width="${r.m==='EXAMM7'?2.5:1.8}" ${r.m==='TRACE-Auto'?'stroke-dasharray="7 3"':''}/>`;
        el.innerHTML=`<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="${bias?'Mean grain centre height in millimetres':'GPU milliseconds per step of eight ticks'} over 220 frames">${s}<g id="${key}Dots"></g></svg>`;
        el.onpointermove=el.onpointerdown=event=>{
            const rect=el.getBoundingClientRect(),value=(event.clientX-rect.left)*width/rect.width;
            slider.value=1+Math.round(Math.min(219,Math.max(0,(value-left)*219/(width-left-right))));
            inspect();
        };
        return i=>{
            const points=live.map(r=>`<circle cx="${x(i)}" cy="${y(r[key][i])}" r="4" fill="${models[r.m][1]}" stroke="#fff" stroke-width="1.5"/>`).join('');
            $(key+'Dots').innerHTML=`<line x1="${x(i)}" x2="${x(i)}" y1="${top}" y2="${bottom}" stroke="#213e3e"/>${points}`;
            $(key+'Values').innerHTML=live.map(r=>`<span>${label(r.m)} <b>${num(r[key][i],bias?3:2)}</b></span>`).join('');
        };
    }
    function inspect(){
        const f=+slider.value;
        $('cursor').textContent=`Frame ${f}   ·   ${num(f/60,2)} s`;
        for(const move of plots)move(f-1);
    }
    function draw(){
        document.querySelectorAll('[data-line]').forEach(b=>b.setAttribute('aria-pressed',visible.has(b.dataset.line)));
        plots=['gpu','height'].map(chart);
        inspect();
    }
    slider.oninput=inspect;
    window.addEventListener('resize',draw);
    render();
}
const html=`<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sift · EXAMM - 7 full-bed benchmark</title>
<style>:root{--ink:#173a39;--muted:#516964;--paper:#fffefa;--line:#d6dfd8;--sea:#006f61;--orange:#ed7145}
*{box-sizing:border-box}
body{margin:0;color:var(--ink);background:#f0f3ed;font:15px/1.48 "Segoe UI",system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{width:min(1140px,94vw);margin:0 auto;padding:28px 0 46px}
h1,h2,h3,p,figure{margin:0}
header,nav,.row,.controls,.results,.brand,figcaption,.tablehead,.inspect{display:flex;align-items:center;gap:12px;justify-content:space-between;flex-wrap:wrap}
header{padding-bottom:16px;border-bottom:1px solid #c6d2ca}
.brand{font-size:25px;font-weight:750;letter-spacing:-1px}
.brand svg{width:29px}
.meta,.eyebrow{font-size:11px;letter-spacing:1.4px;text-transform:uppercase;font-weight:700}
.meta{color:var(--muted);letter-spacing:1px}
.scope{color:var(--sea);font-size:13px;font-weight:650;border:1px solid #b0d1c8;border-radius:30px;padding:5px 13px;background:#e4f3eb}
.title{margin:26px 0 22px}
h1{font-size:clamp(30px,4vw,46px);line-height:1.14;letter-spacing:-1.7px;margin:6px 0}
h2{font-size:22px;letter-spacing:-.6px}h3{font-size:16px;font-weight:650}
p,small,.note{color:var(--muted);font-size:13px}
.title p{font-size:15px}
button,select{font:inherit;font-size:14px;font-weight:600;background:transparent;border:1px solid transparent;border-radius:10px;color:var(--ink);padding:8px 14px;cursor:pointer}
button:hover,select:hover{border-color:#82a198}
button:focus-visible,select:focus-visible,input:focus-visible{outline:3px solid #009486;outline-offset:2px}
.controls{gap:5px;justify-content:flex-start}
nav .controls{background:#dfe8e1;padding:4px;border-radius:13px}
nav button[aria-pressed=true]{background:var(--paper);box-shadow:0 2px 6px #10392c14}
select{border-color:#becfc6;background:var(--paper)}
.cards{display:grid;grid-template-columns:1.08fr 1fr 1fr;gap:14px;margin-top:14px}
article,section{background:var(--paper);border:1px solid var(--line);border-radius:18px;padding:22px 24px}
article:first-child{background:var(--ink);border-color:var(--ink);color:white}
article:first-child p,article:first-child .eyebrow{color:#c2ddd6}
article:first-child .foot{color:#ffbd9f}
article .eyebrow{color:var(--muted)}
.big{font-weight:650;letter-spacing:-1.3px;font-size:clamp(26px,3vw,36px);margin:5px 0}
.foot{font-size:13px;margin-top:14px;font-weight:600}
section{margin-top:16px}
#warning{padding:10px 0;color:#9b350d;font-weight:600}
#legend{margin-top:14px}
#legend button{padding:6px 11px;font-size:13px;border:1px solid #c4d5cb}
#legend button[aria-pressed=false]{color:var(--muted);border-color:transparent}
#legend button[aria-pressed=false] .key:before{background:none;border:1px solid var(--tone)}
.key{white-space:nowrap}
.key:before{content:"";display:inline-block;background:var(--tone);width:9px;height:9px;border-radius:50%;margin-right:7px;box-sizing:border-box}
.inspect{gap:18px;margin:15px 0;border-top:1px solid var(--line);padding-top:15px}
#cursor{font-size:13px;min-width:135px;font-weight:650}
input{flex:1;min-width:120px;accent-color:var(--sea);cursor:ew-resize}
.plot{width:100%;touch-action:pan-y;cursor:crosshair;line-height:1}
.plot svg{font:11px "Segoe UI",system-ui,sans-serif;fill:var(--muted);display:block;width:100%;overflow:visible}
.results{font-size:12px;gap:14px;justify-content:flex-start}
.results b{margin-left:3px}
figure{padding:8px 0}
figure+figure{border-top:1px solid var(--line);margin-top:5px;padding-top:17px}
.tablewrap{overflow-x:auto;margin:14px 0}
table{border-collapse:collapse;font-size:13px;width:100%;white-space:nowrap}
td,th{padding:11px 10px;text-align:right;border-bottom:1px solid #dde4dd}
th:first-child{text-align:left}
thead th{font-size:12px;color:var(--muted);background:#f0f4ef;font-weight:600}
tbody tr:first-child{background:#e8f4ec}
tbody tr:hover{background:#f8f0e1}
#goals{font-size:15px;color:var(--ink);margin:10px 0}
.note{max-width:98ch}
footer{margin-top:17px;color:var(--muted);font-size:12px;display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap}
@media(max-width:760px){main{padding-top:16px}.cards{grid-template-columns:1fr 1fr;gap:8px}.cards article:first-child{grid-column:span 2}article,section{padding:16px}nav .meta{display:none}nav button,select{font-size:13px;padding:7px 9px}.big{font-size:25px}.eyebrow{font-size:10px}.results{gap:6px 12px}section{margin-top:10px}}
@media(max-width:420px){article,section{padding:12px}nav{gap:6px}.title p{font-size:14px}.big{font-size:23px}.brand .meta{display:none}.scope{font-size:11px}.cards p,.foot{font-size:12px}}
@media print{body{background:white}main{width:100%;padding:0}article,section{break-inside:avoid}*{print-color-adjust:exact}.tablewrap{overflow:visible}th,td{font-size:10px;padding:6px}}</style></head>
<body><main>
<header><div class="brand"><svg viewBox="0 0 34 32" fill="#173a39" aria-hidden="true">
<circle cx="5" cy="5" r="4.6"/><circle cx="17" cy="5" r="4.6"/><circle cx="29" cy="5" r="4.6"/>
<circle cx="11" cy="16" r="4.4"/><circle cx="23" cy="16" r="4.4"/><circle cx="17" cy="27" r="4.4" fill="#ed7145"/></svg>
Sift <span class="meta">Physics research &nbsp; / &nbsp; 10</span></div><span class="scope" id="scope"></span></header>
<div class="title"><div class="meta" id="about"></div><h1>EXAMM - 7 vs TRACE</h1>
<p>Full-bed scoop trials against Sift’s compact TRACE scene with automatic substeps. The paper’s full model was outside this test.</p></div>
<nav aria-label="Select scoop path and repeat">
<div class="controls"><button data-path="straight">Straight</button><button data-path="tilt">Tilted</button><button data-path="arc">Return arc</button></div>
<div class="controls"><span id="pathLabel" class="meta"></span><select aria-label="Repeat" id="repeat"><option value="0">All repeats</option></select></div></nav>
<div class="cards" aria-live="polite">
<article><div class="eyebrow">GPU time vs TRACE</div><div class="big" id="speed"></div><p id="means"></p><div class="foot" id="budget"></div></article>
<article><div class="eyebrow">Dig overlap · p99</div><div class="big" id="overlap"></div><p id="against"></p><div class="foot" id="severe"></div></article>
<article><div class="eyebrow">Still above 75 mm</div><div class="big" id="retained"></div><p id="kept"></p><div class="foot" id="end"></div></article>
</div><p id="warning" hidden>History overflow occurred on this selection. Review the raw measurements.</p>
<section><div class="row"><h2>Through the stroke</h2><span class="note" id="repeatNote"></span></div>
<div id="legend" class="controls" role="group" aria-label="Show or hide solver traces"></div>
<div class="inspect"><label id="cursor" for="frame"></label><input id="frame" type="range" min="1" max="220" step="1" value="74" aria-label="Inspect frame"></div>
<figure><figcaption><h3>GPU time per frame · ms</h3><div class="results" id="gpuValues"></div></figcaption><div class="plot" id="gpu"></div></figure>
<figure><figcaption><h3>Mean grain centre height · mm</h3><div class="results" id="heightValues"></div></figcaption><div class="plot" id="height"></div></figure>
<p>Move the slider or point to a frame. Height averages all centres equally, measured from the tray floor. The dig ends at frame 74 and the scoop stays fixed from frame 100.</p></section>
<section><div class="tablehead"><h2>Contact and lift</h2><span class="note">All five configurations</span></div>
<div class="tablewrap"><table aria-label="Matched solver trials"><thead><tr><th>Solver</th><th>Mean ms</th><th>p95 ms</th>
<th>Dig p99 µm</th><th>End p99 µm</th><th>Severe dig</th><th>Severe end</th><th>Lifted</th><th>Still high</th></tr></thead>
<tbody id="comparison"></tbody></table></div>
<p class="note">Dig and end scans use frames 74 and 220. The 99th percentile includes overlapping pairs only. Severe pairs overlap by more than half their combined radii. Lifted counts all grains above 75 mm at frame 100. Still high counts the same IDs above 75 mm at both frames 160 and 220. Airborne grains count too.</p></section>
<section id="profile" hidden><div class="tablehead"><h2>GPU profile</h2><span class="note">Separate replays · ms per valid frame</span></div>
<div class="tablewrap"><table aria-label="EXAMM - 7 kernel breakdown"><thead><tr><th>EXAMM - 7</th><th>Grid + prediction</th><th>Contact solve</th><th>Extra steps</th><th>Telemetry</th><th>Copy</th><th>Frames</th></tr></thead><tbody id="kernels"></tbody></table></div>
<p>Profiles follow the path selection and use separate instrumented runs. Changing the model changes the number of contacts, so the solve time alone cannot isolate inference cost.</p></section>
<section><h2>Across all repeats</h2><p id="goals"></p>
<p class="note">Each path must take at most 70% of TRACE’s mean GPU time and satisfy both confidence checks. The minimum is 12 repeats. The overlap check compares p99 depth and severe pairs at dig and end. Independent reference trajectories and energy tests are still needed to judge physical accuracy.</p></section>
<footer><span id="device"></span><span>Eight nominal steps per frame · Solver and output copy only · Rendering excluded</span></footer>
</main><script>${show.toString()};show(${input})</script></body></html>`;
fs.writeFileSync(out,html,'utf8');
