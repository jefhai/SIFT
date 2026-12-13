// Offline integrity checks and matched comparisons for the full-bed GPU test.
// Node 18+. Input RESULTS_DIR/frames.csv. Output RESULTS_DIR/comparison.csv.
'use strict';
const fs=require('node:fs'), path=require('node:path'), crypto=require('node:crypto');
if(process.argv.length!==3)throw Error('Usage: node Check.cjs RESULTS_DIR');
const folder=path.resolve(process.argv[2]);
const frames=[12,42,74,101,164,184,243,244];
const modes=['baseline','spin','project','reset'];
const paths=['straight','tilt','reverse'];
const schema='run,mode,path,repeat,frame,grains,mass_kg,mean_mm,com_mm,top_mm,above75,awake,spinning,sleep_spin,trans_mJ,rot_mJ,rim_rms_mm_s,max_omega,step_rms_mm,step_over_01,hold_rms_mm,evaluations,retained,sliding,overflow,gpu_ms';
const columns=schema.split(',');
const counts='repeat frame grains above75 awake spinning sleep_spin step_over_01 evaluations retained sliding overflow'.split(' ');
const particles=1850398, mass=8.35780687692; // Full Bed.bin, 1,600 kg/m³ spheres.
const radiusMin=.000545435585, radiusMax=.001531339251;
const massOf=r=>1600*4*Math.PI/3*r**3;
const tol=2e-5; // millimetres, for decimal and single precision rounding
const sum=(a,f)=>a.reduce((s,r)=>s+f(r),0);
const mean=(a,f)=>sum(a,f)/a.length;
const peak=(a,f)=>a.reduce((s,r)=>Math.max(s,f(r)),0);
const kinetic=r=>r.trans_mJ+r.rot_mJ;
const requireThat=(ok,msg)=>{if(!ok)throw Error(msg);};
const warnings=new Map();
function flag(condition,issue,tag){
    if(!condition)return;
    if(!warnings.has(issue))warnings.set(issue,new Set());
    warnings.get(issue).add(tag);
}
const raw=fs.readFileSync(path.join(folder,'frames.csv'));
const [header,...lines]=raw.toString().replace(/^\uFEFF/,'').trimEnd().split(/\r?\n/);
requireThat(header===schema && lines.length>0,'Missing observations or wrong frames.csv schema');
const groups=new Map(), observed=new Set();
let repeats=0;
for(const [i,line] of lines.entries()){
    const cells=line.split(','), at='frames.csv line '+(i+2)+' ';
    requireThat(cells.length===columns.length && cells[0].length,at+'incomplete row');
    const r={};
    for(const [j,key] of columns.entries()){
        const v=cells[j];
        if(j<3){r[key]=v;continue;}
        requireThat(/^-?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i.test(v) && Number.isFinite(+v) && +v>=0,
                    at+'invalid '+key);
        r[key]=+v;
    }
    requireThat(modes.includes(r.mode)&&paths.includes(r.path)&&frames.includes(r.frame),at+'unknown mode, path or frame');
    requireThat(counts.every(k=>Number.isSafeInteger(r[k])) && r.repeat>0 && r.repeat<=lines.length,at+'invalid integer count');
    const tag=[r.mode,r.path,r.repeat].join('/');
    if(!groups.has(tag))groups.set(tag,new Map());
    const group=groups.get(tag);
    requireThat(!group.has(r.frame),at+'duplicate snapshot for '+tag);
    group.set(r.frame,r);
    observed.add(r.path);
    repeats=Math.max(repeats,r.repeat);
}
const tested=paths.filter(p=>observed.has(p));
requireThat(lines.length===modes.length*tested.length*repeats*frames.length,'Unbalanced paths, repeats or modes');

function inspect(seq,tag){
    const zero=seq[0], lift=seq[3], release=seq[5], before=seq[6], end=seq[7];
    const verify=(ok,msg)=>requireThat(ok,tag+' '+msg);
    for(const [index,r] of seq.entries()){
        const prev=seq[index-1], loc='at frame '+r.frame;
        verify(r.run===zero.run,'run label changed '+loc);
        verify(r.grains===particles && Math.abs(r.mass_kg-mass)<5e-5 &&
               Math.abs(r.mass_kg-zero.mass_kg)<1e-6,'population or mass changed '+loc);
        verify(r.gpu_ms>0,'invalid GPU time '+loc);
        verify(r.awake<=particles && r.above75<=particles && r.step_over_01<=particles &&
               r.sleep_spin===0 && r.spinning<=r.awake,'bad population counts or spinning sleepers '+loc);
        verify(r.retained<=r.evaluations && r.sliding<=r.evaluations && r.overflow<=r.evaluations,
               'impossible directed contact count '+loc);
        verify(r.mean_mm>0 && r.com_mm>0 && Math.max(r.mean_mm,r.com_mm)<=r.top_mm+tol &&
               (r.above75===0?r.top_mm<=75+tol:r.top_mm>=75-tol) &&
               r.mean_mm+tol>=75*r.above75/particles,'inconsistent heights '+loc);
        verify(r.step_rms_mm+tol>=.1*Math.sqrt(r.step_over_01/particles),'movement count exceeds RMS bound '+loc);
        if(prev){
            verify(Math.abs(r.mean_mm-prev.mean_mm)<=r.step_rms_mm+tol,'mean movement exceeds RMS '+loc);
            const comBound=Math.sqrt(particles*massOf(radiusMax)/mass)*r.step_rms_mm;
            verify(Math.abs(r.com_mm-prev.com_mm)<=comBound+tol,'mass-weighted movement exceeds RMS bound '+loc);
        }
        if(r.frame<=184)verify(r.hold_rms_mm===0,'hold displacement started too early '+loc);
        else verify(Math.abs(r.mean_mm-release.mean_mm)<=r.hold_rms_mm+tol,'hold displacement too small '+loc);
        if(r.mode==='baseline'){
            verify(r.spinning===0 && r.rot_mJ===0 && r.max_omega===0 && r.rim_rms_mm_s===0,'baseline contains rotation '+loc);
        }else{
            verify(r.rim_rms_mm_s<=1000*radiusMax*r.max_omega+tol,'rim RMS exceeds maximum spin bound '+loc);
            // 1/2 I omega² with solid-sphere I=0.4mr². RMS covers every grain.
            const scale=.0002*particles*r.rim_rms_mm_s**2;
            verify(r.rot_mJ+1e-7>=scale*massOf(radiusMin)*.9999 &&
                   r.rot_mJ<=scale*massOf(radiusMax)*1.0001+1e-7,'rotation energy disagrees with rim RMS '+loc);
            verify(r.spinning?r.max_omega>=.001-1e-8:r.max_omega<=.001+1e-8,'spin threshold count mismatch '+loc);
        }
        flag(r.overflow>0,'Cache capacity exceeded',tag);
        flag(r.top_mm>=500,'At least one centre reached 500 mm',tag);
        flag(r.trans_mJ>.5*massOf(radiusMax)*r.awake*1.24**2*1000+1e-5,'Translation above awake-grain speed cap bound',tag);
    }
    verify(Math.abs(zero.mean_mm-25.32059403)<.0001 && Math.abs(zero.com_mm-25.33127204)<.0001 &&
           Math.abs(zero.top_mm-52.62745544)<.0001 && zero.awake===0 && zero.spinning===0 &&
           zero.step_rms_mm===0 && zero.step_over_01===0 && kinetic(zero)===0,'initial bed moved or disagrees with Bed.bin');
    verify(Math.abs(before.hold_rms_mm-before.step_rms_mm)<tol,'frame 243 must compare against frame 184');
    verify(Math.abs(before.hold_rms_mm-end.hold_rms_mm)<=end.step_rms_mm+tol &&
           end.step_rms_mm<=before.hold_rms_mm+end.hold_rms_mm+tol,'hold and last-frame RMS violate triangle inequality');
    const total=key=>sum(seq,r=>r[key]);
    const evaluations=total('evaluations'), retained=total('retained'), sliding=total('sliding');
    verify(evaluations>0 && peak(seq,r=>r.awake)>0,'no bed activity');
    if(zero.mode!=='baseline')verify(peak(seq,r=>r.spinning)>0 && peak(seq,r=>r.rot_mJ)>0,'no active spin response');
    flag(retained===0,'No previous contact IDs found',tag);
    flag(lift.above75===0,'No lifted grains at frame 101',tag);
    const deltaK=kinetic(end)-kinetic(release), comShift=end.com_mm-release.com_mm;
    // kg * m/s² * mm gives mJ. This omits elastic storage and fixture work.
    const observedChange=deltaK+9.80665*mass*comShift;
    flag(observedChange>1e-3,'Kinetic plus gravity energy rose during the hold',tag);
    flag(kinetic(end)>kinetic(release)+1e-3,'Kinetic energy rose during the hold',tag);
    return {
        lift_above75:lift.above75, release_mean_mm:release.mean_mm, release_com_mm:release.com_mm,
        final_mean_mm:end.mean_mm, final_com_mm:end.com_mm, final_top_mm:end.top_mm, final_above75:end.above75,
        final_awake:end.awake, final_spinning:end.spinning, final_trans_mJ:end.trans_mJ, final_rot_mJ:end.rot_mJ,
        final_ke_mJ:kinetic(end), final_rim_rms_mm_s:end.rim_rms_mm_s, peak_omega_rad_s:peak(seq,r=>r.max_omega),
        peak_ke_mJ:peak(seq,kinetic), final_step_rms_mm:end.step_rms_mm, final_step_over_01:end.step_over_01,
        hold_rms_mm:end.hold_rms_mm, hold_com_change_mm:comShift, hold_ke_change_mJ:deltaK,
        hold_ke_plus_gravity_change_mJ:observedChange,
        evaluations,retained,sliding,overflow:total('overflow'),hit_fraction:retained/evaluations,
        sliding_fraction:sliding/evaluations,stroke_gpu_ms:sum(seq.slice(0,6),r=>r.gpu_ms),
        hold_gpu_ms:before.gpu_ms+end.gpu_ms,total_gpu_ms:total('gpu_ms')
    };
}

const readings=new Map();
for(const mode of modes){
    const items=[];
    for(const p of tested)for(let repeat=1;repeat<=repeats;++repeat){
        const tag=[mode,p,repeat].join('/'), group=groups.get(tag);
        requireThat(group && frames.every(f=>group.has(f)),tag+' missing snapshot');
        items.push(inspect(frames.map(f=>group.get(f)),tag));
    }
    readings.set(mode,items);
}

const baseline=readings.get('baseline');
const summary=modes.map(mode=>{
    const runs=readings.get(mode);
    const out={mode,runs:runs.length,paths:tested.length,repeats,grains:particles,mass_kg:mass};
    for(const field of Object.keys(runs[0]))out[field]=mean(runs,r=>r[field]);
    // The arrays share path and repeat order. Every pair has equal weight.
    for(const field of ['lift_above75','final_step_rms_mm','final_step_over_01','hold_rms_mm','final_ke_mJ','total_gpu_ms']){
        const differences=runs.map((r,i)=>r[field]-baseline[i][field]);
        out[field+'_paired_delta']=mean(differences,x=>x);
        out[field+'_paired_ratio']=baseline.every(r=>r[field]>0)?
            mean(runs.map((r,i)=>r[field]/baseline[i][field]),x=>x):null;
        if(['final_step_rms_mm','hold_rms_mm','total_gpu_ms'].includes(field)){
            out[field+'_paired_delta_min']=Math.min(...differences);
            out[field+'_paired_delta_max']=Math.max(...differences);
        }
    }
    return out;
});
const keys=Object.keys(summary[0]);
const print=x=>x===null?'':typeof x==='number'?String(Number(x.toPrecision(12))):x;
const csv=[keys.join(','),...summary.map(row=>keys.map(k=>print(row[k])).join(','))].join('\n')+'\n';
fs.writeFileSync(path.join(folder,'comparison.csv'),csv);
const fmt=(value,digits=3)=>value===null?'n/a':value.toFixed(digits);
const delta=x=>(x>0?'+':'')+fmt(x,4);
console.log('Verified',lines.length,'snapshots,',groups.size,'runs, paths',tested.join(', '),'and',repeats,'repeat(s) per path.');
console.log('frames.csv SHA-256',crypto.createHash('sha256').update(raw).digest('hex'));
console.log('Equal-weight means. Parentheses show paired changes or ratios relative to baseline.');
for(const r of summary){
    console.log(r.mode.padEnd(9),'final frame RMS',fmt(r.final_step_rms_mm,4),'mm ('+delta(r.final_step_rms_mm_paired_delta)+'),',
        '1 s net RMS',fmt(r.hold_rms_mm,4),'mm ('+delta(r.hold_rms_mm_paired_delta)+'),',
        'KE',fmt(r.final_ke_mJ,5),'mJ, rim RMS',fmt(r.final_rim_rms_mm_s),'mm/s,',
        'cache hits',fmt(100*r.hit_fraction,1)+'%, GPU',fmt(r.total_gpu_ms,1),'ms ('+fmt(r.total_gpu_ms_paired_ratio)+'x).');
}
for(const [issue,tags] of warnings)console.warn('Review',issue,'in',Array.from(tags).join(', '));
console.log('Cache hits count prior IDs even when reset discards memory. Hold RMS is endpoint displacement.');
console.log('These runs compare the same scripted paths. Small differences may reflect GPU traversal order. No physical ground truth is available.');
