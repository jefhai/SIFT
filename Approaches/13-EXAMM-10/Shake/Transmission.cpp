// Four independent native solvers. Each gets one stationary and two mirrored
// branches with identical grain IDs. Sample all 480 Hz input endpoints and
// compare displacement only where the 120 Hz and 400 Hz clocks coincide.
#define SIFT_TRIAL_LIBRARY
#include "../Check/Trial.cpp"
#include <queue>

namespace {
struct XYZ {float x,y,z;};
struct Transform {
    float cy,sy,cx,sx;
    Pose pose;
    explicit Transform(Pose p):cy(cosf(p.yaw)),sy(sinf(p.yaw)),cx(cosf(p.pitch)),sx(sinf(p.pitch)),pose(p){}
    XYZ local(Grain a)const{
        float x=a.x-pose.x,y=a.y-pose.y,z=a.z-pose.z;
        float k=x*sy+z*cy;
        return {x*cy-z*sy,y*cx+k*sx,k*cx-y*sx};
    }
    Grain world(float x,float y,float z,float r)const{
        float k=y*sx+z*cx;
        return {pose.x+x*cy+k*sy,pose.y+y*cx-z*sx,pose.z+k*cy-x*sy,r};
    }
    float rail(float x)const{
        float pitch=.109f/(pose.slats+1);
        return clamp(roundf((x+.0545f)/pitch),1.f,float(pose.slats))*pitch-.0545f;
    }
};
Pose goal(int slats){
    Pose p{.085f,.092f,.012f,.22f,-.15f,slats};
    for(int i=0;i<101;i++)moveTool(p,i);
    return p;
}
Pose start(int slats){auto p=goal(slats);p.y-=.0025f;return p;}
double grams(Grain a){return 1600000.*4.*3.141592653589793/3.*a.r*a.r*a.r;}

void sandbox(const Path& assets,const Path& out,const Arm& m,const vector<Grain>& p){
    Path dest=out/m.folder;
    require(filesystem::create_directory(dest),"Need new isolated folder");
    for(auto& e:filesystem::directory_iterator(assets/m.folder)){
        auto path=e.path();
        if(!e.is_regular_file()||path.extension()==".meta"||path.filename()=="Bed.bin")continue;
        filesystem::copy_file(path,dest/path.filename());
    }
    if(string(m.name)=="EXAMM10"){
        // Open() uses the DEM subfolder. The other two networks are not used.
        require(filesystem::create_directory(dest/"DEM"),"Need fresh DEM directory");
        for(auto name:{"IndexGrains.cso","StepGrains.cso","IndexEdges.cso","Message.cso","Finish.cso"})
            filesystem::copy_file(assets/m.folder/"DEM"/name,dest/"DEM"/name);
    }
    ofstream seed(dest/"Bed.bin",ios::binary);
    seed.exceptions(ios::badbit|ios::failbit);
    seed.write(reinterpret_cast<const char*>(p.data()),bytes);seed.close();
}


struct Neighbourhood {
    static int cell(float x){return int(floor(x/.004f));}
    static int address(int x,int y,int z){return (x+y*139+z*7001)&65535;}
};

constexpr int wake=12, duration=96, interval=12, last=duration/interval;
// Keep a further millimetre beyond the 4 mm direct wall feature radius.
constexpr double margin=.005;
struct Seed {
    vector<unsigned> ids;
    vector<XYZ> startLocal;
    double load=0;
    explicit Seed(vector<Grain>& p){
        Transform t(start(12));
        double total=0;
        for(unsigned id=0;id<N;id++){
            Grain& a=p[id];
            total+=grams(a);
            if(abs(a.x)>.05f||abs(a.z)>.05f||a.y-a.r<.033f)continue;
            startLocal.push_back({a.x,a.y-.033f,a.z});
            a=t.world(a.x,a.y-.033f,a.z,a.r);
            ids.push_back(id);load+=grams(a);
        }
        require(ids.size()==35812 && abs(total-8357.8068769)<.0001,"Unexpected transmission seed");
        cout<<"Slab "<<ids.size()<<" grains, "<<setprecision(12)<<load<<" g"<<endl;
    }
};

// Breadth-first distance in the initial proximity graph. Only real bars,
// ribs or the inner walls can seed it. Edge gaps may be up to 0.20 mm.
vector<int> hops(const Seed& seed,const vector<Grain>& p,int slots){
    Transform t(start(slots));
    int n=int(seed.ids.size());
    vector<int> distance(n,-1),heads(65536,-1),links(n);
    queue<int> work;
    for(int i=0;i<n;i++){
        auto q=seed.startLocal[i];
        float x=max(0.f,abs(q.x-t.rail(q.x))-.0015f);
        float z=max(0.f,abs(q.z)-.0025f);
        if(sq(min(x,z))+sq(q.y)<=sq(p[seed.ids[i]].r+.0002)){
            work.push(i);
            distance[i]=0;
        }
        auto at=Neighbourhood::cell;
        int cell=Neighbourhood::address(at(q.x),at(q.y),at(q.z));
        links[i]=heads[cell];heads[cell]=i;
    }
    require(!work.empty(),"No surface-adjacent seeds");
    while(!work.empty()){
        int i=work.front();work.pop();
        auto q=seed.startLocal[i];
        auto at=Neighbourhood::cell;
        const auto& a=p[seed.ids[i]];
        for(int x=at(q.x)-1;x<=at(q.x)+1;x++)
        for(int y=at(q.y)-1;y<=at(q.y)+1;y++)
        for(int z=at(q.z)-1;z<=at(q.z)+1;z++)
            for(int j=heads[Neighbourhood::address(x,y,z)];j!=-1;j=links[j]){
                if(distance[j]>=0)continue;
                auto b=p[seed.ids[j]];
                if(dist(a,b)<=sq(double(a.r)+b.r+.0002)){
                    distance[j]=distance[i]+1;work.push(j);
                }
            }
    }
    return distance;
}

// Time is in 480 Hz input ticks relative to pulse onset.
Pose pulse(int slats,int direction,int tick){
    auto p=goal(slats);
    if(tick<0)p.y-=.0025f*float(-tick)/wake;
    float u=direction*.009f*(clamp(tick,0,16)/16.f);
    p.x+=cosf(p.yaw)*u;p.z-=sinf(p.yaw)*u;
    return p;
}

// Extend the floor across all apertures. Extend the sides and back
// vertically, and exclude the lip even though the front is open.
double separation(XYZ q,float r){
    return min({double(q.y),.053-abs(q.x),.064-abs(q.z)})-r;
}
bool clear(const Grain& old,const Grain& now,const Transform& a,const Transform& b){
    auto p=a.local(old),q=b.local(now);
    double travel=sqrt(sq(p.x-q.x)+sq(p.y-q.y)+sq(p.z-q.z));
    return min({separation(p,old.r),separation(q,now.r),separation(b.local(old),old.r),
                separation(a.local(now),now.r)})>margin+.5*travel;
}

struct Record {
    double id,x,y,z,r,lastClear,hops,mass,wakeBias;
    double displacement[3][last+1];
};
static_assert(sizeof(Record)==36*sizeof(double));

void paired(const Path& out,GPU& gpu,Observations& obs,const Seed& seed,const Arm& model,int slots,ostream& csv){
    auto distance=hops(seed,obs.bed,slots);
    vector<Record> data;
    for(size_t i=0;i<seed.ids.size();i++){
        auto q=seed.startLocal[i];
        auto a=obs.bed[seed.ids[i]];
        if(abs(q.x)>.035f||abs(q.z)>.047f||q.y<.005f+a.r)continue;
        data.push_back({double(seed.ids[i]),q.x,q.y,q.z,a.r,last,double(distance[i]),grams(a),0,{}});
    }
    require(data.size()==16637,"Unexpected interior selection");
    auto ref=goal(slots);
    double cy=cosf(ref.yaw),sy=sinf(ref.yaw);
    auto along=[&](const Grain& a){return 1000*(cy*a.x-sy*a.z);};
    for(int branch=0;branch<3;branch++){
        int sign=branch==0?0:branch==1?1:-1;
        cout<<"Begin "<<model.name<<" slats "<<slots<<" drive "<<sign<<endl;
        Session scene(out,gpu,model,pulse(slots,sign,-wake));
        validateBed(gpu,obs,0);
        vector<Grain> previous(data.size()),blockStart(data.size());
        vector<double> origin(data.size());
        for(int tick=-wake;tick<=duration;tick++){
            if(tick>-wake){
                scene.pose=pulse(slots,sign,tick);
                scene.drive(1);
                int samples=scene.verifySamples(wake+tick);
                if(scene.samples && tick%interval==0)
                    require(samples*6==(wake+tick)*5,"Pulse sample is between model updates");
                gpu.read(obs.p);
            }
            // Also compare the start and end of each 4-tick block. This catches
            // a 120 Hz learner reading an earlier grain at the updated pose.
            auto now=Transform(scene.pose);
            auto old=Transform(pulse(slots,sign,max(-wake,tick-1)));
            auto begin=Transform(pulse(slots,sign,tick==-wake?-wake:((wake+tick-1)/4)*4-wake));
            for(size_t i=0;i<data.size();i++){
                auto& row=data[i];
                auto g=obs.p[unsigned(row.id)];
                if(!isfinite(g.x+g.y+g.z)||g.r!=row.r)throw runtime_error("Invalid pulse output");
                if(tick==-wake)previous[i]=blockStart[i]=g;
                if(row.lastClear==last&&(!clear(previous[i],g,old,now)||!clear(blockStart[i],g,begin,now)))
                    row.lastClear=tick<=0?-1:(tick-1)/interval;
                previous[i]=g;
                if(tick%4==0)blockStart[i]=g;
                if(!tick){
                    origin[i]=along(g);
                    if(sign)row.wakeBias+=.5*sign*origin[i];
                }
                if(tick>=0&&tick%interval==0)
                    row.displacement[branch][tick/interval]=along(g)-origin[i];
            }
        }
        check(gpu.dev->GetDeviceRemovedReason(),"Lost device");
    }
    ofstream raw(out/(string(model.name)+"-"+to_string(slots)+".bin"),ios::binary);
    raw.exceptions(ios::badbit|ios::failbit);
    raw.write(reinterpret_cast<const char*>(data.data()),data.size()*sizeof(Record));
    raw.close();
    for(int k=0;k<=last;k++){
        double sum=0;size_t n=0;
        for(const auto& r:data)if(r.lastClear>=k){
            ++n;sum+=.5*(r.displacement[1][k]-r.displacement[2][k]);
        }
        require(n>0,"No screened IDs remain");
        csv<<model.name<<','<<slots<<','<<k<<','<<k/40.<<','<<n<<','<<sum/n<<'\n';
    }
    csv.flush();
}
}

int wmain(int argc,wchar_t** argv)try{
    require(argc==4,"Transmission.exe APPROACHES FRESH_OUTPUT prior|new|all");
    Path root=filesystem::absolute(argv[1]),dest=filesystem::absolute(argv[2]);
    wstring mode=argv[3];
    require(mode==L"prior"||mode==L"new"||mode==L"all","Unknown mode");
    require(filesystem::create_directories(dest),"Choose fresh output folder");
    Observations obs(root/models[0].folder/"Bed.bin");
    Seed seed(obs.bed);
    vector<int> selected;
    if(mode!=L"new")selected={0,1,10};
    if(mode!=L"prior")selected.push_back(11);
    for(int i:selected)sandbox(root,dest,models[i],obs.bed);
    GPU gpu;
    ofstream csv(dest/"screened.csv");
    csv.exceptions(ios::badbit|ios::failbit);
    csv<<setprecision(13)<<"model,slats,step,seconds,own_ids,own_odd_mm\n";
    for(int i:selected)for(int slats:{12,21})paired(dest,gpu,obs,seed,models[i],slats,csv);
    csv.close();cout<<"PASS matched pulse runs"<<endl;
    return 0;
}catch(const exception& e){cerr<<e.what()<<endl;return 1;}
