// Independent audit of a completed Search.cpp experiment. Requires Node 18+.
// Usage: node Verify.cjs RESULTS_DIR. The only output is RESULTS_DIR/audit.json.
'use strict';
const fs = require('node:fs'), path = require('node:path'), crypto = require('node:crypto');
if (process.argv.length !== 3) throw Error('Usage: node Verify.cjs RESULTS_DIR');
const root = path.resolve(process.argv[2]);
const read = file => fs.readFileSync(path.join(root, file));
const sha = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
const assert = (ok, reason) => { if (!ok) throw Error(reason); };
const close = (a,b) => Math.abs(a-b) <= 8*Number.EPSILON*Math.max(1,Math.abs(b));
const mean = (rows, key) => rows.reduce((sum,r) => sum+r[key],0)/rows.length;

function csv(file, schema, textFields=[]) {
    const [head,...lines] = read(file).toString().trimEnd().split(/\r?\n/);
    assert(head === schema && lines.length, file+' missing rows or unexpected header');
    const keys = head.split(',');
    return lines.map((line,i) => {
        const values = line.split(','), at = file+' line '+(i+2);
        assert(values.length === keys.length, at+' wrong field count');
        return Object.fromEntries(keys.map((key,j) => {
            const value = values[j];
            if (textFields.includes(key)) return [key,value];
            assert(/^-?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i.test(value) &&
                   Number.isFinite(Number(value)), at+' invalid '+key);
            return [key,Number(value)];
        }));
    });
}

const {budget, seeds, flags} = JSON.parse(read('settings.json').toString());
const flag = key => {
    const i = flags.indexOf(key);
    assert(i >= 0 && i === flags.lastIndexOf(key), 'Missing or duplicate '+key);
    let end = i+1;
    while(end < flags.length && !flags[end].startsWith('--')) ++end;
    return flags.slice(i+1,end);
};
assert(Number.isSafeInteger(budget) && budget >= 4 && flag('--sift_budget').join() === String(budget), 'Bad budget');
assert(Array.isArray(seeds) && seeds.length && seeds.every(s=>Number.isInteger(s)&&s>0&&s<32000)
       && new Set(seeds).size===seeds.length, 'Invalid or duplicate seeds');
const workers = Number(flag('--number_threads').join());
assert(workers === 4 && flag('--time_offset').join() === '0' && flag('--normalize').join() === 'none', 'Unexpected training settings');
assert(flag('--input_parameter_names').join() === 'ra,rb,mred,compression,vn,vt,kn,kt,zn,zt,mu' &&
       flag('--output_parameter_names').join() === 'fn,ft', 'Wrong input or target fields');
assert(flag('--min_recurrent_depth').join()==='1' && flag('--max_recurrent_depth').join()==='1','Unexpected delays');
const files = (split,n) => Array.from({length:n}, (_,i) => split+String(i+1).padStart(2,'0')+'.csv');
const train=files('train',36), valid=files('valid',8), names=train.concat(valid);
assert(flag('--training_filenames').join()===train.join() && flag('--validation_filenames').join()===valid.join(),
       'Unexpected contact split or ordering');
const manifest=csv('inputs.csv','file,sha256',['file','sha256']);
assert(manifest.length===names.length,'Incomplete input manifest');
for (const [i,row] of manifest.entries()) {
    assert(row.file===names[i], 'Unexpected input manifest entry '+row.file);
    // A compact archive may omit copies of the reference data.
    const staged=path.join(root,row.file), source=path.resolve(__dirname,'../reference/data',row.file);
    const locations=[staged,source].filter(file=>fs.existsSync(file));
    assert(locations.length && locations.every(f=>sha(fs.readFileSync(f))===row.sha256), 'Input hash mismatch '+row.file);
}

const summary=csv('summary.csv','run,seed,mode,seconds,candidates,best_id,selection,validation_mse,sha256',['run','mode','sha256']);
const expected=new Set(seeds.flatMap(seed=>['force-'+seed,'physics-'+seed]));
assert(summary.length===expected.size, 'Incomplete paired runs');
const columns='order,id,validation_mse,energy,penetration,stability,failures,gains,gpu_us,bytes,live_params,stored_params,gpu_error,combined,selection,accepted,best_id';
const impacts=12, parity=0.001;
const eligible=r=>r.gpu_error<parity;
const score=r=>1000*r.validation_mse+2.5*r.energy+2*r.penetration+2*r.stability+
               2*r.gains/impacts+0.04*Math.min(40,r.gpu_us);
const logs=new Map();

// The Windows x64 native genome starts with an ID, training metadata and
// four length-prefixed records. The binary keeps the original force MSE.
function verifyGenome(row,winner) {
    const data=read(row.run+'/winner.bin');
    assert(sha(data)===row.sha256,row.run+' winner SHA-256 mismatch');
    const id=data.readInt32LE(0);
    let p=46;
    const advance=width=>{
        const n=data.readInt32LE(p);
        p+=4+width*n;
        assert(n>=0 && p<=data.length,row.run+' corrupted binary record');
        return n;
    };
    for(const width of [1,1,4,1])advance(width);
    const mse=data.readDoubleLE(p);
    p+=16;
    advance(8);
    const count=advance(8);
    assert(id===winner.id && mse===winner.validation_mse && count===winner.stored_params,
           row.run+' winner genome ID, MSE or parameter count mismatch');
    for(let i=0;i<count;i++)assert(Number.isFinite(data.readDoubleLE(p-8*(i+1))),row.run+' nonfinite candidate weight');
}

// Count unordered pairs ranked in strictly opposite order by validation MSE
// and combined score. Group equal MSEs before inserting into a Fenwick tree.
function reversals(rows) {
    const ordered=rows.slice().sort((a,b)=>a.validation_mse-b.validation_mse);
    const ranks=new Map([...new Set(rows.map(r=>r.combined))].sort((a,b)=>a-b).map((x,i)=>[x,i+1]));
    const tree=new Float64Array(ranks.size+1);
    let discordant=0, comparable=0;
    function prefix(i){let n=0;for(;i>0;i-=i&-i)n+=tree[i];return n;}
    for(let i=0,j;i<ordered.length;i=j) {
        j=i+1;
        while(j<ordered.length&&ordered[j].validation_mse===ordered[i].validation_mse)++j;
        for(let k=i;k<j;++k) {
            const rank=ranks.get(ordered[k].combined), worse=i-prefix(rank);
            discordant+=worse;
            comparable+=worse+prefix(rank-1);
        }
        for(let k=i;k<j;++k)for(let r=ranks.get(ordered[k].combined);r<tree.length;r+=r&-r)++tree[r];
    }
    return {ranking_reversals:discordant,comparable_pairs:comparable,reversal_fraction:comparable?discordant/comparable:null};
}

function verifyRun(s) {
    assert(s.run===s.mode+'-'+s.seed && expected.delete(s.run), 'Unexpected or duplicate run '+s.run);
    assert(s.candidates===budget && s.seconds>0,s.run+' bad summary budget or time');
    const file=s.run+'/candidates.csv', rows=csv(file,columns);
    assert(rows.length===budget,s.run+' incomplete candidate budget');
    logs.set(s.run,rows);
    const ids=new Map(), changes=[];
    let best, accepted=0, worstError=0, maxScoreDelta=0, betterMsePassedOver=0;
    for(const [i,r] of rows.entries()){
        const at=s.run+' candidate '+(i+1)+' ';
        assert(r.order===i+1 && Number.isSafeInteger(r.id)&&r.id>0&&!ids.has(r.id),at+'bad order or ID');
        ids.set(r.id,r);
        assert([r.failures,r.gains,r.bytes,r.live_params,r.stored_params,r.best_id].every(Number.isSafeInteger)
               && (r.accepted===0||r.accepted===1),at+'invalid integer fields');
        assert(r.failures>=0 && r.gains>=0 && r.failures+r.gains<=impacts,at+'impossible outcome counts');
        // Each failure contributes 5, each other trial contributes a loss in [0,4].
        const lo=5*r.failures/impacts, hi=4+r.failures/impacts;
        assert([r.energy,r.penetration,r.stability].every(x=>x>=lo-1e-12&&x<=hi+1e-12),at+'invalid impact component');
        assert(r.validation_mse>=0 && r.gpu_us>0 && r.gpu_error>=0 && r.bytes>=0 && r.bytes<=256 &&
               r.bytes%4===0 && r.live_params>0 && r.live_params<=r.stored_params,at+'invalid cost or accuracy component');
        const combined=score(r);
        const selection=eligible(r)?(s.mode==='physics'?combined:r.validation_mse):1e6+r.validation_mse;
        assert(close(r.combined,combined)&&close(r.selection,selection),at+'objective or parity penalty mismatch');
        maxScoreDelta=Math.max(maxScoreDelta,Math.abs(r.combined-combined));
        worstError=Math.max(worstError,r.gpu_error);
        accepted+=r.accepted;
        if(!best || r.selection<best.selection){
            assert(r.accepted===1,at+'new champion was rejected');
            if(best && eligible(best) && eligible(r) && r.validation_mse>best.validation_mse)
                changes.push({previous_id:best.id,id:r.id,old_mse:best.validation_mse,new_mse:r.validation_mse,
                              old_score:best.selection,new_score:r.selection});
            best=r;
        } else if(eligible(r)&&eligible(best)&&r.validation_mse<best.validation_mse&&r.selection>best.selection)
            ++betterMsePassedOver;
        const reported=ids.get(r.best_id);
        // Exact score ties can keep either accepted champion until final selection.
        assert(reported?.accepted===1 && reported.selection===best.selection,at+'incorrect cumulative best_id');
    }
    assert(eligible(best) && best.selection<1e6 && rows.at(-1).best_id===best.id &&
           best.id===s.best_id && best.selection===s.selection && best.validation_mse===s.validation_mse,
           s.run+' incorrect final winner or summary');
    verifyGenome(s,best);
    const ok=rows.filter(eligible);
    const statistics={};
    for(const key of ['validation_mse','combined','selection','gpu_us']){
        const vals=ok.map(r=>r[key]).sort((a,b)=>a-b), mid=Math.floor(vals.length/2);
        statistics[key]={min:vals[0],mean:mean(ok,key),median:(vals[mid]+vals[(vals.length-1)>>1])/2,max:vals.at(-1)};
    }
    return {run:s.run,seed:s.seed,mode:s.mode,seconds:s.seconds,candidates:rows.length,accepted,
            candidate_log_sha256:sha(read(file)),parity_rejected:rows.length-ok.length,
            maximum_gpu_error:worstError,maximum_formula_difference:maxScoreDelta,
            winner:{...best,file:s.run+'/winner.bin',sha256:s.sha256},
            ...reversals(ok),champion_changes_with_worse_mse:changes.length,changes,
            lower_mse_lost_to_incumbent:betterMsePassedOver,
            lower_mse_than_winner:ok.filter(r=>r.validation_mse<best.validation_mse).length,
            lower_combined_than_winner:ok.filter(r=>r.combined<best.combined).length,
            eligible_statistics:statistics};
}
const runs=summary.map(verifyRun);
const pairs=seeds.map(seed=>{
    const f=logs.get('force-'+seed), p=logs.get('physics-'+seed);
    // Time, shader rounding, insertion and ranking are intentionally excluded.
    const keys='id validation_mse energy penetration stability failures gains bytes live_params stored_params'.split(' ');
    const same=(r,i)=>keys.every(k=>r[k]===p[i][k]);
    const first=f.findIndex((r,i)=>!same(r,i));
    const firstRanking=f.findIndex((r,i)=>r.best_id!==p[i].best_id);
    return {seed,first_batch_size:workers,first_batch_matches:f.slice(0,workers).filter(same).length,
        matching_prefix:first<0?budget:first,first_different_candidate:first<0?null:first+1,
        first_different_best_id_at_order:firstRanking<0?null:firstRanking+1,
        all_aligned_matches:f.filter(same).length};
});
const by_mode={};
for(const mode of ['force','physics']){
    const subset=runs.filter(r=>r.mode===mode);
    const winner=subset.reduce((a,b)=>b.winner.selection<a.winner.selection?b:a);
    by_mode[mode]={runs:subset.length,lowest_selection_run:winner.run,winner_file:winner.winner.file,
        sha256:winner.winner.sha256,mean_ranking_reversals:mean(subset,'ranking_reversals'),
        mean_champion_changes_with_worse_mse:mean(subset,'champion_changes_with_worse_mse'),
        mean_lower_mse_than_winner:mean(subset,'lower_mse_than_winner'),
        mean_winner_mse:mean(subset.map(r=>r.winner),'validation_mse'),
        mean_winner_combined:mean(subset.map(r=>r.winner),'combined')};
}
const output={verified:true,budget_per_run:budget,total_candidates:budget*runs.length,
    input_manifest_sha256:sha(read('inputs.csv')),settings_sha256:sha(read('settings.json')),
    summary_sha256:sha(read('summary.csv')),parity_limit_exclusive:parity,impacts_per_candidate:impacts,
    definitions:{
        ranking_reversals:'Eligible pairs strictly ordered in opposite directions by MSE and combined score. Ties excluded.',
        champion_changes_with_worse_mse:'New eligible selection leader whose MSE exceeds that of the preceding eligible leader.',
        lower_mse_than_winner:'Eligible candidates with strictly smaller validation MSE than the selected genome.',
        matching_prefix:'Consecutive identical candidate IDs, MSEs, physical losses, impact counts, memory and parameter sizes from order 1.',
        by_mode:'Means across independent seeds within an arm. Rankings compare the candidates observed in each run only.',
        scope:'Checks recorded components, objectives, rankings and saved genomes. No holdout data, retraining or timing replay.'},
    mean_first_batch_matches:mean(pairs,'first_batch_matches'),mean_matching_prefix:mean(pairs,'matching_prefix'),
    by_mode,pairs,runs};
fs.writeFileSync(path.join(root,'audit.json'),JSON.stringify(output,null,2)+'\n');
console.log('Verified',runs.length,'runs,',output.total_candidates,'candidates. Results in',path.join(root,'audit.json'));
