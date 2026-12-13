'use strict'
// Usage: node Context.cjs trace-v2.html
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path')
const html=fs.readFileSync(process.argv[2],'utf8')
const tag=html.match(/<figcaption[\s\S]*?<\/figcaption>/)[0]
assert(tag.includes('Figure 1<'))
const years=new Map()
for(const match of html.matchAll(/<li id="bib\.[^"]+" class="ltx_bibitem[\s\S]*?<\/li>/g)){
  const id=match[0].match(/\[(\d+)\]<\/span>/)
  const year=match[0].match(/ltx_bib_year">\s*\((\d{4})/)
  if(id&&year)years.set(+id[1],+year[1])
}
const groups=[...tag.matchAll(/<cite [\s\S]*?<\/cite>/g)].map(g=>[...g[0].matchAll(/>(\d+)<\/a>/g)].map(i=>+i[1]))
const names=['Graph simulators','Industrial flow','Robotic interaction','Contact mechanics','Physics and transfer','Soils and hazards']
assert.equal(groups.length,names.length)
const ids=groups.flat()
assert.equal(new Set(ids).size,ids.length)
for(const id of ids)assert(years.get(id)>=2020 && years.get(id)<=2026,'Missing year for reference '+id)
const yearsList=Array.from({length:7},(_,i)=>2020+i)
const text=(x,y,s,size,weight=400,fill='#123044',anchor='start')=>`<text x="${x}" y="${y}" font-size="${size}" font-weight="${weight}" text-anchor="${anchor}" fill="${fill}">${s}</text>`
let s='<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="540" viewBox="0 0 1080 540" font-family="Arial, sans-serif" role="img" aria-labelledby="title desc"><title id="title">Selected studies by year and topic</title><desc id="desc">Counts by publication year for the references in TRACE v2 Figure 1. SIFT is a separate research project.</desc><rect width="1080" height="540" rx="18" fill="#f7faf9"/>'
s+=text(33,48,'Research behind contact learning',34,700)+text(1048,47,'FIGURE 1',18,700,'#007565','end')
s+=text(33,82,ids.length+' selected papers from TRACE v2, grouped by year in its bibliography',21,400,'#496475')
const x=j=>338+j*109
for(const [j,y] of yearsList.entries())s+=text(x(j),126,y,20,700,'#123044','middle')
for(const [i,name] of [...names,'All selected papers'].entries()){
  const y=163+42*i
  s+=text(34,y+6,name,20,i===6?700:400)
  for(const [j,year] of yearsList.entries()){
    const count=(i===6?ids:groups[i]).filter(id=>years.get(id)===year).length
    const fill=i===6?'#123044':['#eaf1f2','#c9e8e0','#87cdbb','#428d84','#007565'][Math.min(count,4)]
    s+=`<rect x="${x(j)-50}" y="${y-18}" width="100" height="36" rx="5" fill="${fill}"/>`
    s+=text(x(j),y+7,count||'–',20,700,i===6||count>=3?'white':'#123044','middle')
  }
}
s+=text(34,478,'SIFT  /  2026',20,700,'#007565')+text(217,478,'EXAMM - 7 combines a contact graph with neuroevolution.',21,700)
s+=text(34,512,'The counts exclude this project. They describe a selected bibliography and do not measure publication rates.',18,400,'#496475')+'</svg>'
fs.writeFileSync(path.join(__dirname,'Context.svg'),s+'\n')
console.log('Verified',ids.length,'distinct citations in',groups.length,'groups')
