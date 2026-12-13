// Independent post-export checks. No dependencies beyond Node.js.
'use strict';
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),assert=require('node:assert/strict');
const dir=process.argv[2]||__dirname,hash=crypto.createHash('sha256');
function read(file){
    const s=fs.readFileSync(path.join(dir,file),'utf8').replaceAll('\r\n','\n');
    hash.update(file+'\n'+s);
    const [header,...lines]=s.trimEnd().split('\n'),names=header.split(',');
    return lines.map(line=>{
        const v=line.split(',');assert.equal(v.length,names.length,file);
        return Object.fromEntries(names.map((k,i)=>[k,v[i]]));
    });
}
const cases=read('manifest.csv'),families=new Map(),totals={train:0,valid:0,test:0};
let clipped=0,forceError=0,ballisticError=0,windowBirths=0,recontacts=0,peakDt=0,maxFold=0;
let mixedTicks=0,rollingTicks=0,rollingWork=0;
assert.equal(cases.length,68);
assert.equal(new Set(cases.map(c=>c.seed)).size,cases.length);
for(const c of cases){
    const id=c.folder;
    if(!families.has(c.family))families.set(c.family,[]);
    families.get(c.family).push(c.split);
    const [input,final,history,map,rows]=[c.input,c.final,c.trajectory,c.episode_map,c.contacts].map(f=>read(id+'/'+f));
    for(const data of [input,final,history,map,rows])
        for(const row of data)for(const v of Object.values(row))assert(v!==''&&Number.isFinite(+v),id);
    assert.equal(+c.grains,input.length);assert.equal(input.length,final.length);
    assert.equal(+history.at(-1).tick,+c.ticks);
    assert.equal(rows.length,+c.rows);assert.equal(rows.length,64*map.length);assert.equal(map.length,+c.episodes);
    assert.equal(+c.dt_s,2e-6);
    assert.equal(new Set(map.map(m=>[m.i,m.j,m.birth_tick].join('/'))).size,map.length);
    const t=c.ticks*c.dt_s;
    const mixed=c.family==='MixedDensity',rolling=c.family==='RollingResistance';
    const mat=(mixed||rolling)?read(id+'/materials.csv'):null;
    if(mat){
        const [meas]=read(id+'/physics.csv');
        assert.equal(mat.length,input.length);
        assert.equal(new Set(mat.map(m=>m.density_kg_m3)).size,mixed?3:1);
        if(mixed){
            assert(+meas.mixed_pair_ticks>0&&+meas.mixed_pair_ticks<=+c.pair_ticks);
            assert(map.some(m=>mat[m.i].density_kg_m3!==mat[m.j].density_kg_m3));
            mixedTicks+=+meas.mixed_pair_ticks;
        }else{
            assert(+meas.rolling_pair_ticks>0&&+meas.rolling_pair_ticks<=+c.pair_ticks);
            assert(+meas.rolling_wall_ticks>0&&+meas.rolling_work_J<0&&+meas.peak_torque_Nm>0);
            rollingTicks+=+meas.rolling_pair_ticks;rollingWork+=+meas.rolling_work_J;
        }
    }
    for(const [i,a] of input.entries()){
        const b=final[i];
        assert.equal(a.r_m,b.r_m);assert.equal(a.m_kg,b.m_kg);
        const rho=mixed?[1240,1600,1980][(i+(+c.variant))%3]:1600;
        if(mat){
            assert.equal(+mat[i].id,i);assert.equal(+mat[i].density_kg_m3,rho);
            assert.equal(+mat[i].mu_roll,rolling?[.012,.065,.026,.041][c.variant]:0);
        }
        assert(Math.abs(a.m_kg-rho*4*Math.PI*a.r_m**3/3)<1e-18,id);
        assert(Math.abs(a.I_kg_m2-.4*a.m_kg*a.r_m**2)<1e-24,id);
        if(c.family==='FreeFall'){
            assert.equal(rows.length,0);assert.equal(+c.pair_ticks,0);
            assert(Math.abs(+b.vy+9.80665*t)<1e-10);
            const error=Math.abs(+b.y-a.y+.5*9.80665*t*t);
            assert(error<=.5*9.80665*t*c.dt_s+1e-10);
            ballisticError=Math.max(ballisticError,error);
        }
    }
    if(c.family!=='FreeFall')assert(map.length>=8,id);
    if(['MovingSlats','ToolSweep'].includes(c.family))assert(+c.tool_ticks>0,id);
    if(c.family==='NeighbourChange')assert(+c.recontacts>0,id);
    if(c.family==='LongRest')assert(t>=1&&map.some(m=>m.start_tick*c.dt_s>.4),id);
    for(const [k,m] of map.entries()){
        const first=rows[64*k],a=input[+m.i],b=input[+m.j];
        assert.equal(+m.pair,k+1);assert(+m.i<+m.j);
        assert(+m.start_tick>=+m.birth_tick&&+m.end_tick_inclusive<+c.ticks);
        assert.equal(m.end_tick_inclusive-m.start_tick,63);
        if(m.start_tick===m.birth_tick)windowBirths++;
        const mass=(a.m_kg*b.m_kg)/(+a.m_kg + +b.m_kg);
        const inputs=[a.r_m/.0016,b.r_m/.0016,mass/13e-6,null,null,null,c.kn/300,c.kt/300,c.zn/.25,c.zt/.25,+c.mu];
        for(let j=0;j<64;j++){
            const r=rows[k*64+j];
            assert.equal(r.pair,m.pair);assert.equal(+r.step,j);
            inputs.forEach((v,i)=>{
                if(v===null)return;
                assert.equal(r['x'+i],first['x'+i]);
                assert(Math.abs(v-r['x'+i])<1e-9,id);
            });
            assert(r.x3>0&&r.x3<=2.2&&Math.abs(r.x4)<=1&&r.x5>=0&&r.x5<=1,id);
            assert(r.fn>=0&&Math.abs(r.ft)<=r.x10*r.fn+1e-9,id);
            if(+r.x3===2.2||Math.abs(+r.x4)===1){clipped++;continue;}
            const ref=Math.max(0,c.kn*r.x3*20e-6+2*c.zn*Math.sqrt(c.kn*mass)*r.x4);
            forceError=Math.max(forceError,Math.abs(ref-.032*r.fn));
        }
    }
    totals[c.split]+=rows.length;recontacts+=+c.recontacts;
    peakDt=Math.max(peakDt,+c.max_dt_sqrt_kn_mred);
    maxFold=Math.max(maxFold,+c.freefall_discrete_error_m);
}
assert.equal(families.size,17);
console.log({mixedTicks,rollingTicks,rollingWork});
for(const s of families.values())assert.deepEqual(s.sort(),['test','train','train','valid']);
assert(forceError<1e-10&&peakDt<.05&&maxFold<1e-10);
console.log({totals,windowBirths,clipped,forceError,ballisticError,peakDt,recontacts,maxDiscreteError:maxFold,sha256:hash.digest('hex')});
