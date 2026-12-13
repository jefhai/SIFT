// Dispatch the packaged kernels for one awake sphere. No other grain or force input.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d11.h>
#include <wrl/client.h>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <vector>
#include <filesystem>
#include <cmath>
#include <string>
#include <stdexcept>
#include "../../Approaches/05-TRACE/Layout.h"
using namespace std;
using Microsoft::WRL::ComPtr;
using Path=filesystem::path;
struct Row{float x,y,z,w;};
struct Clock{
    Row center,right,up,front,last,lastRight,lastUp,lastFront;
    unsigned count=1,settling=0;
    float gravity=9.80665f,friction=.56f;
};
static_assert(sizeof(Clock)==144);
void check(HRESULT hr){if(FAILED(hr))throw runtime_error("D3D11 "+to_string(hr));}
struct Test{
    ComPtr<ID3D11Device> dev;
    ComPtr<ID3D11DeviceContext> ctx;
    ComPtr<ID3D11Buffer> b[8],cb,read;
    ComPtr<ID3D11UnorderedAccessView> views[8];
    vector<ComPtr<ID3D11ComputeShader>> shaders;
    UINT zero[4]={};
    Test(const Path& dir,bool modern,unsigned count=1,unsigned cacheRows=0){
        check(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_HARDWARE,nullptr,0,nullptr,0,D3D11_SDK_VERSION,&dev,nullptr,&ctx));
        ID3D11UnorderedAccessView* v[8];
        for(int i=0;i<8;i++){
            D3D11_BUFFER_DESC d={};
            d.StructureByteStride=(i==2||i==3||i==6)?4:16;
            // For a single pair, the first tick allocates at most one page
            // in each of pools 0 and 1, in bank zero only.
            d.ByteWidth=d.StructureByteStride*(i==7?(cacheRows?cacheRows:GRAPH_START(count)+(count==2?20:0)):i==2?164*116*104:count);
            d.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
            d.BindFlags=D3D11_BIND_UNORDERED_ACCESS;
            check(dev->CreateBuffer(&d,nullptr,&b[i]));
            check(dev->CreateUnorderedAccessView(b[i].Get(),nullptr,&views[i]));
            v[i]=views[i].Get();
        }
        D3D11_BUFFER_DESC d={};
        d.BindFlags=D3D11_BIND_CONSTANT_BUFFER;d.ByteWidth=sizeof(Clock);
        check(dev->CreateBuffer(&d,nullptr,&cb));
        d={};d.ByteWidth=16;d.Usage=D3D11_USAGE_STAGING;d.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
        check(dev->CreateBuffer(&d,nullptr,&read));
        ctx->CSSetUnorderedAccessViews(0,8,v,nullptr);
        ctx->CSSetConstantBuffers(0,1,cb.GetAddressOf());
        vector<string> names=modern?vector<string>{"IndexNodes","Encode","Memory","Advance","Neighbours","Project"}:
                                    vector<string>{"Predict","Solve"};
        for(auto name:names){
            auto path=dir/(name+".cso");ifstream in(path,ios::binary);
            vector<char> bytes(filesystem::file_size(path));
            if(!in.read(bytes.data(),bytes.size()))throw runtime_error("Shader missing");
            ComPtr<ID3D11ComputeShader> shader;
            check(dev->CreateComputeShader(bytes.data(),bytes.size(),nullptr,&shader));
            shaders.push_back(shader);
        }
    }
    ~Test(){ctx->ClearState();ctx->Flush();}
    Row fetch(int i=0){
        D3D11_BOX first{0,0,0,16,1,1};
        ctx->CopySubresourceRegion(read.Get(),0,0,0,0,b[i].Get(),0,&first);
        D3D11_MAPPED_SUBRESOURCE map={};
        check(ctx->Map(read.Get(),0,D3D11_MAP_READ,0,&map));
        Row p=*static_cast<const Row*>(map.pData);ctx->Unmap(read.Get(),0);return p;
    }
    void tick(const Clock& k){
        ctx->UpdateSubresource(cb.Get(),0,nullptr,&k,0,0);
        for(unsigned i=0;i<shaders.size();i++){
            if(i==0 || i==4)ctx->ClearUnorderedAccessViewUint(views[2].Get(),zero);
            ctx->CSSetShader(shaders[i].Get(),nullptr,0);
            ctx->Dispatch(i==0?8:1,1,1);
        }
    }
    void run(float angle,string name,ostream& out,bool freeFall=false){
        const float c=cos(angle),s=sin(angle),r=float(sqrt(1.68*2.)*.0005);
        Clock k;
        k.center={0,.126f,0,1.f/480};k.last={0,.126f,0,0};
        k.right=k.lastRight={1,0,0,.109f/13};k.up=k.lastUp={0,c,s,12};k.front=k.lastFront={0,-s,c,0};
        Row p={.0545f,.126f+c*(.024f+r),s*(.024f+r),r},v={};
        // Keep position and network inputs identical, move the tool clear.
        if(freeFall)k.center.x=k.last.x=-.15f;
        ctx->UpdateSubresource(b[0].Get(),0,nullptr,&p,0,0);ctx->UpdateSubresource(b[1].Get(),0,nullptr,&v,0,0);
        for(int i:{6,7})ctx->ClearUnorderedAccessViewUint(views[i].Get(),zero);
        Row start{};
        for(int step=1;step<=1216;step++){
            k.front.w=float((step-1)&1);
            tick(k);
            if(freeFall){
                auto u=fetch(1);
                out<<name<<','<<u.x*480<<','<<u.y*480<<','<<u.z*480<<'\n';
                return;
            }
            if(step==16)start=fetch();
            if(step>16 && (step-16)%240==0){
                Row q=fetch();
                if(!isfinite(q.y)||q.w!=r)throw runtime_error("Invalid grain");
                double dz=1000.*((q.z-start.z)*c-(q.y-start.y)*s);
                out<<name<<','<<angle<<','<<(step-16)/480.<<','<<(q.y-start.y)*1000.<<','<<dz<<','<<q.x*1000.<<'\n';
            }
        }
        out.flush();
    }
};
int main(int argc,char** argv)try{
    if((argc!=3 && argc!=4)||filesystem::exists(argv[2])||(argc==4 && filesystem::exists(argv[3])))
        throw runtime_error("Single.exe APPROACHES NEW.csv [NEW_FALL.csv]");
    ofstream out(argv[2]);out.exceptions(ios::badbit|ios::failbit);
    out<<setprecision(9)<<"model,pitch_rad,seconds,world_dy_mm,local_dz_mm,x_mm\n";
    ofstream control;
    if(argc==4){
        control.exceptions(ios::badbit|ios::failbit);control.open(argv[3]);
        control<<setprecision(9)<<"model,ax_m_s2,ay_m_s2,az_m_s2\n";
    }
    string dirs[]={"02-Grain","03-EXAMM","04-EXAMM-2","05-TRACE","06-EXAMM-3"};
    for(int i=0;i<5;i++){
        Test gpu(Path(argv[1])/dirs[i],i>=3);
        if(argc==4)gpu.run(-.11f,dirs[i],control,true);
        for(float angle:{-.11f,0.f,-atanf(.28125f),-.38f,.21f})gpu.run(angle,dirs[i],out);
        cout<<dirs[i]<<" complete"<<endl;
    }
    return 0;
}catch(const exception& e){cerr<<e.what()<<endl;return 1;}
