// Independent numeric checks on the CSV records. Node.js 18+, no dependencies.
'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const root=process.argv[2]||__dirname;
const digest=crypto.createHash('sha256');
function read(file){
    const buffer=fs.readFileSync(path.join(root,file));
    digest.update(buffer);
    const [header,...rows]=buffer.toString().trim().split(/\r?\n/);
    const keys=header.split(',');
    return rows.map(line=>{
        const parts=line.split(',');
        assert.equal(parts.length,keys.length,file);
        const row={};
        for(let k=0;k<keys.length;k++){
            const value=['folder','family','split'].includes(keys[k])?parts[k]:Number(parts[k]);
            assert(parts[k]!==''&&(typeof value==='string'||Number.isFinite(value)),file);
            row[keys[k]]=value;
        }
        return row;
    });
}
const norm=u=>Math.hypot(...u),mul=(a,s)=>a.map(v=>v*s),dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0);
const add=(a,b)=>a.map((v,i)=>v+b[i]),sub=(a,b)=>a.map((v,i)=>v-b[i]);
const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
const V=(o,key='')=>['x','y','z'].map(k=>o[key+k]);
const near=(a,b,tol,id)=>assert(Math.abs(a-b)<=tol,id+' '+a+' vs '+b);
const set=read('manifest.csv'),convergence=read('convergence.csv');
const totals={},families=new Map(),seeds=new Set(),tools=new Map(),counts={rows:0,histories:0,recontacts:0,misses:0,transverse:0};
const worst={};
function error(key,e,limit,id){
    worst[key]=Math.max(worst[key]||0,e);
    assert(e<limit,id+' '+key+' '+e+' > '+limit);
}
assert.equal(set.length,132);assert.equal(convergence.length,396);
let impulseError=0,impulseRef=0;
for(const [index,c] of set.entries()){
    const id=c.folder;
    assert.equal(id.slice(0,3),String(index+1).padStart(3,'0'));
    assert(id.endsWith('-d'+c.division));
    assert(!seeds.has(c.seed));seeds.add(c.seed);
    near(c.dt*c.division,1/480,1e-15,id);
    assert.equal(c.microsteps,Math.ceil(1042/c.division));near(c.h*c.microsteps,c.dt,1e-15,id);
    assert(c.max_h_sqrt_kn_m<.06&&c.rolling_work<=0);
    const key=c.family+'/'+c.division;
    if(!families.has(key))families.set(key,[]);
    families.get(key).push(c.split);
    if(!totals[c.split])totals[c.split]={cases:0,episodes:0,rows:0};
    const totalsHere=totals[c.split];totalsHere.cases++;
    const rows=name=>read(id+'/'+name+'.csv');
    const input=rows('input'),states=[...input,...rows('states')],springs=rows('springs');
    const trajectory=rows('trajectory'),events=rows('events'),walls=rows('walls'),pairs=rows('impulses');
    assert.equal(c.grains,input.length);assert.equal(c.frames,trajectory.length);
    assert.equal(pairs.length,c.rows);assert.equal(pairs.at(-1).pair,c.episodes);
    totalsHere.rows+=pairs.length;totalsHere.episodes+=c.episodes;
    counts.rows+=pairs.length;counts.recontacts+=c.recontacts;
    assert.equal(states.length,c.grains*(c.frames+1));
    assert.equal(events.filter(e=>e.j<c.grains&&e.begin).length,c.births);
    const energy=new Float64Array(c.frames+1),J=[],L=[],work=new Float64Array(c.frames),normal=new Float64Array(c.frames);
    for(const [s,a] of states.entries()){
        assert.equal(a.frame*c.grains+a.i,s,id);
        near(a.mass,4*Math.PI/3*a.r**3*a.density,3e-15,id);
        near(a.inertia,.4*a.mass*a.r**2,2e-21,id);
        energy[a.frame]+=.5*(a.mass*norm(V(a,'v'))**2+a.inertia*norm(V(a,'w'))**2);
        J.push([0,0,0]);L.push([0,0,0]);
    }
    for(const a of springs){
        near(dot(V(a,'n'),V(a,'xi_')),0,1e-16,id);
        assert(a.i<a.j&&a.j<c.grains+8&&a.frame<=c.frames);
    }
    let last;
    for(const r of pairs){
        const i=r.frame*c.grains+r.i,j=r.frame*c.grains+r.j,a=states[i],b=states[j];
        assert(r.i<r.j&&r.j<c.grains&&r.frame<c.frames);
        if(last&&last.pair===r.pair){
            assert.equal(r.step,last.step+1);assert.equal(r.frame,last.frame+1);
            assert(r.connected&&last.i===r.i&&last.j===r.j&&last.ends===0);
            counts.histories++;
        }else assert(r.step===0&&r.pair===(last?last.pair+1:1),id);
        last=r;
        assert(r.active_ticks<=c.microsteps&&r.jn>=0);
        if(!r.active_ticks)counts.misses++;
        if(Math.abs(r.js)>1e-13)counts.transverse++;
        assert(Math.hypot(r.jt,r.js)<=r.mu*r.jn+2e-14,id);
        const n=V(r,'n'),t=V(r,'t');
        near(dot(n,t),0,2e-8,id);near(norm(n),1,1e-9,id);near(norm(t),1,1e-9,id);
        near(r.ra,a.r,1e-13,id);near(r.rb,b.r,1e-13,id);
        near(r.mred,a.mass*b.mass/(a.mass+b.mass),1e-15,id);
        near(r.depth,a.r+b.r-norm(sub(V(a),V(b))),2e-12,id);
        const h=.5*Math.max(r.depth,0);
        const rel=sub(sub(V(a,'v'),V(b,'v')),cross(add(mul(V(a,'w'),a.r-h),mul(V(b,'w'),b.r-h)),n));
        near(r.approach,-dot(rel,n),2e-10,id);
        near(r.slip,norm(add(rel,mul(n,r.approach))),2e-10,id);
        J[i]=add(J[i],V(r,'j'));J[j]=sub(J[j],V(r,'j'));
        L[i]=add(L[i],V(r,'li'));L[j]=add(L[j],V(r,'lj'));
    }
    for(const r of walls){
        const i=r.frame*c.grains+r.i;
        assert(r.j>=c.grains&&r.j<c.grains+8&&r.active_ticks<=c.microsteps);
        J[i]=add(J[i],V(r,'j'));L[i]=add(L[i],V(r,'li'));
        work[r.frame]+=r.wall_work;normal[r.frame]+=r.jn;
    }
    if(['SlatEdge','SlopingRail','ScoopCorner'].includes(c.family)){
        assert(c.tool_ticks>0&&work.some(x=>Math.abs(x)>1e-14),id);
        tools.set(c.family,(tools.get(c.family)||0)+c.tool_ticks);
    }
    for(const [f,e] of trajectory.entries()){
        near(e.kinetic_before,energy[f],2e-15,id);near(e.kinetic_after,energy[f+1],2e-15,id);
        near(e.wall_work,work[f],2e-15,id);near(e.wall_normal_Ns,normal[f],2e-14,id);
        near(e.dissipated,e.kinetic_before-e.kinetic_after+e.elastic_before-e.elastic_after+e.body_work+e.wall_work,3e-15,id);
        error('work_J',Math.abs(e.energy_error),1e-15,id);
        let body=0;
        for(let k=0;k<c.grains;k++){
            const i=f*c.grains+k,a=states[i],b=states[i+c.grains];
            let load=c.family==='DensePocket'?c.load:1;
            if(k===c.grains-1&&(c.family==='LoadedRest'||(c.family==='LoadRelease'&&f<c.frames/4)))load+=c.load;
            const force=-9.80665*load*a.mass;
            body+=force*(b.y-a.y);
            J[i][1]+=force*c.dt;
            error('momentum_Ns',norm(sub(mul(sub(V(b,'v'),V(a,'v')),a.mass),J[i])),5e-15,id);
            error('angular_Nms',norm(sub(mul(sub(V(b,'w'),V(a,'w')),a.inertia),L[i])),5e-18,id);
            if(c.family==='LoadedRest')error('rest_m_s',norm(V(b,'v')),1e-8,id);
        }
        near(body,e.body_work,2e-15,id);
    }
    const comparison=convergence.filter(d=>d.folder===id);
    assert.deepEqual(comparison.map(d=>d.frame),[0,c.frames/2,c.frames-1]);
    for(const r of comparison){
        assert(r.steps===c.microsteps&&r.refined_steps===2*c.microsteps);
        error('refined_position_m',r.max_dx_m,1e-4,id);
        error('refined_velocity_m_s',r.max_dv_m_s,.1,id);
        error('refined_spin_rad_s',r.max_dw_rad_s,200,id);
        impulseError+=r.pair_impulse_l2_error_Ns**2;impulseRef+=r.pair_impulse_l2_reference_Ns**2;
    }
}
assert.equal(families.size,33);
for(const cases of families.values())assert.deepEqual(cases,['train','train','valid','test']);
assert(counts.transverse>0&&counts.misses>0&&counts.histories>0&&counts.recontacts>0);
const relativeImpulseL2=Math.sqrt(impulseError/impulseRef);
assert(relativeImpulseL2<.025);
console.log(JSON.stringify({totals,counts,tools:Object.fromEntries(tools),worst,relativeImpulseL2,sha256:digest.digest('hex')},null,2));
