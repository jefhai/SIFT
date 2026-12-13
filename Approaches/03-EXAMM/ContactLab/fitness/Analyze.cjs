'use strict';
// Diagnostics only. No training, selection or weight changes happen here.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const dir=path.resolve(process.argv[2]),read=f=>fs.readFileSync(path.join(dir,f),'utf8').trim();
function csv(f){
 const [header,...rows]=read(f).split(/\r?\n/),keys=header.split(',');
 return rows.map(line=>{
   const cells=line.split(',');assert.equal(cells.length,keys.length);
   return Object.fromEntries(cells.map((v,i)=>[keys[i],v===''?null:isFinite(+v)?+v:v]));
 });
}
const sum=(r,k)=>r.reduce((s,i)=>s+i[k],0),avg=(r,k)=>sum(r,k)/r.length;
const minRow=(r,f)=>r.reduce((a,b)=>f(b)<f(a)?b:a);
const audit=JSON.parse(read('audit.json')),summary=csv('summary.csv'),held=csv('heldout.csv'),impacts=csv('impacts.csv');
const sustained=csv('sustained.csv');
assert(audit.verified);
const ablation=['run,omitted,winner,reranked_winner,changed_top,order_reversals'];
for(const s of summary){
 const rows=csv(s.run+'/candidates.csv').filter(c=>c.gpu_error<.001);
 const best=minRow(rows,r=>r.combined).id;
 const values={force:r=>1000*r.validation_mse,energy:r=>2.5*r.energy+2*r.gains/12,
   penetration:r=>2*r.penetration,stability:r=>2*r.stability,device:r=>.04*Math.min(40,r.gpu_us)};
 for(const [term,penalty] of Object.entries(values)){
    const scores=rows.map(r=>r.combined-penalty(r));
    let reversed=0;
    for(let i=0;i<rows.length;i++)for(let j=0;j<i;j++){
      const a=rows[i].combined-rows[j].combined,b=scores[i]-scores[j];
      if(Math.abs(a)>1e-10&&Math.abs(b)>1e-10&&a*b<0)reversed++;
    }
    const newBest=minRow(rows,r=>r.combined-penalty(r)).id;
    ablation.push([s.run,term,best,newBest,+(best!==newBest),reversed].join(','));
 }
}
fs.writeFileSync(path.join(dir,'sensitivity.csv'),ablation.join('\n')+'\n');
for(const s of held){
 const hits=impacts.filter(h=>h.run===s.run&&h.split===s.split);
 assert.equal(hits.length,128);assert.equal(new Set(hits.map(h=>h.case)).size,128);
 assert.equal(128-sum(hits,'separated'),s.failures);
 assert.equal(hits.filter(h=>h.separated&&h.ratio>1.000001).length,s.gains);
 assert(Math.abs(Math.max(...hits.map(h=>h.peak_um))-s.peak_um)<1e-6);
 const sub=sustained.filter(t=>t.model===s.run);
 if(summary.some(x=>x.run===s.run)){
   assert.equal(sub.length,48);
   assert(s.gpu_us>0);
 }
}
const report={};
for(const mode of ['force','physics']){
 const trials=summary.filter(s=>s.mode===mode),names=trials.map(t=>t.run);
 const load=sustained.filter(t=>names.includes(t.model));
 const out=report[mode]={trial_seconds:sum(trials,'seconds'),sustained:{settled:sum(load,'settled'),total:load.length,failed:sum(load,'failed')}};
 for(const split of [1,2]){
   const r=held.filter(h=>names.includes(h.run)&&h.split===split);
   assert.equal(r.length,trials.length);
   const data=out[split===1?'fresh':'original']={cases:sum(r,'cases'),failures:sum(r,'failures'),gains:sum(r,'gains')};
   for(const k of ['energy','penetration','stability','velocity_error','spin_error','force_mae_mN','shear_mae_mN','gpu_us','state_bytes','parameters'])data['mean_'+k]=avg(r,k);
   data.max_exit_ratio=Math.max(...r.map(x=>x.worst_ratio));
   data.max_peak_um=Math.max(...r.map(x=>x.peak_um));
 }
}
fs.writeFileSync(path.join(dir,'comparison.json'),JSON.stringify(report,null,2)+'\n');
console.log(JSON.stringify(report));
