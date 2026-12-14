// Interactive DLL integration test. Only the public API and the two D3D11
// display buffers are used. GPU readbacks here are diagnostic, never timed.
#define wmain archived_benchmark_entry
#include "../../05-TRACE/Benchmark/Bench.cpp"
#undef wmain
#include <array>

namespace {
using Start = array<float,8>;  // xyz, radius, velocity xyz, reserved
constexpr float radius=.032f;
constexpr Pose raised{.085f,.16f,.012f,0.f,0.f,12};
constexpr int warmup[]={0,1,2,3,8,10};
constexpr int batch[]={8,9,7,10,6,8};

struct Test {
    GPU gpu;
    Observations obs;
    unique_ptr<remove_pointer_t<HMODULE>,decltype(&FreeLibrary)> lib;
    ComPtr<ID3D11Buffer> display,staging;
    unique_ptr<void,Plugin::Destroy> world{nullptr,nullptr};
    Plugin::Draw draw;
    decltype(Plugin::queue) queue;
    void* (*queueBall)(void*,const float*,int);
    uint64_t (*samples)(void*);
    int ticks=0,inspections=0;
    unsigned escaped=0,tall=0,buried=0;
    float highest=0.f;
    template<class F> F bind(const char* name){
        auto addr=GetProcAddress(lib.get(),name);
        require(addr!=nullptr,string("Missing DLL export ")+name);
        return reinterpret_cast<F>(addr);
    }
    explicit Test(const Path& dir)
      :obs(dir/"Bed.bin"),lib(LoadLibraryW((dir/"Impact13.dll").c_str()),FreeLibrary) {
        require(bool(lib),"Cannot load Impact13.dll");
        draw=reinterpret_cast<Plugin::Draw>(bind<void*(*)()>("Callback")());
        require(draw!=nullptr,"No D3D11 callback");
        queue=bind<decltype(queue)>("Queue");
        queueBall=bind<decltype(queueBall)>("QueueBall");
        samples=bind<decltype(samples)>("Samples");
        auto open=bind<decltype(Plugin::open)>("Open");
        auto destroy=bind<Plugin::Destroy>("Destroy");
        world={open(gpu.output.Get(),dir.c_str()),destroy};
        if(!world)throw runtime_error(bind<const char*(*)()>("Error")());
        D3D11_BUFFER_DESC d{};
        d.ByteWidth=d.StructureByteStride=sizeof(Grain);
        d.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
        d.BindFlags=D3D11_BIND_SHADER_RESOURCE|D3D11_BIND_UNORDERED_ACCESS;
        const Grain zero{};
        D3D11_SUBRESOURCE_DATA data{&zero,0,0};
        check(gpu.dev->CreateBuffer(&d,&data,&display),"Sphere buffer");
        d={};d.ByteWidth=sizeof(Grain);d.Usage=D3D11_USAGE_STAGING;d.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
        check(gpu.dev->CreateBuffer(&d,nullptr,&staging),"Sphere staging");
        auto attach=bind<int(*)(void*,ID3D11Buffer*)>("AttachBall");
        require(attach(world.get(),display.Get())==1,"AttachBall failed");
    }

    Grain advance(int dt,const Start* start=nullptr,const Pose* scoop=nullptr){
        auto packet=scoop?queue(world.get(),scoop,dt):
            queueBall(world.get(),start?start->data():nullptr,dt);
        require(packet!=nullptr,"Queue failed");
        draw(1,packet);
        ticks+=dt;
        require(samples(world.get())==uint64_t(ticks)*5/6,"400 Hz phase changed");
        gpu.ctx->CopyResource(staging.Get(),display.Get());
        D3D11_MAPPED_SUBRESOURCE m{};
        check(gpu.ctx->Map(staging.Get(),0,D3D11_MAP_READ,0,&m),"Sphere readback");
        Grain sphere{};
        memcpy(&sphere,m.pData,sizeof sphere);
        gpu.ctx->Unmap(staging.Get(),0);
        require(isfinite(sphere.x)&&isfinite(sphere.y)&&isfinite(sphere.z)&&
                (sphere.r==0 || abs(sphere.r-radius)<1e-6f),"Invalid display sphere");
        if(sphere.r && abs(sphere.x)<.21f && abs(sphere.z)<.14f && sphere.y<radius-.001f)++buried;
        return sphere;
    }

    unsigned audit(const string& tag,Grain ball){
        gpu.read(obs.p);
        ++inspections;
        double mass=0,peak=0,overlap=0,leak=0,peakMotion=0;
        unsigned moved=0,floor=0,wall=0,over=0,above75=0,inner=0,highID=0;
        for(unsigned i=0;i<N;++i){
            auto &g=obs.p[i],&old=obs.bed[i];
            require(isfinite(g.x)&&isfinite(g.y)&&isfinite(g.z)&&g.r==old.r,"Invalid grain position or radius");
            const double r=g.r;
            mass+=1600.*4.*3.141592653589793/3*r*r*r;
            if(g.y>peak){peak=g.y;highID=i;}
            double dx=max(0.,abs(double(g.x))-.218),dz=max(0.,abs(double(g.z))-.143);
            double side=sqrt(dx*dx+dz*dz)+r-.032;
            floor+=r-g.y>1.e-6;
            wall+=side>1.e-6;
            leak=max(leak,max(r-g.y,side));
            double d2=dist(g,old);
            moved+=d2>1.e-6;
            peakMotion=max(peakMotion,d2);
            over+=g.y>.5f;
            above75+=g.y>.075f;
            if(ball.r>0){
                double depth=ball.r+r-sqrt(dist(g,ball));
                overlap=max(overlap,depth);
                inner+=depth>r;
            }
        }
        require(abs(mass-8.35780687692)<1.e-7,"Total mass changed");
        escaped+=floor+wall;
        tall+=over;
        highest=max(highest,float(peak));
        cout<<tag<<" tick="<<ticks<<" xyz_mm="<<1000*ball.x<<','<<1000*ball.y<<','<<1000*ball.z
            <<" floor="<<floor<<" wall="<<wall<<" max_leak_um="<<leak*1e6
            <<" above75="<<above75<<" above500="<<over<<" top_mm="<<1000*peak<<" top_id="<<highID
            <<" moved1mm="<<moved<<" max_move_mm="<<1000*sqrt(peakMotion)
            <<" sphere_inside="<<inner<<" max_depth_mm="<<1000*overlap<<endl;
        return moved;
    }

    void toggle(){
        gpu.read(obs.previous);
        advance(0,nullptr,&raised);
        gpu.read(obs.p);
        require(memcmp(obs.previous.data(),obs.p.data(),bytes)==0,"Scoop toggle reset or advanced the bed");
        require(advance(8,nullptr,&raised).r==0,"Sphere remained in scoop mode");
        require(advance(8).r==0,"Old sphere reappeared after toggle");
    }

    // Undisturbed beds also relax. Contrast positions for the same IDs at
    // the same simulation time and do not count background movement as impact.
    unsigned difference(const Test& control,bool local) const{
        require(ticks==control.ticks,"Mismatched control time");
        unsigned n=0;
        for(unsigned i=0;i<N;++i){
            auto& original=obs.bed[i];
            if(local && sq(original.x)+sq(original.z)>sq(.05))continue;
            n+=dist(obs.p[i],control.obs.p[i])>sq(.001);
        }
        cout<<"paired tick="<<ticks<<" scope="<<(local?"central50mm":"whole")
            <<" delta_over1mm="<<n<<endl;
        return n;
    }
    void impact(const string& name,const Start& initial,int frames,bool detailed,Test* control=nullptr){
        Grain p=advance(6,&initial);
        require(p.r>0 && dist(p,{initial[0],initial[1],initial[2],radius})<sq(.055),
                "Ball did not start at requested location");
        float low=p.y,high=p.y;
        // Mix small and large input batches, including fractional 400 Hz intervals.
        for(int i=0;i<frames;++i){
            p=advance(batch[i%size(batch)]);
            if(p.r){low=min(low,p.y);high=max(high,p.y);}
            if(detailed && (i==5 || i==8 || i==10 || i==14))
                audit(name+"-"+to_string(i+1),p);
        }
        audit(name,p);
        cout<<name<<" centre_y_range_mm="<<1000*low<<".."<<1000*high<<endl;
        if(control){
            control->advance(6,nullptr,&raised);
            for(int i=0;i<frames;++i)control->advance(batch[i%size(batch)],nullptr,&raised);
            control->audit("raised-control",{});
            require(low<.08f,"Sphere did not reach bed");
            require(difference(*control,true)>100,"No significant central response relative to control");
        }
    }
    void run(int reuse,const Path& dir){
        cout<<fixed<<setprecision(4);
        // A zero-time pose inside the bed must leave no phantom scoop when hidden.
        Pose low{0,.021f,0,0,0,12};
        advance(0,nullptr,&low);
        obs.read(gpu,0);
        for(int dt:warmup)require(advance(dt).r==0,"Phantom ball at startup");
        audit("empty",{});
        {
            Test control(dir);
            for(int dt:warmup)control.advance(dt,nullptr,&raised);
            control.audit("raised-control",{});
            // Allow small variations in parallel neighbour reduction order.
            require(difference(control,false)<=32,"Unexpected response to a hidden tool");
            impact("vertical",{0,.29f,0,radius,0,-.85f,0,0},30,true,&control);
            require(!control.escaped&&!control.tall,"Invalid control bed");
        }
        toggle();
        impact("oblique",{-.155f,.209f,.10f,radius,.86f,-.62f,-.44f,0},24,true);
        impact("rim",{.309f,.146f,.02f,radius,-1.16f,-.13f,0,0},21,true);
        toggle();
        // Reuse the same output buffer and simulation. Replace a moving ball
        // without switching tools or recreating the world between impacts.
        for(int k=0;k<reuse;++k){
            float a=2.3999632f*k,x=cosf(a),z=sinf(a);
            impact("repeat-"+to_string(k),{.176f*x,.215f,.112f*z,radius,-.54f*x,-.92f,-.38f*z,0},15,false);
            if(k%4==3)toggle();
        }
        toggle();
        audit("finish",{});
        check(gpu.dev->GetDeviceRemovedReason(),"GPU lost");
        cout<<inspections<<" full readbacks, "<<N<<" grain IDs, "<<3+reuse<<" impacts, "
            <<samples(world.get())<<" samples, max height mm "<<highest*1000
            <<", tray leaks "<<escaped<<", over 500 mm "<<tall<<", sphere floor failures "<<buried<<endl;
        require(!escaped&&!tall&&!buried,"Tray or height check failed");
    }
};
}
int wmain(int argc,wchar_t** argv)try{
    require(argc==2||argc==3,"Usage Verify.exe APPROACHES [reuse-count]");
    int reuse=argc>2?stoi(argv[2]):12;
    require(reuse>=0,"Invalid reuse count");
    const auto dir=filesystem::absolute(argv[1])/"16-EXAMM-13";
    Test test(dir);
    test.run(reuse,dir);
    cout<<"PASS interactive sphere and scoop"<<endl;
    return 0;
}catch(const exception& e){cerr<<"FAIL "<<e.what()<<endl;return 1;}
