// Compact active owners, immutable local guard and directed persistent
// contact records from the EXAMM-5/6/7 desktop kernels. c.tick selects the
// global bank. c.spare packs the local phase and overflow page capacity.
@group(0) @binding(8) var<storage,read_write> owner:array<vec4u>;
@group(0) @binding(9) var<storage,read_write> bank0:array<vec4u>;
@group(0) @binding(10) var<storage,read_write> bank1:array<vec4u>;
@group(0) @binding(11) var<storage,read_write> localBank:array<vec4u>;
const nominal=1./480.;
const friction=select(.56,.55,variant==7u);
fn phase()->u32 {return c.spare&7u;}
fn subId(i:u32)->u32 {return owner[c.capacity+i].x;}
fn micro()->bool {return phase()>0u && phase()<4u;}
fn writeBank()->u32 {return select(c.tick&1u,2u,phase()==1u || phase()==3u);}
fn readBank(inner:bool)->u32 {
    if(phase()==2u || (phase()==4u && inner)){return 2u;}
    return select(1u-(c.tick&1u),c.tick&1u,phase()==3u);
}
fn readRow(bank:u32,i:u32)->vec4u {
    if(bank==0u){return bank0[i];}
    if(bank==1u){return bank1[i];}
    return localBank[i];
}
fn storeRow(bank:u32,i:u32,row:vec4u) {
    if(bank==0u){bank0[i]=row;}
    else if(bank==1u){bank1[i]=row;}
    else {localBank[i]=row;}
}
fn spinOf(id:u32,bank:u32)->vec3f {return bitcast<vec3f>(readRow(bank,id).xyz);}
fn age(x:f32)->f32 {return select(x,-1.-x,x<0.);}
fn lookup(id:u32,bank:u32,key:u32,h:vec2u)->u32 {
    for(var j=0u; j<min(4u,h.y); j++){
        let at=id+(1u+j)*c.capacity;
        if((readRow(bank,at).x&0x1fffffu)==key){return at;}
    }
    var page=h.x;
    for(var remaining=h.y; page!=0u && remaining>4u; remaining-=4u){
        let info=readRow(bank,page);
        for(var j=0u;j<min(info.y,4u);j++){
            let at=page+1u+j;
            if((readRow(bank,at).x&0x1fffffu)==key){return at;}
        }
        page=info.x;
    }
    return 0u;
}
fn saveSlot(id:u32,bank:u32,used:u32,page:ptr<function,u32>)->u32 {
    if(used<4u){return id+(used+1u)*c.capacity;}
    let lane=used&3u;
    if(lane==0u){
        let stripe=id&2047u;
        let block=atomicAdd(&wake[c.capacity+4u+stripe],1u);
        if(block>=(c.spare>>3u)){
            atomicAdd(&wake[c.capacity+2052u],1u);
            return 0u;
        }
        let next=5u*(c.capacity+block*2048u+stripe);
        storeRow(bank,next,vec4u(*page,1u,0u,0u));
        *page=next;
    } else {
        storeRow(bank,*page,vec4u(readRow(bank,*page).x,lane+1u,0u,0u));
    }
    return *page+1u+lane;
}
fn signNZ(a:vec2f)->vec2f {return select(vec2f(1.),vec2f(-1.),a<vec2f());}
fn octa(n:vec3f)->u32 {
    var p=n.xy/(abs(n.x)+abs(n.y)+abs(n.z));
    if(n.z<0.){p=(vec2f(1.)-abs(p.yx))*signNZ(p);}
    return pack2x16unorm(.5*p+vec2f(.5));
}
fn normalOf(row:vec4u)->vec3f {
    var norm=row.z;
    if(variant!=7u){
        let q=(row.x>>21u)|((row.w>>16u)<<8u);
        norm=((q&4095u)<<4u)|((q&0xfff000u)<<8u)|0x00080008u;
    }
    var p=unpack2x16unorm(norm)*2.-vec2f(1.);
    let z=1.-abs(p.x)-abs(p.y);
    if(z<0.){p=(vec2f(1.)-abs(p.yx))*signNZ(p);}
    return normalize(vec3f(p,z));
}
fn packEdge(key:u32,n:vec3f,xi:vec3f,memory:vec2f)->vec4u {
    let q=octa(n);
    if(variant==7u){return vec4u(key,pack2x16float(memory),q,0u);}
    let norm=((q>>4u)&4095u)|((q>>8u)&0xfff000u);
    return vec4u(key|((norm&255u)<<21u),pack2x16float(memory),pack2x16float(xi.xy*1000.),
                 pack2x16float(vec2f(xi.z*1000.,0.))|((norm>>8u)<<16u));
}
fn transport(spring:vec3f,old:vec3f,n:vec3f,twist:f32)->vec3f {
    let s2=dot(spring,spring);
    if(s2<1e-32){return vec3f();}
    var axis=cross(old,n);
    var t=spring;
    let a2=dot(axis,axis);
    if(a2>1e-12){
        let sn=sqrt(a2);
        let cs=clamp(dot(old,n),-1.,1.);
        axis/=sn;
        t=cs*spring+sn*cross(axis,spring)+(1.-cs)*dot(axis,spring)*axis;
    }
    t-=dot(t,n)*n;
    let t2=dot(t,t);
    if(t2<1e-32){return vec3f();}
    t*=sqrt(s2/t2);
    return cos(twist)*t+sin(twist)*cross(n,t);
}

// EXAMM-6 and -7 use the primitive identity only for history invalidation.
fn surfaceKey(q:vec3f)->u32 {
    if(q.z< -.064){return 1u;}
    if(abs(q.x)>.053){return select(3u,2u,q.x<0.);}
    if(q.z>.053){return 4u;}
    if(q.z< -.052){return 5u;}
    if(abs(q.z)<.0025){return 6u;}
    return 7u+u32(clamp(round((q.x+.0545)/c.right.w),1.,c.up.w));
}
fn wallImpulse(v:ptr<function,vec3f>,omega:ptr<function,vec3f>,n:vec3f,tangent:vec3f,
               r:f32,closing:f32,slip:f32,response:vec3f){
    let push=clamp(response.x,max(0.,closing),2.*max(0.,closing));
    let drag=min(response.y,min(slip/3.5,response.z*push));
    let shear=-tangent*(drag/max(1e-10,slip));
    *v+=push*n+shear;
    *omega-=2.5*cross(n,shear)/r;
}
fn fixedWall(n:vec3f,depth:f32,dt:f32,r:f32,mu:f32,degree:f32,pressure:f32,h:vec2u,
             v:ptr<function,vec3f>,omega:ptr<function,vec3f>)->vec2u {
    let closing=-dot(n,*v);
    let tangent=*v+closing*n-r*cross(*omega,n);
    let slip=length(tangent);
    var memory=unpack2x16float(h.y);
    let response=wall7(dt,r,closing*dt-depth,n.y,closing,slip,0.,.020,
                       degree,pressure,mu,h.x!=0u,&memory);
    wallImpulse(v,omega,n,tangent,r,closing,slip,response);
    return vec2u(1u,pack2x16float(memory));
}
fn movingWall(id:u32,src:u32,p:vec3f,v:vec3f,r:f32,was:vec3f,dt:f32,fresh:bool)->Particle {
    if(variant==5u){return scoop(p,v,r,was,false,true);}
    let row=2u*c.capacity+id;
    let old=select(owner[row],vec4u(),fresh);
    owner[row]=vec4u(0u,0u,old.zw);
    if(c.front.w<0. || any(abs(p-c.center.xyz)>vec3f(.105,.110,.105))){return Particle(p,v);}
    var hit=scoop(p,v,r,was,false,variant==6u);
    if(variant==7u){hit.v=v;}
    let delta=hit.p-p;
    let d2=dot(delta,delta);
    if(d2<1e-14 || (variant==6u && c.last.w==0.)){return hit;}
    let n=normalize(delta);
    let q=localSpace(p-c.center.xyz);
    let key=surfaceKey(q);
    var clearance=.020;
    if(key>=8u && .0015-abs(q.x-slatX(q.x))<2.*r){clearance=max(0.,c.right.w-.003);}
    let dr=c.right.xyz-c.lastRight.xyz;
    let du=c.up.xyz-c.lastUp.xyz;
    let df=c.front.xyz-c.lastFront.xyz;
    let surface=(c.center.xyz-c.last.xyz+q.x*dr+q.y*du+q.z*df)/dt;
    let spin=readRow(src,id);
    var omega=bitcast<vec3f>(spin.xyz);
    let rel=v-surface;
    let closing=-dot(n,rel);
    let tangent=rel+closing*n-r*cross(omega,n);
    let slip=length(tangent);
    let angular=sqrt(.5*(dot(dr,dr)+dot(du,du)+dot(df,df)))/dt;
    let reuse=old.x==key;
    var memory=select(vec2f(),unpack2x16float(old.y),reuse);
    if(variant==6u){
        let gap=closing*dt-sqrt(d2);
        let gains=wall6(dt,r,gap,n.y,closing,slip,angular,clearance,f32(old.z),
                        bitcast<f32>(old.w),.38,reuse,&memory);
        owner[row]=vec4u(key,pack2x16float(memory),old.zw);
        let depth=max(0.,-gap);
        let mass=6702.0643*r*r*r;
        var push=max(0.,1.035*closing+.10*depth/dt)*gains.x;
        push=min(push,max(0.,closing+sqrt(closing*closing+220.*depth*depth/mass)));
        let shear=-tangent*(min(.38*push,slip/3.5*gains.y)/max(slip,1e-8));
        hit.v=v+n*push+shear;
        omega-=2.5*cross(n,shear)/r;
    } else {
        let gap=dot(surface*dt-(p-was),n)-sqrt(d2);
        let response=wall7(dt,r,gap,n.y,closing,slip,angular,clearance,f32(old.z),
                           bitcast<f32>(old.w),.38,reuse,&memory);
        owner[row]=vec4u(key,pack2x16float(memory),old.zw);
        let displacement=hit.p-was;
        let planar=displacement-n*dot(n,displacement);
        if(c.last.w==0. && closing>0. && closing<.04 && gap<.000001 && gap>=-.1*r &&
           slip<=closing*response.z && length(planar)<=response.z*sqrt(d2) && length(omega)*r<.0005){
            return Particle(hit.p-planar,vec3f());
        }
        var vel=hit.v;
        wallImpulse(&vel,&omega,n,tangent,r,closing,slip,response);
        hit.v=vel;
    }
    storeRow(src,id,vec4u(bitcast<vec3u>(omega),spin.w));
    return hit;
}

fn region(p:vec3f)->bool {
    return c.front.w>=0. && all(abs(p-c.center.xyz)<vec3f(.14)) &&
        all(abs(localSpace(p-c.center.xyz)-vec3f(0,.018,0))<vec3f(.07,.041,.082));
}
fn predictOne(id:u32,a:vec4f,inner:bool)->bool {
    var p=a.xyz;
    var v=motion[id];
    if(atomicExchange(&wake[id],0u)!=0u){v.w=0.;}
    if(c.last.w>0. && all(abs(p-c.center.xyz)<vec3f(.115))){
        let q=localSpace(p-c.center.xyz);
        if(abs(q.x)<.061 && abs(q.z)<.071 && q.y>-.009 && q.y<.048 &&
           (q.y<.006 || q.z< -.058 || abs(q.x)>.048)){v.w=0.;}
    }
    let awake=v.w<Rest;
    if(awake){
        let src=readBank(inner);
        let fresh=motion[id].w>=Rest;
        if(fresh){storeRow(src,id,vec4u(0u,0u,0u,1u));}
        let dt=select(nominal,c.center.w,inner);
        v.y-=gravity*dt;
        p+=v.xyz*dt;
        if(inner || phase()==0u){
            let hit=movingWall(id,src,p,v.xyz,a.w,a.xyz,dt,fresh);
            p=hit.p;
            v=vec4f(hit.v,v.w);
        } else if(variant>=6u){
            let row=2u*c.capacity+id;
            owner[row]=vec4u(0u,0u,owner[row].zw);
        }
    }
    if(inner){v.w=-1.-v.w;}
    previous[id]=vec4f(p,a.w);
    travel[id]=v;
    insertGrain(id,p);
    return awake;
}

var<workgroup> taken:atomic<u32>;
var<workgroup> base:u32;
@compute @workgroup_size(256)
fn Predict(@builtin(global_invocation_id) gid:vec3u,@builtin(local_invocation_index) lane:u32){
    let id=gid.x;
    if(lane==0u){atomicStore(&taken,0u); base=0u;}
    workgroupBarrier();
    if(id==0u){
        atomicStore(&wake[c.capacity+2u],1u);
        atomicStore(&wake[c.capacity+3u],1u);
    }
    var chosen=false;
    var rank=0u;
    var a=vec4f();
    if(id<c.count){
        a=pos[id];
        if(a.w>0.){
            if(phase()==1u){
                chosen=region(a.xyz);
                owner[id].z=select(0u,1u,chosen);
            } else {
                chosen=predictOne(id,a,phase()==4u && owner[id].z!=0u);
            }
            if(chosen){rank=atomicAdd(&taken,1u);}
        }
    }
    workgroupBarrier();
    if(lane==0u){
        let n=atomicLoad(&taken);
        if(n>0u){
            base=atomicAdd(&wake[c.capacity],n);
            let groups=(base+n+127u)/128u-(base+127u)/128u;
            if(groups>0u){atomicAdd(&wake[c.capacity+1u],groups);}
        }
    }
    workgroupBarrier();
    if(chosen){
        owner[c.capacity+base+rank].x=id;
        if(phase()==1u){predictOne(id,a,true);}
    }
}
@compute @workgroup_size(128)
fn LocalPredict(@builtin(global_invocation_id) gid:vec3u){
    if(gid.x>=atomicLoad(&wake[c.capacity])){return;}
    let id=subId(gid.x);
    predictOne(id,pos[id],true);
}

// Frozen EXAMM-7 Context.h and the synchronized paired gather dispatch.
fn messageWeight(overlap:f32,closing:f32,n:vec3f)->f32 {
    return .9+.45*tanh(.7+.75*clamp(8.*overlap,-1.,1.)+.1*clamp(4.*closing,-1.,1.)+.6*abs(n.y));
}
fn poolGain(total:f32,degree:f32)->f32 {
    if(degree<1.){return 1.;}
    return min(2.45/degree,1.+.45*tanh(.15-.8*min(2.,degree/5.)-.4*(total/degree-1.)));
}
fn pairNormal(delta:vec3f,d:f32,id:u32,j:u32)->vec3f {
    return select(vec3f(0.,select(-1.,1.,id>j),0.),delta/max(d,1e-8),d>1e-8);
}
@compute @workgroup_size(128)
fn Gather(@builtin(global_invocation_id) gid:vec3u){
    if(gid.x>=atomicLoad(&wake[c.capacity])){return;}
    let id=subId(gid.x);
    let a=previous[id];
    let s=travel[id];
    var total=0.;
    var degree=0.;
    let extent=vec3f(a.w+.001533);
    let lo=cell(a.xyz-extent);
    let hi=cell(a.xyz+extent);
    for(var y=lo.y;y<=hi.y;y++){
        for(var z=lo.z;z<=hi.z;z++){
            for(var x=lo.x;x<=hi.x;x++){
                var next=atomicLoad(&grid[indexOf(vec3i(x,y,z))]);
                for(var remaining=c.count; next!=0u && remaining>0u; remaining--){
                    let j=next-1u;
                    next=links[j];
                    if(j==id){continue;}
                    let b=previous[j];
                    let rr=a.w+b.w;
                    let delta=a.xyz-b.xyz;
                    if(dot(delta,delta)>=rr*rr){continue;}
                    let other=travel[j];
                    let span=select(nominal,c.center.w,s.w<0. && other.w<0.);
                    let rel=s.xyz-other.xyz;
                    let n=pairNormal(delta,length(delta),id,j);
                    // The frozen coefficient of slip in Context.h is zero.
                    total+=messageWeight((rr-length(delta-rel*span))/rr,-dot(rel,n),n);
                    degree+=1.;
                }
            }
        }
    }
    owner[id].w=bitcast<u32>(min(poolGain(total,degree),1.8/max(1.,total)));
}

@compute @workgroup_size(128)
fn Solve(@builtin(global_invocation_id) gid:vec3u){
    if(gid.x>=atomicLoad(&wake[c.capacity])){return;}
    let id=subId(gid.x);
    let s=travel[id];
    let inner=s.w<0.;
    if(age(s.w)>=Rest){return;}
    let src=readBank(inner);
    let dst=writeBank();
    let fresh=motion[id].w>=Rest;
    let dt=select(nominal,c.center.w,inner);
    let a=previous[id];
    var p=a.xyz;
    var v=s.xyz;
    var omega=select(spinOf(id,src),vec3f(),fresh);
    let r=a.w;
    let m=r*r*r;
    let pool=bitcast<f32>(owner[id].w);
    var mu=friction;
    if(variant==7u){
        var init=vec2f();
        mu=edge7(dt,r,r,3351.03215*m,0.,0.,0.,220.,121.,.15,.065,friction,false,&init).z;
    }
    let old=select(owner[id].xy,vec2u(),fresh);
    var dv=vec3f();
    var dp=vec3f();
    var domega=vec3f();
    var page=0u;
    var used=0u;
    var support=0.;
    var contacts=0.;
    var stopY=-1.;
    var bearing=0.;
    var grounded=false;
    let atTool=inner || (phase()==0u && c.last.w>0. && region(p));
    let quiet=(!atTool || c.last.w==0.) && abs(s.y)<.16 && dot(s.xz,s.xz)<.0016;
    var neighbours=0u;
    var pressure=0.;
    let extent=vec3f((r+.001533)*select(1.,1.15,atTool && variant>=6u));
    let lo=cell(p-extent);
    let hi=cell(p+extent);
    for(var y=lo.y;y<=hi.y;y++){
      for(var z=lo.z;z<=hi.z;z++){
        for(var x=lo.x;x<=hi.x;x++){
          var next=atomicLoad(&grid[indexOf(vec3i(x,y,z))]);
          for(var remaining=c.count; next!=0u && remaining>0u; remaining--){
            let j=next-1u;
            next=links[j];
            if(j==id){continue;}
            let b=previous[j];
            let rr=r+b.w;
            let delta=p-b.xyz;
            let d2=dot(delta,delta);
            let other=travel[j];
            let peerInner=other.w<0.;
            let fixedPeer=age(other.w)>=Rest;
            let peerBank=readBank(peerInner);
            // Only contacts connected to a foundation can supply a load.
            if(quiet && delta.y>0. && d2<(rr+.000002)*(rr+.000002) &&
               dot(delta.xz,delta.xz)<=mu*mu*delta.y*delta.y){
                let lowerDt=select(nominal,c.center.w,peerInner);
                let floorContact=b.y<=b.w+.000002;
                let anchored=floorContact || fixedPeer || readRow(peerBank,j).w!=0u;
                if(anchored && dot(other.xyz,other.xyz)<.0016){
                    let sy=select(b.y+min(gravity*lowerDt*lowerDt,max(0.,-other.y*lowerDt)),b.w,floorContact);
                    stopY=max(stopY,sy+sqrt(max(0.,rr*rr-dot(delta.xz,delta.xz))));
                }
            }
            if(variant>=6u && atTool && d2<1.3225*rr*rr){neighbours++;}
            if(d2>=rr*rr){
                if(d2<(rr+.00023)*(rr+.00023) && delta.y< -.0004 && dot(v,delta)>.000045 && fixedPeer){
                    atomicOr(&wake[j],1u);
                }
                continue;
            }
            let d=sqrt(max(d2,1e-16));
            let n=pairNormal(delta,d,id,j);
            let depth=rr-d;
            pressure+=depth/rr;
            if(n.y>.18 && other.y>-.085 && dot(other.xyz,other.xyz)<.018){
                support+=n.y;
                if(fixedPeer || b.y<=b.w+.000002 || readRow(peerBank,j).w!=0u ||
                   dot(v-other.xyz,n)< -.002){bearing+=n.y;}
            }
            if(fixedPeer && (depth>select(.000155,.00010,atTool) ||
               (n.y< -.35 && dot(v,n)>.04) || (dot(v,v)>.0225 && depth>.00006))){
                atomicOr(&wake[j],1u);
            }
            // Both directions see the same step size on a cross-region pair.
            let span=select(nominal,dt,inner && peerInner);
            let mb=b.w*b.w*b.w;
            let w=select(mb/(m+mb),1.,fixedPeer);
            let mred=6702.0643*m*mb/(m+mb);
            let otherSpin=select(spinOf(j,peerBank),vec3f(),fixedPeer);
            let rel=v-other.xyz;
            let closing=-dot(rel,n);
            let arm=min(1.,d/rr);
            let vt=rel+closing*n-cross(arm*(r*omega+b.w*otherSpin),n);
            let slip=length(vt);
            var xi=vec3f();
            var hidden=vec2f();
            var reuse=false;
            if(old.y!=0u && inner==peerInner){
                let adr=lookup(id,src,j+1u,old);
                if(adr!=0u){
                    let record=readRow(src,adr);
                    let before=normalOf(record);
                    reuse=dot(before,n)>-.9999;
                    if(reuse){
                        hidden=unpack2x16float(record.y);
                        if(variant!=7u){
                            xi=vec3f(unpack2x16float(record.z),unpack2x16float(record.w&65535u).x)*.001;
                            xi=transport(xi,before,n,.5*span*dot(omega+otherSpin,n));
                        }
                    }
                }
            }
            let start=rr-length(delta-rel*span);
            if(variant==7u){
                let response=edge7(span,r,b.w,mred,start,closing,slip,220.,121.,.15,.065,friction,reuse,&hidden);
                let peer=select(bitcast<f32>(owner[j].w),1.,fixedPeer);
                let score=messageWeight(start/rr,closing,n);
                let gain=min(1.,score*min(pool,peer));
                let excess=min(.4,max(0.,start-.055*rr)/span);
                let work=max(0.,closing+sqrt(closing*closing+excess*excess));
                let push=gain*min(response.x,work);
                let drag=min(response.z*push,gain*response.y);
                let shear=-vt*(drag/max(slip,1e-10));
                domega-=2.5*arm*w*cross(n,shear)/r;
                dv+=w*(n*push+shear);
            } else {
                let startDepth=max(0.,start);
                var factors=vec2f(1.);
                if(variant==5u){
                    factors=edge5(span,select(b.w,r,id<j),select(r,b.w,id<j),mred,startDepth,
                                  closing,slip,220.,121.,.15,.065,friction,reuse,&hidden);
                }
                let available=max(0.,closing+sqrt(closing*closing+220.*startDepth*startDepth/mred));
                let push=min(available,max(0.,closing+factors.x*(.085*max(0.,closing)+min(.060,.14*startDepth/span))));
                let gain=1.+2.5*arm*arm;
                let mt=mred/gain;
                let ct=.13*sqrt(121.*mred);
                let drag=ct+121.*span;
                let trial=-span*(121.*xi+drag*vt)/(mt+span*drag)*factors.y;
                let cap=friction*push*gain;
                var shear=limitLength(trial,cap);
                let sliding=dot(trial,trial)>cap*cap;
                let budget=dot(vt,vt)+121.*dot(xi,xi)/mt;
                let after=limitLength(vt+shear,sqrt(max(budget,0.)));
                shear=after-vt;
                xi=select(xi+span*after,-(mt*shear/span+ct*after)/121.,sliding);
                xi=limitLength(xi,friction*push*mred/(span*121.));
                shear/=gain;
                domega-=2.5*arm*w*cross(n,shear)/r;
                var roll=omega-otherSpin;
                roll-=n*dot(roll,n);
                let ia=1./(m*r*r);
                let ib=select(1./(mb*b.w*b.w),0.,fixedPeer);
                domega-=limitLength(roll*(ia/(ia+ib)),.016*2.5*w*push*(r*b.w/rr)/(r*r));
                let hard=min(.65,max(0.,startDepth-.09*rr)*(2.2/span));
                dv+=w*(n*min(available,max(push,hard))+shear);
            }
            let slot=saveSlot(id,dst,used,&page);
            if(slot!=0u){
                storeRow(dst,slot,packEdge(j+1u,n,xi,hidden));
                used++;
            }
            dp+=w*n*depth;
            contacts+=1.;
          }
        }
      }
    }
    if(variant>=6u){
        owner[2u*c.capacity+id].z=neighbours;
        owner[2u*c.capacity+id].w=bitcast<u32>(pressure);
    }
    owner[id].x=page;
    owner[id].y=used;
    let relax=min(1.,2.45/max(1.,contacts));
    let correction=limitLength(dp*select(relax,min(1.,4./max(1.,contacts)),atTool),.00065);
    p+=correction;
    if(variant==7u){
        v+=dv;
        omega+=domega;
    } else {
        v+=dv*relax;
        omega+=domega*relax;
        if(atTool && contacts>2. && dot(correction,correction)>1e-12){
            let n=normalize(correction);
            let rebound=min(.45,.80*length(correction)/dt);
            v+=n*max(0.,rebound-max(0.,dot(n,dv*relax)));
        }
    }
    if(stopY>0. && p.y<=stopY+.000002){
        p.y=max(p.y,min(stopY,pos[id].y+.00036));
        v.y=max(0.,v.y);
        grounded=true;
        support=max(support,1.);
    } else if(support>.785 && s.y<0. && bearing>.15){
        p.y+=clamp(min(pos[id].y-p.y,-s.y*dt),0.,gravity*dt*dt);
        v.y=max(0.,v.y);
        if(variant!=7u){
            let damping=select(.77,.985,atTool);
            v.x*=damping;
            v.z*=damping;
        }
        grounded=true;
    }
    if((inner || phase()==0u) && contacts>0.){p=scoop(p,vec3f(),r,pos[id].xyz,false,false).p;}
    let lateral=outsideRim(p);
    let radius=.032-r;
    let wallRow=3u*c.capacity+id;
    var wallState=vec4u();
    var result=vec4u();
    if(variant==7u && !fresh){wallState=owner[wallRow];}
    if(dot(lateral,lateral)>radius*radius){
        let side=normalize(lateral);
        let depth=length(lateral)-radius;
        let dir=vec3f(side.x,0.,side.y);
        p-=dir*depth;
        if(variant==7u){
            result=vec4u(fixedWall(-dir,depth,dt,r,.38,contacts,pressure,wallState.xy,&v,&omega),0u,0u);
        } else {
            v-=dir*max(0.,dot(v,dir))*1.04;
            v*=.95;
        }
    }
    if(p.y<r){
        let n=vec3f(0,1,0);
        if(variant==7u){
            result=vec4u(result.xy,fixedWall(n,r-p.y,dt,r,.53,contacts,pressure,wallState.zw,&v,&omega));
        } else {
            let drift=vec3f(v.x,0,v.z)-r*cross(omega,n);
            let impulse=-limitLength(drift/3.5,.53*abs(v.y));
            v+=impulse;
            omega-=2.5*cross(n,impulse)/r;
            v.y=max(0.,-v.y*.025);
        }
        p.y=r;
        support=1.;
        grounded=true;
    }
    if(variant==7u){
        owner[wallRow]=result;
        if(!grounded && contacts==0. && result.x==0u && result.z==0u && owner[2u*c.capacity+id].x==0u){
            // External/Flight.hlsl coefficients from the fitted transitions.
            p=pos[id].xyz+dt*(.9999980927*motion[id].xyz+vec3f(0.,-.5005142689*gravity*dt,0.));
        }
        if(contacts>0.){
            let decay=1.-mu*min(.07,dt*33.6);
            omega*=decay;
            v=limitLength(v*decay,.71);
        }
        if(grounded && !atTool && dot(v,v)<.0025){
            let damping=1.-saturate(mu*.5);
            v.x*=damping;
            v.z*=damping;
            omega*=damping;
        }
    } else {
        var fade=select(.9997,.968,contacts>0.);
        if(dt<.0015){fade=sqrt(fade);}
        if(dt<.0008){fade=sqrt(fade);}
        v=limitLength(v*fade,select(1.24,.71,contacts>0.));
        omega*=fade;
    }
    let movement=dot(v,v)+.4*r*r*dot(omega,omega);
    let still=select(0.,age(s.w)+select(1.,0.,micro()),p.y<.068 && movement<.0011 && support>.45);
    if(still>=Rest){v=vec3f(); omega=vec3f();}
    storeRow(dst,id,vec4u(bitcast<vec3u>(omega),select(0u,1u,grounded)));
    pos[id]=vec4f(p,r);
    motion[id]=vec4f(v,still);
}
