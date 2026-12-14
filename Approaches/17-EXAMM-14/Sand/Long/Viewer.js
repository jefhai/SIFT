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
let visible=false,request=0,serial=0;
const inFlight=new Set();
function load(g){
    if(selected!==g||!clips['D'+d+'-ref']){
        selected=g;
        for(const key of Object.keys(clips))if(!['D'+d+'-ref','D'+d+'-'+g].includes(key))delete clips[key];
        get('comparison').hidden=true;
        get('clipInfo').textContent='Loading the saved '+d+'D replay.';
    }
    select.value=String(g);
    get('predLabel').textContent='EXAMM–14 · Gen '+g;
    get('rotate').hidden=d===2;
    for(const key of ['D'+d+'-ref','D'+d+'-'+g]){
        if(clips[key]||inFlight.has(key))continue;
        inFlight.add(key);
        script('Previews/'+key+'.js',()=>{
            inFlight.delete(key);
            if(!clips[key]&&(key==='D'+d+'-ref'||key==='D'+d+'-'+selected))
                get('clipInfo').textContent='Preview not available yet. Retrying automatically.';
        });
    }
    render();
}
function options(){
    if(!index)return;
    const items=index[d];
    select.innerHTML=items.map(g=>'<option value="'+g+'">Generation '+g+'</option>').join('');
    select.disabled=!items.length;
    if(!items.length){
        selected=-1;get('comparison').hidden=true;
        get('clipInfo').textContent='Waiting for the first '+d+'D preview.';return;
    }
    if(follow||!items.includes(selected))load(items.at(-1));else load(selected);
}
window.siftClip=({key,packed,count})=>{
    if(key!=='D'+d+'-ref'&&key!=='D'+d+'-'+selected)return;
    const str=atob(packed);
    if(str.length!==count*61*4)return;
    const a=new Uint8Array(str.length);
    for(let i=0;i<str.length;i++)a[i]=str.charCodeAt(i);
    clips[key]={data:new Uint32Array(a.buffer),n:count};
    render();
};
const num=get('number'),imageDim=get('imageDim'),auto=get('autoImage'),sheet=get('sheet'),note=get('imageNotice');
let imageGen=-1,max=-1,imageKey='',timer;
function image(g){
    const id=++request;
    imageGen=Number.isInteger(g)?Math.max(0,Math.min(max,g)):max;
    num.disabled=max<0;num.max=String(max);num.value=String(Math.max(0,imageGen));
    get('prevImage').disabled=imageGen<=0;get('nextImage').disabled=imageGen>=max;
    get('imageCount').textContent=max>=0?'Latest available · Gen '+max.toLocaleString():'';
    if(max<0){
        clearTimeout(timer);sheet.hidden=true;imageKey='';
        note.textContent='Waiting for the first saved comparison.';return;
    }
    const key='Images/D'+imageDim.value+'/'+Math.floor(imageGen/1000)+'/'+imageGen+'.png';
    if(key===imageKey&&!sheet.hidden)return;
    note.textContent='Loading generation '+imageGen.toLocaleString()+'…';
    sheet.hidden=true;
    clearTimeout(timer);
    timer=setTimeout(()=>{
        const img=get('contactSheet');
        img.onload=()=>{
            if(request!==id)return;
            imageKey=key;sheet.hidden=false;note.textContent='';
        };
        img.onerror=()=>{
            if(request!==id)return;
            imageKey='';note.textContent='This comparison is not available yet. Retrying automatically.';
        };
        img.alt=imageDim.value+'D-Sand, generation '+imageGen+', MPM reference above EXAMM predictions at three matching times';
        img.src=key;
    },100);
}
function manual(g){auto.checked=false;image(g)}
num.onfocus=()=>{auto.checked=false};
num.oninput=()=>{auto.checked=false};
num.onchange=()=>manual(num.valueAsNumber);
num.onkeydown=e=>{
    if(e.key==='Enter'){manual(num.valueAsNumber);num.blur()}
    if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();manual(imageGen+(e.key==='ArrowLeft'?-1:1))}
};
get('prevImage').onclick=()=>manual(imageGen-1);
get('nextImage').onclick=()=>manual(imageGen+1);
auto.onchange=()=>{if(auto.checked)image(max)};
imageDim.onchange=()=>{max=index?.images?.[imageDim.value]??-1;image(auto.checked||imageGen<0?max:imageGen)};
window.siftIndex=state=>{
    for(const n of [2,3])state[n]=Array.isArray(state[n])?state[n].filter(g=>Number.isInteger(g)&&g>=0):[];
    const dirty=!index||index[d].join()!==state[d].join();
    index=state;
    const latest=index.images?.[imageDim.value]??-1;
    const fresh=max!==latest;
    max=latest;
    if(fresh||(!imageKey&&max>=0)){
        if(document.activeElement!==num)image(auto.checked||imageGen<0?max:imageGen);
    }
    if(dirty)options();
    else if(selected>=0&&(!clips['D'+d+'-ref']||!clips['D'+d+'-'+selected]))load(selected);
};
function poll(){
    script('Clips.js?v='+(++serial%256),()=>setTimeout(poll,document.hidden?30000:7500));
}
select.onchange=()=>{follow=false;get('follow').checked=false;load(+select.value)};
dim.onchange=()=>{d=+dim.value;frame=0;selected=-1;options()};
get('follow').onchange=()=>{follow=get('follow').checked;options()};
function setPlay(b){play=b;get('play').textContent=b?'Pause':'Play';playback()}
get('play').onclick=()=>setPlay(!play);
get('rotate').onclick=()=>{angle+=Math.PI/6;render()};
scrub.oninput=()=>{setPlay(false);frame=+scrub.value;render()};
get('start').onclick=()=>{frame=0;render()};
let interval=null;
function playback(){
    const on=visible&&play&&!document.hidden;
    if(on&&!interval)interval=setInterval(()=>{frame=(frame+1)%61;render()},85);
    else if(!on&&interval){clearInterval(interval);interval=null}
}
const observer=new IntersectionObserver(([entry])=>{visible=entry.isIntersecting;playback()});
observer.observe(get('viewer'));
document.addEventListener('visibilitychange',playback);
setPlay(!matchMedia('(prefers-reduced-motion: reduce)').matches);poll();
})();
