using System;
using System.IO;
using UnityEngine;
using UnityEngine.Rendering;
using System.Collections.Generic;
using System.Runtime.InteropServices;

[StructLayout(LayoutKind.Sequential)]
public struct Pose {
    public float x,y,z,pitch,yaw;
    public int slats;
    public Vector3 position => new Vector3(x,y,z);
    public Quaternion rotation => Quaternion.AngleAxis(yaw*Mathf.Rad2Deg,Vector3.up)*Quaternion.AngleAxis(pitch*Mathf.Rad2Deg,Vector3.right);
    public static Pose Default(int slots) => new Pose{x=.085f,y=.092f,z=.012f,pitch=.22f,yaw=-.15f,slats=slots};
}

// DLL code is loaded on demand once per process. Each scene gets a fresh world.
// Pending render callbacks retain native GPU resources past the scene boundary.
public sealed class ScenePhysics : IDisposable {
    // The graph controllers subdivide physical steps. The adaptive controllers
    // schedule extra position projections using the same telemetry layout.
    public static bool UsesSubsteps(string name)=>name=="TRACE" || name=="EXAMM3" || name=="EXAMM5" || name=="EXAMM6" || name=="EXAMM7";
    public static bool HasContacts(string name)=>name=="EXAMM2" || name=="EXAMM4" || UsesSubsteps(name);
    public static bool HasForecast(string name)=>name=="EXAMM" || HasContacts(name);
    [StructLayout(LayoutKind.Sequential)]
    public struct Telemetry {
        public float grams,forecast;
        public int level;
        public uint passes,samples,dropped,waits;
    }
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)] delegate void GetStatus(IntPtr state,out Telemetry data);
    GetStatus status;
    public Telemetry ReadStatus(){
        Telemetry snapshot=default;
        if(world!=IntPtr.Zero && status!=null)status(world,out snapshot);
        return snapshot;
    }
    // Contact solvers report directed pair counts for the latest eight-step sample.
    // Keep this separate from Status so the original DLL retains its ABI.
    [StructLayout(LayoutKind.Sequential)]
    public struct ContactStats {
        public uint evaluations,retained,sliding,overflow;
    }
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)] delegate void GetContacts(IntPtr state,out ContactStats data);
    GetContacts contacts;
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)] delegate void SetSubsteps(IntPtr state,int enabled);
    SetSubsteps setSubsteps,setLearned;
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)] delegate void Friction(float grainStatic,float grainSliding,float surfaceRatio,float rolling);
    Friction setFriction;
    public void SetFriction(float grainStatic,float grainSliding,float surfaceRatio,float rolling){
        if(world==IntPtr.Zero || setFriction==null)throw new InvalidOperationException("No friction model loaded");
        setFriction(grainStatic,grainSliding,surfaceRatio,rolling);
    }
    public void UseLearned(bool enable){
        if(world!=IntPtr.Zero)setLearned?.Invoke(world,enable?1:0);
    }
    public void UseShortSteps(bool enable){
        if(world!=IntPtr.Zero)setSubsteps?.Invoke(world,enable?1:0);
    }
    public ContactStats ReadContacts(){
        ContactStats snapshot=default;
        if(world!=IntPtr.Zero && contacts!=null)contacts(world,out snapshot);
        return snapshot;
    }
    [DllImport("kernel32",CharSet=CharSet.Unicode,SetLastError=true)] static extern IntPtr LoadLibraryW(string path);
    [DllImport("kernel32",CharSet=CharSet.Ansi,ExactSpelling=true)] static extern IntPtr GetProcAddress(IntPtr module,string name);
    static readonly Dictionary<string,IntPtr> code=new Dictionary<string,IntPtr>();
    IntPtr module, world, callback;
    T Bind<T>(string name) where T:Delegate {
        var p=GetProcAddress(module,name);
        if(p==IntPtr.Zero)throw new MissingMethodException(name);
        return Marshal.GetDelegateForFunctionPointer<T>(p);
    }
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)] delegate IntPtr Create(int seed);
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)] delegate IntPtr Open(IntPtr output,[MarshalAs(UnmanagedType.LPWStr)]string path);
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)] delegate IntPtr OpenVariant(IntPtr output,[MarshalAs(UnmanagedType.LPWStr)]string path,uint variant);
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)] delegate IntPtr Fetch();
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)] delegate IntPtr Enqueue(IntPtr state,ref Pose pose,int n);
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)] delegate IntPtr InsertGrains(IntPtr state,int offset,int count,IntPtr xyzw);
    InsertGrains insert;
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)] delegate IntPtr ExtractBasket(IntPtr state,ref Pose pose);
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)] delegate int ActiveGrains(IntPtr state);
    ExtractBasket extract;
    ActiveGrains active;
    Copy collected;
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)] delegate void Tick(IntPtr state,float dt,ref Pose pose);
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)] delegate int Copy(IntPtr state,IntPtr dest,int capacity);
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)] delegate double Weigh(IntPtr state);
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)] delegate void Release(IntPtr state);
    Release release;
    Tick tick;
    Copy read;
    Enqueue queue;
    [StructLayout(LayoutKind.Sequential)]
    struct BallCommand { public Vector4 body,velocity; }
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)] delegate int AttachBall(IntPtr state,IntPtr output);
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)] delegate IntPtr BallStep(IntPtr state,ref BallCommand shot,int n);
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)] delegate void CpuBallStep(IntPtr state,float dt,ref BallCommand shot,out Vector4 display);
    BallStep ballStep;
    CpuBallStep cpuBallStep;
    readonly Vector4[] cpuSphere=new Vector4[1];
    ComputeBuffer sphere;
    public ComputeBuffer Sphere=>sphere;
    Weigh mass;
    CommandBuffer events;
    GCHandle pin;
    Vector4[] staging;
    ComputeBuffer grains;
    public int Count {get;private set;}
    public double Kilograms => mass==null ? 8.35780756 : mass(world);
    public ComputeBuffer Data=>grains;
    public const int FullCount=1850398;
    GameContacts game;
    public bool Full=>queue!=null || game!=null;
    public int BufferCount=>game?.Length??Count;
    public void SetGameMaterials(Vector4 friction,Vector4[] profiles,float[] stiffness){
        game?.SetMaterials(friction,profiles,stiffness);
    }
    public ScenePhysics(string name,Pose pose,int variant=0,bool emptyTray=false,bool cleanup=false){
        try{
            string root=Path.Combine(Application.streamingAssetsPath,"Approaches");
            if((emptyTray || cleanup) && (name=="EXAMM16" || name=="EXAMM17" || name=="EXAMM18" || name=="EXAMM19" || name=="EXAMM20")){
                grains=new ComputeBuffer(FullCount,16);
                game=new GameContacts(grains,name,emptyTray,root,pose);
                Count=game.Length;
                return;
            }
            if(cleanup && (name!="Grain" || emptyTray))throw new ArgumentException("Unsupported cleanup model");
            if(name=="Lab"){
                // A static slice from the same granular bed keeps the menu light.
                Count=398000;
                var data=new Vector4[Count];
                using(var file=new BinaryReader(File.OpenRead(Path.Combine(root,"02-Grain","Bed.bin")))){
                    file.BaseStream.Seek(-16*Count,SeekOrigin.End);
                    for(int i=0;i<Count;i++)data[i]=new Vector4(file.ReadSingle(),file.ReadSingle(),file.ReadSingle(),file.ReadSingle());
                }
                grains=new ComputeBuffer(Count,16);
                grains.SetData(data);
                return;
            }
            string folder=name switch {
                "Talus"=>"01-Talus",
                "Grain"=>"02-Grain",
                "EXAMM"=>"03-EXAMM",
                "EXAMM2"=>"04-EXAMM-2",
                "TRACE"=>"05-TRACE",
                "EXAMM3"=>"06-EXAMM-3",
                "EXAMM4"=>"07-EXAMM-4",
                "EXAMM5"=>"08-EXAMM-5",
                "EXAMM6"=>"09-EXAMM-6",
                "EXAMM7"=>"10-EXAMM-7",
                "EXAMM8"=>"11-EXAMM-8",
                "EXAMM9"=>"12-EXAMM-9",
                "EXAMM10"=>"13-EXAMM-10",
                "EXAMM11"=>"14-EXAMM-11",
                "EXAMM12"=>"15-EXAMM-12",
                "EXAMM13"=>"16-EXAMM-13",
                "EXAMM14"=>"17-EXAMM-14",
                "EXAMM16"=>"19-EXAMM-16",
                _=>throw new InvalidOperationException("Unknown approach "+name)
            };
            string dir=Path.Combine(root,folder);
            // The player extensions retain each solver's own simulation.
            // Offline benchmarks continue to load the original DLLs directly.
            if(emptyTray && name=="Talus")throw new NotSupportedException("Cat Drop needs a 3D grain solver");
            string fileName=cleanup?Path.Combine(root,"Cleanup","Cleanup.dll"):
                emptyTray?Path.Combine(root,"Fun",name+"Fun.dll"):Path.Combine(dir,name switch {
                "EXAMM13"=>"Impact13.dll",
                "EXAMM14"=>"Impact14.dll",
                "EXAMM16"=>"EXAMM16.dll",
                _=>name+"Impact.dll"
            });
            if(!code.TryGetValue(fileName,out module)){
                module=LoadLibraryW(fileName);
                if(module==IntPtr.Zero)throw new Exception("Could not load "+Path.GetFileName(fileName)+" ("+Marshal.GetLastWin32Error()+")");
                code.Add(fileName,module);
            }
            release=Bind<Release>("Destroy");
            if(!emptyTray && !cleanup && name!="EXAMM16"){
                sphere=new ComputeBuffer(1,16);
                sphere.SetData(cpuSphere);
            }
            if(name!="Talus"){
                if(SystemInfo.graphicsDeviceType!=GraphicsDeviceType.Direct3D11)throw new Exception(name+" requires Direct3D 11");
                if(HasForecast(name))status=Bind<GetStatus>("Status");
                if(HasContacts(name))contacts=Bind<GetContacts>("Contacts");
                if(UsesSubsteps(name))setSubsteps=Bind<SetSubsteps>("Substeps");
                if(name=="EXAMM5" || name=="EXAMM6" || name=="EXAMM7")setLearned=Bind<SetSubsteps>("Learned");
                Count=emptyTray?0:FullCount;
                grains=new ComputeBuffer(FullCount,16);
                queue=Bind<Enqueue>("Queue");
                callback=Bind<Fetch>("Callback")();
                events=new CommandBuffer(){name="Sift / advance GPU contacts"};
                world=name=="EXAMM10"
                    ? Bind<OpenVariant>("OpenVariant")(grains.GetNativeBufferPtr(),dir,checked((uint)variant))
                    : Bind<Open>("Open")(grains.GetNativeBufferPtr(),dir);
                if(world==IntPtr.Zero)throw new Exception(Marshal.PtrToStringAnsi(Bind<Fetch>("Error")()));
                if(emptyTray)insert=Bind<InsertGrains>("Drop");
                else if(cleanup){
                    extract=Bind<ExtractBasket>("Extract");
                    active=Bind<ActiveGrains>("Active");
                    collected=Bind<Copy>("Collected");
                }
                else if(name=="EXAMM16")setFriction=Bind<Friction>("SiftSetFriction");
                else{
                    ballStep=Bind<BallStep>("QueueBall");
                    if(Bind<AttachBall>("AttachBall")(world,sphere.GetNativeBufferPtr())!=1)
                        throw new Exception("Cannot attach the sphere display buffer");
                }
            }else{
                tick=Bind<Tick>("Step");
                cpuBallStep=Bind<CpuBallStep>("StepBall");
                read=Bind<Copy>("Read");
                mass=Bind<Weigh>("Mass");
                staging=new Vector4[700000];
                pin=GCHandle.Alloc(staging,GCHandleType.Pinned);
                grains=new ComputeBuffer(staging.Length,16);
                world=Bind<Create>("Create")(29);
                if(world==IntPtr.Zero)throw new Exception("Cannot initialize Talus");
            }
            Advance(pose,0);
            Debug.Log(emptyTray?$"SIFT | empty tray with {fileName}":$"SIFT | loaded {fileName}, {Count} display particles, {Kilograms:F6} kg");
        }catch{Dispose();throw;}
    }
    public void Extract(Pose basket){
        if(game!=null)game.Extract(basket);
        else Submit(extract(world,ref basket));
    }
    public bool TryCollect(out Vector4[] removed){
        if(game!=null){
            if(!game.TryCollect(out removed))return false;
            Count-=removed.Length;
            return true;
        }
        removed=null;
        int n=active(world);
        if(n==-1)return false;
        if(n<0 || n>Count)throw new InvalidOperationException("Basket transfer failed");
        removed=new Vector4[Count-n];
        var dest=GCHandle.Alloc(removed,GCHandleType.Pinned);
        try{
            if(collected(world,dest.AddrOfPinnedObject(),removed.Length)!=removed.Length)
                throw new InvalidOperationException("Basket count changed during transfer");
        }finally{dest.Free();}
        Count=n;
        return true;
    }
    public void Drop(int offset,Vector4[] points){
        if(game!=null){game.Drop(grains,offset,points);Count=game.Length;return;}
        if(insert==null || world==IntPtr.Zero)throw new InvalidOperationException("No empty-tray solver");
        var source=GCHandle.Alloc(points,GCHandleType.Pinned);
        IntPtr packet;
        try{packet=insert(world,offset,points.Length,source.AddrOfPinnedObject());}
        finally{source.Free();}
        Submit(packet);
        Count=Math.Max(Count,offset+points.Length);
    }
    void Submit(IntPtr packet){
        if(packet==IntPtr.Zero)throw new InvalidOperationException(Marshal.PtrToStringAnsi(Bind<Fetch>("Error")()));
        events.Clear();
        events.IssuePluginEventAndData(callback,1,packet);
        Graphics.ExecuteCommandBuffer(events);
    }
    public void AdvanceBall(int steps,Vector4 body=default,Vector3 velocity=default){
        var shot=new BallCommand{body=body,velocity=velocity};
        if(cpuBallStep!=null){
            cpuBallStep(world,steps/480f,ref shot,out cpuSphere[0]);
            sphere.SetData(cpuSphere);
            ReadTalus();
            return;
        }
        events.Clear();
        events.IssuePluginEventAndData(callback,1,ballStep(world,ref shot,steps));
        Graphics.ExecuteCommandBuffer(events);
    }
    public void Advance(Pose pose,int steps){
        if(game!=null){game.Advance(pose,steps);return;}
        if(Full){
            Submit(queue(world,ref pose,steps));
        }else if(tick!=null){
            tick(world,steps/480f,ref pose);
            if(cpuSphere[0].w!=0){
                cpuSphere[0]=Vector4.zero;
                sphere.SetData(cpuSphere);
            }
            ReadTalus();
        }
    }
    void ReadTalus(){
        // A zero-duration tool switch can release the contents of the basket.
        Count=read(world,pin.AddrOfPinnedObject(),staging.Length);
        grains.SetData(staging,0,0,Count);
    }
    public void Validate(){
        Vector4[] points=new Vector4[Count];
        grains.GetData(points,0,0,Count);
        int lifted=0;
        double sum=0,mean=0;
        float top=0;
        foreach(var p in points){
            if(!(p.w>0 && p.w<.003f && Mathf.Abs(p.x)<.252f && p.y>=-.010f && p.y<.5f && Mathf.Abs(p.z)<.177f))
                throw new Exception("Invalid particle "+p.ToString("F6"));
            sum+=p.w*p.w*p.w*(Math.PI*4/3*1600);mean+=p.y;
            if(p.y>.075f)lifted++;
            top=Mathf.Max(top,p.y);
        }
        if(Full && Math.Abs(sum-8.35780756)>.00001)throw new Exception("Full bed lost mass");
        Debug.Log($"SIFT | checked {Count} grains, {Kilograms:F6} kg, {lifted} above 75 mm, mean {mean*1000/Count:F2} mm, top {top*1000:F2} mm");
    }
    public void Dispose(){
        game?.Dispose();game=null;
        if(world!=IntPtr.Zero){release(world);world=IntPtr.Zero;}
        if(pin.IsAllocated)pin.Free();
        events?.Release();events=null;
        sphere?.Release();sphere=null;
        grains?.Release();grains=null;
    }
}
