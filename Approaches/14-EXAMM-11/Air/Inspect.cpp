// Independent support graph on the emitted float4 array. Uses no solver state.
#include "Protocol.h"
#undef far

namespace {
constexpr double eps=.00020;
constexpr double farGap=.005;
struct Contacts {
    const Pose pose;
    double cy,sy,cx,sx;
    explicit Contacts(const Pose& p):pose(p),cy(cos(p.yaw)),sy(sin(p.yaw)),cx(cos(p.pitch)),sx(sin(p.pitch)){}
    static double box(double x,double y,double z,double w,double h,double d){
        return sq(max(0.,abs(x)-w))+sq(max(0.,abs(y)-h))+sq(max(0.,abs(z)-d));
    }
    double tool(const Grain& a)const{
        double dx=a.x-pose.x,dy=a.y-pose.y,dz=a.z-pose.z;
        double k=dx*sy+dz*cy;
        double x=dx*cy-dz*sy,y=dy*cx+k*sx,z=k*cx-dy*sx;
        double pitch=.109/(pose.slats+1);
        double rail=clamp(round((x+.0545)/pitch),1.,double(pose.slats))*pitch-.0545;
        double d2=min({box(x,y-.0195,z+.0655,.056,.0225,.0015),
                       box(x,y+.0015,z-.0585,.053,.0015,.0055),
                       box(x,y+.0015,z+.058,.053,.0015,.006),
                       box(x,y+.0015,z,.053,.0015,.0025),
                       box(x-rail,y+.0015,z,.0015,.0015,.064)});
        double t=clamp(z,-.064,.064),h=clamp(y,-.003,.024-.28125*t);
        if(y>h){
            t=clamp((z-.28125*(y-.024))/(1+.28125*.28125),-.064,.064);
            h=.024-.28125*t;
        }
        d2=min(d2,sq(max(0.,abs(abs(x)-.0545)-.0015))+sq(y-h)+sq(z-t));
        return sqrt(d2)-a.r;
    }
    static double tray(const Grain& a){
        const double x=max(0.,abs(double(a.x))-.218),z=max(0.,abs(double(a.z))-.143);
        return min(double(a.y),.032-sqrt(x*x+z*z))-a.r;
    }
};
struct Components {
    vector<int> parent;
    explicit Components(unsigned n):parent(n,-1){}
    int find(int i){
        int root=i;
        while(parent[root]>=0)root=parent[root];
        while(i!=root){int next=parent[i];parent[i]=root;i=next;}
        return root;
    }
    void join(int i,int j){
        i=find(i);j=find(j);
        if(i==j)return;
        if(parent[i]>parent[j])swap(i,j);
        parent[i]+=parent[j];parent[j]=i;
    }
};
using Points=vector<Grain>;
Components supportGraph(const Points& p){
    auto audit=metricBed(p);
    // Inflate broad-phase spheres by just over half the accepted surface gap.
    // Retest the actual float coordinates and radii in double precision.
    for(auto& a:audit)a.r+=float(.5*eps+1.e-9);
    Grid grid(audit);
    Components graph(unsigned(p.size()));
    grid.overlaps([&](Id i,Id j,double,double){
        unsigned u=grid.original[i],v=grid.original[j];
        if(dist(p[u],p[v])<=sq(double(p[u].r)+p[v].r+eps))graph.join(u,v);
    });
    return graph;
}
// A second hash tests distance to grains connected to stationary supports.
// 8.2 mm exceeds two maximum radii plus the 5 mm reporting threshold.
struct Nearby {
    vector<int> head,next;
    explicit Nearby(size_t n):head(1048576,-1),next(n,-1){}
    static int cell(float v){return int(floor(double(v)/.0082));}
    static unsigned index(int x,int y,int z){return (unsigned(x)+337u*y+33461u*z)&1048575u;}
    void add(int id,Grain a){
        auto& entry=head[index(cell(a.x),cell(a.y),cell(a.z))];
        next[id]=entry;entry=id;
    }
    double clearance(const Grain& a,const Points& p)const{
        int x=cell(a.x),y=cell(a.y),z=cell(a.z);
        double best=farGap+1e-7;
        for(int i=x-1;i<=x+1;i++)for(int j=y-1;j<=y+1;j++)for(int k=z-1;k<=z+1;k++)
            for(int id=head[index(i,j,k)];id>=0;id=next[id]){
                auto b=p[id];
                double span=double(a.r)+b.r;
                double d=dist(a,b);
                if(d<sq(span+best))best=sqrt(d)-span;
            }
        return best;
    }
};
void load(const Path& path,void* p,size_t size){
    ifstream f(path,ios::binary);
    require(filesystem::file_size(path)==size&&bool(f.read(reinterpret_cast<char*>(p),size)),"Invalid snapshot");
}
double gramsOf(Grain a){return 1600000.*4.*3.141592653589793/3.*a.r*a.r*a.r;}
struct HistoryAir {
    // Counts are accumulated only while the same permanent ID qualifies.
    vector<unsigned char> detached,far,above,freeSingle;
    vector<double> clearance=vector<double>(N);
    HistoryAir():detached(N),far(N),above(N),freeSingle(N){}
    void reset(){
        for(auto* mask:{&detached,&far,&above,&freeSingle})fill(mask->begin(),mask->end(),1);
        fill(clearance.begin(),clearance.end(),1.);
    }
};
vector<unsigned char> initialSupport(const Points& seed){
    auto graph=supportGraph(seed);
    vector<unsigned char> floor(N),support(N);
    for(unsigned i=0;i<N;i++)if(Contacts::tray(seed[i])<=eps)floor[graph.find(i)]=1;
    for(unsigned i=0;i<N;i++)support[i]=floor[graph.find(i)];
    cout<<"Detached seed grains "<<count(support.begin(),support.end(),0)<<endl;
    return support;
}
void arm(const Path& dir,ostream& table,ostream& held,ostream& evidence,const string& model,
         const Points& seed,const vector<unsigned char>& seedConnected){
    bool stress=filesystem::exists(dir.parent_path()/"shake.txt");
    Pose pose{.085f,.092f,.012f,.22f,-.15f,stress?21:12};
    Points p(N),old(N);
    vector<double> oldGap(N);
    HistoryAir history;
    vector<float> travel2(N);
    int since=0,window=0;
    for(int f=1;f<=stopFrame;f++){
        commandAt(pose,f,stress);
        if(!binary_search(begin(timesAt),end(timesAt),f))continue;
        bool endpoint=false;
        for(int k=0;k<3;k++){
            if(f==frozenStarts[k]){since=f;window=0;history.reset();}
            if(f==frozenEnds[k]){
                endpoint=true;
                load(travelPath(dir,f),travel2.data(),sizeof(float)*N);
            }
        }
        if(since)window++;
        load(samplePath(dir,f),p.data(),bytes);
        auto graph=supportGraph(p);
        Contacts surfaces(pose);
        vector<unsigned char> anchors(N);
        vector<double> gap(N);
        Nearby bed(N);
        unsigned high=0,onTray=0,onTool=0,free=0,far=0,nc=0,singles=0,largest=0,highFree=0;
        for(unsigned i=0;i<N;i++){
            auto a=p[i];
            if(!(a.r==seed[i].r&&max({abs(a.x),abs(a.y),abs(a.z)})<100.f))throw runtime_error("Invalid position/radius");
            int key=graph.find(i);
            double tray=Contacts::tray(a),tool=surfaces.tool(a);
            gap[i]=min(tray,tool);
            if(tray<=eps)anchors[key]|=1;
            if(tool<=eps)anchors[key]|=2;
        }
        for(unsigned i=0;i<N;i++)if(anchors[graph.find(i)])bed.add(i,p[i]);
        unsigned quiet=0,quietHigh=0,det=0,deep=0,deepHigh=0,single=0,exact=0,deepExact=0;
        double weight=0.,maxY=0.;
        unsigned seedFree=0,moved=0,seedSame=0,anchoredBefore=0,one=0,two=0,upper=0;
        unsigned stillDetached=0,stillUpper=0,stillDeep=0;
        double maxGap=0.,topDetached=0.;
        for(unsigned i=0;i<N;i++){
            const auto& a=p[i];
            int key=graph.find(i);
            auto connected=anchors[key];
            bool elevated=a.y>.075f;
            bool alone=graph.parent[key]==-1;
            gap[i]=connected?0.:min(gap[i],bed.clearance(a,p));
            bool separated=gap[i]>farGap;
            if(!connected && oldGap[i]>eps && dist(a,old[i])<=2.5e-9){
                stillDetached++;
                stillUpper+=elevated&&old[i].y>.075f;
                stillDeep+=separated&&oldGap[i]>farGap;
            }
            high+=elevated;
            if(connected&1)onTray++;
            else if(connected&2)onTool++;
            else{
                free++;singles+=alone;highFree+=elevated;far+=separated;
                if(unsigned(key)==i){nc++;largest=max(largest,unsigned(-graph.parent[i]));}
            }
            if(!since)continue;
            history.detached[i]&=!connected;
            history.above[i]&=elevated;
            history.far[i]&=separated;
            history.freeSingle[i]&=!connected&&alone;
            history.clearance[i]=min(history.clearance[i],gap[i]);
            if(!endpoint||travel2[i]>2.5e-9f)continue;
            quiet++;quietHigh+=history.above[i];
            if(!history.detached[i])continue;
            det++;exact+=travel2[i]==0;
            single+=history.freeSingle[i];
            bool wasFree=!seedConnected[i];
            double ds=dist(a,seed[i]);
            seedFree+=wasFree;
            anchoredBefore+=!wasFree;
            moved+=ds>1e-6;
            seedSame+=wasFree&&ds==0.;
            one+=history.clearance[i]>.001;
            two+=history.clearance[i]>.002;
            upper+=history.above[i];
            maxGap=max(maxGap,history.clearance[i]);
            topDetached=max(topDetached,1000.*a.y);
            if(ds>1.e-6||!wasFree||history.clearance[i]>.001)
                evidence<<model<<','<<f<<','<<i<<','<<1000.*a.x<<','<<1000.*a.y<<','<<1000.*a.z<<','<<1000.*a.r<<','
                        <<1e6*sqrt(travel2[i])<<','<<-graph.parent[key]<<','<<int(history.freeSingle[i])<<','
                        <<1000*sqrt(ds)<<','<<int(!wasFree)<<','<<min(5.,1000*history.clearance[i])<<','<<history.far[i]+0<<'\n';
            if(!history.far[i])continue;
            deep++;deepHigh+=history.above[i];deepExact+=travel2[i]==0;
            weight+=gramsOf(a);maxY=max(maxY,1000.*a.y);
        }
        require(onTray+onTool+free==N,"Partition failure");
        table<<model<<','<<f<<','<<f/60.<<','<<high<<','<<onTray<<','<<onTool<<','<<free<<','<<highFree<<','
             <<nc<<','<<singles<<','<<largest<<','<<far<<','<<stillDetached<<','<<stillUpper<<','<<stillDeep<<endl;
        old.swap(p);oldGap.swap(gap);
        if(endpoint){
            held<<model<<','<<since<<','<<f<<','<<(f-since)/60.<<','<<window<<','<<f-since+1<<','<<quiet<<','
                <<quietHigh<<','<<det<<','<<exact<<','<<single<<','<<deep<<','<<deepExact<<','<<deepHigh<<','
                <<weight<<','<<maxY<<','<<seedFree<<','<<seedSame<<','<<anchoredBefore<<','<<moved<<','<<one<<','
                <<two<<','<<upper<<','<<min(5.,1000*maxGap)<<','<<topDetached<<endl;
            cout<<model<<" F"<<since<<"-"<<f<<" frozen detached "<<det<<", isolated "<<single<<", >5 mm "<<deep
                <<", previously supported "<<anchoredBefore<<", moved >1 mm "<<moved<<", max gap mm "<<maxGap*1000<<endl;
            since=0;
        }
    }
}
void auditCheck(){
    selfTest();
    Points p={{0,.001f,0,.001f},{0,.00315f,0,.001f},{0,.0053f,0,.001f},
              {.03f,.02f,0,.001f},{.0321f,.02f,0,.001f},{.04f,.02f,0,.001f}};
    auto c=supportGraph(p);
    require(c.find(0)==c.find(2)&&c.find(0)!=c.find(3)&&c.find(3)==c.find(4)&&c.find(4)!=c.find(5),
            "Support graph fixture");
    Contacts surf({0,0,0,0,0,12});
    require(surf.tool({0,.001f,0,.001f})<eps&&surf.tool({0,.001f,.016f,.001f})>eps&&
            surf.tool({.0545f,.04f,-.06f,.001f})<eps&&surf.tool({.0545f,.04f,.06f,.001f})>farGap&&
            surf.tool({0,.02f,-.065f,.001f})<eps&&surf.tray(p[0])<eps,"Tool fixture");
    Nearby bed(p.size());bed.add(0,p[0]);
    require(abs(bed.clearance(p[2],p)-.0023)<1e-8&&bed.clearance(p[3],p)>farGap,"Clearance fixture");
}
}
int wmain(int argc,wchar_t** argv)try{
    auditCheck();
    require(argc==3,"Inspect.exe APPROACHES CAPTURE_OUTPUT");
    Path base=filesystem::absolute(argv[2]);
    Points seed(N);
    load(filesystem::absolute(argv[1])/"02-Grain"/"Bed.bin",seed.data(),bytes);
    auto grounded=initialSupport(seed);
    ofstream table(base/"support.csv"),held(base/"windows.csv"),evidence(base/"frozen.csv");
    for(auto* f:{&table,&held,&evidence}){f->exceptions(ios::badbit|ios::failbit);*f<<setprecision(11);}
    table<<"model,frame,seconds,above75,tray_connected,tool_only,detached,detached_above75,components,singletons,largest_component,clear5,detached_same_endpoints,same_above75,same_clear5\n";
    held<<"model,start,end,seconds,support_samples,motion_samples,still,still_above75,frozen_detached,detached_exact,isolated_all,clear5_frozen,clear5_exact,clear5_above75,clear5_mass_g,highest_clear5_mm,seed_detached,seed_detached_identical,initially_connected,offset_over_1mm,clear1_frozen,clear2_frozen,detached_above75,max_clearance_capped_mm,highest_detached_mm\n";
    evidence<<"model,frame,id,x_mm,y_mm,z_mm,radius_mm,max_drift_um,component_size,isolated_all,offset_from_seed_mm,initially_connected,min_clearance_capped_mm,clear5\n";
    int count=0;
    for(auto k:{1,0,2}){
        auto dir=base/airModels[k].name;
        if(!filesystem::exists(dir))continue;
        arm(dir,table,held,evidence,airModels[k].name,seed,grounded);
        ++count;
    }
    require(count>0,"No capture found");
    table.close();held.close();evidence.close();
    cout<<"PASS "<<count<<" audits"<<endl;
    return 0;
}catch(const exception& e){cerr<<e.what()<<endl;return 1;}
