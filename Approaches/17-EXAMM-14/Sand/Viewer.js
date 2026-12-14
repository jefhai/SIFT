// Offline, dependency-free player. No interaction with the solver.
(()=>{
const get=id=>document.getElementById(id), select=get('generation'), dim=get('dimension'), scrub=get('scrub');
let index,clips={},d=2,selected=-1,frame=0,play=true,angle=.53,lastTick=0,follow=true;
function script(file,done){
    const t=document.createElement('script');
    t.src=file;t.onload=t.onerror=()=>{t.remove();if(done)done()};document.head.appendChild(t);
}
function draw(id,clip,ref){
    const canvas=get(id), ctx=canvas.getContext('2d',{alpha:false,willReadFrequently:true});
    let W=canvas.width,H=canvas.height;
    ctx.fillStyle='#102b31';ctx.fillRect(0,0,W,H);
    const c=Math.cos(angle),s=Math.sin(angle);
    function project(x,y,z){
        if(d===2)return [W/2+(x-.5)*390,18+(1-y)*390];
        const a=x-.5,b=z-.5;
        return [W/2+(a*c-b*s)*298,H/2+(.5-y)*262+(.42*(a*s+b*c))*262];
    }
    function line(a,b,col){
        ctx.strokeStyle=col;ctx.beginPath();ctx.moveTo(...a);ctx.lineTo(...b);ctx.stroke();
    }
    for(let y=0;y<=1;y++)for(let x=0;x<=1;x++)for(let z=0;z<d-1;z++){
        let p=project(x,y,z),color=y?'#345158':'#537477';
        if(!x)line(p,project(1,y,z),color);
        if(!y)line(p,project(x,1,z),color);
        if(d===3&&!z)line(p,project(x,y,1),color);
    }
    let points=clip.data, n=clip.n,base=frame*n;
    const colors=['#36b6bc','#53cec4','#91dabc','#d0e6af','#efd491','#f6b373','#ef8d56'];
    const xyz=[];
    for(let i=0;i<n;i++){
        const v=points[base+i],x=(v&1023)/1023,y=((v>>>10)&1023)/1023,z=(v>>>20)/1023;
        const p=project(x,y,z);
        xyz.push([p[0],p[1],x*s+z*c,colors[Math.floor(((ref.data[i]>>>10)&1023)*7/1024)]]);
    }
    if(d===3)xyz.sort((a,b)=>a[2]-b[2]);
    for(let i=0;i<n;i++){let p=xyz[i];ctx.fillStyle=p[3];ctx.beginPath();ctx.arc(p[0],p[1],d===2?1.94:2.6,0,Math.PI*2);ctx.fill()}
}
function render(){
    const ref=clips['D'+d+'-ref'],cand=clips['D'+d+'-'+selected];
    if(!ref||!cand||ref.n!==cand.n)return;
    draw('reference',ref,ref);draw('predicted',cand,ref);
    get('comparison').hidden=false;
    get('clipInfo').textContent=(index.kind==='replay'?'Replayed checkpoint':'Recorded validation output')+' · Scene 1 · '+(d===2?'All '+ref.n.toLocaleString()+' points':ref.n.toLocaleString()+' of 11,614 points')+' · Colour follows initial height.';
    scrub.value=frame;get('frame').textContent='Frame '+frame*5+' / 300 · '+(frame*12.5).toFixed(1)+' ms';
}
function load(g){
    selected=g;select.value=String(g);
    get('predLabel').textContent='EXAMM–14 · Gen '+g;
    get('rotate').hidden=d===2;
    for(const key of ['D'+d+'-ref','D'+d+'-'+g]){
        if(!clips[key])script('Previews/'+key+'.js');
    }
    render();
}
window.siftClip=({key,packed,count})=>{
    const str=atob(packed),a=new Uint8Array(str.length);
    for(let i=0;i<str.length;i++)a[i]=str.charCodeAt(i);
    clips[key]={data:new Uint32Array(a.buffer),n:count};
    render();
};
function options(){
    if(!index)return;
    const items=index[d];
    select.innerHTML=items.map(g=>'<option value="'+g+'">Generation '+g+'</option>').join('');
    select.disabled=!items.length;
    if(!items.length){
        get('comparison').hidden=true;get('clipInfo').textContent='Waiting for the first '+d+'D preview.';return
    }
    if(follow||!items.includes(selected))load(items.at(-1));else select.value=String(selected);
}
window.siftIndex=state=>{
    const dirty=!index||index[d].length!==state[d].length;
    index=state;if(dirty)options();
};
function poll(){
    if(index&&index[2].length===21&&index[3].length===21)return;
    script('Clips.js?t='+Date.now(),()=>setTimeout(poll,5000));
}
select.onchange=()=>{follow=false;get('follow').checked=false;load(+select.value)};
dim.onchange=()=>{d=+dim.value;frame=0;options()};
get('follow').onchange=()=>{follow=get('follow').checked;options()};
function setPlay(b){play=b;get('play').textContent=b?'Pause':'Play'}
get('play').onclick=()=>setPlay(!play);
get('rotate').onclick=()=>{angle+=Math.PI/6;render()};
scrub.oninput=()=>{setPlay(false);frame=+scrub.value;render()};
get('start').onclick=()=>{frame=0;render()};
const inView=new IntersectionObserver(([entry])=>{visible=entry.isIntersecting});
let visible=false;inView.observe(get('viewer'));
function update(t){
    if(visible&&play&&!document.hidden&&t-lastTick>=85){frame=(frame+1)%61;render();lastTick=t}
    requestAnimationFrame(update);
}
setPlay(!matchMedia('(prefers-reduced-motion: reduce)').matches);poll();requestAnimationFrame(update);
})();
