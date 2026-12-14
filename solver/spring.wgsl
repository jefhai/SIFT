// Archived EXAMM-2 and EXAMM-4. Each owner gathers its directed contacts,
// using the partner ID to retrieve spring and delayed state from the last tick.
struct Page { key:array<vec4u,4>, strain:array<vec4u,4> }
@group(0) @binding(9) var<storage,read_write> owners:array<vec4u>;
@group(0) @binding(10) var<storage,read_write> oldPages:array<Page>;
@group(0) @binding(11) var<storage,read_write> pages:array<Page>;
const pools=2048u;

fn signNZ(a:vec2f)->vec2f {return select(vec2f(1.),vec2f(-1.),a<vec2f());}
fn packNormal(n:vec3f)->u32{
    var p=n.xy/(abs(n.x)+abs(n.y)+abs(n.z));
    if(n.z<0.){p=(vec2f(1.)-abs(p.yx))*signNZ(p);}
    let q=vec2u(round(saturate(.5*p+vec2f(.5))*65535.));
    return q.x|(q.y<<16u);
}
fn unpackNormal(word:u32)->vec3f{
    let p=vec2f(vec2u(word&65535u,word>>16u))*(2./65535.)-vec2f(1.);
    var n=vec3f(p,1.-abs(p.x)-abs(p.y));
    if(n.z<0.){n=vec3f((vec2f(1.)-abs(p.yx))*signNZ(p),n.z);}
    return normalize(n);
}
fn transport(spring:vec3f,oldN:vec3f,n:vec3f,twist:f32)->vec3f{
    let s2=dot(spring,spring);
    if(s2<1e-32){return vec3f();}
    var axis=cross(oldN,n);
    let a2=dot(axis,axis);
    var t=spring;
    if(a2>1e-12){
        let sn=sqrt(a2);
        let cs=clamp(dot(oldN,n),-1.,1.);
        axis/=sn;
        t=cs*spring+sn*cross(axis,spring)+(1.-cs)*dot(axis,spring)*axis;
    }
    t-=dot(t,n)*n;
    let t2=dot(t,t);
    if(t2<1e-32){return vec3f();}
    t*=sqrt(s2/t2);
    return cos(twist)*t+sin(twist)*cross(n,t);
}
fn angularVelocity(id:u32)->vec3f {
    if(!spinEnabled){return vec3f();}
    return bitcast<vec3f>(owners[id+(2u-(c.tick&1u))*c.capacity].xyz);
}
fn writeOmega(id:u32,v:vec3f){
    if(spinEnabled){owners[id+(1u+(c.tick&1u))*c.capacity]=vec4u(bitcast<vec3u>(v),0u);}
}

@compute @workgroup_size(256)
fn Predict(@builtin(global_invocation_id) gid:vec3u) {
    let id=gid.x;
    if(id<pools){atomicStore(&wake[c.capacity+id],0u);}
    if(id>=c.count){return;}
    var p=pos[id];
    if(p.w<=0.){return;}
    var v=motion[id];
    if(needsWake(id,p.xyz)){v.w=0.;}
    if(v.w<Rest){
        v.y-=gravity*c.center.w;
        p=vec4f(p.xyz+v.xyz*c.center.w,p.w);
    }
    previous[id]=p;
    travel[id]=v;
    insertGrain(id,p.xyz);
}

fn allocateBlock(id:u32)->u32 {
    let pool=id&(pools-1u);
    let blockIndex=atomicAdd(&wake[c.capacity+pool],1u);
    let page=blockIndex*pools+pool;
    if(page>=arrayLength(&pages)){
        atomicAdd(&wake[c.capacity+pools],1u);
        return 0u;
    }
    return page+1u;
}

struct History {hidden:vec3f, strain:vec3f, normal:vec3f, retained:bool}
fn findState(list:vec2u,key:u32)->History {
    var page=list.x;
    var used=list.y;
    while(used>0u && page!=0u){
        let n=((used-1u)&3u)+1u;
        for(var k=0u;k<n;k++){
            let old=oldPages[page-1u].key[k];
            if(old.x==key){
                let xi=bitcast<vec3f>(oldPages[page-1u].strain[k].xyz);
                if(spinEnabled){
                    return History(vec3f(bitcast<vec2f>(old.yz),0.),xi,unpackNormal(old.w),true);
                }
                return History(bitcast<vec3f>(old.yzw),xi,vec3f(),true);
            }
        }
        used-=n;
        page=oldPages[page-1u].strain[0].w;
    }
    return History();
}

@compute @workgroup_size(128)
fn Solve(@builtin(global_invocation_id) gid:vec3u){
    let id=gid.x;
    if(id>=c.count || pos[id].w<=0.){return;}
    let s=travel[id];
    if(s.w>=Rest){
        owners[id]=vec4u();
        writeOmega(id,vec3f());
        return;
    }
    let dt=c.center.w;
    var omega=angularVelocity(id);
    var domega=vec3f();
    let a=previous[id];
    var p=a.xyz;
    let r=a.w;
    var dp=vec3f();
    var dv=vec3f();
    var v=s.xyz;
    let list=select(owners[id].xy,vec2u(),motion[id].w>=Rest);
    var head=0u;
    var used=0u;
    let extent=vec3f(r+.001533);
    let lo=cell(p-extent);
    let hi=cell(p+extent);
    let m=r*r*r;
    var contacts=0.;
    var support=0.;
    var stability=0.;
    for(var y=lo.y;y<=hi.y;y++){
        for(var z=lo.z;z<=hi.z;z++){
            let start=indexOf(vec3i(lo.x,y,z));
            for(var x=lo.x;x<=hi.x;x++){
                var next=atomicLoad(&grid[start+u32(x-lo.x)]);
                while(next!=0u){
                    let j=next-1u;
                    next=links[j];
                    if(j==id){continue;}
                    let b=previous[j];
                    let delta=p-b.xyz;
                    let rr=r+b.w;
                    let d2=dot(delta,delta);
                    if(d2>=rr*rr){
                        if(d2<(rr+.00023)*(rr+.00023) && delta.y<-.0004 &&
                           dot(v,delta)>.000045 && travel[j].w>=Rest){atomicOr(&wake[j],1u);}
                        continue;
                    }
                    let d=sqrt(max(d2,1.e-16));
                    let n=select(vec3f(0,select(-1.,1.,id>j),0),delta/d,d2>1e-16);
                    let depth=rr-d;
                    let other=travel[j];
                    if(n.y>.18 && other.y>-.085 && dot(other.xyz,other.xyz)<.018){
                        support+=n.y;
                        stability=max(stability,n.y);
                    }
                    let mb=b.w*b.w*b.w;
                    var w=mb/(m+mb);
                    let fixedPeer=other.w>=Rest;
                    if(fixedPeer){
                        if(depth>.000155 || (n.y<-.35 && dot(v,n)>.039) ||
                           (dot(v,v)>.0225 && depth>.000060)){atomicOr(&wake[j],1u);}
                        w=1.;
                    }
                    let rel=v-other.xyz;
                    let vn=dot(rel,n);
                    var tangent=rel-vn*n;
                    let omegaB=angularVelocity(j);
                    let armScale=min(1.,d/rr);
                    let gain=select(1.,1.+2.5*armScale*armScale,spinEnabled);
                    if(spinEnabled){tangent-=cross(armScale*(r*omega+b.w*omegaB),n);}
                    let old=findState(list,j+1u);
                    let reuse=old.retained && (!spinEnabled || dot(old.normal,n)>-.9999);
                    var hidden=vec3f();
                    var xi=vec3f();
                    if(reuse){
                        hidden=old.hidden;
                        xi=old.strain;
                        if(spinEnabled){xi=transport(xi,old.normal,n,.5*dt*dot(omega+omegaB,n));}
                        else {xi-=n*dot(n,xi);}
                    }
                    let mred=6702.0643*(m*mb)/(m+mb);
                    let slip=length(tangent);
                    let features=array<f32,11>(select(b.w,r,id<j)/.0016,select(r,b.w,id<j)/.0016,
                        mred/.000013,min(depth/.000020,2.2),clamp(-vn,-1.,1.),min(slip,1.),
                        220./300.,121./300.,.15/.25,.065/.25,.56);
                    let raw=evaluate(features,reuse,&hidden);
                    let k=select(205.+180.*raw.x,max(25.,300.*features[6]+20.*raw.x),spinEnabled);
                    let cn=.30*sqrt(k*mred);
                    let stiffness=dt*dt*k;
                    let compliance=stiffness/(mred+stiffness);
                    let response=max(0.,dt*(k*depth-cn*vn)/(mred+dt*cn+stiffness));
                    let approach=max(0.,-vn);
                    let recovery=min(.085,.18*(k/220.)*response);
                    let push=1.035*approach+recovery;
                    let hard=min(.65,max(0.,depth-.09*rr)*(2.2/dt));
                    let kt=121.;
                    let ct=.13*sqrt(kt*mred);
                    let projected=dot(xi,tangent)/max(slip,1e-8);
                    let modelNormal=max(0.,k*features[3]*.000020+cn*features[4]);
                    let requested=select(raw.y*.032,raw.y*.56*modelNormal,spinEnabled)+kt*(projected+.000002*slip);
                    var damping=ct;
                    if(slip>1e-7){damping=clamp(-requested/slip,.5*ct,1.5*ct);}
                    let drag=damping+kt*dt;
                    let mt=mred/gain;
                    let trial=-dt*(kt*xi+drag*tangent)/(mt+dt*drag);
                    let limit=.56*push*gain;
                    let sliding=dot(trial,trial)>limit*limit;
                    var shear=limitLength(trial,limit);
                    let after=tangent+shear;
                    xi=select(xi+dt*after,-(mt*shear/dt+damping*after)/kt,sliding);
                    if(spinEnabled){
                        shear/=gain;
                        let arm=armScale*r;
                        domega-=2.5*arm*w*cross(n,shear)/(r*r);
                        var roll=omega-omegaB;
                        roll-=n*dot(roll,n);
                        let invIa=1./(m*r*r);
                        let invIb=select(1./(mb*b.w*b.w),0.,fixedPeer);
                        let rollBudget=.016*2.5*w*push*min(r,b.w)/(r*r);
                        domega-=limitLength(roll*(invIa/(invIa+invIb)),rollBudget);
                    }
                    if(push<=0.){xi=vec3f();}
                    let lane=used&3u;
                    let prior=head;
                    var dest=head;
                    if(lane==0u){dest=allocateBlock(id);}
                    if(dest!=0u){
                        head=dest;
                        var record=vec4u(j+1u,bitcast<vec3u>(hidden));
                        if(spinEnabled){record.w=packNormal(n);}
                        pages[head-1u].key[lane]=record;
                        pages[head-1u].strain[lane]=vec4u(bitcast<vec3u>(xi),select(0u,prior,lane==0u));
                        used++;
                    }
                    dp+=w*n*depth*compliance;
                    dv+=w*(n*(push+hard)+shear);
                    contacts+=1.;
                }
            }
        }
    }
    owners[id]=vec4u(head,used,list.x,0u);
    let relax=min(.80,2.45/max(1.,contacts));
    omega+=domega*relax;
    p+=limitLength(dp*relax,.00065);
    v+=dv*relax;
    if((support>.86 || stability>.785) && s.y<0.){
        v.y=max(0.,v.y);
        p.y+=clamp(min(pos[id].y-p.y,-s.y*dt),0.,gravity*dt*dt);
        v.x*=.77;
        v.z*=.77;
    }
    let basket=scoop(p,v,r,pos[id].xyz,false,true);
    p=basket.p;
    v=basket.v;
    let offset=outsideRim(p);
    let rim=.032-r;
    if(dot(offset,offset)>rim*rim){
        let n=normalize(offset);
        let d=n*(length(offset)-rim);
        p-=vec3f(d.x,0,d.y);
        let loss=n*max(0.,dot(v.xz,n))*1.04;
        v-=vec3f(loss.x,0,loss.y);
        v*=.95;
    }
    if(p.y<r){
        p.y=r;
        if(spinEnabled){
            let floorN=vec3f(0,1,0);
            let drift=vec3f(v.x,0,v.z)-r*cross(omega,floorN);
            let impulse=-limitLength(drift/3.5,.53*abs(v.y));
            v+=impulse;
            omega-=2.5*cross(floorN,impulse)/r;
        } else {
            let friction=max(0.,1.-.53*abs(v.y)/max(.0001,length(v.xz)));
            v.x*=friction;
            v.z*=friction;
        }
        v.y=max(0.,-v.y*.025);
    }
    let damping=select(.9997,.968,contacts>0.);
    v=limitLength(v*damping,select(1.24,.71,contacts>0.));
    omega*=damping;
    let movement=dot(v,v)+.4*r*r*dot(omega,omega);
    let still=select(0.,s.w+1.,p.y<.068 && movement<.0011 && (support>.45 || p.y<=r));
    if(still>=Rest){v=vec3f();omega=vec3f();}
    writeOmega(id,omega);
    pos[id]=vec4f(p,r);
    motion[id]=vec4f(v,still);
}
