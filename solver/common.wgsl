struct Params {
    center:vec4f, right:vec4f, up:vec4f, front:vec4f,
    last:vec4f, lastRight:vec4f, lastUp:vec4f, lastFront:vec4f,
    count:u32, tick:u32, capacity:u32, spare:u32,
}
@group(0) @binding(0) var<uniform> c:Params;
@group(0) @binding(1) var<storage,read_write> pos:array<vec4f>;
@group(0) @binding(2) var<storage,read_write> motion:array<vec4f>;
@group(0) @binding(3) var<storage,read_write> grid:array<atomic<u32>>;
@group(0) @binding(4) var<storage,read_write> links:array<u32>;
@group(0) @binding(5) var<storage,read_write> previous:array<vec4f>;
@group(0) @binding(6) var<storage,read_write> travel:array<vec4f>;

fn localSpace(d:vec3f)->vec3f {
    return vec3f(dot(d,c.right.xyz),dot(d,c.up.xyz),dot(d,c.front.xyz));
}
fn world(q:vec3f)->vec3f {
    return c.right.xyz*q.x+c.up.xyz*q.y+c.front.xyz*q.z;
}
fn slatX(x:f32)->f32 {
    return clamp(round((x+.0545)/c.right.w),1.,c.up.w)*c.right.w-.0545;
}
fn outsideRim(p:vec3f)->vec2f {
    if(c.front.w<0.){return vec2f();}
    return p.xz-clamp(p.xz,-vec2f(.218,.143),vec2f(.218,.143));
}

// Interior profile in a vertical radial section. The normal follows the
// derivative of the same cubic as the rendered glass, including both joins.
// The top is an open circular lip. A grain above it can pass through.
struct Glass { gap:f32, normal:vec3f }
fn glass(p:vec3f)->Glass {
    let rho=length(p.xz);
    let radial=p.xz/max(1.e-8,rho);
    if(p.y>.282){
        let lip=vec2f(.023-rho,p.y-.282);
        let d=length(lip);
        let n=lip/max(d,1.e-8);
        return Glass(d,vec3f(-radial.x*n.x,n.y,-radial.y*n.x));
    }
    let t=saturate((p.y-.18)/.058);
    let radius=.074-.051*(t*t*(3.-2.*t));
    let slope=(-.051*6./.058)*t*(1.-t);
    let inv=inverseSqrt(1.+slope*slope);
    return Glass((radius-rho)*inv,vec3f(-radial.x,slope,-radial.y)*inv);
}

@compute @workgroup_size(256)
fn BottleKick(@builtin(global_invocation_id) gid:vec3u) {
    let id=gid.x;
    if(id>=c.count || pos[id].w<=0.){return;}
    let v=motion[id];
    // A nonzero inertial input wakes sleeping SI grains. The displacement
    // models retain the previous expert route and its recurrent history.
    motion[id]=vec4f(v.xyz+vec3f(c.lastRight.w,0,c.lastUp.w),select(v.w,0.,c.front.w== -1.));
}
fn glassVelocity(v:vec3f,n:vec3f,mu:f32)->vec3f {
    let approach=min(0.,dot(v,n));
    let vt=v-dot(v,n)*n;
    let loss=min(1.,mu*(-approach)/max(length(vt),1.e-8));
    return v-1.035*approach*n-loss*vt;
}
@compute @workgroup_size(256)
fn BottleProject(@builtin(global_invocation_id) gid:vec3u) {
    let id=gid.x;
    if(id>=c.count){return;}
    let a=pos[id];
    let r=a.w;
    if(r<=0.){return;}
    // The shared projection addresses only residual penetration into the
    // bottle. Tangential motion and the open inlet remain unconstrained.
    var p=a.xyz;
    if(p.y>=r && (p.y>.282+r || dot(p.xz,p.xz)<.020*.020)){return;}
    var wall=glass(p);
    if(wall.gap>=r && p.y>=r){return;}
    let s=motion[id];
    var v=s.xyz;
    if(wall.gap<r){
        v=glassVelocity(v,wall.normal,.22);
        // Project along the smooth shoulder normal, re-evaluating the
        // profile after vertical displacement. One iteration suffices for
        // the straight sides and neck.
        for(var i=0u;i<4u;i++){
            p+=wall.normal*(r-wall.gap);
            wall=glass(p);
            if(wall.gap>=r-1.e-8){break;}
        }
    }
    if(p.y<r){
        p.y=r;
        v=glassVelocity(v,vec3f(0,1,0),.53);
    }
    pos[id]=vec4f(p,r);
    motion[id]=vec4f(v,s.w);
}
