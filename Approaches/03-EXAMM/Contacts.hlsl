// Each index is one permanent grain. Positions in metres and velocities in m/s.
// Pass 1 predicts motion and builds the spatial index. Pass 2 writes new states.
// Only the wake flags and grid heads use unordered inter-thread communication.
cbuffer Step : register(b0) {
    float4 center;   // position, time step
    float4 right;    // basket axes and width data
    float4 up;
    float4 front;
    float4 last;
    float4 lastRight;
    float4 lastUp;
    float4 lastFront;
    uint count;
    uint settling;
    float gravity;
    float friction;
}
RWStructuredBuffer<float4> pos : register(u0);
RWStructuredBuffer<float4> vel : register(u1);
RWStructuredBuffer<uint> grid : register(u2);
RWStructuredBuffer<uint> link : register(u3);
RWStructuredBuffer<float4> pred : register(u4);
RWStructuredBuffer<float4> speed : register(u5);
RWStructuredBuffer<uint> wake : register(u6);

#define DT center.w
#define CellSize .00310
#define Rest 20.0
static const uint NX=164, NZ=116, NY=104;
int3 cell(float3 p){return clamp(int3((p+float3(.253,0,.178))/CellSize), 0, int3(NX-1,NY-1,NZ-1));}
uint indexOf(int3 a){return a.x + NX*(a.z + NZ*a.y);}
float3 localSpace(float3 d){return float3(dot(d,right.xyz),dot(d,up.xyz),dot(d,front.xyz));}
float3 worldSpace(float3 d){return d.x*right.xyz+d.y*up.xyz+d.z*front.xyz;}

[numthreads(256,1,1)]
void Predict(uint id:SV_DispatchThreadID){
    if(id>=count)return;
    float4 p=pos[id];
    float4 v=vel[id];
    bool moving=last.w>0;
    if(wake[id]!=0 || settling) v.w=0;
    if(moving && all(abs(p.xyz-center.xyz)<.112)){
        float3 t=localSpace(p.xyz-center.xyz);
        if(abs(t.x)<.061 && abs(t.z)<.070 && t.y>-.008 && t.y<.047 &&
            (t.y<.005 || t.z<-.059 || abs(t.x)>.049)) v.w=0;
    }
    wake[id]=0;
    if(v.w<Rest){
        v.y-=gravity*DT;
        p.xyz+=v.xyz*DT;
    }
    pred[id]=p;
    speed[id]=v;
    uint earlier;
    InterlockedExchange(grid[indexOf(cell(p.xyz))],id+1,earlier);
    link[id]=earlier;
}

float3 limitLength(float3 a,float m){return a*min(1.0,m*rsqrt(max(1e-18,dot(a,a))));}

// Interior and exterior sphere vs box contact, including lip edges and slot ends.
void solid(inout float3 q, inout float3 v, float r, float3 c,float3 h){
    float3 a=q-c;
    float3 d=a-clamp(a,-h,h);
    float d2=dot(d,d);
    if(d2>=r*r)return;
    float3 n; float depth;
    if(d2<1.e-14){
        float3 e=h-abs(a);
        if(e.y<=min(e.x,e.z)) {n=float3(0,a.y>=0?1:-1,0); depth=r+e.y;}
        else if(e.x<e.z){n=float3(a.x>=0?1:-1,0,0);depth=r+e.x;}
        else {n=float3(0,0,a.z>=0?1:-1);depth=r+e.z;}
    }else{
        float len=sqrt(d2);n=d/len;depth=r-len;
    }
    q+=n*depth;
    float vn=dot(v,n);
    v-=min(0,vn)*1.035*n;
    v-=limitLength(v-dot(v,n)*n, .38*(max(0,-vn)+.25*depth/DT));
}

#include "../Scoop.hlsl"

// Graph.drift calls the three-argument tool immediately after p = prior + v*DT.
// During a split step the local tool region always uses the current DT.
#ifdef SIFT_EXAMM3_CONTACTS
void tool(inout float3 p,inout float3 v,float r){
    float3 prior=p-v*DT;
    applyScoop(p,v,r,prior,true);
}
#else
// Frozen three-argument collision path used only by the original TRACE graph.
void tool(inout float3 p,inout float3 v,float r){
    if(any(abs(p-center.xyz)>float3(.105,.110,.105)))return;
    float3 q=localSpace(p-center.xyz);
    if(any(abs(q-float3(0,.019,0))>float3(.059,.026,.070)))return;
    float3 surface=(center.xyz-last.xyz + q.x*(right.xyz-lastRight.xyz)+q.y*(up.xyz-lastUp.xyz)+q.z*(front.xyz-lastFront.xyz))/DT;
    float3 rel=localSpace(v-surface);
    float height=.024-.28125*clamp(q.z,-.064,.064);
    solid(q,rel,r,float3(0,.0195,-.0655),float3(.056,.0225,.0015));
    solid(q,rel,r,float3(q.x>=0?.0545:-.0545,(height-.003)*.5,0),float3(.0015,(height+.003)*.5,.064));
    if(abs(q.y+.0015)<.00151+r){
        solid(q,rel,r,float3(0,-.0015,.0585),float3(.053,.0015,.0055));
        solid(q,rel,r,float3(0,-.0015,-.058),float3(.053,.0015,.006));
        solid(q,rel,r,float3(0,-.0015,0),float3(.053,.0015,.0025));
        float x=clamp(round((q.x+.0545)/right.w),1.,up.w)*right.w-.0545;
        solid(q,rel,r,float3(x,-.0015,0),float3(.0015,.0015,.064));
    }
    p=center.xyz+worldSpace(q);
    v=surface+worldSpace(rel);
}
#endif

[numthreads(128,1,1)]
void Solve(uint id:SV_DispatchThreadID){
    if(id>=count)return;
    float4 s=speed[id];
    if(s.w>=Rest)return;
    float4 a=pred[id];
    float3 p=a.xyz; float r=a.w;
    float3 dp=0,dv=0;
    float3 v=s.xyz;
    float extent=r+.001533;
    int3 lo=cell(p-extent), hi=cell(p+extent);
    float m=r*r*r;
    float contacts=0;float support=0;float stability=0;
    [loop]for(int y=lo.y;y<=hi.y;++y)
    [loop]for(int z=lo.z;z<=hi.z;++z){
        uint start=indexOf(int3(lo.x,y,z));
        [loop]for(int x=lo.x;x<=hi.x;++x){
            uint next=grid[start+(x-lo.x)];
            [loop]while(next){
                uint j=next-1;
                next=link[j];
                float4 b=pred[j];
                float3 delta=p-b.xyz;
                float rr=r+b.w;
                float d2=dot(delta,delta);
                if(j==id)continue;
                // A receding support must wake its former load, too.
                if(d2>=rr*rr){
                    if(d2<(rr+.00023)*(rr+.00023) && delta.y<-.0004 && dot(v,delta)>.000045 && speed[j].w>=Rest)
                        InterlockedOr(wake[j],1);
                    continue;
                }
                float d=sqrt(max(d2,1.e-16));
                float3 n=d2>1e-16 ? delta/d : float3(0,id>j?1:-1,0);
                float depth=rr-d;
                float4 other=speed[j];
                if(n.y>.18 && other.y>-.085 && dot(other.xyz,other.xyz)<.018) {support+=n.y;stability=max(stability,n.y);} float mb=b.w*b.w*b.w;
                float w=mb/(m+mb);
                if(other.w>=Rest){
                    if(depth>.000155 || (n.y<-.35 && dot(v,n)>.039) || (dot(v,v)>.0225 && depth>.000060)) {InterlockedOr(wake[j],1);}
                    w=1;
                }
                float3 rel=v-other.xyz;
                float vn=dot(rel,n);
                float3 tangent=rel-vn*n;
                float approach=max(0,-vn);
                // Add a nonlinear term for severe compression. Keep shallow
                // contacts and the tangential impulse on the original scale.
                float frictionLoad=approach+min(.085,depth*(.18/DT));
                float load=frictionLoad+min(.65,max(0.,depth-.09*rr)*(2.2/DT));
                dp+=w*n*depth;
                dv+=w*(n*(load+.055*approach)-limitLength(tangent,friction*frictionLoad));
                contacts++;
            }
        }
    }
    float relax=min(.80,2.45/max(1.,contacts));
    p+=limitLength(dp*relax,.00065);
    v+=dv*relax;
    if(!settling && (support>.86 || stability>.785) && s.y<0){
        v.y=max(0.,v.y);
        p.y+=remainingSupport(pos[id].y,p.y,s.y,DT);
        v.xz*=.77;
    }
    if(!settling) applyScoop(p,v,r,pos[id].xyz,true);
    float2 offset=p.xz-clamp(p.xz,-float2(.218,.143),float2(.218,.143));
    float radius=.032-r;
    if(dot(offset,offset)>radius*radius){
        float2 n=normalize(offset);
        p.xz-=n*(length(offset)-radius);
        v.xz-=n*max(0,dot(v.xz,n))*1.04;
        v*=.95;
    }
    if(p.y<r){
        p.y=r;
        v.xz*=max(0,1-.53*abs(v.y)/max(.0001,length(v.xz)));
        v.y=max(0,-v.y*.025);
    }
    if(settling==1) v=0;
    else if(settling==2) v*=.88;
    else {
        // Linear air loss and unresolved grain rolling resistance.
        v*=contacts>0?.968:.9997;
        v=limitLength(v,contacts>0 ? .71 : 1.24);
    }
    float still=(p.y<.068 && dot(v,v)<.0011 && (support>.45 || p.y<=r)) ? s.w+1 : 0;
    if(still>=Rest) v=0;
    pos[id]=float4(p,r);
    vel[id]=float4(v,still);
}



