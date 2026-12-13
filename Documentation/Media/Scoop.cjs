'use strict'
// node Scoop.cjs <directory from -sift-reel> [basket|side]
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
const files=process.argv[2]
const sharp=require('sharp')
sharp.concurrency(3)
sharp.cache(false)
const ink='#123044',accent='#70ebcc'
const models=['Grain','TRACE','EXAMM7'],titles=['Grain · GPU','Compact TRACE','EXAMM - 7']
const colors=['#3967aa','#b85116','#007565']
const csv=file=>fs.readFileSync(path.join(__dirname,'Timing',file+'.csv'),'utf8').trim().split(/\r?\n/).slice(1).map(row=>row.split(','))
const rows=csv('frames'),summary=csv('summary')
assert.equal(rows.length,3*3*184)
assert.equal(summary.length,9)
const avg=x=>x.reduce((a,b)=>a+b,0)/x.length,sorted=x=>[...x].sort((a,b)=>a-b)
const stats=models.map((name,i)=>{
  const runs=[1,2,3].map(rep=>{
    const slot=(i-rep+4)%3+1
    const a=rows.filter(row=>row[0]===name&&+row[1]===rep)
    const s=summary.find(row=>row[0]===name&&+row[1]===rep)
    assert.equal(a.length,184)
    assert.equal(+s[2],slot)
    assert.equal(+s[3],1850398)
    assert.equal(+s[5],184)
    const values=a.map((r,j)=>{
      assert(+r[2]===slot&&+r[3]===j+1&&+r[4]>0&&isFinite(+r[4]))
      return +r[4]
    })
    assert(Math.abs(+s[6]-avg(values))<1e-7 && Math.abs(+s[7]-sorted(values)[174])<1e-7)
    return values
  })
  const means=runs.map(avg),pooled=sorted(runs.flat())
  return {name:titles[i],mean:avg(means),low:Math.min(...means),high:Math.max(...means),
          p95:pooled[Math.ceil(pooled.length*.95)-1],line:runs[0].map((_,j)=>avg(runs.map(r=>r[j])))}
})
const txt=(x,y,t,size,color=ink,bold=false,end=false)=>`<text x="${x}" y="${y}" font-size="${size}" fill="${color}" font-weight="${bold?700:400}" text-anchor="${end?'end':'start'}">${t}</text>`
const svg=(w,h,content)=>`<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" font-family="Arial, sans-serif">${content}</svg>`
function chart(){
  const x=t=>78+964*(t-1)/183
  const max=Math.ceil(Math.max(...stats.flatMap(a=>a.line))/150)*150,y=v=>375-240*v/max
  let a='<title>GPU solver time through one matched scoop stroke</title><rect width="1100" height="630" rx="20" fill="#f7faf9"/>'
  a+=txt(36,51,'Where the solver spends time',34,ink,true)+txt(36,84,'RTX 5070 Ti   /   1,850,398 grains   /   12 slats   /   Mean of three runs per frame',21,'#496475')
  const phases=['Rest','Lower','Sweep','Lift','Drain','Tip','Settle'],bounds=[1,19,43,75,101,125,166,184]
  phases.forEach((p,i)=>{
    if(i%2===0)a+=`<rect x="${x(bounds[i])}" y="135" width="${x(bounds[i+1])-x(bounds[i])}" height="240" fill="#e6eeef"/>`
    a+=`<text x="${(x(bounds[i])+x(bounds[i+1]))/2}" y="125" font-size="17" font-weight="700" text-anchor="middle" fill="#496475">${p}</text>`
  })
  for(let k=0;k<=4;k++){
    let val=max*k/4
    a+=`<path d="M78 ${y(val)}H1042" stroke="#c3d4da"/>`+txt(67,y(val)+6,val.toFixed(val%1?1:0),17,ink,false,true)
  }
  a+=txt(65,119,'ms',17,ink,true,true)
  for(const f of bounds)a+=txt(x(f)-7,402,f,17)
  stats.forEach((s,i)=>{
    const points=s.line.map((v,j)=>x(j+1).toFixed(2)+','+y(v).toFixed(2)).join(' ')
    a+=`<polyline points="${points}" fill="none" stroke="${colors[i]}" stroke-width="3.3" stroke-linejoin="round"/>`
  })
  a+=txt(36,445,'Solver',19,ink,true)+txt(460,445,'Mean',19,ink,true,true)+txt(772,445,'Run means',19,ink,true,true)+txt(1042,445,'95th percentile',19,ink,true,true)
  stats.forEach((s,i)=>{
    const y=477+35*i
    a+=`<path d="M36 ${y-7}H72" stroke="${colors[i]}" stroke-width="6"/>`+txt(88,y,s.name,21,ink,true)
    a+=txt(460,y,s.mean.toFixed(1)+' ms',21,ink,true,true)+txt(772,y,s.low.toFixed(1)+' – '+s.high.toFixed(1)+' ms',21,ink,false,true)+txt(1042,y,s.p95.toFixed(1)+' ms',21,ink,false,true)
  })
  a+=txt(36,596,'Lower is faster. Percentiles pool 552 frames per solver. Camera rendering and encoding are excluded.',19,'#496475')
  fs.writeFileSync(path.join(__dirname,'Stroke.svg'),svg(1100,630,a))
}
const panel=364,ph=315,bar=60,gap=4,width=3*panel+2*gap,height=bar+ph+43
const label=n=>n<=18?'Rest':n<=42?'Lower':n<=74?'Sweep':n<=100?'Lift':n<=124?'Drain':n<=165?'Tip':'Settle'
async function build(view){
  assert(['basket','side'].includes(view))
  const out=path.join(__dirname,view==='basket'?'Scoop.gif':'Sift.gif')
  let title=''
  stats.forEach((s,i)=>{
    const x=i*(panel+gap)
    title+=txt(x+13,37,s.name,23,'#ffffff',true)+txt(x+panel-14,37,s.mean.toFixed(1)+' ms',20,accent,true,true)
  })
  const header=await sharp(Buffer.from(svg(width,bar,title))).png().toBuffer()
  let frames=[]
  for(let j=0;j<62;j++){
    const n=1+3*j
    const images=await Promise.all(models.map(async (model,i)=>{
      const f=path.join(files,view+'-'+model+'-'+String(n).padStart(3,'0')+'.png')
      const buf=await sharp(f).resize(panel,ph).removeAlpha().raw().toBuffer()
      // Warm, grey mineral flecks in the lower half catch empty second views.
      let flecks=0
      for(let p=Math.floor(panel*ph*.55)*3;p<buf.length;p+=3){
        let r=buf[p],g=buf[p+1],b=buf[p+2]
        if(r>65&&r<208&&r>g&&g>b&&r-b<34)flecks++
      }
      if(flecks<2500)throw Error('Missing bed at '+f+' ('+flecks+')')
      return {input:buf,raw:{width:panel,height:ph,channels:3},top:bar,left:i*(panel+gap)}
    }))
    const plate=txt(15,28,label(n),18,'white',true)+txt(width-16,28,(n/60).toFixed(2)+' s',18,'white',true,true)+
      '<rect x="102" y="19" width="898" height="5" rx="2" fill="#456172"/>'+
      '<rect x="102" y="19" width="'+(898*n/184).toFixed(1)+'" height="5" rx="2" fill="'+accent+'"/>'
    const footer={input:Buffer.from(svg(width,43,plate)),left:0,top:height-43}
    const buf=await sharp({create:{width,height,channels:3,background:ink}}).composite([...images,{input:header,left:0,top:0},footer]).removeAlpha().raw().toBuffer()
    assert.equal(buf.length,width*height*3)
    frames.push(buf)
  }
  const raw={width,height:height*frames.length,pageHeight:height,channels:3}
  const joined=Buffer.concat(frames)
  frames=[]
  const delay=Array(62).fill(80)
  delay[61]=480
  await sharp(joined,{raw}).gif({colours:192,effort:5,dither:0,interFrameMaxError:6,keepDuplicateFrames:true,delay,loop:0}).toFile(out)
  const info=await sharp(out,{animated:true}).metadata()
  assert(info.pages===62 && info.pageHeight===height && info.loop===0 && info.delay.length===62)
  console.log('Verified',view,info.pages,'frames',info.width,info.pageHeight,fs.statSync(out).size,'bytes')
}
chart()
;(async()=>{if(files)for(const view of process.argv[3]?[process.argv[3]]:['basket','side'])await build(view)})().catch(e=>{console.error(e);process.exitCode=1})
