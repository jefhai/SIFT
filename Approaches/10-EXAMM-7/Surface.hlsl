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

// Project only the incoming velocity component on solid boundaries. The
// network outputs speeds, not multipliers on a spring or a dashpot.
void applyWallVelocity(inout float3 v,inout float3 omega,float3 n,float3 tangent,
                       float r,float closing,float slip,float3 learnedWall){
    float push=clamp(learnedWall.x,max(0.,closing),2.*max(0.,closing));
    float drag=min(learnedWall.y,min(slip/(1.+spinScale()),learnedWall.z*push));
    float3 shear=-tangent*(drag/max(1.e-10,slip));
    v+=push*n+shear;
    omega-=spinScale()*cross(n,shear)/r;
}
void surfaceStep(uint id,uint source,inout float3 p,inout float3 v,float r,float3 was,float dt,bool fresh){
    uint row=EX6_SURFACE(count,id);
    uint4 prev=fresh?uint4(0,0,0,0):cache[row];
    cache[row].xy=0u;
    if(any(abs(p-center.xyz)>float3(.105,.110,.105)))return;
    float3 freeP=p,discarded=0;
    // Reuse the exact finite-rail and aperture projection. The conventional
    // helper's velocity is unused and its static friction path is disabled.
    applyScoop(p,discarded,r,was,false);
    float3 delta=p-freeP;
    float d2=dot(delta,delta);
    if(d2<1.e-14)return;
    float3 n=normalize(delta);
    float3 q=localSpace(freeP-center.xyz);
    float clearance;
    uint key=surfaceIdentity(q,r,clearance);
    uint spinRow=EX5_SPIN(count,source)+id;
    float3 omega=asfloat(cache[spinRow].xyz);
    float3 rel=v-solidMotion(q,dt);
    float closing=-dot(n,rel);
    float3 tangent=rel+closing*n-r*cross(omega,n);
    float slip=length(tangent);
    float gap=dot(solidMotion(q,dt)*dt-(freeP-was),n)-sqrt(d2);
    float angular=sqrt(.5*(dot(right.xyz-lastRight.xyz,right.xyz-lastRight.xyz)+
        dot(up.xyz-lastUp.xyz,up.xyz-lastUp.xyz)+dot(front.xyz-lastFront.xyz,front.xyz-lastFront.xyz)))/dt;
    bool reuse=prev.x==key;
    float2 memory=reuse?unpack2(prev.y):float2(0,0);
    float3 response=wallResponse(dt,r,gap,n.y,closing,slip,angular,clearance,
        float(prev.z),asfloat(prev.w),.38,reuse,memory);
    cache[row].xy=uint2(key,half2bits(memory));
    // Static cone for already resting, non-rolling contacts. Use the fitted
    // coefficient. Do not turn positional penetration into kinetic energy.
    float3 move=p-was;
    float3 planar=move-n*dot(n,move);
    if(last.w==0 && closing>0 && closing<.04 && gap<.000001 && gap>=-.1*r &&
       slip<=closing*response.z && length(planar)<=response.z*sqrt(d2) &&
       length(omega)*r<.0005){
        p-=planar;
        v=0;
        return;
    }
    applyWallVelocity(v,omega,n,tangent,r,closing,slip,response);
    cache[spinRow].xyz=asuint(omega);
}

uint2 fixedWall(float3 n,float depth,float dt,float r,float material,
                float degree,float pressure,uint2 previous,inout float3 v,inout float3 omega){
    float closing=-dot(n,v);
    float3 tangent=v+closing*n-r*cross(omega,n);
    float slip=length(tangent);
    float2 memory=unpack2(previous.y);
    float3 response=wallResponse(dt,r,closing*dt-depth,n.y,closing,slip,0.,.020,
        degree,pressure,material,previous.x!=0,memory);
    applyWallVelocity(v,omega,n,tangent,r,closing,slip,response);
    return uint2(1u,half2bits(memory));
}
