#pragma once
#include <d3dcompiler.h>
#include "../../12-EXAMM-9/Check/TrialShader.h"

namespace {
struct Reading {
    uint32_t invalid=0, pairs=0, severe=0;
    float depth=0, fraction=0;
    uint32_t floor=0, side=0, leaks=0;
    float intrusion=0;
    uint32_t elevated=0, overflow=0;
};
static_assert(sizeof(Reading)==44);

ComPtr<ID3DBlob> buildAudit(const char* name) {
    ComPtr<ID3DBlob> code,errors;
    auto hr=D3DCompile(auditShader,sizeof(auditShader)-1,"TrialShader.h",nullptr,nullptr,
        name,"cs_5_0",D3DCOMPILE_OPTIMIZATION_LEVEL3|D3DCOMPILE_IEEE_STRICTNESS,0,&code,&errors);
    if(errors)cerr<<static_cast<const char*>(errors->GetBufferPointer())<<endl;
    check(hr,"Audit shader compilation failed");
    return code;
}

struct Monitor {
    ComPtr<ID3D11ShaderResourceView> points,radii;
    ComPtr<ID3D11UnorderedAccessView> heads,links,stats;
    ComPtr<ID3D11Buffer> counters,staging;
    ComPtr<ID3D11ComputeShader> build,inspect;
    Monitor(ID3D11Device* dev,ID3D11Buffer* output,const vector<Grain>& bed){
        D3D11_FEATURE_DATA_DOUBLES caps{};
        check(dev->CheckFeatureSupport(D3D11_FEATURE_DOUBLES,&caps,sizeof(caps)),"Double precision query");
        require(caps.DoublePrecisionFloatShaderOps,"Metric pass requires SM5 double support");
        auto load=[&](const char* name,ComPtr<ID3D11ComputeShader>& target){
            auto code=buildAudit(name);
            check(dev->CreateComputeShader(code->GetBufferPointer(),code->GetBufferSize(),nullptr,&target),
                  "Audit kernel creation failed");
        };
        load("Build",build);load("Inspect",inspect);
        check(dev->CreateShaderResourceView(output,nullptr,&points),"Read-only scene output");
        vector<float> radius(N);
        for(unsigned i=0;i<N;i++)radius[i]=bed[i].r;
        D3D11_BUFFER_DESC d{};
        d.ByteWidth=N*4;d.StructureByteStride=4;
        d.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
        d.BindFlags=D3D11_BIND_SHADER_RESOURCE;
        D3D11_SUBRESOURCE_DATA data{radius.data(),0,0};
        ComPtr<ID3D11Buffer> radiiBuffer;
        check(dev->CreateBuffer(&d,&data,&radiiBuffer),"Expected radii");
        check(dev->CreateShaderResourceView(radiiBuffer.Get(),nullptr,&radii),"Radii view");
        d.BindFlags=D3D11_BIND_UNORDERED_ACCESS;
        auto scratch=[&](unsigned size,ComPtr<ID3D11UnorderedAccessView>& u){
            d.ByteWidth=size;
            ComPtr<ID3D11Buffer> buf;
            check(dev->CreateBuffer(&d,nullptr,&buf),"Monitor allocation");
            check(dev->CreateUnorderedAccessView(buf.Get(),nullptr,&u),"Monitor view");
            return buf;
        };
        scratch(2097152*4,heads);scratch(N*4,links);counters=scratch(sizeof(Reading),stats);
        d={};d.ByteWidth=sizeof(Reading);d.Usage=D3D11_USAGE_STAGING;d.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
        check(dev->CreateBuffer(&d,nullptr,&staging),"Monitor staging");
    }
    Reading read(ID3D11DeviceContext* ctx){
        ID3D11ShaderResourceView* inputs[]={points.Get(),radii.Get()},*clearIn[2]={};
        ID3D11UnorderedAccessView* out[]={heads.Get(),links.Get(),stats.Get()},*clearOut[3]={};
        const UINT zero[4]={};
        ctx->ClearUnorderedAccessViewUint(heads.Get(),zero);
        ctx->ClearUnorderedAccessViewUint(stats.Get(),zero);
        ctx->CSSetShaderResources(0,2,inputs);
        ctx->CSSetUnorderedAccessViews(0,3,out,nullptr);
        ctx->CSSetShader(build.Get(),nullptr,0);ctx->Dispatch((N+255)/256,1,1);
        ctx->CSSetShader(inspect.Get(),nullptr,0);ctx->Dispatch((N+127)/128,1,1);
        ctx->CSSetShader(nullptr,nullptr,0);
        ctx->CSSetUnorderedAccessViews(0,3,clearOut,nullptr);
        ctx->CSSetShaderResources(0,2,clearIn);
        ctx->CopyResource(staging.Get(),counters.Get());
        D3D11_MAPPED_SUBRESOURCE view{};
        check(ctx->Map(staging.Get(),0,D3D11_MAP_READ,0,&view),"Monitor readback");
        Reading result{};
        memcpy(&result,view.pData,sizeof(result));
        ctx->Unmap(staging.Get(),0);
        require(!result.invalid,"Nonfinite, extreme coordinate or radius mismatch");
        require(!result.overflow,"Diagnostic counter overflow");
        return result;
    }
};

// Independent double-precision CPU reference. The grid and pair enumeration
// differ from the monitor and do not consume any of its intermediate buffers.
void compareAudit(const Reading& row,const vector<Grain>& p){
    Grid grid(metricBed(p));
    Count pairs=0,severe=0,above=0,floor=0,side=0,leaks=0;
    double peak=0,frac=0,worst=0;
    grid.overlaps([&](Id,Id,double depth,double span){
        ++pairs;severe+=depth>.5*span;
        peak=max(peak,depth);frac=max(frac,depth/span);
    });
    for(const auto& g:p){
        const double dx=max(0.,abs(double(g.x))-.218),dz=max(0.,abs(double(g.z))-.143);
        const double wall=sqrt(dx*dx+dz*dz)+g.r-.032,bottom=double(g.r)-g.y;
        above+=g.y>.075f;
        floor+=bottom>1.e-6;side+=wall>1.e-6;
        leaks+=max(bottom,wall)>1.e-6;
        worst=max(worst,max(bottom,wall));
    }
    cout<<"CPU check - pairs "<<pairs<<" vs "<<row.pairs<<", severe "<<severe<<" vs "<<row.severe
        <<", leaks "<<leaks<<" vs "<<row.leaks<<", elevated "<<above<<" vs "<<row.elevated<<endl;
    require(pairs==row.pairs&&severe==row.severe&&above==row.elevated&&floor==row.floor
            &&side==row.side&&leaks==row.leaks,"Audit counter mismatch");
    require(abs(row.depth-peak)<1e-8 && abs(row.fraction-frac)<2e-6 && abs(row.intrusion-worst)<1e-7,
            "Audit peak tolerance exceeded");
}

// This path uses only the Microsoft software rasterizer. No DLL is opened.
int softwareCheck(Observations& obs){
    ComPtr<ID3D11Device> dev;
    ComPtr<ID3D11DeviceContext> ctx;
    check(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_WARP,nullptr,0,nullptr,0,D3D11_SDK_VERSION,
                            &dev,nullptr,&ctx),"D3D11 WARP");
    D3D11_BUFFER_DESC desc{};
    desc.ByteWidth=bytes;desc.BindFlags=D3D11_BIND_SHADER_RESOURCE;
    desc.StructureByteStride=16;desc.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
    ComPtr<ID3D11Buffer> output;
    check(dev->CreateBuffer(&desc,nullptr,&output),"Fixture");
    Monitor audit(dev.Get(),output.Get(),obs.bed);
    auto p=obs.bed;
    // Isolate overlaps and tray violations above the original seed surface.
    p[0].x=.252f;p[0].y=.13f;p[0].z=.175f;
    p[1].x=.251f;p[1].y=.13f;p[1].z=.175f;
    p[2].y=-.001f;
    p[3].x=p[4].x=.01f;p[3].z=p[4].z=.01f;p[3].y=p[4].y=.165f;
    p[5].y=.2f;p[5].x=.25f-p[5].r+1.01e-6f;p[5].z=0;
    p[6].y=.2f;p[6].x=.25f-p[6].r+.99e-6f;p[6].z=.03f;
    ctx->UpdateSubresource(output.Get(),0,nullptr,p.data(),0,0);
    const auto row=audit.read(ctx.Get());
    compareAudit(row,p);
    require(row.severe>=1 && row.floor && row.side>=3 && row.fraction>.9999,"Incomplete checker fixture");
    cout<<"PASS software metric fixture"<<endl;
    return 0;
}

Pose between(const Pose& a,const Pose& b,int tick){
    if(tick==8)return b;
    auto blend=[&](float u,float v){return u+(tick*.125f)*(v-u);};
    return {blend(a.x,b.x),blend(a.y,b.y),blend(a.z,b.z),blend(a.pitch,b.pitch),blend(a.yaw,b.yaw),b.slats};
}

int monitor(const Path& root,const Path& out,const wstring& mode,Observations& obs){
    if(mode==L"denseCheck")return softwareCheck(obs);
    bool native=mode==L"denseNative13" || mode==L"denseNative12" || mode==L"denseNative10" || mode==L"denseNative11";
    vector<int> selected;
    if(mode==L"dense" || mode==L"denseGrain")selected.push_back(0);
    if(mode==L"dense" || mode==L"denseTRACE")selected.push_back(1);
    if(mode==L"dense9")selected.push_back(10);
    if(mode==L"dense" || mode==L"dense10" || mode==L"denseNative10")selected.push_back(11);
    if(mode==L"dense" || mode==L"dense11" || mode==L"denseNative11")selected.push_back(12);
    if(mode==L"dense" || mode==L"dense12" || mode==L"denseNative12")selected.push_back(13);
    if(mode==L"dense" || mode==L"dense13" || mode==L"denseNative13")selected.push_back(14);
    require(!selected.empty(),"Unknown dense monitor mode");
    GPU gpu;
    Monitor audit(gpu.dev.Get(),gpu.output.Get(),obs.bed);
    ofstream csv(out/"dense.csv");
    csv.exceptions(ios::badbit|ios::failbit);
    csv<<setprecision(13)<<"model,step,frame,half,t_seconds,above75,overlapping_pairs,over_50pct,"
         "max_overlap_um,max_overlap_fraction,floor_leaks,side_leaks,leaks,max_leak_um,cpu_checked,"
         "input_tick,state_seconds,samples_400hz,native\n";
    int total=0;
    for(int index:selected){
        const auto& model=models[index];
        Session scene(root,gpu,model);
        validateBed(gpu,obs,0);
        cout<<"Monitoring "<<model.name<<(native?" at 400 Hz":" at 120 Hz request intervals")<<endl;
        compareAudit(audit.read(gpu.ctx.Get()),obs.p);
        unsigned worst=0,leaks=0;
        float peak=0;
        ostringstream results;results<<setprecision(13);
        int increment=native?1:4,step=0;
        for(int f=0;f<frameCount;f++){
            Pose begin=scene.pose,target=begin;
            moveTool(target,f);
            for(int tick=increment;tick<=8;tick+=increment){
                scene.pose=between(begin,target,tick);
                scene.drive(increment);
                int requested=8*f+tick;
                int count=scene.verifySamples(requested);
                // Native mode has at most one new 400 Hz state per 480 Hz request.
                if(native && count==step)continue;
                ++step;
                if(native)require(step==count,"Missed a native transition");
                double inputSeconds=requested/480.;
                double stateSeconds=scene.samples?count/400.:inputSeconds;
                auto row=audit.read(gpu.ctx.Get());
                const bool validate=native ? (step==samplesAt(74*8)||step==samplesAt(101*8)||step==samplesAt(184*8))
                                           : (step==148||step==202||step==368);
                if(validate){
                    gpu.read(obs.p);
                    compareAudit(row,obs.p);
                }
                worst=max(worst,row.severe);leaks=max(leaks,row.leaks);peak=max(peak,row.fraction);
                results<<model.name<<','<<step<<','<<f+1<<','<<(tick+3)/4<<','<<inputSeconds<<','<<row.elevated<<','
                       <<row.pairs<<','<<row.severe<<','<<row.depth*1e6<<','<<row.fraction<<','<<row.floor<<','
                       <<row.side<<','<<row.leaks<<','<<row.intrusion*1e6<<','<<validate<<','<<requested<<','
                       <<stateSeconds<<','<<count<<','<<native<<'\n';
            }
        }
        require(step==(native?samplesAt(frameCount*8):frameCount*2),"Incomplete dense count");
        total+=step;
        check(gpu.dev->GetDeviceRemovedReason(),"Monitor lost device");
        csv<<results.str()<<flush;
        cout<<model.name<<" worst severe "<<worst<<", max fraction "<<peak<<", max intrusions "<<leaks<<endl;
    }
    csv.close();
    cout<<"PASS "<<total<<" observations"<<endl;
    return 0;
}
}
