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
 {
   // Diffuse key on the camera side of the set, plus warm floor bounce.
   let key=normalize(vec3f(-.32,.61,-.88));
   let wrap=clamp(.24+.76*dot(N,key),0.,1.);
   let fill=vec3f(.685,.602,.52)*wrap+vec3f(.091,.062,.031)*(1.-max(N.y,0.));
   let shine=.082*pow(max(0.,dot(N,normalize(key+V))),18.);
   let sheen=vec3f(1.,.945,.85)*(shine+spec+.039*panels);
   return vec4f(i.color*sqrt(ao*(lights+fill))+sheen+f*.084,1.);
 }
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
 var p=g.xyz+(shape.x*v.side.xyz+shape.y*v.up.xyz)*g.w*1.09-v.front.xyz*g.w*.33;
 // The irregular sprite extends past the sphere used by the solver.
 // Keep its lower edge on the inside of the bottle floor at any view angle.
 if(v.settings.x==3. && g.y<1.55*g.w){p.y=max(g.y-g.w,p.y);}
 var col=mix(vec3f(.55,.51,.46),vec3f(.875,.84,.77),b);
 if(instances[batch].scale.w>.5){
   let packed=colors[id];
   col=unpack4x8unorm(packed).rgb*(.93+.155*b);
 }else{
   col=mix(col,vec3f(.61,.59,.58),.38*a);
   if(v.settings.x==2.){
     let local=abs(g.xz-vec2f(.045,.024));
     let gap=.032-length(max(local-vec2f(.218,.143),vec2f(0.)));
     // Outside the tray the maple adds warm bounce instead of rim shading.
     if(g.y<0.){col*=vec3f(1.08,1.02,.96);}
     else{col*=.78+.22*sqrt(clamp(gap*40.,0.,1.));}
   }else{
     let d=vec2f(.25,.175)-abs(g.xz);
     col*=select(1.,.78+.22*sqrt(clamp(min(d.x,d.y)*40.,0.,1.)),all(d>=vec2f(0)) && g.y<.09);
   }
 }
 col*=select(1.,.72,h<.06);
 return Chip(clipSpace(p),c,vec4f(col,h),g.xyz);
}
@fragment fn rock(i:Chip)->@location(0) vec4f{
 let a=i.uv;let rr=dot(a,a);
 if(rr>1. || max(abs(a.x*.76+a.y*.65),abs(a.y*.81-a.x*.57))>.88+.12*i.color.a){discard;}
 let z=sqrt(max(0.,1.-rr));
 let n=a.x*v.side.xyz+a.y*v.up.xyz-z*v.front.xyz;
 // A uniform branch skips the shadow-map lookup for every visible grain.
 var shadeLevel=1.;
 if(v.settings.w==0.){shadeLevel=shadow(i.world,.00155);}
 {
   // Keep the rounded grain lighting and highlights at both quality levels.
   let softbox=normalize(vec3f(-.32,.61,-.88));
   let diffuse=clamp(.11+.89*dot(n,softbox),0.,1.);
   let key=vec3f(.42,.397,.36)*diffuse;
   let sun=vec3f(.42,.373,.284)*max(0.,dot(n,v.light.xyz))*shadeLevel;
   let indirect=vec3f(.737,.729,.724)*(.9+.10*shadeLevel);
   let glitter=.058*pow(max(0.,dot(n,normalize(softbox-v.front.xyz))),21.);
   let radiance=i.color.rgb*(indirect+key+sun)*(.81+.19*z)+glitter;
   let tail=max(vec3f(0),radiance-.88);
   return vec4f(min(radiance,vec3f(.88))+tail/(1.+6.3*tail),1.);
 }
}
@vertex fn table(@builtin(vertex_index) id:u32)->Solid{
 let p=corner[id];
 return Solid(vec4f(p,.999999,1.),vec3f(0),vec3f(0),vec3f(p,0.));
}
@fragment fn surface(i:Solid)->@location(0) vec4f{
 let d=v.front.xyz+v.side.xyz*i.world.x/v.side.w+v.up.xyz*i.world.y/v.up.w;
 let p=v.eye.xyz+d*((-.011-v.eye.y)/min(d.y,-.01));
 let occlusion=shadow(p,.001);
 let screen=i.world.xy*vec2f(.5,-.5)+.5;
 let aspect=v.up.w/v.side.w;
 let pixels=vec2f(textureDimensions(room));
 let ratio=pixels.x/pixels.y;
 let tall=ratio<1.;
 let intro=v.settings.x==2.;
 let bottleScene=v.settings.x==3.;
 // Aspect-preserving cover fit. The upper room is a distant plate, with
 // a world-space maple floor for the panning camera and contact shadows.
 let patrol=v.settings.x==1.;
 let desktopH=select(select(clamp(.41-.19*abs(v.front.y),.18,.395),.137,patrol),.385,intro);
 let horizon=select(desktopH,select(.26,.115,patrol),tall);
 let span=min(.93,aspect*.684/(ratio*desktopH));
 let pan=clamp(v.front.x*.105,-.5*(1.-span),.5*(1.-span));
 let uv=vec2f(.5+(screen.x-.5)*span+pan,.695+(screen.y-desktopH)*ratio*span/aspect);
 let scale=select(.957,.804,patrol)*min(vec2f(1.),vec2f(aspect/ratio,ratio/aspect));
 let mobileUV=vec2f(.5,.0)+(screen-vec2f(.5,0.))*scale+vec2f(.046*v.front.x,select(.006,.162,patrol));
 let plate=textureSampleLevel(room,roomSampler,select(uv,mobileUV,tall),0.).rgb;
 let reach=clamp((.55-p.z)*.82,.0,1.);
 let gx=.49+(p.x+.13)*(.33+.40*reach);
 let bottleFloor=vec2f(uv.x,.705+.29*clamp((screen.y-desktopH)/(1.-desktopH),0.,1.));
 let coord=select(vec2f(gx,.702+.27*reach),bottleFloor,bottleScene);
 let maple=textureSampleLevel(room,roomSampler,coord,0.).rgb;
 let floorBlend=select(smoothstep(.99,1.35,screen.y/desktopH),0.,tall);
 let background=mix(plate,maple,floorBlend);
 let trayCenter=select(vec2f(0.),vec2f(.045,.024),intro);
 let tray=length(max(vec2f(0),abs(p.xz-trayCenter)-vec2f(.222,.143)));
 var matte=1.-.31*exp(-max(0.,tray-.026)*38.);
 if(intro){
   let paw=length((p.xz-vec2f(-.372,-.076))*vec2f(1.,.93));
   let under=length(p.xz-v.settings.yz);
   matte*= (1.-.38*exp(-max(0.,paw-.081)*31.))*(1.-.27*exp(-under*under*1450.));
 }else if(bottleScene){
   matte=1.-.36*exp(-max(0.,length(p.xz)-.063)*76.);
 }else if(patrol){
   matte*=1.-.23*exp(-max(0.,length(p.xz-v.settings.yz)-.073)*85.);
 }
 var softShadow=occlusion;
    if(screen.y>horizon-.08){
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
 let ambient=mix(1.,matte*(.785+.215*softShadow),smoothstep(horizon-.08,horizon+.04,screen.y));
 return vec4f(background*vec3f(1.,1.015,1.04)*ambient,1.);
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
 // Receive grain shadows on the inner disk at the actual contact plane.
 if(v.settings.w==0. && N.y>.999 && abs(i.world.y)<.00001){
   let cover=1.-shadow(i.world,.00015);
   return vec4f(col*(1.-.55*cover),mix(alpha,.90,cover));
 }
 return vec4f(col,alpha);
}
