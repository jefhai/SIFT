// Paired runs. The input directory contains only the 52 training and 12
// validation contacts. Test files are used by the separate audit executable.
'use strict';
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const {spawnSync}=require('node:child_process');
const [binary,outArg,budgetArg,...requested]=process.argv.slice(2);
if(!binary||!outArg)throw Error('Usage: node Run.cjs RestSearch.exe FRESH_OUTPUT [budget] [seeds...]');
const dir=path.resolve(outArg),exe=path.resolve(binary);
const budget=Number(budgetArg||1000),seeds=requested.length?requested.map(Number):[3037,5167,7919];
if(!fs.existsSync(exe)||!Number.isInteger(budget)||budget<4||!seeds.every(s=>Number.isInteger(s)&&s>0&&s<32000))throw Error('Check arguments');
fs.mkdirSync(dir);
const preload=spawnSync(process.execPath,[path.join(__dirname,'Preload.cjs'),dir],{stdio:'inherit',windowsHide:true});
if(preload.status!==0)throw Error('Load generation failed');
const sha=s=>crypto.createHash('sha256').update(s).digest('hex');
const fields='ra rb mred compression vn vt kn kt zn zt mu'.split(' ');
const hashes=[];
function copy(split,count){
 const files=[];
 for(let i=1;i<=count;i++){
   const name=split+String(i).padStart(2,'0')+'.csv';
   const extra=i>(split==='train'?36:8);
   const data=fs.readFileSync(path.join(extra?dir:path.join(__dirname,'../reference/data'),name));
   const [header,...rows]=data.toString().trim().split(/\r?\n/);
   if(header!==fields.join(',')+',fn,ft'||rows.length!==64)throw Error('Invalid contact '+name);
   if(!extra)fs.writeFileSync(path.join(dir,name),data);
   files.push(name);hashes.push(name+','+sha(data));
 }
 return files;
}
const flags=['--number_threads','4','--training_filenames',...copy('train',52),'--validation_filenames',...copy('valid',12),
 '--time_offset','0','--normalize','none','--input_parameter_names',...fields,'--output_parameter_names','fn','ft',
 // Upstream counts placeholder insertions for islands as well as trained
 // genomes. Search.cpp enforces the actual number of trained candidates.
 '--number_islands','3','--island_size','8','--sift_budget',String(budget),'--max_genomes',String(2*budget+128),'--genome_size_log','0',
 '--max_wallclock_seconds','3600','--bp_iterations','20','--num_mutations','2',
 '--min_recurrent_depth','1','--max_recurrent_depth','1',
 '--possible_node_types','simple','UGRNN','MGU','GRU','delta','--std_message_level','ERROR','--file_message_level','NONE'];
fs.writeFileSync(path.join(dir,'inputs.csv'),'file,sha256\n'+hashes.join('\n')+'\n');
fs.writeFileSync(path.join(dir,'settings.json'),JSON.stringify({seeds,budget,flags},null,2)+'\n');
const summary=['run,seed,mode,seconds,candidates,best_id,selection,validation_mse,sha256'];
for(const [i,seed] of seeds.entries()){
 for(const mode of (i%2?['direct','slope']:['slope','direct'])){
    const tag=mode+'-'+seed;
    const start=Date.now();
    console.log('Starting '+tag);
    const env={...process.env,SIFT_SEARCH_SEED:String(seed),SIFT_OBJECTIVE:mode,SIFT_GPU_TEMPLATE:path.join(__dirname,mode==='slope'?'Stiffness.hlsl':'../gpu/Shared.hlsl')};
    const run=spawnSync(exe,[...flags,'--output_directory',tag],{cwd:dir,env,stdio:'inherit',windowsHide:true});
    if(run.status!==0)throw Error('Failed '+tag+' '+(run.error||run.status));
    const root=path.join(dir,tag);
    const [header,...lines]=fs.readFileSync(path.join(root,'candidates.csv'),'utf8').trim().split(/\r?\n/);
    if(lines.length!==budget)throw Error('Budget mismatch');
    const h=header.split(','),rows=lines.map(s=>Object.fromEntries(s.split(',').map((v,j)=>[h[j],+v])));
    const best=rows.reduce((a,b)=>b.selection<a.selection?b:a);
    if(rows.at(-1).best_id!==best.id)throw Error('Wrong island winner');
    const digest=sha(fs.readFileSync(path.join(root,'winner.bin')));
    summary.push([tag,seed,mode,(Date.now()-start)/1000,budget,best.id,best.selection,best.validation_mse,digest].join(','));
    fs.writeFileSync(path.join(dir,'summary.csv'),summary.join('\n')+'\n');
 }
}
