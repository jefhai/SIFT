// Offline scene with the archived Grain integrator and a generic panel.
#define SIFT_BAKE
#define main archived_baker
#include "../../02-Grain/Grain.cpp"
#undef main
#include <iomanip>
#include <iostream>
#include <string>

namespace {
constexpr int samples=145;
constexpr float halfCrop=.034f,maskDistance=.004f;
struct Experiment{
    const char *name,*split;
    float x,z,yaw,turn,width,length,thickness,gap;
    int strips; // zero for a solid, negative for a perforated panel
    float dropAngle,tilt,depth,travel,release;
    int liftFrames;
};
// Position and size fields in millimetres here. Angles in radians.
constexpr Experiment work[]={
    {"001-PlainLift-train","train", -72,-55, 0,0, 26,24,2,0,0, 1.08f,.10f,26,20,.97f,29},
    {"002-ObliquePush-train","train", 68,-46, 1.52f,-.22f, 30,22,2.4f,0,0, 1.28f,.76f,31,25,1.26f,40},
    {"003-FastSlats-train","train", 0,57, -1.3f,.28f, 30,28,1.8f,3.2f,5, 1.15f,-.04f,22,20,.83f,26},
    {"004-PerforatedLift-train","train", -76,56, 2.76f,.22f, 29,26,2,5,-2, .93f,.10f,30,19,1.12f,33},
    {"005-TurningRamp-train","train", 79,60, -2.31f,-.88f, 23,31,1.9f,0,0, 1.02f,.29f,24,18,-.96f,42},
    {"006-WideSlots-train","train", 2,-58, .79f,.56f, 32,21,2.5f,5,4, .82f,.12f,35,22,1.24f,23},
    {"007-CrossPush-valid","valid", -135,8, -1.84f,.12f, 23,25,2.2f,0,0, 1.29f,.61f,32,23,1.07f,36},
    {"008-PivotSlats-valid","valid", 131,2, -.39f,-.60f, 27,28,1.7f,2.6f,6, .88f,.16f,27,21,-1.02f,30},
    {"009-TurningHoles-test","test", -42,0, 2.23f,-1.16f, 31,31,2.2f,4.8f,-3, .99f,.06f,23,21,1.16f,28},
    {"010-DeepReverse-test","test", 44,2, -.67f,.95f, 28,29,2,3.9f,4, 1.19f,-.14f,19,24,-1.08f,29}
};
float metres(float x){return x*.001f;}
struct Panel{
    Axis c[16]{},half[16]{};
    unsigned boxes=0,selected=0;
    float margin=maskDistance,padding=0;
    explicit Panel(const Experiment& e){
        auto add=[&](float x,float z,float dx,float dz){
            if(boxes==16||dx<=0||dz<=0||abs(x)+dx/2>17||abs(z)+dz/2>17)
                throw runtime_error("Invalid panel extent");
            c[boxes]={metres(x),0,metres(z),0};
            half[boxes++]={metres(dx/2),metres(e.thickness/2),metres(dz/2),0};
        };
        if(!e.strips){add(0,0,e.width,e.length);return;}
        int holes=e.strips<0?-e.strips:e.strips-1;
        float wt=(e.width-holes*e.gap)/(holes+1),ht=(e.length-holes*e.gap)/(holes+1);
        for(int i=0;i<=holes;i++){
            float x=(wt-e.width)/2+i*(wt+e.gap);
            add(x,0,wt,e.length);
            if(e.strips<0 && i<holes){
                for(int j=0;j<=holes;j++)add(x+(wt+e.gap)/2,(ht-e.length)/2+j*(ht+e.gap),e.gap,ht);
            }
        }
    }
};
static_assert(sizeof(Panel)==528);
Pose sample(const Experiment& e,int f){
    auto ramp=[&](int first,int n){return clamp(float(f-first)/n,0.f,1.f);};
    float enter=ramp(10,26),push=ramp(36,27),rise=ramp(63,e.liftFrames);
    float tip=ramp(72+e.liftFrames,18);
    float pitch=e.dropAngle+(e.tilt-e.dropAngle)*push+(e.release-e.tilt)*tip;
    float yaw=e.yaw+e.turn*(.75f*push+.25f*rise);
    float d=(push-.5f)*e.travel;
    float y=72+(e.depth-72)*enter+(86-e.depth)*rise;
    float clearance=y-.5f*(e.length*abs(sinf(pitch))+e.thickness*abs(cosf(pitch)));
    if(clearance<3)throw runtime_error("Panel too close to tray");
    return {metres(e.x+d*sinf(e.yaw)),metres(y),metres(e.z+d*cosf(e.yaw)),pitch,yaw,12};
}
string code(const Path& path){
    auto b=readFile(path);
    return string(b.begin(),b.end());
}
void shaders(const Path& source,const Path& scratch){
    string src=code(source/"../../02-Grain/Contacts.hlsl");
    auto replace=[&](const string& a,const string& b){
        auto i=src.find(a);
        if(i==string::npos || src.find(a,i+1)!=string::npos)throw runtime_error("Grain shader changed");
        src.replace(i,a.size(),b);
    };
    auto a=src.find("    if(moving &&"),b=src.find("    wake[id]=0;",a);
    if(a==string::npos||b==string::npos)throw runtime_error("Grain wake logic changed");
    src.replace(a,b-a,"    if(moving && all(abs(p.xyz-center.xyz)<.034)) {\n"
        "        float3 q=localSpace(p.xyz-center.xyz);\n"
        "        if(all(abs(q)<float3(.021,.007,.021)))v.w=0;\n    }\n");
    replace("#include \"../Scoop.hlsl\"",code(source/"Panels.hlsl"));
    replace("applyScoop(p,v,r,pos[id].xyz,true);","applyPanel(p,v,r);");
    ofstream(scratch/"Combined.hlsl",ios::binary)<<src;
    for(const char* entry:{"Predict","Solve","IndexCrop","ObserveCrop"}){
        ComPtr<ID3DBlob> blob,errors;
        HRESULT hr=D3DCompile(src.data(),src.size(),"Combined.hlsl",nullptr,nullptr,entry,"cs_5_0",
            D3DCOMPILE_OPTIMIZATION_LEVEL3,0,&blob,&errors);
        if(errors)cerr<<static_cast<const char*>(errors->GetBufferPointer())<<endl;
        check(hr,"Panel shader compilation failed");
        ofstream out(scratch/(string(entry)+".cso"),ios::binary);
        if(!out.write(static_cast<const char*>(blob->GetBufferPointer()),blob->GetBufferSize()))
            throw runtime_error("Shader write failed");
    }
}
struct Output{Grain p;unsigned valid;};
static_assert(sizeof(Output)==20);
struct Crop{
    ComPtr<ID3D11ComputeShader> index,observe;
    ComPtr<ID3D11Buffer> constant,result,staging;
    ComPtr<ID3D11UnorderedAccessView> resultView;
    ComPtr<ID3D11ShaderResourceView> ids,member;
    vector<unsigned> selected;
    vector<Grain> grains;
    vector<unsigned char> valid;
    Crop(ID3D11Device* device,const Path& dir,const Experiment& e,Panel& panel,const Grain* bed){
        auto createShader=[&](const char *name,ComPtr<ID3D11ComputeShader>& target){
            auto blob=readFile(dir/name);
            check(device->CreateComputeShader(blob.data(),blob.size(),nullptr,&target),"Crop shader");
        };
        createShader("IndexCrop.cso",index);createShader("ObserveCrop.cso",observe);
        vector<unsigned> membership(N);
        for(unsigned i=0;i<N;i++){
            if(abs(bed[i].x-metres(e.x))<halfCrop && abs(bed[i].z-metres(e.z))<halfCrop){
                selected.push_back(i);
                membership[i]=1;
            }
        }
        if(selected.size()<20000||selected.size()>60000)throw runtime_error("Crop size out of range");
        panel.selected=unsigned(selected.size());
        valid.resize(panel.selected);grains.resize(panel.selected);
        auto upload=[&](const vector<unsigned>& data,ComPtr<ID3D11ShaderResourceView>& view){
            ComPtr<ID3D11Buffer> buf;
            D3D11_BUFFER_DESC d{};d.ByteWidth=unsigned(4*data.size());d.StructureByteStride=4;
            d.BindFlags=D3D11_BIND_SHADER_RESOURCE;d.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;
            D3D11_SUBRESOURCE_DATA initial{data.data(),0,0};
            check(device->CreateBuffer(&d,&initial,&buf),"Crop IDs");
            check(device->CreateShaderResourceView(buf.Get(),nullptr,&view),"Crop SRV");
        };
        upload(selected,ids);upload(membership,member);
        D3D11_BUFFER_DESC d{};d.ByteWidth=sizeof(Panel);d.BindFlags=D3D11_BIND_CONSTANT_BUFFER;
        D3D11_SUBRESOURCE_DATA init{&panel,0,0};
        check(device->CreateBuffer(&d,&init,&constant),"Panel constants");
        d={};d.ByteWidth=panel.selected*sizeof(Output);d.StructureByteStride=sizeof(Output);
        d.MiscFlags=D3D11_RESOURCE_MISC_BUFFER_STRUCTURED;d.BindFlags=D3D11_BIND_UNORDERED_ACCESS;
        check(device->CreateBuffer(&d,nullptr,&result),"Crop result");
        check(device->CreateUnorderedAccessView(result.Get(),nullptr,&resultView),"Crop UAV");
        d={};d.ByteWidth=panel.selected*sizeof(Output);d.Usage=D3D11_USAGE_STAGING;d.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
        check(device->CreateBuffer(&d,nullptr,&staging),"Crop staging buffer");
    }
    void read(ID3D11DeviceContext* ctx,State& sim,const Grain* bed){
        ID3D11UnorderedAccessView *u[8]={},*none[8]={};
        for(int i=0;i<7;i++)u[i]=sim.uav[i].Get();
        u[7]=resultView.Get();
        ID3D11ShaderResourceView *v[2]={ids.Get(),member.Get()},*empty[2]={};
        ctx->CSSetUnorderedAccessViews(0,8,u,nullptr);
        ctx->CSSetShaderResources(0,2,v);
        ctx->CSSetConstantBuffers(0,1,sim.constant.GetAddressOf());
        const UINT clear[4]={};
        ctx->ClearUnorderedAccessViewUint(u[2],clear);
        ctx->CSSetShader(index.Get(),nullptr,0);ctx->Dispatch((N+255)/256,1,1);
        ctx->CSSetShader(observe.Get(),nullptr,0);ctx->Dispatch((UINT(selected.size())+127)/128,1,1);
        ctx->CSSetUnorderedAccessViews(0,8,none,nullptr);ctx->CSSetShaderResources(0,2,empty);
        ctx->CopyResource(staging.Get(),result.Get());
        D3D11_MAPPED_SUBRESOURCE map{};
        check(ctx->Map(staging.Get(),0,D3D11_MAP_READ,0,&map),"Crop download");
        auto rows=static_cast<const Output*>(map.pData);
        bool ok=true;
        for(size_t i=0;i<selected.size();i++){
            auto p=rows[i].p;grains[i]=p;valid[i]=uint8_t(rows[i].valid);
            ok&=p.r==bed[selected[i]].r && abs(p.x)<.252f && abs(p.z)<.177f && p.y>=0 && p.y<.50f && rows[i].valid<=1;
        }
        ctx->Unmap(staging.Get(),0);
        if(!ok)throw runtime_error("Particle bound, radius or mask failure");
    }
};

void capture(ID3D11Device* device,ID3D11DeviceContext* ctx,const Path& root,const Grain* bed,const Experiment& e){
    Panel panel(e);
    Crop crop(device,root,e,panel,bed);
    State state(device,nullptr,bed,root);
    {
        vector<Grain> asleep(N,{0,0,0,36});
        ctx->UpdateSubresource(state.buffers[1].Get(),0,nullptr,asleep.data(),0,0);
    }
    ctx->CSSetConstantBuffers(1,1,crop.constant.GetAddressOf());
    Pose entry=sample(e,0);
    Constants first{frame(entry),frame(entry),N,0,9.80665f,.56f};
    ctx->UpdateSubresource(state.constant.Get(),0,nullptr,&first,0,0);
    state.advance(ctx,entry,0);
    const Path dir=root/e.name;
    if(!filesystem::create_directory(dir))throw runtime_error("Use a new output directory");
    ofstream pos(dir/"particles.bin",ios::binary),mask(dir/"valid.bin",ios::binary),
        poses(dir/"pose.bin",ios::binary),ids(dir/"ids.bin",ios::binary),
        meta(dir/"input.json",ios::binary),audit(dir/"audit.csv",ios::binary);
    for(auto stream:{&pos,&mask,&poses,&ids,&meta,&audit})stream->exceptions(ios::badbit|ios::failbit);
    ids.write(reinterpret_cast<const char*>(crop.selected.data()),panel.selected*4);ids.close();
    audit<<"frame,valid,above55,above70,moved_1mm,mean_y_mm,peak_y_mm\n";
    cout<<"Begin "<<e.name<<" "<<panel.selected<<" grains"<<endl;
    unsigned lifted=0,finalHigh=0,maxMotion=0;
    for(int j=0;j<samples;j++){
        Pose p=sample(e,j);
        if(j)state.advance(ctx,p,4);
        crop.read(ctx,state,bed);
        unsigned valid=0,high=0,tip=0,moved=0;
        double sum=0;float peak=0;
        for(unsigned k=0;k<panel.selected;k++){
            Grain a=crop.grains[k],b=bed[crop.selected[k]];
            if(!j && memcmp(&a,&b,sizeof(Grain)))throw runtime_error("Different starting state");
            float x=a.x-b.x,y=a.y-b.y,z=a.z-b.z;
            moved+=x*x+y*y+z*z>1e-6f;
            high+=a.y>.055f;tip+=a.y>.070f;
            valid+=crop.valid[k];peak=max(peak,a.y);sum+=a.y;
        }
        if(valid<panel.selected/3)throw runtime_error("Excess crop contamination");
        if(j<=10 && moved)throw runtime_error("Nonstationary seed");
        lifted=max(lifted,high);finalHigh=high;maxMotion=max(maxMotion,moved);
        poses.write(reinterpret_cast<const char*>(&p),20);
        pos.write(reinterpret_cast<const char*>(crop.grains.data()),panel.selected*sizeof(Grain));
        mask.write(reinterpret_cast<const char*>(crop.valid.data()),panel.selected);
        audit<<j<<','<<valid<<','<<high<<','<<tip<<','<<moved<<','<<sum*1000/panel.selected<<','<<peak*1000<<'\n';
    }
    pos.close();poses.close();mask.close();audit.close();
    if(!maxMotion)throw runtime_error("No movement detected");
    float x=metres(e.x),z=metres(e.z);
    meta<<setprecision(10)<<"{\n  \"name\": \""<<e.name<<"\",\n  \"split\": \""<<e.split
        <<"\",\n  \"frames\": "<<samples<<",\n  \"grains\": "<<panel.selected<<",\n  \"dt\": 0.008333333333333333,"
        <<"\n  \"crop_xz\": ["<<x-halfCrop<<", "<<x+halfCrop<<", "<<z-halfCrop<<", "<<z+halfCrop
        <<"],\n  \"margin\": "<<maskDistance<<",\n  \"boxes\": [\n";
    for(unsigned k=0;k<panel.boxes;k++){
        const auto& c=panel.c[k];const auto& h=panel.half[k];
        meta<<"    ["<<c.x<<", "<<c.y<<", "<<c.z<<", "<<h.x<<", "<<h.y<<", "<<h.z<<"]"
            <<(k+1<panel.boxes?",\n":"\n");
    }
    meta<<"  ]\n}\n";meta.close();
    cout<<"Done "<<e.name<<" max moved "<<maxMotion<<" peak above 55 mm "<<lifted<<" final "<<finalHigh<<endl;
    ctx->ClearState();check(device->GetDeviceRemovedReason(),"GPU device removed");
}
}

int wmain(int argc,wchar_t** argv)try{
    if(argc<4 || argc>5)throw runtime_error("Capture.exe SOURCE BED OUTPUT [START_CASE]");
    Path src=argv[1],root=argv[3];
    int first=argc==5?stoi(argv[4]):1;
    if(first<1||first>int(size(work)))throw runtime_error("Case outside range");
    filesystem::create_directories(root);
    shaders(src,root);
    auto data=readFile(argv[2],N*sizeof(Grain));
    ofstream manifest(root/"manifest.csv",ios::binary);
    manifest.exceptions(ios::badbit|ios::failbit);
    manifest<<"folder,split,frames,grains,dt\n";
    ComPtr<ID3D11Device> device;
    ComPtr<ID3D11DeviceContext> ctx;
    check(D3D11CreateDevice(nullptr,D3D_DRIVER_TYPE_HARDWARE,nullptr,0,nullptr,0,D3D11_SDK_VERSION,&device,nullptr,&ctx),"D3D11 hardware");
    for(const auto& e:work){
        if(&e-work>=first-1)capture(device.Get(),ctx.Get(),root,reinterpret_cast<const Grain*>(data.data()),e);
        const Path dir=root/e.name;
        if(!filesystem::exists(dir/"input.json"))throw runtime_error("Incomplete prior case");
        auto n=filesystem::file_size(dir/"ids.bin")/4;
        manifest<<e.name<<','<<e.split<<','<<samples<<','<<n<<",0.008333333333333333"<<endl;
    }
    manifest.close();
    cout<<"PASS "<<size(work)<<" cases x "<<samples<<" samples"<<endl;
    return 0;
}catch(const exception& err){cerr<<err.what()<<endl;return 1;}
