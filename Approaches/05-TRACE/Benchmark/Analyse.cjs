// Node 18+. Verify the DLL comparison and aggregate matched trajectories.
'use strict';
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const args=process.argv.slice(2),csvOnly=args[1]==='--csv-only';
if(args.length!==(csvOnly?2:1))throw Error('Usage: node Analyse.cjs RESULTS_DIR [--csv-only]');
const location=file=>path.join(args[0],file);
const N=1850398,mass=8.357806876919;
const policy=new Map([['baseline',-1],['trace',0],['examm3',0],['trace-half',1],['examm3-half',1]]);
const paths=['straight','tilt','reverse'];
const check=(ok,message)=>{if(!ok)throw Error(message);};
const close=(x,y)=>Math.abs(x-y)<=1e-9*Math.max(1,Math.abs(y));
const count=(x,limit=Number.MAX_SAFE_INTEGER)=>Number.isSafeInteger(x)&&x>=0&&x<=limit;
const sum=(a,key)=>a.reduce((s,r)=>s+r[key],0);
const avg=(a,key)=>sum(a,key)/a.length;
const strings=new Set(['run','mode','path','snapshot']);
function read(file,schema){
    const [header,...lines]=fs.readFileSync(location(file),'utf8').replace(/^\uFEFF/,'').trimEnd().split(/\r?\n/);
    check(header===schema&&lines.length,file+' missing observations or unexpected header');
    const names=header.split(',');
    return lines.map((line,i)=>{
        const fields=line.split(','),at=file+' line '+(i+2);
        check(fields.length===names.length,at+' bad column count');
        return Object.fromEntries(names.map((name,j)=>{
            const v=fields[j];
            if(strings.has(name))return [name,v];
            check(v.trim()!==''&&Number.isFinite(+v)&&(+v>=0||name==='substeps'),at+' invalid '+name);
            return [name,+v];
        }));
    });
}
function write(file,rows){
    if(!rows.length)return;
    const keys=Object.keys(rows[0]);
    const display=v=>typeof v==='number'?Number(v.toPrecision(12)):v;
    const lines=rows.map(r=>keys.map(k=>display(r[k])).join(','));
    fs.writeFileSync(location(file),keys.join(',')+'\n'+lines.join('\n')+'\n');
}
const plan=read('plan.csv','run,mode,path,repeat,last_frame,substeps');
const frames=read('frames.csv','run,mode,path,repeat,frame,grains,mass_kg,mean_mm,com_mm,top_mm,above75,'+
    'step_rms_mm,step_over_01,hold_rms_mm,hold_over_01,hold_max_mm,bed_rms_mm,bed_over_01,'+
    'zone_g,forecast_g,samples,passes,waits,evaluations,retained,sliding,overflow,gpu_ms');
const timings=read('timings.csv','run,frame,gpu_ms,zone_g,forecast_g,samples,passes,waits,evaluations,retained,sliding,overflow');
const modes=[...new Set(plan.map(t=>t.mode))];
const repeats=Math.max(...plan.map(t=>t.repeat)),numPaths=1+Math.max(...plan.map(t=>paths.indexOf(t.path)));
const last=plan[0].last_frame;
const targets=[12,42,74,101,164,184,243,244].filter(f=>f<last).concat(last);
check(count(last,244)&&last>=1&&count(repeats,20)&&plan.length===modes.length*numPaths*repeats,'Invalid plan dimensions');
check(frames.length===plan.length*targets.length&&timings.length===plan.length*last,'Incomplete frame or timing table');
const geo=new Map();
if(fs.existsSync(location('geometry.csv'))){
    const raw=read('geometry.csv','snapshot,grains,overlapping_pairs,mean_overlap_um,p50_overlap_um,p95_overlap_um,'+
        'p99_overlap_um,max_overlap_um,max_overlap_fraction,over_44um,over_9pct,over_50pct,mean_degree,max_degree,grains_with_overlap');
    for(const r of raw){
        check(!geo.has(r.snapshot)&&r.grains===N&&r.over_50pct<=r.over_9pct&&r.over_9pct<=r.overlapping_pairs&&
              r.over_44um<=r.overlapping_pairs&&r.max_overlap_fraction<=1&&r.p50_overlap_um<=r.p95_overlap_um&&
              r.p95_overlap_um<=r.p99_overlap_um&&r.p99_overlap_um<=r.max_overlap_um&&
              close(r.mean_degree,2*r.overlapping_pairs/N),'Invalid geometry '+r.snapshot);
        geo.set(r.snapshot,r);
    }
}

const hashes=[],radii=new Float32Array(N);
let snapshots=0;
function verifyCapture(r){
    const name=r.run+'-'+r.frame;
    ++snapshots;
    if(geo.size)check(geo.has(name),'Missing geometry '+name);
    if(csvOnly)return;
    const raw=fs.readFileSync(location('captures/'+name+'.bin'));
    check(raw.length===16*N,name+' wrong capture size');
    let kg=0,yTotal=0,yMass=0,top=0,high=0;
    for(let i=0;i<N;i++){
        const x=raw.readFloatLE(16*i),y=raw.readFloatLE(16*i+4),z=raw.readFloatLE(16*i+8),a=raw.readFloatLE(16*i+12);
        if(!hashes.length)radii[i]=a;
        if(!(Math.abs(x)<.252&&y>=0&&y<.5&&Math.abs(z)<.177&&a===radii[i]&&a>.00054&&a<.00154))
            throw Error(name+' invalid grain '+i);
        const m=1600*4*Math.PI/3*a*a*a;
        kg+=m;yTotal+=y;yMass+=y*m;top=Math.max(top,y);
        high+=Number(y>Math.fround(.075));
    }
    check(close(kg,r.mass_kg)&&close(top*1000,r.top_mm)&&close(yTotal*1000/N,r.mean_mm)&&
          close(yMass*1000/kg,r.com_mm)&&high===r.above75,name+' capture disagrees with frame statistics');
    hashes.push({snapshot:name,bytes:raw.length,sha256:crypto.createHash('sha256').update(raw).digest('hex')});
}
const seen=new Set(),summary=[];
for(const [i,t] of plan.entries()){
    const run=t.run;
    check(t.substeps===policy.get(t.mode)&&t.last_frame===last&&paths.includes(t.path)&&t.repeat>=1&&
          count(t.repeat,repeats)&&run===t.mode+'-'+t.path+'-'+t.repeat&&!seen.has(run),'Invalid or duplicate run '+run);
    seen.add(run);
    const ticks=timings.slice(i*last,(i+1)*last),counts=['evaluations','retained','sliding','overflow'];
    for(const [j,v] of ticks.entries()){
        const at=run+' frame '+(j+1);
        check(v.run===run&&v.frame===j+1&&v.samples===v.frame&&v.gpu_ms>0&&v.zone_g<8358&&v.forecast_g<=800&&
              count(v.passes)&&count(v.waits)&&(!j||v.passes>=ticks[j-1].passes&&v.waits>=ticks[j-1].waits),
              at+' invalid time or telemetry');
        check(count(v.overflow)&&counts.slice(0,3).every(k=>count(v[k],v.evaluations)),at+' impossible directed counters');
    }
    const rows=frames.slice(i*targets.length,(i+1)*targets.length);
    for(const [j,r] of rows.entries()){
        const at=run+' sample '+targets[j];
        check(r.run===run&&r.mode===t.mode&&r.path===t.path&&r.repeat===t.repeat&&r.frame===targets[j],at+' wrong interval');
        check(r.grains===N&&close(r.mass_kg,mass)&&r.top_mm<500&&r.mean_mm<=r.top_mm&&r.com_mm<=r.top_mm&&
              count(r.above75,N)&&r.hold_rms_mm<=r.hold_max_mm+1e-9,at+' unexpected mass, count or bounds');
        for(const kind of ['step','hold','bed']){
            const n=r[kind+'_over_01'],rms=r[kind+'_rms_mm'];
            check(count(n,N)&&rms+1e-9>=.1*Math.sqrt(n/N),at+' impossible '+kind+' movement count');
        }
        if(r.frame<=184)check(!r.hold_max_mm&&!r.hold_over_01&&!r.hold_rms_mm,at+' premature hold displacement');
        const segment=ticks.slice(j?targets[j-1]:0,r.frame);
        check(counts.every(k=>sum(segment,k)===r[k])&&close(sum(segment,'gpu_ms'),r.gpu_ms)&&
              ['zone_g','forecast_g','samples','passes','waits'].every(k=>segment.at(-1)[k]===r[k]),
              at+' inconsistent interval totals');
        if(r.frame===74||r.frame===244)verifyCapture(r);
    }
    const lift=rows.find(r=>r.frame===101),end=rows.at(-1),hold=end.frame>184?end:null,final=last===244?end:null;
    const sorted=ticks.map(r=>r.gpu_ms).sort((a,b)=>a-b);
    const evaluations=sum(ticks,'evaluations');
    const result={...t,gpu_ms:sum(ticks,'gpu_ms'),mean_gpu_ms:avg(ticks,'gpu_ms'),p95_gpu_ms:sorted[Math.ceil(.95*last)-1],
        peak_zone_g:Math.max(...ticks.map(r=>r.zone_g)),passes:end.passes,waits:end.waits,
        evaluations,retained:sum(ticks,'retained'),sliding:sum(ticks,'sliding'),overflow:sum(ticks,'overflow'),
        retention_pct:evaluations?100*sum(ticks,'retained')/evaluations:null,
        lift_top_mm:lift?.top_mm,lift_above75:lift?.above75,lift_zone_g:lift?.zone_g,
        end_top_mm:end.top_mm,end_above75:end.above75,end_com_mm:end.com_mm,
        bed_rms_mm:end.bed_rms_mm,bed_over_01:end.bed_over_01,hold_rms_mm:hold?.hold_rms_mm,
        hold_over_01:hold?.hold_over_01,hold_max_mm:hold?.hold_max_mm,
        final_step_rms_mm:final?.step_rms_mm,final_step_over_01:final?.step_over_01};
    for(const [prefix,frame] of [['dig',74],['final',244]]){
        const r=geo.get(run+'-'+frame);
        for(const k of ['overlapping_pairs','p99_overlap_um','max_overlap_fraction','over_9pct','over_50pct'])
            result[prefix+'_'+k]=r?.[k];
    }
    summary.push(result);
}
check(!geo.size||geo.size===snapshots,'Unmatched geometry rows');
const comparison=modes.map(mode=>{
    const lines=summary.filter(r=>r.mode===mode),r={mode,runs:lines.length,frames_per_run:last};
    for(const k of Object.keys(lines[0]).slice(Object.keys(plan[0]).length))
        r[k]=lines.every(s=>s[k]!=null)?avg(lines,k):null;
    const baseline=summary.filter(s=>s.mode==='baseline');
    r.gpu_ratio_vs_baseline=baseline.length?r.gpu_ms/avg(baseline,'gpu_ms'):null;
    return r;
});
write('summary.csv',summary);write('comparison.csv',comparison);write('captures.csv',hashes);
console.log('Verified '+summary.length+' runs × '+last+' frames. Captures checked '+hashes.length+', geometry rows '+geo.size+'.');
for(const r of comparison){
    const fmt=v=>v==null?'—':v.toFixed(4);
    console.log(r.mode+' GPU ms/frame '+fmt(r.mean_gpu_ms)+', lift >75 mm '+fmt(r.lift_above75)+
        ', hold RMS mm '+fmt(r.hold_rms_mm)+', final step RMS mm '+fmt(r.final_step_rms_mm)+', mean overflow '+fmt(r.overflow));
}
