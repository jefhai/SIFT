// Specialize the same D3D11 harness for EXAMM-13. The output tape
// reuses the travel bank after the final contact exchange of each step.
struct GraphSand:Sand{
    struct alignas(16) Uniform {
        float unused[32];
        UINT count,tick,pad[2];
    };
    static_assert(sizeof(Uniform)==144);
    array<Storage,8> grain;
    vector<Vec> state,delta;
    ComPtr<ID3D11ComputeShader> index,step,edges,message,finalLayer;
    ComPtr<ID3D11Buffer> cbuffer;
    GraphSand(const Seeds& a,UINT length):Sand(a,length),state(a.n),delta(a.n){
        auto folder=shaderDirectory()/to_string(s.dim);
        index=shader(folder/"IndexGrains.cso");step=shader(folder/"StepGrains.cso");
        edges=shader(folder/"IndexEdges.cso");message=shader(folder/"Message.cso");
        finalLayer=shader(folder/"Finish.cso");
        for(int j=0;j<8;j++){
            if(j==5){grain[j]=buffers[5];continue;}
            UINT cells=j==2?(s.dim==2?4096:32768):j==6?2*s.n:j==7?2097152:s.n;
            D3D11_BUFFER_DESC b={};
            b.StructureByteStride=(j==2||j==3||j==7)?4:16;
            b.ByteWidth=cells*b.StructureByteStride;
            b.BindFlags=D3D11_BIND_UNORDERED_ACCESS;
            b.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
            check(dev->CreateBuffer(&b,nullptr,&grain[j].data),"Graph buffer");
            check(dev->CreateUnorderedAccessView(grain[j].data.Get(),nullptr,&grain[j].view),"Graph view");
        }
        D3D11_BUFFER_DESC cb={};
        cb.ByteWidth=sizeof(Uniform);cb.BindFlags=D3D11_BIND_CONSTANT_BUFFER;
        check(dev->CreateBuffer(&cb,nullptr,&cbuffer),"Graph sample constants");
        for(UINT i=0;i<s.n;i++){
            state[i]=s.points[i].pos;
            state[i].w=s.dim==2?.0036f:.0068f;
            for(UINT k=0;k<s.dim;k++)delta[i].xyz[k]=2.5f*s.points[i].vel.xyz[k];
        }
    }
    void unbind(){
        ID3D11UnorderedAccessView* none[8]={};
        ctx->CSSetUnorderedAccessViews(0,8,none,nullptr);
    }
    void reset(){
        unbind();
        ctx->UpdateSubresource(grain[0].data.Get(),0,nullptr,state.data(),0,0);
        ctx->UpdateSubresource(grain[1].data.Get(),0,nullptr,delta.data(),0,0);
        const UINT zero[4]={},nan[4]={0x7fc00000,0x7fc00000,0x7fc00000,0x7fc00000};
        ctx->ClearUnorderedAccessViewUint(grain[6].view.Get(),zero);
        ctx->ClearUnorderedAccessViewUint(grain[5].view.Get(),nan);
        ID3D11UnorderedAccessView* views[8];
        for(int i=0;i<8;i++)views[i]=grain[i].view.Get();
        ctx->CSSetConstantBuffers(0,1,cbuffer.GetAddressOf());
        ctx->CSSetUnorderedAccessViews(0,8,views,nullptr);
    }
    void simulate(UINT count){
        Uniform frame{};frame.count=s.n;
        const UINT zero[4]={};
        auto run=[&](ID3D11ComputeShader* cs,UINT size){
            ctx->CSSetShader(cs,nullptr,0);
            ctx->Dispatch((s.n+size-1)/size,1,1);
        };
        for(UINT t=0;t<count;t++){
            frame.tick=t;
            ctx->UpdateSubresource(cbuffer.Get(),0,nullptr,&frame,0,0);
            ctx->ClearUnorderedAccessViewUint(grain[2].view.Get(),zero);
            ctx->ClearUnorderedAccessViewUint(grain[7].view.Get(),zero);
            run(index.Get(),256);run(step.Get(),128);
            for(int j=0;j<2;j++){
                ctx->ClearUnorderedAccessViewUint(grain[2].view.Get(),zero);
                run(edges.Get(),256);
                run(j?finalLayer.Get():message.Get(),128);
            }
        }
    }
};
