// Replay the four shipped graph stages against Train.py on one held-out pack.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d11.h>
#include <wrl/client.h>
#include <algorithm>
#include <array>
#include <cmath>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <set>
#include <stdexcept>
#include <string>
#include <vector>
#include "../Layout.h"

namespace {
using Microsoft::WRL::ComPtr;
using Path=std::filesystem::path;
constexpr UINT N=80, steps=8, gridCells=164*116*104, prefix=GRAPH_START(N), maxPages=(N+2)/4;
constexpr UINT pageRows=N*GRAPH_PAGE, pointStart=prefix+maxPages*pageRows;
using F3=std::array<float,3>;
using F4=std::array<float,4>;
using U4=std::array<UINT,4>;
static_assert(sizeof(F4)==16 && sizeof(U4)==16 && sizeof(F3)==12 && GRAPH_POOLS>=N);

void need(bool ok,const std::string& msg){if(!ok)throw std::runtime_error(msg);}
void check(HRESULT hr,const char* msg){
    if(FAILED(hr)){
        std::cerr<<"HRESULT 0x"<<std::hex<<static_cast<unsigned long>(hr)<<std::dec<<'\n';
        throw std::runtime_error(msg);
    }
}
template<class T> void read(std::ifstream& s,T* dst,size_t size){
    need(bool(s.read(reinterpret_cast<char*>(dst),size*sizeof(T))),"Incomplete fixture");
}
struct Expected {
    std::array<F3,N> acc,v,p;
    std::vector<F4> memory;
};
struct Frame {
    U4 counts; // undirected edges, continuing, departed, recontacting
    std::array<F4,N> p,v;
    std::array<int,N*N> index;
    std::array<UINT,N> degree{};
    Expected truth[2];
};
using Sequence=std::array<Frame,steps>;
void load(const Path& file,Sequence& frames){
    std::ifstream input(file,std::ios::binary);
    U4 hdr;
    read(input,hdr.data(),4);
    need(std::memcmp(hdr.data(),"SIFTG001",8)==0 && hdr[2]==N && hdr[3]==steps,"Bad fixture format");
    std::set<UINT> seen,previous;
    U4 totals{};
    for(auto& f:frames){
        read(input,f.counts.data(),4);
        read(input,f.p.data(),N);read(input,f.v.data(),N);
        f.index.fill(-1);
        std::set<UINT> now;
        UINT hits=0,returns=0;
        for(UINT e=0;e<f.counts[0];++e){
            UINT id;read(input,&id,1);
            const UINT i=id/N,j=id%N;
            need(i<j && j<N && now.insert(id).second,"Invalid fixture edge");
            hits+=previous.count(id);
            returns+=seen.count(id)&&!previous.count(id);
            f.index[id]=f.index[j*N+i]=int(e);
            ++f.degree[i];++f.degree[j];
        }
        need(hits==f.counts[1] && previous.size()-hits==f.counts[2] && returns==f.counts[3],"Fixture history mismatch");
        for(UINT i=0;i<N;++i)for(UINT j=i+1;j<N;++j){
            const auto& a=f.p[i];const auto& b=f.p[j];
            const float r=1.04f*(a[3]+b[3]),x=a[0]-b[0],y=a[1]-b[1],z=a[2]-b[2];
            need((x*x+y*y+z*z<r*r)==bool(now.count(i*N+j)),"Fixture topology mismatch");
        }
        for(auto& y:f.truth){
            read(input,y.acc.data(),N);read(input,y.v.data(),N);read(input,y.p.data(),N);
            y.memory.resize(now.size());read(input,y.memory.data(),now.size());
            for(UINT i=0;i<N;++i)for(UINT k=0;k<3;++k){
                need(std::abs(y.v[i][k]-f.v[i][k]-y.acc[i][k]/480.)<1e-7 &&
                     std::abs(y.p[i][k]-f.p[i][k]-y.v[i][k]/480.)<1e-7,"Bad CPU integration step");
            }
            for(auto m:y.memory)for(auto v:m)need(std::isfinite(v),"Nonfinite reference memory");
        }
        for(int j=0;j<4;++j)totals[j]+=f.counts[j];
        seen.insert(now.begin(),now.end());previous=now;
    }
    need(totals[1] && totals[2] && totals[3] && input.peek()==EOF,"Incomplete history coverage or surplus data");
    std::cout<<"frames="<<steps<<" grains="<<N<<" directed_edges="<<2*totals[0]<<" hits="<<2*totals[1]
             <<" departures="<<2*totals[2]<<" recontacts="<<2*totals[3]<<'\n';
}

struct Constants {
    // Keep the scoop far away. One ordinary step, no projection or substep.
    F4 c={0,2,0,1.f/480},r={1,0,0,.109f/13},u={0,1,0,12},f={0,0,1,0};
    F4 last={0,2,0,0},lr=r,lu=u,lf=f;
    UINT count=N,settling=0;float gravity=9.80665f,friction=.56f;
};
static_assert(sizeof(Constants)==144);
struct Errors {
    double memory=0,acc=0,velocity=0,position=0;
    static void compare(double& peak,float actual,float expected){
        need(std::isfinite(actual),"Nonfinite GPU result");
        peak=std::max(peak,std::abs(double(actual)-expected));
    }
    void print()const{
        std::cout<<" max_abs_memory="<<memory<<" max_abs_acc_m_s2="<<acc
                 <<" max_abs_vel_m_s="<<velocity<<" max_abs_pos_m="<<position<<'\n';
    }
    bool valid()const{return memory<=1e-4 && acc<=1e-3 && velocity<=3e-6 && position<=1e-7;}
};
struct GPU {
    ComPtr<ID3D11Device> dev;
    ComPtr<ID3D11DeviceContext> ctx;
    ComPtr<ID3D11Buffer> b[8],cb,stage;
    ComPtr<ID3D11UnorderedAccessView> uav[8];
    ComPtr<ID3D11ComputeShader> kernels[4];
    std::vector<U4> data=std::vector<U4>(pointStart+2*N);

    explicit GPU(const Path& folder){
        const D3D_FEATURE_LEVEL level=D3D_FEATURE_LEVEL_11_0;
        check(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_HARDWARE,nullptr,0,&level,1,D3D11_SDK_VERSION,
                                &dev,nullptr,&ctx),"Hardware D3D11 required");
        for(int i=0;i<8;++i){
            UINT stride=i==2||i==3||i==6?4:16;
            D3D11_BUFFER_DESC d{};
            d.StructureByteStride=stride;d.ByteWidth=stride*(i==7?GRAPH_SIZE(N):i==2?gridCells:N);
            d.BindFlags=D3D11_BIND_UNORDERED_ACCESS;d.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
            check(dev->CreateBuffer(&d,nullptr,&b[i]),"Graph allocation");
            check(dev->CreateUnorderedAccessView(b[i].Get(),nullptr,&uav[i]),"Graph view");
        }
        D3D11_BUFFER_DESC d{};
        d.ByteWidth=sizeof(Constants);d.BindFlags=D3D11_BIND_CONSTANT_BUFFER;
        check(dev->CreateBuffer(&d,nullptr,&cb),"Clock allocation");
        d={};d.ByteWidth=UINT(data.size()*16);d.Usage=D3D11_USAGE_STAGING;d.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
        check(dev->CreateBuffer(&d,nullptr,&stage),"Readback allocation");
        const char* names[]={"IndexNodes","Encode","Memory","Advance"};
        for(int i=0;i<4;++i){
            const auto file=folder/(std::string(names[i])+".cso");
            std::ifstream input(file,std::ios::binary);
            std::vector<char> blob(std::filesystem::file_size(file));
            read(input,blob.data(),blob.size());
            check(dev->CreateComputeShader(blob.data(),blob.size(),nullptr,&kernels[i]),"Load runtime shader");
        }
        UINT zero[4]={};
        ctx->ClearUnorderedAccessViewUint(uav[6].Get(),zero);
        // Only counters and headers need initialization. No page is reachable yet.
        std::vector<U4> empty(prefix);
        const D3D11_BOX range{0,0,0,16*prefix,1,1};
        ctx->UpdateSubresource(b[7].Get(),0,&range,empty.data(),0,0);
    }
    ~GPU(){ctx->ClearState();ctx->Flush();}
    void dispatch(const Frame& f,UINT tick){
        Constants clock;
        clock.f[3]=float(tick&1);
        ctx->UpdateSubresource(cb.Get(),0,nullptr,&clock,0,0);
        ctx->UpdateSubresource(b[0].Get(),0,nullptr,f.p.data(),0,0);
        ctx->UpdateSubresource(b[1].Get(),0,nullptr,f.v.data(),0,0);
        UINT zero[4]={};
        ctx->ClearUnorderedAccessViewUint(uav[2].Get(),zero);
        ID3D11UnorderedAccessView* views[8];
        for(int i=0;i<8;++i)views[i]=uav[i].Get();
        ctx->CSSetConstantBuffers(0,1,cb.GetAddressOf());
        ctx->CSSetUnorderedAccessViews(0,8,views,nullptr);
        for(int i=0;i<4;++i){
            ctx->CSSetShader(kernels[i].Get(),nullptr,0);
            const UINT work=i?N:std::max(N,GRAPH_POOLS), group=i?128:256;
            ctx->Dispatch((work+group-1)/group,1,1);
        }
        ctx->ClearState();
        auto copy=[&](UINT dst,int slot,UINT src,UINT rows){
            const D3D11_BOX box{16*src,0,0,16*(src+rows),1,1};
            ctx->CopySubresourceRegion(stage.Get(),0,16*dst,0,0,b[slot].Get(),0,&box);
        };
        copy(0,7,0,prefix);
        // N < GRAPH_POOLS, so each owner has a private pool. Read only the
        // active stripes of this bank, plus the final velocity and prediction.
        const UINT blocks=(*std::max_element(f.degree.begin(),f.degree.end())+3)/4;
        for(UINT block=0;block<blocks;++block)
            copy(prefix+block*pageRows,7,prefix+((tick&1)*GRAPH_BLOCKS+block)*GRAPH_POOLS*GRAPH_PAGE,pageRows);
        copy(pointStart,5,0,N);copy(pointStart+N,4,0,N);
        D3D11_MAPPED_SUBRESOURCE map{};
        check(ctx->Map(stage.Get(),0,D3D11_MAP_READ,0,&map),"Read graph results");
        std::memcpy(data.data(),map.pData,data.size()*16);
        ctx->Unmap(stage.Get(),0);
    }

    bool run(const Sequence& frames,int mode){
        Errors total;
        std::array<UINT,N> lastHead{};
        UINT edges=0,hits=0;
        for(UINT tick=0;tick<frames.size();++tick){
            const auto& frame=frames[tick];const auto& expected=frame.truth[mode];
            dispatch(frame,tick);
            const std::string at=" frame "+std::to_string(tick);
            const auto counter=data[0];
            std::cout<<"frame="<<tick<<" edges="<<counter[0]-edges<<" hits="<<counter[1]-hits
                     <<" departures="<<2*frame.counts[2]<<" recontacts="<<2*frame.counts[3];
            edges+=2*frame.counts[0];hits+=2*frame.counts[1];
            need(counter[0]==edges && counter[1]==hits && counter[2]<=edges && counter[3]==0,"Graph counters disagree"+at);
            Errors e;
            auto floats=[&](UINT slot){F4 out;std::memcpy(out.data(),data.at(slot).data(),16);return out;};
            for(UINT i=0;i<N;++i){
                const auto head=data[1+GRAPH_POOLS+i];
                const auto degree=frame.degree[i],blocks=(degree+3)/4;
                need(head[1]==degree && head[2]==lastHead[i] && data[1+i][0]==blocks,"Degree or bank mismatch"+at);
                lastHead[i]=head[0];
                UINT page=head[0];
                std::array<bool,N> seen{};
                for(UINT left=blocks;left;--left){
                    const UINT block=left-1;
                    const UINT source=prefix+(((tick&1)*GRAPH_BLOCKS+block)*GRAPH_POOLS+i)*GRAPH_PAGE;
                    need(page==source,"Invalid page chain"+at);
                    const UINT local=prefix+block*pageRows+i*GRAPH_PAGE;
                    page=data[local+1][0];
                    for(UINT lane=0;lane<4;++lane){
                        const UINT key=data[local][lane];
                        if(4*block+lane>=degree){need(key==0,"Stale trailing key"+at);continue;}
                        need(key>0 && key<=N && !seen[key-1],"Invalid or duplicate neighbor"+at);
                        seen[key-1]=true;
                        const int index=frame.index[i*N+key-1];
                        need(index>=0,"Unexpected edge"+at);
                        auto state=floats(local+6+lane);
                        for(int k=0;k<4;++k)Errors::compare(e.memory,state[k],expected.memory[index][k]);
                    }
                }
                need(!page,"Nonempty graph list tail"+at);
                const UINT force=1+GRAPH_POOLS+2*N+i;
                need(data[force][3]==0,"Tool neighborhood unexpectedly active"+at);
                const auto acc=floats(force),v=floats(pointStart+i),p=floats(pointStart+N+i);
                need(v[3]==0 && p[3]==frame.p[i][3],"Sleep or radius changed"+at);
                for(int k=0;k<3;++k){
                    Errors::compare(e.acc,acc[k],expected.acc[i][k]);
                    Errors::compare(e.velocity,v[k],expected.v[i][k]);
                    Errors::compare(e.position,p[k],expected.p[i][k]);
                }
            }
            e.print();
            total.memory=std::max(total.memory,e.memory);total.acc=std::max(total.acc,e.acc);
            total.velocity=std::max(total.velocity,e.velocity);total.position=std::max(total.position,e.position);
        }
        std::cout<<"total_edges="<<edges<<" hits="<<hits<<" overflow="<<data[0][3];total.print();
        return total.valid();
    }
};
} // namespace

int main(int argc,char** argv)try{
    need(argc==3,"Usage: GraphParity.exe GraphCases.bin StreamingAssets/Approaches (or --cpu-only)");
    std::cout<<std::setprecision(10);
    Sequence frames{};
    load(argv[1],frames);
    if(std::string(argv[2])=="--cpu-only"){std::cout<<"Verified CPU fixture only\n";return 0;}
    const char* folders[]={"05-TRACE","06-EXAMM-3"};
    bool pass=true;
    for(int i=0;i<2;++i){
        std::cout<<folders[i]<<'\n';
        GPU replay(Path(argv[2])/folders[i]);
        if(!replay.run(frames,i))pass=false;
    }
    need(pass,"Graph output exceeded absolute tolerance");
    std::cout<<"PASS graph topology, history, memory, acceleration, velocity and position for both models\n";
    return 0;
}catch(const std::exception& e){std::cerr<<"Graph parity FAILED: "<<e.what()<<'\n';return 1;}
