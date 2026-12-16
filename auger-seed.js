// Mirrored by AugerSeed.cs. All geometric tests use integer micrometres.
// Using the largest populated diameter avoids intersections for any shuffle.
// The rolled right foot rests on the room floor. Rotate around the Z axis.
export const tubTilt=-Math.PI/18,tubLift=.0308
const c=Math.cos(tubTilt),s=Math.sin(tubTilt)
export const tubPoint=(x,y,z)=>[c*x-s*y,tubLift+s*x+c*y,z]
const radii=[800,1000,1200,1400,1600]
function random(seed){
 return ()=>{
  seed^=seed<<13;seed^=seed>>>17;seed^=seed<<5
  return seed>>>0
 }
}

export function augerSeed(count,weights){
 if(!Number.isInteger(count)||count<1||count>300000||weights.length!==5)throw RangeError('Invalid auger charge')
 const w=Array.from(weights,Math.fround)
 const total=w.reduce((a,b)=>a+b,0)
 if(!(total>0)||w.some(n=>!Number.isFinite(n)||n<0))throw RangeError('Choose at least one grain size')
 const sizes=new Uint16Array(count),rng=random(0x52494654)
 let start=0,sum=0,r=0
 for(let i=0;i<5;i++){
  sum+=w[i]
  const end=Math.round(count*sum/total)
  if(end>start)r=radii[i]
  sizes.fill(radii[i],start,end)
  start=end
 }
 for(let i=count-1;i>0;i--){
  const j=rng()%(i+1),tmp=sizes[i]
  sizes[i]=sizes[j];sizes[j]=tmp
 }
 // ABAB close packing, with a 4 µm allowance for rounding the lattice.
 const dx=2*r+4,dz=Math.ceil(dx*Math.sqrt(.75)),dy=Math.ceil(dx*Math.sqrt(2/3))
 const wallX=180000-r,wallZ=125000-r,corner=(30000-r)**2
 const blade=(31920+r)**2*25,tube=(38100+r)**2*25
 const bins=new Int32Array(2048),points=new Float32Array(count*4)
 // Linear-time selection of the lowest slots under a rough conical surface.
 // Equal-rank slots are taken in lattice order. The second pass replays jitter.
 function visit(limit,atLimit){
  const jitter=random(0x1138a9bf)
  let n=0
  for(let layer=0,y=r;y<=116000-r;y+=dy,layer++){
   if(limit>=0&&y>limit*250+250)break
   for(let row=0,z=-wallZ+(layer&1)*Math.floor(dz/3);z<=wallZ;z+=dz,row++){
    const zz=z*z,edgeZ=Math.max(0,Math.abs(z)-95000)
    for(let x=-wallX+((row+layer)&1)*(dx/2);x<=wallX;x+=dx){
     const edgeX=Math.max(0,Math.abs(x)-150000)
     if(edgeX*edgeX+edgeZ*edgeZ>corner)continue
     const along=4*(x+55000)+3*(y-25500)
     if(along>=-5*r){
      const side=3*(x+55000)-4*(y-25500)
      if(side*side+25*zz<=(along>=5*(10000-r)?tube:blade))continue
     }
     const h=y+.85*Math.sqrt((x+65000)**2+zz)+(jitter()&2047)
     const rank=Math.floor(h/250)
     if(limit<0){bins[rank]++;continue}
     if(rank>limit||(rank===limit&&atLimit--<=0))continue
     points[4*n]=(c*x-s*y)/1e6;points[4*n+1]=tubLift+(s*x+c*y)/1e6;points[4*n+2]=z/1e6;points[4*n+3]=sizes[n]/1e6
     if(++n===count)return
    }
   }
  }
 }
 visit(-1,0)
 let left=count
 for(let i=0;i<bins.length;i++){
  if(bins[i]>=left){visit(i,left);return points}
  left-=bins[i]
 }
 throw RangeError('Auger basin capacity exceeded')
}
