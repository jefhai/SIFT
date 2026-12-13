// Run from Dense3D. No Unity player or simulation DLL is required.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d11.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <random>
#include <stdexcept>
#include <vector>
#include "../../03-EXAMM/ContactLab/resting/results/slope-5167/Model.h"

namespace {
using namespace std;
using Microsoft::WRL::ComPtr;
using Quad=array<float,4>;
using U4=array<UINT,4>;
void require(bool ok,const char* msg){if(!ok)throw runtime_error(msg);}
void check(HRESULT hr,const char* msg){
    if(FAILED(hr)){fprintf(stderr,"HRESULT %08lx\n",static_cast<unsigned long>(hr));throw runtime_error(msg);}
}
struct GPU {
    ComPtr<ID3D11Device> device;
    ComPtr<ID3D11DeviceContext> context;
    GPU(){
        D3D_FEATURE_LEVEL fl=D3D_FEATURE_LEVEL_11_0;
        check(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_HARDWARE,nullptr,0,&fl,1,D3D11_SDK_VERSION,
                                &device,nullptr,&context),"Hardware D3D11 device required");
        ComPtr<IDXGIDevice> dxgi;
        ComPtr<IDXGIAdapter> adapter;
        DXGI_ADAPTER_DESC desc{};
        check(device.As(&dxgi),"DXGI device");
        check(dxgi->GetAdapter(&adapter),"DXGI adapter");
        check(adapter->GetDesc(&desc),"Adapter description");
        printf("D3D11 hardware: %ls\n",desc.Description);
    }
    ComPtr<ID3D11Buffer> buffer(UINT bytes,UINT stride,UINT bind,const void* seed=nullptr){
        D3D11_BUFFER_DESC d{};
        d.ByteWidth=bytes;d.StructureByteStride=stride;d.BindFlags=bind;
        if(stride)d.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
        if(!bind){d.Usage=D3D11_USAGE_STAGING;d.CPUAccessFlags=D3D11_CPU_ACCESS_READ;}
        D3D11_SUBRESOURCE_DATA init{seed,0,0};
        ComPtr<ID3D11Buffer> b;
        check(device->CreateBuffer(&d,seed?&init:nullptr,&b),"CreateBuffer");
        return b;
    }
    template<class T> vector<Quad> run(const vector<T>& input,UINT rows,UINT owners,UINT frames=1,UINT lanes=0){
        const bool rotation=lanes==0;
        D3D_SHADER_MACRO macro[]={{"TEST_ROTATION","1"},{nullptr,nullptr}};
        ComPtr<ID3DBlob> blob,msg;
        // FXC resolves includes from its root source directory, including
        // nested paths in Contacts.hlsl. Use the real scene's shader root.
        constexpr char wrapper[]="#include \"Dense3D/RotationTest.hlsl\"\n";
        HRESULT result=D3DCompile(wrapper,sizeof(wrapper)-1,"../RotationTest.hlsl",rotation?macro:nullptr,
            D3D_COMPILE_STANDARD_FILE_INCLUDE,rotation?"Turn":"Replay","cs_5_0",
            D3DCOMPILE_OPTIMIZATION_LEVEL3,0,&blob,&msg);
        if(msg)fprintf(stderr,"%s\n",static_cast<char*>(msg->GetBufferPointer()));
        check(result,"FXC compilation");
        ComPtr<ID3D11ComputeShader> shader;
        check(device->CreateComputeShader(blob->GetBufferPointer(),blob->GetBufferSize(),nullptr,&shader),"Kernel");
        auto src=buffer(UINT(input.size()*sizeof(T)),sizeof(T),D3D11_BIND_SHADER_RESOURCE,input.data());
        auto cb=buffer(16,0,D3D11_BIND_CONSTANT_BUFFER);
        const UINT bytes=rows*sizeof(Quad),pages=(lanes+3)/4;
        auto dst=buffer(bytes,16,D3D11_BIND_UNORDERED_ACCESS),staging=buffer(bytes,0,0);
        ComPtr<ID3D11ShaderResourceView> srv;
        ComPtr<ID3D11UnorderedAccessView> record,cache;
        check(device->CreateShaderResourceView(src.Get(),nullptr,&srv),"Input view");
        check(device->CreateUnorderedAccessView(dst.Get(),nullptr,&record),"Output view");
        if(!rotation){
            vector<U4> initial(1+owners+16*owners*pages);
            // Unused lanes start with plausible keys and incorrect history.
            for(size_t i=1+owners;i<initial.size();i++)initial[i]={1u+UINT(i%lanes),0x3f000000u,0,0};
            auto b=buffer(UINT(initial.size()*16),16,D3D11_BIND_UNORDERED_ACCESS,initial.data());
            check(device->CreateUnorderedAccessView(b.Get(),nullptr,&cache),"Cache view");
            context->CSSetUnorderedAccessViews(7,1,cache.GetAddressOf(),nullptr);
        }
        context->CSSetShader(shader.Get(),nullptr,0);
        context->CSSetShaderResources(0,1,srv.GetAddressOf());
        context->CSSetConstantBuffers(1,1,cb.GetAddressOf());
        context->CSSetUnorderedAccessViews(0,1,record.GetAddressOf(),nullptr);
        const unsigned group=rotation?64:32;
        for(unsigned i=0;i<frames;i++){
            U4 clock{i,owners,lanes,pages};
            context->UpdateSubresource(cb.Get(),0,nullptr,clock.data(),0,0);
            context->Dispatch((owners+group-1)/group,1,1);
        }
        context->ClearState();context->CopyResource(staging.Get(),dst.Get());
        D3D11_MAPPED_SUBRESOURCE map{};
        check(context->Map(staging.Get(),0,D3D11_MAP_READ,0,&map),"Trace readback");
        vector<Quad> output(rows);
        memcpy(output.data(),map.pData,bytes);
        context->Unmap(staging.Get(),0);
        return output;
    }
};

void replay(GPU& gpu){
    constexpr unsigned owners=32,frames=96,lanes=17,pages=(lanes+3)/4;
    constexpr unsigned sizes[]={17,17,17,17,16,15,14,13,12,12,11,10,9,8,7,6,
                               5,4,3,2,1,17,17,0,17,17,17,17,17,17,17,17};
    struct Visit {UINT key;array<float,11> x;};
    struct Expected {double slope,shear;unsigned address,age;};
    struct Pair {ContactModel model;unsigned seen=0,address=0,age=0,slot=0;};
    static_assert(sizeof(Visit)==48);
    vector<Visit> inputs(owners*frames*lanes);
    vector<Expected> expected(inputs.size());
    unsigned total=0,reused=0,reborn=0,relocated=0,deep=0;
    mt19937 rng(347715);
    for(unsigned owner=0;owner<owners;owner++){
        array<Pair,lanes> states{};
        array<unsigned,lanes> order{};
        for(unsigned i=0;i<lanes;i++)order[i]=i;
        for(unsigned f=0;f<frames;f++){
            for(unsigned i=lanes-1;i>0;i--)swap(order[i],order[rng()%(i+1)]);
            unsigned n=sizes[(f+owner)%size(sizes)];
            for(unsigned slot=0;slot<n;slot++){
                unsigned key=order[slot],index=(f*owners+owner)*lanes+slot;
                auto& pair=states[key];
                const bool retained=f && pair.seen==f;
                if(!retained){
                    reborn+=pair.seen>0;
                    pair.model.reset();pair.age=0;
                }else{
                    ++reused;relocated+=slot!=pair.slot;
                    deep+=pair.slot/4+2<=(sizes[(f-1+owner)%size(sizes)]-1)/4;
                }
                ++total;
                // The material is fixed for each owner-key pair. Identical
                // instantaneous inputs recur after distinct prior motions.
                auto& visit=inputs[index];
                visit.key=key+1;
                const float angle=.23f*f+.31f*owner+.61f*key;
                visit.x={.35f+.03f*key,.43f+.01f*owner,.13f+.005f*(key+owner),
                         .95f+.81f*std::sin(angle),.49f*std::cos(angle),
                         .31f+.28f*std::cos(1.3f*angle),220.f/300,121.f/300,.60f,.26f,.53f};
                if(f%7==0){visit.x[3]=.45f;visit.x[4]=visit.x[5]=0;}
                double x[11];
                copy(visit.x.begin(),visit.x.end(),x);
                auto value=pair.model.step(x);
                expected[index]={value.fn,value.ft,retained?pair.address:0,++pair.age};
                pair.seen=f+1;pair.slot=slot;
                pair.address=1+owners+8*(((f&1)*pages+slot/4)*owners+owner)+slot%4;
            }
        }
    }
    auto out=gpu.run(inputs,UINT(inputs.size()),owners,frames,lanes);
    double normal=0,shear=0;
    for(size_t i=0;i<inputs.size();i++)if(inputs[i].key){
        const auto& r=out[i];const auto& e=expected[i];
        if(r[2]!=e.address||r[3]!=e.age){
            fprintf(stderr,"tick=%zu owner=%zu key=%u address %.0f/%u age %.0f/%u\n",
                    i/(owners*lanes),(i/lanes)%owners,inputs[i].key,r[2],e.address,r[3],e.age);
            throw runtime_error("findState identity or separation mismatch");
        }
        require(isfinite(r[0])&&isfinite(r[1]),"Nonfinite recurrent output");
        normal=max(normal,abs(r[0]-e.slope));shear=max(shear,abs(r[1]-e.shear));
    }
    printf("cache owners=%u ticks=%u visits=%u retained=%u relocated=%u reborn=%u deep=%u "
           "max_slope=%.9g max_shear=%.9g\n",owners,frames,total,reused,relocated,reborn,deep,normal,shear);
    require(reborn&&relocated&&deep&&max(normal,shear)<=2e-5,"Paged recurrent parity mismatch");
}

struct V {
    double x,y,z;
    V operator+(V b)const{return {x+b.x,y+b.y,z+b.z};}
    V operator-(V b)const{return {x-b.x,y-b.y,z-b.z};}
    V operator*(double f)const{return {x*f,y*f,z*f};}
    double dot(V b)const{return x*b.x+y*b.y+z*b.z;}
    V cross(V b)const{return {y*b.z-z*b.y,z*b.x-x*b.z,x*b.y-y*b.x};}
    double norm()const{return sqrt(dot(*this));}
    V unit()const{return (*this)*(1/norm());}
    Quad row(double angle=0)const{return {float(x),float(y),float(z),float(angle)};}
};
V xyz(Quad a){return {a[0],a[1],a[2]};}
// Independently carry the spring in the two great-circle tangent bases.
// The perpendicular component stays fixed. The forward component changes
// from the old path direction to the new one. Finally twist in the new plane.
V reference(V s,V a,V b,double twist){
    if(s.norm()==0)return s;
    V axis=a.cross(b);
    if(axis.norm()>1e-6){
        V u=axis.unit();
        s=u*s.dot(u)+u.cross(b)*s.dot(u.cross(a));
    }else s=s-b*s.dot(b);
    return s*cos(twist)+b.cross(s)*sin(twist);
}
void rotations(GPU& gpu){
    constexpr double pi=3.14159265358979323846;
    constexpr V X{1,0,0},Y{0,1,0},Z{0,0,1};
    vector<vector<Quad>> paths;
    auto single=[&](V s,V a,V b,double w){paths.push_back({s.row(),a.row(),b.row(w)});};
    single(X,Z,Z,pi/2);single(X,Z,Z,-pi/2);
    paths.push_back({X.row(),Z.row(),X.row(),Y.row(),Z.row()});
    single(X,Z,Z*(-1),0);single(Y,Z,Z*(-1),pi/2);
    single({},X,Y,1.19);
    single(X,Z,V{0,2e-7,1}.unit(),0);
    single(X,Z,V{0,2e-7,-1}.unit(),0);
    single(X,Z,V{0,2e-5,-1}.unit(),.17);
    single(X,Z,V{2e-5,0,-1}.unit(),-.17);
    // Cover octahedral equator, folded lower hemisphere and axis poles.
    for(V b:{X,Y,Z,X*(-1),Y*(-1),Z*(-1),V{-1,1,0}.unit(),V{-1,0,-1}.unit()})
        single(Y,Z,b,0);
    mt19937 rng(521831);
    auto U=[&](){return double(rng())/2147483648.-1;};
    auto direction=[&](){return V{U(),U(),U()}.unit();};
    for(int j=0;j<128;j++){
        V a=direction(),s=a.cross(direction()).unit();
        single(s,a,a*(-1),.5);
        single(s,a,(a*(-1)+s*2e-5).unit(),-.4);
        // Just outside the production guard. This probes the sensitivity of
        // the turn axis to quantized old normals near a half rotation.
        single(s,a,(a*(-1)+s*.0143).unit(),-.4);
    }
    for(int j=0;j<8192;j++){
        V a=direction(),b=direction();
        if(abs(a.dot(b))>.999){--j;continue;}
        V s=a.cross(direction()).unit()*(j%2?1.:3.5e-6);
        single(s,a,b,pi*U());
    }
    const size_t singles=paths.size();
    for(int j=0;j<32;j++){
        vector<Quad> curve;
        double u=.18+.081*j;
        curve.push_back((Y*(j%2?1.:8.e-6)).row());
        for(int step=0;step<=512;++step){
            double t=step*(4*pi/512),angle=u+.14*sin(3*t);
            V n{sin(angle)*cos(t),sin(angle)*sin(t),cos(angle)};
            curve.push_back(n.row(.012*sin(.17*step)+.0007*j));
        }
        paths.push_back(std::move(curve));
    }
    vector<Quad> input(paths.size());
    for(size_t i=0;i<paths.size();i++){
        input[i]={float(input.size()),float(paths[i].size()),0,0};
        input.insert(input.end(),paths[i].begin(),paths[i].end());
    }
    auto out=gpu.run(input,UINT(4*paths.size()),UINT(paths.size()));
    double err=0,pathErr=0,roundtrip=0,tangent=0,length=0,pack=0,unit=0,packedPath=0,packedReverse=0;
    double singularErr=0,singularBack=0,nearGuard=0;
    unsigned folds=0,adjacent=0;
    for(size_t i=0;i<paths.size();i++){
        const auto& path=paths[i];
        V start=xyz(path[0]),s=start,a=xyz(path[1]).unit();
        double scale=start.norm()?start.norm():1;
        bool singular=false,boundary=false;
        for(size_t j=2;j<path.size();j++){
            V b=xyz(path[j]).unit();
            singular|=a.dot(b)<=-.9999;
            boundary|=a.dot(b)>-.9999&&a.dot(b)<-.999;
            s=reference(s,a,b,path[j][3]);a=b;
        }
        V actual=xyz(out[4*i]),decoded=xyz(out[4*i+1]),stored=xyz(out[4*i+2]),back=xyz(out[4*i+3]);
        for(V v:{actual,decoded,stored,back})require(isfinite(v.norm()),"Nonfinite vector result");
        if(start.norm()==0)require(actual.norm()==0&&back.norm()==0&&stored.norm()==0,"Zero spring acquired energy");
        if(i==0||i==1||i==2)require((actual-Y*(i==1?-1:1)).norm()<1e-6,"Canonical twist or triangle holonomy");
        if(i==3)require((actual-X).norm()<1e-6,"Antipodal fallback");
        if(i==4)require((actual-X).norm()<1e-6,"Twist after antipodal fallback");
        if(i<singles)require((out[4*i][3]<=-.9999f)==singular,"Quantized guard classification");
        double gap=(actual-s).norm()/scale;
        // At an antipode the transport path is indeterminate. The selected
        // axis depends on the incoming spring, so reversing a twisted edge
        // can select a different path. Record these separately.
        if(singular){
            singularErr=max(singularErr,gap);
            singularBack=max(singularBack,(back-start).norm()/scale);
        }else{
            if(i<singles)err=max(err,gap);else pathErr=max(pathErr,gap);
            roundtrip=max(roundtrip,(back-start).norm()/scale);
        }
        for(V v:{actual,stored}){
            tangent=max(tangent,abs(v.dot(a))/scale);
            length=max(length,abs(v.norm()-start.norm())/scale);
        }
        pack=max(pack,(decoded-a).norm());unit=max(unit,abs(decoded.norm()-1));
        double packedGap=(stored-s).norm()/scale;
        if(singular){++folds;packedReverse=max(packedReverse,packedGap);}
        else if(boundary){++adjacent;nearGuard=max(nearGuard,packedGap);}
        else packedPath=max(packedPath,packedGap);
    }
    printf("turns=%zu curves=%zu x 512 max_single=%.9g max_curve=%.9g roundtrip=%.9g "
           "tangency=%.9g length=%.9g\n",singles,paths.size()-singles,err,pathErr,roundtrip,tangent,length);
    printf("oct16 max_normal_chord=%.9g unit_error=%.9g packed_spring=%.9g\n",pack,unit,packedPath);
    printf("folds=%u max_single=%.9g roundtrip=%.9g packed_spring=%.9g "
           "outside_guard=%u packed_edge=%.9g\n",
           folds,singularErr,singularBack,packedReverse,adjacent,nearGuard);
    require(err<2e-5&&pathErr<1e-4&&roundtrip<2e-4&&tangent<2e-6&&length<1e-4,
            "Transport accuracy or length regression");
    require(pack<7e-5&&unit<1e-6&&packedPath<.004,"Packed normal regression");
    require(singularErr<.01,"Antipodal forward direction regression");
    require(folds&&adjacent&&nearGuard<.01,"Transport beside guard boundary");
}
} // namespace
int main(int argc,char** argv)try{
    GPU gpu;
    replay(gpu);
    if(argc==2&&strcmp(argv[1],"--cache-only")==0){puts("PASS cache only");return 0;}
    require(argc==1,"Usage: RotationTest.exe [--cache-only]");
    rotations(gpu);
    puts("PASS transport, packing, paged search and recurrent replay");
    return 0;
}catch(const std::exception& e){fprintf(stderr,"FAILED: %s\n",e.what());return 1;}
