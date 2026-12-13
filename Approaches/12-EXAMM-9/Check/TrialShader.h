// Independent read-only diagnostic for a completed step. No solver bindings.
static constexpr char auditShader[]=R"MONITOR(
#define COUNT 1850398u
StructuredBuffer<float4> position : register(t0);
StructuredBuffer<float> expected : register(t1);
RWStructuredBuffer<uint> heads : register(u0);
RWStructuredBuffer<uint> links : register(u1);
RWStructuredBuffer<uint> metrics : register(u2);
uint address(int3 q){
    return (q.x + 149*q.z + 19667*q.y) & 2097151;
}
int3 cell(float3 q){return int3(floor(q/.0032f));}
bool validPoint(float4 p,uint i){
    return all(isfinite(p)) && all(abs(p.xyz)<100.f) && p.w==expected[i];
}

[numthreads(256,1,1)]
void Build(uint i:SV_DispatchThreadID){
    if(i>=COUNT)return;
    float4 a=position[i];
    if(!validPoint(a,i)){
        InterlockedAdd(metrics[0],1);
        return;
    }
    uint old;
    InterlockedExchange(heads[address(cell(a.xyz))],i+1,old);
    links[i]=old;
}

// Treat each unordered pair once. The broad phase uses a generous guard,
// then tests overlap from the actual float32 coordinates in double precision.
groupshared uint pairs;
groupshared uint severe;
groupshared uint peakDepth;
groupshared uint peakFraction;
groupshared uint elevated;

void recordCount(uint slot, uint n){
    if(n){
        uint old;
        InterlockedAdd(metrics[slot],n,old);
        if(old>0xffffffffu-n)InterlockedAdd(metrics[10],1);
    }
}

[numthreads(128,1,1)]
void Inspect(uint i:SV_DispatchThreadID,uint lane:SV_GroupIndex){
    if(lane==0){
        pairs=0;severe=0;peakDepth=0;peakFraction=0;elevated=0;
    }
    GroupMemoryBarrierWithGroupSync();
    if(i<COUNT){
        float4 p=position[i];
        if(validPoint(p,i)){
            if(p.y>.075f)InterlockedAdd(elevated,1);
            float leak=p.w-p.y;
            bool below=(double)p.w-(double)p.y>0.000001L;
            bool outside=false;
            if(abs(p.x)>.217f || abs(p.z)>.142f){
                double x=max((double)abs(p.x)-0.218L,0.0L);
                double z=max((double)abs(p.z)-0.143L,0.0L);
                double limit=0.032L-(double)p.w+0.000001L;
                double rr=x*x+z*z;
                outside=rr>limit*limit;
                leak=max(leak,sqrt((float)rr)+p.w-.032f);
            }
            if(below)InterlockedAdd(metrics[5],1);
            if(outside)InterlockedAdd(metrics[6],1);
            if(below || outside)InterlockedAdd(metrics[7],1);
            if(leak>0.f)InterlockedMax(metrics[8],asuint(leak));

            uint n=0,bad=0;
            float depth=0,fraction=0;
            float span=p.w+.00155f;
            int3 lo=cell(p.xyz-span),hi=cell(p.xyz+span);
            [loop]for(int y=lo.y;y<=hi.y;++y)
            [loop]for(int z=lo.z;z<=hi.z;++z)
            [loop]for(int x=lo.x;x<=hi.x;++x){
                uint next=heads[address(int3(x,y,z))];
                [loop]while(next){
                    uint j=next-1;
                    next=links[j];
                    if(j<=i)continue;
                    float4 q=position[j];
                    float3 delta=p.xyz-q.xyz;
                    float test=p.w+q.w+.000001f;
                    if(dot(delta,delta)>=test*test)continue;
                    double dx=(double)p.x-(double)q.x;
                    double dy=(double)p.y-(double)q.y;
                    double dz=(double)p.z-(double)q.z;
                    double d2=dx*dx+dy*dy+dz*dz;
                    double radii=(double)p.w+(double)q.w;
                    double r2=radii*radii;
                    if(d2<r2){
                        ++n;
                        if(d2<0.25L*r2)++bad;
                        float a=(float)radii;
                        float amount=a-sqrt((float)d2);
                        depth=max(depth,amount);
                        fraction=max(fraction,amount/a);
                    }
                }
            }
            if(n){
                InterlockedAdd(pairs,n);
                if(bad)InterlockedAdd(severe,bad);
                InterlockedMax(peakDepth,asuint(depth));
                InterlockedMax(peakFraction,asuint(fraction));
            }
        }
    }
    GroupMemoryBarrierWithGroupSync();
    if(lane==0){
        recordCount(1,pairs);
        recordCount(2,severe);
        InterlockedMax(metrics[3],peakDepth);
        InterlockedMax(metrics[4],peakFraction);
        recordCount(9,elevated);
    }
}
)MONITOR";
