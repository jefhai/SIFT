// Straight section of the DiscRoom feed auger, in metres. Local X follows
// the shaft, Y is the zero-angle radial and Z is across the conveyor.
const tau=Math.PI*2
const pitch=.106, length=.53, half=.00115, lip=.03192, root=.0057
const inner=.03302, outer=.03810, inlet=.010, sides=128
const steel=[185/255,190/255,188/255], dark=[76/255,84/255,87/255]
function mesh(){
 const points=[],faces=[]
 return {
  vertex(x,y,z,nx,ny,nz,color){
   const id=points.length/9
   points.push(x,y,z,nx,ny,nz,...color)
   return id
  },
  fan(c,a,b){faces.push(c,a,b)},
  quad(a,b,c,d){faces.push(a,b,c,c,d,a)},
  finish(){return {vertices:new Float32Array(points),indices:new Uint32Array(faces)}}
 }
}

function screw(){
 const m=mesh()
 // Six independent vertices per axial sample preserve the sharp outer
 // edge and the two different helicoid normals at root and tip.
 const steps=Math.ceil(length*96/pitch)
 for(let j=0;j<=steps;j++){
  const x=half+(length-2*half)*j/steps
  const a=tau*x/pitch,c=Math.cos(a),s=Math.sin(a)
  const face=(r,sense,axial,tangent)=>m.vertex(x+half*sense,r*c,r*s,
   axial*sense,s*tangent*sense,-c*tangent*sense,steel)
  const i=face(root,1,.32,.947)
  face(lip,1,.875,.484)
  face(root,-1,.32,.947)
  face(lip,-1,.875,.484)
  m.vertex(x+half,lip*c,lip*s,0,c,s,steel)
  m.vertex(x-half,lip*c,lip*s,0,c,s,steel)
  if(j){
   for(const k of [i,i+2,i+4])m.quad(k-6,k-5,k+1,k)
  }
 }
 for(const end of [0,1]){
  const x=end?length-half:half,a=tau*x/pitch,c=Math.cos(a),s=Math.sin(a),sign=end?1:-1
  const edge=(r,h)=>m.vertex(x+h,r*c,r*s,0,-s*sign,c*sign,steel)
  m.quad(edge(root,half),edge(lip,half),edge(lip,-half),edge(root,-half))
 }
 const left=m.vertex(0,0,0,-1,0,0,dark),right=m.vertex(length,0,0,1,0,0,dark)
 for(let j=0;j<=sides;j++){
  const a=tau*j/sides,c=Math.cos(a),s=Math.sin(a)
  const i=m.vertex(0,.006*c,.006*s,0,c,s,dark)
  m.vertex(length,.006*c,.006*s,0,c,s,dark)
  m.vertex(0,.006*c,.006*s,-1,0,0,dark)
  m.vertex(length,.006*c,.006*s,1,0,0,dark)
  if(j){
   m.quad(i-4,i-3,i+1,i)
   m.fan(left,i-2,i+2)
   m.fan(right,i+3,i-1)
  }
 }
 return m.finish()
}

function casing(){
 const m=mesh()
 // Keep separate bore and exterior surfaces. Only the two narrow annular
 // end faces connect them. The last vertex attribute stores part and UV.
 function strip(part,x0,r0,x1,r1,nx,nr){
  for(let j=0;j<=sides;j++){
   const u=j/sides,c=Math.cos(tau*u),s=Math.sin(tau*u)
   const vertex=(x,r)=>m.vertex(x,r*c,r*s,nx,nr*c,nr*s,[part,u,(x-inlet)/(length-inlet)])
   const i=vertex(x0,r0)
   vertex(x1,r1)
   if(j)m.quad(i-2,i-1,i+1,i)
  }
 }
 strip(0,inlet,outer,length,outer,0,1)
 strip(1,inlet,inner,length,inner,0,-1)
 strip(2,inlet,inner,inlet,outer,-1,0)
 strip(2,length,outer,length,inner,1,0)
 return m.finish()
}

function basin(){
 // Use AugerRig.Basin's rolled section, moulded handles and lagoon resin.
 const m=mesh(),n=20,ring=4*(n+1)
 const body=[31/255,151/255,155/255],rim=[78/255,196/255,188/255]
 const floor=m.vertex(0,0,0,0,1,0,body),bottom=m.vertex(0,-.006,0,0,-1,0,body)
 let start=2
 function loop(radius,y,nr,ny,color,join=true,cap){
  for(let j=0;j<ring;j++){
   const k=Math.floor(j/(n+1)),angle=(k+(j%(n+1))/n)*Math.PI*.5
   const c=Math.cos(angle),s=Math.sin(angle)
   const x=k===0||k===3 ? .15 : -.15,z=k<2 ? .095 : -.095
   const i=m.vertex(x+radius*c,y,z+radius*s,nr*c,ny,nr*s,color)
   const next=start+(j+1)%ring
   if(cap!==undefined)m.fan(cap,i,next)
   if(join)m.quad(i-ring,next-ring,next,i)
  }
  start+=ring
 }
 loop(.030,0,0,1,body,false,floor)
 loop(.030,0,-1,0,body,false)
 loop(.030,.116,-1,0,body)
 loop(.030,.116,-1,0,rim,false)
 loop(.0306,.1174,-.707,.707,rim)
 loop(.032,.118,0,1,rim)
 loop(.039,.118,0,1,rim)
 loop(.0418,.1168,.707,.707,rim)
 loop(.043,.114,1,0,rim)
 loop(.043,.108,1,0,rim)
 loop(.0424,.1066,.707,-.707,rim)
 loop(.041,.106,0,-1,rim)
 loop(.039,.108,-1,0,rim)
 loop(.039,.111,-1,0,rim)
 loop(.0365,.1135,0,-1,rim)
 loop(.034,.111,1,0,rim)
 loop(.034,.111,1,0,body,false)
 loop(.034,.004,1,0,body)
 loop(.0332,.0002,.924,-.383,body)
 loop(.0311,-.0031,.707,-.707,body)
 loop(.0278,-.0052,.383,-.924,body)
 loop(.024,-.006,0,-1,body,true,bottom)
 handles(m,rim)
 return m.finish()
}

function handles(m,rim){
 // Two quarter bends joined by a straight grip. The 14 × 10 mm ellipse
 // needs the inverse radii for its normal, especially at the highlights.
 const sections=24
 for(const side of [-1,1]){
  let last
  for(const end of [-1,1])for(let i=0;i<=16;i++){
   const a=(i/16+(end<0?-1:0))*tau/4
   const nx=side*Math.cos(a),nz=side*Math.sin(a)
   const x=side*.1915+.027*nx,z=side*end*.039+.027*nz
   let first
   for(let j=0;j<sections;j++){
    const t=tau*j/sections,c=Math.cos(t),s=Math.sin(t),scale=1/Math.hypot(5*c,7*s)
    const v=m.vertex(x+.007*c*nx,.112+.005*s,z+.007*c*nz,5*c*nx*scale,7*s*scale,5*c*nz*scale,rim)
    if(!j)first=v
    const next=(j+1)%sections
    if(last!==undefined)m.quad(last+j,last+next,first+next,v)
   }
   last=first
  }
 }
}

// The raised rubber sheet occupies the same rounded footprint as the
// contact surface. Both the bottom and the top have a moulded edge.
function landingMat(){
 const m=mesh(),arcs=12,ring=4*(arcs+1)
 const graphite=[.14,.19,.213]
 const top=m.vertex(.47,-.002,0,0,1,0,graphite)
 const bottom=m.vertex(.47,-.006,0,0,-1,0,graphite)
 function loop(radius,y,horizontal,vertical,cap){
  for(let j=0;j<ring;j++){
   const quadrant=Math.floor(j/(arcs+1))
   const a=(quadrant+j%(arcs+1)/arcs)*tau/4
   const c=Math.cos(a),s=Math.sin(a)
   const x=.47+(quadrant===0||quadrant===3 ? .187:-.187)
   const z=quadrant<2 ? .167:-.167
   const i=m.vertex(x+radius*c,y,z+radius*s,c*horizontal,vertical,s*horizontal,graphite)
   const next=j===ring-1?i-j:i+1
   if(cap!==undefined)m.fan(cap,i,next)
   if(cap!==top)m.quad(i-ring,next-ring,next,i)
  }
 }
 loop(.0215,-.002,0,1,top)
 loop(.02256,-.00244,.707,.707)
 loop(.023,-.0035,1,0)
 loop(.023,-.005,1,0)
 loop(.0227,-.0057,.707,-.707)
 loop(.022,-.006,0,-1,bottom)
 return m.finish()
}

export function makeAugerRig(){
 return {basin:basin(),flight:screw(),casing:casing(),rubberMat:landingMat()}
}
