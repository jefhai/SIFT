struct View {
 eye:vec4f, side:vec4f, up:vec4f, front:vec4f,
 light:vec4f, across:vec4f, above:vec4f, focus:vec4f, settings:vec4f
}
struct Instance { center:vec4f, q:vec4f, scale:vec4f }
@group(0) @binding(0) var<uniform> v:View;
@group(0) @binding(1) var<storage,read> instances:array<Instance>;
@group(1) @binding(0) var<storage,read> points:array<vec4f>;
@group(1) @binding(1) var<storage,read> colors:array<u32>;
@group(2) @binding(0) var shade:texture_depth_2d;
@group(2) @binding(1) var comparison:sampler_comparison;
@group(2) @binding(2) var room:texture_2d<f32>;
@group(2) @binding(3) var roomSampler:sampler;
fn rotate(q:vec4f,a:vec3f)->vec3f {return a+2.*cross(q.xyz,cross(q.xyz,a)+q.w*a);}
fn clipSpace(world:vec3f)->vec4f {
 let u=world-v.eye.xyz;
 let z=dot(u,v.front.xyz);
 return vec4f(dot(u,v.side.xyz)*v.side.w,dot(u,v.up.xyz)*v.up.w,z*1.0005-.004,z);
}
fn litSpace(world:vec3f)->vec4f{
 let a=world-v.focus.xyz;
 return vec4f(dot(a,v.across.xyz)*v.across.w,dot(a,v.above.xyz)*v.above.w,.5-dot(a,v.light.xyz)*.64,1.);
}
fn shadow(world:vec3f,bias:f32)->f32{
 let p=litSpace(world);
 let uv=p.xy*vec2f(.5,-.5)+.5;
 let t=textureSampleCompareLevel(shade,comparison,uv,p.z-bias);
 return select(1.,t,all(abs(p.xy)<vec2f(.999)));
}
struct Solid {
 @builtin(position) clip:vec4f, @location(0) normal:vec3f, @location(1) color:vec3f, @location(2) world:vec3f
}
struct Mesh { @location(0) p:vec3f, @location(1) n:vec3f, @location(2) color:vec3f, @builtin(instance_index) id:u32 }
fn solidWorld(a:Mesh)->vec3f {
 let m=instances[a.id];
 return rotate(m.q,a.p*m.scale.xyz)+m.center.xyz;
}
@vertex fn mesh(a:Mesh)->Solid{
 let world=solidWorld(a);
 let n=rotate(instances[a.id].q,a.n);
 return Solid(clipSpace(world),n,a.color,world);
}
@vertex fn shadowMesh(a:Mesh)->@builtin(position) vec4f{return litSpace(solidWorld(a));}
@fragment fn plastic(i:Solid)->@location(0) vec4f{
 let N=normalize(i.normal);let V=normalize(v.eye.xyz-i.world);
 let L=v.light.xyz;let f=pow(1.-clamp(dot(N,V),0.,1.),4.);
 let visibility=shadow(i.world,.00125);
 let R=reflect(-V,N);let soft=clamp(.52+.21*N.y,0.,1.);
 let rim=normalize(vec3f(.36,.69,.74));
 let panels=smoothstep(.65,.98,R.y)*(.25+.75*smoothstep(.41,.95,abs(R.x)*4.));
 let spec=.12*pow(max(0.,dot(N,normalize(L+V))),88.)*visibility+.18*pow(max(0.,dot(N,normalize(rim+V))),110.);
 let ao=mix(.72,1.,smoothstep(-.013,.075,i.world.y));
 let lights=vec3f(soft)+vec3f(.57,.54,.49)*max(0.,dot(N,L))*visibility+.19*max(0.,dot(N,rim));
 return vec4f(i.color*sqrt(ao*lights)+spec+(.029+.095*panels)*f+.046*panels,1.);
}
fn hash(id:u32)->f32{
 var n=id;n^=n>>16u;n*=0x7feb352du;n^=n>>15u;n*=0x846ca68bu;n^=n>>16u;return f32(n)*2.32830643654e-10;
}
struct Chip {@builtin(position) clip:vec4f,@location(0) uv:vec2f,@location(1) @interpolate(flat) color:vec4f,
 @location(2) @interpolate(flat) world:vec3f}
const corner=array<vec2f,6>(vec2f(-1,-1),vec2f(-1,1),vec2f(1,1),vec2f(1,1),vec2f(1,-1),vec2f(-1,-1));
fn worldGrain(id:u32,batch:u32)->vec4f{
 let g=points[id];let b=instances[batch];
 return vec4f(g.xyz+b.center.xyz,g.w*b.center.w);
}
@vertex fn castChip(@builtin(vertex_index) vert:u32,@builtin(instance_index) batch:u32)->@builtin(position) vec4f {
 let g=worldGrain(vert/6u,batch);
 let c=corner[vert%6u];
 if(g.w<=0.){return vec4f(2,2,2,1);}
 return litSpace(g.xyz+g.w*(v.across.xyz*c.x+v.above.xyz*c.y));
}
@vertex fn grain(@builtin(vertex_index) vert:u32,@builtin(instance_index) batch:u32)->Chip{
 let id=vert/6u;let g=worldGrain(id,batch);
 if(g.w<=0.){return Chip(vec4f(2,2,2,1),vec2f(0),vec4f(0),vec3f(0));}
 let c=corner[vert%6u];
 let h=hash(id+15u);let b=hash(id+1399u);let a=hash(id+863u);
 let shape=vec2f(c.x*(.96+.10*b)+c.y*(a-.5)*.21,c.y*(.91+.15*a));
 let p=g.xyz+(shape.x*v.side.xyz+shape.y*v.up.xyz)*g.w*1.09-v.front.xyz*g.w*.33;
 var col=mix(vec3f(.55,.51,.46),vec3f(.875,.84,.77),b);
 if(instances[batch].scale.w>.5){
   let packed=colors[id];
   col=unpack4x8unorm(packed).rgb*(.93+.155*b);
 }else{
   col=mix(col,vec3f(.61,.59,.58),.38*a);
   let d=vec2f(.25,.175)-abs(g.xz);
   col*=select(1.,.78+.22*sqrt(clamp(min(d.x,d.y)*40.,0.,1.)),all(d>=vec2f(0)) && g.y<.09);
 }
 col*=select(1.,.72,h<.06);
 return Chip(clipSpace(p),c,vec4f(col,h),g.xyz);
}
@fragment fn rock(i:Chip)->@location(0) vec4f{
 let a=i.uv;let rr=dot(a,a);
 if(rr>1. || max(abs(a.x*.76+a.y*.65),abs(a.y*.81-a.x*.57))>.88+.12*i.color.a){discard;}
 let z=sqrt(max(0.,1.-rr));
 let n=a.x*v.side.xyz+a.y*v.up.xyz-z*v.front.xyz;
 let shadeLevel=shadow(i.world,.00155);
 let brightness=(.74+.4*max(0.,dot(n,v.light.xyz))+.08*select(0.,1.,v.settings.x==2.))*(.81+.19*z)*(.74+.26*shadeLevel);
 return vec4f(i.color.rgb*brightness,1.);
}
@vertex fn table(@builtin(vertex_index) id:u32)->Solid{
 let p=corner[id];
 return Solid(vec4f(p,.999999,1.),vec3f(0),vec3f(0),vec3f(p,0.));
}
@fragment fn surface(i:Solid)->@location(0) vec4f{
 let d=v.front.xyz+v.side.xyz*i.world.x/v.side.w+v.up.xyz*i.world.y/v.up.w;
 let p=v.eye.xyz+d*((-.011-v.eye.y)/min(d.y,-.01));
 let base=mix(vec3f(.976,.955,.904),vec3f(.815,.837,.806),clamp(.4+.21*i.world.x+.22*i.world.y+.09*length(i.world),0.,1.));
 let q=abs(p.xz)-vec2f(.219,.144);
 let dist=max(0.,min(max(q.x,q.y),0.)+length(max(q,vec2f(0)))-.032);
 var ao=1.-.23*exp(-dist*48.)-.07*exp(-dist*12.);
 let occlusion=shadow(p,.001);
 if(v.settings.x>2.5){
    let centered=length(p.xz);
    let desk=mix(vec3f(.94,.925,.875),vec3f(.76,.861,.856),clamp(.45+.45*i.world.y+.13*i.world.x,0.,1.));
    return vec4f(desk*(1.-.26*exp(-max(0.,centered-.063)*76.)),1.);
 }
 if(v.settings.x>1.5){
    // Distant plate and ground projection share the same sunlit maple planks.
    let screen=i.world.xy*vec2f(.5,-.5)+.5;
    let aspect=v.up.w/v.side.w;
    let portrait=1.-smoothstep(.55,1.3,aspect);
    let span=mix(.93,.47,portrait);
    let u=.5+(screen.x-.5)*span+.115*v.front.x;
    let baseY=.385-.004*portrait;
    let h=screen.y/baseY;
    let uv=vec2f(u,mix(.06,.695,h));
    let reach=clamp((.48-p.z)*.89,0.,1.);
    let gx=.49+(p.x+.13)*(.33+.40*reach);
    let coord=vec2f(gx,.702+.27*reach);
    let distant=textureSampleLevel(room,roomSampler,uv,0.).rgb;
    let maple=textureSampleLevel(room,roomSampler,coord,0.).rgb;
    let ground=smoothstep(.98,1.36,h);
    let background=mix(distant,maple,ground);
    let paw=length((p.xz-vec2f(-.372,-.076))*vec2f(1.,.93));
    let tray=length(max(vec2f(0),abs(p.xz-vec2f(.045,.024))-vec2f(.222,.143)));
    let matte=1.-.38*exp(-max(0.,paw-.081)*31.)-.31*exp(-max(0.,tray-.026)*38.);
    let under=length(p.xz-vec2f(v.settings.y,-.293));
    let cushion=1.-.27*exp(-under*under*1450.);
    var softShadow=occlusion;
    if(screen.y>.30){
     let sm=litSpace(p);
     let uv2=sm.xy*vec2f(.5,-.5)+.5;
     if(all(abs(sm.xy)<vec2f(.989))){
      let off=vec2f(.0025,.0017);
      softShadow=(occlusion+textureSampleCompareLevel(shade,comparison,uv2+off,sm.z-.001)+
       textureSampleCompareLevel(shade,comparison,uv2-off,sm.z-.001)+
       textureSampleCompareLevel(shade,comparison,uv2+vec2f(-off.y,off.x),sm.z-.001)+
       textureSampleCompareLevel(shade,comparison,uv2+vec2f(off.y,-off.x),sm.z-.001))*.2;
     }
    }
    let ambient=mix(1.,cushion*matte*(.785+.215*softShadow),smoothstep(.30,.43,screen.y));
    return vec4f(background*vec3f(1.,1.015,1.04)*ambient,1.);
 }
 if(v.settings.x>.5){
    ao*=1.-.23*exp(-max(0.,length(p.xz-vec2f(.384,.063))-.073)*85.);
 }
 return vec4f(base*ao*(.89+.11*occlusion),1.);
}
@vertex fn bottle(a:Mesh)->Solid{
 let m=instances[a.id];
 let part=a.color.x;
 let f=m.center.w*smoothstep(.308,.348,a.p.y);
 let deform=vec3f(1.-.226*f,1.-.112*f,1.+.085*f);
 let pivot=vec3f(0,.312,0);
 let world=(a.p-pivot)*deform+pivot+m.center.xyz;
 return Solid(clipSpace(world),a.n/deform,vec3f(part,0.,0.),world);
}
@fragment fn windowGlass(i:Solid)->@location(0) vec4f{
 let V=normalize(v.eye.xyz-i.world);
 let N=normalize(i.normal);
 let d=dot(V,N);
 let f=pow(1.-clamp(abs(d),0.,1.),3.);
 let R=reflect(-V,N);
 let a=dot(R,v.side.xyz);
 let b=dot(R,v.up.xyz);
 let c=dot(R,-v.front.xyz);
 // A single soft vertical window reflected on the near surface. Use the
 // visible normal, so the front and rear panes do not duplicate the strip.
 let nx=dot(N,v.side.xyz);let ny=dot(N,v.up.xyz);
 let specAngle=nx+.53-.12*ny;
 let cap=1.-smoothstep(.35,.89,abs(ny-.14));
 let nearFace=smoothstep(.04,.25,d);
 let column=(.42*exp(-33.*specAngle*specAngle)+.36*exp(-340.*specAngle*specAngle))*cap;
 let key=pow(max(0.,dot(R,normalize(vec3f(-.37,.67,-.66)))),22.);
 let glint=nearFace*(column*(.57+.43*smoothstep(.04,.24,i.world.y))+.77*key+.16*pow(max(0.,nx),8.));
 let foot=1.-smoothstep(.0,.012,i.world.y);
 let ring=i.color.x>1.5;
 let tint=select(vec3f(.16,.46,.49),vec3f(.12,.31,.32),ring);
 let intensity=.029+.024*min(i.color.x,1.)+.62*f+.24*foot+.082*abs(N.y);
 let alpha=select(clamp(intensity+glint*.83,.025,.99),1.,ring);
 let steel=tint*(.86+max(0.,dot(v.light.xyz,N))*.33)+.11*abs(a);
 let col=mix(select(tint,steel,ring),vec3f(1.),clamp(glint*1.57+.18*max(0.,a),0.,1.));
 return vec4f(col,alpha);
}
