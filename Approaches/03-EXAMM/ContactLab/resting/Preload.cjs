// Node 18+. Generate additional, independent loaded-pair histories.
'use strict';
const fs=require('node:fs'), path=require('node:path');
if(process.argv.length!==3) throw Error('Usage: node Preload.cjs DEST');
const dir=path.resolve(process.argv[2]);
const header='ra,rb,mred,compression,vn,vt,kn,kt,zn,zt,mu,fn,ft';
const dt=2e-6, g=9.80665, solid=1600, bulk=960, steps=64;
const sieve=[1,1.19,1.41,1.68,2,2.36,2.8,3.35];
const mass=r=>solid*4*Math.PI/3*r*r*r;
const assert=(ok,msg)=>{if(!ok)throw Error(msg);};
// Lower and top sieve indices, initial and final depth (mm), transition
// duration (steps), initial overlap fraction, signed peak surface speed (mm/s).
// A duration of zero is an abrupt load change at step 12.
const plan=[
    [2,0, 1, 1, 0,1,0], [4,1, 8, 8, 0,1,0],
    [0,3,24,24, 0,1,0], [5,5,12,12, 0,1,0],
    [3,2, 3, 3, 0,.35,0], [1,6,10,10, 0,1.20,0],
    [6,0,40,40, 0,.70,0], [2,4,15,15, 0,1.08,0],
    [4,0, 2,50,32,1,0], [0,2,36, 9,25,1,0],
    [6,3, 4,30, 0,1,0], [3,5,13, 5, 0,1,0],
    [0,1, 1, 1, 0,1,15], [1,0, 3, 5, 0,.75,-13],
    [5,4, 6,25,38,1,8], [2,6,11, 6,34,1,-5],
    // Validation configurations use their own geometry and material draws.
    [1,3,14,14, 0,1,0], [6,1,18,18, 0,.55,0],
    [3,4, 7,20, 0,1,0], [4,2, 6, 2,28,1,-11],
];
function random(seed) {
    let state=seed>>>0;
    return (lo,hi)=>{
        state=(Math.imul(state,1664525)+1013904223)>>>0;
        return lo+(hi-lo)*state/4294967296;
    };
}
const used=new Set();
const traces=plan.map((spec,i)=>{
    const train=i<16, name=(train?'train':'valid')+String(train?37+i:9+i-16).padStart(2,'0')+'.csv';
    const [low,high,d0,d1,ramp,fraction,slip]=spec;
    const U=random((train?436297:857069)+Math.imul(7919,i));
    function radius(j){
        // Draw inside each original size interval, away from the representative
        // geometric mean used by the other protocols. Keep ra,rb below scale.
        const lower=sieve[j], upper=Math.min(3.16,sieve[j+1]);
        const center=Math.sqrt(lower*sieve[j+1]);
        let diameter;
        do { diameter=U(lower,upper); } while(Math.abs(diameter-center)<.005);
        const key=diameter.toFixed(10);
        assert(!used.has(key),name+' repeated diameter');
        used.add(key);
        return diameter*.0005;
    }
    const a=radius(low), b=radius(high), ma=mass(a), mb=mass(b), m=ma*mb/(ma+mb);
    const kn=U(115,295), kt=kn*U(.42,.78), zn=U(.065,.19), zt=U(.018,.075), mu=U(.31,.72);
    const cn=2*zn*Math.sqrt(kn*m), ct=2*zt*Math.sqrt(kt*m);
    const pressureLoad=mm=>g*(mb+mm*.001*bulk*Math.PI*b*b);
    const quality=dt*Math.sqrt(kn/m);
    assert(quality<.05 && Math.min(d0,d1)>=1 && Math.max(d0,d1)<=50,name+' invalid loading or resolution');
    let delta=fraction*pressureLoad(d0)/kn, va=0, vb=0, xi=0, sliding=0;
    const rows=[];
    for(let t=0;t<steps;t++){
        const u=t<12?0:ramp?Math.min(1,(t-11)/ramp):1;
        const depth=d0+(d1-d0)*(.5-.5*Math.cos(Math.PI*u));
        const load=pressureLoad(depth);
        // Positive velocities point upward. A is below B. A guided tangential
        // drive imposes slip independently of the freely responding axial DOF.
        const vn=va-vb;
        const drive=t<23?Math.sin(Math.PI*(t+1)/24):t<34?0:-.65*Math.sin(Math.PI*(t-33)/31);
        const vt=slip*.001*drive;
        const fn=Math.max(0,kn*delta+cn*vn);
        assert(delta>0 && fn>0,name+' lost contact at '+t);
        const trialXi=xi+vt*dt, trial=-kt*trialXi-ct*vt, limit=mu*fn;
        const ft=Math.max(-limit,Math.min(limit,trial));
        const slide=Math.abs(trial)>limit;
        sliding+=Number(slide);
        xi=slide?-(ft+ct*vt)/kt:trialXi;
        assert(Math.abs(ft+kt*xi+ct*vt)<1e-15 && Math.abs(ft)<=limit,name+' shear memory at '+t);
        const row=[a/.0016,b/.0016,m/.000013,delta/.000020,vn,vt,kn/300,kt/300,zn/.25,zt/.25,mu,fn/.032,ft/.032];
        assert(row.every(v=>Number.isFinite(v)&&Math.abs(v)<=1),name+' scale exceeded at '+t);
        rows.push(row);
        // Opposing external loads produce reduced-mass acceleration (load-fn)/m.
        // Advance speeds before overlap, keeping the centre of mass at rest.
        va+=(load-fn)*dt/ma;
        vb-=(load-fn)*dt/mb;
        delta+=(va-vb)*dt;
        assert(Math.abs(ma*va+mb*vb)<1e-19,name+' axial momentum drift');
    }
    const quiet=fraction===1 && d0===d1 && slip===0;
    if(quiet)assert(rows.every(r=>Math.abs(r[4])<1e-12 && Math.abs(r[11]*.032-pressureLoad(d0))<1e-15),name+' equilibrium drift');
    const str=v=>Math.abs(v)<5e-15?'0.00000000000000':v.toFixed(14);
    const text=[header,...rows.map(r=>r.map(str).join(','))].join('\n')+'\n';
    return {train,name,text,rows,quiet,sliding,quality};
});
fs.mkdirSync(dir,{recursive:true});
for(const train of [true,false]){
    const group=traces.filter(t=>t.train===train), rows=group.flatMap(t=>t.rows);
    const sliding=group.reduce((sum,t)=>sum+t.sliding,0);
    const force=rows.map(r=>r[11]*32000);
    console.log(train?'train':'valid',JSON.stringify({files:group.length,rows:rows.length,
        quiet:group.filter(t=>t.quiet).length,sliding,sticking:rows.length-sliding,
        min_uN:Math.min(...force),max_uN:Math.max(...force),max_dt_omega:Math.max(...group.map(t=>t.quality))}));
}
// Allow a repeat into an existing folder only if the files already agree.
for(const t of traces){
    const file=path.join(dir,t.name);
    if(fs.existsSync(file))assert(fs.readFileSync(file,'utf8')===t.text,'Different file already exists '+file);
}
for(const t of traces){
    const file=path.join(dir,t.name);
    if(!fs.existsSync(file))fs.writeFileSync(file,t.text,{flag:'wx'});
}
