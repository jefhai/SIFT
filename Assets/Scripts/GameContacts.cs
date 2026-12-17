using System;
using System.IO;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

// The material kernels use stable particle IDs. A basket transfer leaves an
// inactive slot, so neighbouring contacts still refer to the same grains.
internal sealed class GameContacts : IDisposable {
    const int Grid=2097152, Slots=8;
    readonly ComputeShader shader, lift;
    readonly List<ComputeBuffer> owned=new List<ComputeBuffer>();
    readonly int bin,solve,relax,advance,extract;
    readonly ComputeBuffer state,pending,outCount,cargo;
    readonly bool multi,compact,packed;
    readonly int capacity;
    readonly Vector4[] frame=new Vector4[9];
    AsyncGPUReadbackRequest read;
    bool waiting;
    int phase,step;
    Pose last;
    internal int Length {get;private set;}
    ComputeBuffer New(int n,int stride){
        var b=new ComputeBuffer(n,stride);
        owned.Add(b);
        return b;
    }
    internal GameContacts(ComputeBuffer points, string model, bool empty,string root,Pose parked){
        packed=model=="EXAMM20";
        compact=model=="EXAMM20" || model=="EXAMM18" || model=="EXAMM19";
        multi=compact||model=="EXAMM17";
        capacity=points.count;
        last=parked;
        int n=points.count;
        try {
            shader=UnityEngine.Object.Instantiate(Resources.Load<ComputeShader>(model=="EXAMM20"?"Game20":model=="EXAMM19"?"Game19":compact?"Game18":multi?"Game17":"Game16"));
            if(!empty){
                var data=new Vector4[n];
                using(var file=new BinaryReader(File.OpenRead(Path.Combine(root,"02-Grain","Bed.bin")))){
                    for(int i=0;i<n;i++)data[i]=new Vector4(file.ReadSingle(),file.ReadSingle(),file.ReadSingle(),file.ReadSingle());
                }
                points.SetData(data);
                Length=n;
                lift=UnityEngine.Object.Instantiate(Resources.Load<ComputeShader>("GameExtract"));
                extract=lift.FindKernel("Extract");
                outCount=New(1,4);
                cargo=New(n,16);
                lift.SetInt("_Count",n);
                lift.SetBuffer(extract,"_Points",points);
                lift.SetBuffer(extract,"_Counter",outCount);
                lift.SetBuffer(extract,"_Cargo",cargo);
            }
            int clear=shader.FindKernel("ClearGrid");
            bin=shader.FindKernel("Bin");
            solve=shader.FindKernel(multi?"Gather":"Solve");
            advance=shader.FindKernel("Advance");
            var heads=New(Grid+n,4);
            var links=New(n,4);
            state=New(n,48);
            pending=New(n,multi?48:64);
            shader.SetVector("motor",new Vector4(n,empty?0:-1,0,0));
            shader.SetBuffer(clear,"heads",heads);
            shader.SetBuffer(clear,"states",state);
            shader.Dispatch(clear,Grid/128,1,1);
            foreach(int k in new[]{bin,solve,advance}){
                shader.SetBuffer(k,"points",points);
                shader.SetBuffer(k,"heads",heads);
                if(k!=advance)shader.SetBuffer(k,"links",links);
                if(k==bin){shader.SetBuffer(k,"states",state);continue;}
                shader.SetBuffer(k,"pending",pending);
                shader.SetBuffer(k,"states",state);
            }
            if(multi){
                relax=shader.FindKernel("Relax");
                var low=New(n*(Slots/2),packed?24:32);
                var high=New(n*(Slots/2),packed?24:32);
                var bounds=New(n,32);
                shader.SetBuffer(relax,"points",points);
                foreach(int k in new[]{solve,relax}){
                    shader.SetBuffer(k,"history",low);
                    shader.SetBuffer(k,"upperHistory",high);
                    shader.SetBuffer(k,"boundsData",bounds);
                }
            }
            frame[8].w=Slots;
            Debug.Log("SIFT | game solver "+shader.name+" slots "+(multi?Slots:1));
        }catch{Dispose();throw;}
    }
    internal void SetMaterials(Vector4 friction,Vector4[] values,float[] stiffness){
        if(!multi){shader.SetVector("material",friction);return;}
        var profiles=new Vector4[12];
        for(int i=0;i<6;i++){
            profiles[i]=values[i];
            profiles[6+i].x=stiffness[i];
        }
        if(compact)profiles[6].y=capacity;
        shader.SetVectorArray("profiles",profiles);
    }
    struct InitialState { public Vector4 velocity,spin,memory; }
    internal void Drop(ComputeBuffer points,int offset,Vector4[] batch){
        if(lift||offset<0||offset>Length||offset+batch.Length>points.count)throw new ArgumentException("Invalid contact drop");
        var fresh=new InitialState[batch.Length];
        for(int i=0;i<batch.Length;i++)fresh[i].velocity.y=-.08f;
        state.SetData(fresh,0,offset,batch.Length);
        points.SetData(batch,0,offset,batch.Length);
        Length=Math.Max(Length,offset+batch.Length);
    }
    void Frame(int i,Pose p){
        var rotation=p.rotation;
        frame[i]=new Vector4(p.x,p.y,p.z,p.slats);
        frame[i+1]=rotation*Vector3.right;
        frame[i+2]=rotation*Vector3.up;
        frame[i+3]=rotation*Vector3.forward;
    }
    internal void Advance(Pose goal,int ticks){
        if(Length==0||ticks<=0)return;
        int groups=(Length+127)/128;
        phase+=5*ticks;
        int steps=phase/2;
        phase%=2;
        if(goal.y>.45f||last.y>.45f)last=goal;
        Pose start=last;
        for(int i=1;i<=steps;i++){
            Frame(4,last);
            float t=i/(float)steps;
            last=new Pose{x=Mathf.Lerp(start.x,goal.x,t),y=Mathf.Lerp(start.y,goal.y,t),z=Mathf.Lerp(start.z,goal.z,t),
                yaw=Mathf.Lerp(start.yaw,goal.yaw,t),pitch=Mathf.Lerp(start.pitch,goal.pitch,t),slats=goal.slats};
            Frame(0,last);
            shader.SetVectorArray("frameData",frame);
            shader.SetVector("motor",new Vector4(Length,0,0,step++%3==0?1:0));
            shader.Dispatch(bin,groups,1,1);
            shader.Dispatch(solve,groups,1,1);
            if(multi)for(int k=0;k<(packed?4:compact?6:8);k++){
                shader.SetBuffer(relax,"states",k%2==0?pending:state);
                shader.SetBuffer(relax,"pending",k%2==0?state:pending);
                shader.Dispatch(relax,groups,1,1);
            }
            shader.Dispatch(advance,groups,1,1);
        }
    }
    internal void Extract(Pose basket){
        if(!lift||waiting)throw new InvalidOperationException("Basket unavailable");
        outCount.SetData(new uint[]{0});
        lift.SetMatrix("_Local",Matrix4x4.TRS(basket.position,basket.rotation,Vector3.one).inverse);
        lift.Dispatch(extract,(Length+255)/256,1,1);
        read=AsyncGPUReadback.Request(outCount);
        waiting=true;
    }
    internal bool TryCollect(out Vector4[] removed){
        removed=null;
        if(!waiting||!read.done)return false;
        if(read.hasError)throw new InvalidOperationException("Basket readback failed");
        int n=read.GetData<int>()[0];
        if(n<0||n>Length)throw new InvalidOperationException("Invalid basket count");
        removed=new Vector4[n];
        if(n>0)cargo.GetData(removed,0,0,n);
        waiting=false;
        return true;
    }
    public void Dispose(){
        foreach(var b in owned)b.Release();
        owned.Clear();
        if(shader)UnityEngine.Object.Destroy(shader);
        if(lift)UnityEngine.Object.Destroy(lift);
    }
}
