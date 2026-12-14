// EXAMM-12 through EXAMM-14. The learned functions appended to this module
// are generated from each scene's trained expressions. Units inside the
// graph are millimetres per 400 Hz sample. Positions and radii use metres.
@group(0) @binding(7) var<storage,read_write> bank:array<vec4u>;
@group(0) @binding(8) var<storage,read_write> activity:array<atomic<u32>>;

struct Graph {
    direction:vec3f, inner:vec3f, movement:vec3f, movingDirection:vec3f,
    volume:f32, closeCount:f32, activity:f32,
}
struct Surface {distance:f32, normal:vec3f, travel:vec3f}
struct Features {x:array<f32,20>, b:array<vec3f,8>}

fn observe(g:ptr<function,Graph>,delta:vec3f,radii:f32,past:vec3f) {
    let d2=dot(delta,delta);
    if(d2>=(radii+.52)*(radii+.52)){return;}
    let d=sqrt(max(d2,1e-12));
    let dir=delta/d;
    let gap=d-radii;
    let weight=saturate((.52-gap)*1.5);
    let movement=min(1.,length(past));
    let inner=saturate(.25-gap*4.);
    (*g).direction+=dir*weight;
    (*g).inner+=dir*inner;
    (*g).volume+=weight;
    (*g).closeCount+=inner;
    (*g).movement+=past*weight;
    (*g).activity+=movement*weight;
    (*g).movingDirection+=dir*(weight*movement);
}

fn encode(g:Graph,wall:Surface,r:f32,u:vec3f)->Features {
    let a=g.direction/max(1.,g.volume);
    let inner=g.inner/max(1.,g.closeCount);
    let v=g.movement/max(1.,g.volume);
    let m=g.movingDirection/max(1.,g.activity);
    let gap=wall.distance-r;
    let n=select(vec3f(),wall.normal,gap<4.);
    let w=select(vec3f(),wall.travel,gap<4.);
    return Features(array<f32,20>(
        r-1.,g.volume*.15,g.closeCount*.4,a.y,inner.y,length(inner),
        length(u)*.4,u.y*.4,length(v)*.4,v.y*.4,length(v-u)*.4,dot(u,a)*.5,
        g.activity/max(1.,g.volume),clamp(gap*.5,-2.,2.),n.y,
        dot(n,w)*.5,dot(n,u)*.5,w.y*.5,length(w)*.5,dot(a,n)),
        array<vec3f,8>(u,v,vec3f(0,1,0),a,inner,n,w,m));
}
fn nearest(s:ptr<function,Surface>,d:f32,n:vec3f,w:vec3f) {
    if(d<(*s).distance){*s=Surface(d,n,w);}
}
fn measureBox(s:ptr<function,Surface>,a:vec3f,h:vec3f,w:vec3f) {
    let e=abs(a)-h;
    let q=max(e,vec3f());
    let magnitude=length(q);
    let signA=select(vec3f(-1),vec3f(1),a>=vec3f());
    var n:vec3f;
    if(magnitude>1.e-8){n=(q/magnitude)*signA;}
    else if(e.y>=max(e.x,e.z)){n=vec3f(0,signA.y,0);}
    else if(e.x>=e.z){n=vec3f(signA.x,0,0);}
    else {n=vec3f(0,0,signA.z);}
    nearest(s,magnitude+min(0.,max(e.x,max(e.y,e.z))),n,w);
}
fn side(s:ptr<function,Surface>,q:vec3f,w:vec3f) {
    let k=.28125;
    let x=q.x-select(.0545,-.0545,q.x<0.);
    var z=clamp(q.z,-.064,.064);
    var y=clamp(q.y,-.003,.024-k*z);
    if(q.y>y){
        z=clamp((q.z-k*(q.y-.024))/(1.+k*k),-.064,.064);
        y=.024-k*z;
    }
    let d=vec3f(x-clamp(x,-.0015,.0015),q.y-y,q.z-z);
    let a=length(d);
    if(a>1e-8){nearest(s,a,d/a,w);return;}
    let t=(.024-k*q.z-q.y)*inverseSqrt(1.+k*k);
    let best=min(min(t,q.y+.003),min(.0015-abs(x),.064-abs(q.z)));
    var n:vec3f;
    if(best==t){n=normalize(vec3f(0,1,k));}
    else if(best==q.y+.003){n=vec3f(0,-1,0);}
    else if(best==.064-abs(q.z)){n=vec3f(0,0,select(-1.,1.,q.z>=0.));}
    else {n=vec3f(select(-1.,1.,x>=0.),0,0);}
    nearest(s,-best,n,w);
}

fn tool(p:vec3f)->Surface {
    if(c.front.w<0.){
        let wall=glass(p);
        return Surface(wall.gap,wall.normal,vec3f());
    }
    var s=Surface(1.,vec3f(),vec3f());
    let d=p-c.center.xyz;
    if(all(abs(d)<vec3f(.115))){
        let q=localSpace(d);
        if(all(abs(q-vec3f(0,.019,0))<vec3f(.063,.031,.075))){
            let w=(p-(c.last.xyz+q.x*c.lastRight.xyz+q.y*c.lastUp.xyz+q.z*c.lastFront.xyz))*1000.;
            measureBox(&s,q-vec3f(0,.0195,-.0655),vec3f(.056,.0225,.0015),w);
            side(&s,q,w);
            measureBox(&s,q-vec3f(0,-.0015,.0585),vec3f(.053,.0015,.0055),w);
            measureBox(&s,q-vec3f(0,-.0015,-.058),vec3f(.053,.0015,.006),w);
            measureBox(&s,q-vec3f(0,-.0015,0),vec3f(.053,.0015,.0025),w);
            measureBox(&s,q-vec3f(slatX(q.x),-.0015,0),vec3f(.0015,.0015,.064),w);
            s.normal=world(s.normal);
        }
    }
    return s;
}
fn boundary(p:vec3f)->Surface {
    var s=tool(p);
    nearest(&s,p.y,vec3f(0,1,0),vec3f());
    let rim=outsideRim(p);
    let l=length(rim);
    if(l>0.){nearest(&s,.032-l,vec3f(-rim.x/l,0,-rim.y/l),vec3f());}
    s.distance*=1000.;
    return s;
}

// Store integer IDs and stamps directly. The sample stamp gates every read.
// The fixed bank stride remains valid when a drop extends the live prefix.
fn recall(id:u32,peer:u32)->vec4f {
    let key=bank[c.capacity+id];
    if(key.x!=peer+1u || key.y!=c.tick){return vec4f();}
    let a=unpack2x16float(key.z);
    let b=unpack2x16float(key.w);
    return vec4f(a.x,b.x,a.y,b.y);
}
fn remember(id:u32,peer:u32,h:vec4f) {
    bank[c.capacity+id]=vec4u(peer+1u,c.tick+1u,pack2x16float(h.xz),pack2x16float(h.yw));
}

fn cell(p:vec3f)->vec3i {return vec3i(floor(p/.00365));}
fn address(v:vec3i)->u32 {return u32(v.x+149*v.z+19667*v.y)&2097151u;}
fn corner(p:vec3f)->u32 {
    let v=vec3i(floor(p/.004));
    return u32(v.x+128*v.z+16384*v.y)&2097151u;
}
fn cornerOffset(k:u32)->u32 {return (k&1u)+((k&2u)<<6u)+((k&4u)<<12u);}

@compute @workgroup_size(256)
fn IndexGrains(@builtin(global_invocation_id) gid:vec3u) {
    let id=gid.x;
    if(id>=c.count){return;}
    let p=pos[id];
    previous[id]=p;
    if(p.w<=0.){return;}
    let past=motion[id];
    travel[id]=past;
    var magnitude=bitcast<u32>(length(past.xyz));
    if(past.w>=2.){magnitude=select(0u,1u,past.w==3.);}
    else if(!activeBed(0.,bitcast<f32>(magnitude),0.) && length(past.xz)<=sendCut){magnitude=0u;}
    if(magnitude!=0u) {
        let base=corner(p.xyz);
        for(var k=0u;k<8u;k++){
            atomicMax(&activity[(base+cornerOffset(k))&2097151u],magnitude);
        }
    }
    links[id]=atomicExchange(&grid[address(cell(p.xyz))],id+1u);
}

@compute @workgroup_size(128)
fn StepGrains(@builtin(global_invocation_id) gid:vec3u) {
    let id=gid.x;
    if(id>=c.count){return;}
    let p=previous[id];
    if(p.w<=0.){return;}
    let past=travel[id];
    let u=past.xyz;
    let s=boundary(p.xyz);
    let gap=s.distance-p.w*1000.;
    let base=corner(p.xyz);
    var largest=0u;
    for(var k=0u;k<8u;k++){
        largest=max(largest,atomicLoad(&activity[(base+cornerOffset(k))&2097151u]));
    }
    let visit=c.tick==0u || ((c.tick+(id>>7u))&15u)==0u;
    let prior=activeBed(select(length(u),0.,past.w>=2.),bitcast<f32>(largest),
                        select(0.,length(s.travel),gap<4.));
    if(!visit && !prior && largest==0u && all(u==vec3f())){
        bank[id]=vec4u();
        motion[id]=vec4f();
        return;
    }
    var sender=vec4f();
    let receiver=length(u)<2.474243380e-02f && (gap>=4. || all(s.travel==vec3f()));
    var bestRank=sendCut;
    var winner=0u;
    var peerTravel=vec3f();
    var orientation=vec3f();
    var peerGap=0.;
    var closest=2.;
    var support=max(anchor(gap,s.normal.y),anchor((p.y-p.w)*1000.,1.));
    let span=vec3f(p.w+.00206);
    let lo=cell(p.xyz-span);
    let hi=cell(p.xyz+span);
    var g:Graph;
    for(var y=lo.y;y<=hi.y;y++){
        for(var z=lo.z;z<=hi.z;z++){
            for(var x=lo.x;x<=hi.x;x++){
                var next=atomicLoad(&grid[address(vec3i(x,y,z))]);
                while(next!=0u){
                    let j=next-1u;
                    next=links[j];
                    if(j==id){continue;}
                    let b=previous[j];
                    let delta=p.xyz-b.xyz;
                    let r=p.w+b.w+.00052;
                    if(dot(delta,delta)<r*r){
                        let len=sqrt(max(dot(delta,delta),1.e-18));
                        let margin=(len-p.w-b.w)*1000.;
                        let evidence=linkEvidence(margin,delta.y/len);
                        let neighbour=travel[j];
                        if(neighbour.w==3.) {
                            if(all(u==vec3f())){sender+=airSignal(delta*1000.,(p.w+b.w)*1000.,u,neighbour.xyz);}
                        } else {support=max(support,evidence);}
                        let rank=length(neighbour.xz)*saturate((.52-margin)*1.5);
                        if(receiver && (rank>bestRank || (rank==bestRank && j<winner))){
                            bestRank=rank;
                            winner=j;
                            peerGap=margin;
                            orientation=delta/len;
                            peerTravel=neighbour.xyz;
                        }
                        closest=min(closest,len/(p.w+b.w));
                        observe(&g,delta*1000.,(p.w+b.w)*1000.,neighbour.xyz);
                    }
                }
            }
        }
    }
    let f=encode(g,s,p.w*1000.,u);
    let unsupported=support<=0.;
    var h=bitcast<vec4f>(bank[id]);
    var moveBy=vec3f();
    var route=1.;
    let listen=bestRank>sendCut;
    var pulse=vec3f();
    if(listen){
        var history=recall(id,winner);
        pulse=transmit(u,f.b[1],peerTravel,orientation,peerGap,bestRank,g.volume,&history);
        remember(id,winner,history);
    }
    let decode=prior && activeReceiver(length(u),length(f.b[1]),length(f.b[6]));
    if(unsupported && sparseGroup(g.volume) && gap>4.){
        route=3.;
        if(past.w!=3.){h=vec4f();}
        moveBy=airMotion(u,sender,&h);
    } else {
        if(past.w==3.){h=vec4f();}
        if(decode){moveBy=transportHead(network(f,&h,1.),f);}
        else {h=vec4f();}
        if(unsupported && all(moveBy==vec3f())){
            route=2.;
            moveBy=bedHead(flight(u,select(1.,0.,any(u!=vec3f()))));
        }
        if(route==1. && listen && accepts(pulse,bestRank)){
            moveBy=vec3f(pulse.x,moveBy.y,pulse.y);
        }
    }
    bank[id]=bitcast<vec4u>(h);
    let resting=select(0.,2.,pairMessage(closest)>alert);
    motion[id]=vec4f(moveBy,select(resting,route,any(moveBy!=vec3f())));
}

@compute @workgroup_size(256)
fn IndexEdges(@builtin(global_invocation_id) gid:vec3u) {
    let id=gid.x;
    if(id>=c.count){return;}
    let p=pos[id];
    if(p.w<=0.){return;}
    let endpoint=p.xyz+motion[id].xyz*.001;
    previous[id]=vec4f(endpoint,p.w);
    links[id]=atomicExchange(&grid[address(cell(endpoint))],id+1u);
}

// Both edge layers gather from the same immutable per-layer snapshot.
// Only the second layer publishes the updated positions.
fn exchange(id:u32,publish:bool) {
    if(id>=c.count){return;}
    let outNode=motion[id];
    if(outNode.w==0.){return;}
    let p=previous[id];
    if(p.w<=0.){return;}
    let span=vec3f(p.w+.00157);
    let lo=cell(p.xyz-span);
    let hi=cell(p.xyz+span);
    var agg=vec4f();
    for(var y=lo.y;y<=hi.y;y++){
        for(var z=lo.z;z<=hi.z;z++){
            for(var x=lo.x;x<=hi.x;x++){
                var next=atomicLoad(&grid[address(vec3i(x,y,z))]);
                while(next!=0u){
                    let j=next-1u;
                    next=links[j];
                    if(j==id){continue;}
                    let b=previous[j];
                    let delta=p.xyz-b.xyz;
                    let r=p.w+b.w;
                    let d2=dot(delta,delta);
                    if(d2<r*r*1.0213){
                        let len=sqrt(max(d2,1e-18));
                        let a=pairMessage(len/r)*r*1000.;
                        agg+=vec4f(delta*(a/len),a);
                    }
                }
            }
        }
    }
    var dx=agg.xyz/(1.+attenuation*agg.w);
    let q=p.xyz+dx*.001;
    let wall=tool(q);
    let r=p.w*1000.;
    dx+=wall.normal*(surfaceMessage(wall.distance/p.w)*r);
    dx.y+=surfaceMessage(q.y/p.w)*r;
    let rim=outsideRim(q);
    let l=length(rim);
    if(l>0.){
        let edge=(-rim/l)*(surfaceMessage((.032-l)/p.w)*r);
        dx+=vec3f(edge.x,0.,edge.y);
    }
    let total=outNode.xyz+dx;
    if(publish){
        let start=pos[id];
        pos[id]=vec4f(start.xyz+total*.001,start.w);
    }
    motion[id]=vec4f(total,outNode.w);
}
@compute @workgroup_size(128)
fn Message(@builtin(global_invocation_id) gid:vec3u){exchange(gid.x,false);}
@compute @workgroup_size(128)
fn Finish(@builtin(global_invocation_id) gid:vec3u){exchange(gid.x,true);}
