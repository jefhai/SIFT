// From the ContactLab folder run node Report.cjs to create the offline report.
const fs=require('node:fs'), path=require('node:path');
const read=f=>fs.readFileSync(path.resolve(__dirname,f),'utf8').trim();
function csv(f){
 const [h,...lines]=read(f).split(/\r?\n/);const keys=h.split(',');
 return lines.map(s=>Object.fromEntries(s.split(',').map((v,i)=>[keys[i],Number.isFinite(+v)?+v:v])));
}
const test=csv('gpu/gpu.csv');
const labels=['Analytical','EXAMM 955','GRU','Analytical normal + EXAMM 955','Analytical normal + GRU','EXAMM 965','Analytical normal + EXAMM 965','Guarded EXAMM 965 hybrid'];
const keys=['analytic','examm','gru','analytic_n_examm_t','analytic_n_gru_t','short','analytic_n_short_t','analytic_n_short_t_slide'];
const modes=csv('rollout/summary.csv').filter(t=>t.band==='all');
const impacts=csv('rollout/impacts.csv');
const byMode=keys.map((k,i)=>{
 const m=modes.find(t=>t.method===k);const a=impacts.filter(t=>t.method===k);
 if(!m||a.length!==128||a.filter(x=>!x.separated).length!==m.timeouts)throw Error('Wrong impacts '+k);
 return [labels[i],m.timeouts,m.energy_gains,m.mean_velocity_error_m_s*1000,a.map(t=>[t.id,t.separated,t.energy_ratio,t.peak_overlap_um])];
});
const samples=Array.from({length:8},(_,i)=>{
 const name='test0'+(i+1), inRows=csv('reference/data/'+name+'.csv');
 const pred=test.filter(r=>r.file===name);
 if(inRows.length!==64||pred.length!==64)throw Error('Bad trace');
 return pred.map((r,f)=>[inRows[f].vt*1000,32*r.ft,32*r.examm_ft,32*r.short_ft,32*r.gru_ft]);
});
for(let i=0;i<8;i+=2)for(let f=29;f<=35;f++)if(samples[i][f][0]||samples[i+1][f][0]||Math.abs(samples[i][f][1]+samples[i+1][f][1])>1e-6)throw Error('Bad match');
const html=read('Report.template.html').replace('/*TRACES*/',JSON.stringify(samples)).replace('/*IMPACTS*/',JSON.stringify(byMode));
const script=html.split('<script>')[1].split('</script>')[0];
new Function(script);
fs.writeFileSync(path.join(__dirname,'Comparison.html'),html);
console.log('8 histories x 64 samples, 8 solvers x 128 impacts. JS checked.');
