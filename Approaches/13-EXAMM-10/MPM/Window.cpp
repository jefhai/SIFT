// Reuse the same spatial encoding as the runtime. Position units are mm.
#include "../../12-EXAMM-9/Evolution/Window.cpp"
extern "C" __declspec(dllexport) void sampleSand(int d,int n,int count,const float3 *frames,const Sample *samples,Row *result){
    const float width=d==2?.8f/.0036f:.6f/.0068f;
    vector<int> head(mask+1,-1),next(n),cells(n);
    for(int t=1;t<301;t++){
        auto p=frames+t*n;
        for(int i=0;i<n;i++){
            auto a=p[i];
            int key=hashCell(bucket(a.x*.001f),bucket(a.y*.001f),bucket(a.z*.001f));
            next[i]=head[key];head[key]=i;cells[i]=key;
        }
        for(int k=0;k<count;k++){
            int i=samples[k].id,b=t-samples[k].start;
            if(b<0||b>=32)continue;
            float3 a=p[i];
            Surface s{a.y,{0,1,0},{}};
            nearest(s,width-a.y,{0,-1,0},{});
            nearest(s,a.x,{1,0,0},{});
            nearest(s,width-a.x,{-1,0,0},{});
            if(d==3){
                nearest(s,a.z,{0,0,1},{});
                nearest(s,width-a.z,{0,0,-1},{});
            }
            Graph graph{};
            int x=bucket(.001f*a.x),y=bucket(.001f*a.y),z=bucket(.001f*a.z),zrange=d==2?0:1;
            for(int h=y-1;h<=y+1;h++)for(int r=z-zrange;r<=z+zrange;r++)for(int c=x-1;c<=x+1;c++)
                for(int j=head[hashCell(c,h,r)];j!=-1;j=next[j])
                    if(i!=j)observe(graph,a-p[j],2.f,p[j]-p[j-n]);
            result[32*k+b]={encode(graph,s,1.f,a-p[i-n]),p[i+n]-a};
        }
        for(int key:cells)head[key]=-1;
    }
}
