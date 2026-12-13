// The model sees local contact measurements only. Primitive IDs exist
// exclusively to invalidate history on separation or a change of feature.
uint surfaceIdentity(float3 q,float r,out float clearance){
    clearance=.020;
    if(q.z<-.064)return 1u;
    if(abs(q.x)>.053)return q.x<0?2u:3u;
    if(q.z>.053)return 4u;
    if(q.z<-.052)return 5u;
    if(abs(q.z)<.0025)return 6u;
    float i=clamp(round((q.x+.0545)/right.w),1.,up.w);
    float edge=.0015-abs(q.x+.0545-i*right.w);
    if(edge<2.*r)clearance=max(0.,right.w-.003);
    return 7u+uint(i);
}
float3 solidMotion(float3 q,float dt){
    return (center.xyz-last.xyz + q.x*(right.xyz-lastRight.xyz)+
        q.y*(up.xyz-lastUp.xyz)+q.z*(front.xyz-lastFront.xyz))/dt;
}
void surfaceStep(uint id,uint source,inout float3 p,inout float3 v,float r,float3 was,float dt,bool fresh){
    uint row=EX6_SURFACE(count,id);
    uint4 prev=fresh?uint4(0,0,0,0):cache[row];
    // Default to separation. Re-entering the same feature starts fresh.
    cache[row].xy=0u;
    if(any(abs(p-center.xyz)>float3(.105,.110,.105)))return;
    float3 freeP=p,freeV=v;
    // The analytical collision routine constrains position exactly once.
    // Retain its stationary rail stick and release behaviour.
    applyScoop(p,v,r,was,true);
    float3 delta=p-freeP;
    float d2=dot(delta,delta);
    if(d2<1.e-14 || last.w==0)return;
    float invD=rsqrt(d2);
    float3 n=delta*invD;
    float3 q=localSpace(freeP-center.xyz);
    float clearance;
    uint key=surfaceIdentity(q,r,clearance);
    uint spinRow=EX5_SPIN(count,source)+id;
    float3 omega=asfloat(cache[spinRow].xyz);
    float3 rel=freeV-solidMotion(q,dt);
    float approach=-dot(n,rel);
    float3 tangent=rel+approach*n-r*cross(omega,n);
    float slip=length(tangent);
    // Extrapolate signed start gap along the projection normal.
    float gap=approach*dt-d2*invD;
    float angular=sqrt(.5*(dot(right.xyz-lastRight.xyz,right.xyz-lastRight.xyz)+
        dot(up.xyz-lastUp.xyz,up.xyz-lastUp.xyz)+dot(front.xyz-lastFront.xyz,front.xyz-lastFront.xyz)))/dt;
    bool reuse=prev.x==key;
    float2 memory=reuse?unpack2(prev.y):float2(0,0);
    float2 gains=1.;
    [branch]if(!analytic){
        gains=surfaceGains(dt,r,gap,n.y,approach,slip,angular,clearance,
                           float(prev.z),asfloat(prev.w),.38,reuse,memory);
        cache[row].xy=uint2(key,half2bits(memory));
    }
    float depth=max(0.,-gap),mass=6702.0643*r*r*r;
    float push=max(0.,1.035*approach+.10*depth/dt)*gains.x;
    push=min(push,max(0.,approach+sqrt(approach*approach+220.*depth*depth/mass)));
    float3 shear=-tangent*(min(.38*push,slip/3.5*gains.y)/max(slip,1.e-8));
    // Replace the stock impulse. Applying both would double the work.
    v=freeV+n*push+shear;
    cache[spinRow].xyz=asuint(omega-2.5*cross(n,shear)/r);
}
