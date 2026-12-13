// Windows CPU rasterizer. Never opens a hardware adapter, Unity or a window.
// Same compiled kernels and native dispatch logic, fewer permanent owners.
#define SIFT_SOFTWARE_TEST
#include "EXAMM7.cpp"
#include <array>
#include <iostream>
#include <iomanip>
#include <cstring>
namespace {
using Rows=array<Grain,N>;
struct U4 {UINT x,y,z,w;};
void require(bool b,const char* problem){if(!b)throw runtime_error(problem);}
struct Harness {
    ComPtr<ID3D11Device> dev;
    ComPtr<ID3D11DeviceContext> ctx;
    ComPtr<ID3D11Buffer> target;
    Path root;
    Harness(const char* folder):root(folder){
        check(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_WARP,nullptr,0,nullptr,0,
              D3D11_SDK_VERSION,&dev,nullptr,&ctx),"D3D11 WARP unavailable");
        D3D11_BUFFER_DESC d{};d.ByteWidth=sizeof(Rows);
        check(dev->CreateBuffer(&d,nullptr,&target),"CPU render buffer");
    }
    template<class T> T read(ID3D11Buffer* src,UINT row=0){
        ComPtr<ID3D11Buffer> copy;
        D3D11_BUFFER_DESC d{};d.ByteWidth=sizeof(T);d.Usage=D3D11_USAGE_STAGING;
        d.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
        check(dev->CreateBuffer(&d,nullptr,&copy),"CPU staging");
        D3D11_BOX box{16*row,0,0,UINT(16*row+sizeof(T)),1,1};
        ctx->CopySubresourceRegion(copy.Get(),0,0,0,0,src,0,&box);
        D3D11_MAPPED_SUBRESOURCE map{};
        check(ctx->Map(copy.Get(),0,D3D11_MAP_READ,0,&map),"CPU copy");
        T result;
        memcpy(&result,map.pData,sizeof(result));ctx->Unmap(copy.Get(),0);
        return result;
    }
    shared_ptr<State> make(const Rows& p,const Rows& v,const Pose& tool){
        auto s=make_shared<State>(dev.Get(),target.Get(),p.data(),root);
        s->advance(ctx.Get(),tool,0);
        ctx->UpdateSubresource(s->buffers[1].Get(),0,nullptr,v.data(),0,0);
        return s;
    }
    void uploadSpin(State& s,const Rows& w){
        UINT start=16*EX5_SPIN(N,1u-(s.tick&1u));
        D3D11_BOX span{start,0,0,UINT(start+sizeof(Rows)),1,1};
        ctx->UpdateSubresource(s.histories.Get(),0,&span,w.data(),0,0);
    }
    static void valid(const Rows& p,const Rows& v,const Rows& w){
        for(unsigned i=0;i<N;i++){
            require(isfinite(p[i].x+p[i].y+p[i].z+v[i].x+v[i].y+v[i].z+
                      w[i].x+w[i].y+w[i].z),"Nonfinite snapshot");
            require(p[i].y>=p[i].r-1e-7 && p[i].r>0,"Floor or radius failure");
        }
    }
    Rows patch(bool learned,bool adaptive){
        Rows p{},v{},w{};
        const float r=float(sqrt(1.68*2.)*.0005);
        for(unsigned i=0;i<N;i++){
            int k=i%48;
            p[i]={.00168f*((k%4)-1.5f)+(i>=48?.16f:0),r+(k/16)*.00168f,
                  .00168f*(((k/4)%4)-1.5f),r};
            w[i]={float(int(i%7)-3),.5f,4,0};
        }
        Pose tool{0,.0085f,0,0,0,12};
        auto s=make(p,v,tool);s->learned=learned;s->adaptive=adaptive;
        uploadSpin(*s,w);
        unsigned expected=0;
        for(int step=0;step<24;step++){
            Pose to=tool;
            to.x+=step<8?.00025f:step<16?-.001f:0.f;
            unsigned div=step<8?2:step<16?4:1;
            if(adaptive)expected+=div-1;
            require(intervals(tool,to,adaptive)==(adaptive?div:1),"Unexpected substep count");
            s->advance(ctx.Get(),to,1);tool=to;
            auto out=read<Rows>(target.Get());
            auto u=read<Rows>(s->buffers[1].Get());
            auto spin=read<Rows>(s->histories.Get(),EX5_SPIN(N,1u-(s->tick&1u)));
            valid(out,u,spin);
            for(unsigned i=0;i<N;i++)require(out[i].r==p[i].r,"Changed radius");
            if(step==0){
                auto info=read<array<U4,N>>(s->histories.Get(),EX5_HEADER(0));
                bool overflowPage=false;
                for(auto a:info)overflowPage|=a.x!=0&&a.y>4;
                require(overflowPage,"Spill path not exercised");
                if(adaptive){
                    auto arg=read<U4>(s->histories.Get(),1);
                    unsigned local=0;
                    for(auto a:info)local+=a.z;
                    require(local==48,"Incorrect local membership");
                    require(arg.x==1&&arg.y==1&&arg.z==1&&arg.w==N,"Incorrect active dispatch count");
                    array<bool,N> seen{};
                    for(auto entry:read<array<U4,N>>(s->histories.Get(),EX5_LIST(N))){
                        require(entry.x<N && !seen[entry.x],"Invalid or duplicate active index");
                        seen[entry.x]=true;
                    }
                }
            }
        }
        s->advance(ctx.Get(),tool,0);
        auto counts=read<ContactStats>(s->histories.Get());
        require(counts.evaluations>0&&counts.retained>0&&!counts.overflow,"History allocation/reuse failed");
        require(s->passes==expected && s->observations==3 && !s->skipped,"Observation schedule failed");
        cout<<"patch learned="<<learned<<" auto="<<adaptive<<" extra="<<s->passes
            <<" evaluated="<<counts.evaluations<<" retained="<<counts.retained<<" lost="<<counts.overflow<<"\n";
        return read<Rows>(target.Get());
    }
    void sparse(){
        // Noncontiguous IDs, an empty dispatch and waking one grain
        // exercise reuse of the compact list across endpoint passes.
        Rows p{},v{};
        for(unsigned i=0;i<N;i++){
            p[i]={.008f*float(int(i%12)-6),.001f,.008f*float(int(i/12)-4),.001f};
            v[i].r=36;
        }
        Pose tool{.20f,.02f,0,0,0,12};
        auto s=make(p,v,tool);
        s->advance(ctx.Get(),tool,1);
        auto arg=read<U4>(s->histories.Get(),1);
        require(!arg.x&&!arg.w,"Empty bed dispatch mismatch");
        auto empty=read<Rows>(target.Get());
        require(!memcmp(p.data(),empty.data(),sizeof(Rows)),"Moved a sleeping owner");
        array<UINT,N> wake{};
        wake.back()=1;
        ctx->UpdateSubresource(s->buffers[6].Get(),0,nullptr,wake.data(),0,0);
        for(unsigned i=0;i<N;i+=7)v[i].r=0;
        ctx->UpdateSubresource(s->buffers[1].Get(),0,nullptr,v.data(),0,0);
        s->advance(ctx.Get(),tool,1);
        arg=read<U4>(s->histories.Get(),1);
        require(arg.x==1&&arg.w==(N+6)/7+1,"Missing wake or invalid sparse dispatch");
        auto ids=read<array<U4,N>>(s->histories.Get(),EX5_LIST(N));
        array<bool,N> active{};
        for(unsigned j=0;j<arg.w;j++){
            auto id=ids[j].x;
            require(id<N&&!active[id],"Invalid sparse ID");
            active[id]=true;
        }
        for(unsigned i=0;i<N;i++)require(active[i]==(i%7==0||i==N-1),"Wrong awake set");
        cout<<"sparse dispatch empty=0 active="<<arg.w<<" woken=1"<<endl;
    }
    void surfaceTest(){
        Rows init{},v{};
        Pose tool{0,.050f,0,0,0,12};
        for(unsigned i=0;i<N;i++)init[i]={.006f*float(int(i%12)-6),.05094f,.018f+.004f*(i/12),.0009f};
        for(unsigned i=0;i<12;i++) init[i].z=.058f;
        auto run=[&](bool learned){
            auto s=make(init,v,tool);s->adaptive=false;
            s->learned=learned;
            Pose to=tool;to.y+=.00023f;
            s->advance(ctx.Get(),to,1);
            auto first=read<array<U4,N>>(s->histories.Get(),EX6_SURFACE(N,0));
            auto u=read<Rows>(s->buffers[1].Get());
            unsigned active=0;
            for(auto record:first)active+=record.x!=0;
            require(active>=12,"Unexpected surface memory");
            to.y-=.006f;
            s->advance(ctx.Get(),to,1);
            for(auto record:read<array<U4,N>>(s->histories.Get(),EX6_SURFACE(N,0)))
                require(!record.x,"Stale contact state on separation");
            return u;
        };
        auto on=run(true),off=run(false);
        require(memcmp(on.data(),off.data(),sizeof(Rows))==0,"Pool switch changed isolated wall response");
        cout<<"PASS surface history, separation and isolated wall independence"<<endl;
    }
    void flight(){
        Rows p{},v{};
        for(unsigned i=0;i<N;i++)p[i]={.008f*float(int(i%12)-6),.120f,.008f*float(int(i/12)-4),.001f};
        Pose tool{.20f,.02f,0,0,0,12};
        auto s=make(p,v,tool);
        s->advance(ctx.Get(),tool,1);
        auto u=read<Rows>(s->buffers[1].Get());
        for(auto a:u)require(a.x==0 && a.z==0 && abs(a.y/h+9.80665f)<1.e-4,"Free-fall drift");
        auto x=read<Rows>(target.Get());
        const double drop=.5*9.80665*h*h;
        for(unsigned i=0;i<N;i++)require(abs((p[i].y-x[i].y)-drop)<1.e-7,"Incorrect free-flight displacement");
        cout<<"drop_um="<<(p[0].y-x[0].y)*1.e6<<endl;
        cout<<"freefall grains="<<N<<" ax=0 ay="<<u[0].y/h<<" az=0\n";
    }
    void unsupported(){
        // An exactly touching stack in free flight has no grounded contact.
        Rows p{},v{};
        constexpr float r=1.f/1024;
        for(unsigned i=0;i<N;i++)
            p[i]={.005f*float(int(i/6)-8),.0859375f+2*r*(i%6),0,r};
        Pose tool{.20f,.02f,0,0,0,12};
        auto s=make(p,v,tool);
        s->advance(ctx.Get(),tool,4);
        auto a=read<Rows>(target.Get());
        float lo=1.,hi=-1.;
        for(unsigned i=0;i<N;i++){
            float dy=p[i].y-a[i].y;
            lo=min(lo,dy);hi=max(hi,dy);
        }
        cout<<"unsupported columns min_drop_mm="<<1000*lo<<" max_drop_mm="<<1000*hi<<endl;
        const float drop=.5f*9.80665f*(4*h)*(4*h);
        require(abs(lo-drop)<.000002f&&abs(hi-drop)<.000002f&&hi-lo<.000005f,"Support without a foundation");
    }
    void loaded(){
        // 14 six-sphere columns, four extra top loads. Apply an external
        // impulse to the top sphere at each tick. Keep that owner awake.
        const Pose tool{.20f,.02f,0,0,0,12};
        for(int load=1;load<=4;load++){
            Rows p{},v{};
            for(unsigned i=0;i<N;i++){
                unsigned column=i/6;
                float r=.00069f+.000055f*column;
                p[i]={.017f*float(int(column)-8),float(2*(i%6)+1)*r,0,r};
            }
            auto s=make(p,v,tool);
            array<double,14> speeds{},compression{};
            for(int step=0;step<240;step++){
                for(unsigned k=0;k<14;k++){
                    Grain& top=v[6*k+5];top.y-=load*9.80665f*h;top.r=0;
                }
                ctx->UpdateSubresource(s->buffers[1].Get(),0,nullptr,v.data(),0,0);
                s->advance(ctx.Get(),tool,1);
                v=read<Rows>(s->buffers[1].Get());
                if(step<192)continue;
                auto a=read<Rows>(target.Get());
                for(unsigned k=0;k<14;k++)for(unsigned j=0;j<6;j++){
                    unsigned i=6*k+j;
                    require(isfinite(a[i].y+v[i].y)&&a[i].y>=a[i].r-1e-7,"Column escaped floor");
                    speeds[k]+=v[i].y*v[i].y;
                    if(j)compression[k]=max(compression[k],1.-(a[i].y-a[i-1].y)/(2.*a[i].r));
                }
            }
            unsigned settled=0;
            double worst=0,speed=0;
            for(unsigned k=0;k<14;k++){
                double rms=sqrt(speeds[k]/(6*48));
                settled+=rms<.025 && compression[k]<.05;
                worst=max(worst,compression[k]);speed=max(speed,rms);
            }
            cout<<"load_weights="<<load<<" settled_of_14="<<settled<<" peak_tail_fraction="<<worst
                <<" worst_rms_m_s="<<speed<<endl;
            require(settled==14,"Loaded column lost equilibrium");
        }
    }
    void rail(){
        Rows p{},v{};
        const float r=.0009165151f;
        for(int i=0;i<int(N);i++)p[i]={-.18f,.005f*(1+i%6),-.085f+.01f*(i/6),r};
        for(float angle:{-.11f,.21f}){
            const float c=cosf(angle),b=sinf(angle);
            p[0]={.0545f,.126f+c*(.024f+r),b*(.024f+r),r};
            Pose tool{0,.126f,0,angle,0,12};
            auto s=make(p,v,tool);
            s->advance(ctx.Get(),tool,16);
            auto start=read<Rows>(target.Get())[0];
            for(int k=0;k<30;k++)s->advance(ctx.Get(),tool,8);
            auto end=read<Rows>(target.Get())[0];
            double dy=(end.y-start.y)*1000.,dz=1000.*((end.y-start.y)*b+(end.z-start.z)*c);
            cout<<"rail pitch="<<angle<<" dy_mm="<<dy<<" dz_mm="<<dz<<endl;
            require(angle<0?(abs(dy)<.01&&abs(dz)<.01):(dy< -50. && dz>0),"Rail check failed");
        }
    }
    void impacts(){
        int gains=0,approaching=0,spinning=0;
        double peak=0;
        for(int batch=0;batch<3;batch++){
            Rows p{},v{},w{};
            Pose tool{.20f,.02f,0,0,0,12};
            for(unsigned k=0;k<N/2;k++){
                int j=48*batch+k;
                float r=.00073f+.00005f*(j%9);
                float speed=.035f+.012f*(j%19);
                float slip=.003f*(j%17);
                for(int b=0;b<2;b++){
                    int i=2*k+b,sign=2*b-1;
                    p[i]={.014f*float(int(k%8)-4)+sign*r,.120f,.014f*float(int(k/8)-3),r};
                    v[i]={-speed*sign,0,slip*sign,0};
                    w[i]={0,float(10*(j%9)),0,0};
                }
            }
            auto s=make(p,v,tool);
            uploadSpin(*s,w);s->advance(ctx.Get(),tool,1);
            auto u=read<Rows>(s->buffers[1].Get());
            auto spin=read<Rows>(s->histories.Get(),EX5_SPIN(N,0));
            valid(read<Rows>(target.Get()),u,spin);
            for(unsigned i=0;i<N;i+=2){
                auto energy=[&](const Rows& a,const Rows& b){
                    double sum=0;
                    for(unsigned k=i;k<i+2;k++){
                        // Equal masses. Subtract the common gravity translation.
                        double vy=.5*(a[k].y-a[k^1].y);
                        sum+=a[k].x*a[k].x+vy*vy+a[k].z*a[k].z+
                            .4*p[k].r*p[k].r*(b[k].x*b[k].x+b[k].y*b[k].y+b[k].z*b[k].z);
                    }
                    return sum;
                };
                double ratio=energy(u,spin)/energy(v,w);
                peak=max(peak,ratio);gains+=ratio>1.000001;
                approaching+=u[i].x>u[i+1].x;
                spinning+=abs(spin[i].y-w[i].y)>.01f;
            }
        }
        cout<<"pair impacts=144 excess_energy="<<gains<<" peak_ratio="<<peak
            <<" approaching="<<approaching<<" changed_spin="<<spinning<<"\n";
        require(!gains&&spinning>100,"Impact energy or spin failed");
    }
};
}
int main(int argc,char** argv)try{
    require(argc==2,"Expected shader directory");
    SetPriorityClass(GetCurrentProcess(),IDLE_PRIORITY_CLASS);
    DWORD_PTR mask,available;
    if(GetProcessAffinityMask(GetCurrentProcess(),&mask,&available))SetProcessAffinityMask(GetCurrentProcess(),mask&(~mask+1));
    Harness h(argv[1]);
    cout<<setprecision(10);
    h.sparse();h.surfaceTest();h.flight();h.unsupported();h.impacts();h.rail();h.loaded();
    Rows learned=h.patch(true,true),analytic=h.patch(false,true),whole=h.patch(true,false);
    require(memcmp(learned.data(),analytic.data(),sizeof(Rows))!=0,"Learned aggregation inactive");
    require(memcmp(learned.data(),whole.data(),sizeof(Rows))!=0,"Substeps had no effect");
    for(int i=48;i<96;i++)require(abs(whole[i].y-learned[i].y)<.00001,"Outer patch advanced at microstep rate");
    check(h.dev->GetDeviceRemovedReason(),"D3D11 WARP failed");
    cout<<"PASS software D3D11, no hardware timing\n";
    return 0;
}catch(const exception& e){cerr<<"Software test failed: "<<e.what()<<"\n";return 1;}
