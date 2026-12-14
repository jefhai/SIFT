// Shared geometry for Grain, TRACE and the EXAMM-3 graph.
@group(0) @binding(7) var<storage,read_write> wake:array<atomic<u32>>;
const Rest=20.;
const gravity=9.80665;
fn cell(p:vec3f)->vec3i {
    return clamp(vec3i((p+vec3f(.253,0,.178))/.00310),vec3i(),vec3i(163,103,115));
}
fn indexOf(a:vec3i)->u32 {return u32(a.x+164*(a.z+116*a.y));}
fn insertGrain(id:u32,p:vec3f) {
    links[id]=atomicExchange(&grid[indexOf(cell(p))],id+1u);
}
fn limitLength(a:vec3f,m:f32)->vec3f {
    return a*min(1.,m*inverseSqrt(max(1e-18,dot(a,a))));
}
fn needsWake(id:u32,p:vec3f)->bool {
    let flag=atomicLoad(&wake[id]);
    atomicStore(&wake[id],0u);
    if(flag!=0u){return true;}
    if(c.front.w>=0. && c.last.w>0. && all(abs(p-c.center.xyz)<vec3f(.112))){
        let t=localSpace(p-c.center.xyz);
        return abs(t.x)<.061 && abs(t.z)<.070 && t.y>-.008 && t.y<.047 &&
               (t.y<.005 || t.z<-.059 || abs(t.x)>.049);
    }
    return false;
}
struct Particle {p:vec3f, v:vec3f}
fn resolve(a:ptr<function,Particle>,n:vec3f,depth:f32) {
    (*a).p+=n*depth;
    let vn=dot((*a).v,n);
    (*a).v-=min(0.,vn)*1.035*n;
    (*a).v-=limitLength((*a).v-dot((*a).v,n)*n,.38*(max(0.,-vn)+.25*depth/c.center.w));
}
fn solid(q:ptr<function,Particle>,r:f32,o:vec3f,h:vec3f) {
    let a=(*q).p-o;
    let d=a-clamp(a,-h,h);
    let d2=dot(d,d);
    if(d2>=r*r){return;}
    var n:vec3f;
    var depth:f32;
    if(d2<1.e-14){
        let e=h-abs(a);
        if(e.y<=min(e.x,e.z)){n=vec3f(0,select(-1.,1.,a.y>=0.),0);depth=r+e.y;}
        else if(e.x<e.z){n=vec3f(select(-1.,1.,a.x>=0.),0,0);depth=r+e.x;}
        else {n=vec3f(0,0,select(-1.,1.,a.z>=0.));depth=r+e.z;}
    } else {
        let len=sqrt(d2);
        n=d/len;
        depth=r-len;
    }
    resolve(q,n,depth);
}
fn rail(a:ptr<function,Particle>,r:f32,prior:vec3f,primary:bool) {
    let q=(*a).p;
    let v=(*a).v;
    let k=.28125;
    let inv=inverseSqrt(1.+k*k);
    let xc=select(-.0545,.0545,q.x>=0.);
    if(abs(q.x-xc)>.0015+r || abs(q.z)>.064+r || q.y<-.003-r){return;}
    let cap=.024-k*q.z;
    let clearTop=(cap-q.y)*inv;
    if(clearTop< -r){return;}
    let z=clamp(q.z,-.064,.064);
    var u=vec2f(clamp(q.y,-.003,.024-k*z),z);
    if(q.y>u.x){
        let zt=clamp((q.z-k*(q.y-.024))/(1.+k*k),-.064,.064);
        u=vec2f(.024-k*zt,zt);
    }
    let d=vec3f((q.x-xc)-clamp(q.x-xc,-.0015,.0015),q.yz-u);
    let d2=dot(d,d);
    if(d2>=r*r){return;}
    var n:vec3f;
    var depth:f32;
    if(d2<1.e-14){
        var clearance=clearTop;
        n=vec3f(0,inv,k*inv);
        if(.0015-abs(q.x-xc)<clearance){
            clearance=.0015-abs(q.x-xc);n=vec3f(select(-1.,1.,q.x>=xc),0,0);
        }
        if(.064-abs(q.z)<clearance){
            clearance=.064-abs(q.z);n=vec3f(0,0,select(-1.,1.,q.z>=0.));
        }
        if(q.y+.003<clearance){clearance=q.y+.003;n=vec3f(0,-1,0);}
        depth=r+clearance;
    } else {
        let len=sqrt(d2);n=d/len;depth=r-len;
    }
    let vn=dot(v,n);
    resolve(a,n,depth);
    if(primary && c.last.w==0. && vn<0. && n.y>.95 && n.z>.26 && abs(n.x)<.00001){
        let old=localSpace(prior-c.center.xyz);
        let gap=(old.y+k*old.z-.024)*inv-r;
        let delta=(*a).p-old;
        let slip=delta-n*dot(n,delta);
        let vt=v-vn*n;
        if(abs(old.x-xc)<.0015 && abs(old.z-r*k*inv)<.064 &&
           abs(gap)<.000001 && dot(slip,slip)<=.38*.38*depth*depth &&
           dot(vt,vt)<=.38*.38*vn*vn){(*a).p-=slip;}
    }
}
fn scoop(p:vec3f,v:vec3f,r:f32,prior:vec3f,legacy:bool,primary:bool)->Particle {
    if(c.front.w<0.){return Particle(p,v);}
    if(any(abs(p-c.center.xyz)>vec3f(.105,.110,.105))){return Particle(p,v);}
    let q=localSpace(p-c.center.xyz);
    if(any(abs(q-vec3f(0,.019,0))>vec3f(.059,.026,.070))){return Particle(p,v);}
    let surface=(c.center.xyz-c.last.xyz + q.x*(c.right.xyz-c.lastRight.xyz)
        +q.y*(c.up.xyz-c.lastUp.xyz)+q.z*(c.front.xyz-c.lastFront.xyz))/c.center.w;
    var a=Particle(q,localSpace(v-surface));
    solid(&a,r,vec3f(0,.0195,-.0655),vec3f(.056,.0225,.0015));
    if(legacy){
        // The compact TRACE scene retains the original local box approximation.
        let h=.024-.28125*clamp(q.z,-.064,.064);
        solid(&a,r,vec3f(select(-.0545,.0545,a.p.x>=0.),(h-.003)*.5,0),
              vec3f(.0015,(h+.003)*.5,.064));
    } else {rail(&a,r,prior,primary);}
    if(abs(a.p.y+.0015)<.00151+r){
        solid(&a,r,vec3f(0,-.0015,.0585),vec3f(.053,.0015,.0055));
        solid(&a,r,vec3f(0,-.0015,-.058),vec3f(.053,.0015,.006));
        solid(&a,r,vec3f(0,-.0015,0),vec3f(.053,.0015,.0025));
        solid(&a,r,vec3f(slatX(a.p.x),-.0015,0),vec3f(.0015,.0015,.064));
    }
    return Particle(c.center.xyz+world(a.p),surface+world(a.v));
}
fn tray(p0:vec3f,v0:vec3f,r:f32)->Particle {
    var p=p0;
    var v=v0;
    let offset=outsideRim(p);
    let rim=.032-r;
    if(dot(offset,offset)>rim*rim){
        let n=normalize(offset);
        let d=n*(length(offset)-rim);
        p-=vec3f(d.x,0,d.y);
        let dv=n*max(0.,dot(v.xz,n))*1.04;
        v-=vec3f(dv.x,0,dv.y);
        v*=.95;
    }
    if(p.y<r){
        p.y=r;
        let friction=max(0.,1.-.53*abs(v.y)/max(.0001,length(v.xz)));
        v.x*=friction;
        v.z*=friction;
        v.y=max(0.,-v.y*.025);
    }
    return Particle(p,v);
}
