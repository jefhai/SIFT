// Original EXAMM controller. Seven size-class bins and the delayed
// forecast stay on the GPU. Only the single Decide invocation writes net.
struct Control {
    bins:array<atomic<u32>,7>,
    every:u32,
    lastPose:vec4f,
    net:Examm916,
    grams:f32,
    future:f32,
}
@group(0) @binding(8) var<storage,read_write> assist:Control;

@compute @workgroup_size(256)
fn Observe(@builtin(global_invocation_id) gid:vec3u){
    let id=gid.x;
    if(id>=c.count){return;}
    let a=pos[id];
    let t=localSpace(a.xyz-c.center.xyz);
    if(a.w>0. && abs(t.x)<=.053 && abs(t.z)<=.064 && t.y>=0. && t.y<=.042){
        let mm=a.w*2000.;
        let k=u32(mm>1.19)+u32(mm>1.41)+u32(mm>1.68)+u32(mm>2.)+u32(mm>2.36)+u32(mm>2.8);
        atomicAdd(&assist.bins[k],1u);
    }
}

@compute @workgroup_size(1)
fn Decide(){
    let bins=array<f32,8>(1.,1.19,1.41,1.68,2.,2.36,2.8,3.35);
    var held=0.;
    for(var i=0u;i<7u;i++){
        let r=sqrt(bins[i]*bins[i+1u])*.0005;
        held+=f32(atomicExchange(&assist.bins[i],0u))*r*r*r*4.188790204786*1600000.;
    }
    let pose=vec4f(c.up.w,c.center.y,c.center.z,atan2(-c.front.y,c.up.y));
    if(assist.lastPose.x!=pose.x){
        assist.net=Examm916();
        assist.lastPose=pose;
    }
    let speed=60.*(pose.yzw-assist.lastPose.yzw);
    let raw=forecast(array<f32,8>(pose.x,pose.y,pose.z,pose.w,speed.x,speed.y,speed.z,held));
    let future=clamp(raw,0.,800.);
    let change=abs(future-held);
    var cadence=0u;
    if(change>35.){cadence=2u;}
    else if(change>8.){cadence=4u;}
    else if(change>1.){cadence=8u;}
    if(held<.05 && pose.y>.100 && speed.x>=0.){cadence=0u;}
    assist.every=cadence;
    assist.lastPose=pose;
    assist.grams=held;
    assist.future=future;
}
fn refining()->bool {
    let period=assist.every;
    return period!=0u && (c.tick+1u)%max(1u,period)==0u;
}
@compute @workgroup_size(256)
fn Nearby(@builtin(global_invocation_id) gid:vec3u){
    let id=gid.x;
    if(id>=c.count || !refining()){return;}
    let a=pos[id];
    previous[id]=a;
    if(a.w<=0. || any(abs(localSpace(a.xyz-c.center.xyz)-vec3f(0,.017,0))>vec3f(.070,.046,.081))){return;}
    insertGrain(id,a.xyz);
}
@compute @workgroup_size(128)
fn Refine(@builtin(global_invocation_id) gid:vec3u){
    let id=gid.x;
    if(id>=c.count || !refining()){return;}
    let a=previous[id];
    if(a.w<=0. || motion[id].w>=Rest){return;}
    var p=a.xyz;
    let localPos=localSpace(p-c.center.xyz);
    if(any(abs(localPos-vec3f(0,.017,0))>vec3f(.065,.041,.076))){return;}
    let extent=vec3f(a.w+.001533);
    let lo=cell(p-extent);
    let hi=cell(p+extent);
    let mass=a.w*a.w*a.w;
    var delta=vec3f();
    var contacts=0.;
    for(var y=lo.y;y<=hi.y;y++){
        for(var z=lo.z;z<=hi.z;z++){
            let start=indexOf(vec3i(lo.x,y,z));
            for(var x=lo.x;x<=hi.x;x++){
                var next=atomicLoad(&grid[start+u32(x-lo.x)]);
                while(next!=0u){
                    let j=next-1u;
                    next=links[j];
                    let b=previous[j];
                    let d=p-b.xyz;
                    let l2=dot(d,d);
                    let radii=a.w+b.w;
                    if(j==id || l2>=radii*radii){continue;}
                    let other=b.w*b.w*b.w;
                    let weight=select(other/(mass+other),1.,motion[j].w>=Rest);
                    let correction=select(d*(radii*inverseSqrt(max(1e-16,l2))-1.),
                        select(radii,-radii,id<j)*c.right.xyz,l2<1e-16);
                    delta+=weight*correction;
                    contacts+=1.;
                }
            }
        }
    }
    if(contacts==0.){return;}
    p+=limitLength(delta*min(.72,1.90/contacts),.00030);
    let basket=scoop(p,vec3f(),a.w,vec3f(),false,false);
    let confined=tray(basket.p,vec3f(),a.w);
    pos[id]=vec4f(confined.p,a.w);
}
