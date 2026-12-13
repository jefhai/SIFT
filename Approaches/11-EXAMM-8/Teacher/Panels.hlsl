// Inserted after the Grain solid() definition. Coordinates are metres.
cbuffer Panel : register(b1){
    float4 panelCenter[16];
    float4 panelHalf[16];
    uint boxes;
    uint selected;
    float margin;
    float padding;
}
float remainingSupport(float oldY,float resolvedY,float predictedVy,float dt){
    float down=min(oldY-resolvedY,-predictedVy*dt);
    return clamp(down,0.,gravity*dt*dt);
}
void applyPanel(inout float3 p,inout float3 v,float r){
    if(any(abs(p-center.xyz)>.031))return;
    float3 q=localSpace(p-center.xyz);
    if(any(abs(q)>float3(.020,.005,.020)))return;
    float3 surface=(center.xyz-last.xyz + q.x*(right.xyz-lastRight.xyz)
        + q.y*(up.xyz-lastUp.xyz)+q.z*(front.xyz-lastFront.xyz))/DT;
    float3 rel=localSpace(v-surface);
    [loop]for(uint i=0;i<boxes;++i)
        solid(q,rel,r,panelCenter[i].xyz,panelHalf[i].xyz);
    p=center.xyz+worldSpace(q);
    v=surface+worldSpace(rel);
}

// Produces compact observations only after a completed four-tick group.
// Rebuild the spatial index on the final positions. The next Grain predict
// dispatch replaces it before the physics solver reads it.
StructuredBuffer<uint> cropIDs:register(t0);
StructuredBuffer<uint> inCrop:register(t1);
struct Output {float4 grain; uint valid;};
RWStructuredBuffer<Output> crop:register(u7);
[numthreads(256,1,1)]
void IndexCrop(uint id:SV_DispatchThreadID){
    if(id>=count)return;
    uint old;
    InterlockedExchange(grid[indexOf(cell(pos[id].xyz))],id+1,old);
    link[id]=old;
}
[numthreads(128,1,1)]
void ObserveCrop(uint id:SV_DispatchThreadID){
    if(id>=selected)return;
    float4 p=pos[cropIDs[id]];
    crop[id].grain=p;
    crop[id].valid=0;
    int3 lo=cell(p.xyz-margin),hi=cell(p.xyz+margin);
    [loop]for(int y=lo.y;y<=hi.y;++y)
    [loop]for(int z=lo.z;z<=hi.z;++z)
    [loop]for(int x=lo.x;x<=hi.x;++x){
        uint next=grid[indexOf(int3(x,y,z))];
        [loop]while(next){
            uint j=next-1u;next=link[j];
            if(inCrop[j]==0u){
                float3 d=pos[j].xyz-p.xyz;
                if(dot(d,d)<margin*margin)return;
            }
        }
    }
    crop[id].valid=1;
}
