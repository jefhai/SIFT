// Skin complete baked grain volumes. Local units are millimetres, +Z faces the viewer.
@group(0) @binding(0) var<storage,read> model:array<u32>;
@group(0) @binding(1) var<storage,read_write> points:array<vec4f>;
@group(0) @binding(2) var<storage,read_write> paint:array<u32>;
@group(0) @binding(3) var<uniform> clock:vec4f;
fn turn(a:vec2f,t:f32)->vec2f{
 return vec2f(a.x*cos(t)-a.y*sin(t),a.x*sin(t)+a.y*cos(t));
}
fn nod(p:vec3f,pitch:f32,yaw:f32)->vec3f{
 let neck=vec3f(0,108,19);
 let r=p-neck;
 let yz=turn(r.yz,pitch);
 let xz=turn(vec2f(r.x,yz.y),-yaw);
 return vec3f(xz.x,yz.x,xz.y)+neck;
}
// Rotate the cross section from its rest direction to the bent arm tangent.
fn alignJoint(d:vec3f,to:vec3f)->vec3f{
 let base=normalize(vec3f(0,-1,.28404));
 let axis=cross(base,to);
 return d+cross(axis,d)+cross(axis,cross(axis,d))/(1.+dot(base,to));
}
@compute @workgroup_size(128)
fn animate(@builtin(global_invocation_id) tid:vec3u){
 let id=tid.x;
 if(id>=arrayLength(&points)){return;}
 let xy=model[3*id];let zr=model[3*id+1];
 var color=model[3*id+2];
 var p=vec3f(f32(i32(xy<<16)>>16),f32(i32(xy)>>16),f32(i32(zr<<16)>>16))*.05;
 let radius=f32((zr>>16)&255)*.02;
 let part=zr>>24;
 let t=clock.x;
 if(part==7u){
    points[id]=vec4f(p*.001+vec3f(.045,0,.024),radius*.001);paint[id]=0u;return;
 }
 if(part==6u){
    let dx=clock.y;
    let xy2=turn(p.xy,-dx/.035);
    points[id]=vec4f(vec3f(xy2,p.z)*.001+vec3f(dx,.024,-.293),radius*.001);
    paint[id]=color;return;
 }
 let beat=sin(1.8849556*t);
 let groom=smoothstep(.24,1.24,t)*(1.-smoothstep(4.1,4.76,t));
 let lick=.5-.5*cos((t-1.14)*6.7);
 let track=smoothstep(4.62,5.35,t)*(1.-smoothstep(7.65,8.65,t));
 let bat=smoothstep(5.90,6.35,t)*(1.-smoothstep(6.45,7.13,t));
 let swipe=smoothstep(6.24,6.57,t);
 let recover=smoothstep(6.45,6.85,t)*(1.-smoothstep(7.,7.88,t));
 let blink=max(max(1.-smoothstep(.074,.215,abs(t-1.87)),1.-smoothstep(.064,.193,abs(t-4.28))),
                1.-smoothstep(.082,.213,abs(t-7.27)));
 let pitch=.06+beat*.023+groom*(.37+.21*lick)+track*.54+bat*.14;
 let yaw=.065*sin(t*1.256637)+groom*.20+track*(.68-.52*smoothstep(5.35,6.33,t)+.56*smoothstep(6.5,7.6,t));
 let breathe=vec3f(0,1.2*beat,.53*beat);
 let rest=vec3f(21.2,11.75,64.08);
 let wash=vec3f(23,61+2*lick,84);
 let raised=mix(mix(rest,wash,groom),vec3f(37,58,72)+vec3f(21,9,6)*recover,track);
 let paw=mix(raised,vec3f(-.30+31.*swipe,22,93),bat);
 let roll=-.63*groom+track*(-.29+.36*bat);
 if(part==1u||part==8u){
   if(part==8u&&blink>0.){
     let u=abs(p.x)/1.285-17.;
     let yy=p.y/1.175-107.;let zz=p.z/1.335-16.;
     let v=.9396926*yy-.3420201*zz-4.-.08*u;
     let dist=abs(v-1.5+.048*u*u);
     let opening=(1.-blink)*14.;
     if(dist>opening){color=select(0xff4b9deeu,0xff231922u,dist<opening+1.55);}
   }
   // Paint the aperture and the pink tongue on the existing muzzle points.
   // The chirp's two formant peaks are followed by a brief soft tail.
   if(part==1u && abs(p.x)<14. && p.z>52.){
     let elapsed=select(t-.10,t-8.75,t>6.);
     let vowels=smoothstep(.097,.321,elapsed)*(1.-smoothstep(.492,.654,elapsed));
     let openingTail=.25*smoothstep(.53,.69,elapsed)*(1.-smoothstep(.737,.864,elapsed));
     let open=vowels*(.926+.074*cos(44.88*(elapsed-.48)))+openingTail;
     if(open>.015){
       let u=abs(p.x)/1.285;
       let v=.9396926*(p.y/1.175-107.)-.3420201*(p.z/1.335-16.);
       let top=-14.6+.123*(u-4.6)*(u-4.6);
       let halfWidth=5.9+2.3*open;
       let depth=10.2*open*sqrt(max(0.,1.-pow(u/halfWidth,2.)));
       let delta=top-v;
       if(u<halfWidth && delta>-.4 && delta<depth){
         color=0xff2e1b46u;
         if(delta>depth*.47+.077*u*u && delta<depth-.96 && u<5.7){
           color=select(0xff8681ffu,0xff6466e5u,u<.72);
         }
       }
     }
   }
   p=nod(p,pitch,yaw)+breathe;
 }else if(part==5u){
   let show=smoothstep(.87,1.,groom)*smoothstep(.1,.89,lick);
   if(show<.01){points[id]=vec4f(0);return;}
   let root=nod(vec3f(1,125,72),pitch,yaw)+breathe;
   let goal=paw+vec3f(-6,11,11);
   let f=.01*p.z;
   let bend=vec3f(0,1.5,9)*4.*f*(1.-f);
   p=root+show*(f*(goal-root)+bend)+vec3f(p.x,p.y*.32,p.y)*sqrt(show);
 }else if(part==2u){
   let w=smoothstep(12.,105.,p.y)*smoothstep(43.,87.,-p.x);
   p+=vec3f(9.*sin(t*1.8849556),3.*cos(t*1.8849556),13.*sin(t*2.513274))*w;
 }else if(part==3u){
   let shoulder=vec3f(20.56,70,46.87)+breathe*.65;
   let bend=mix(vec3f(20.56,41.5,54.96),vec3f(30,30,46),groom);
   let elbow=mix(bend,vec3f(41,34,48)+vec3f(-19,0,5)*bat,track);
   let wrist=paw+vec3f(-.64,1.25,-1.02)+vec3f(0,2,-7)*(track+groom);
   let f=clamp((70.-p.y)/57.,0.,1.);
   let a=mix(shoulder,elbow,f);let b=mix(elbow,wrist,f);
   let orig=vec3f(20.56,70.-57.*f,46.87+16.19*f);
   p=mix(a,b,f)+alignJoint(p-orig,normalize(b-a));
 }else if(part==4u){
   let u=p-rest;
   p=paw+vec3f(u.x,turn(u.yz,roll));
 }else{
   let drift=smoothstep(8.,112.,p.y);
   p+=breathe*drift+vec3f(.011*beat*p.x,0,.014*beat*p.z)*drift;
 }
 let size=.00185;
 points[id]=vec4f(p*vec3f(1,1,-1)*size+vec3f(-.362,-.010,-.061),radius*size);
 paint[id]=color;
}
