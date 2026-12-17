using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

// A read-only GPU survey for the item support surface and live basket meter.
// The authoritative transfer count and mass come from the native solver.
internal sealed class CleanupBed : IDisposable
{
    readonly ComputeShader shader;
    readonly Material shade=new Material(Resources.Load<Shader>("CleanupShadows"));
    readonly Vector4[] contacts=new Vector4[32],axes=new Vector4[32];
    readonly int clear,survey,resolve,pour,toss;
    readonly ComputeBuffer cells=new ComputeBuffer(7000*22,4),report=new ComputeBuffer(7002,4);
    readonly float[] surface=new float[7000];
    readonly List<ComputeBuffer> spills=new List<ComputeBuffer>();
    // Retain each bin load's scratch buffer for airborne positions.
    readonly Dictionary<ComputeBuffer,ComputeBuffer> airborne=new Dictionary<ComputeBuffer,ComputeBuffer>();
    bool flying;
    ComputeBuffer local,cargo;
    AsyncGPUReadbackRequest readback;
    bool pending,first=true;
    public float BasketGrams {get;private set;}
    public int BasketCount {get;private set;}
    public bool HasSurface=>!first;
    public CleanupBed(){
        shader=UnityEngine.Object.Instantiate(Resources.Load<ComputeShader>("CleanupBed"));
        clear=shader.FindKernel("Clear");survey=shader.FindKernel("Survey");
        resolve=shader.FindKernel("Resolve");pour=shader.FindKernel("Pour");toss=shader.FindKernel("Toss");
        foreach(int k in new[]{clear,survey,resolve}){
            shader.SetBuffer(k,"_Cells",cells);
            shader.SetBuffer(k,"_Report",report);
        }
        for(int i=0;i<surface.Length;i++)surface[i]=.05f;
    }
    public void Poll(){
        if(!pending || !readback.done)return;
        pending=false;
        if(readback.hasError)throw new InvalidOperationException("Cannot read the litter surface");
        var data=readback.GetData<uint>();
        for(int i=0;i<surface.Length;i++){
            float y=data[i]*.000001f;
            surface[i]=first?y:Mathf.Lerp(surface[i],y,.38f);
        }
        first=false;
        BasketGrams=.000001f*data[7000];BasketCount=(int)data[7001];
    }
    public void Sample(ScenePhysics scene,Pose p){
        if(pending)return;
        shader.SetInt("_Count",scene.BufferCount);
        shader.SetMatrix("_Local",Matrix4x4.TRS(p.position,p.rotation,Vector3.one).inverse);
        shader.SetBuffer(survey,"_Points",scene.Data);
        shader.Dispatch(clear,(7000*22+255)/256,1,1);
        shader.Dispatch(survey,(scene.BufferCount+255)/256,1,1);
        shader.Dispatch(resolve,(7000+127)/128,1,1);
        readback=AsyncGPUReadback.Request(report);pending=true;
    }
    public float Surface(float x,float z){
        int a=Mathf.Clamp(Mathf.FloorToInt(200*(x+.25f)),1,98);
        int b=Mathf.Clamp(Mathf.FloorToInt(200*(z+.175f)),1,68);
        int c=a+100*b;
        // A low percentile of solitary holes should never swallow a broad object.
        float sum=0,lo=1,hi=0;
        for(int k=-100;k<=100;k+=100)for(int j=-1;j<=1;j++){
            float h=surface[c+k+j];sum+=h;lo=Mathf.Min(lo,h);hi=Mathf.Max(hi,h);
        }
        return (sum-lo-hi)/7;
    }
    public double Receive(Vector4[] removed){
        if(removed.Length==0)return 0;
        local=new ComputeBuffer(removed.Length,16);
        local.SetData(removed);
        cargo=new ComputeBuffer(removed.Length,16);
        double grams=0;
        foreach(var p in removed){
            double r=p.w;
            grams+=(4*Math.PI/3)*1600000*r*r*r;
        }
        return grams;
    }
    public void Move(Pose basket,Vector3 landing,bool dish,float seconds){
        if(local==null)return;
        shader.SetBuffer(pour,"_Points",local);shader.SetBuffer(pour,"_Moved",cargo);
        shader.SetInt("_Count",cargo.count);shader.SetInt("_Dish",dish?1:0);
        shader.SetMatrix("_Basket",Matrix4x4.TRS(basket.position,basket.rotation,Vector3.one));
        shader.SetVector("_Landing",landing);
        shader.SetFloat("_TimePour",seconds);
        shader.Dispatch(pour,(cargo.count+255)/256,1,1);
    }
    public void Toss(float seconds){
        flying=seconds>=0;
        if(!flying)return;
        shader.SetFloat("_TimePour",seconds);
        foreach(var batch in airborne){
            shader.SetInt("_Count",batch.Key.count);
            shader.SetBuffer(toss,"_Points",batch.Key);
            shader.SetBuffer(toss,"_Moved",batch.Value);
            shader.Dispatch(toss,(batch.Key.count+255)/256,1,1);
        }
    }
    public void Deposit(bool dish){
        if(cargo!=null){
            spills.Add(cargo);
            if(!dish){airborne.Add(cargo,local);local=null;}
        }
        cargo=null;local?.Release();local=null;
    }
    readonly MaterialPropertyBlock grains=new MaterialPropertyBlock();
    public void Draw(Material material,Camera camera,ScenePhysics scene,Transform scoop,int slats){
        material.SetMatrix("_Scoop",scoop.worldToLocalMatrix);
        material.SetFloat("_Pitch",.109f/(slats+1));
        var rp=new RenderParams(material){worldBounds=new Bounds(new Vector3(.08f,.1f,0),Vector3.one*1.5f),
            camera=camera,shadowCastingMode=ShadowCastingMode.Off,matProps=grains};
        void Bed(ComputeBuffer data,int count){
            if(count==0)return;
            grains.SetBuffer("_Grains",data);
            Graphics.RenderPrimitives(rp,MeshTopology.Triangles,count*6);
        }
        Bed(scene.Data,scene.BufferCount);
        if(cargo!=null)Bed(cargo,cargo.count);
        foreach(var s in spills)Bed(flying && airborne.TryGetValue(s,out var air)?air:s,s.count);
    }
    public void Shadows(Camera camera,CleanupPiece[] items,Vector3 bin,Vector3 dish,Pose scoop){
        int n=0;
        void Patch(Vector3 p,float w,float d,float angle,float strength,float square=0){
            contacts[n]=new Vector4(p.x,p.y,p.z,strength);
            axes[n++]=new Vector4(w,d,angle,square);
        }
        Patch(bin+new Vector3(.038f,.0003f,.031f),.124f,.124f,0,.20f);
        Patch(bin+new Vector3(.003f,.0004f,.002f),.090f,.090f,0,.48f);
        Patch(dish+new Vector3(.004f,.0004f,.004f),.122f,.070f,0,.39f,1);
        if(scoop.x<-.277f){
            var p=scoop.position;
            p.y=-.0106f;
            Patch(p,.074f,.081f,0,.26f,1);
            Patch(p+new Vector3(.03f,0,-.149f),.047f,.127f,-.19f,.15f);
        }
        foreach(var item in items){
            var p=item.Center;
            if(item.saved && !item.treasure)continue;
            if(!item.saved && (Mathf.Abs(p.x)>.246f || Mathf.Abs(p.z)>.172f))continue;
            float h=item.saved?dish.y+.008f:Surface(p.x,p.z);
            float gap=Mathf.Max(0,p.y-item.half-h);
            float strength=.59f/(1+gap*22);
            float blur=.0035f+.14f*gap;
            p.y=h+.0021f;
            p.x+=.003f+gap*.42f;p.z+=.002f+gap*.33f;
            float w=item.id==5?.026f:item.id==4?.016f:item.id==6?.017f:.022f;
            float d=item.id>=4 && item.id!=5?.016f:.012f;
            Patch(p,w+blur,d+blur,item.yaw*Mathf.Deg2Rad,strength);
            if(item.id==6)Patch(p,.053f+blur,.009f+blur,item.yaw*Mathf.Deg2Rad,strength*.82f,.88f);
        }
        shade.SetVectorArray("_Contact",contacts);shade.SetVectorArray("_Axes",axes);
        var rp=new RenderParams(shade){camera=camera,worldBounds=new Bounds(Vector3.zero,Vector3.one*1.5f)};
        Graphics.RenderPrimitives(rp,MeshTopology.Triangles,n*6);
    }
    public void Dispose(){
        if(pending && !readback.done)readback.WaitForCompletion();
        cells.Release();report.Release();local?.Release();cargo?.Release();
        foreach(var s in spills)s.Release();
        foreach(var s in airborne.Values)s.Release();
        UnityEngine.Object.Destroy(shader);UnityEngine.Object.Destroy(shade);
    }
}
