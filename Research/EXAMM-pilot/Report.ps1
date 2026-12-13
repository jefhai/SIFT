param([string]$Folder = "$PSScriptRoot/results")
$ErrorActionPreference='Stop'
$rows = Import-Csv -LiteralPath "$Folder/test.csv"
if ($rows.Count -ne 408) {throw 'Expected two full test trajectories.'}
function Convert-MassNumber([string]$Value){
    return [double]::Parse($Value,[Globalization.CultureInfo]::InvariantCulture)
}
$series = foreach($r in $rows){
    $f=[int]$r.frame
    $drain=if($r.trajectory -eq 'test12'){ $f -ge 74 -and $f+6 -le 144 }else{ $f -ge 80 -and $f+6 -le 148 }
    [ordered]@{
      bars=[int]$r.trajectory.Substring(4)
      frame=$f
      obs=(Convert-MassNumber $r.future_g)
      prediction=(Convert-MassNumber $r.full_history_g)
      stay=(Convert-MassNumber $r.current_g)
      drain=$drain
    }
}
$data = ConvertTo-Json -Depth 3 -Compress -InputObject $series
$page = @'
<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sift · 100 ms forecasts</title>
<style>
*{box-sizing:border-box}body{background:#edeee7;color:#17383a;font:16px/1.5 "Segoe UI",sans-serif;margin:0}
main{width:min(1060px,94%);margin:3em auto}header{display:flex;gap:1rem;align-items:center;justify-content:space-between;flex-wrap:wrap}
h1{font-size:clamp(27px,4vw,42px);margin:.1em 0;letter-spacing:-1px}h2{margin:0;font-size:20px}
.sub{color:#516663}small{font: bold 14px Consolas,monospace;letter-spacing:1.6px}
section{border-radius:20px;background:#fffef9;padding:23px;margin:20px 0}
button{border:none;background:#e1e7df;color:#153535;padding:11px 18px;border-radius:20px;font:600 16px "Segoe UI";cursor:pointer}
button[aria-pressed=true]{color:white;background:#1d5956}button:focus-visible{outline:3px solid #ea7245}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:14px;margin:16px 0}
.stats div{padding:12px 16px;border-left:3px solid #185a56;background:#f3f5ef}.stats div:nth-child(2){border-color:#d45429}.stats div:nth-child(3){border-color:#828b94}
strong{font-size:25px;display:block;font-variant-numeric:tabular-nums}
svg{width:100%;display:block}svg text{fill:#52625f;font:15px Consolas,monospace}svg path{fill:none;stroke-width:3;stroke-linejoin:round}
input{width:100%;accent-color:#26706d}p{margin:9px 0}footer{font-size:14px;color:#52625f}#time{font-weight:600}
</style></head><body><main><small>SIFT &nbsp; / &nbsp; GRAIN &nbsp; + &nbsp; EXAMM</small>
<header><h1>How much litter will be in the scoop?</h1><div><button id="a">12 slats</button> <button id="b">19 slats</button></div></header>
<p class="sub">A 100 ms forecast on two held-out GPU simulations. Each run tracked 1,850,398 grains. The target is mass inside a rectangular region moving with the scoop, including buried grains.</p>
<section><h2 id="title"></h2><p id="detail" class="sub"></p>
<svg id="plot" viewBox="0 0 960 350" role="img" aria-label="Observed, predicted and unchanged mass in grams at the forecast time. Shading marks the stationary drain interval."></svg>
<label for="cursor" id="time"></label><input id="cursor" type="range" min="0" max="203" value="50" aria-label="Slide forecast time">
<div class="stats"><div>GPU observation<strong id="obs"></strong></div><div>EXAMM forecast<strong id="prediction"></strong></div><div>Assume no change<strong id="stay"></strong></div></div></section>
<section><h2>Where the forecast helps</h2><p id="all"></p><p id="drain"></p>
<p>Shading shows forecasts whose full 100 ms span fell between the end of the lift and the start of tipping. The predictions use the history available at each forecast. Negative values are shown as measured.</p></section>
<footer>Offline experiment · 60 samples per simulated second · one dry bentonite packing · no physical scoop measurements or live model control</footer>
</main>
<script>
const data=__DATA__, el=id=>document.getElementById(id), x=i=>56+i*880/203, y=g=>295-g*0.44;
const mae=(set,k)=>(set.reduce((s,r)=>s+Math.abs(r[k]-r.obs),0)/set.length).toFixed(2);
function errors(set){return 'EXAMM '+mae(set,'prediction')+' g vs. no change '+mae(set,'stay')+' g.'}
let rows=[];
function inspect(){
 const f=Number(el('cursor').value),row=rows[f];
 el('line').setAttribute('x1',x(f));el('line').setAttribute('x2',x(f));
 el('time').textContent='Forecast made at '+(f/60).toFixed(3)+' s for '+((f+6)/60).toFixed(3)+' s';
 for(const k of ['obs','prediction','stay'])el(k).textContent=row[k].toFixed(2)+' g';
}
function choose(n){
 rows=data.filter(d=>d.bars===n);
 el('a').setAttribute('aria-pressed',n===12);el('b').setAttribute('aria-pressed',n===19);
 el('title').textContent=n+' slats  ·  '+(109/(n+1)-3).toFixed(2)+' mm gap';
 el('detail').textContent='Mean absolute error for this run. '+errors(rows);
 const d=rows.filter(r=>r.drain);
 let svg='<rect y="23" height="288" x="'+x(d[0].frame)+'" width="'+(x(d[d.length-1].frame)-x(d[0].frame))+'" fill="#e5efe7"/>';
 for(let h=0;h<=600;h+=100)svg+='<path d="M56 '+y(h)+'H936" style="stroke:#d8ddd5;stroke-width:1"/><text x="45" y="'+(y(h)+5)+'" text-anchor="end">'+h+'</text>';
 for(let i=0;i<=6;i++){let t=.5+i*.5;svg+='<text x="'+x(t*60-6)+'" y="337" text-anchor="middle">'+t.toFixed(1)+'s</text>'}
 for(const [k,c] of [['stay','#869299'],['obs','#185a56'],['prediction','#d45429']]){
 svg+='<path stroke="'+c+'" '+(k==='stay'?'stroke-dasharray="6 6"':'')+' d="'+rows.map((r,i)=>(i?'L':'M')+x(i)+' '+y(r[k])).join(' ')+'"/>'}
 el('plot').innerHTML=svg+'<line id="line" y1="18" y2="315" stroke="#1b3838" stroke-dasharray="3,3"/>';
 inspect();
}
el('all').textContent='Across all 408 forecast pairs, mean absolute error was lower with the model. '+errors(data);
el('drain').textContent='During stationary drainage the simpler forecast won. '+errors(data.filter(r=>r.drain));
el('a').onclick=()=>choose(12);el('b').onclick=()=>choose(19);el('cursor').oninput=inspect;
el('plot').onpointermove=e=>{const b=el('plot').getBoundingClientRect();el('cursor').value=Math.round(((e.clientX-b.left)/b.width*960-56)*203/880);inspect()};
choose(12);
</script></body></html>
'@
Set-Content -LiteralPath "$Folder/Comparison.html" -Value $page.Replace('__DATA__',$data) -Encoding utf8
