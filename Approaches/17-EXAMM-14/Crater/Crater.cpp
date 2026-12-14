#include "CheckLocal.h"
#include <map>
#include <numeric>

namespace {
struct Zone {
    unsigned id;
    bool any=false,vertical=false,inward=false;
    double maxMove=0;
};
struct Index {
    vector<vector<int>> cells;
    Grain c;
    explicit Index(const vector<Grain>& pts, Grain p):cells(40*40*40),c(p) {
        for(int i=0;i<int(pts.size());i++) {
            auto q=pts[i];auto [x,y,z]=cell(q);
            if(min({x,y,z})>=0 && max({x,y,z})<40)cells[key(x,y,z)].push_back(i);
        }
    }
    static int key(int x,int y,int z){return x+40*y+1600*z;}
    array<int,3> cell(Grain p)const{return {int(floor((p.x-c.x)/.004))+20,int(floor((p.y-c.y)/.004))+20,int(floor((p.z-c.z)/.004))+20};}
    Zone eval(const vector<Grain>& pts,unsigned i)const{
        Zone info{i};auto p=pts[i];auto [x,y,z]=cell(p);
        require(min({x,y,z})>=1 && max({x,y,z})<39,"Outside local index");
        for(int j=x-1;j<=x+1;j++)for(int k=y-1;k<=y+1;k++)for(int l=z-1;l<=z+1;l++)for(int other:cells[key(j,k,l)]){
            if(other==int(i))continue;
            const auto q=pts[other];double d=sqrt(dist(p,q));
            if(d<=0 || d-p.r-q.r>=.0001768071821)continue;
            double ny=(p.y-q.y)/d;
            if(ny<=.007090451383)continue;
            info.any=true;
            info.vertical|=ny>.45;
            info.inward|=(p.x-c.x)*(q.x-p.x)+(p.z-c.z)*(q.z-p.z)<0;
        }
        return info;
    }
};
void test(const Path& dir,string mode){
    Test t(dir);
    for(int dt:warmup)t.advance(dt);
    const Start first{0,.29f,0,radius,0,-.85f,0,0};
    Grain p=t.advance(6,&first);
    for(int i=0;i<30;i++)p=t.advance(batch[i%size(batch)]);
    t.gpu.read(t.obs.previous);
    auto& base=t.obs.previous;
    vector<Zone> zones;
    Index idx(base,p);
    for(unsigned i=0;i<N;i++){
        auto g=base[i];
        if(g.y<.010 || sqrt(dist(p,g))>g.r+p.r+.00030)continue;
        zones.push_back(idx.eval(base,i));
    }
    cout<<fixed<<setprecision(4)<<"mode="<<mode<<" samples="<<t.samples(t.world.get())<<" ball_mm="<<1000*p.x<<","<<1000*p.y<<","<<1000*p.z<<" shell="<<zones.size()<<endl;
    require(p.r>0 && !zones.empty(),"Missing impact");
    Grain q=p;
    const Start away{.60f,.30f,0,radius,0,0,0,0};
    for(int k=0;k<=20;k++){
        if(k){
            q=t.advance(12,k==1 && mode=="away"?&away:nullptr,mode=="removed"?&raised:nullptr);
            if(mode=="removed")require(!q.r,"Sphere still active");
            if(mode=="away")require(q.x>.35f,"Sphere near crater");
        }
        t.gpu.read(t.obs.p);
        for(auto& zone:zones)zone.maxMove=max(zone.maxMove,sqrt(dist(base[zone.id],t.obs.p[zone.id])));
        if(k!=0 && k!=2 && k!=4 && k!=10 && k!=20)continue;
        unsigned fill=0,center=0,init=0;
        float high=0;
        for(unsigned i=0;i<N;i++){
            auto g=t.obs.p[i];auto b=t.obs.bed[i];
            fill+=dist(g,p)<sq(p.r);
            init+=dist(b,p)<sq(p.r);
            if(sq(g.x-p.x)+sq(g.z-p.z)<sq(.008)){center++;high=max(high,g.y+g.r);}
        }
        cout<<"t_ms="<<k*25<<" fill="<<fill<<" preimpact="<<init<<" center8="<<center<<" center_top_mm="<<high*1000<<" current_sphere_mm="<<q.x*1000<<','<<q.y*1000<<','<<q.z*1000<<endl;
        if(!k)continue;
        for(int m=0;m<6;m++) {
            unsigned n=0,still=0,tiny=0,moved=0,down=0;
            double mean=0,dy=0;
            for(auto& zone:zones){
                auto g=t.obs.p[zone.id],b=base[zone.id];
                if(m==1 && zone.any)continue;
                if(m==2 && (!zone.any||zone.vertical))continue;
                if(m==3 && !zone.vertical)continue;
                if(m==4 && (!zone.any||zone.inward))continue;
                if(m==5 && b.y<=p.y)continue;
                n++;still+=zone.maxMove==0;tiny+=zone.maxMove<.00001;
                moved+=zone.maxMove>.001;
                down+=g.y<b.y-.001;
                mean+=sqrt(dist(g,b))*1000;dy+=1000*(g.y-b.y);
            }
            if(n)cout<<"group="<<m<<" n="<<n<<" exact_still="<<still<<" lt10um="<<tiny<<" gt1mm="<<moved<<" down1mm="<<down<<" mean_motion_mm="<<mean/n<<" mean_delta_y_mm="<<dy/n<<endl;
        }
    }
}
}
int wmain(int argc,wchar_t** argv)try{
    require(argc>=2,"Usage Crater DIRECTORY [removed|away|held]");
    auto dir=filesystem::absolute(argv[1]);
    for(string mode:{"removed","away","held"})if(argc==2||mode==Path(argv[2]).string())test(dir,mode);
    return 0;
}catch(const exception& e){cerr<<e.what()<<endl;return 1;}
