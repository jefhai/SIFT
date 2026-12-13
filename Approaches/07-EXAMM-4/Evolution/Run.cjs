// Node 18+. Both searches start from new populations. The smaller search
// interpolates with the previous winner's predictions on TRAIN sequences.
'use strict';
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const {spawnSync}=require('node:child_process');
const [binary,dest,b1='480',b2='720']=process.argv.slice(2);
if(!binary||!dest)throw Error('node Run.cjs Student.exe FRESH_DIR [medium_budget] [small_budget]');
const exe=path.resolve(binary),out=path.resolve(dest);
const root=path.resolve(__dirname,'..'),data=path.join(root,'Data');
const teacher=path.join(root,'Teacher','predictions.csv');
const sha=file=>crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex');
const rows=file=>fs.readFileSync(file,'utf8').trim().split(/\r?\n/).map(a=>a.split(','));
const check=(x,msg)=>{if(!x)throw Error(msg);};
const fields='ra rb mred compression vn vt kn kt zn zt mu'.split(' ');
const header=fields.concat(['fn','ft']).join(',');
const targets=new Map();
for(const [folder,pair,step,n,t] of rows(teacher).slice(1)){
    const key=[folder,pair,step].join('/');
    check(!targets.has(key)&&Number.isFinite(+n+ +t),'Duplicate or invalid teacher prediction');
    targets.set(key,[+n,+t]);
}
const groups=[];
for(const [folder,split,family] of rows(path.join(data,'manifest.csv')).slice(1)){
    if(split==='test')continue;
    check(['train','valid'].includes(split)&&/^\d{3}-[a-zA-Z0-9-]+$/.test(folder),'Bad manifest row');
    const file=path.join(data,folder,'contacts.csv'),episodes=new Map();
    for(const [pair,step,...v] of rows(file).slice(1)){
        if(!episodes.has(pair))episodes.set(pair,[]);
        const seq=episodes.get(pair);
        check(seq.length===Number(step)&&v.length===13&&v.every(a=>Number.isFinite(+a)),'Broken episode');
        const a=v.map(Number),key=[folder,pair,step].join('/');
        if(split==='train'){
            const y=targets.get(key);
            check(y,'Missing teacher prediction '+key);
            targets.delete(key);
            // Infer the spring correction from a blended force residual with a
            // 5 um sensitivity floor. Avoid inverting unilateral zeros or clipped data.
            const k=300*a[6],delta=a[3]*.000020,damping=.5*a[8]*Math.sqrt(k*a[2]*.000013);
            const predicted=k*delta+damping*a[4],blend=.70*a[11]+.30*y[0];
            const sensitivity=Math.max(.000005,delta+.5*damping*a[4]/k);
            const dk=predicted>0&&a[3]<2.2&&Math.abs(a[4])<1?
                Math.max(-20,Math.min(20,(blend*.032-predicted)/sensitivity)):0;
            a[11]=dk/20;
            const ratio=(.70*a[12]+.30*y[1])/Math.max(.0001,blend*a[10]);
            a[12]=Math.max(-1,Math.min(1,ratio));
        }
        seq.push(a);
    }
    if(!episodes.size)continue;
    const all=Array.from(episodes);
    check(all.every(([,s])=>s.length===64),'History length');
    const n=Math.min(split==='train'?4:2,all.length);
    for(let i=0;i<n;i++){
        const [pair,seq]=all[Math.floor((i+.5)*all.length/n)];
        groups.push({folder,split,family,pair,seq});
    }
}
check(!targets.size,'Teacher contains non-training rows');
fs.mkdirSync(out);
function evolve(label,budget,seed,minWords,maxWords,minParams,maxParams,prior){
    const cwd=path.join(out,label);fs.mkdirSync(cwd);
    let offset=0;
    const files={train:[],valid:[]},inputs=['file,split,source_folder,episode,sha256'];
    for(const {folder,split,pair,seq} of groups){
        const name=folder.slice(0,3)+'-pair-'+pair+'.csv';
        const source=seq.map(row=>{
            const a=row.slice();
            if(prior&&split==='train'){
                const [n,t]=prior[offset++];a[11]=.85*a[11]+.15*n;a[12]=.85*a[12]+.15*t;
            }
            return a.join(',');
        });
        const f=path.join(cwd,name);fs.writeFileSync(f,[header,...source].join('\n')+'\n');
        files[split].push(name);inputs.push([name,split,folder,pair,sha(f)].join(','));
    }
    if(prior)check(prior.length===offset,'Previous predictions misaligned');
    const flags=['--number_threads','4','--training_filenames',...files.train,'--validation_filenames',...files.valid,
        '--time_offset','0','--normalize','none','--input_parameter_names',...fields,'--output_parameter_names','fn','ft',
        '--number_islands','3','--island_size','8','--sift_budget',String(budget),'--max_genomes',String(2*budget+128),
        '--genome_size_log','0','--max_wallclock_seconds','3600','--bp_iterations','20','--num_mutations','2',
        '--min_recurrent_depth','1','--max_recurrent_depth','1','--min_words',String(minWords),'--max_words',String(maxWords),
        '--min_params',String(minParams),'--max_params',String(maxParams),
        '--possible_node_types','simple','UGRNN','MGU','GRU','delta','--std_message_level','ERROR','--file_message_level','NONE',
        '--output_directory','result'];
    const env={...process.env,SIFT_SEARCH_SEED:String(seed),SIFT_GPU_TEMPLATE:path.join(__dirname,'Structured.hlsl')};
    fs.writeFileSync(path.join(cwd,'inputs.csv'),inputs.join('\n')+'\n');
    fs.writeFileSync(path.join(cwd,'settings.json'),JSON.stringify({label,seed,budget,teacher:sha(teacher),flags},null,2)+'\n');
    console.log(label,'training windows',files.train.length,'validation windows',files.valid.length);
    const run=spawnSync(exe,flags,{cwd,env,stdio:'inherit',windowsHide:true});
    check(run.status===0,'Evolution failed '+(run.error||run.status));
    const result=path.join(cwd,'result'),[cols,...values]=rows(path.join(result,'candidates.csv'));
    check(values.length===budget,'Incomplete search');
    const audit=values.map(a=>Object.fromEntries(a.map((v,i)=>[cols[i],+v])));
    const best=audit.reduce((a,b)=>a.selection<b.selection?a:b);
    check(best.id===audit.at(-1).best_id&&best.selection<1000,'Invalid winner');
    const archive=path.join(out,'Winners',label);
    fs.mkdirSync(archive,{recursive:true});
    for(const filename of ['winner.bin','Genome.hlsl','candidates.csv','inputs.csv','settings.json'])
        fs.copyFileSync(path.join(filename==='inputs.csv'||filename==='settings.json'?cwd:result,filename),path.join(archive,filename));
    fs.writeFileSync(path.join(archive,'winner.json'),JSON.stringify({...best,sha256:sha(path.join(result,'winner.bin'))},null,2)+'\n');
    return {best,prior:rows(path.join(result,'next.csv')).map(a=>a.map(Number))};
}
const first=evolve('01-Medium',Number(b1),7247,2,3,52,105,null);
evolve('02-Small',Number(b2),8209,1,first.best.state_words-1,1,first.best.parameters-1,first.prior);
