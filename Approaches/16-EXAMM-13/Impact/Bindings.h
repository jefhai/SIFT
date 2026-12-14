// Only the interactive DLL has a sphere. The benchmark's buffer layout and
// shader dispatches remain unchanged. Preserve the last 16 words of u7 when
// clearing grain activity. This avoids a GPU -> CPU -> GPU loop per sample.
struct Launch { Axis body{},velocity{}; };
struct Impact {
    ComPtr<ID3D11ComputeShader> begin,step,message,finish,end,display;
    ComPtr<ID3D11Buffer> output;
    ComPtr<ID3D11Buffer> packet;
    ComPtr<ID3D11UnorderedAccessView> writePacket;
    Launch pending{};
    bool active=false;
    static constexpr unsigned words=16;
    void initialize(ID3D11Device* dev,const auto& load){
        load("BallBegin.cso",begin);
        load("BallStepGrains.cso",step);
        load("BallMessage.cso",message);
        load("BallFinish.cso",finish);
        load("BallEnd.cso",end);
        load("BallDisplay.cso",display);
        D3D11_BUFFER_DESC d={};
        d.ByteWidth=d.StructureByteStride=16;
        d.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
        d.BindFlags=D3D11_BIND_UNORDERED_ACCESS;
        check(dev->CreateBuffer(&d,nullptr,&packet),"Sphere display allocation failed");
        check(dev->CreateUnorderedAccessView(packet.Get(),nullptr,&writePacket),"Sphere display view failed");
    }
    void publish(ID3D11DeviceContext* ctx){
        // Pack the four scalar words into a float4 with the renderer's stride.
        ctx->CSSetUnorderedAccessViews(0,1,writePacket.GetAddressOf(),nullptr);
        ctx->CSSetShader(display.Get(),nullptr,0);
        ctx->Dispatch(1,1,1);
    }
};
