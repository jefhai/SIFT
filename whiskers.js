// Three curved filaments per cheek. Model around the neck pivot in intro.wgsl,
// reflecting local Z into world space before applying the animated head pose.
export function makeWhiskers(){
 const vertices=[], indices=[], sides=8, segments=24
 const unit=a=>{const n=Math.hypot(...a);return a.map(v=>v/n)}
 const cross=([x,y,z],[a,b,c])=>[y*c-z*b,z*a-x*c,x*b-y*a]
 for(const sign of [-1,1])for(let row=0;row<3;row++){
  const base=vertices.length/9
  function curve(t){
   const u=11.7+[45,50,42][row]*t
   const v=-8.9-2.65*row+(9-7*row)*t-4*t*t
   const w=41.8-row*.8+11*t-16*t*t
   return [sign*u*1.285,1.175*(107+.9396926*v+.3420201*w)-108,19-1.335*(16-.3420201*v+.9396926*w)]
  }
  for(let k=0;k<=segments;k++){
   const t=k/segments,p=curve(t),next=curve(t+.001)
   const axis=unit(next.map((x,i)=>x-p[i]))
   const y=unit(cross([0,0,1],axis)),z=cross(axis,y)
   const radius=.40*(1-t*t)+.155
   for(let j=0;j<sides;j++){
    const a=2*Math.PI*j/sides
    const n=y.map((v,i)=>v*Math.cos(a)+z[i]*Math.sin(a))
    vertices.push(...p.map((v,i)=>(v+radius*n[i])*.00185),...n,.96,.94,.89)
    if(k===segments)continue
    const b=base+k*sides+j,c=base+k*sides+(j+1)%sides
    indices.push(b,c,b+sides,c,c+sides,b+sides)
   }
  }
 }
 return {vertices:new Float32Array(vertices),indices:new Uint32Array(indices)}
}