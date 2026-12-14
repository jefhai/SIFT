// Shared external boundary for the archived D3D11 solvers.
// The first two UAVs are the solver's live state, not its display copy.
cbuffer Input : register(b0){
    float4 center,right;
    uint count;
    float motionScale, speedLimit;
    uint motionFlag;
}
RWStructuredBuffer<float4> grains:register(u0);
RWStructuredBuffer<float4> flow:register(u1);
RWStructuredBuffer<uint> activity:register(u2);
RWStructuredBuffer<float4> display:register(u3);
static const uint body=0;
static const float dtBall=1.f/480.f;
static const float quantum=10000000.f;

// Same rounded tray and table integration as EXAMM-13, on a separate
// 16-word buffer, advancing once per input tick for these older scenes.
float3 read3(uint i){return asfloat(uint3(activity[i],activity[i+1],activity[i+2]));}
void write3(uint i,float3 v){activity[i]=asuint(v.x);activity[i+1]=asuint(v.y);activity[i+2]=asuint(v.z);}
float4 readBall(){return float4(read3(body),asfloat(activity[body+3]));}

// Rounded tray cross section. Query each vertical band in (signed rim
// distance, height), then lift its normal back into the actual corner arc.
void band(inout float3 p,inout float3 v,float r,float2 low,float2 high){
    float2 delta=p.xz-clamp(p.xz,-float2(.218,.143),float2(.218,.143));
    float L=length(delta);
    if(L<1.e-7)return;
    float2 q=float2(L-.032,p.y);
    float2 off=q-clamp(q,low,high);
    float d=length(off);
    if(d>=r || d<1.e-7)return;
    float3 n=float3(delta.x/L*off.x,off.y,delta.y/L*off.x)/d;
    p+=n*(r-d);
    float vn=dot(v,n);
    if(vn<0.f)v-=1.24f*vn*n;
}

[numthreads(1,1,1)]
void Begin(uint id:SV_DispatchThreadID){
    float4 a=readBall();
    float3 v=read3(body+4);
    if(center.w>0.f){a=center;v=right.xyz;}
    activity[body+10]=0;
    activity[body+11]=0;
    activity[body+12]=0;
    if(a.w<=0.f)return;
    float3 prev=a.xyz;
    float r=a.w;
    float3 p=prev+dtBall*(v-float3(0,.5*dtBall*9.80665,0));
    v.y-=9.80665*dtBall;
    band(p,v,r,float2(0,0),float2(.004,.111));
    band(p,v,r,float2(.001,.106),float2(.015,.116));
    float2 arc=p.xz-clamp(p.xz,-float2(.218,.143),float2(.218,.143));
    float floorY=length(arc)<.032?0.f:-.011f;
    if(p.y<floorY+r){
        p.y=floorY+r;
        v.y=max(v.y,-.18f*v.y);
        v.xz*=.987f;
    }
    // Out-of-view misses retire. An in-tray sphere remains until relaunched.
    if(length(p.xz)>1.4f || p.y>1.5f)r=0.f;
    write3(body,p);activity[body+3]=asuint(r);
    write3(body+4,v);
    write3(body+7,(p-prev)*1000);
}


[numthreads(256,1,1)]
void Couple(uint id:SV_DispatchThreadID){
    if(id>=count)return;
    float4 a=readBall();
    if(a.w<=0)return;
    float4 g=grains[id];
    float3 d=g.xyz-a.xyz;
    float reach=a.w+g.w;
    float sq=dot(d,d);
    if(sq>=reach*reach)return;

    float len=sqrt(max(sq,1.e-20));
    float3 normal=sq>1.e-18?d/len:float3(0,1,0);
    float3 original=flow[id].xyz/motionScale;
    float3 relative=original-read3(body+4);
    float approach=max(0.f,-dot(relative,normal));
    float3 tangent=relative-normal*dot(relative,normal);
    float3 dv=1.08f*approach*normal-tangent*min(1.f,.32f*approach/max(length(tangent),1.e-6f));

    // Frictional rigid contact. Keep a touched grain on the tray side of
    // the floor and rounded walls when the sphere presses against them.
    float3 q=a.xyz+reach*normal;
    float3 v=original+dv;
    if(q.y<g.w){
        // Project onto the circle where both clearance surfaces meet.
        // Clamping only Y puts grains back inside a low sphere.
        q.y=g.w;
        float dy=q.y-a.y;
        float ring=sqrt(max(reach*reach-dy*dy,0.f));
        float radial=length(d.xz);
        float2 direction=radial>1.e-9f ? d.xz/radial : float2(1,0);
        q.xz=a.xz+ring*direction;
        v.y=max(v.y,0.f);
    }
    float2 rim=q.xz-clamp(q.xz,-float2(.218,.143),float2(.218,.143));
    float l=length(rim);
    if(l>.032-g.w){
        float2 n=rim/l;
        q.xz-=n*(l-(.032-g.w));
        v.xz-=n*max(0.f,dot(v.xz,n));
    }
    // Seed the next active sample in the solver's native units. A contact
    // wakes a sleeping grain. No neural histories or neighbour IDs are reset.
    v*=min(1.f,speedLimit/max(length(v),1.e-6f));
    grains[id]=float4(q,g.w);
    flow[id]=float4(v*motionScale,float(motionFlag));

    // Estimate reaction from the approach impulse and unresolved compression.
    // Clamp the latter to control undersampling in the 120 Hz variants.
    float3 reaction=dv+normal*min(1.f,.25f*(reach-len)/dtBall);
    float ratio=g.w/a.w;
    float massRatio=(1600.f/850.f)*ratio*ratio*ratio;
    int3 delta=int3(round(-reaction*massRatio*quantum));
    InterlockedAdd(activity[10],asuint(delta.x));
    InterlockedAdd(activity[11],asuint(delta.y));
    InterlockedAdd(activity[12],asuint(delta.z));
}
[numthreads(1,1,1)]
void Finish(uint id:SV_DispatchThreadID){
    int3 raw=asint(uint3(activity[10],activity[11],activity[12]));
    write3(4,read3(4)+float3(raw)/quantum);
    display[0]=readBall();
}
