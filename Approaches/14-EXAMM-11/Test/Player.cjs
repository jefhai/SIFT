// Parse a completed Windows -sift-check log. The player's load/reload
// success flag alone cannot detect a volumetric collapse of the bed.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs');
assert(process.argv[2],'node Player.cjs PATH_TO_PLAYER_LOG');
const lines=fs.readFileSync(process.argv[2],'utf8').split(/\r?\n/)
    .filter(x=>x.startsWith('SIFT | ')).map(x=>x.slice(7));
assert(lines.includes('PASS repeated scene load'),'Incomplete player cycle');
const cycles=lines.filter(x=>x.startsWith('cycle ')).map(x=>x.split(' ')[1]);
const reloads=lines.filter(x=>x.startsWith('fresh reload ')).map(x=>x.split(' ')[2]);
const recurrent=['EXAMM','EXAMM2','TRACE','EXAMM3','EXAMM4','EXAMM5','EXAMM6','EXAMM7','EXAMM8','EXAMM9','EXAMM10','EXAMM11'];
assert.deepEqual(cycles.slice().sort(),[...recurrent,'Talus','Grain'].sort());
assert.deepEqual(reloads.slice().sort(),recurrent.slice().sort());
const tests=[],labels=['start','lift','after_tip','before_reset','reset','reload','reload_check'];
let active=false;
for(const line of lines){
    if(line.startsWith('entering '))active=line==='entering EXAMM11';
    if(!active)continue;
    if(line.startsWith('checked ')){
        const m=/^checked (\d+) grains, ([\d.]+) kg, (\d+) above 75 mm, mean ([\d.]+) mm, top ([\d.]+) mm$/.exec(line);
        assert(m,'Unexpected player measurement');
        const [n,kg,high,mean,top]=m.slice(1).map(Number);
        assert(n===1850398 && Math.abs(kg-8.357808)<.00001 && high<=n);
        assert(mean>20 && top>=mean && top<500,'Invalid or collapsed bed at '+labels[tests.length]);
        tests.push([labels[tests.length],n,kg,high,mean,top]);
    }
}
assert.equal(tests.length,labels.length);
assert(tests[1][3]>0,'No lift');
for(const i of [4,5,6])assert.deepEqual(tests[0].slice(1),tests[i].slice(1),'Dirty reset or reload');
console.log('stage,grains,kg,above_75_mm,mean_y_mm,top_mm');
for(const t of tests)console.log(t.join(','));
console.error('PASS '+cycles.length+' player scenes, '+reloads.length+' reloads, EXAMM - 11 bed and freshness checks');
