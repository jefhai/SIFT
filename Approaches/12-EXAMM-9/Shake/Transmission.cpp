// Does motion reach grains with no sampled direct tool contact?
// Each branch receives the same raised slab and a common 2.5 mm wake.
// The two mirrored pulses are compared with a stationary hold by original ID.
#define SIFT_EQUAL_LIBRARY
#include "Equal.cpp"
#include <queue>

namespace {
constexpr int endStep=24;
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

using Positions=vector<Grain>;
using Trajectory=array<Positions,endStep+3>;
Pose pulse(int slats,int direction,int k){
    auto p=goal(slats);
    p.y+=min(k,0)*.00125f;
    float u=direction*clamp(k,0,4)*.00225f;
    p.x+=cosf(p.yaw)*u;p.z-=sinf(p.yaw)*u;
    return p;
}
Trajectory branch(const Path& base,GPU& gpu,Observations& obs,const Seed& seed,
                  const Arm& model,int slats,int direction){
    Session scene(base,gpu,model,pulse(slats,direction,-2));
    validateBed(gpu,obs,0);
    Trajectory curve;
    for(int k=-2;k<=endStep;k++){
        if(k>-2){
            scene.pose=pulse(slats,direction,k);
            scene.drive(4);
            gpu.read(obs.p);
        }
        auto& sample=curve[k+2];
        sample.reserve(seed.ids.size());
        for(auto id:seed.ids){
            auto a=obs.p[id];
            require(isfinite(a.x+a.y+a.z)&&a.r==obs.bed[id].r,"Invalid cohort output");
            sample.push_back(a);
        }
    }
    check(gpu.dev->GetDeviceRemovedReason(),"Lost device");
    return curve;
}

struct Probe {
    vector<double> odd;
    double plus=0,minus=0,speed=0,mass=0,massTravel=0,rest=0,wake=0;
    unsigned forward=0,reverse=0,both=0;
    void add(double a,double b,double v,double control,double bias,double grams){
        double value=(a+b)*.5;
        odd.push_back(value);
        plus+=a;minus+=b;speed+=v;mass+=grams;massTravel+=grams*value;
        rest+=control*control;wake+=bias*bias;
        forward+=value>.05;reverse+=value<-.05;both+=a>.05&&b>.05;
    }
    void save(ostream& csv,string id,int slats,int k,string label){
        if(odd.empty())return;
        size_t n=odd.size();
        sort(odd.begin(),odd.end());
        double median=.5*(odd[(n-1)/2]+odd[n/2]);
        csv<<id<<','<<slats<<','<<k<<','<<k/120.<<','<<min(k,4)*2.25<<','<<label<<','<<n<<','<<mass<<','
            <<plus/n<<','<<minus/n<<','<<(plus+minus)*.5/n<<','<<median<<','<<massTravel/mass<<','
            <<speed/n<<','<<sqrt(rest/n)<<','<<sqrt(wake/n)<<','<<double(forward)/n<<','<<double(reverse)/n
            <<','<<double(both)/n<<'\n';
    }
};

// Conservative swept exclusion. Treat the entire floor as solid, extend both
// side walls and the back infinitely upwards, and also exclude the open lip.
double separation(XYZ q,float radius){
    return min({double(q.y),.053-abs(q.x),.064-abs(q.z)})-radius;
}
void paired(const Path& base,GPU& gpu,Observations& obs,const Seed& seed,const Arm& model,int slots,ostream& csv){
    const auto& p=obs.bed;
    vector<int> distance=hops(seed,p,slots);
    cout<<"Begin "<<model.name<<" slats "<<slots<<endl;
    const Trajectory hold=branch(base,gpu,obs,seed,model,slots,0);
    const Trajectory pos=branch(base,gpu,obs,seed,model,slots,1);
    const Trajectory neg=branch(base,gpu,obs,seed,model,slots,-1);
    const Trajectory* paths[]={&hold,&pos,&neg};
    vector<int> lastClear(seed.ids.size(),endStep);
    for(int b=0;b<3;b++)for(int k=-2;k<=endStep;k++){
        int sign=b==0?0:b==1?1:-1;
        Transform current(pulse(slots,sign,k)),prior(pulse(slots,sign,max(-2,k-1)));
        const auto& now=(*paths[b])[k+2];
        const auto& old=(*paths[b])[max(0,k+1)];
        for(size_t i=0;i<seed.ids.size();i++){
            if(lastClear[i]<k)continue;
            XYZ a=prior.local(old[i]),c=current.local(now[i]);
            double travel=sqrt(sq(a.x-c.x)+sq(a.y-c.y)+sq(a.z-c.z));
            // The learner sees the previous grain with the target tool pose.
            // Check all four position/pose combinations, including both crossed
            // combinations, as well as the relative sweep between the samples.
            if(min({separation(a,old[i].r),separation(c,now[i].r),
                    separation(current.local(old[i]),old[i].r),
                    separation(prior.local(now[i]),now[i].r)})<=margin+.5*travel)lastClear[i]=k-1;
        }
    }
    auto ref=goal(slots);
    double cy=cosf(ref.yaw),sy=sinf(ref.yaw);
    // Save only the screened fixed candidates for cross-model intersection.
    // One row per ID, followed by local-axis hold, positive and negative
    // displacements in mm. The archive contains only aggregate statistics.
    ofstream raw(base/(string(model.name)+"-"+to_string(slots)+".bin"),ios::binary);
    raw.exceptions(ios::badbit|ios::failbit);
    for(size_t i=0;i<seed.ids.size();i++){
        auto q=seed.startLocal[i];
        auto r=p[seed.ids[i]].r;
        if(abs(q.x)>.035f||abs(q.z)>.047f||q.y<.005f+r)continue;
        double data[9+3*(endStep+1)]={double(seed.ids[i]),q.x,q.y,q.z,r,double(lastClear[i]),double(distance[i]),
                                      grams(p[seed.ids[i]]),0};
        for(int b=0;b<3;b++){
            auto x=[&](int k){const auto& a=(*paths[b])[k+2][i];return 1000*(cy*a.x-sy*a.z);};
            if(b)data[8]+=(b==1?.5:-.5)*x(0);
            for(int k=0;k<=endStep;k++)data[9+b*(endStep+1)+k]=x(k)-x(0);
        }
        raw.write(reinterpret_cast<const char*>(data),sizeof(data));
    }
    raw.close();
    const char* labels[]={"fixed","clear_to_step","clear_full","height_low","height_mid","height_high",
                          "hops_1_3","hops_4_7","hops_8_plus","unlinked","left","middle","right"};
    for(int k=0;k<=endStep;k++){
        array<Probe,size(labels)> stats{};
        for(size_t i=0;i<seed.ids.size();i++){
            auto q=seed.startLocal[i];
            auto r=p[seed.ids[i]].r;
            // Fixed pre-treatment selection removes the side-wall sweep band.
            if(abs(q.x)>.035f||abs(q.z)>.047f||q.y<.005f+r)continue;
            auto x=[&](const Trajectory& t,int j){
                return 1000*(cy*t[j+2][i].x-sy*t[j+2][i].z);
            };
            auto delta=[&](const Trajectory& t){return x(t,k)-x(t,0);};
            double control=delta(hold),a=delta(pos)-control,b=control-delta(neg);
            double v=0;
            if(k)v=60*((x(pos,k)-x(pos,k-1))-(x(neg,k)-x(neg,k-1)));
            double bias=.5*(x(pos,0)-x(neg,0));
            auto include=[&](int j){stats[j].add(a,b,v,control,bias,grams(p[seed.ids[i]]));};
            include(0);
            if(lastClear[i]>=k)include(1);
            if(lastClear[i]<endStep)continue;
            include(2);
            include(q.y<.011f?3:q.y<.014f?4:5);
            include(distance[i]<0?9:distance[i]<=3?6:distance[i]<=7?7:8);
            include(q.x<-.012f?10:q.x>.012f?12:11);
        }
        for(size_t j=0;j<stats.size();j++)stats[j].save(csv,model.name,slots,k,labels[j]);
        if(k==4||k==12||k==24){
            auto& m=stats[2];
            cout<<"  step "<<k<<" fixed "<<stats[0].odd.size()<<" clear now "<<stats[1].odd.size()
                <<" clear full "<<m.odd.size()<<" mean mm "<<(m.plus+m.minus)*.5/max<size_t>(1,m.odd.size())<<endl;
        }
    }
    csv.flush();
}
}
int wmain(int argc,wchar_t** argv)try{
    require(argc==4,"Transmission.exe APPROACHES FRESH_OUTPUT prior|new");
    Path root=filesystem::absolute(argv[1]),dest=filesystem::absolute(argv[2]);
    wstring mode=argv[3];
    require(mode==L"prior"||mode==L"new","Unknown mode");
    require(filesystem::create_directories(dest),"Choose fresh output folder");
    Observations obs(root/models[0].folder/"Bed.bin");
    Seed seed(obs.bed);
    vector<int> selected=mode==L"new"?vector<int>{10}:vector<int>{0,1};
    for(int i:selected)sandbox(root,dest,models[i],obs.bed);
    GPU gpu;
    ofstream csv(dest/"transmission.csv");
    csv.exceptions(ios::badbit|ios::failbit);
    csv<<setprecision(13)<<"model,slats,step,seconds,stroke_mm,cohort,ids,mass_g,positive_minus_hold_mm,"
        "hold_minus_negative_mm,odd_mm,median_odd_mm,mass_mean_mm,odd_mm_s,hold_rms_mm,"
        "initial_pair_rms_mm,forward_fraction,reverse_fraction,bidirectional_fraction\n";
    for(int i:selected)for(int slats:{12,21})paired(dest,gpu,obs,seed,models[i],slats,csv);
    csv.close();cout<<"PASS matched pulse runs"<<endl;
    return 0;
}catch(const exception& e){cerr<<e.what()<<endl;return 1;}
