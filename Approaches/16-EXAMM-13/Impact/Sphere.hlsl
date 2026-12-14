// u7[0..2097151] is the normal activity map. No grain index can reach
// the last 16 words. Ball state is in metres and m/s, grain motion in mm/tick.
static const uint body=2097152;
static const float dtBall=.0025;
static const float quantum=10000000.f;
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

[numthreads(256,1,1)]
void Begin(uint id:SV_DispatchThreadID){
    activity[id]=0;
    if(id!=0)return;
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

Surface tool(float3 p){
    Surface s=(Surface)0;
    s.distance=1.f;
    float4 a=readBall();
    float3 d=p-a.xyz;
    float reach=a.w+.009;
    if(a.w>0 && dot(d,d)<reach*reach){
        float len=length(d);
        s.distance=len-a.w;
        s.normal=len>1.e-8?d/len:float3(0,1,0);
        s.travel=read3(body+7);
    }
    return s;
}

// Approximate ball load from the pre-proposal and edge surface messages. Express
// the opposite momentum in units of ball velocity before fixed-point summation.
void react(float3 dx,float radius){
    if(!any(dx!=0.f))return;
    float ratio=radius/asfloat(activity[body+3]);
    float massRatio=(1600.f/850.f)*ratio*ratio*ratio;
    int3 dv=int3(round(-dx*massRatio*(.001f/dtBall)*quantum));
    InterlockedAdd(activity[body+10],asuint(dv.x));
    InterlockedAdd(activity[body+11],asuint(dv.y));
    InterlockedAdd(activity[body+12],asuint(dv.z));
}
[numthreads(1,1,1)]
void End(uint id:SV_DispatchThreadID){
    if(activity[body+3]==0)return;
    int3 raw=asint(uint3(activity[body+10],activity[body+11],activity[body+12]));
    float3 v=read3(body+4)+float3(raw)/quantum;
    write3(body+4,v);
}
[numthreads(1,1,1)]
void Display(uint id:SV_DispatchThreadID){
    // Display binds a separate one-float4 output in place of the position bank.
    pos[0]=readBall();
}
