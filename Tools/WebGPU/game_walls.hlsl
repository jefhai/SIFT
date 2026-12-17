// Game boundaries in metres. The same functions are compiled for D3D11 and WebGPU.
// frameData[0..3] = current scoop, [4..7] = previous scoop, [8] = vessel and shake.
Wall barContact(Wall w,float3 q,float3 extent){
    float3 d=q-clamp(q,-extent,extent);
    float l=length(d);
    float3 zero=float3(0.0,0.0,0.0);
    if(l>0.0000001){return nearer(w,l,d/l,zero,3.0);}
    float3 a=extent-abs(q);
    if(a.x<=a.y && a.x<=a.z){return nearer(w,-a.x,float3(signNZ(q.x),0.0,0.0),zero,3.0);}
    if(a.y<=a.z){return nearer(w,-a.y,float3(0.0,signNZ(q.y),0.0),zero,3.0);}
    return nearer(w,-a.z,float3(0.0,0.0,signNZ(q.z)),zero,3.0);
}
Wall railContact(Wall w,float3 q){
    float k=0.28125;
    float x=q.x-signNZ(q.x)*0.0545;
    float z=clamp(q.z,-0.064,0.064);
    float y=clamp(q.y,-0.003,0.024-k*z);
    if(q.y>y){
        z=clamp((q.z-k*(q.y-0.024))/(1.0+k*k),-0.064,0.064);
        y=0.024-k*z;
    }
    float3 d=float3(x-clamp(x,-0.0015,0.0015),q.y-y,q.z-z);
    float l=length(d);
    float3 zero=float3(0.0,0.0,0.0);
    if(l>0.0000001){return nearer(w,l,d/l,zero,3.0);}
    float t=(0.024-k*q.z-q.y)/sqrt(1.0+k*k);
    float best=min(min(t,q.y+0.003),min(0.0015-abs(x),0.064-abs(q.z)));
    float3 n=float3(signNZ(x),0.0,0.0);
    if(best==t){n=normalize(float3(0.0,1.0,k));}
    else if(best==q.y+0.003){n=float3(0.0,-1.0,0.0);}
    else if(best==0.064-abs(q.z)){n=float3(0.0,0.0,signNZ(q.z));}
    return nearer(w,-best,n,zero,3.0);
}
Wall walls(float3 p,float phase){
    float3 zero=float3(0.0,0.0,0.0);
    Wall w;
    w.d=p.y;
    w.n=float3(0.0,1.0,0.0);
    w.v=zero;
    w.key=1.0;
    if(frameData[8].x>0.5){
        float rho=max(0.0000001,length(p.xz));
        float3 radial=float3(p.x,0.0,p.z)/rho;
        if(p.y>0.282){
            float3 lip=(rho-0.023)*radial+float3(0.0,p.y-0.282,0.0);
            float gap=length(lip);
            return nearer(w,gap,lip/max(gap,0.0000001),zero,2.0);
        }
        float t=clamp((p.y-0.18)/0.058,0.0,1.0);
        float slope=(-0.051*6.0/0.058)*t*(1.0-t);
        float radius=0.074-0.051*t*t*(3.0-2.0*t);
        float inv=1.0/sqrt(1.0+slope*slope);
        return nearer(w,(radius-rho)*inv,(float3(0.0,slope,0.0)-radial)*inv,zero,2.0);
    }
    float2 edge=p.xz-clamp(p.xz,float2(-0.218,-0.143),float2(0.218,0.143));
    float l=length(edge);
    if(l>0.0){w=nearer(w,0.032-l,-float3(edge.x,0.0,edge.y)/l,zero,2.0);}
    float3 delta=p-frameData[0].xyz;
    if(dot(delta,delta)>0.013225){return w;}
    float3 q=float3(dot(delta,frameData[1].xyz),dot(delta,frameData[2].xyz),dot(delta,frameData[3].xyz));
    if(abs(q.x)>0.063 || abs(q.y-0.019)>0.031 || abs(q.z)>0.075){return w;}
    Wall b=w;
    b.d=1.0;
    b=railContact(b,q);
    b=barContact(b,q-float3(0.0,0.0195,-0.0655),float3(0.056,0.0225,0.0015));
    b=barContact(b,q-float3(0.0,-0.0015,0.0585),float3(0.053,0.0015,0.0055));
    b=barContact(b,q-float3(0.0,-0.0015,-0.058),float3(0.053,0.0015,0.006));
    b=barContact(b,q-float3(0.0,-0.0015,0.0),float3(0.053,0.0015,0.0025));
    float spacing=0.109/(frameData[0].w+1.0);
    float slat=clamp(round((q.x+0.0545)/spacing),1.0,frameData[0].w)*spacing-0.0545;
    b=barContact(b,q-float3(slat,-0.0015,0.0),float3(0.0015,0.0015,0.064));
    float3 n=frameData[1].xyz*b.n.x+frameData[2].xyz*b.n.y+frameData[3].xyz*b.n.z;
    float3 prev=frameData[4].xyz+frameData[5].xyz*q.x+frameData[6].xyz*q.y+frameData[7].xyz*q.z;
    return nearer(w,b.d,n,(p-prev)*1200.0,3.0);
}
