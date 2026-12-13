// Offline results. Regenerate only from a completed, verified audit.
'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const root=path.resolve(process.argv[2]||path.join(__dirname,'results'));
const table=(file)=>{
    const [head,...lines]=fs.readFileSync(path.join(root,file+'.csv'),'utf8').trim().split(/\r?\n/);
    const fields=head.split(',');
    return lines.map((line,i)=>{
        const cells=line.split(',');
        assert.equal(cells.length,fields.length,file+' row '+(i+2));
        return Object.fromEntries(cells.map((v,j)=>[fields[j],v===''?null:
            ['run','model','bank','status','phase','mode','sha256','fixture'].includes(fields[j])?v:
            (assert(Number.isFinite(+v),file+' '+fields[j]),+v)]));
    });
};
const held=table('heldout'),loads=table('loads'),gpu=table('gpu_loads'),layers=table('columns'),
      pockets=table('pockets'),shear=table('inclines'),bed=table('bed'),runs=table('summary');
const sum=(a,k)=>a.reduce((s,x)=>s+x[k],0);
const ordered=['stick','slope','direct','physics','flat205','analytic'];
const holds=table('creep');
const holdNames=['analytic',...runs.filter(r=>r.mode==='slope').map(r=>'stick-'+r.seed)];
assert.equal(holds.length,holdNames.length*6);
for(const run of holdNames){
    for(const fixture of ['pocket','squeeze']){
        const cases=holds.filter(h=>h.run===run&&h.fixture===fixture);
        assert.deepEqual(cases.map(h=>h.case),[0,1,2]);
        for(const h of cases){
            assert([0,1].includes(h.settled));
            if(h.status==='ok')assert(h.seconds===2&&h.drift_nm!==null&&Math.abs(1000*(h.late_um-h.early_um)-h.drift_nm)<1e-6);
            if(h.settled)assert(h.status==='ok'&&h.error_rel<=.1);
            if(run==='analytic')assert.equal(h.settled,1);
        }
    }
}
const keys=held.map(a=>a.run);
assert.equal(new Set(keys).size,keys.length);
const expected=['analytic','flat205','physics-3037','physics-5167','physics-7919',
    ...runs.map(r=>r.run),...runs.filter(r=>r.mode==='slope').map(r=>'stick-'+r.seed)];
assert.deepEqual([...expected].sort(),[...keys].sort());
for(const [rows,n] of [[loads,104],[gpu,104],[layers,45],[pockets,12],[shear,15],[bed,1]]){
    assert.equal(rows.length,n*(keys.length-(rows===gpu?2:0)));
}
const rows=held.map(h=>{
    const run=h.run,arm=run.split('-')[0],neural=run.includes('-');
    const get=(a,n)=>{
        const rows=a.filter(x=>(x.run||x.model)===run);
        assert.equal(rows.length,n,run);
        return rows;
    };
    assert.equal(h.cases,128);
    if(neural)assert(h.gpu_us>0&&h.gpu_error<.001);
    const a=get(loads,104),g=get(gpu,neural?104:0),c=get(layers,45),p=get(pockets,12),s=get(shear,15),b=get(bed,1)[0];
    assert.equal(b.grains,28);
    assert.equal(new Set(s.map(r=>r.case)).size,15);
    assert(s.every(r=>[0,1].includes(r.settled)&&(!r.settled||r.status==='ok'&&r.tail_sliding_fraction===0&&
        r.tail_share_rmse<=.1&&r.tail_normal_rmse<=.1&&r.tail_drop_rmse<=.1)));
    const old=a.slice(0,48),deep=a.slice(48);
    let mismatch=0;
    a.forEach((x,i)=>{
        assert.equal(x.bank,i<48?'legacy':'depth');
        assert.equal(x.case,i<48?i:i-48);
        assert.equal(x.failed,+(x.steps!==8000));
        if(i>=48){
            const r=x.diameter_mm*.0005,area=Math.PI*r*r;
            const load=9.80665*area*(1600*4*r/3+.96*x.depth_mm)*1000;
            assert(Math.abs(load-x.load_mN)<1e-9);
        }
        assert.equal(x.settled,+(!x.failed&&x.tail_open_fraction===0&&x.tail_rmse_rel<=.1&&x.tail_vrms_rel<=.05));
        if(!neural)return;
        const y=g[i];
        assert(y.bank===x.bank&&y.case===x.case);
        assert.equal(y.settled,+(y.steps===8000&&y.gaps===0&&y.rmse_rel<=.1&&y.speed_rel<=.05));
        mismatch+=x.settled!==y.settled;
    });
    if(run==='analytic')assert.equal(sum(a,'settled')+sum(c,'settled')+sum(s,'settled'),164);
    const rank=runs.find(r=>r.run===run.replace('stick-','slope-'));
    return {run,arm,id:rank?.best_id||null,legacy:sum(old,'settled'),depth:sum(deep,'settled'),
        columns:sum(c,'settled'),friction:sum(s,'settled'),
        pockets:p.filter(x=>x.status==='ok'&&x.tail_all_three===1&&x.tail_residual<=.05&&x.tail_speed_mm_s<=.1).length,
        gpu_agree:neural?104-mismatch:null,gains:h.gains,failures:h.failures,energy:h.energy,penetration:h.penetration,
        gpu_us:h.gpu_us,state_bytes:h.state_bytes,early_nJ:b.early_ke_nJ,late_nJ:b.late_ke_nJ,
        floor_ratio:b.late_floor_weight_ratio,bed_status:b.status,escapes:b.escapes,bed_peak_ratio:b.peak_overlap_radius_ratio,
        force_mae:h.force_mae_mN,shear_mae:h.shear_mae_mN};
}).sort((a,b)=>ordered.indexOf(a.arm)-ordered.indexOf(b.arm)||a.run.localeCompare(b.run));
const result=[Object.keys(rows[0]).join(','),...rows.map(r=>Object.values(r).join(','))].join('\n')+'\n';
fs.writeFileSync(path.join(root,'comparison.csv'),result);
const data={rows,layers,holds,loads:loads.filter(x=>x.bank==='depth').map(x=>[x.run,x.depth_mm,x.diameter_mm,x.settled,x.tail_rmse_rel]),
    count:sum(runs,'candidates')};
const html=fs.readFileSync(path.join(__dirname,'View.html'),'utf8').replace('/*RESULTS*/null',()=>JSON.stringify(data).replaceAll('<','\\u003c'));
fs.writeFileSync(path.join(root,'Comparison.html'),html);
console.log(result.split('\n').map(line=>line.split(',').slice(0,11).join(',')).join('\n'));
