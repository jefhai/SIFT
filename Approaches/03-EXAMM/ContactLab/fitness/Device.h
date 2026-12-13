#pragma once
#define SIFT_REPLAY_LIBRARY
#include "../gpu/Replay.cpp"
#include "Network.h"
#include <mutex>

namespace fit {
// Generate a specialized, fused, one-step-delay shader for this actual genome.
// Weight constants are compiled in, as in the deployment microbenchmark.
inline string emit(const Network& g,string src){
    require(g.maxLag<=1,"This fitness experiment uses one-step recurrent links");
    ostringstream s,stores;
    vector<int> state(g.activeNodes,-1);
    int words=0;
    auto scalar=[](double w){ostringstream t;t<<"("<<scientific<<setprecision(11)<<w<<")";return t.str();};
    for(int i=0;i<g.activeNodes;i++){
        auto& n=g.nodes[i];
        bool fixed=n.input>=0&&(n.input<3||n.input>=6);
        bool delayed=any_of(g.skips.begin(),g.skips.end(),[&](auto e){return e.src==i;});
        if(n.kind || (delayed&&!fixed)){
            state[i]=words++;
            s<<"float prev"<<i<<"=frameNo?history["<<state[i]<<"*count+slot]:0;\n";
            stores<<"history["<<state[i]<<"*count+slot]=n"<<i<<";\n";
        }
    }
    require(words==g.stateWords,"GPU and CPU state layout disagreement");
    int output[2]={-1,-1};
    for(int i=0;i<g.activeNodes;i++){
        auto& n=g.nodes[i];
        if(n.output>=0) output[n.output]=i;
        if(n.input>=0){
            s<<"float n"<<i<<"=tanh(x["<<n.input<<"]+"<<scalar(n.w[0])<<");\n";continue;
        }
        s<<"float n"<<i<<"; {float v=0.0";
        for(auto& e:g.skips)if(e.dst==i){
            if(state[e.src]>=0)s<<"+prev"<<e.src;
            else s<<"+(frameNo?n"<<e.src<<":0)";
            s<<"*"<<scalar(e.w);
        }
        for(auto& e:g.links)if(e.dst==i)s<<"+n"<<e.src<<"*"<<scalar(e.w);
        s<<";\n";
        for(int j=0;j<9;j++)s<<"const float w"<<j<<"="<<scalar(n.w[j])<<";";
        if(n.kind)s<<"float h=prev"<<i<<";";
        switch(n.kind){
        case 0:s<<"n"<<i<<"=tanh(v+w0);";break;
        case 3:s<<"float z=sig(v*w3+h*w4+w5);n"<<i<<"=z*h+(1-z)*tanh(v*w0+h*w1+w2);";break;
        case 4:s<<"float z=sig(w2+h*w1+v*w0);n"<<i<<"=(1-z)*h+z*tanh(w5+v*w3+w4*z*h);";break;
        case 5:s<<"float z=sig(w2+h*w1+v*w0),r=sig(w5+v*w3+h*w4);n"<<i<<"=h*z+(1-z)*tanh(w8+v*w6+w7*r*h);";break;
        case 6:s<<"float z=sig(v+w4),q=h*w3;n"<<i<<"=tanh(tanh(q*v*(w0+2)+q*(w1+1)+v*(w2+1)+w5)*(1-z)+z*h);";break;
        default:throw runtime_error("Unsupported contact cell");
        }
        s<<"}\n";
    }
    s<<stores.str()<<"float2 force=float2(n"<<output[0]<<",n"<<output[1]<<");";
    string marker="/*NETWORK*/";
    src.replace(src.find(marker),marker.size(),s.str());
    return src;
}
struct Measurement {double us,drift;};
struct Meter:GPU {
    string shared;
    View state;
    mutex lock;
    struct Interval {ComPtr<ID3D11Query> range,start,end;};
    array<Interval,8> times;
    Meter(const float* x,Path shader):GPU(x),state(rw(64*M,4)){
        ifstream f(shader);shared=string(istreambuf_iterator<char>(f),{});
        require(shared.find("/*NETWORK*/")!=string::npos,"Missing shader template");
        for(auto& t:times){
            t.range=newQuery(D3D11_QUERY_TIMESTAMP_DISJOINT);
            t.start=newQuery(D3D11_QUERY_TIMESTAMP);t.end=newQuery(D3D11_QUERY_TIMESTAMP);
        }
    }
    Measurement measure(const Network& g,const Batch& check,int rounds){
        auto code=emit(g,shared);
        ComPtr<ID3DBlob> bin,diag;
        HRESULT hr=D3DCompile(code.data(),code.size(),"contact",nullptr,nullptr,"Evaluate","cs_5_0",
                              D3DCOMPILE_OPTIMIZATION_LEVEL3,0,&bin,&diag);
        if(FAILED(hr)&&diag)throw runtime_error((const char*)diag->GetBufferPointer());
        ok(hr,"Compile contact");
        require(g.stateWords<=64 && rounds>=3 && rounds<=7,"Invalid timing dimensions");
        lock_guard<mutex> guard(lock);
        ComPtr<ID3D11ComputeShader> shader;
        ok(dev->CreateComputeShader(bin->GetBufferPointer(),bin->GetBufferSize(),nullptr,&shader),"Create shader");
        ctx->CSSetShader(shader.Get(),nullptr,0);
        ID3D11UnorderedAccessView* views[]={state.uav.Get(),output.uav.Get(),replay.uav.Get()};
        ctx->CSSetUnorderedAccessViews(0,3,views,nullptr);
        for(int p=0;p<=rounds;p++){
            auto& t=times[p];
            ctx->Begin(t.range.Get());ctx->End(t.start.Get());
            for(unsigned f=0;f<L;f++){
                const unsigned c[]={M,f,0,0};
                ctx->UpdateSubresource(constants.Get(),0,nullptr,c,0,0);
                ctx->Dispatch(M/128,1,1);
            }
            ctx->End(t.end.Get());ctx->End(t.range.Get());
        }
        ID3D11UnorderedAccessView* none[3]{};
        ctx->CSSetUnorderedAccessViews(0,3,none,nullptr);
        ctx->CopyResource(staging.Get(),replay.data.Get());
        D3D11_MAPPED_SUBRESOURCE map{};
        ok(ctx->Map(staging.Get(),0,D3D11_MAP_READ,0,&map),"Verify predictions");
        const float* out=(const float*)map.pData;
        double error=0;
        for(unsigned i=0;i<L*T;i++)for(int k=0;k<2;k++){
            double e=abs(double(out[i*2+k])-check[i][k]);
            error=isfinite(e)?max(error,e):1e9;
        }
        ctx->Unmap(staging.Get(),0);
        vector<double> samples;
        for(int p=1;p<=rounds;p++){
            auto& t=times[p];
            auto range=get<D3D11_QUERY_DATA_TIMESTAMP_DISJOINT>(t.range.Get());
            auto a=get<UINT64>(t.start.Get()),b=get<UINT64>(t.end.Get());
            if(!range.Disjoint&&b>a)samples.push_back((b-a)*1e6/range.Frequency/L);
        }
        require(samples.size()>=2,"Invalid GPU timestamps");
        sort(samples.begin(),samples.end());
        return {samples[samples.size()/2],error};
    }
};
}
