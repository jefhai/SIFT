// No npm packages or graphics API. The unit of replication is a reversed pair
// of whole trials. Timing frames within a dig are strongly correlated.
'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const models=['TRACE-Auto','EXAMM4','EXAMM5','Analytic','Unsplit'];
const paths=['straight','tilt','arc'],slats=[12,7,17],N=1850398,F=220,goal=.70;
const sum=a=>a.reduce((s,x)=>s+x,0),avg=a=>sum(a)/a.length;
const p95=a=>a.slice().sort((a,b)=>a-b)[Math.ceil(.95*a.length)-1];
const approx=(x,y)=>assert(Math.abs(x-y)<=1e-8*Math.max(1,Math.abs(x)),'Mismatch '+x+' versus '+y);
function read(dir,file){
    const [first,...rows]=fs.readFileSync(path.join(dir,file),'utf8').trim().split(/\r?\n/);
    const columns=first.split(',');
    assert.equal(new Set(columns).size,columns.length);
    return rows.map((r,i)=>{
        const values=r.split(',');
        assert.equal(values.length,columns.length,'Incomplete '+file+' line '+(i+2));
        return Object.fromEntries(columns.map((k,j)=>{
            if(k==='path'||k==='model')return [k,values[j]];
            if(k==='mid_dy_mm'&&!values[j])return [k,null];
            assert(values[j].trim()&&Number.isFinite(+values[j]),'Invalid '+k);
            return [k,+values[j]];
        }));
    });
}
function csv(rows){
    const fields=Object.keys(rows[0]);
    return [fields.join(','),...rows.map(row=>fields.map(key=>row[key]??'').join(','))].join('\n')+'\n';
}
// Student t=√df tan(x) transforms the unnormalized density to cos(x)^(df-1).
function tUpper(df,alpha){
    function integral(n,x){
        if(n===0)return x;
        if(n===1)return Math.sin(x);
        return (Math.sin(x)*Math.cos(x)**(n-1)+(n-1)*integral(n-2,x))/n;
    }
    let lo=0,hi=Math.PI/2;
    const target=(1-2*alpha)*integral(df-1,hi);
    for(let i=0;i<60;i++){
        const x=(lo+hi)/2;
        if(integral(df-1,x)<target)lo=x;else hi=x;
    }
    return Math.sqrt(df)*Math.tan((lo+hi)/2);
}
// Exact one-sided sign-test bound for median paired GPU-time ratios.
// No finite distribution-free bound is available with too few blocks.
function medianUpper(ratios,alpha){
    const a=ratios.slice().sort((a,b)=>a-b),n=a.length;
    let p=2**(-n),tail=0,bound=null;
    for(let k=0;k<n;k++){
        tail+=p;
        if(tail>alpha)break;
        bound=a[n-1-k];
        p*=(n-k)/(k+1);
    }
    return bound;
}
function paired(est,base){
    const diff=[],ratios=[];
    for(let k=0;k<base.length;k+=2){
        const x=avg(est.slice(k,k+2).map(r=>r.mean_gpu_ms));
        const y=avg(base.slice(k,k+2).map(r=>r.mean_gpu_ms));
        diff.push(x-goal*y);ratios.push(x/y);
    }
    const n=diff.length,mean=avg(diff),alpha=.05/paths.length;
    const sd=n>1?Math.sqrt(sum(diff.map(v=>(v-mean)**2))/(n-1)):null;
    const t=n>1?mean+tUpper(n-1,alpha)*sd/Math.sqrt(n):null;
    return {blocks:n,mean_excess_ms:mean,mean_excess_upper_ms:t,median_ratio_upper:medianUpper(ratios,alpha)};
}
function verify(rows,frames){
    const repeats=rows.length/(models.length*paths.length);
    assert(Number.isInteger(repeats)&&repeats>=2&&repeats<=40&&repeats%2===0,'Need complete order-balanced runs');
    assert.equal(rows.length*F,frames.length,'Unexpected frame count');
    for(const [i,r] of rows.entries()){
        const j=i%models.length,p=Math.floor(i/models.length)%paths.length;
        const repeat=1+Math.floor(i/(models.length*paths.length));
        const index=(p+Math.floor((repeat-1)/2)+(repeat%2?j:models.length-j-1))%models.length;
        assert(r.repeat===repeat&&r.order===j&&r.model===models[index]&&r.path===paths[p]&&r.slats===slats[p],
               'Unexpected trial order at row '+(i+2));
        assert(r.frames===F&&r.grains===N&&r.lift_above75>0&&r.hold_rms_mm>=0&&r.mean_gpu_ms>0);
        approx(r.mass_kg,8.35780687692);
        assert(r.evaluations>0&&r.retained>0&&r.overflow>=0);
        if(index===4)assert.equal(r.passes,0,'Unexpected stepping in control');
        if([0,2,3].includes(index))assert(r.passes>0,'Auto inactive');
        for(const phase of ['dig','end']){
            const severe=r[phase+'_over_50pct'],pairs=r[phase+'_pairs'];
            assert(pairs>0&&severe>=0&&severe<=pairs&&r[phase+'_p99_um']>0&&r[phase+'_mean_um']>0);
        }
        const group=frames.slice(i*F,(i+1)*F);
        for(const [k,f] of group.entries()){
            for(const key of ['order','path','repeat','model','slats'])assert.equal(f[key],r[key]);
            assert(f.frame===k+1&&f.gpu_ms>0&&f.above75>=0&&f.above75<=N);
            assert(Number.isFinite(f.mean_y_mm)&&f.mean_y_mm>20,'Missing height or collapsed bed');
            assert(f.retained>=0&&f.sliding>=0&&f.evaluations>=Math.max(f.retained,f.sliding)&&f.overflow>=0);
        }
        for(const key of ['evaluations','retained','sliding','overflow'])assert.equal(sum(group.map(x=>x[key])),r[key]);
        assert.equal(group[F-1].passes,r.passes);
        assert.equal(group[99].above75,r.lift_above75);
        assert.equal(group[159].above75,r.mid_above75);
        assert.equal(group[F-1].above75,r.end_above75);
        r.times=group.map(t=>t.gpu_ms);
        approx(avg(r.times),r.mean_gpu_ms);
        approx(p95(r.times),r.p95_gpu_ms);
        approx(1000/(60*r.mean_gpu_ms),r.simulated_s_per_gpu_s);
    }
    return repeats;
}
function aggregate(rows,frames){
    const repeats=verify(rows,frames),score=[];
    for(const name of paths){
        const select=model=>rows.filter(r=>r.path===name&&r.model===model);
        const base=select(models[0]),a=k=>avg(base.map(r=>r[k]));
        for(const model of models){
            const tests=select(model),b=k=>avg(tests.map(r=>r[k]));
            const mean=b('mean_gpu_ms'),reference=a('mean_gpu_ms'),times=tests.flatMap(r=>r.times);
            const valid=tests.concat(base).every(r=>r.overflow===0);
            const bounds=model==='EXAMM5'?paired(tests,base):{};
            const pass=model==='EXAMM5'&&valid&&mean<=goal*reference&&
                    bounds.mean_excess_upper_ms!==null&&bounds.mean_excess_upper_ms<=0&&
                    bounds.median_ratio_upper!==null&&bounds.median_ratio_upper<=goal;
            const geometry=valid&&['dig_p99_um','dig_over_50pct','end_p99_um','end_over_50pct'].every(k=>b(k)<=a(k));
            score.push({path:name,model,repeats,mean_ms:mean,p95_ms:p95(times),
                dig_ms:avg(tests.map(t=>avg(t.times.slice(41,74)))),
                hold_ms:avg(tests.map(t=>avg(t.times.slice(160)))),
                sim_s_per_gpu_s:1000/(60*mean),trace_ms:reference,target_ms:goal*reference,
                savings_pct:100*(1-mean/reference),
                dig_p99_um:b('dig_p99_um'),dig_severe:b('dig_over_50pct'),
                end_p99_um:b('end_p99_um'),end_severe:b('end_over_50pct'),
                hold_rms_mm:b('hold_rms_mm'),lift_above75:b('lift_above75'),
                overflow:sum(tests.map(r=>r.overflow)),
                blocks:bounds.blocks,mean_excess_ms:bounds.mean_excess_ms,
                mean_excess_upper_ms:bounds.mean_excess_upper_ms,median_ratio_upper:bounds.median_ratio_upper,
                timing_pass:model==='EXAMM5'?pass:null,geometry_pass:geometry});
        }
    }
    const judged=score.filter(row=>row.model==='EXAMM5');
    return {score,decision:{
        benchmark:'Installed compact TRACE Auto',fraction_of_trace:goal,repeats,
        enough_blocks:judged.every(row=>row.median_ratio_upper!==null),
        no_overflow:score.every(row=>row.overflow===0),
        timing_pass_all_paths:judged.every(row=>row.timing_pass),
        geometry_pass_all_paths:judged.every(row=>row.geometry_pass),
        full_physics_accuracy:'Requires independent DEM, free-flight, loaded rest and energy tests'
    }};
}
if(require.main===module){
    const dir=process.argv[2];
    assert(dir,'node Score.cjs RESULTS');
    const {score,decision}=aggregate(read(dir,'summary.csv'),read(dir,'frames.csv'));
    fs.writeFileSync(path.join(dir,'scorecard.csv'),csv(score));
    fs.writeFileSync(path.join(dir,'decision.json'),JSON.stringify(decision,null,2)+'\n');
    console.table(score.filter(r=>r.model==='EXAMM5').map(r=>({
        path:r.path,trace_ms:r.trace_ms.toFixed(3),examm5_ms:r.mean_ms.toFixed(3),target_ms:r.target_ms.toFixed(3),
        p95_ms:r.p95_ms.toFixed(3),time:r.timing_pass,geometry:r.geometry_pass})));
    console.log(decision);
}
module.exports={aggregate,tUpper,medianUpper,paired};
