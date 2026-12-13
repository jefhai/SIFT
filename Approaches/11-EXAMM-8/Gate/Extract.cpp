#include <climits>
// Use identical box queries, coordinate system and pose transform as the motion model.
#include "../Train/Window.cpp"
struct GateRow{float own,nearby,gap,wall,target;};
extern "C" __declspec(dllexport) int gatherGate(int T,int N,int B,const Point* grains,
    const Pose* tool,const Box* boxes,const unsigned char* valid,GateRow* rows){
    vector<int> start(N);
    vector<float> own(N),grid;
    int written=0;
    for(int t=0;t<T-1;t++){
        auto p=grains+t*N;
        auto last=p-(t?N:0);
        auto at=[](float v){return int(floor(v/.004f));};
        int lx=INT_MAX,ly=INT_MAX,lz=INT_MAX,hx=INT_MIN,hy=INT_MIN,hz=INT_MIN;
        for(int i=0;i<N;i++){
            int x=at(p[i].p.x),y=at(p[i].p.y),z=at(p[i].p.z);
            lx=min(lx,x);ly=min(ly,y);lz=min(lz,z);
            hx=max(hx,x);hy=max(hy,y);hz=max(hz,z);
        }
        int sx=hx-lx+2,sy=hy-ly+2,sz=hz-lz+2;
        if(1LL*sx*sy*sz>10000000)return -1;
        int plane=sx*sy;
        grid.assign(plane*sz,0.f);
        const int offsets[]={0,1,sx,sx+1,plane,plane+1,plane+sx,plane+sx+1};
        for(int i=0;i<N;i++){
            int x=at(p[i].p.x)-lx,y=at(p[i].p.y)-ly,z=at(p[i].p.z)-lz;
            start[i]=x+sx*y+plane*z;
            own[i]=length((p[i].p-last[i].p)*1000.f);
            for(int k:offsets){
                float& v=grid[start[i]+k];
                v=max(v,own[i]);
            }
        }
        Frame old(tool[t]),frame(tool[t+1]);
        for(int i=0;i<N;i++){
            if(!valid[t*N+i]||!valid[(t+1)*N+i]||(t&&!valid[(t-1)*N+i]))continue;
            float nearby=0;
            for(int k:offsets)nearby=max(nearby,grid[start[i]+k]);
            auto q=frame.local(p[i].p-tool[t+1].p);
            auto travel=(p[i].p-(tool[t].p+old.world(q)))*1000.f;
            Surface wall{1,{},{}};
            for(int k=0;k<B;k++)measureBox(wall,q-boxes[k].c,boxes[k].h,travel);
            nearest(wall,p[i].p.y,{0,1,0},{});
            float gap=clamp(wall.distance*1000.f-p[i].r*1000.f,-4.f,4.f);
            rows[written++]={own[i],nearby,gap,gap<4?length(wall.travel):0.f,
                             length((p[i+N].p-p[i].p)*1000.f)};
        }
    }
    return written;
}
