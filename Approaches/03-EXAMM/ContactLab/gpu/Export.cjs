// Convert the two frozen graphs to shader model 5. One shared network,
// one independent set of recurrent values per persistent contact ID.
const fs=require('node:fs'), path=require('node:path');
const read=name=>fs.readFileSync(path.join(__dirname,name),'utf8');
const home=process.argv[2]||__dirname;
function check(ok){if(!ok)throw Error('Unsupported graph or weight layout');}
function num(x){check(Number.isFinite(x));return '('+x.toExponential(11)+')';}
const fields='ra rb mred compression vn vt kn kt zn zt mu'.split(' ');
function kernel(name,words,body){
  const src=read('Shared.hlsl').replace('/*NETWORK*/',body.join('\n    '));
  fs.writeFileSync(path.join(home,name+'.hlsl'), '// per pair state in floats\n#define WORDS '+words+'\n'+src);
  console.log(name,words*4,'bytes per pair');
}
function evolved(artifact,folder){
 const {nodes,links,skips}=JSON.parse(read('../'+folder+'/graph.json'));
 const code=[], commits=[], hist=new Map(), emit=line=>code.push(line);
 let words=0;
 const mem=i=>'history['+i+'*count+slot]';
 const intrinsic=new Map();
 for(const n of nodes.filter(n=>n.kind!==0))intrinsic.set(n.id,mem(words++));
 for(const e of skips){
    check(e.active&&e.lag>0&&e.lag<64);
    hist.set(e.src,Math.max(hist.get(e.src)||0,e.lag));
 }
 // One ring of previous outputs per source, shared across all its delayed edges.
 for(const [id,size] of hist){
    const src=nodes.find(n=>n.id===id);
    const idx=fields.indexOf(src.name);
    // Radii, mass and material properties stay fixed over this contact.
    // A delayed constant can be recomputed and gated by the contact age.
    const constant=src.layer===0 && [0,1,2,6,7,8,9,10].includes(idx);
    const cached=size===1 && intrinsic.has(id);
    if(constant||cached){
       for(const e of skips.filter(e=>e.src===id)){
          const v=constant?'tanh(x['+idx+']+'+num(src.w[0])+')':intrinsic.get(id);
          emit('float old'+e.id+'=frameNo>='+e.lag+' ? '+v+' : 0;');
       }
       continue;
    }
    for(const e of skips.filter(e=>e.src===id)){
       emit('float old'+e.id+'=frameNo>='+e.lag+' ? history[('+words+'+(frameNo+'+(size-e.lag)+')%'+size+')*count+slot] : 0;');
    }
    commits.push('history[('+words+'+frameNo%'+size+')*count+slot]=n'+id+';');
    words+=size;
 }
 for(const n of [...nodes].sort((a,b)=>a.depth-b.depth)){
    const i=n.id, t='n'+i, x='a'+i, h='h'+i, k=n.kind;
    const [a,b,c,d,e,f,g,u,v]=n.w.map(num);
    if(!n.active)continue;
    if(n.layer===0){
       const index=fields.indexOf(n.name); check(index>=0&&k===0);
       emit('float '+t+'=tanh(x['+index+']+'+a+');');continue;
    }
    const sums=[...links.filter(q=>q.dst===i).map(q=>'n'+q.src+'*'+num(q.w)),...skips.filter(q=>q.dst===i).map(q=>'old'+q.id+'*'+num(q.w))];
    emit('float '+x+'=0.0+'+(sums.join('+')||'0.0')+';');
    if(k===0){emit('float '+t+'=tanh('+x+'+'+a+');');continue;}
    const ref=intrinsic.get(i);emit('float '+h+'=frameNo>0?'+ref+':0;');
    emit('float '+t+'; {');let expr;
    if(k===3){
       emit('float z=sig('+x+'*'+d+'+'+h+'*'+e+'+'+f+');');
       expr='z*'+h+'+(1-z)*tanh('+x+'*'+a+'+'+h+'*'+b+'+'+c+')';
    }else if(k===4){
       emit('float z=sig('+c+'+'+h+'*'+b+'+'+x+'*'+a+');');
       expr='(1-z)*'+h+'+z*tanh('+f+'+'+x+'*'+d+'+'+e+'*z*'+h+')';
    }else if(k===5){
       emit('float z=sig('+c+'+'+h+'*'+b+'+'+x+'*'+a+');');
       emit('float r=sig('+f+'+'+x+'*'+d+'+'+h+'*'+e+');');
       expr=h+'*z+(1-z)*tanh('+v+'+'+x+'*'+g+'+'+u+'*r*'+h+')';
    }else if(k===6){
       emit('float z=sig('+x+'+'+e+'), q='+h+'*'+d+';');
       expr='tanh(tanh(q*'+x+'*('+a+'+2)+q*('+b+'+1)+'+x+'*('+c+'+1)+'+f+')*(1-z)+z*'+h+')';
    }else throw Error('Unknown cell '+k);
    emit(t+'='+expr+'; }'); commits.push(ref+'='+t+';');
 }
 const output=name=>'n'+nodes.find(n=>n.layer===2&&n.name===name).id;
 code.push(...commits,'float2 force=float2('+output('fn')+','+output('ft')+');');
 kernel(artifact,words,code);
}
function gru(){
 const weights=read('../gru/weights.txt').trim().split(/\s+/).map(Number);
 const code=[],H=12,C=24;
 check(weights.length===3*H*C+2*(H+1));
 for(let i=0;i<H;i++)code.push('float h'+i+'=frameNo>0?history['+i+'*count+slot]:0;');
 function affine(g,i){
   const terms=[],base=(g*H+i)*C;
   for(let k=0;k<C;k++)terms.push(num(weights[base+k])+(k===23?'':k<11?'*x['+k+']':g===2?'*rh'+(k-11):'*h'+(k-11)));
   return terms.join('+');
 }
 for(let i=0;i<H;i++){
   code.push('float z'+i+'=sig('+affine(0,i)+');');
   code.push('float rh'+i+'=h'+i+'*sig('+affine(1,i)+');');
 }
 for(let i=0;i<H;i++){
   code.push('float y'+i+'=lerp(h'+i+',tanh('+affine(2,i)+'),z'+i+');');
   code.push('history['+i+'*count+slot]=y'+i+';');
 }
 for(let j=0;j<2;j++){
   let start=3*H*C+j*(H+1), sum=num(weights[start+H]);
   for(let i=0;i<H;i++)sum+='+y'+i+'*'+num(weights[start+i]);
   code.push('float out'+j+'='+sum+';');
 }
 code.push('float2 force=float2(out0,out1);');
 kernel('Manual',H,code);
}
kernel('Law',1,[
 'float mr=x[2]*1.3e-5, kn=x[6]*300, kt=x[7]*300;',
 'float cn=.5*x[8]*sqrt(kn*mr), ct=.5*x[9]*sqrt(kt*mr);',
 'float fn=x[3]>0?max(0.0,kn*x[3]*2e-5+cn*x[4]):0;',
 'float xi=(frameNo==0?0:history[slot])+x[5]*2e-6;',
 'float ft=clamp(-kt*xi-ct*x[5],-x[10]*fn,x[10]*fn);',
 'history[slot]=fn>0?-(ft+ct*x[5])/kt:0;',
 'float2 force=float2(fn,ft)/.032;'
]);
gru(); evolved('Evolved','evolution'); evolved('Short','short');
