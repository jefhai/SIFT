// Render scored coordinates with SVG labels, a depth-sorted point layer and Sharp.
const fs=require('node:fs'), path=require('node:path'), sharp=require('sharp')
sharp.concurrency(1)
const dir=process.argv[2]
const rows=JSON.parse(fs.readFileSync(path.join(dir,'frames.json'),'utf8'))
const ink='#123044', teal='#007565', amber='#b8541b', muted='#446174'
const tones=['#332075','#2855ad','#0082ae','#009b85','#83a943','#eb9d23','#d34423']
const rgb=tones.map(t=>t.slice(1).match(/../g).map(x=>parseInt(x,16)))
function color(t){
  const x=Math.min(.999999,Math.max(0,t))*6, i=Math.floor(x),f=x-i
  return rgb[i].map((b,j)=>Math.round(b*(1-f)+rgb[i+1][j]*f))
}
const X=139,W=1020,col=145,P=137,S=3
const ca=Math.cos(.45),sa=Math.sin(.45),ce=Math.cos(.38),se=Math.sin(.38)
function project(x,y,z){
  const depth=sa*(x-.5)+ca*(z-.5),u=ca*(x-.5)-sa*(z-.5)
  return [P/2+u*95,P/2+(depth*se-(y-.5)*ce)*95,depth*ce+(y-.5)*se]
}
async function draw(num,group){
  const d=group[0].dim,is3=d===3,span=is3?.6:.8,nrow=is3?2:3
  const card=74+nrow*col,H=109+2*card+48
  let svg=''
  function text(x,y,value,size=18,c=ink,weight=400,anchor='start'){
    svg+='<text x="'+x+'" y="'+y+'" font-family="Arial, sans-serif" font-size="'+size+'" fill="'+c+'" font-weight="'+weight+'" text-anchor="'+anchor+'">'+value+'</text>'
  }
  function rect(x,y,w,h,c,r=0){
    svg+='<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="'+r+'" fill="'+c+'"/>'
  }
  const points=[]
  rect(0,0,W,H,'#ffffff')
  text(20,29,'EXAMM - 7    /    '+d+'D SAND',17,teal,700)
  text(20,70,(num%2?'Highest':'Lowest')+' rollout errors',34,ink,700)
  text(650,28,'Initial height above floor',18,ink,700)
  svg+='<defs><linearGradient id="scale">'+tones.map((t,i)=>'<stop offset="'+(100*i/6)+'%" stop-color="'+t+'"/>').join('')+'</linearGradient></defs>'
  rect(650,41,350,13,'url(#scale)',3)
  for(let i=0;i<5;i++)text(650+87.5*i,76,(span*i/4).toFixed(2),16,muted,400,i===0?'start':i===4?'end':'middle')
  for(const [k,t] of group.entries()){
    const top=93+k*card
    const raw=fs.readFileSync(path.join(dir,t.file))
    const data=new Float32Array(raw.buffer,raw.byteOffset,raw.length/4)
    if(data.length!==t.n*nrow*6*d || !data.every(Number.isFinite))throw Error('Malformed input')
    const colors=Array.from({length:t.n},(_,i)=>color(data[i*d+1]/span))
    rect(16,top,988,36,'#e8f3f1',6)
    text(28,top+25,'Trajectory '+t.id,21,ink,700)
    text(233,top+24,'Rank '+t.rank+' of '+t.total,18,muted)
    text(408,top+24,t.n.toLocaleString('en-US')+' particles',18,muted)
    text(987,top+25,'Mean rollout RMSE   '+t.rmse.toFixed(4),19,ink,700,'end')
    for(let f=0;f<6;f++)text(X+col*f+P/2,top+61,(.15*f).toFixed(2)+' s',17,muted,700,'middle')
    for(let j=0;j<nrow;j++){
      const y=top+70+col*j,isShort=j===1&&!is3
      const label=j===0?'MPM':isShort?'Short':'Long'
      text(20,y+P/2-5,label,21,j===0?ink:isShort?amber:teal,700)
      text(20,y+P/2+20,j===0?'Reference':isShort?'15 × 20':'300 steps',17,muted)
      for(let f=0;f<6;f++){
        const x=X+f*col
        if(is3){
          const to=(a,b,c)=>{const [u,v]=project(a,b,c);return (u+x)+','+(v+y)}
          for(const h of [0,1]){
            const corners=[[0,h,0],[0,h,1],[1,h,1],[1,h,0]]
            svg+='<polygon points="'+corners.map(c=>to(...c)).join(' ')+'" fill="'+(h?'none':'#ebf0f2')+'" stroke="#b3c6cc" stroke-width="1"/>'
            if(h===0)for(const [a,b,c] of corners)svg+='<path d="M'+to(a,b,c)+'L'+to(a,1,c)+'" stroke="#c6d3d6" stroke-width=".85"/>'
          }
        }else{
          rect(x-1,y-1,P+2,P+2,'#bbccd2')
          rect(x,y,P,P,'#f7fafb')
        }
        points.push({data,t,x,y,colors,offset:(j*6+f)*t.n*d})
      }
    }
  }
  text(20,H-20,is3?'Long uses two seed frames. The camera and colour scale stay fixed across all views.':
       'Short restarts every 20 steps. Long runs continuously. Colour follows each particle from the seed.',18,muted)
  const bg=Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="'+W*S+'" height="'+H*S+'" viewBox="0 0 '+W+' '+H+'">'+svg+'</svg>')
  const image=await sharp(bg).removeAlpha().raw().toBuffer()
  function dot(x,y,r,c){
    const cx=Math.round(x*S),cy=Math.round(y*S),R=Math.ceil(r*S)
    for(let dy=-R;dy<=R;dy++)for(let dx=-R;dx<=R;dx++){
      if(dx*dx+dy*dy>(r*S)**2)continue
      const o=3*((cy+dy)*W*S+cx+dx)
      image[o]=c[0];image[o+1]=c[1];image[o+2]=c[2]
    }
  }
  for(const {data,t,x,y,colors,offset} of points){
    const p=[]
    for(let i=0;i<t.n;i++){
      const o=offset+d*i,a=data[o]/span,b=data[o+1]/span
      if(is3)p.push([...project(a,b,data[o+2]/span),i])
      else dot(x+a*P,y+(1-b)*P,.97,colors[i])
    }
    if(is3){
      p.sort((a,b)=>a[2]-b[2])
      for(const [u,v,z,i] of p)dot(x+u,y+v,1.12,colors[i])
    }
  }
  const png=path.join(__dirname,'Figure'+num+'.png')
  await sharp(image,{raw:{width:W*S,height:H*S,channels:3}}).resize(W*2).png().toFile(png)
  await sharp(png).resize(900).png().toFile(path.join(dir,'Preview'+num+'.png'))
  console.log(png,W*2,H*2)
}
;(async()=>{
  for(const [i,n] of [10,11,14,15].entries())await draw(n,rows.slice(i*2,i*2+2))
})().catch(e=>{console.error(e);process.exitCode=1})
