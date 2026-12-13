// Sand / Sand-3D seed-only material-point experiment. All recorded states
// stay on the device until the end timestamp. No CPU or WARP fallback.
#define NOMINMAX
#include <windows.h>
#include <d3d11.h>
#include <wrl/client.h>
#include <algorithm>
#include <array>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

using namespace std;
using Microsoft::WRL::ComPtr;
using Path=filesystem::path;
struct Vec {float xyz[3]{},w=0;};
struct Point {Vec pos,vel,A[3],B[3];};
struct Step {UINT n,frame,micro,pad;};
static_assert(sizeof(Vec)==16 && sizeof(Point)==128 && sizeof(Step)==16);
constexpr UINT substeps=25;
void check(HRESULT hr,const char* msg){
    if(FAILED(hr))throw runtime_error(string(msg)+" HRESULT "+to_string(hr));
}
void require(bool valid,const char* msg){
    if(!valid)throw runtime_error(msg);
}
Path shaderDirectory(){
    wstring path(32768,L'\0');
    auto len=GetModuleFileNameW(nullptr,path.data(),DWORD(path.size()));
    require(len&&len<path.size(),"Executable path unavailable");
    path.resize(len);
    return Path(path).parent_path();
}
struct Seeds {
    UINT n{},dim{},side{},nodes{};
    float box{};
    vector<float> second;
    vector<Point> points;
    vector<UINT> bins,links;
    explicit Seeds(const Path& file){
        ifstream f(file,ios::binary);
        f.read(reinterpret_cast<char*>(&n),4);
        f.read(reinterpret_cast<char*>(&dim),4);
        require(f&&n&&n<=100000&&(dim==2||dim==3),"Invalid seed header");
        box=dim==2?.8f:.6f;
        side=dim==2?87:43;
        nodes=side*side*(dim==2?1:side);
        const float inv=dim==2?100.f:60.f;
        points.resize(n);bins.resize(nodes);links.resize(n);second.resize(n*dim);
        for(int frame=0;frame<2;frame++){
            f.read(reinterpret_cast<char*>(second.data()),second.size()*4);
            require(bool(f),"Incomplete seed frame");
            for(UINT i=0;i<n;i++){
                Point& p=points[i];
                for(UINT k=0;k<dim;k++){
                    float x=second[i*dim+k];
                    require(x>=-.03f&&x<=box+.03f,"Invalid seed coordinate");
                    if(frame)p.vel.xyz[k]=(x-p.pos.xyz[k])*400-(k==1?.5f*9.81f*(.0025f-.0001f):0);
                    p.pos.xyz[k]=x;
                }
            }
        }
        require(f.peek()==EOF,"Unexpected future states");
        for(UINT i=0;i<n;i++){
            UINT key=0;
            for(int k=int(dim)-1;k>=0;k--){
                float x=points[i].pos.xyz[k];
                int b=int(floorf(x*inv-.5f))+3;
                require(b>=0&&b+2<int(side),"Seed outside grid stencil");
                key=key*side+UINT(b);
            }
            links[i]=bins[key];
            bins[key]=i+1;
        }
    }
};
struct Storage{
    ComPtr<ID3D11Buffer> data;
    ComPtr<ID3D11UnorderedAccessView> view;
};
struct Sand {
    ComPtr<ID3D11Device> dev;
    ComPtr<ID3D11DeviceContext> ctx;
    ComPtr<ID3D11ComputeShader> grid,points;
    ComPtr<ID3D11Buffer> params,staging;
    ComPtr<ID3D11Query> disjoint,start,finish;
    array<Storage,6> buffers{};
    string adapter;
    const Seeds& s;
    const UINT frames;
    void buffer(UINT slot,UINT count,UINT stride){
        D3D11_BUFFER_DESC desc{};
        desc.ByteWidth=count*stride;
        desc.BindFlags=D3D11_BIND_UNORDERED_ACCESS;
        desc.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
        desc.StructureByteStride=stride;
        auto& b=buffers[slot];
        check(dev->CreateBuffer(&desc,nullptr,&b.data),"Structured buffer");
        D3D11_UNORDERED_ACCESS_VIEW_DESC view{};
        view.ViewDimension=D3D11_UAV_DIMENSION_BUFFER;
        view.Buffer.NumElements=count;
        check(dev->CreateUnorderedAccessView(b.data.Get(),&view,&b.view),"Structured buffer view");
    }
    ComPtr<ID3D11ComputeShader> shader(const Path& name){
        ifstream f(name,ios::binary|ios::ate);
        streamoff len=f.tellg();
        require(len>0&&len<=16*1024*1024,"Missing or invalid .cso next to executable");
        vector<char> bytes(size_t(len),0);
        f.seekg(0);f.read(bytes.data(),len);
        require(bool(f),"Incomplete shader");
        ComPtr<ID3D11ComputeShader> cs;
        check(dev->CreateComputeShader(bytes.data(),bytes.size(),nullptr,&cs),"Compute shader");
        return cs;
    }
    ComPtr<ID3D11Query> query(D3D11_QUERY type){
        ComPtr<ID3D11Query> q;
        D3D11_QUERY_DESC desc{type,0};
        check(dev->CreateQuery(&desc,&q),"GPU timing query");
        return q;
    }
    Sand(const Seeds& seed,UINT count):s(seed),frames(count){
        const D3D_FEATURE_LEVEL level=D3D_FEATURE_LEVEL_11_0;
        check(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_HARDWARE,nullptr,D3D11_CREATE_DEVICE_SINGLETHREADED,
            &level,1,D3D11_SDK_VERSION,&dev,nullptr,&ctx),"D3D11 hardware device");
        ComPtr<IDXGIDevice> dxgi;
        ComPtr<IDXGIAdapter> gpu;
        check(dev.As(&dxgi),"DXGI device");
        check(dxgi->GetAdapter(&gpu),"Adapter");
        ComPtr<IDXGIAdapter1> info;
        check(gpu.As(&info),"Adapter interface");
        DXGI_ADAPTER_DESC1 desc{};
        check(info->GetDesc1(&desc),"Adapter description");
        require(!(desc.Flags&DXGI_ADAPTER_FLAG_SOFTWARE),"Hardware required");
        char utf8[1024]{};
        require(WideCharToMultiByte(CP_UTF8,0,desc.Description,-1,utf8,sizeof(utf8),nullptr,nullptr)>1,
                "Unknown adapter name");
        adapter=utf8;
        auto folder=shaderDirectory();
        grid=shader(folder/("Grid"+to_string(s.dim)+".cso"));
        points=shader(folder/("Points"+to_string(s.dim)+".cso"));
        buffer(0,s.n,sizeof(Point));buffer(1,s.nodes,4);buffer(2,s.n,4);
        buffer(3,s.nodes,16);buffer(4,s.nodes,16);
        buffer(5,s.n*max(3u,frames),16);
        D3D11_BUFFER_DESC b{};
        b.ByteWidth=s.n*max(3u,frames)*16;
        b.Usage=D3D11_USAGE_STAGING;b.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
        check(dev->CreateBuffer(&b,nullptr,&staging),"Record staging");
        b={};b.ByteWidth=sizeof(Step);b.BindFlags=D3D11_BIND_CONSTANT_BUFFER;
        check(dev->CreateBuffer(&b,nullptr,&params),"Step constants");
        ctx->CSSetConstantBuffers(0,1,params.GetAddressOf());
        disjoint=query(D3D11_QUERY_TIMESTAMP_DISJOINT);
        start=query(D3D11_QUERY_TIMESTAMP);finish=query(D3D11_QUERY_TIMESTAMP);
    }
    void unbind(){
        ID3D11UnorderedAccessView* views[6]{};
        ctx->CSSetUnorderedAccessViews(0,6,views,nullptr);
    }
    void reset(){
        unbind();
        ctx->UpdateSubresource(buffers[0].data.Get(),0,nullptr,s.points.data(),0,0);
        ctx->UpdateSubresource(buffers[1].data.Get(),0,nullptr,s.bins.data(),0,0);
        ctx->UpdateSubresource(buffers[2].data.Get(),0,nullptr,s.links.data(),0,0);
        const UINT zero[4]{};
        // Poison the record so a skipped output slot fails validation.
        const UINT invalid[4]{0x7fc00000,0x7fc00000,0x7fc00000,0x7fc00000};
        for(int i=3;i<6;i++)ctx->ClearUnorderedAccessViewUint(buffers[i].view.Get(),i==5?invalid:zero);
        ID3D11UnorderedAccessView* views[6];
        for(int i=0;i<6;i++)views[i]=buffers[i].view.Get();
        ctx->CSSetUnorderedAccessViews(0,6,views,nullptr);
    }
    void simulate(UINT count){
        const UINT zero[4]{};
        for(UINT f=0;f<count;f++)for(UINT t=0;t<substeps;t++){
            const Step step{s.n,f,t,0};
            ctx->UpdateSubresource(params.Get(),0,nullptr,&step,0,0);
            ctx->CSSetShader(grid.Get(),nullptr,0);
            ctx->Dispatch((s.nodes+127)/128,1,1);
            ctx->ClearUnorderedAccessViewUint(buffers[1].view.Get(),zero);
            ctx->CSSetShader(points.Get(),nullptr,0);
            ctx->Dispatch((s.n+127)/128,1,1);
        }
    }
    template<class T> T get(ID3D11Query* q){
        T value{};
        auto begin=GetTickCount64();
        for(;;){
            HRESULT hr=ctx->GetData(q,&value,sizeof(value),D3D11_ASYNC_GETDATA_DONOTFLUSH);
            if(hr==S_OK)return value;
            check(hr,"Timing unavailable");
            check(dev->GetDeviceRemovedReason(),"Device removed");
            require(GetTickCount64()-begin<180000,"Timing timeout");
            Sleep(1);
        }
    }
    double run(){
        reset();simulate(3);
        reset();
        ctx->Begin(disjoint.Get());ctx->End(start.Get());
        simulate(frames);
        ctx->End(finish.Get());ctx->End(disjoint.Get());
        unbind();ctx->Flush();
        auto range=get<D3D11_QUERY_DATA_TIMESTAMP_DISJOINT>(disjoint.Get());
        auto a=get<UINT64>(start.Get()),b=get<UINT64>(finish.Get());
        require(!range.Disjoint&&range.Frequency>0&&b>a,"Invalid GPU timestamp interval");
        double ms=1000.*double(b-a)/double(range.Frequency);
        require(isfinite(ms)&&ms>0,"Invalid elapsed time");
        return ms;
    }
    void save(const Path& file,double ms){
        ctx->CopyResource(staging.Get(),buffers[5].data.Get());
        D3D11_MAPPED_SUBRESOURCE m{};
        check(ctx->Map(staging.Get(),0,D3D11_MAP_READ,0,&m),"Record readback");
        auto rows=static_cast<const Vec*>(m.pData);
        vector<float> flat(s.n*frames*s.dim);
        bool valid=true;
        for(UINT i=0;i<s.n*frames;i++){
            valid=valid&&rows[i].w==0; // Points sets w on an unstable velocity.
            for(UINT k=0;k<s.dim;k++){
                float x=rows[i].xyz[k];
                valid=valid&&x>=-.00001f&&x<=s.box+.00001f;
                flat[i*s.dim+k]=x;
            }
        }
        ctx->Unmap(staging.Get(),0);
        require(valid,"Unstable, missing or out-of-bounds prediction");
        ofstream out(file,ios::binary);out.exceptions(ios::failbit|ios::badbit);
        out.write(reinterpret_cast<const char*>(s.second.data()),s.second.size()*4);
        out.write(reinterpret_cast<const char*>(flat.data()),flat.size()*4);
        out.close();
        Path timing=file;timing+=".gpu.txt";
        ofstream log(timing);log.exceptions(ios::failbit|ios::badbit);
        log<<setprecision(15)<<ms<<'\n'<<adapter<<'\n';
        log.close();
    }
};
int main(int argc,char** argv)try{
    require(argc==4,"SandGPU.exe SEED.bin OUT.bin STEPS");
    size_t used=0;
    int frames=stoi(argv[3],&used);
    require(used==string(argv[3]).size()&&frames>=1&&frames<=350,"Invalid step count");
    Seeds seed(argv[1]);
    Sand sim(seed,UINT(frames));
    double ms=sim.run();
    sim.save(argv[2],ms);
    return 0;
}catch(const exception& ex){cerr<<ex.what()<<'\n';return 1;}
