"""Build an offline report of all nine EXAMM - 7 CPU transfers on the Sand test sets."""
import argparse
import csv
import json
import math
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "09-EXAMM-6" / "Paper"))
from compare import comparison, PAPER


def load_run(path, short):
    info = comparison(path)
    metric = "short_avg" if short else "roll_avg"
    with (path / "trajectories.csv").open(newline="", encoding="utf8") as f:
        scenes = [[int(r["particles"]), float(r[metric])] for r in csv.DictReader(f)]
    with (path / "curves.csv").open(newline="", encoding="utf8") as f:
        rows = list(csv.DictReader(f))
    if [int(r["step"]) for r in rows] != list(range(1, 301)):
        raise ValueError(f"Incomplete curves in {path}")
    keys = ["rmse"] if short else ["rmse", "ke_sim", "ke_ref"]
    curves = {k: [float(r[k + "_mean"]) for r in rows] for k in keys}
    avg = sum(curves["rmse"]) / (300 if short else 301)
    if not math.isclose(avg, info["metrics"][metric]["measured"], rel_tol=1e-5):
        raise ValueError(f"Mismatched curves and scores in {path}")
    return dict(scores=info["metrics"], scenes=scenes, curves=curves)


def collect(root):
    results = {}
    for tag in ["2", "2-short", "3"]:
        run = {}
        for name in ["Graph", "Uniform", "Adapted"]:
            path = root / (name + "-" + tag)
            meta = json.loads((path / "summary.json").read_text(encoding="utf8"))
            if (meta["dimension"] != int(tag[0]) or meta["exe"].lower() != name.lower()+".exe"
                    or (meta["protocol"] == "15 x 20 reset") != tag.endswith("short")):
                raise ValueError(f"Unexpected protocol, executable or dimension in {path}")
            entry = load_run(path, tag.endswith("short"))
            if run:
                other = run["Graph"]
                if ([s[0] for s in other["scenes"]] != [s[0] for s in entry["scenes"]] or
                        other["curves"].get("ke_ref") != entry["curves"].get("ke_ref")):
                    raise ValueError(f"Unmatched reference trajectories in {path}")
            run[name] = entry
        results[tag] = run
    return results


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>EXAMM – 7 · Sand benchmark</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f0f3f5;color:#142e3d;font:15px/1.5 system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1100px;margin:auto;padding:24px}header{background:#112d3b;color:white;border-radius:20px;padding:26px 30px}
h1{font-size:clamp(26px,4vw,44px);letter-spacing:-.04em;line-height:1.1;margin:9px 0}p{margin:6px 0;color:#536773}
header p{color:#c7dde4}small{font-weight:700;letter-spacing:.12em;color:#82dfcc}
nav,.row{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
nav{margin:20px 0}select,button{color:inherit;cursor:pointer;border:1px solid #c9d5db;background:#fff;font:inherit;font-weight:600;border-radius:9px;padding:8px 13px}
button[aria-pressed=true]{color:white;background:#143c4d;border-color:#143c4d}button:disabled{opacity:.35;cursor:default}
section,article{background:white;border-radius:16px;border:1px solid #dae3e7;padding:20px;margin-bottom:16px}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}
b{font-weight:650}strong{display:block;font-size:clamp(23px,3.4vw,33px);letter-spacing:-.035em}
.good{color:#027563}.bad{color:#a34417}h2{margin:0;font-size:19px;letter-spacing:-.02em}
#legend{display:flex;gap:18px;flex-wrap:wrap;margin:13px 0;font-size:14px}
i{display:inline-block;width:20px;border-top:3px solid;vertical-align:middle;margin-right:6px}
svg{width:100%;display:block;touch-action:pan-y}input{accent-color:#007969;width:100%;margin:0}
table{border-collapse:collapse;width:100%;text-align:right;font-size:14px;white-space:nowrap}
td,th{padding:10px;border-bottom:1px solid #dee7eb}td:first-child,th:first-child{text-align:left}
th{color:#526974}details{margin-top:12px}summary{cursor:pointer;font-weight:650}
.scroll{overflow:auto;max-height:320px}footer{font-size:14px;color:#4b6371}a{color:#036f67}
@media(max-width:720px){main{padding:10px}section,header,article{padding:14px}.grid{display:block}article{margin:8px 0}button{padding:6px;font-size:14px}#legend{gap:7px}svg{min-height:150px}.row{gap:7px}}
</style></head><body><main>
<header><small>EXAMM – 7 &nbsp; / &nbsp; TRACE v2 &nbsp; / &nbsp; SAND TEST SETS</small>
<h1>Sand collapse benchmark</h1>
<p>CPU research transfer · Three discrete particle solvers start from the same two frames. The target is 30% lower mean rollout error than published TRACE in both dimensions.</p></header>
<section style="margin-top:16px"><h2>Mean position RMSE across test scenes</h2>
<div class="scroll"><table><thead><tr><th>Test</th><th>Graph</th><th>Uniform</th><th>Adapted</th><th>Published TRACE</th><th>30% goal</th></tr></thead><tbody id="overview"></tbody></table></div>
<p id="verdict"></p></section>
<nav><label>Inspect &nbsp;<select id="backend" aria-label="Highlight a CPU model"></select></label>
<div id="tasks"><button value="2">2D long</button> <button value="3">3D long</button> <button value="2-short">2D short</button></div></nav>
<div class="grid" aria-live="polite" id="cards"></div>
<section>
<div class="row"><h2 id="title"></h2><div id="modes"><button value="rmse">Position RMSE</button> <button value="ke">Kinetic energy</button></div></div>
<p id="context"></p>
<div id="legend"></div>
<svg id="chart" role="img" aria-label="Mean per-step results across test scenes"></svg>
<input type="range" id="step" min="1" max="300" value="150" aria-label="Inspect prediction step">
<div id="readout" class="row"></div>
<p id="note"></p>
</section>
<section>
<h2>How do the models differ?</h2>
<p id="effect"></p>
<div class="scroll"><table><thead><tr><th>Metric</th><th>Graph</th><th>Uniform</th><th>Adapted</th><th>Published TRACE</th></tr></thead><tbody id="scores"></tbody></table></div>
<p><b>Graph</b> uses the recurrent pair model and learned neighbourhood weights. <b>Uniform</b> keeps the pair, body and wall models but replaces learned weights with uniform messages and a degree limit.</p>
<p><b>Adapted</b> applies a four-parameter fit from a small Sand training subset and uses four projection sweeps instead of two. Its comparison to Graph includes both changes.</p>
<details><summary>Inspect individual scene RMSE</summary><div class="scroll"><table><thead><tr><th>Scene</th><th>Particles</th><th>Graph</th><th>Uniform</th><th>Adapted</th></tr></thead><tbody id="scenes"></tbody></table></div></details></section>
<footer><b>Reading the comparison</b>
<p>Reference values are rounded aggregates from <a href="__SOURCE__">TRACE v2, Tables A.3 and A.4</a>. The chart shows only measured curves. The TRACE networks were not run here. Each scene has equal weight. Error uses dataset coordinates. Lower RMSE and deposit error are better. The ideal kinetic energy peak ratio is one.</p>
<p>Long rollout means include the shared starting state, following the public 2D scorer. Short means cover 15 independently seeded windows of 20 predictions. Whether the published short score includes each seed is unclear. The 30% lower error target applies to long rollout means only.</p>
<p>The CPU transfer omits grain spin. These results describe the Sand test scenes only. They establish neither GPU speed nor performance in the full litter box.</p></footer>
</main>
<script>
const data=__DATA__, $=id=>document.getElementById(id), fmt=x=>x.toFixed(5),
 pct=x=>Math.abs(100*x).toFixed(2)+'%', change=x=>x===0?'unchanged':pct(x)+(x>0?' higher':' lower');
let task='2',mode='rmse',series=[],scale,box;
const backend=$('backend'), step=$('step');
const names=['Graph','Uniform','Adapted'],colors=['#00675f','#b74b13','#4149ad'];
const labels={'2':'2D long','2-short':'2D short','3':'3D long'};
for(const key of names)backend.add(new Option(key,key));
backend.value='Graph';
function group(id,value){for(const b of $(id).children)b.setAttribute('aria-pressed',b.value===value)}
function card(name,value,note,cls=''){return '<article><b>'+name+'</b><strong class="'+cls+'">'+value+'</strong><p>'+note+'</p></article>'}
function row(v){return '<tr>'+v.map(x=>'<td>'+x+'</td>').join('')+'</tr>'}
const targetText={met:'Target reached',missed:'Target missed',rounding_sensitive:'Sensitive to rounding'};
const primary=t=>t==='2-short'?'short_avg':'roll_avg';
const metric=(t,m)=>data[t][m].scores[primary(t)];
$('overview').innerHTML=['2','2-short','3'].map(t=>{
 const m=metric(t,'Graph'),goal=m.goal_30pct_lower_rollout_rmse;
 return row([labels[t],...names.map(n=>fmt(metric(t,n).measured)),fmt(m.published),
  goal?fmt(goal.threshold_from_printed_mean):'—']);
}).join('');
const reached=names.filter(n=>['2','3'].every(t=>metric(t,n).goal_30pct_lower_rollout_rmse.status==='met'));
$('verdict').textContent=(reached.length?reached.join(', ')+' cleared both 30% goals.':'No CPU model cleared both 30% goals.')+
 ' The short test measures error after repeated resets and has no rollout target.';
function refresh(){
 const family=data[task],model=backend.value,short=task==='2-short',a=family[model];
 if(short)mode='rmse';
 $('modes').children[1].disabled=short;
 group('tasks',task);group('modes',mode);
 const m=metric(task,model),x=m.measured,t=m.published,n=a.scenes.length,goal=m.goal_30pct_lower_rollout_rmse;
 $('cards').innerHTML=card(model+' · CPU',fmt(x),short?'Mean short RMSE':'Mean rollout RMSE')+
 card('Published TRACE',fmt(t),model+' error is '+change(x/t-1),x>t?'bad':'good')+
 (short?card('Prediction windows','15 × 20','Fresh seeds for each window'):
 card('30% reduction target',fmt(goal.threshold_from_printed_mean),targetText[goal.status]));
 const other=model==='Graph'?'Uniform':'Graph',b=family[other];
 const wins=a.scenes.filter((s,i)=>s[1]<b.scenes[i][1]).length;
 $('effect').textContent=model+' mean error is '+change(x/metric(task,other).measured-1)+' compared with '+other+
 '. '+model+' has lower error in '+wins+' of '+n+' matched scenes.';
 const metrics={short_avg:'Short RMSE',roll_avg:'Rollout RMSE',final:'Final RMSE',deposit:'Deposit error',ke_peak_ratio:'KE peak ratio'};
 $('scores').innerHTML=Object.entries(a.scores).map(([k,v])=>row([metrics[k]+' · '+v.statistic,
  ...names.map(name=>fmt(family[name].scores[k].measured)),fmt(v.published)])).join('');
 $('scenes').innerHTML=a.scenes.map(([count],i)=>row([i+1,count,...names.map(name=>fmt(family[name].scenes[i][1]))])).join('');
 const ke=mode==='ke',key=ke?'ke_sim':'rmse';
 series=[model,...names.filter(name=>name!==model)].map(name=>[name,colors[names.indexOf(name)],family[name].curves[key]]);
 if(ke)series.push(['MPM reference','#323334',a.curves.ke_ref]);
 $('title').textContent=ke?'Mean normalized kinetic energy':'Mean position error';
 $('context').textContent=n+' scenes · '+(short?'20-step resets':'300 continuous steps')+' · 2.5 ms per step';
 $('legend').innerHTML=series.map(([name,color],i)=>'<span><i style="border-color:'+color+';border-top-style:'+['solid','dashed','dotted','dashed'][i]+'"></i>'+name+'</span>').join('');
 $('note').textContent=ke?'Each energy curve is divided by that scene’s reference peak before averaging.':'The chart starts with the first prediction. Move the slider to inspect individual steps.';
 draw();
}
function draw(){
 const svg=$('chart'),w=Math.max(340,svg.clientWidth),h=260,left=55,right=w-14,base=h-32;
 const peak=Math.max(...series.flatMap(s=>s[2])),unit=10**Math.floor(Math.log10(peak||1)-1);
 const top=Math.ceil((peak||1)/unit/4)*unit*4;
 box={left,right,w};scale=i=>left+i*(right-left)/299;
 let lines='';
 for(let j=0;j<=4;j++){
 const y=base-j*(base-15)/4;
 lines+='<path stroke="#d9e4e8" d="M'+left+' '+y+'H'+right+'"/><text x="'+(left-7)+'" y="'+(y+4)+'" text-anchor="end">'+Number((top*j/4).toPrecision(3))+'</text>';
 }
 for(const i of [1,75,150,225,300])lines+='<text y="'+(h-10)+'" text-anchor="middle" x="'+scale(i-1)+'">'+i+'</text>';
 for(let i=series.length-1;i>=0;i--){
 const [,color,values]=series[i];
 lines+='<polyline fill="none" stroke="'+color+'" stroke-width="'+(i===0?3:2)+'" stroke-dasharray="'+['none','7 4','2 3','11 4 2 4'][i]+'" points="'+values.map((v,k)=>scale(k)+','+(base-v/top*(base-15))).join(' ')+'"/>';
 }
 svg.setAttribute('viewBox','0 0 '+w+' '+h);
 svg.innerHTML='<g fill="#536773" font-size="12">'+lines+'</g><path id="cursor" stroke="#172f40"/>';
 inspect();
}
function inspect(){
 const n=Number(step.value);
 $('cursor').setAttribute('d','M'+scale(n-1)+' 12V228');
 $('readout').innerHTML='<b>Step '+n+' · '+(task==='2-short'?('window '+(1+Math.floor((n-1)/20))+' · step '+(1+(n-1)%20)):n*2.5+' ms')+'</b>'+series.map(([name,color,v])=>'<span style="color:'+color+'">'+name+' &nbsp;'+fmt(v[n-1])+'</span>').join('');
}
$('chart').onpointermove=e=>{
 const r=e.currentTarget.getBoundingClientRect(),x=(e.clientX-r.left)*box.w/r.width;
 step.value=Math.round(1+299*(x-box.left)/(box.right-box.left));inspect();
};
backend.onchange=refresh;step.oninput=inspect;
for(const b of $('tasks').children)b.onclick=()=>{task=b.value;refresh()};
for(const b of $('modes').children)b.onclick=()=>{mode=b.value;refresh()};
window.onresize=draw;refresh();
</script></body></html>"""


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    runs = collect(args.root)
    payload = json.dumps(runs, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    args.out.write_text(PAGE.replace("__SOURCE__", PAPER["source"]).replace("__DATA__", payload),
                        encoding="utf8")
    print("Generated", args.out, "for", ", ".join(runs))


if __name__ == "__main__":
    main()
