// 03-EXAMM. Generated from grain.wgsl with the compression term.
@compute @workgroup_size(256)
fn Predict(@builtin(global_invocation_id) gid:vec3u) {
    let id=gid.x;
    if(id>=c.count){return;}
    var p=pos[id];
    if(p.w<=0.){return;}
    var v=motion[id];
    if(needsWake(id,p.xyz)){v.w=0.;}
    if(v.w<Rest){
        v.y-=gravity*c.center.w;
        p=vec4f(p.xyz+v.xyz*c.center.w,p.w);
    }
    previous[id]=p;
    travel[id]=v;
    insertGrain(id,p.xyz);
}

@compute @workgroup_size(128)
fn Solve(@builtin(global_invocation_id) gid:vec3u) {
    let id=gid.x;
    if(id>=c.count || pos[id].w<=0.){return;}
    let s=travel[id];
    if(s.w>=Rest){return;}
    let a=previous[id];
    var p=a.xyz;
    let r=a.w;
    var dp=vec3f();
    var dv=vec3f();
    var v=s.xyz;
    let extent=vec3f(r+.001533);
    let lo=cell(p-extent);
    let hi=cell(p+extent);
    let m=r*r*r;
    var contacts=0.;
    var support=0.;
    var stability=0.;
    for(var y=lo.y;y<=hi.y;y++){
        for(var z=lo.z;z<=hi.z;z++){
            let start=indexOf(vec3i(lo.x,y,z));
            for(var x=lo.x;x<=hi.x;x++){
                var next=atomicLoad(&grid[start+u32(x-lo.x)]);
                while(next!=0u){
                    let j=next-1u;
                    next=links[j];
                    if(j==id){continue;}
                    let b=previous[j];
                    let delta=p-b.xyz;
                    let rr=r+b.w;
                    let d2=dot(delta,delta);
                    if(d2>=rr*rr){
                        if(d2<(rr+.00023)*(rr+.00023) && delta.y<-.0004 &&
                           dot(v,delta)>.000045 && travel[j].w>=Rest){atomicOr(&wake[j],1u);}
                        continue;
                    }
                    let d=sqrt(max(d2,1.e-16));
                    let n=select(vec3f(0,select(-1.,1.,id>j),0),delta/d,d2>1e-16);
                    let depth=rr-d;
                    let other=travel[j];
                    if(n.y>.18 && other.y>-.085 && dot(other.xyz,other.xyz)<.018){
                        support+=n.y;
                        stability=max(stability,n.y);
                    }
                    let mb=b.w*b.w*b.w;
                    var w=mb/(m+mb);
                    if(other.w>=Rest){
                        if(depth>.000155 || (n.y<-.35 && dot(v,n)>.039) ||
                           (dot(v,v)>.0225 && depth>.000060)){atomicOr(&wake[j],1u);}
                        w=1.;
                    }
                    let rel=v-other.xyz;
                    let vn=dot(rel,n);
                    let tangent=rel-vn*n;
                    let approach=max(0.,-vn);
                    let load=approach+min(.085,depth*(.18/c.center.w));
                    dp+=w*n*depth;
                    let hard=min(.65,max(0.,depth-.09*rr)*(2.2/c.center.w));
                    dv+=w*(n*(load+hard+.055*approach)-limitLength(tangent,.56*load));
                    contacts+=1.;
                }
            }
        }
    }
    let relax=min(.80,2.45/max(1.,contacts));
    p+=limitLength(dp*relax,.00065);
    v+=dv*relax;
    if((support>.86 || stability>.785) && s.y<0.){
        v.y=max(0.,v.y);
        let down=min(pos[id].y-p.y,-s.y*c.center.w);
        p.y+=clamp(down,0.,gravity*c.center.w*c.center.w);
        v.x*=.77;
        v.z*=.77;
    }
    let basket=scoop(p,v,r,pos[id].xyz,false,true);
    let bed=tray(basket.p,basket.v,r);
    p=bed.p;
    v=bed.v*select(.9997,.968,contacts>0.);
    v=limitLength(v,select(1.24,.71,contacts>0.));
    let still=select(0.,s.w+1.,p.y<.068 && dot(v,v)<.0011 && (support>.45 || p.y<=r));
    if(still>=Rest){v=vec3f();}
    pos[id]=vec4f(p,r);
    motion[id]=vec4f(v,still);
}
