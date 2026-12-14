// ABI-level regression. Readback is outside normal play and is not timed.
#define wmain archived_check
#include "../05-TRACE/Benchmark/Bench.cpp"
#undef wmain
#include <array>
namespace {
constexpr struct {const char* name;const char* folder;} cases[]={
    {"Grain","02-Grain"},
    {"EXAMM","03-EXAMM"},
    {"EXAMM2","04-EXAMM-2"},
    {"TRACE","05-TRACE"},
    {"EXAMM3","06-EXAMM-3"},
    {"EXAMM4","07-EXAMM-4"},
    {"EXAMM5","08-EXAMM-5"},
    {"EXAMM6","09-EXAMM-6"},
    {"EXAMM7","10-EXAMM-7"},
    {"EXAMM8","11-EXAMM-8"},
    {"EXAMM9","12-EXAMM-9"},
    {"EXAMM10","13-EXAMM-10"},
    {"EXAMM11","14-EXAMM-11"},
    {"EXAMM12","15-EXAMM-12"},
};
using Shot=array<float,8>;
constexpr Pose raised{0,.16f,0,0,0,12};
constexpr Shot first{0,.139f,0,.032f,0,-1.f,0,0};
constexpr Shot second{-.105f,.16f,.06f,.032f,.55f,-1.f,-.35f,0};

struct Test {
    GPU& gpu;
    Path dir;
    unique_ptr<remove_pointer_t<HMODULE>,decltype(&FreeLibrary)> library;
    ComPtr<ID3D11Buffer> display,readback;
    unique_ptr<void,Plugin::Destroy> world{nullptr,nullptr};
    Plugin::Draw draw;
    decltype(Plugin::queue) scoop;
    void* (*ball)(void*,const float*,int);
    template<class F> F bind(const char* name){
        auto f=GetProcAddress(library.get(),name);
        require(f!=nullptr,string("Missing export ")+name);
        return reinterpret_cast<F>(f);
    }
    explicit Test(GPU& g,const Path& root,int scene,int variant):
        gpu(g),dir(root/cases[scene-2].folder),
        library(LoadLibraryW((dir/(string(cases[scene-2].name)+"Impact.dll")).c_str()),FreeLibrary){
        require(bool(library),"Library failed to load");
        draw=reinterpret_cast<Plugin::Draw>(bind<void*(*)()>("Callback")());
        require(draw!=nullptr,"Null render callback");
        scoop=bind<decltype(scoop)>("Queue");
        ball=bind<decltype(ball)>("QueueBall");
        auto open=bind<decltype(Plugin::open)>("Open");
        auto destroy=bind<Plugin::Destroy>("Destroy");
        using Variant=void*(*)(ID3D11Buffer*,const wchar_t*,uint32_t);
        auto out=gpu.output.Get();
        world={variant<0?open(out,dir.c_str()):bind<Variant>("OpenVariant")(out,dir.c_str(),variant),destroy};
        if(!world)throw runtime_error(bind<const char*(*)()>("Error")());
        D3D11_BUFFER_DESC desc{};
        desc.ByteWidth=desc.StructureByteStride=16;
        desc.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
        desc.BindFlags=D3D11_BIND_SHADER_RESOURCE|D3D11_BIND_UNORDERED_ACCESS;
        Grain initial{};
        D3D11_SUBRESOURCE_DATA seed{&initial,0,0};
        check(gpu.dev->CreateBuffer(&desc,&seed,&display),"Sphere display");
        desc={};desc.ByteWidth=16;desc.Usage=D3D11_USAGE_STAGING;desc.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
        check(gpu.dev->CreateBuffer(&desc,nullptr,&readback),"Sphere readback");
        auto attach=bind<int(*)(void*,ID3D11Buffer*)>("AttachBall");
        require(attach(world.get(),display.Get())==1,"Cannot attach sphere");
        step(false,0);
    }
    Grain step(bool useBall,int ticks,const Shot* shot=nullptr){
        auto event=useBall?ball(world.get(),shot?shot->data():nullptr,ticks):scoop(world.get(),&raised,ticks);
        require(event!=nullptr,"Null simulation packet");
        draw(1,event);
        gpu.ctx->CopyResource(readback.Get(),display.Get());
        D3D11_MAPPED_SUBRESOURCE mapped{};
        check(gpu.ctx->Map(readback.Get(),0,D3D11_MAP_READ,0,&mapped),"Sphere state");
        Grain p{};
        memcpy(&p,mapped.pData,16);
        gpu.ctx->Unmap(readback.Get(),0);
        require(isfinite(p.x+p.y+p.z) && (p.r==0 || p.r==.032f),"Invalid sphere state");
        return p;
    }
};
void run(GPU& gpu,const Path& root,int scene,int variant){
    cout<<cases[scene-2].name<<" variant="<<variant<<flush;
    Observations o(root/"02-Grain"/"Bed.bin");
    vector<Grain> control(N);
    {
        Test a(gpu,root,scene,variant);
        for(int i=0;i<8;i++)a.step(false,8);
        gpu.read(control);
    }
    Test t(gpu,root,scene,variant);
    require(t.step(true,0).r==0,"Unexpected initial sphere");
    gpu.read(o.previous);
    require(memcmp(o.previous.data(),o.bed.data(),bytes)==0,"Seed changed on toggle");
    Grain p=t.step(true,8,&first);
    require(p.r>0 && p.y<first[1] && p.y>.10f,"Vertical launch failed");
    for(int i=1;i<8;i++)p=t.step(true,8);
    require(p.r>0 && p.y<.09f && p.y>=p.r-.00001f,"No sphere contact");
    gpu.read(o.previous);
    require(t.step(false,0).r==0,"Old sphere at paused toggle");
    gpu.read(o.p);
    require(memcmp(o.previous.data(),o.p.data(),bytes)==0,"Toggle changed the bed");
    unsigned moved=0,interior=0;
    double leak=0;
    auto inspect=[&](bool compare){
        double kg=0;
        for(unsigned i=0;i<N;i++){
            auto g=o.p[i];auto b=o.bed[i];
            require(g.r==b.r && isfinite(g.x+g.y+g.z),"Invalid grain");
            kg+=1600.*4.*3.141592653589793/3*g.r*g.r*g.r;
            double side=hypot(max(0.,abs(g.x)-.218),max(0.,abs(g.z)-.143));
            leak=max({leak,side+g.r-.032,double(g.r)-g.y});
            if(compare){
                moved+=sq(b.x)+sq(b.z)<sq(.05) && dist(control[i],g)>sq(.001);
                interior+=dist(g,p)<sq(p.r);
            }
        }
        require(abs(kg-8.35780687692)<1.e-7,"Mass changed");
    };
    inspect(true);
    require(interior==0,"Grain centres trapped under the sphere");
    require(moved>100,"No localized response to impact");
    t.step(false,8);
    require(t.step(true,8).r==0,"Stale sphere after returning");
    require(t.step(true,8,&second).x<-.08f,"Oblique launch failed");
    for(int i=0;i<7;i++)t.step(true,8);
    gpu.read(o.p);inspect(false);
    require(t.step(true,8,&first).y>.1f,"Replacement failed");
    require(t.step(false,0).r==0,"Stale sphere after repeated shot");
    check(gpu.dev->GetDeviceRemovedReason(),"GPU unavailable");
    cout<<" moved1mm="<<moved<<" ball_y_mm="<<p.y*1000<<" centre_inside="<<interior
        <<" max_tray_penetration_um="<<leak*1.e6<<" PASS"<<endl;
}
}
int wmain(int argc,wchar_t** argv)try{
    require(argc==2 || argc==3,"Verify.exe APPROACHES [2..15]");
    auto root=filesystem::absolute(argv[1]);
    int start=argc>2?stoi(argv[2]):2,end=argc>2?start:15;
    require(start>=2 && end<=15,"Unknown scene");
    GPU gpu;
    int failures=0;
    for(int i=start;i<=end;i++){
        for(int variant=(i==13?0:-1);variant<=(i==13?2:-1);++variant){
            try{run(gpu,root,i,variant);}
            catch(const exception& e){++failures;cerr<<" FAIL "<<e.what()<<endl;}
        }
    }
    require(!failures,"One or more interactive variants failed");
    cout<<"PASS archived sphere integrations"<<endl;
    return 0;
}catch(const exception& e){cerr<<"FAIL "<<e.what()<<endl;return 1;}
