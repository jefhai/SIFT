'use strict';
// Reconcile all eight traces against double precision CPU outputs.
// No packages required. The input files have numeric fields and no quoted delimiters.
const fs=require('node:fs'),path=require('node:path');
const read=name=>fs.readFileSync(path.join(__dirname,name),'utf8');
const requireOk=(ok,msg)=>{if(!ok)throw Error(msg)};
function table(name){
 const [header,...rows]=read(name).trim().split(/\r?\n/);
 const fields=header.split(',');
 return rows.map(s=>{
   const a=s.split(',');requireOk(a.length===fields.length,name);
   return Object.fromEntries(fields.map((key,i)=>[key,key==='file'?a[i]:Number(a[i])]));
 });
}
const key=row=>row.file+':'+row.frame;
const rows=table('gpu.csv');
const traces=Object.fromEntries([...new Set(rows.map(r=>r.file))].map(t=>[t,table('../reference/data/'+t+'.csv')]));
requireOk(Object.keys(traces).length===8 && rows.length===512 && new Set(rows.map(key)).size===512,'Incomplete replay');
const output=['model,peak_normalized_cpu_error,mae_fn_mN,mae_ft_mN,rmse_fn_mN,rmse_ft_mN,stationary_mae_ft_mN,torque_a_mae_uNm,tensile,beyond_cone,projected_mae_fn_mN,projected_mae_ft_mN'];
for(const [model,dir] of Object.entries({law:null,gru:'gru',examm:'evolution',short:'short'})){
 const cpu=dir?new Map(table('../'+dir+'/test.csv').map(r=>[key(r),r])):null;
 let delta=0,normal=0,shear=0,rn=0,rt=0,still=0,count=0,torque=0,tensile=0,violations=0,cn=0,ct=0;
 for(const row of rows){
    const ref=traces[row.file][row.frame],p=cpu?cpu.get(key(row)):ref;
    const n=row[model+'_fn'],t=row[model+'_ft'];
    requireOk(Math.abs(p.fn-ref.fn)+Math.abs(p.ft-ref.ft)<1e-8,'Misaligned target');
    delta=Math.max(delta,Math.abs(n-(cpu?p.pred_fn:ref.fn)),Math.abs(t-(cpu?p.pred_ft:ref.ft)));
    const dn=32*(n-ref.fn),dt=32*(t-ref.ft);
    normal+=Math.abs(dn);shear+=Math.abs(dt);rn+=dn*dn;rt+=dt*dt;
    torque+=Math.abs(dt)*(ref.ra*1.6-ref.compression*.01);
    if(row.frame>=29&&row.frame<=35){still+=Math.abs(dt);count++;}
    const nc=Math.max(0,n),cap=nc*ref.mu,tc=Math.max(-cap,Math.min(cap,t));
    if(n<0)tensile++;if(Math.abs(t)>cap+1e-7)violations++;
    cn+=Math.abs(nc-ref.fn)*32;ct+=Math.abs(tc-ref.ft)*32;
 }
 const l=rows.length;
 requireOk(count===56 && delta<0.00001,'CPU mismatch '+model+' '+delta);
 output.push([model,delta,normal/l,shear/l,Math.sqrt(rn/l),Math.sqrt(rt/l),still/count,torque/l,tensile,violations,cn/l,ct/l].join(','));
}
console.log(output.join('\n'));
fs.writeFileSync(path.join(__dirname,'metrics.csv'),output.join('\n')+'\n');
