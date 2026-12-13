// Independent checks of the exported SI fields. Node.js 18+.
'use strict';
const fs=require('node:fs'),path=require('node:path'),hash=require('node:crypto').createHash('sha256');
const assert=require('node:assert/strict'),root=process.argv[2]||__dirname;
function csv(name){
    const buffer=fs.readFileSync(path.join(root,name+'.csv'));
    hash.update(buffer);
    const [heading,...rows]=buffer.toString().trim().split(/\r?\n/),keys=heading.split(',');
    return rows.map(s=>{
        const fields=s.split(',');assert.equal(keys.length,fields.length,name);
        return Object.fromEntries(keys.map((k,i)=>{
            if(['folder','split','family','motion'].includes(k))return [k,fields[i]];
            assert(fields[i]!==''&&Number.isFinite(Number(fields[i])),name);return [k,+fields[i]];
        }));
    });
}
const V=(a,k='')=>['x','y','z'].map(s=>a[k+s]);
const dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0);
const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
const len=a=>Math.hypot(...a),mul=(a,k)=>a.map(x=>x*k);
const add=(a,b)=>a.map((x,j)=>x+b[j]),sub=(a,b)=>a.map((x,j)=>x-b[j]);
function local(p,b){const v=sub(V(b),V(p));return ['u','n','b'].map(k=>dot(V(p,k),v));}
function distance(c,p,b,holes){
    const [x,y,z]=local(p,b);
    const merge=(a,d)=>Math.hypot(Math.max(0,a),Math.max(0,d))+Math.min(0,Math.max(a,d));
    let q=merge(Math.abs(x)-c.half_width,Math.abs(z)-c.half_length),width=.020;
    for(const h of holes){
        const v=sub([x,0,z],V(h,'c')),a=V(h,'a');
        const d=h.radius-len(sub(v,mul(a,Math.max(-h.half_length,Math.min(h.half_length,dot(v,a))))));
        if(d>q){q=d;width=q>=-2*b.r?2*h.radius:.020;}
    }
    return [merge(q,Math.max(y,-c.thickness-y))-b.r,width];
}
const worst={},counts={},seeds=new Set();
function check(k,x,tolerance,where){
    worst[k]=Math.max(worst[k]||0,Math.abs(x));
    assert(Math.abs(x)<tolerance,where+' '+k+' '+x);
}
const cases=csv('manifest'),conv=csv('convergence');let sse=0,norm=0;
assert.equal(cases.length,96);assert.equal(conv.length,288);
for(const [index,c] of cases.entries()){
    const id=c.folder,read=s=>csv(id+'/'+s);
    assert(id===String(index+1).padStart(3,'0')+'-'+c.family+'-'+c.motion+'-'+c.split,id);
    const test=['DiagonalSlots','MixedApertures'].includes(c.family)||c.motion==='Chirp';
    assert.equal(c.split,test?'test':['Brake','Tilt','Sweep'].includes(c.motion)?'validation':'train');
    assert(!seeds.has(c.seed));seeds.add(c.seed);assert(c.h<=2e-6&&c.scale<.06);
    const stats=counts[c.split]??={cases:0,episodes:0,rows:0,active:0,nearAperture:0,activeAperture:0,
        moving:0,pressure:0,passages:0,recontacts:0,misses:0};
    stats.cases++;stats.passages+=c.passages;stats.recontacts+=c.recontacts;
    const holes=read('openings'),states=[...read('input'),...read('states')];
    const trace=read('trajectory'),audit=read('audit'),imp=read('impulses'),rows=read('contacts');
    assert.equal(rows.length,c.rows);assert.equal(c.episodes,rows.at(-1).episode+1);
    assert.equal(trace.length,c.frames+1);assert.equal(audit.length,c.frames);
    assert.equal(imp.length,c.grains*c.frames);assert.equal(states.length,imp.length+c.grains);
    const table=new Map();
    let prev;
    for(const r of rows){
        stats.rows++;if(r.step===0)stats.episodes++;
        if(prev&&prev.episode===r.episode)assert(prev.step+1===r.step&&prev.frame+1===r.frame&&prev.i===r.i);
        else assert(r.step===0&&r.episode===(prev?prev.episode+1:0));
        const index=r.frame*c.grains+r.i;assert(!table.has(index));table.set(index,r);prev=r;
        if(r.jn>0)stats.active++;
        if(r.clearance<.020){stats.nearAperture++;if(r.jn>0)stats.activeAperture++;}
        if(r.angular>0)stats.moving++;
        if(r.pressure>0)stats.pressure++;
    }
    let active=0,misses=0;
    for(let f=0;f<c.frames;f++){
        const p=trace[f],e=audit[f],shift=f*c.grains;
        check('rotation',len(sub(cross(V(p,'u'),V(p,'n')),V(p,'b'))),1e-9,id);
        let work=0,force=[0,0,0],energy0=0,energy1=0;
        for(let i=0;i<c.grains;i++){
            const k=shift+i,a=states[k],b=states[k+c.grains],s=imp[k];
            assert(a.i===i&&s.i===i&&a.frame===f&&s.frame===f);
            const kinetic=x=>.5*(x.mass*len(V(x,'v'))**2+x.inertia*len(V(x,'w'))**2);
            energy0+=kinetic(a);energy1+=kinetic(b);work+=s.work;
            force=add(force,V(s,'p'));
            const J=add(V(s,'jn'),V(s,'jt')),other=add(V(s,'p'),[0,-a.mass*9.80665*c.dt,0]);
            check('linear_Ns',len(sub(mul(sub(V(b,'v'),V(a,'v')),a.mass),add(J,other))),1e-14,id);
            check('angular_Nms',len(sub(mul(sub(V(b,'w'),V(a,'w')),a.inertia),add(V(s,'l'),V(s,'t')))),1e-17,id);
            assert(s.jn>=0&&len(V(s,'jn'))<=s.jn+1e-15&&len(V(s,'jt'))<=c.mu*s.jn+1e-15);
            const [gap,width]=distance(c,p,a,holes),r=table.get(k);
            if(!r){misses+=s.jn>0;continue;}
            check('radius',r.r-a.r,1e-12,id);
            check('mass',r.mass-a.mass,1e-14,id);
            check('distance_m',gap-r.gap,1e-10,id);check('width',width-r.clearance,1e-10,id);
            assert.equal(s.jn,r.jn);check('jt_Ns',r.jt-len(V(s,'jt')),1e-15,id);
            if(r.jn>0)active++;
            const n=V(r,'n'),wall=add(V(p,'v'),cross(V(p,'w'),sub(sub(V(a),V(p)),mul(n,gap+r.r))));
            check('normal_length',len(n)-1,1e-9,id);
            check('speed_m_s',len(sub(V(r,'vs'),wall)),1e-8,id);
            check('angular_rate',r.angular-len(V(p,'w')),1e-8,id);
            const v=sub(V(a,'v'),wall),slip=sub(sub(v,mul(n,dot(v,n))),mul(cross(V(a,'w'),n),r.r));
            check('approach',r.approach+dot(v,n),1e-8,id);check('slip',r.slip-len(slip),1e-8,id);
            assert(gap<=Math.max(1.25*r.r,Math.max(0,r.approach)*r.dt+.35*r.r)+1e-10);
            let packing=0,pressure=0;
            for(let j=0;j<c.grains;j++)if(j!==i){
                const z=states[shift+j],d=len(sub(V(a),V(z)))/(a.r+z.r);
                if(d<1.15)packing++;pressure+=Math.max(0,1-d);
            }
            assert.equal(r.packing,packing,id);check('pressure',r.pressure-pressure,1e-8,id);
        }
        check('pair_balance_Ns',len(force),1e-14,id);check('wall_work_J',work-e.tool_work,1e-14,id);
        check('kinetic_J',energy0-e.kinetic_before,1e-14,id);check('kinetic_J',energy1-e.kinetic_after,1e-14,id);
        check('kinetic_identity_J',e.energy_error,1e-15,id);assert(e.rolling_work<=0);
    }
    stats.misses+=misses;assert.equal(misses,c.missed);assert.equal(active,c.active);
    const refined=conv.filter(r=>r.folder===id);assert.equal(refined.length,3);
    for(const row of refined){
        assert.equal(row.refined,2*c.microsteps);sse+=row.impulse_error**2;norm+=row.impulse_reference**2;
        check('refined_m',row.max_dx,1e-4,id);check('refined_m_s',row.max_dv,.1,id);
        check('refined_rad_s',row.max_dw,200,id);
    }
}
const relativeL2=Math.sqrt(sse/norm);assert(relativeL2<.01);
console.log(JSON.stringify({counts,worst,relativeL2,sha256:hash.digest('hex')},null,2));
