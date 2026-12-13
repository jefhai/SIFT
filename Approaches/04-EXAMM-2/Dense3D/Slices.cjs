// Exact planar intersections of the exported 3D spheres. Save compact
// rendering data, not a copy of the raw 29.6 MB position buffers.
'use strict';
const fs=require('node:fs'), path=require('node:path'), assert=require('node:assert/strict');
const [snap,bed,output]=process.argv.slice(2);
if(!output)throw Error('node Slices.cjs SNAPSHOT_DIR Bed.bin OUTPUT_DIR');
const plane=66, radiusBound=1.532, cell=3.1;
function sections(file){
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
fs.mkdirSync(output,{recursive:true});
const slices={Bed:sections(bed)};
for(const mode of ['baseline','spin','project','reset'])for(const f of [74,101,184,244]){
    const name=mode+'-'+f;
    slices[name]=sections(path.join(snap,name+'.bin'));
}
fs.writeFileSync(path.join(output,'slices.json'),JSON.stringify(slices)+'\n');
console.log('Built '+Object.keys(slices).length+' cross-sections at x = 66 mm.');
