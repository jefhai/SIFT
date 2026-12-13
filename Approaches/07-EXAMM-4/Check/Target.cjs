// Read the two order-balanced runs and recompute the 30% time budget.
// This is a screening tool. Passing geometry checks does not prove accuracy.
'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const dirs=process.argv.slice(2);
if(!dirs.length)dirs.push(path.join(__dirname,'target1'),path.join(__dirname,'target2'));
assert(dirs.length>=2&&dirs.length%2===0,'Use paired forward/reverse runs');
function read(dir,file){
    const [key,...rows]=fs.readFileSync(path.join(dir,file),'utf8').trim().split(/\r?\n/);
    const head=key.split(',');
    return rows.map(r=>{
        const cells=r.split(',');
        assert.equal(cells.length,head.length);
        return Object.fromEntries(head.map((k,i)=>[k,i<2?cells[i]:Number(cells[i])]));
    });
}
const trials=[];
for(const [index,dir] of dirs.entries()){
    const measurements=read(dir,'frames.csv'),summary=read(dir,'summary.csv');
    assert.equal(summary.length,4);
    assert.equal(measurements.length,880);
    assert.equal(summary[0].model,index%2===0?'TRACE-Auto':'EXAMM4','Alternate the first model');
    for(const row of summary){
        const f=measurements.filter(t=>t.model===row.model&&t.path===row.path);
        assert(row.grains===1850398&&row.frames===220&&f.length===220&&row.overflow===0);
        assert(row.path==='straight'?row.slats===12:row.path==='tilt'&&row.slats===7);
        assert(f.every((t,i)=>t.frame===i+1&&t.gpu_ms>0&&t.slats===row.slats&&t.overflow===0));
        assert(Math.abs(f.reduce((sum,t)=>sum+t.gpu_ms,0)/f.length-row.mean_gpu_ms)<1e-6);
        assert(row.evaluations>0&&row.retained>0&&row.lift_above75>0);
        if(row.model==='TRACE-Auto')assert(row.passes>0);
        trials.push({...row,times:f.map(t=>t.gpu_ms)});
    }
}
function stats(model,stroke){
    const rows=trials.filter(r=>r.model===model&&r.path===stroke);
    assert.equal(rows.length,dirs.length);
    const avg=k=>rows.reduce((s,r)=>s+r[k],0)/rows.length;
    const times=rows.flatMap(r=>r.times).sort((a,b)=>a-b);
    return {ms:avg('mean_gpu_ms'),p95:times[Math.ceil(.95*times.length)-1],
            depth:avg('dig_p99_um'),severe:avg('dig_over_50pct'),end:avg('end_p99_um'),
            hold:avg('hold_rms_mm'),lift:avg('lift_above75')};
}
console.log('path,runs_each,trace_ms,examm4_ms,target_ms,reduction_pct,trace_p95_ms,examm4_p95_ms,trace_dig_p99_um,examm4_dig_p99_um,trace_severe,examm4_severe,trace_end_p99_um,examm4_end_p99_um,trace_hold_mm,examm4_hold_mm,trace_lift,examm4_lift,time_pass,overlap_pass');
for(const stroke of ['straight','tilt']){
    const a=stats('TRACE-Auto',stroke),b=stats('EXAMM4',stroke);
    const data=[a.ms,b.ms,.70*a.ms,100*(1-b.ms/a.ms),a.p95,b.p95,a.depth,b.depth,a.severe,b.severe,a.end,b.end,a.hold,b.hold,a.lift,b.lift];
    console.log([stroke,dirs.length,...data.map(v=>v.toFixed(4)),b.ms<=.70*a.ms,
                 b.depth<=a.depth&&b.severe<=a.severe&&b.end<=a.end].join(','));
}
