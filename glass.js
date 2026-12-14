// Revolved glass with rounded lip, base and shoulder. The last vertex attribute
// identifies the clear shell, dispenser, or anodized retaining rings.
export function makeGlass(){
 const vertices=[],indices=[],n=112
 function lathe(stations,part){
  const start=vertices.length/9
  for(let k=0;k<stations.length;k++){
   const [r,y]=stations[k],a=stations[Math.max(k-1,0)],b=stations[Math.min(k+1,stations.length-1)]
   const dy=b[1]-a[1],dr=b[0]-a[0],length=Math.hypot(dy,dr)
   for(let j=0;j<n;j++){
    const x=Math.cos(j*Math.PI*2/n),z=Math.sin(j*Math.PI*2/n)
    vertices.push(x*r/1000,y/1000,z*r/1000,x*dy/length,-dr/length,z*dy/length,part,0,0)
    if(!k)continue
    const i=start+k*n+j,q=start+k*n+(j+1)%n
    indices.push(i-n,i,q,q,q-n,i-n)
   }
  }
 }
 const body=[[0,-6],[52,-6],[66,-8],[72,-8],[75,-6],[77,-2],[77,3],[77,11],[77,176]]
 for(let k=0;k<=30;k++){
  const t=k/30
  body.push([77-51*t*t*(3-2*t),180+58*t])
 }
 lathe([...body,[26,266],[27,267],[29,269],[29,276],[27,278],[25,279],[23,278],[23,268]],0)
 // BottleProject and the native floor contacts use y=0 with a 74 mm
 // bore. Keep the glass thickness and the rounded foot below this plane.
 // Separate the disk from the bevel so its normal stays vertical to the rim.
 lathe([[72,-4],[74,-1],[74,0]],0)
 lathe([[74,0],[0,0]],0)
 lathe([[23,278],[24,281],[23,288],[15,293],[12,300],[12,308],[17,311],[21,312]],1)
 lathe(Array.from({length:48},(_,k)=>{
   const a=-1.24+2.809*k/47
   return [54*Math.cos(a),360+54*Math.sin(a)]
 }),1)
 for(const [y,r,h] of [[277,30,4],[285,26,3],[306,19,3]]){
   lathe([[r-6,y-h],[r-1,y-h],[r,y-h+1],[r,y+h-1],[r-1,y+h],[r-6,y+h]],2)
 }
 return {vertices:new Float32Array(vertices),indices:new Uint32Array(indices)}
}
