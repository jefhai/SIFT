// Package the measured plane cuts and validated diagnostics for offline viewing.
'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const out=process.argv[2];
if(!out)throw Error('Usage: node Report.cjs RESULTS_DIR');
const read=file=>fs.readFileSync(path.join(out,file),'utf8');
function csv(file){
    const [first,...lines]=read(file+'.csv').trim().split(/\r?\n/);
    const keys=first.split(',');
    return lines.map(line=>{
        const cells=line.split(',');
        assert.equal(cells.length,keys.length,file);
        return Object.fromEntries(keys.map((k,i)=>[k,isNaN(+cells[i])?cells[i]:+cells[i]]));
    });
}
const modes=['baseline','spin','project','reset'];
const frames=csv('frames'),trace=csv('trace'),geometry=csv('geometry');
const slices=JSON.parse(read('slices.json'));
const digs=csv('dig');
assert.equal(digs.length,4);
for(const mode of modes){
    const g=geometry.find(r=>r.snapshot===mode+'-74');
    const d=digs.find(r=>r.snapshot===g.snapshot);
    assert.equal(d.pairs,g.overlapping_pairs);
    assert.equal(d.over_50pct,g.over_50pct);
    assert(d.severe_rear_3mm+d.severe_rear_3to10mm<=d.over_50pct&&d.severe_rear_3mm<=d.near_rear_3mm);
}
const paths=[...new Set(frames.map(f=>f.path))];
const end=frames.filter(f=>f.frame===244);
assert.equal(frames.length,8*end.length);
for(const f of end){
    const rows=frames.filter(r=>r.run===f.run);
    assert.equal(rows.length,8);
    f.gpu=rows.reduce((a,r)=>a+r.gpu_ms,0)/1000;
    f.overflow=rows.reduce((a,r)=>a+r.overflow,0);
}
const audits=[];
assert.equal(trace.length,1952*paths.length);
for(const p of paths){
    const rows=trace.filter(r=>r.path===p);
    assert.equal(rows.length,1952);
    let prev=0;
    for(const [i,r] of rows.entries()){
        assert.equal(r.step,i+1);
        assert.equal(r.frame,Math.floor(i/8)+1);
        assert.equal(r.matches+r.first+r.reentered+r.wake_resets,r.visits);
        assert.equal(r.matches+r.wake_resets+r.departed,prev);
        assert(r.fold_resets+r.nonzero_springs<=r.matches&&r.changed_order<=r.matches);
        assert(r.above44um<=r.visits&&r.peak_um<3200);
        assert.equal(r.mismatches,0);
        prev=r.visits;
    }
    const stats={path:p,max_age:Math.max(...rows.map(r=>r.max_age))};
    for(const k of 'visits matches first reentered wake_resets fold_resets departed changed_order nonzero_springs above44um mismatches'.split(' ')){
        stats[k]=rows.reduce((a,r)=>a+r[k],0);
    }
    audits.push(stats);
}
console.table(audits);
assert.equal(geometry.length,17);
for(const key of ['Bed',...modes.flatMap(m=>[74,101,184,244].map(f=>m+'-'+f))]){
    const s=geometry.find(r=>r.snapshot===key);
    assert(s&&s.grains===1850398&&s.over_50pct<=s.over_9pct&&s.over_9pct<=s.overlapping_pairs);
    assert(s.p50_overlap_um<=s.p95_overlap_um&&s.p95_overlap_um<=s.p99_overlap_um&&s.p99_overlap_um<=s.max_overlap_um);
    const cut=Buffer.from(slices[key],'base64');
    assert(cut.length>0&&cut.length%8===0);
    for(let i=0;i<cut.length;i+=8){
        assert(cut.readUInt16LE(i)<=35000&&cut.readUInt16LE(i+4)<=1532&&cut.readUInt16LE(i+6)<=10000);
    }
}
let prefix;
const refs=[];
for(const t of [100,300]){
    const runs=csv('ref'+t+'/summary'),history=csv('ref'+t+'/history');
    assert.equal(runs.length,6);
    assert.equal(history.length,t*6);
    for(const r of runs){
        assert.equal(r.first_pairs+r.recontacts-r.losses,r.final_pairs);
        assert.equal(r.dt_us*r.steps,t*1000);
        assert.equal(r.grains,80);
        assert.equal(r.quiet,Number(r.tail_rms_mm_s<1&&r.tail_spin_rad_s<1));
        refs.push({...r,t});
    }
    for(const f of history)assert.equal(f.pairs,f.first_pairs+f.recontacts-f.losses);
    if(prefix)assert.deepEqual(history.filter(r=>r.time_ms<=100),prefix);
    prefix=history;
}
assert(read('rotation.txt').includes('PASS transport'));
const data=JSON.stringify({slices,geometry,digs,audits,paths,end,refs}).replaceAll('<','\\u003c');
const html=fs.readFileSync(path.join(__dirname,'View.html'),'utf8');
assert(html.includes('/*DATA*/null'));
fs.writeFileSync(path.join(out,'Comparison.html'),html.replace('/*DATA*/null',()=>data));
console.log(end.length,'runs,',geometry.length,'cuts,',trace.length,'steps and',refs.length,'reference runs checked.');
