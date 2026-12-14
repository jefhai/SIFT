// The common harness supplies a D3D11 device, clock queries and the input reader.
// Its two shader slots here contain Index and Exchange. No MPM kernels are used.
#define PAIR_AUDIT
#include "../../16-EXAMM-13/Table5/Measure.cpp"
#undef PAIR_AUDIT
#include <sstream>
#include <map>

struct alignas(16) Genome{
    UINT n,tick,layer,rounds;
    float parameters[32];
};
static_assert(sizeof(Genome)==144);
struct Graph:Sand{
    Storage u[8];
    UINT n=0;
    vector<Vec> initial,motion;
    ComPtr<ID3D11Buffer> weights;
    Graph(const Seeds& seed,UINT maxN):Sand(seed,3){
        buffer(0,maxN,16);buffer(1,32768,4);buffer(2,maxN,4);
        buffer(3,maxN,16);buffer(4,maxN,16);buffer(5,maxN*horizon,16);
        for(int i=0;i<6;i++)u[i]=buffers[i];
        for(int i=6;i<8;i++){
            buffer(0,maxN,16);u[i]=buffers[0];
        }
        D3D11_BUFFER_DESC b={};b.ByteWidth=maxN*horizon*16;
        b.Usage=D3D11_USAGE_STAGING;b.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
        staging.Reset();
        check(dev->CreateBuffer(&b,nullptr,&staging),"Forecast staging");
        b={};b.ByteWidth=sizeof(Genome);b.BindFlags=D3D11_BIND_CONSTANT_BUFFER;
        check(dev->CreateBuffer(&b,nullptr,&weights),"Genome constants");
        ctx->CSSetConstantBuffers(0,1,weights.GetAddressOf());
    }
    void seedFrom(const Input& data){
        float diameter=data.d==2?.0072f:.0136f;
        n=data.n;
        initial.assign(n,Vec{});motion.assign(n,Vec{});
        for(UINT i=0;i<n;i++)for(UINT k=0;k<data.d;k++){
            float a=data.observed[i].xyz[k],b=data.observed[n+i].xyz[k];
            initial[i].xyz[k]=(b-data.low())/diameter;
            motion[i].xyz[k]=(b-a)/diameter;
        }
    }
    void reset(){
        const UINT zero[4]={};
        D3D11_BOX region={0,0,0,n*16,1,1};
        ctx->UpdateSubresource(u[0].data.Get(),0,&region,initial.data(),0,0);
        ctx->UpdateSubresource(u[6].data.Get(),0,&region,motion.data(),0,0);
        ctx->ClearUnorderedAccessViewUint(u[4].view.Get(),zero);
        ID3D11UnorderedAccessView* views[8];
        for(int i=0;i<8;i++)views[i]=u[i].view.Get();
        ctx->CSSetUnorderedAccessViews(0,8,views,nullptr);
    }
    void simulate(Genome g,UINT steps){
        g.n=n;
        const UINT zero[4]={};
        const UINT threads=(n+127)/128;
        for(g.tick=0;g.tick<steps;g.tick++){
            for(g.layer=0;g.layer<=g.rounds;g.layer++){
                ctx->UpdateSubresource(weights.Get(),0,nullptr,&g,0,0);
                ctx->ClearUnorderedAccessViewUint(u[1].view.Get(),zero);
                ctx->CSSetShader(grid.Get(),nullptr,0);ctx->Dispatch(threads,1,1);
                ctx->CSSetShader(points.Get(),nullptr,0);ctx->Dispatch(threads,1,1);
            }
        }
        ID3D11UnorderedAccessView* none[8]={};
        ctx->CSSetUnorderedAccessViews(0,8,none,nullptr);
    }
    void sync(){
        auto barrier=query(D3D11_QUERY_EVENT);
        ctx->End(barrier.Get());ctx->Flush();
        require(get<BOOL>(barrier.Get())!=FALSE,"GPU synchronization failed");
    }
};

// Measure the distribution of particle interpenetration in diameter units.
struct Overlap{
    vector<int> heads,links;
    double pairs=0,depth=0,mean=0,samples=0;
    void sample(const Vec* points,int n,int d){
        const float diameter=d==2?.0072f:.0136f;
        heads.assign(128*128*(d==2?1:64),-1);links.resize(n);
        auto key=[](int x,int y,int z){return (x&127)+128*(y&127)+16384*(z&63);};
        double step=0;int count=0;
        for(int i=0;i<n;i++){
            auto a=points[i].xyz;
            int x=int(floor(a[0]/diameter)),y=int(floor(a[1]/diameter)),z=int(floor(a[2]/diameter));
            for(int k=z-(d==3);k<=z+(d==3);k++)
            for(int j=y-1;j<=y+1;j++)for(int l=x-1;l<=x+1;l++){
                for(int b=heads[key(l,j,k)];b>=0;b=links[b]){
                    auto p=points[b].xyz;
                    float s=0;
                    for(int m=0;m<3;m++){float v=p[m]-a[m];s+=v*v;}
                    if(s<diameter*diameter){step+=1-sqrt(s)/diameter;count++;}
                }
            }
            int c=key(x,y,z); links[i]=heads[c];heads[c]=i;
        }
        depth+=step;pairs+=count;samples++;mean+=count?step/count:0;
    }
};
void rollout(Graph& graph,const Input& data,Genome g,UINT length,int stride,const Path& capture){
    graph.seedFrom(data);
    UINT n=data.n;
    vector<Vec> output(n*length);
    auto& ctx=graph.ctx;
    // The prior blocking Map completes the previous forecast. Only the initial
    // untimed warmup needs a separate event, issued in main.
    auto start=Clock::now();
    graph.reset();
    ctx->Begin(graph.disjoint.Get());ctx->End(graph.start.Get());
    graph.simulate(g,length);
    ctx->End(graph.finish.Get());ctx->End(graph.disjoint.Get());
    D3D11_BOX range={0,0,0,n*length*16,1,1};
    ctx->CopySubresourceRegion(graph.staging.Get(),0,0,0,0,graph.u[5].data.Get(),0,&range);
    D3D11_MAPPED_SUBRESOURCE mapped{};
    check(ctx->Map(graph.staging.Get(),0,D3D11_MAP_READ,0,&mapped),"Blocking readback");
    memcpy(output.data(),mapped.pData,output.size()*16);
    ctx->Unmap(graph.staging.Get(),0);
    double ms=chrono::duration<double,milli>(Clock::now()-start).count();
    auto stamp=graph.get<D3D11_QUERY_DATA_TIMESTAMP_DISJOINT>(graph.disjoint.Get());
    auto a=graph.get<UINT64>(graph.start.Get()),b=graph.get<UINT64>(graph.finish.Get());
    require(!stamp.Disjoint&&stamp.Frequency>0&&b>a,"Invalid D3D11 timer");
    double gpu=1000.*double(b-a)/stamp.Frequency;
    // Preview output comes from the existing host readback, outside both
    // timers. The worker sees a complete file or no file at all.
    if(!capture.empty()){
        auto temp=capture;temp+=".tmp";
        ofstream f(temp,ios::binary);
        f.exceptions(ios::failbit|ios::badbit);
        f.write((const char*)output.data(),output.size()*sizeof(Vec));
        f.close();
        filesystem::rename(temp,capture);
    }
    double error=0,last=0,first=0,early=0,peak=0,pred=0,energy=0,tail=0;
    double bound=data.d==2?.8:.6;
    UINT outside=0;
    Overlap overlap;
    for(UINT t=0;t<length;t++){
        double mse=0,ke=0,ref=0;
        for(UINT i=0;i<n;i++){
            auto q=output[n*t+i];
            auto y=data.observed[(t+2)*n+i];
            auto old=data.observed[(t+1)*n+i];
            bool out=false;
            require(q.w==0&&(data.d==3||q.xyz[2]==0),"Invalid forecast");
            for(UINT k=0;k<data.d;k++){
                double p=q.xyz[k],prior=t?output[(t-1)*n+i].xyz[k]:old.xyz[k]-data.low();
                double v=p-prior,u=y.xyz[k]-old.xyz[k],e=p+data.low()-y.xyz[k];
                if(!isfinite(p)||abs(p)>8){cout<<"unstable"<<endl;return;}
                mse+=e*e;ke+=v*v;ref+=u*u;
                out|=p<-.00001||p>bound+.00001;
            }
            outside+=out;
        }
        if((t+1)%stride==0||t+1==length)overlap.sample(output.data()+n*t,n,data.d);
        last=sqrt(mse/n);error+=last;
        if(t==0)first=last;
        if(t<20)early+=last;
        peak=max(peak,ref);pred=max(pred,ke);
        energy+=abs(ke-ref);tail=ke;
    }
    double scale=max(peak,1.e-15);
    cout<<n<<" "<<ms/length<<" "<<gpu/length<<" "<<error/(length+1)<<" "<<error/length<<" "
        <<first<<" "<<early/min(20u,length)<<" "<<last<<" "<<energy/(length*scale)<<" "
        <<pred/scale<<" "<<tail/scale<<" "<<overlap.mean/overlap.samples<<" "
        <<overlap.pairs/(n*overlap.samples)<<" "<<outside<<endl;
}
int main(int argc,char** argv)try{
    require(argc==5||argc==6,"Runner DATA TEST DIM SCRATCH [PREVIEW_QUEUE]");
    int d=stoi(argv[3]);require(d==2||d==3,"Bad dimension");
    Path root=argv[1];
    Input example(root/"train",d,1);
    auto seed=example.seed(argv[4]);
    Graph graph(seed,20000);
    cout<<setprecision(12)<<"ready "<<graph.adapter<<endl;
    map<pair<string,int>,Input> cache;
    string line;
    bool warm=false;
    while(getline(cin,line)){
        istringstream in(line);
        Genome g{};string split;int scene,stride;UINT length;
        in>>split>>scene>>length>>stride>>g.rounds;
        require((split=="train"||split=="valid"||split=="test")&&scene>=1&&stride>0&&
                length>0&&length<=horizon&&g.rounds>=1&&g.rounds<=4,"Invalid request");
        for(auto& v:g.parameters)require(bool(in>>v)&&isfinite(v),"Invalid genotype");
        auto file=split=="test"?Path(argv[2]):root/split;
        if(split=="test")cache.clear();
        auto& data=cache.try_emplace({split,scene},file,d,scene).first->second;
        if(!warm){
            graph.seedFrom(data);graph.reset();graph.simulate(g,4);graph.sync();warm=true;
        }
        Path capture;
        int generation;
        if(argc==6 && in>>generation && generation>=0){
            require(split=="valid"&&scene==1&&length==horizon,"Only capture the fixed validation probe");
            capture=Path(argv[5])/("D"+to_string(d)+"-"+to_string(generation)+".raw");
        }
        rollout(graph,data,g,length,stride,capture);
    }
    return 0;
}catch(const exception& e){cerr<<e.what()<<endl;return 1;}
