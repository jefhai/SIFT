// Measure exposure to moving fixtures in the selected training split.
// Each record covers an interval. Contacts inside it need not be simultaneous.
'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
function table(file){
    const [head,...rows]=fs.readFileSync(path.join(__dirname,'..',file),'utf8').trim().split(/\r?\n/);
    const cols=head.split(',');
    return rows.map(line=>{
        const cells=line.split(',');
        assert.equal(cells.length,cols.length);
        return Object.fromEntries(cols.map((k,j)=>[k,cells[j]]));
    });
}
const sequences=table('Evolution/Winners/sequences.csv').filter(s=>s.split==='train');
const cases=table('Data/manifest.csv').filter(s=>s.split==='train');
const total=(rows,key)=>rows.reduce((a,x)=>a+Number(x[key]),0);
const stats=new Map();
// Wall numbers match the moving surfaces in Data/Generate.cpp.
const tool={SlatEdge:[5,6,7],SlopingRail:[2],ScoopCorner:[2,4]};
for(const c of cases){
    const name=Object.hasOwn(tool,c.family)?c.family:'Other';
    if(!stats.has(name))stats.set(name,{cases:0,episodes:0,intervals:0,tool_contact:0,positive_normal:0});
    const a=stats.get(name);
    const selected=sequences.filter(s=>s.folder===c.folder);
    const pairs=new Map(selected.map(s=>[s.pair,Number(s.steps)]));
    assert.equal(pairs.size,selected.length);
    const rows=table('Data/'+c.folder+'/impulses.csv').filter(r=>+r.step<pairs.get(r.pair));
    assert.equal(rows.length,total(selected,'steps'),c.folder);
    a.cases++;
    a.episodes+=selected.length;
    a.intervals+=rows.length;
    if(name==='Other')continue;
    const contacts=table('Data/'+c.folder+'/walls.csv').filter(w=>tool[name].includes(w.j-c.grains));
    assert.equal(total(contacts,'active_ticks'),Number(c.tool_ticks),c.folder);
    const active=new Set(contacts.map(w=>w.frame+'/'+w.i));
    const positive=new Set(contacts.filter(w=>Number(w.jn)>0).map(w=>w.frame+'/'+w.i));
    for(const r of rows){
        assert(+r.i<c.grains && +r.j<c.grains);
        const hit=set=>set.has(r.frame+'/'+r.i)||set.has(r.frame+'/'+r.j);
        if(hit(active))a.tool_contact++;
        if(hit(positive))a.positive_normal++;
    }
}
const cols=Object.keys(stats.get('Other'));
const totals=cols.map(k=>total([...stats.values()],k));
assert.equal(totals[1],sequences.length);
assert.equal(totals[2],total(sequences,'steps'));
console.log('family,'+cols.join(','));
for(const [name,a] of stats)console.log([name,...Object.values(a)].join(','));
console.log(['Total',...totals].join(','));
