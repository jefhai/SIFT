// Synthetic CPU-only fixtures. These values are never written as observations.
'use strict';
const assert=require('node:assert/strict');
const {tUpper,medianUpper,paired,aggregate}=require('./Score.cjs');
assert(Math.abs(tUpper(1,.05)-6.313751515)<1e-8);
assert(Math.abs(tUpper(2,.05)-2.91998558)<1e-8);
assert(Math.abs(tUpper(10,.05)-1.812461123)<1e-8);
assert.equal(medianUpper([.4,.5,.6,.7,.8],.05/3),null);
assert.equal(medianUpper([.4,.5,.6,.7,.8,.6],.05/3),.8);
const rows=values=>values.map(mean_gpu_ms=>({mean_gpu_ms}));
const spike=paired(rows([4,4,4,4,4,4,4,4,4,4,9,9]),rows(Array(12).fill(10)));
assert(spike.mean_excess_ms<0&&spike.median_ratio_upper>.7);
function fixture(repeats){
    const summary=[],frames=[];
    const order=['TRACE-Auto','EXAMM4','EXAMM5','Analytic','Unsplit'];
    for(let r=1;r<=repeats;r++)for(let p=0;p<3;p++){
        const offset=(p+Math.floor((r-1)/2))%5;
        const names=order.slice(offset).concat(order.slice(0,offset));
        if(r%2===0)names.reverse();
        for(const [i,model] of names.entries()){
            const id={order:i,model,path:['straight','tilt','arc'][p],slats:[12,7,17][p],repeat:r};
            const ms=model==='EXAMM5'?6:10,passes=model==='Unsplit'?0:1;
            summary.push({...id,passes,frames:220,grains:1850398,mass_kg:8.35780687692,
                lift_above75:2,mid_above75:2,end_above75:2,hold_rms_mm:.1,evaluations:440,
                retained:220,sliding:220,overflow:0,dig_over_50pct:1,dig_pairs:10,dig_mean_um:1,dig_p99_um:2,
                end_over_50pct:0,end_pairs:10,end_mean_um:.5,end_p99_um:1,mean_gpu_ms:ms,p95_gpu_ms:ms,
                simulated_s_per_gpu_s:1000/(60*ms)});
            for(let frame=1;frame<=220;frame++)frames.push({...id,frame,passes,gpu_ms:ms,
                above75:2,evaluations:2,retained:1,sliding:1,overflow:0,mean_y_mm:25.32});
        }
    }
    return {summary,frames};
}
const full=fixture(12),run=()=>aggregate(full.summary,full.frames);
const result=run();
assert(result.decision.geometry_pass_all_paths&&result.decision.timing_pass_all_paths);
const row=full.summary.find(r=>r.model==='EXAMM5');
row.end_p99_um=2;
assert.equal(run().decision.geometry_pass_all_paths,false);
row.end_p99_um=1;
row.overflow=1;
assert.throws(run);
const sample=full.frames.find(r=>r.path===row.path&&r.model===row.model&&r.repeat===row.repeat);
sample.overflow=1;
assert.equal(run().decision.timing_pass_all_paths,false);
const small=fixture(2),screen=()=>aggregate(small.summary,small.frames);
assert(!screen().decision.enough_blocks&&!screen().decision.timing_pass_all_paths);
small.summary[1].order=3;assert.throws(screen);small.summary[1].order=1;
small.frames[0].gpu_ms=.01;assert.throws(screen);small.frames[0].gpu_ms=10;
small.frames[100].mean_y_mm=8.69;assert.throws(screen,/collapsed bed/);
delete small.frames[100].mean_y_mm;assert.throws(screen,/Missing height/);
small.frames[100].mean_y_mm=25.32;
small.frames.pop();assert.throws(screen);
console.log('PASS CPU scoring, confidence, missing frame, order, overflow, geometry and timing integrity checks.');
