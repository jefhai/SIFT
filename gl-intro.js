// WebGL2 presentation path for the opening only. It uses the complete SIFT
// point volume. All skeletal posing and facial paint run in the vertex stage.
import {Camera,euler} from './render.js'
import {scatter,restingScoop} from './intro.js?v=11'
import {loadMeshes} from './assets/meshes/meshes.js'

const shared=`#version 300 es
precision highp float;
precision highp int;
uniform vec3 eye, side, up, front;
uniform vec4 timing; // local seconds, ball x, viewport width and height
uniform bool casting;
const float focal=3.07768354;
const vec3 sun=normalize(vec3(.61,.94,.38));
const vec3 across=normalize(cross(vec3(0,0,1),sun));
const vec3 above=cross(sun,across);
const vec3 key=normalize(vec3(-.32,.61,-.88));
vec3 lightSpace(vec3 world){
 vec3 v=world-vec3(.02,.06,0);
 return vec3(1.7*dot(v,across),2.05*dot(v,above),-1.28*dot(v,sun));
}
vec4 project(vec3 world){
 if(casting)return vec4(lightSpace(world),1.);
 vec3 v=world-eye;
 float d=dot(v,front);
 return vec4(dot(v,side)*focal*timing.w/timing.z,dot(v,up)*focal,d*1.001-.008,d);
}`
const lit=shared+`
uniform highp sampler2DShadow shadowMap;
out vec4 frag;
float shadow(vec3 world,float bias){
 vec3 s=lightSpace(world)*.5+.5;
 return any(greaterThan(abs(s.xy-.5),vec2(.499)))?1.:texture(shadowMap,s-vec3(0,0,bias));
}`
const pointVertex=shared+`
layout(location=0) in uvec3 data;
flat out vec4 tint;
flat out vec3 world;
flat out vec3 shape;
float hash(uint n){
 n^=n>>16u;n*=0x7feb352du;n^=n>>15u;n*=0x846ca68bu;n^=n>>16u;
 return float(n)*2.32830643654e-10;
}
vec2 turn(vec2 a,float t){
 return vec2(a.x*cos(t)-a.y*sin(t),a.x*sin(t)+a.y*cos(t));
}
vec3 nod(vec3 p,float pitch,float yaw){
 vec3 neck=vec3(0,108,19);
 vec3 r=p-neck;
 vec2 yz=turn(r.yz,pitch);
 vec2 xz=turn(vec2(r.x,yz.y),-yaw);
 return vec3(xz.x,yz.x,xz.y)+neck;
}
// Rotate the cross section from its rest direction to the bent arm tangent.
vec3 alignJoint(vec3 d,vec3 to){
 vec3 base=normalize(vec3(0,-1,.28404));
 vec3 axis=cross(base,to);
 return d+cross(axis,d)+cross(axis,cross(axis,d))/(1.+dot(base,to));
}
vec4 pose(vec3 p,float radius,uint part,inout uint color){
 float t=timing.x;
 if(part==7u)return vec4(p*.001+vec3(.045,0,.024),radius*.001*1.13);
 if(part==6u)return vec4(vec3(turn(p.xy,-timing.y/.035),p.z)*.001+vec3(timing.y,.024,-.293),radius*.001*1.04);
 float beat=sin(1.8849556*t);
 float groom=smoothstep(.24,1.24,t)*(1.-smoothstep(4.1,4.76,t));
 float lick=.5-.5*cos((t-1.14)*6.7);
 float track=smoothstep(4.62,5.35,t)*(1.-smoothstep(7.65,8.65,t));
 float bat=smoothstep(5.90,6.35,t)*(1.-smoothstep(6.45,7.13,t));
 float swipe=smoothstep(6.24,6.57,t);
 float recover=smoothstep(6.45,6.85,t)*(1.-smoothstep(7.,7.88,t));
 float blink=max(max(1.-smoothstep(.074,.215,abs(t-1.87)),1.-smoothstep(.064,.193,abs(t-4.28))),
                1.-smoothstep(.082,.213,abs(t-7.27)));
 float pitch=.06+beat*.023+groom*(.37+.21*lick)+track*.54+bat*.14;
 float yaw=.065*sin(t*1.256637)+groom*.20+track*(.68-.52*smoothstep(5.35,6.33,t)+.56*smoothstep(6.5,7.6,t));
 vec3 breathe=vec3(0,1.2*beat,.53*beat);
 vec3 rest=vec3(21.2,11.75,64.08);
 vec3 wash=vec3(23,61.+2.*lick,84);
 vec3 raised=mix(mix(rest,wash,groom),vec3(37,58,72)+vec3(21,9,6)*recover,track);
 vec3 paw=mix(raised,vec3(-.30+31.*swipe,22,93),bat);
 float roll=-.63*groom+track*(-.29+.36*bat);
 if(part==1u||part==8u){
   if(part==8u&&blink>0.){
     float u=abs(p.x)/1.285-17.;
     float yy=p.y/1.175-107.;float zz=p.z/1.335-16.;
     float v=.9396926*yy-.3420201*zz-4.-.08*u;
     float dist=abs(v-1.5+.048*u*u);
     float opening=(1.-blink)*14.;
     if(dist>opening){color=(dist<opening+1.55?0xff231922u:0xff4b9deeu);}
   }
   // Paint the aperture and the pink tongue on the existing muzzle points.
   // The chirp's two formant peaks are followed by a brief soft tail.
   if(part==1u && abs(p.x)<14. && p.z>52.){
     float elapsed=(t>6.?t-8.75:t-.10);
     float vowels=smoothstep(.097,.321,elapsed)*(1.-smoothstep(.492,.654,elapsed));
     float openingTail=.25*smoothstep(.53,.69,elapsed)*(1.-smoothstep(.737,.864,elapsed));
     float open=vowels*(.926+.074*cos(44.88*(elapsed-.48)))+openingTail;
     if(open>.015){
       float u=abs(p.x)/1.285;
       float v=.9396926*(p.y/1.175-107.)-.3420201*(p.z/1.335-16.);
       float top=-14.6+.123*(u-4.6)*(u-4.6);
       float mouthWidth=5.9+2.3*open;
       float depth=10.2*open*sqrt(max(0.,1.-pow(u/mouthWidth,2.)));
       float delta=top-v;
       if(u<mouthWidth && delta>-.4 && delta<depth){
         color=0xff2e1b46u;
         if(delta>depth*.47+.077*u*u && delta<depth-.96 && u<5.7){
           color=(u<.72?0xff6466e5u:0xff8681ffu);
         }
       }
     }
   }
   p=nod(p,pitch,yaw)+breathe;
 }else if(part==5u){
   float extensionT=smoothstep(.87,1.,groom)*smoothstep(.1,.89,lick);
   if(extensionT<.01){return vec4(0);}
   vec3 root=nod(vec3(1,125,72),pitch,yaw)+breathe;
   vec3 goal=paw+vec3(-6,11,11);
   float f=.01*p.z;
   vec3 bend=vec3(0,1.5,9)*4.*f*(1.-f);
   p=root+extensionT*(f*(goal-root)+bend)+vec3(p.x,p.y*.32,p.y)*sqrt(extensionT);
 }else if(part==2u){
   float w=smoothstep(12.,105.,p.y)*smoothstep(43.,87.,-p.x);
   p+=vec3(9.*sin(t*1.8849556),3.*cos(t*1.8849556),13.*sin(t*2.513274))*w;
 }else if(part==3u){
   vec3 shoulder=vec3(20.56,70,46.87)+breathe*.65;
   vec3 bend=mix(vec3(20.56,41.5,54.96),vec3(30,30,46),groom);
   vec3 elbow=mix(bend,vec3(41,34,48)+vec3(-19,0,5)*bat,track);
   vec3 wrist=paw+vec3(-.64,1.25,-1.02)+vec3(0,2,-7)*(track+groom);
   float f=clamp((70.-p.y)/57.,0.,1.);
   vec3 a=mix(shoulder,elbow,f);vec3 b=mix(elbow,wrist,f);
   vec3 orig=vec3(20.56,70.-57.*f,46.87+16.19*f);
   p=mix(a,b,f)+alignJoint(p-orig,normalize(b-a));
 }else if(part==4u){
   vec3 u=p-rest;
   p=paw+vec3(u.x,turn(u.yz,roll));
 }else{
   float drift=smoothstep(8.,112.,p.y);
   p+=breathe*drift+vec3(.011*beat*p.x,0,.014*beat*p.z)*drift;
 }
 return vec4(p*vec3(1,1,-1)*.00185+vec3(-.362,-.010,-.061),radius*.00185*1.04);
}
void main(){
 uint part=data.y>>24u,c=data.z;
 vec3 p=vec3(int(data.x<<16u)>>16,int(data.x)>>16,int(data.y<<16u)>>16)*.05;
 vec4 g=pose(p,float((data.y>>16u)&255u)*.02,part,c);
 world=g.xyz;
 if(g.w<=0.){gl_Position=vec4(2,2,2,1);gl_PointSize=1.;return;}
 if(casting){
   gl_Position=project(world);
   gl_PointSize=max(1.,g.w*1.88*1024.);
   return;
 }
 uint id=uint(gl_VertexID);
 float h=hash(id+15u),b=hash(id+1399u),a=hash(id+863u);
 vec3 col=vec3(c&255u,(c>>8u)&255u,(c>>16u)&255u)*((.93+.155*b)/255.);
 if(part==7u){
   col=mix(mix(vec3(.55,.51,.46),vec3(.875,.84,.77),b),vec3(.61,.59,.58),.38*a);
   vec2 local=abs(world.xz-vec2(.045,.024));
   float gap=.032-length(max(local-vec2(.218,.143),vec2(0.)));
   col*=.78+.22*sqrt(clamp(gap*40.,0.,1.));
 }
 tint=vec4(col*(h<.06?.72:1.),h);
 shape=vec3(.96+.10*b,.91+.15*a,(a-.5)*.21);
 gl_Position=project(world-front*g.w*.33);
 gl_PointSize=max(1.4,1.19*g.w*focal*timing.w/gl_Position.w);
}`
const pointFragment=lit+`
flat in vec4 tint;
flat in vec3 world;
flat in vec3 shape;
void main(){
 vec2 a=(gl_PointCoord-vec2(.5))*vec2(2.18,-2.18);
 a.y/=shape.y;a.x=(a.x-a.y*shape.z)/shape.x;
 float rr=dot(a,a);
 if(rr>1.||max(abs(a.x*.76+a.y*.65),abs(a.y*.81-a.x*.57))>.88+.12*tint.a)discard;
 float z=sqrt(max(0.,1.-rr));
 vec3 n=a.x*side+a.y*up-z*front;
 float visibility=shadow(world,.00155);
 vec3 soft=vec3(.42,.397,.36)*clamp(.11+.89*dot(n,key),0.,1.);
 vec3 direct=vec3(.42,.373,.284)*max(0.,dot(n,sun))*visibility;
 vec3 indirect=vec3(.737,.729,.724)*(.9+.10*visibility);
 float glint=.058*pow(max(0.,dot(n,normalize(key-front))),21.);
 vec3 radiance=tint.rgb*(indirect+soft+direct)*(.81+.19*z)+glint;
 vec3 tail=max(vec3(0),radiance-.88);
 frag=vec4(min(radiance,vec3(.88))+tail/(1.+6.3*tail),1.);
}`
const solidVertex=shared+`
layout(location=0) in vec3 pos;
layout(location=1) in vec3 normal;
layout(location=2) in vec3 color;
uniform vec4 transform,rotation;
out vec3 world,norm,pigment;
vec3 rotate(vec3 a){return a+2.*cross(rotation.xyz,cross(rotation.xyz,a)+rotation.w*a);}
void main(){
 world=rotate(pos*transform.w)+transform.xyz;
 norm=rotate(normal);pigment=color;
 gl_Position=project(world);
}`
const solidFragment=lit+`
in vec3 world,norm,pigment;
void main(){
 vec3 N=normalize(norm),V=normalize(eye-world),R=reflect(-V,N),rim=normalize(vec3(.36,.69,.74));
 float vis=shadow(world,.00125);
 float f=pow(1.-clamp(dot(N,V),0.,1.),4.);
 float panels=smoothstep(.65,.98,R.y)*(.25+.75*smoothstep(.41,.95,abs(R.x)*4.));
 float spec=.12*pow(max(0.,dot(N,normalize(sun+V))),88.)*vis+.18*pow(max(0.,dot(N,normalize(rim+V))),110.);
 vec3 light=vec3(.52+.21*N.y)+vec3(.57,.54,.49)*max(0.,dot(N,sun))*vis+.19*max(0.,dot(N,rim));
 float wrap=clamp(.24+.76*dot(N,key),0.,1.);
 vec3 fill=vec3(.685,.602,.52)*wrap+vec3(.091,.062,.031)*(1.-max(N.y,0.));
 float shine=.082*pow(max(0.,dot(N,normalize(key+V))),18.);
 vec3 sheen=vec3(1.,.945,.85)*(shine+spec+.039*panels);
 float ao=mix(.72,1.,smoothstep(-.013,.075,world.y));
 frag=vec4(pigment*sqrt(ao*(light+fill))+sheen+f*.084,1.);
}`
const depthFragment=`#version 300 es
precision highp float;
void main(){}`
const plateVertex=shared+`
out vec2 xy;
void main(){
 xy=vec2(gl_VertexID==1?3.:-1.,gl_VertexID==2?3.:-1.);
 gl_Position=vec4(xy,0,1);
}`
const plateFragment=lit+`
in vec2 xy;
uniform sampler2D room;
void main(){
 float aspect=timing.z/timing.w;
 vec3 d=front+side*xy.x*aspect/focal+up*xy.y/focal;
 vec3 p=eye+d*((-.011-eye.y)/min(d.y,-.01));
 vec2 screen=xy*vec2(.5,-.5)+.5;
 vec2 pixels=vec2(textureSize(room,0));
 float ratio=pixels.x/pixels.y;
 bool tall=ratio<1.;
 float horizon=tall?.26:.385;
 float span=min(.93,aspect*.684/(ratio*.385));
 float pan=clamp(front.x*.105,-.5*(1.-span),.5*(1.-span));
 vec2 uv=vec2(.5+(screen.x-.5)*span+pan,.695+(screen.y-.385)*ratio*span/aspect);
 vec2 scale=.957*min(vec2(1),vec2(aspect/ratio,ratio/aspect));
 vec2 mobileUV=vec2(.5,0)+(screen-vec2(.5,0))*scale+vec2(.046*front.x,.006);
 vec3 plate=texture(room,tall?mobileUV:uv).rgb;
 float reach=clamp((.55-p.z)*.82,0.,1.);
 float gx=.49+(p.x+.13)*(.33+.40*reach);
 vec3 maple=texture(room,vec2(gx,.702+.27*reach)).rgb;
 vec3 bg=mix(plate,maple,tall?0.:smoothstep(.99,1.35,screen.y/.385));
 float tray=length(max(vec2(0),abs(p.xz-vec2(.045,.024))-vec2(.222,.143)));
 float paw=length((p.xz-vec2(-.372,-.076))*vec2(1,.93));
 float under=length(p.xz-vec2(timing.y,-.293));
 float matte=(1.-.31*exp(-max(0.,tray-.026)*38.))*(1.-.38*exp(-max(0.,paw-.081)*31.))*(1.-.27*exp(-under*under*1450.));
 float shade=shadow(p,.001);
 vec3 s=.5+.5*lightSpace(p)-vec3(0,0,.001);
 if(screen.y>horizon-.08&&all(lessThan(abs(s.xy-.5),vec2(.494)))){
   vec3 off=vec3(.0025,.0017,0);
   shade+=texture(shadowMap,s+off)+texture(shadowMap,s-off);
   off=vec3(-off.y,off.x,0);
   shade=(shade+texture(shadowMap,s+off)+texture(shadowMap,s-off))*.2;
 }
 float light=mix(1.,matte*(.785+.215*shade),smoothstep(horizon-.08,horizon+.04,screen.y));
 frag=vec4(bg*vec3(1.,1.015,1.04)*light,1.);
}`

async function grains(){
 const response=await fetch(new URL('./assets/intro.sgz?v=10',import.meta.url))
 if(!response.ok)throw Error('Opening grains unavailable')
 const data=await response.arrayBuffer(),bytes=new Uint8Array(data)
 if(bytes[0]!==31||bytes[1]!==139)return new Uint32Array(data)
 return new Uint32Array(await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer())
}

export async function fallback(canvas){
 const gl=canvas.getContext('webgl2',{alpha:false,antialias:false})
 if(!gl)throw Error('The opening requires WebGPU or WebGL2')
 const cam=new Camera([-.147,.107,-.055],1,.37,0)
 const reduced=matchMedia('(prefers-reduced-motion: reduce)')
 const cleanup=[],rooms=new Map()
 let dead=false,room
 function destroy(){
   dead=true
   gl.bindVertexArray(null);gl.useProgram(null);gl.bindFramebuffer(gl.FRAMEBUFFER,null)
   for(const drop of cleanup)drop()
   cleanup.length=0
 }
 function own(type,...args){
   const obj=gl['create'+type](...args)
   cleanup.push(()=>gl['delete'+type](obj))
   return obj
 }
 function program(vs,fs){
   const pipeline=own('Program')
   for(const [type,src] of [[gl.VERTEX_SHADER,vs],[gl.FRAGMENT_SHADER,fs]]){
     const shader=own('Shader',type)
     gl.shaderSource(shader,src);gl.compileShader(shader)
     if(!gl.getShaderParameter(shader,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(shader))
     gl.attachShader(pipeline,shader)
   }
   gl.linkProgram(pipeline)
   if(!gl.getProgramParameter(pipeline,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(pipeline))
   const u={pipeline}
   for(const name of ['eye','front','side','up','casting','timing','shadowMap','room','rotation','transform'])
     u[name]=gl.getUniformLocation(pipeline,name)
   return u
 }
 function buffer(target,data){
   gl.bindBuffer(target,own('Buffer'));gl.bufferData(target,data,gl.STATIC_DRAW)
 }
 function texture(){
   const tex=own('Texture')
   gl.bindTexture(gl.TEXTURE_2D,tex)
   gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR)
   gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR)
   gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE)
   gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE)
   return tex
 }
 function background(tall){
   if(!rooms.has(tall)){
     const image=new Image(),entry={}
     image.src=new URL(tall?'./assets/bedroom-tall.png':'./assets/bedroom.png',import.meta.url).href
     entry.loaded=image.decode().then(()=>{
       if(dead)return
       gl.activeTexture(gl.TEXTURE0)
       entry.texture=texture()
       gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,image)
       return entry.texture
     })
     entry.loaded.catch(error=>console.warn(error.message))
     rooms.set(tall,entry)
   }
   return rooms.get(tall)
 }
 try{
   const [cloud,models,initial]=await Promise.all([grains(),loadMeshes(),background(innerWidth<.96*innerHeight).loaded])
   room=initial
   const points=program(pointVertex,pointFragment),mesh=program(solidVertex,solidFragment)
   const pointDepth=program(pointVertex,depthFragment),meshDepth=program(solidVertex,depthFragment)
   const floor=program(plateVertex,plateFragment)
   const sprites=own('VertexArray')
   gl.bindVertexArray(sprites);buffer(gl.ARRAY_BUFFER,cloud)
   gl.enableVertexAttribArray(0);gl.vertexAttribIPointer(0,3,gl.UNSIGNED_INT,12,0)
   const count=cloud.length/3
   let castCount=count
   while(castCount&&cloud[3*castCount-2]>>>24===7)castCount--
   const items=[{mesh:'tray',position:[.045,0,.024],rotation:euler(),scale:1},...scatter(),restingScoop()]
   const shapes={}
   for(const {mesh:name} of items){
     if(shapes[name])continue
     const {vertices,indices}=models[name]
     const vao=own('VertexArray')
     gl.bindVertexArray(vao);buffer(gl.ARRAY_BUFFER,vertices);buffer(gl.ELEMENT_ARRAY_BUFFER,indices)
     for(let i=0;i<3;i++){gl.enableVertexAttribArray(i);gl.vertexAttribPointer(i,3,gl.FLOAT,false,36,i*12)}
     shapes[name]={vao,n:indices.length}
   }
   gl.bindVertexArray(null)
   gl.activeTexture(gl.TEXTURE1)
   const shadow=texture(),frame=own('Framebuffer')
   gl.texStorage2D(gl.TEXTURE_2D,1,gl.DEPTH_COMPONENT24,1024,1024)
   gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_COMPARE_MODE,gl.COMPARE_REF_TO_TEXTURE)
   gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_COMPARE_FUNC,gl.LEQUAL)
   gl.bindFramebuffer(gl.FRAMEBUFFER,frame)
   gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.DEPTH_ATTACHMENT,gl.TEXTURE_2D,shadow,0)
   gl.drawBuffers([gl.NONE]);gl.readBuffer(gl.NONE)
   if(gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE)throw Error('WebGL2 shadow map unavailable')
   gl.bindFramebuffer(gl.FRAMEBUFFER,null)
   function draw(time,w,h){
     if(dead||!w||!h)return
     const tall=w<.96*h,dpr=Math.min(devicePixelRatio||1,tall?1.45:1.8,2100/Math.max(w,h))
     const width=Math.max(1,Math.round(w*dpr)),height=Math.max(1,Math.round(h*dpr))
     if(canvas.width!==width||canvas.height!==height){canvas.width=width;canvas.height=height}
     const t=time%10,phase=reduced.matches?0:time
     const dx=t<6.38?1.001-.31*(t-2.23):-.2855+.67*(t-6.38)-.046*(t-6.38)**2
     cam.az=-.065+.078*Math.sin(Math.PI*.1*phase+.33)
     cam.el=.356+.010*Math.sin(Math.PI*.1*phase-.17)
     cam.dist=1.14*Math.max(1,1.56/(w/h))
     cam.look[1]=.107+Math.min(.073,Math.max(0,1-w/h)*.13)
     cam.update(w,h)
     room=background(tall).texture||room
     function use(u,cast){
       gl.useProgram(u.pipeline)
       gl.uniform3fv(u.eye,cam.eye);gl.uniform3fv(u.front,cam.front)
       gl.uniform3fv(u.side,cam.side);gl.uniform3fv(u.up,cam.up)
       gl.uniform4f(u.timing,t,dx,width,height);gl.uniform1i(u.casting,cast)
       gl.uniform1i(u.shadowMap,1);gl.uniform1i(u.room,0)
     }
     for(let cast=1;cast>=0;cast--){
       gl.bindFramebuffer(gl.FRAMEBUFFER,cast?frame:null)
       gl.viewport(0,0,cast?1024:width,cast?1024:height)
       gl.clear(gl.DEPTH_BUFFER_BIT)
       gl.activeTexture(gl.TEXTURE1);gl.bindTexture(gl.TEXTURE_2D,cast?null:shadow)
       if(!cast){
         gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,room)
         gl.disable(gl.DEPTH_TEST);gl.bindVertexArray(null)
         use(floor,0);gl.drawArrays(gl.TRIANGLES,0,3)
       }
       gl.enable(gl.DEPTH_TEST)
       const m=cast?meshDepth:mesh
       use(m,cast)
       for(const {mesh:name,position,scale,rotation} of items){
         gl.uniform4f(m.transform,...position,scale);gl.uniform4fv(m.rotation,rotation)
         gl.bindVertexArray(shapes[name].vao);gl.drawElements(gl.TRIANGLES,shapes[name].n,gl.UNSIGNED_INT,0)
       }
       use(cast?pointDepth:points,cast)
       gl.bindVertexArray(sprites);gl.drawArrays(gl.POINTS,0,cast?castCount:count)
     }
   }
   return {draw,destroy}
 }catch(error){destroy();throw error}
}
