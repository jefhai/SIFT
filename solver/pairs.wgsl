// Compact TRACE and EXAMM-3. One page serves four directed incident edges.
// Ping-pong only keys, links and persistent recurrent values. Embeddings are
// consumed in the current tick, so keeping a second bank of them is unnecessary.
struct PairForce { normal:f32, tangent:vec3f, friction:f32 }
struct Page { keys:vec4u, prior:vec4u, hidden:array<vec4f,4> }
@group(0) @binding(8) var<storage,read_write> nodes:array<vec4u>;
@group(0) @binding(9) var<storage,read_write> oldPages:array<Page>;
@group(0) @binding(10) var<storage,read_write> pages:array<Page>;
@group(0) @binding(11) var<storage,read_write> edges:array<vec4f>;

const pools=2048u;
fn latentAt(id:u32)->u32{return id+c.capacity;}
fn forceAt(id:u32)->u32{return id+2u*c.capacity;}
fn pageFor(id:u32)->u32 {
    let pool=id&(pools-1u);
    let blockIndex=atomicAdd(&wake[c.capacity+pool],1u);
    let page=blockIndex*pools+pool;
    if(page>=arrayLength(&pages)){
        atomicAdd(&wake[c.capacity+pools],1u);
        return 0u;
    }
    return page+1u;
}
fn previousState(head:u32,key:u32,dx:vec3f,dv:vec3f,d:f32)->vec4f {
    var page=head;
    while(page!=0u){
        let keys=oldPages[page-1u].keys;
        for(var lane=0u;lane<4u;lane++){
            if(keys[lane]==key){return oldPages[page-1u].hidden[lane];}
        }
        page=oldPages[page-1u].prior.x;
    }
    return gInit(dx,dv,d);
}

@compute @workgroup_size(256)
fn IndexNodes(@builtin(global_invocation_id) gid:vec3u) {
    let id=gid.x;
    if(id<pools){atomicStore(&wake[c.capacity+id],0u);}
    if(id>=c.count){return;}
    let a=pos[id];
    if(a.w<=0.){nodes[id]=vec4u();return;}
    var v=motion[id];
    if(needsWake(id,a.xyz)){
        if(v.w>=Rest){nodes[id]=vec4u();}
        v.w=0.;
        motion[id]=v;
    }
    if(v.w<Rest){
        travel[id]=gNode(a.xyz,v.xyz,a.w);
        insertGrain(id,a.xyz);
    } else {nodes[id]=vec4u();}
}

@compute @workgroup_size(128)
fn Encode(@builtin(global_invocation_id) gid:vec3u) {
    let id=gid.x;
    if(id>=c.count){return;}
    let v=motion[id];
    let a=pos[id];
    if(v.w>=Rest || a.w<=0.){return;}
    let extent=vec3f(1.04*(a.w+.001533));
    let lo=cell(a.xyz-extent);
    let hi=cell(a.xyz+extent);
    var head=0u;
    var used=0u;
    var keys=vec4u();
    var weighted=vec4f();
    var sum=0.;
    for(var y=lo.y;y<=hi.y;y++){
        for(var z=lo.z;z<=hi.z;z++){
            let start=indexOf(vec3i(lo.x,y,z));
            for(var x=lo.x;x<=hi.x;x++){
                var next=atomicLoad(&grid[start+u32(x-lo.x)]);
                while(next!=0u){
                    let j=next-1u;
                    next=links[j];
                    let b=pos[j];
                    let dx=select(a.xyz-b.xyz,b.xyz-a.xyz,id<j);
                    let d2=dot(dx,dx);
                    let rr=1.04*(a.w+b.w);
                    if(j==id || d2>=rr*rr){continue;}
                    let lane=used&3u;
                    if(lane==0u){
                        let page=pageFor(id);
                        if(page==0u){continue;}
                        pages[page-1u].prior=vec4u(head,0,0,0);
                        head=page;
                        keys=vec4u();
                    }
                    let dv=select(v.xyz-motion[j].xyz,motion[j].xyz-v.xyz,id<j);
                    let edge=gEdge(dx,dv,sqrt(d2));
                    let weight=exp(clamp(gScore(edge),-30.,30.));
                    weighted+=weight*gValue(edge);
                    sum+=weight;
                    keys[lane]=j+1u;
                    edges[4u*(head-1u)+lane]=edge;
                    if(lane==3u){pages[head-1u].keys=keys;}
                    used++;
                }
            }
        }
    }
    if((used&3u)!=0u){pages[head-1u].keys=keys;}
    nodes[id]=vec4u(head,used,nodes[id].x,0);
    previous[id]=weighted/max(1.e-20,sum);
}

@compute @workgroup_size(128)
fn Memory(@builtin(global_invocation_id) gid:vec3u) {
    let id=gid.x;
    if(id>=c.count || motion[id].w>=Rest || pos[id].w<=0.){return;}
    let list=nodes[id];
    let context=previous[id];
    let selfNode=travel[id];
    var messages=vec4f();
    var total=vec3f();
    var page=list.x;
    while(page!=0u){
        let keys=pages[page-1u].keys;
        for(var i=0u;i<4u;i++){
            let key=keys[i];
            if(key==0u){break;}
            let j=key-1u;
            let dx=select(pos[id].xyz-pos[j].xyz,pos[j].xyz-pos[id].xyz,id<j);
            let dv=select(motion[id].xyz-motion[j].xyz,motion[j].xyz-motion[id].xyz,id<j);
            let d=length(dx);
            let edge=edges[4u*(page-1u)+i];
            let prior=previousState(list.z,key,dx,dv,d);
            let m=gUpdate(edge,.5*(context+previous[j]),prior);
            pages[page-1u].hidden[i]=m;
            messages+=gMsg0(edge,m,selfNode,travel[j]);
            let force=gForce(edge,m);
            var n=vec3f(1,0,0);
            if(d>1.e-9){n=-dx/d;}
            let ft=force.tangent-n*dot(n,force.tangent);
            let pair=n*force.normal+limitLength(ft,force.friction*force.normal);
            total+=select(-pair,pair,id<j);
        }
        page=pages[page-1u].prior.x;
    }
    nodes[latentAt(id)]=bitcast<vec4u>(gNext0(selfNode,messages));
    nodes[forceAt(id)]=vec4u(bitcast<vec3u>(total),0u);
}

fn drift(id:u32,a:vec4f,s:vec4f,accel:vec3f,dt:f32,localSolve:bool) {
    let v=limitLength(s.xyz+dt*accel,1.24);
    let p=a.xyz+dt*v;
    var node=Particle(p,v);
    if(localSolve){node=scoop(p,v,a.w,p-v*c.center.w,!isExamm3,true);}
    previous[id]=vec4f(node.p,a.w);
    travel[id]=vec4f(node.v,s.w);
}

@compute @workgroup_size(128)
fn Advance(@builtin(global_invocation_id) gid:vec3u) {
    let id=gid.x;
    if(id>=c.count){return;}
    let a=pos[id];
    let s=motion[id];
    if(s.w>=Rest || a.w<=0.){previous[id]=a;travel[id]=s;return;}
    let node=bitcast<vec4f>(nodes[latentAt(id)]);
    var messages=vec4f();
    var loaded=false;
    var page=nodes[id].x;
    while(page!=0u){
        let keys=pages[page-1u].keys;
        for(var i=0u;i<4u;i++){
            let key=keys[i];
            if(key==0u){break;}
            let j=key-1u;
            if(isExamm3){
                let b=pos[j];
                let delta=a.xyz-b.xyz;
                let rr=a.w+b.w;
                if(delta.y>.18*rr && dot(delta,delta)<rr*rr){loaded=true;}
            }
            let other=bitcast<vec4f>(nodes[latentAt(j)]);
            messages+=gMsg1(edges[4u*(page-1u)+i],pages[page-1u].hidden[i],node,other);
        }
        page=pages[page-1u].prior.x;
    }
    let mass=6702.0643*a.w*a.w*a.w;
    let force=bitcast<vec3f>(nodes[forceAt(id)].xyz)/mass;
    var acc:vec3f;
    if(isExamm3){
        acc=vec3f(0,-gravity,0)+force;
        if(loaded){
            let isolated=gNext0(gNode(a.xyz,s.xyz,a.w),vec4f());
            let supportY=gExternal(gNext1(node,messages)).y-gExternal(gNext1(isolated,vec4f())).y;
            acc.y+=clamp(supportY,0.,clamp(-acc.y,0.,gravity));
        }
    } else {acc=gExternal(gNext1(node,messages))+force;}
    let localSolve=all(abs(localSpace(a.xyz-c.center.xyz)-vec3f(0,.016,0))<vec3f(.068,.040,.078));
    nodes[forceAt(id)]=vec4u(bitcast<vec3u>(acc),select(0u,1u,localSolve));
    drift(id,a,s,acc,select(c.center.w,2.*c.center.w,c.spare==1u && !localSolve),localSolve);
}

@compute @workgroup_size(256)
fn Neighbours(@builtin(global_invocation_id) gid:vec3u) {
    let id=gid.x;
    if(id>=c.count || pos[id].w<=0.){return;}
    if(c.spare==2u){
        let a=pos[id];
        if(any(abs(a.xyz-c.center.xyz)>vec3f(.145))){return;}
        let s=motion[id];
        let acc=nodes[forceAt(id)];
        if(s.w<Rest && acc.w!=0u){drift(id,a,s,bitcast<vec3f>(acc.xyz),c.center.w,true);}
        else {previous[id]=a;travel[id]=s;}
    }
    insertGrain(id,previous[id].xyz);
}

@compute @workgroup_size(128)
fn Project(@builtin(global_invocation_id) gid:vec3u) {
    let id=gid.x;
    if(id>=c.count || pos[id].w<=0.){return;}
    let localSolve=nodes[forceAt(id)].w!=0u;
    if(c.spare==2u && (motion[id].w>=Rest || !localSolve)){return;}
    let s=travel[id];
    if(s.w>=Rest){return;}
    let a=previous[id];
    var p=a.xyz;
    var v=s.xyz;
    let r=a.w;
    let extent=vec3f(r+.001533);
    var dp=vec3f();
    var contacts=0.;
    var support=0.;
    let lo=cell(p-extent);
    let hi=cell(p+extent);
    for(var y=lo.y;y<=hi.y;y++){
        for(var z=lo.z;z<=hi.z;z++){
            let start=indexOf(vec3i(lo.x,y,z));
            for(var x=lo.x;x<=hi.x;x++){
                var next=atomicLoad(&grid[start+u32(x-lo.x)]);
                while(next!=0u){
                    let j=next-1u;
                    next=links[j];
                    let b=previous[j];
                    let delta=p-b.xyz;
                    let l2=dot(delta,delta);
                    let rr=r+b.w;
                    if(j==id || l2>=rr*rr){continue;}
                    let len=sqrt(l2);
                    var n=select(c.right.xyz,-c.right.xyz,id<j);
                    if(len>1.e-8){n=delta/len;}
                    let fixedPeer=travel[j].w>=Rest;
                    let depth=rr-len;
                    if(fixedPeer && (depth>.000120 || (n.y<-.35 && dot(v,n)>.04) ||
                       (dot(v,v)>.0225 && depth>.00006))){atomicOr(&wake[j],1u);}
                    dp+=select(.5,1.,fixedPeer)*depth*n;
                    if(travel[j].y>-.085 && dot(travel[j].xyz,travel[j].xyz)<.018){
                        support+=max(0.,n.y);
                    }
                    contacts+=1.;
                }
            }
        }
    }
    let halfStep=c.spare!=0u && localSolve;
    let dt=select(1./480.,c.center.w,halfStep);
    let correction=limitLength(dp*min(1.,4./max(1.,contacts)),.00072);
    p+=correction;
    v+=.55*correction/dt;
    if((!localSolve || c.last.w==0.) && support>.81 && v.y<0. && v.y>-.068 && dot(v,v)<.011){
        let down=select(-s.y*dt,min(pos[id].y-p.y,-s.y*dt),isExamm3);
        p.y+=min(gravity*dt*dt,max(0.,down));
        v.y=0.;
        v.x*=select(.74,.86,halfStep);
        v.z*=select(.74,.86,halfStep);
    }
    if(localSolve){p=scoop(p,vec3f(),r,vec3f(),!isExamm3,false).p;}
    if(p.y<r){support=1.;}
    let bed=tray(p,v,r);
    p=bed.p;
    v=bed.v*select(select(.9997,.99985,halfStep),select(.968,.98387,halfStep),contacts>0.);
    v=limitLength(v,select(1.24,.71,contacts>0.));
    var still=s.w;
    if(!(c.spare==1u && localSolve)){
        still=select(0.,s.w+1.,p.y<.068 && dot(v,v)<.0011 && support>.45);
        if(still>=Rest){v=vec3f();}
    }
    pos[id]=vec4f(p,r);
    motion[id]=vec4f(v,still);
}
