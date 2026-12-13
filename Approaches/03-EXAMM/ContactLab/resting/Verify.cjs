// Read-only audit of the paired search and the independent gravity checks.
'use strict';
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const args=process.argv.slice(2),searchOnly=args.includes('--search-only');
const dirs=args.filter(a=>a!=='--search-only');
if(dirs.length!==1||args.length>2)throw Error('Usage: node Verify.cjs RESULTS_DIR [--search-only]');
const root=path.resolve(dirs[0]);
const read=file=>fs.readFileSync(path.join(root,file));
const sha=data=>crypto.createHash('sha256').update(data).digest('hex');
const check=(ok,msg)=>{if(!ok)throw Error(msg);};
const near=(x,y,tol=1e-10)=>Math.abs(x-y)<=tol*Math.max(1,Math.abs(y));
const count=(x,max)=>Number.isSafeInteger(x)&&x>=0&&x<=max;
const csv=(file,header,text=[],optional=[])=>{
    const [head,...lines]=read(file).toString().trimEnd().split(/\r?\n/);
    check(head===header&&lines.length,file+' unexpected header or no records');
    const fields=head.split(',');
    return lines.map((line,i)=>{
        const a=line.split(','),at=file+' line '+(i+2);
        check(a.length===fields.length,at+' wrong field count');
        return Object.fromEntries(fields.map((key,j)=>{
            const value=a[j];
            if(value===''&&optional.includes(key))return [key,null];
            check(value.trim()!=='',at+' empty '+key);
            if(text.includes(key))return [key,value];
            check(/^-?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i.test(value)&&Number.isFinite(+value),at+' invalid '+key);
            return [key,+value];
        }));
    });
};

const {budget,seeds,flags}=JSON.parse(read('settings.json'));
check(count(budget,Number.MAX_SAFE_INTEGER)&&budget>=4,'Invalid candidate budget');
check(Array.isArray(seeds)&&seeds.length&&new Set(seeds).size===seeds.length&&
      seeds.every(s=>count(s,31999)&&s>0),'Missing, invalid or repeated seeds');
const series=(prefix,n)=>Array.from({length:n},(_,i)=>prefix+String(i+1).padStart(2,'0')+'.csv');
const train=series('train',52),valid=series('valid',12),names=train.concat(valid);
const expectedFlags=['--number_threads','4','--training_filenames',...train,'--validation_filenames',...valid,
    '--time_offset','0','--normalize','none','--input_parameter_names','ra','rb','mred','compression','vn','vt',
    'kn','kt','zn','zt','mu','--output_parameter_names','fn','ft','--number_islands','3','--island_size','8',
    '--sift_budget',String(budget),'--max_genomes',String(2*budget+128),'--genome_size_log','0',
    '--max_wallclock_seconds','3600','--bp_iterations','20','--num_mutations','2',
    '--min_recurrent_depth','1','--max_recurrent_depth','1','--possible_node_types','simple','UGRNN','MGU','GRU','delta',
    '--std_message_level','ERROR','--file_message_level','NONE'];
check(Array.isArray(flags)&&flags.length===expectedFlags.length,'Unexpected search settings');
expectedFlags.forEach((x,i)=>check(flags[i]===x,'Expected '+x+' at settings.flags['+i+']'));
const manifest=csv('inputs.csv','file,sha256',['file','sha256']);
check(manifest.length===names.length,'Incomplete input manifest');
for(const [i,r] of manifest.entries()){
    check(r.file===names[i],'Unexpected manifest entry '+r.file);
    const paths=[path.join(root,r.file),path.join(__dirname,'../reference/data',r.file)].filter(p=>fs.existsSync(p));
    check(paths.length&&paths.every(p=>sha(fs.readFileSync(p))===r.sha256),'Missing input or SHA-256 mismatch '+r.file);
}

// The native Windows genome header stores the ID followed by metadata and
// four variable records. Its original training MSE is distinct from selection.
function genome(summary,winner){
    const run=summary.run,b=read(run+'/winner.bin');
    check(sha(b)===summary.sha256,run+' winner SHA-256 mismatch');
    let p=46;
    function record(width){
        check(p+4<=b.length,run+' truncated genome');
        const n=b.readInt32LE(p);
        p+=4+n*width;
        check(n>=0&&p<=b.length,run+' invalid genome record');
        return n;
    }
    for(const w of [1,1,4,1])record(w);
    check(p+16<=b.length&&b.readInt32LE(0)===winner.id&&b.readDoubleLE(p)===winner.validation_mse,
          run+' winner binary ID or validation MSE mismatch');
    p+=16;
    record(8);
    const n=record(8);
    check(n===winner.stored_params,run+' wrong stored parameter count');
    for(let i=1;i<=n;i++)check(Number.isFinite(b.readDoubleLE(p-i*8)),run+' nonfinite best weight');
}
const runs=csv('summary.csv','run,seed,mode,seconds,candidates,best_id,selection,validation_mse,sha256',['run','mode','sha256']);
const pending=new Set(seeds.flatMap(s=>['direct-'+s,'slope-'+s]));
check(runs.length===pending.size,'Expected both arms for each seed');
const header='order,id,validation_mse,energy,penetration,stability,failures,gains,gpu_us,bytes,live_params,stored_params,gpu_error,force_mse,rest_loss,settled,rest_failures,combined,selection,accepted,best_id';
let excluded=0;
for(const s of runs){
    check(s.run===s.mode+'-'+s.seed&&pending.delete(s.run),'Unexpected or duplicate run '+s.run);
    const rows=csv(s.run+'/candidates.csv',header);
    check(rows.length===budget&&s.candidates===budget&&s.seconds>0,s.run+' budget or elapsed time mismatch');
    const seen=new Map();
    let best;
    for(const [i,r] of rows.entries()){
        const at=s.run+' candidate '+(i+1)+' ';
        check(r.order===i+1&&Number.isSafeInteger(r.id)&&r.id>0&&!seen.has(r.id),at+'bad order or ID');
        seen.set(r.id,r);
        check(count(r.accepted,1)&&count(r.failures,12)&&count(r.gains,12-r.failures)&&
              count(r.rest_failures,8)&&count(r.settled,8-r.rest_failures),at+'impossible outcome counts');
        check([r.energy,r.penetration,r.stability].every(x=>x>=5*r.failures/12-1e-12&&x<=4+r.failures/12+1e-12),
              at+'impact penalty inconsistent with failures');
        const missed=8-r.settled-r.rest_failures;
        check(r.rest_loss>=r.rest_failures+.3*missed/8-1e-12&&
              r.rest_loss<=r.rest_failures+(.5*r.settled+6.6*missed)/8+1e-12,at+'invalid resting loss');
        check(r.gpu_us>0&&r.gpu_error>=0&&count(r.bytes,256)&&r.bytes%4===0&&
              count(r.live_params,r.stored_params)&&r.live_params>0&&Number.isSafeInteger(r.stored_params)&&
              r.validation_mse>=0&&r.force_mse>=0,at+'invalid model cost or error');
        if(s.mode==='direct')check(near(r.validation_mse,r.force_mse,1e-8),at+'direct force MSE mismatch');
        const score=4*r.rest_loss+1000*r.force_mse+2.5*r.energy+2*r.penetration+
                    2*r.stability+2*r.gains/12+.04*Math.min(40,r.gpu_us);
        const eligible=r.gpu_error<.001;
        if(!eligible)++excluded;
        check(near(r.combined,score,2e-15)&&near(r.selection,eligible?score:1e6+r.validation_mse,2e-15),
              at+'wrong objective or parity penalty');
        if(!best||r.selection<best.selection){
            check(r.accepted===1,at+'rejected a new minimum');
            best=r;
        }
        const reported=seen.get(r.best_id);
        check(reported?.accepted===1&&reported.selection===best.selection,at+'incorrect running best ID');
    }
    check(best.gpu_error<.001&&best.selection<1e6&&best.id===rows.at(-1).best_id&&s.best_id===best.id&&
          s.validation_mse===best.validation_mse&&s.selection===best.selection,s.run+' incorrect winner or summary');
    genome(s,best);
}
console.log('Verified '+runs.length+' paired-arm runs, '+budget+' candidates each ('+runs.length*budget+
            ' total), '+excluded+' parity exclusions and '+runs.length+' winner hashes.');
if(searchOnly)process.exit(0);

// Reconstruct geometry and targets without reading any simulated trajectory.
const sieve=[1,1.19,1.41,1.68,2,2.36,2.8,3.35],g=9.80665;
const radius=bin=>.5*Math.sqrt(sieve[bin]*sieve[bin+1]); // mm
const mass=r=>1.6*4*Math.PI*r**3/3; // mg
const sizes=[[2,5,3,0,4],[6,2,0,4,5,1],[1,4,6,2,0,3,5]];
const phases=['gravity','loaded','unloaded'];
const cTail='tail_open_fraction,tail_mean_uN,tail_force_rmse_rel,tail_mean_um,tail_compression_rmse_rel,tail_speed_rms_m_s';
const columns=csv('columns.csv','model,column,phase,layer,n_moving,lower_radius_mm,upper_radius_mm,upper_mass_mg,'+
                  'above_mass_mg,kn_n_m,top_uN,target_uN,target_um,steps,failed,openings,'+cTail+',settled',
                  ['model','phase'],cTail.split(','));
const pTail='tail_speed_mm_s,tail_ripple_um,tail_residual,tail_all_three,share_a,share_b,share_c,share_mae,sink_um,sink_error_um';
const pockets=csv('pockets.csv','run,case,diameter_mm,depth_mm,load_mN,status,elapsed_ms,peak_um,reentries,'+pTail,
                  ['run','status'],pTail.split(','));
const models=new Set(columns.map(r=>r.model)),pocketModels=new Set(pockets.map(r=>r.run));
for(const name of ['analytic',...runs.map(s=>s.run),...models,...pocketModels])
    check(models.has(name)&&pocketModels.has(name),'Missing column or pocket results for '+name);
check(columns.length===45*models.size&&pockets.length===12*models.size,'Incomplete column or pocket suite');
const layerRows=new Map(),stiffness=new Map(),caseRows=new Set();
for(const r of columns){
    const key=[r.model,r.column,r.phase,r.layer].join('/'),at='columns.csv '+key+' ';
    const n=4+r.column;
    check(!layerRows.has(key)&&count(r.column,2)&&count(r.layer,n-1)&&r.n_moving===n&&
          phases.includes(r.phase),at+'bad index or duplicate');
    layerRows.set(key,r);
    const radii=sizes[r.column].map(radius);
    const above=i=>radii.slice(i+1).reduce((sum,x)=>sum+mass(x),0);
    const top=r.phase==='loaded'?above(0)*g:0,target=above(r.layer)*g+top;
    const pair=r.column+'/'+r.layer;
    if(!stiffness.has(pair))stiffness.set(pair,r.kn_n_m);
    check(near(r.lower_radius_mm,radii[r.layer])&&near(r.upper_radius_mm,radii[r.layer+1])&&
          near(r.upper_mass_mg,mass(radii[r.layer+1]))&&near(r.above_mass_mg,above(r.layer))&&
          r.kn_n_m>=115&&r.kn_n_m<=295&&r.kn_n_m===stiffness.get(pair)&&near(r.top_uN,top)&&
          near(r.target_uN,target)&&near(r.target_um,target/r.kn_n_m),at+'incorrect geometry, mass or load');
    check(count(r.steps,20000)&&count(r.openings,r.steps+1)&&r.failed===Number(r.steps<20000)&&
          cTail.split(',').every(k=>(r[k]===null)===Boolean(r.failed)),at+'inconsistent early-stop fields');
    if(!r.failed){
        check(r.tail_open_fraction>=0&&r.tail_open_fraction<=1&&r.tail_speed_rms_m_s>=0&&r.tail_mean_uN>=0&&
              r.tail_force_rmse_rel+1e-9>=Math.abs(r.tail_mean_uN/r.target_uN-1)&&
              r.tail_compression_rmse_rel+1e-9>=Math.abs(r.tail_mean_um/r.target_um-1),at+'invalid tail metrics');
    }
    const settled=!r.failed&&!r.tail_open_fraction&&r.tail_force_rmse_rel<=.1&&
                  r.tail_compression_rmse_rel<=.1&&r.tail_speed_rms_m_s<=.0001;
    check(r.settled===Number(settled)&&(r.model!=='analytic'||settled),at+'wrong settling result');
}
for(const name of models)for(let c=0;c<3;++c){
    let stopped=false;
    for(const phase of phases){
        const key=[name,c,phase].join('/'),steps=layerRows.get(key+'/0').steps;
        check(!stopped||steps===0,key+' resumed after failure');
        for(let i=1;i<c+4;++i)check(layerRows.get(key+'/'+i).steps===steps,key+' inconsistent layer steps');
        stopped=steps<20000;
    }
}
for(const r of pockets){
    const key=r.run+'/'+r.case,at='pockets.csv '+key+' ';
    check(!caseRows.has(key)&&count(r.case,11),at+'bad index or duplicate');
    caseRows.add(key);
    const d=2*radius([1,3,4][Math.floor(r.case/4)]),depth=[0,5,25,45][r.case%4];
    const load=(mass(d/2)+.96*depth*Math.PI*d*d/4)*g/1000;
    check(near(r.diameter_mm,d)&&r.depth_mm===depth&&near(r.load_mN,load),at+'incorrect size or load');
    const ok=r.status==='ok';
    check(['ok','escape','nonfinite','overlap'].includes(r.status)&&r.elapsed_ms>=0&&r.elapsed_ms<=32&&
          (!ok||r.elapsed_ms===32)&&count(r.reentries,48000)&&r.peak_um>=0&&
          pTail.split(',').every(k=>(r[k]!==null)===ok),at+'inconsistent status or measurements');
    if(ok){
        const sum=r.share_a+r.share_b+r.share_c;
        check(pTail.split(',').every(k=>k==='sink_um'||r[k]>=0)&&r.tail_all_three<=1&&
              Math.abs(sum-1)<=r.tail_residual+1e-8,at+'invalid support statistics');
    }
    if(r.run==='analytic')check(ok&&r.tail_all_three>.999&&r.share_mae<.001&&r.tail_residual<.001,
                                at+'analytical control out of tolerance');
}
console.log('Verified '+columns.length+' layer rows and '+pockets.length+' pocket rows across '+models.size+' models.');
