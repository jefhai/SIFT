// CPU by default. Device creation only occurs after explicit --hardware.
#define SIFT_REPLAY_LIBRARY
#include "../../../03-EXAMM/ContactLab/gpu/Replay.cpp"
#include <tuple>
#include <iostream>
struct float2{float x,y;};
float2 operator+(float a,float2 b){return {a+b.x,a+b.y};}
float2 operator*(float2 a,float2 b){return {a.x*b.x,a.y*b.y};}
#include "Models.inc"
using Eval=decltype(&DEM5021::evolvedImpulse);
using Result=array<float,4>;
constexpr int lanes=64;
struct Obs{float dt,ra,rb,m,d,u,v,kn,kt,zn,zt,mu,xi1,xi2,reuse,pad;};
static_assert(sizeof(Obs)==64);
string source(Path p){
    ifstream f(p);require(bool(f),"Missing "+p.string());
    return {istreambuf_iterator<char>(f),{}};
}
vector<Obs> histories(const Path& data){
    vector<vector<Obs>> sequences;
    istringstream manifest(source(data/"manifest.csv"));string line;
    while(getline(manifest,line)){
        size_t comma=line.find(',');
        if(line.substr(comma+1,5)!="test,")continue;
        istringstream rows(source(data/line.substr(0,comma)/"impulses.csv"));
        getline(rows,line);
        while(getline(rows,line)){
            replace(line.begin(),line.end(),',',' ');
            Obs a{};int pair,t;double j;
            istringstream s(line);
            s>>pair>>t>>a.dt>>a.ra>>a.rb>>a.m>>a.d>>a.u>>a.v>>a.kn>>a.kt>>a.zn>>a.zt>>a.mu>>j>>j>>j>>a.xi1>>a.xi2;
            if(t==0)sequences.emplace_back();
            require(s&&int(sequences.back().size())==t,"Input sequence error");
            a.reuse=t>0;a.d=max(a.d,0.f);sequences.back().push_back(a);
        }
    }
    vector<vector<Obs>> columns(lanes);
    size_t n=0;
    for(auto& seq:sequences){
        auto& dst=*min_element(columns.begin(),columns.end(),[](auto& a,auto& b){return a.size()<b.size();});
        dst.insert(dst.end(),seq.begin(),seq.end());n+=seq.size();
    }
    require(n==2258&&sequences.size()==888,"Unexpected test split");
    vector<Obs> out;
    for(unsigned frame=0;frame<L;frame++)for(auto& c:columns){
        require(c.size()&&c.size()<=L,"History overflow");out.push_back(c[frame%c.size()]);
    }
    return out;
}
struct Model{
    string name,profile;
    Eval eval;
    bool packed,law;
    ComPtr<ID3DBlob> binary;
    vector<Result> cpu;
};
ComPtr<ID3DBlob> compile(const string& src){
    ComPtr<ID3DBlob> bin,error;
    auto hr=D3DCompile(src.data(),src.size(),"audit",nullptr,nullptr,"Evaluate","cs_5_0",D3DCOMPILE_OPTIMIZATION_LEVEL3,0,&bin,&error);
    if(FAILED(hr)&&error)throw runtime_error((char*)error->GetBufferPointer());
    ok(hr,"Shader compile");return bin;
}
vector<Model> prepare(Path root,const vector<Obs>& rows){
    vector<Model> all;
    auto add=[&](string name,Eval eval,bool law){
        bool pack=law&&eval;
        string src=string("#define PACK ")+(pack?"1":"0")+"\n#define LEARN "+(eval?"1":"0")+"\n#define BOUNDED "+(law?"1":"0")+"\n";
        if(eval)src+=source(root/"Winners"/name/"Genome.hlsl")+"\n";
        src+=source(root/"Hardware/Contact.hlsl");
        Model m{name,law?"bounded":"inference",eval,pack,law,compile(src),{}};
        array<float2,lanes> state{};
        for(const Obs& x:rows){
            auto& h=state[m.cpu.size()%lanes];
            if(!x.reuse)h={};
            auto a=eval?eval(x.dt,x.ra,x.rb,x.m,x.d,x.u,x.v,x.kn,x.kt,x.zn,x.zt,x.mu,x.reuse!=0,h):float2{1,1};
            if(pack)h={float((_Float16)h.x),float((_Float16)h.y)};
            float jn=0,jt=0;
            if(law){
                auto mt=x.m/3.5f;
                auto drag=x.kt*x.dt+2*x.zt*sqrt(x.kt*x.m);
                auto trial=hypot(x.kt*x.xi1+drag*x.v,x.kt*x.xi2)*(mt*x.dt/(mt+x.dt*drag));
                jn=min(x.m*max(0.f,1.25f*x.u+min(.08f,.20f*x.d/x.dt))*a.x,
                       x.m*max(0.f,x.u+sqrt(x.u*x.u+x.kn/x.m*x.d*x.d)));
                jt=min(x.mu*jn,trial*a.y);
            }
            require(isfinite(jn+jt+a.x+a.y),"Nonfinite CPU prediction");
            m.cpu.push_back({a.x,a.y,jn,jt});
        }
        all.push_back(std::move(m));
    };
    add("Analytical",nullptr,true);
    for(auto [name,fn]:vector<pair<string,Eval>>{
        {"DEM-5021",DEM5021::evolvedImpulse},{"DEM-6451",DEM6451::evolvedImpulse},{"DEM-8933",DEM8933::evolvedImpulse},
        {"Blend-5021",Blend5021::evolvedImpulse},{"Blend-6451",Blend6451::evolvedImpulse},{"Blend-8933",Blend8933::evolvedImpulse}
    }){add(name,fn,false);add(name,fn,true);}
    return all;
}
struct Device:GPU {
    ComPtr<ID3D11Query> range,begin,end;
    View f32,fp16,result,probe;
    ComPtr<ID3D11Buffer> read;
    explicit Device(const vector<Obs>& rows):GPU(array<float,L*T*11>{}.data()){
        range=newQuery(D3D11_QUERY_TIMESTAMP_DISJOINT);begin=newQuery(D3D11_QUERY_TIMESTAMP);end=newQuery(D3D11_QUERY_TIMESTAMP);
        D3D11_BUFFER_DESC d={};d.ByteWidth=UINT(rows.size()*sizeof(Obs));d.StructureByteStride=sizeof(Obs);
        d.BindFlags=D3D11_BIND_SHADER_RESOURCE;d.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
        D3D11_SUBRESOURCE_DATA init{rows.data(),0,0};
        ok(dev->CreateBuffer(&d,&init,in.ReleaseAndGetAddressOf()),"Creating observations");
        ok(dev->CreateShaderResourceView(in.Get(),nullptr,input.ReleaseAndGetAddressOf()),"Creating observations view");
        ctx->CSSetShaderResources(0,1,input.GetAddressOf());
        f32=rw(M,8);fp16=rw(M,4);result=rw(M,16);probe=rw(L*lanes,16);
        d={};d.ByteWidth=L*lanes*16;d.Usage=D3D11_USAGE_STAGING;d.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
        ok(dev->CreateBuffer(&d,nullptr,&read),"Readback");
    }
    void set(ComPtr<ID3DBlob> binary){
        ComPtr<ID3D11ComputeShader> shader;
        ok(dev->CreateComputeShader(binary->GetBufferPointer(),binary->GetBufferSize(),nullptr,&shader),"Shader");
        ctx->CSSetShader(shader.Get(),nullptr,0);
    }
    template<class Work> double time(Work f){
        ctx->Begin(range.Get());ctx->End(begin.Get());
        f();ctx->End(end.Get());ctx->End(range.Get());
        auto r=get<D3D11_QUERY_DATA_TIMESTAMP_DISJOINT>(range.Get());
        auto a=get<UINT64>(begin.Get()),b=get<UINT64>(end.Get());
        return !r.Disjoint&&b>a?double(b-a)*1.e6/r.Frequency:0;
    }
    void clearViews(){
        ID3D11UnorderedAccessView* v[3]={};ctx->CSSetUnorderedAccessViews(0,3,v,nullptr);
    }
    double stream(ofstream& samples){
        // Each dispatch transfers two 128 MiB buffers, one read and one write.
        set(compile(R"(RWStructuredBuffer<uint4> a:register(u0);RWStructuredBuffer<uint4> b:register(u1);
        [numthreads(256,1,1)]void Evaluate(uint i:SV_DispatchThreadID){b[i]=a[i]+uint4(i,31,127,1023);})"));
        auto a=rw(8*1024*1024,16),b=rw(8*1024*1024,16);
        const UINT seed[]={1,2,3,4};ctx->ClearUnorderedAccessViewUint(a.uav.Get(),seed);
        vector<double> values;
        for(int pass=0;pass<10;pass++){
            ID3D11UnorderedAccessView* v[]={a.uav.Get(),b.uav.Get()};ctx->CSSetUnorderedAccessViews(0,2,v,nullptr);
            double us=time([&](){ctx->Dispatch(32768,1,1);});
            clearViews();swap(a,b);
            if(pass&&us>0){values.push_back(2.*128*1024*1024/(1000*us));samples<<"Copy,stream,"<<pass<<','<<us<<'\n';}
        }
        require(values.size()>=5,"Too many disjoint stream timestamps");
        sort(values.begin(),values.end());return values[values.size()/2];
    }
    void profile(const Model& m,ofstream& summary,ofstream& samples,double stream){
        set(m.binary);
        ID3D11UnorderedAccessView* v[]={(m.packed?fp16:f32).uav.Get(),result.uav.Get(),probe.uav.Get()};
        ctx->CSSetUnorderedAccessViews(0,3,v,nullptr);
        vector<double> values;
        for(int pass=0;pass<10;pass++){
            double us=time([&](){
                for(unsigned f=0;f<L;f++){
                    const UINT step[]={M,f,0,0};
                    ctx->UpdateSubresource(constants.Get(),0,nullptr,step,0,0);
                    ctx->Dispatch(M/128,1,1);
                }
            })/L;
            if(pass&&us>0){values.push_back(us);samples<<m.name<<','<<m.profile<<','<<pass<<','<<us<<'\n';}
        }
        clearViews();
        require(values.size()>=5,"Too many disjoint timestamps");
        sort(values.begin(),values.end());
        ctx->CopyResource(read.Get(),probe.data.Get());
        D3D11_MAPPED_SUBRESOURCE map{};
        ok(ctx->Map(read.Get(),0,D3D11_MAP_READ,0,&map),"CPU comparison");
        auto actual=(const Result*)map.pData;
        double factor=0,impulse=0;
        for(size_t row=0;row<m.cpu.size();row++)for(int j=0;j<4;j++){
            double e=abs(double(actual[row][j])-m.cpu[row][j]);
            if(!isfinite(e))e=1e10;
            double& peak=j<2?factor:impulse;peak=max(peak,e);
        }
        ctx->Unmap(read.Get(),0);
        double med=values[values.size()/2];
        cout<<m.name<<' '<<m.profile<<" median "<<med<<" us, scale error "<<factor<<", impulse error "<<impulse<<" Ns"<<endl;
        summary<<m.name<<','<<m.profile<<','<<M<<','<<m.cpu.size()<<','<<(m.eval?(m.packed?4:8):0)<<','
               <<med<<','<<values.front()<<','<<values.back()<<','<<stream<<','<<factor<<','<<impulse<<endl;
        require(factor<(m.packed?.003:.0001)&&impulse<1.e-7,"CPU/GPU parity failed");
    }
};
int main(int argc,char** argv)try{
    require((argc==3&&string(argv[2])=="--cpu")||(argc==4&&string(argv[2])=="--hardware"),"ContactAudit5 EVOLUTION --cpu OR --hardware DEST");
    const Path root=argv[1];
    auto rows=histories(root.parent_path()/"Data");
    auto all=prepare(root,rows);
    cout<<"CPU references complete, "<<all.size()<<" shaders compiled for "<<rows.size()<<" lane steps per model"<<endl;
    if(argc==3)return 0;
    Path dest=argv[3];require(filesystem::create_directories(dest),"Choose a new results folder");
    Device d(rows);
    ComPtr<IDXGIDevice> dx;ComPtr<IDXGIAdapter> adapter;DXGI_ADAPTER_DESC desc{};
    ok(d.dev.As(&dx),"Adapter query");ok(dx->GetAdapter(&adapter),"Adapter");ok(adapter->GetDesc(&desc),"GPU description");
    ofstream detail(dest/"adapter.txt");
    for(auto c:desc.Description){if(!c)break;detail<<char(c<128?c:'?');}detail<<'\n';
    ofstream summary(dest/"summary.csv"),samples(dest/"samples.csv");
    summary.exceptions(ios::failbit|ios::badbit);samples.exceptions(ios::failbit|ios::badbit);
    summary<<setprecision(10)<<"model,profile,slots,replay_rows,state_bytes,median_us,min_us,max_us,effective_copy_GBs,max_scale_error,max_impulse_error_Ns\n";
    samples<<setprecision(10)<<"model,profile,pass,us\n";
    double stream=d.stream(samples);
    for(auto& m:all)d.profile(m,summary,samples,stream);
    return 0;
}catch(const exception& e){cerr<<e.what()<<endl;return 1;}
