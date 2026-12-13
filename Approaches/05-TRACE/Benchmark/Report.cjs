// Offline benchmark report, using the same intersection math as Dense3D/Slices.
'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const dir=process.argv[2],file=f=>path.join(dir,f);
if(!dir)throw Error('Usage: node Report.cjs RESULTS_DIR');
const radiusBound=1.532,cell=3.1;
function sections(file,plane){
    const buf=fs.readFileSync(file),a=new Float32Array(buf.buffer,buf.byteOffset,buf.length/4);
    assert.equal(a.length,1850398*4);
    const bins=new Map(), discs=[];
    const key=(y,z)=>Math.floor(y/cell)*512+Math.floor((z+200)/cell);
    for(let k=0;k<a.length;k+=4){
        const x=a[k]*1000-plane;
        if(Math.abs(x)>3*radiusBound)continue;
        const y=a[k+1]*1000,z=a[k+2]*1000,r=a[k+3]*1000,b=key(y,z);
        assert(r>0&&r<=radiusBound&&y>=0&&Math.abs(z)<176);
        if(!bins.has(b))bins.set(b,[]);
        const p={x,y,z,r,b};
        bins.get(b).push(p);
        if(Math.abs(x)<r)discs.push(p);
    }
    // z and y in 0.01mm units, disk radius in 0.001mm, peak overlap
    // in 0.01% of combined radii. Include neighbours outside the cut.
    const raw=Buffer.alloc(discs.length*8);
    for(const [i,p] of discs.entries()){
        let peak=0;
        for(const dy of [-512,0,512])for(const dz of [-1,0,1]){
            for(const q of bins.get(p.b+dy+dz)||[]){
                if(p===q)continue;
                const ratio=1-Math.sqrt((p.x-q.x)**2+(p.y-q.y)**2+(p.z-q.z)**2)/(p.r+q.r);
                peak=Math.max(peak,ratio);
            }
        }
        const values=[100*(p.z+175),100*p.y,1000*Math.sqrt(p.r*p.r-p.x*p.x),10000*peak];
        values.forEach((v,j)=>raw.writeUInt16LE(Math.round(v),8*i+2*j));
    }
    return raw.toString('base64');
}

function table(name){
    const [fields,...rows]=fs.readFileSync(file(name+'.csv'),'utf8').trim().split(/\r?\n/);
    const keys=fields.split(',');
    return rows.map(row=>Object.fromEntries(row.split(',').map((a,i)=>[keys[i],isNaN(+a)?a:+a])));
}
const summary=table('summary'),geometry=table('geometry'),timings=table('timings');
const modes=['baseline','trace','trace-half','examm3','examm3-half'];
const planes={straight:66,tilt:-34,reverse:-34};
const snaps={},plot={};
const fromBinary=fs.existsSync(file('captures'));
const cuts=fromBinary?{}:JSON.parse(fs.readFileSync(file('cuts.json'),'utf8'));
for(const name of Object.keys(planes)){
    const plane=planes[name];
    for(const m of modes){
        const run=m+'-'+name+'-1',results=summary.find(r=>r.run===run);
        assert(results&&results.last_frame===244&&!results.overflow);
        const t=timings.filter(r=>r.run===run);
        assert(t.length===244&&t.every(r=>r.samples===r.frame));
        if(m!=='baseline')assert(m.endsWith('-half')?results.passes>0:results.passes===0);
        plot[run]=t.map(r=>+r.gpu_ms.toFixed(4));
        for(const f of [74,244]){
            const id=run+'-'+f;
            const g=geometry.find(r=>r.snapshot===id);
            assert(g&&g.grains===1850398);
            if(fromBinary)cuts[id]=sections(file('captures/'+id+'.bin'),plane);
            assert(cuts[id]&&Buffer.from(cuts[id],'base64').length%8===0);
            snaps[id]=g;
        }
    }
}
if(fromBinary)fs.writeFileSync(file('cuts.json'),JSON.stringify(cuts)+'\n');
const payload=JSON.stringify({summary,plot,modes,planes,cuts,snaps}).replaceAll('<','\\u003c');
const template=fs.readFileSync(path.join(__dirname,'Viewer.html'),'utf8');
assert(template.includes('/*TABLES*/null'));
fs.writeFileSync(file('Report.html'),template.replace('/*TABLES*/null',()=>payload));
console.log(summary.length+' runs, '+Object.keys(cuts).length+' sections, '+timings.length+' timed intervals.');
