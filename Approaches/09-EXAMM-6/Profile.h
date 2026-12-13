// Optional isolated profiling run. No queries or GPU waits during normal simulation.
// Begin/end a disjoint range per Queue with nonzero steps. The benchmark
// deliberately does not nest this pass inside the whole-scene GPU timer.
struct ProfileTimers {
    atomic<bool> enabled{false};
    mutex lock;
    double totals[6]{};
    ComPtr<ID3D11Query> range;
    // Up to 16 nominal ticks per callback, 3 microsteps, global prediction,
    // solution, observation and one final render copy.
    ComPtr<ID3D11Query> times[128];
    unsigned kinds[128]{},size=0;
    bool active=false;
    void begin(ID3D11Device* dev,ID3D11DeviceContext* ctx,bool advancing){
        active=advancing&&enabled.load();
        if(!active)return;
        if(!range){
            D3D11_QUERY_DESC d{D3D11_QUERY_TIMESTAMP_DISJOINT,0};
            if(FAILED(dev->CreateQuery(&d,&range))){active=false;return;}
            d.Query=D3D11_QUERY_TIMESTAMP;
            for(auto& t:times)if(FAILED(dev->CreateQuery(&d,&t))){
                range.Reset();active=false;enabled=false;return;
            }
        }
        size=0;ctx->Begin(range.Get());ctx->End(times[0].Get());
    }
    void mark(ID3D11DeviceContext* ctx,unsigned k){
        if(!active)return;
        kinds[++size]=k;ctx->End(times[size].Get());
    }
    template<typename T> bool get(ID3D11DeviceContext* ctx,ID3D11Query* q,T& v){
        for(unsigned attempt=0;attempt<5000;++attempt){
            HRESULT hr=ctx->GetData(q,&v,sizeof(v),0);
            if(hr==S_OK)return true;
            if(hr!=S_FALSE)return false;
            Sleep(1);
        }
        return false;
    }
    void finish(ID3D11DeviceContext* ctx){
        if(!active)return;
        active=false;ctx->End(range.Get());
        D3D11_QUERY_DATA_TIMESTAMP_DISJOINT data{};
        if(!get(ctx,range.Get(),data)||data.Disjoint||!data.Frequency)return;
        double elapsed[5]={};
        UINT64 t,prev=0;
        for(unsigned i=0;i<=size;i++){
            if(!get(ctx,times[i].Get(),t)||t<prev)return;
            if(i)elapsed[kinds[i]]+=(t-prev)*1000./data.Frequency;
            prev=t;
        }
        lock_guard<mutex> g(lock);
        for(int i=0;i<5;i++)totals[i]+=elapsed[i];
        totals[5]++;
    }
};
