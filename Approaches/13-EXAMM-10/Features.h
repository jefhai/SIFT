// Same observation map for dataset construction (C++) and inference (SM5).
// Distances, relative displacements and the 8 vector channels are in mm.
// Nothing here updates motion. The network chooses all coefficients.
#ifdef __cplusplus
#define REF(T) T&
#else
#define REF(T) inout T
#endif
struct Graph {
    float3 direction, inner, movement, movingDirection;
    float volume, closeCount, activity;
};
void observe(REF(Graph) g,float3 delta,float radii,float3 past){
    float d2=dot(delta,delta);
    if(d2>=(radii+.52f)*(radii+.52f))return;
    float d=sqrt(max(d2,1e-12f));
    float3 dir=delta/d;
    float gap=d-radii, weight=saturate((.52f-gap)*1.5f);
    float motion=min(1.f,length(past));
    float inner=saturate(.25f-gap*4.f);
    g.direction+=dir*weight;
    g.inner+=dir*inner;
    g.volume+=weight;
    g.closeCount+=inner;
    g.movement+=past*weight;
    g.activity+=motion*weight;
    g.movingDirection+=dir*(weight*motion);
}
struct Surface { float distance; float3 normal, travel; };
void nearest(REF(Surface) s,float d,float3 n,float3 travel){
    if(d<s.distance){s.distance=d;s.normal=n;s.travel=travel;}
}
// Signed distance to an oriented box, queried in the box frame.
void measureBox(REF(Surface) s,float3 a,float3 h,float3 travel){
    float3 e=abs(a)-h;
    float3 q=max(e,float3(0,0,0));
    float magnitude=length(q);
    float3 signA=float3(a.x>=0?1:-1,a.y>=0?1:-1,a.z>=0?1:-1);
    float3 n;
    if(magnitude>1.e-8f)n=(q/magnitude)*signA;
    else if(e.y>=max(e.x,e.z))n=float3(0,signA.y,0);
    else if(e.x>=e.z)n=float3(signA.x,0,0);
    else n=float3(0,0,signA.z);
    nearest(s,magnitude+min(0.f,max(e.x,max(e.y,e.z))),n,travel);
}
struct Features { float x[20]; float3 b[8]; };
Features encode(Graph g,Surface wall,float r,float3 u){
    Features f;
    float3 a=g.direction/max(1.f,g.volume),c=g.inner/max(1.f,g.closeCount);
    float3 v=g.movement/max(1.f,g.volume),m=g.movingDirection/max(1.f,g.activity);
    float gap=wall.distance-r;
    float3 n=gap<4.f?wall.normal:float3(0,0,0);
    float3 w=gap<4.f?wall.travel:float3(0,0,0);
    f.b[0]=u;f.b[1]=v;f.b[2]=float3(0,1,0);f.b[3]=a;
    f.b[4]=c;f.b[5]=n;f.b[6]=w;f.b[7]=m;
    f.x[0]=r-1.f; f.x[1]=g.volume*.15f; f.x[2]=g.closeCount*.4f;
    f.x[3]=a.y; f.x[4]=c.y; f.x[5]=length(c);
    f.x[6]=length(u)*.4f; f.x[7]=u.y*.4f;
    f.x[8]=length(v)*.4f; f.x[9]=v.y*.4f;
    f.x[10]=length(v-u)*.4f;f.x[11]=dot(u,a)*.5f;
    f.x[12]=g.activity/max(1.f,g.volume);
    f.x[13]=clamp(gap*.5f,-2.f,2.f);
    f.x[14]=n.y;f.x[15]=dot(n,w)*.5f;f.x[16]=dot(n,u)*.5f;
    f.x[17]=w.y*.5f;f.x[18]=length(w)*.5f;f.x[19]=dot(a,n);
    return f;
}
#undef REF
