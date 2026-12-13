'use strict';
// Node 18+. Inputs: a fresh scratch directory and an existing EXAMM search executable.
const fs=require('node:fs'), path=require('node:path'), crypto=require('node:crypto');
const {spawn}=require('node:child_process');
if (process.argv.length!==4) throw Error('Usage: node Search.cjs SCRATCH SEARCH_EXE');
const dir=path.resolve(process.argv[2]), exe=path.resolve(process.argv[3]);
if (!fs.existsSync(exe)) throw Error('Missing EXAMM search executable');
fs.mkdirSync(dir);
const fields='slats,height,forward,pitch,vertical_speed,forward_speed,tilt_speed,held'.split(',');
const scales=[23,.15,.10,1,.35,.35,3,800];
const inputHash=[];
function encode(split) {
  const files=[];
  for(const source of ['data','diverse']) {
    const folder=path.resolve(__dirname,'..',source);
    const names=fs.readdirSync(folder).filter(f=>new RegExp('^'+split+'[0-9]{2}\\.csv$').test(f)).sort();
    const count=source==='data'?(split==='train'?8:2):(split==='train'?22:4);
    if(names.length!==count)throw Error('Incomplete '+source+' '+split);
    for(const name of names) {
      const contents=fs.readFileSync(path.join(folder,name));
      inputHash.push([source+'/'+name,crypto.createHash('sha256').update(contents).digest('hex')]);
      const [header,...lines]=contents.toString().trim().split(/\r?\n/);
      if(header!==fields.join() || lines.length!==(source==='data'?210:240))throw Error(name);
      const rows=lines.map(l=>l.split(',').map(Number));
      if(rows.some(r=>r.length!==8 || r.some(x=>!Number.isFinite(x))))throw Error(name);
      const scaled=[header+',change'];
      // The last six observations are used as targets only. No cross-file windows.
      for(let t=0;t+6<rows.length;t++) {
        const x=rows[t].map((v,i)=>v/scales[i]);
        x.push((rows[t+6][7]-rows[t][7])/800);
        scaled.push(x.join(','));
      }
      const dest=source+'_'+name;
      fs.writeFileSync(path.join(dir,dest),scaled.join('\n')+'\n');
      files.push(dest);
    }
  }
  return files;
}
const options=['--number_threads','4','--training_filenames',...encode('train'),'--validation_filenames',...encode('valid'),
  '--time_offset','0','--normalize','none','--input_parameter_names',...fields,'--output_parameter_names','change',
  '--number_islands','3','--island_size','8','--max_genomes','1000','--genome_size_log','0',
  '--max_wallclock_seconds','120','--bp_iterations','12','--num_mutations','2',
  '--possible_node_types','simple','UGRNN','MGU','GRU','delta','--std_message_level','ERROR','--file_message_level','NONE'];
fs.writeFileSync(path.join(dir,'inputs.csv'),'file,sha256\n'+inputHash.map(x=>x.join(',')).join('\n')+'\n');
function validation(b) {
  // Windows EXAMM binary, skip metadata up to best validation loss.
  let p=46;
  for (const bytes of [1,1,4,1]) p+=4+bytes*b.readInt32LE(p);
  const mse=b.readDoubleLE(p);
  if (!Number.isFinite(mse) || mse<0 || mse>10) throw Error('Invalid EXAMM loss');
  return mse;
}
async function trial(tag) {
  const t=Date.now();
  await new Promise((resolve,reject)=>{
    const worker=spawn(exe,[...options,'--output_directory',tag],{cwd:dir,stdio:'inherit',windowsHide:true});
    worker.on('error',reject);
    worker.on('exit',code=>code===0?resolve():reject(Error('Failed '+tag+' exit '+code)));
  });
  const folder=path.join(dir,tag), seconds=(Date.now()-t)/1000;
  const files=fs.readdirSync(folder).filter(n=>/^global_best_genome_\d+\.bin$/.test(n));
  if(!files.length)throw Error('No winner for '+tag);
  const rows=fs.readFileSync(path.join(folder,'fitness_log.csv'),'utf8').trim().split(/\r?\n/);
  const inserted=rows.at(-1).split(',')[rows[0].split(',').indexOf('Inserted Genomes')];
  const entries=files.map(name=>{
    const contents=fs.readFileSync(path.join(folder,name));
    return {tag,seconds,inserted,name,validation_mse:validation(contents),sha256:crypto.createHash('sha256').update(contents).digest('hex')};
  }).sort((a,b)=>a.validation_mse-b.validation_mse);
  console.log(entries[0]);
  return entries[0];
}
(async()=>{
  const runs=await Promise.all(['trial1','trial2','trial3'].map(trial));
  const table=[Object.keys(runs[0]).join(','),...runs.map(r=>Object.values(r).join(','))];
  fs.writeFileSync(path.join(dir,'summary.csv'),table.join('\n')+'\n');
  const best=runs.sort((a,b)=>a.validation_mse-b.validation_mse)[0];
  fs.copyFileSync(path.join(dir,best.tag,best.name), path.join(dir,'winner.bin'));
  console.log('Validation selection:',best.tag,best.name);
})().catch(e=>{console.error(e);process.exitCode=1;});
