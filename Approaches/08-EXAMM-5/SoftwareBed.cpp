// Offline WARP smoke for the shipping DLL. This uses the Windows CPU
// implementation of Direct3D 11, never the hardware driver or GPU timer.
#define wmain unusedArchivedTest
#include "../05-TRACE/Benchmark/Bench.cpp"
#undef wmain
#undef near
#define Grain SampleGrain
#define main archivedScan
#include "../04-EXAMM-2/Dense3D/Geometry.cpp"
#undef main
#undef Grain

int wmain(int argc,wchar_t** argv)try{
    require(argc==2||(argc==3 && wstring(argv[2])==L"--compare"),"SoftwareBed.exe path/to/StreamingAssets/Approaches [--compare]");
    SetPriorityClass(GetCurrentProcess(),IDLE_PRIORITY_CLASS);
    DWORD_PTR allowed,systemMask;
    if(GetProcessAffinityMask(GetCurrentProcess(),&allowed,&systemMask)){
        DWORD_PTR last=1;
        while(allowed>>1){allowed>>=1;last<<=1;}
        SetProcessAffinityMask(GetCurrentProcess(),last);
    }
    MEMORYSTATUSEX ram{};ram.dwLength=sizeof(ram);
    require(GlobalMemoryStatusEx(&ram)&&ram.ullAvailPhys>=8ull*1024*1024*1024,"Insufficient free RAM for offline smoke");
    Path root=filesystem::absolute(argv[1]);
    const Arm variants[]={
        {"EXAMM5","08-EXAMM-5","EXAMM5.dll",1},
        {"Reload","08-EXAMM-5","EXAMM5.dll",1},
        {"Analytic","08-EXAMM-5","EXAMM5.dll",1},
        {"Unsplit","08-EXAMM-5","EXAMM5.dll",0},
        {"EXAMM4","07-EXAMM-4","EXAMM4.dll",-1},
        {"TRACE-Auto","05-TRACE","TRACE.dll",1}
    };
    ComPtr<ID3D11Device> dev;
    ComPtr<ID3D11DeviceContext> ctx;
    check(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_WARP,nullptr,0,nullptr,0,D3D11_SDK_VERSION,&dev,nullptr,&ctx),"WARP");
    D3D11_BUFFER_DESC d{};
    ComPtr<ID3D11Buffer> output,staging;
    d.ByteWidth=bytes;d.StructureByteStride=sizeof(Grain);
    d.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
    d.BindFlags=D3D11_BIND_UNORDERED_ACCESS|D3D11_BIND_SHADER_RESOURCE;
    check(dev->CreateBuffer(&d,nullptr,&output),"CPU array");
    d={};d.ByteWidth=bytes;d.Usage=D3D11_USAGE_STAGING;d.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
    check(dev->CreateBuffer(&d,nullptr,&staging),"WARP staging");
    vector<Grain> bed(N);
    ifstream f(root/"04-EXAMM-2/Bed.bin",ios::binary);
    require(bool(f.read(reinterpret_cast<char*>(bed.data()),bytes)),"Missing bed");
    cout<<"model,grains,moved,passes,samples,evaluations,retained,overflow,pairs,mean_um,p99_um,severe"<<endl;
    for(int trial=0;trial<(argc==3?6:2);trial++){
        const auto& arm=variants[trial];
        Plugin api(root,arm);
        Bed snapshot(N);
        unique_ptr<void,Plugin::Destroy> scene(api.open(output.Get(),api.dir.c_str()),api.destroy);
        if(!scene)throw runtime_error(api.bind<const char*(*)()>("Error")());
        const auto read=[&](bool initial){
            ctx->CopyResource(staging.Get(),output.Get());
            D3D11_MAPPED_SUBRESOURCE m{};
            check(ctx->Map(staging.Get(),0,D3D11_MAP_READ,0,&m),"WARP readback");
            auto p=static_cast<const Grain*>(m.pData);
            if(initial)require(memcmp(p,bed.data(),bytes)==0,"Bed changed before stepping");
            unsigned moved=0;
            for(unsigned i=0;i<N;++i){
                require(isfinite(p[i].x+p[i].y+p[i].z)&&p[i].r==bed[i].r,"Invalid grain or radius");
                moved+=memcmp(p+i,&bed[i],sizeof(Grain))!=0;
            }
            static_assert(sizeof(SampleGrain)==sizeof(Grain));
            if(!initial)memcpy(snapshot.data(),p,bytes);
            ctx->Unmap(staging.Get(),0);
            return moved;
        };
        Pose p{.04f,.052f,0,.09f,.02f,12};
        api.drive(scene.get(),p,0);read(true);
        Telemetry t{};ContactStats c{};
        api.status(scene.get(),&t);api.contacts(scene.get(),&c);
        require(!t.passes&&!t.samples&&!c.evaluations,"Stale counters");
        if(trial==1)continue;
        if(api.substeps)api.substeps(scene.get(),arm.policy);
        if(trial<4)api.bind<void(*)(void*,int)>("Learned")(scene.get(),trial==2?0:1);
        p.z+=.002f;p.y-=.002f;
        api.drive(scene.get(),p,8);
        unsigned moved=read(false);
        api.drive(scene.get(),p,0);
        api.status(scene.get(),&t);api.contacts(scene.get(),&c);
        vector<float> depths;
        unsigned severe=0;
        double sum=0;
        Grid(snapshot).overlaps([&](Id,Id,double depth,double rr){
            depths.push_back(float(depth*1.e6));sum+=depth*1.e6;severe+=depth>.5*rr;
        });
        require(!depths.empty(),"No contacts");
        auto p99=depths.begin()+(depths.size()*99+99)/100-1;
        nth_element(depths.begin(),p99,depths.end());
        cout<<arm.name<<','<<N<<','<<moved<<','<<t.passes<<','<<t.samples<<','<<c.evaluations<<','<<c.retained
            <<','<<c.overflow<<','<<depths.size()<<','<<sum/depths.size()<<','<<*p99<<','<<severe<<endl;
        require(moved>0 && (arm.policy<0||t.passes==unsigned(8*arm.policy)) && t.samples==1 && !t.dropped && c.evaluations && c.retained &&
                c.retained<=c.evaluations && !c.overflow,"Unexpected step/counter result");
    }
    check(dev->GetDeviceRemovedReason(),"WARP device");
    cerr<<"PASS full-size DLL, one moving-scoop frame and fresh reload on CPU"<<endl;
    return 0;
}catch(const exception& e){cerr<<"WARP bed failed: "<<e.what()<<endl;return 1;}
