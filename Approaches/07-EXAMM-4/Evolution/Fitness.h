#pragma once
#include "../../03-EXAMM/ContactLab/fitness/Device.h"
#undef ERROR
#include "../../03-EXAMM/ContactLab/resting/Loads.h"
#include <limits>

namespace student {
// Material stiffness and Coulomb envelope are known. Regress a bounded
// stiffness correction and a dimensionless signed fraction of that envelope.
template<class F> F decodeForce(const double* x,F y){
    const double k=max(25.,300.*x[6]+20.*y.fn);
    const double cn=.5*x[8]*sqrt(k*x[2]*.000013);
    y.fn=max(0.,(k*x[3]*.000020+cn*x[4])/.032);
    y.ft*=x[10]*y.fn;
    return y;
}
// Inputs use unsigned slip speed. Convert the shear output back to the
// signed coordinate of each of the two-dimensional impact fixtures.
struct Contact {
    fit::Network net;
    void reset(){net.reset();}
    auto step(const double* raw){
        double x[11];copy_n(raw,11,x);
        x[3]=min(x[3],2.2);x[4]=clamp(x[4],-1.,1.);x[5]=min(abs(x[5]),1.);
        auto f=decodeForce(x,net.step(x));
        if(raw[5]<0)f.ft=-f.ft;
        return f;
    }
};

// Compare relative centre trajectories through compression, rebound and
// free travel. Integrate both paths independently at the reference step.
inline double trajectory(Contact& model,int split){
    double sum=0;unsigned points=0;
    for(auto& trial:fit::impact_detail::suite(split)){
        auto& c=trial.c;
        double q=0,u=c.a.v.x-c.b.v.x,ref=0,rv=u;
        double distance=max(1.e-7,u*sqrt(c.m/c.kn));
        double x[]={c.ra/.0016,c.rb/.0016,c.m/13.e-6,0,0,0,c.kn/300.,c.kt/300.,c.zn/.25,c.zt/.25,c.mu};
        model.reset();
        for(int t=0;t<768;t++){
            if(ref>0)rv-=2.e-6*max(0.,c.kn*ref+c.cn*rv)/c.m;
            if(q>0){
                x[3]=q/.000020;x[4]=u;
                u-=2.e-6*.032*model.step(x).fn/c.m;
            }else model.reset();
            ref+=rv*2.e-6;q+=u*2.e-6;
            if(!isfinite(q))return 10.;
            sum+=min(100.,pow((q-ref)/distance,2));++points;
        }
    }
    return sqrt(sum/points);
}

// Sustained GPU streaming bandwidth, including read and write bytes.
// This is an effective bandwidth probe, not a physical DRAM counter.
inline double streamGBs(fit::Meter& m){
    auto a=m.rw(8*1024*1024,16),b=m.rw(8*1024*1024,16);
    const UINT clear[]={11,29,31,47};m.ctx->ClearUnorderedAccessViewUint(a.uav.Get(),clear);
    const char src[]=R"(
        RWStructuredBuffer<uint4> x : register(u0);
        RWStructuredBuffer<uint4> y : register(u1);
        [numthreads(256,1,1)]
        void Copy(uint i:SV_DispatchThreadID){y[i]=x[i]+uint4(i,13,17,19);}
    )";
    ComPtr<ID3DBlob> code,error;
    ok(D3DCompile(src,sizeof(src)-1,"stream",nullptr,nullptr,"Copy","cs_5_0",D3DCOMPILE_OPTIMIZATION_LEVEL3,0,&code,&error),"Stream kernel");
    ComPtr<ID3D11ComputeShader> shader;
    ok(m.dev->CreateComputeShader(code->GetBufferPointer(),code->GetBufferSize(),nullptr,&shader),"Stream shader");
    m.ctx->CSSetShader(shader.Get(),nullptr,0);
    vector<double> samples;
    for(int k=0;k<8;++k){
        ID3D11UnorderedAccessView* views[]={a.uav.Get(),b.uav.Get()};
        m.ctx->CSSetUnorderedAccessViews(0,2,views,nullptr);
        auto& t=m.times[0];
        m.ctx->Begin(t.range.Get());m.ctx->End(t.start.Get());
        m.ctx->Dispatch(32768,1,1);
        m.ctx->End(t.end.Get());m.ctx->End(t.range.Get());
        auto range=m.get<D3D11_QUERY_DATA_TIMESTAMP_DISJOINT>(t.range.Get());
        auto begin=m.get<UINT64>(t.start.Get()),end=m.get<UINT64>(t.end.Get());
        if(k>0&&!range.Disjoint&&end>begin)
            samples.push_back(2.*128*1024*1024*range.Frequency/(end-begin)/1e9);
        swap(a,b);
    }
    ID3D11UnorderedAccessView* none[2]={};
    m.ctx->CSSetUnorderedAccessViews(0,2,none,nullptr);
    require(samples.size()>=4,"Stream calibration failed");
    sort(samples.begin(),samples.end());return samples[samples.size()/2];
}
struct Terms {
    fit::Metrics impact;
    fit::Measurement device;
    rest::RestScore load;
    double mse,force,track,stream;
    int words,params;
    double trafficUs()const{
        // Per contact: 11 inputs, two outputs, old and new recurrent state.
        return M*(52.+8.*words)/(1000.*stream);
    }
    double loss()const{
        return 1000*force+2*track+2.5*impact.energy+2*impact.penetration+
            2*impact.stability+2.*impact.gains/impact.n+4*load.loss+
            .045*device.us+.025*trafficUs()+.035*words+.001*params;
    }
};
inline void replaceAll(string& text,const string& key,const string& value){
    size_t at=0;
    while((at=text.find(key,at))!=string::npos){
        text.replace(at,key.size(),value);at+=value.size();
    }
}
inline void exportKernel(const fit::Network& net,const Path& dest){
    require(net.stateWords>=1&&net.stateWords<=3,"Deployment profile requires one to three recurrent values");
    string code=fit::emit(net,"/*NETWORK*/");
    for(int k=0;k<net.stateWords;k++)
        replaceAll(code,"history["+to_string(k)+"*count+slot]",string("hidden.")+"xyz"[k]);
    require(code.find("history[")==string::npos,"Bad state mapping");
    ofstream gpu(dest);gpu.exceptions(ios::failbit|ios::badbit);
    gpu<<"// Generated by EXAMM - 4. See Evolution for the exact model and selection.\n"
          "float sig(float a){return 1/(1+exp(-a));}\n"
          "float2 evolvedContact(float x[11],bool frameNo,inout float3 hidden){\n"
       <<code<<"\nreturn force;\n}\n";
}
}
