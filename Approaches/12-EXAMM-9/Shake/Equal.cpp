// Equal starting load independent of the solver's excavation efficiency.
#define SIFT_TRIAL_LIBRARY
#include "../Check/Trial.cpp"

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
    bool slat(XYZ q)const{
        return abs(q.z)>.0025f&&abs(q.z)<.052f&&abs(q.x-rail(q.x))<.0015f;
    }
    bool clear(XYZ q,float r)const{
        // A conservative subset inside the basket footprint, clear of the outer rails.
        if(abs(q.x)>.050f||abs(q.z)>.049f)return false;
        float dy=max({0.f,q.y,-.003f-q.y});
        float side=max(0.f,abs(q.x-rail(q.x))-.0015f);
        float brace=max(0.f,abs(q.z)-.0025f);
        return sq(dy)+sq(min(side,brace))>sq(double(r)+.0002);
    }
};
Pose goal(int slats){
    Pose p{.085f,.092f,.012f,.22f,-.15f,slats};
    for(int i=0;i<101;i++)moveTool(p,i);
    return p;
}
Pose start(int slats){auto p=goal(slats);p.y-=.0025f;return p;}
double grams(Grain a){return 1600000.*4.*3.141592653589793/3.*a.r*a.r*a.r;}
struct Load {
    vector<unsigned> ids;
    double mass=0;
    explicit Load(vector<Grain>& bed){
        Transform f(start(12));
        double total=0;
        for(unsigned i=0;i<N;i++){
            auto& a=bed[i];
            total+=grams(a);
            if(abs(a.x)>.050f||abs(a.z)>.050f||a.y-a.r<.045f)continue;
            a=f.world(a.x,a.y-.045f,a.z,a.r);
            require(a.y>.075f && f.local(a).y>=a.r-1.e-7f,"Seed crosses basket floor");
            ids.push_back(i);mass+=grams(a);
        }
        require(ids.size()==10316 && abs(total-8357.80687692)<.0001,"Unexpected seed");
        cout<<"Equal load "<<ids.size()<<" IDs, "<<setprecision(12)<<mass<<" g, total "<<total<<" g"<<endl;
    }
};
void sandbox(const Path& assets,const Path& out,const Arm& m,const vector<Grain>& p){
    Path dest=out/m.folder;
    require(filesystem::create_directory(dest),"Need new isolated folder");
    for(auto& e:filesystem::directory_iterator(assets/m.folder)){
        auto path=e.path();
        if(!e.is_regular_file()||path.extension()==".meta"||path.filename()=="Bed.bin")continue;
        filesystem::copy_file(path,dest/path.filename());
    }
    ofstream seed(dest/"Bed.bin",ios::binary);
    seed.exceptions(ios::badbit|ios::failbit);
    seed.write(reinterpret_cast<const char*>(p.data()),bytes);seed.close();
}

// A geometric isolation test only. Use all particles near the height threshold.
struct Neighbourhood {
    vector<int> head,link;
    Neighbourhood():head(65536),link(N){}
    static int cell(float x){return int(floor(x/.004f));}
    static int address(int x,int y,int z){return (x+y*139+z*7001)&65535;}
    void index(unsigned i,Grain p){
        int& v=head[address(cell(p.x),cell(p.y),cell(p.z))];
        link[i]=v;v=int(i);
    }
    bool isolated(unsigned i,const vector<Grain>& p)const{
        auto a=p[i];
        int x=cell(a.x),y=cell(a.y),z=cell(a.z);
        for(int u=x-1;u<=x+1;u++)for(int v=y-1;v<=y+1;v++)for(int w=z-1;w<=z+1;w++)
            for(int j=head[address(u,v,w)];j>=0;j=link[j])
                if(unsigned(j)!=i&&dist(a,p[j])<=sq(double(a.r)+p[j].r+.0002))return false;
        return true;
    }
};

[[maybe_unused]] void trial(Path base,GPU& gpu,Observations& obs,const Load& load,const Arm& m,int slats,bool shaking,ostream& csv){
    Pose fixed=goal(slats),prev=start(slats);
    Session scene(base,gpu,m,prev);
    validateBed(gpu,obs,0);
    auto& p=scene.pose;
    Neighbourhood grid;
    vector<unsigned char> streak(N);
    float clock=0;
    for(int frame=-1;frame<=150;frame++){
        if(!frame)p=fixed;
        if(frame>0){
            float tx=fixed.x,tz=fixed.z;
            if(shaking&&frame<=120){
                clock+=8/480.f;
                tx+=.009f*sinf(clock*33);tz+=.004f*sinf(clock*24);
            }
            float dx=tx-p.x,dz=tz-p.z;
            float k=min(1.f,(.29f*(8/480.f))/max(1.e-10f,sqrtf(dx*dx+dz*dz)));
            p.x+=dx*k;p.z+=dz*k;
        }
        if(frame>=0){scene.drive(8);gpu.read(obs.p);}
        Transform now(p),old(prev);
        fill(grid.head.begin(),grid.head.end(),-1);
        unsigned leaks=0,high=0;
        for(unsigned i=0;i<N;i++){
            const auto& a=obs.p[i];
            if(!isfinite(a.x+a.y+a.z)||a.r!=obs.bed[i].r || abs(a.x)>10 || abs(a.z)>10 || abs(a.y)>10)
                throw runtime_error("Invalid output ID "+to_string(i));
            if(a.y>.071f)grid.index(i,a);
            high+=a.y>.075f;
            if(a.y<a.r-.000001f || sq(max(0.,abs(double(a.x))-.218))+sq(max(0.,abs(double(a.z))-.143))>
                sq(.032001-a.r))++leaks;
        }
        unsigned basket=0,slat=0,across=0,isolated=0,stalled=0,persistent=0,still=0,raised=0;
        double mass=0,air=0;
        for(auto i:load.ids){
            auto a=obs.p[i],b=obs.previous[i];auto q=now.local(a);
            if(frame>=0&&q.y<-.003f){
                auto prevQ=old.local(b);
                if(prevQ.y>=0){
                    float t=(prevQ.y+.0015f)/(prevQ.y-q.y);
                    XYZ through{prevQ.x+t*(q.x-prevQ.x),-.0015f,prevQ.z+t*(q.z-prevQ.z)};
                    across+=now.slat(through);
                }
            }
            if(a.y<=.075f){streak[i]=0;continue;}
            ++raised;air+=grams(a);
            if(q.y>-.003f&&q.y<0&&now.slat(q))++slat;
            if(abs(q.x)<=.053f&&abs(q.z)<=.064f&&q.y>=0&&q.y<=.050f){++basket;mass+=grams(a);}
            bool stopped=frame>=0&&dist(a,b)<1.e-12;
            still+=stopped;
            bool loose=now.clear(q,a.r)&&grid.isolated(i,obs.p);
            isolated+=loose;stalled+=loose&&stopped;
            streak[i]=loose&&stopped?streak[i]+1:0;
            persistent+=streak[i]>=5;
        }
        if(frame<0)require(basket==load.ids.size()&&abs(mass-load.mass)<1e-6&&!slat,"Unequal initial load");
        csv<<m.name<<','<<slats<<','<<shaking<<','<<frame<<','<<1000*p.x<<','<<1000*p.y<<','<<1000*p.z<<','
           <<load.ids.size()<<','<<load.mass<<','<<high<<','<<raised<<','<<air<<','<<basket<<','<<mass<<','
           <<mass/load.mass<<','<<slat<<','<<across<<','<<leaks<<','<<still<<','<<isolated<<','<<stalled<<',';
        if(isolated&&frame>=0)csv<<double(stalled)/isolated;
        csv<<','<<persistent<<'\n';
        if(frame==0||frame==120||frame==150)cout<<m.name<<" slats "<<slats<<" shake "<<shaking<<" frame "<<frame
           <<" held "<<mass<<" g, above "<<raised<<", embedded "<<slat<<", isolated still "<<persistent<<endl;
        prev=p;
        obs.previous.swap(obs.p);
    }
    check(gpu.dev->GetDeviceRemovedReason(),"Device lost");
    csv.flush();
}
}
#ifndef SIFT_EQUAL_LIBRARY
int wmain(int argc,wchar_t** argv)try{
    require(argc==4,"Equal.exe APPROACHES FRESH_OUTPUT prior|new|prepare");
    Path root=filesystem::absolute(argv[1]),dest=filesystem::absolute(argv[2]);
    wstring mode=argv[3];
    require(mode==L"prior"||mode==L"new"||mode==L"prepare","Unknown mode");
    require(filesystem::create_directories(dest),"Choose a fresh output folder");
    Observations obs(root/models[0].folder/"Bed.bin");
    Load load(obs.bed);
    ofstream ids(dest/"ids.csv");
    ids.exceptions(ios::badbit|ios::failbit);
    ids<<"id,x_m,y_m,z_m,r_m\n"<<setprecision(10);
    for(auto i:load.ids){
        auto a=obs.bed[i];
        ids<<i<<','<<a.x<<','<<a.y<<','<<a.z<<','<<a.r<<'\n';
    }
    ids.close();
    vector<int> selected=mode==L"new"?vector<int>{10}:vector<int>{0,1};
    for(int i:selected)sandbox(root,dest,models[i],obs.bed);
    if(mode==L"prepare")return 0;
    GPU gpu;
    ofstream csv(dest/"equal.csv");
    csv.exceptions(ios::badbit|ios::failbit);
    csv<<setprecision(13)<<"model,slats,shake,frame,x_mm,y_mm,z_mm,cohort,initial_g,above75,cohort_above75,elevated_g,"
          "in_basket,mass_g,held_fraction,slat_centres,crossings,tray_leaks,still_1um,isolated,isolated_still,"
          "isolated_still_fraction,isolated_still_5\n";
    for(int i:selected)for(int slats:{12,21})for(bool shake:{false,true})
        trial(dest,gpu,obs,load,models[i],slats,shake,csv);
    csv.close();
    cout<<"PASS "<<selected.size()*4<<" matched strokes"<<endl;
    return 0;
}catch(const exception& e){cerr<<e.what()<<endl;return 1;}
#endif
