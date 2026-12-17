using System;
using System.Collections;
using UnityEngine;
using UnityEngine.Rendering;

public partial class Studio {
    AugerRig augerRig;
    AugerFlow augerFlow;
    Material augerShadow;
    int augerCount=120000;
    float[] augerWeights={5,20,40,25,10};
    float augerRpm=150;
    bool augerReset;
    void AugerCard(float x,float y){
        var card=new Rect(x,y,MenuWidth,74);
        Box(x,y+3,card.width,74,new Color(0,.06f,.06f,.065f),15);
        Box(x,y,card.width,74,Hit(card)?Hex(0xAFDCD6):Hex(0xD2ECE4),15);
        // Screw pictogram between open pipe walls.
        var saved=GUI.matrix;
        GUIUtility.RotateAroundPivot(-31,new Vector2(x+39,y+36));
        Box(x+13,y+23,52,4,Sea,2);
        Box(x+13,y+46,52,4,Sea,2);
        Box(x+10,y+35,58,3,Sea,1);
        for(int i=0;i<4;i++)
            for(int j=0;j<15;j++)Box(x+15+i*12+j*.4f,y+28+j,4,3,Ink,1);
        GUI.matrix=saved;
        Say(x+78,y+6,180,31,"Auger",24,Ink,bold);
        Say(x+78,y+37,MenuWidth-136,24,TwoColumns?"EXAMM - 18 / 17 / 16   ·   Variable speed, materials and grain sizes":"EXAMM - 18 / 17 / 16   ·   Grain transport",16,Muted);
        Box(card.xMax-61,y+19,43,35,Ink,10);
        Say(card.xMax-61,y+18,43,35,"F12",17,Paper,bold,TextAnchor.MiddleCenter);
        if(Press(card))Switch("Auger");
    }

    void OpenAuger(){
        compareAuger=checking && Array.IndexOf(Environment.GetCommandLineArgs(),"-sift-compare")>=0;
        if(Array.IndexOf(Environment.GetCommandLineArgs(),"-sift-auger-18")>=0)augerVersion=18;
        desk.transform.position=Vector3.up*.005f;
        Destroy(table);
        table=new Material(Resources.Load<Shader>("AugerFloor"));
        desk.GetComponent<MeshRenderer>().sharedMaterial=table;
        clay.SetMatrix("_Scoop",Matrix4x4.Translate(new Vector3(0,-4,0)));
        clay.SetFloat("_Pitch",.008f);
        augerShadow=new Material(Resources.Load<Shader>("AugerShadows"));
        azimuth=-18;elevation=24;range=.94f;
        lastMouse=Input.mousePosition;
        try{
            augerRig=new AugerRig();
            ResetAuger();
        }catch(Exception ex){failure=ex.Message; Debug.LogException(ex);}
    }
    void RequestAugerReset(){augerReset=true;}
    void ResetAuger(){
        augerReset=false;
        augerFlow?.Dispose();
        augerFlow=null;
        augerFlow=new AugerFlow(augerCount,augerWeights,augerVersion,augerMat);
        augerRig.ShowMat(augerFlow.matEnabled);
        clay.SetBuffer("_Grains",augerFlow.positions);
        augerShadow.SetBuffer("_Grains",augerFlow.positions);
        augerRig.BindDust(augerFlow.dust);
        augerRig.Pose(0);
        accumulator=0;
        failure=null;
    }
    void CloseAuger(){augerFlow?.Dispose();augerRig?.Dispose();Destroy(augerShadow);}

    void UpdateAuger(){
        if(!checking){
            if(Input.GetKeyDown(KeyCode.Escape)){
                if(augerPanel!=AugerPanel.None)augerPanel=AugerPanel.None;
                else Switch("Lab");
            }
            if(Input.GetKeyDown(KeyCode.Space))paused=!paused;
            if(Input.GetKeyDown(KeyCode.R))RequestAugerReset();
            if(Input.GetMouseButton(1)){
                var d=Input.mousePosition-lastMouse;
                azimuth+=d.x*240/Screen.height;
                elevation=Mathf.Clamp(elevation-d.y*150/Screen.height,8,84);
            }
            range=Mathf.Clamp(range*Mathf.Exp(-.105f*Input.mouseScrollDelta.y),.21f,1.8f);
        }
        lastMouse=Input.mousePosition;
        var q=Quaternion.Euler(elevation,azimuth,0);
        var target=new Vector3(.142f,.147f,0);
        cam.transform.SetPositionAndRotation(target-q*Vector3.forward*range*Mathf.Max(1,1.33f/cam.aspect),q);
        if(augerReset){
            try{ResetAuger();}catch(Exception ex){failure=ex.Message;Debug.LogException(ex);}
        }
        if(augerFlow==null)return;
        if(!paused){
            accumulator=Mathf.Min(30f,accumulator+(checking?(compareAuger?20f:30f):Time.unscaledDeltaTime*1200));
            int steps=(int)accumulator;
            accumulator-=steps;
            augerFlow.Tick(steps,augerRpm,new Vector4(grainStatic,grainSliding,surfaceRatio,rollingResistance),
                           augerMaterials,augerStiffness);
            augerRig.Pose(augerFlow.turns);
        }
        var rp=new RenderParams(clay){worldBounds=new Bounds(Vector3.zero,Vector3.one*9f),camera=cam,shadowCastingMode=ShadowCastingMode.Off};
        Graphics.RenderPrimitives(rp,MeshTopology.Triangles,augerFlow.count*6);
        rp.material=augerShadow;
        Graphics.RenderPrimitives(rp,MeshTopology.Triangles,augerFlow.count*6);
        if(captureTarget)cam.Render();
        frameNo++;
    }

    // Local player check. Track the same grain IDs from bore to floor to rule out
    // initial spillage. Exercise throttle stop, material persistence and mix refill.
    bool compareAuger;
    IEnumerator CompareAugerModels(){
        // Measure a whole block with one synchronous D3D11 read at each boundary.
        // A one-pixel fence makes the final render part of the elapsed time.
        var wait=new WaitForEndOfFrame();
        var pixel=new Texture2D(1,1,TextureFormat.RGBA32,false);
        var rows=new System.Collections.Generic.List<string>();
        rows.Add("trial,model,count,rpm,steps,frames,width,height,seconds,fps");
        void Drain(){
            var saved=RenderTexture.active;
            RenderTexture.active=captureTarget;
            pixel.ReadPixels(new Rect(0,0,1,1),0,0,false);
            RenderTexture.active=saved;
        }
        QualitySettings.vSyncCount=0;
        Application.targetFrameRate=-1;
        foreach(int n in new[]{120000,300000}){
            foreach(int trial in new[]{0,1}){
                foreach(int v in trial==0?new[]{17,18}:new[]{18,17}){
                    augerVersion=v;augerCount=n;augerRpm=150;augerMat=true;
                    ResetAuger();
                    for(int warm=0;warm<16;warm++)yield return wait;
                    if(failure!=null || augerFlow==null || augerFlow.compact!=(v==18) ||
                       !augerFlow.multi || !augerFlow.matEnabled || augerFlow.count!=n){
                        Debug.LogError("Invalid benchmark state "+failure);
                        Application.Quit(9);yield break;
                    }
                    Drain();
                    var start=frameNo;
                    var clock=System.Diagnostics.Stopwatch.StartNew();
                    for(int i=0;i<40;i++)yield return wait;
                    Drain();
                    double seconds=clock.Elapsed.TotalSeconds;
                    if(frameNo-start!=40 || !(seconds>0) || failure!=null){
                        Debug.LogError("Unexpected frame count or failed benchmark");
                        Application.Quit(10);yield break;
                    }
                    var row=FormattableString.Invariant($"{trial},{v},{n},150,20,40,{captureTarget.width},{captureTarget.height},{seconds:F7},{40/seconds:F5}");
                    rows.Add(row);Debug.Log("SIFT BENCH "+row);
                }
            }
        }
        Destroy(pixel);
        System.IO.File.WriteAllLines(System.IO.Path.Combine(checkDir,"windows.csv"),rows);
        Debug.Log("SIFT AUGER BENCHMARK PASSED");Application.Quit(0);
    }

    IEnumerator CheckAuger(){
        var wait=new WaitForEndOfFrame();
        yield return wait;
        if(menu){Switch("Auger");yield break;}
        if(compareAuger){yield return CompareAugerModels();yield break;}
        if(augerFlow==null || failure!=null || !augerFlow.multi || augerFlow.compact!=(augerVersion==18) || !augerFlow.matEnabled){
            Debug.LogError("Auger multi-contact solver with mat unavailable "+failure);Application.Quit(3);yield break;
        }
        bool[] inPipe=new bool[augerCount],pastLip=new bool[augerCount];
        var sample=new Vector4[augerCount];
        int through=0,landed=0;
        for(int f=0;f<180;f++){
            if(f==0||f==42||f==88||f==115||f==160)CaptureImpact("Auger"+f);
            if(f%4==0){
                augerFlow.positions.GetData(sample);
                for(int j=0;j<sample.Length;j++){
                    Vector4 g=sample[j];
                    if(!float.IsFinite(g.x+g.y+g.z+g.w) || g.y<g.w-.00601f || g.w<.00079f || g.w>.00161f){
                        Debug.LogError($"Auger invalid grain {j} at {f} {g}");Application.Quit(4);yield break;
                    }
                    var local=Quaternion.Inverse(AugerSeed.Tilt)*((Vector3)g-AugerSeed.Lift);
                    float t=.8f*(local.x+.055f)+.6f*(local.y-.0255f);
                    float side=.8f*(local.y-.0255f)-.6f*(local.x+.055f);
                    if(t>.2f && t<.53f && side*side+g.z*g.z<.034f*.034f)inPipe[j]=true;
                    if(inPipe[j] && t>=.53f && !pastLip[j]){pastLip[j]=true;through++;}
                    if(pastLip[j] && g.y<.003f && g.x>.19f){landed++;pastLip[j]=false;inPipe[j]=false;}
                }
            }
            yield return wait;
        }
        Debug.Log($"SIFT | Auger through lip {through} landed {landed}");
        if(landed==0){Application.Quit(5);yield break;}
        augerRpm=0;
        var changed=new Vector4(.71f,.53f,.065f,.12f);
        augerMaterials[0]=changed;
        augerStiffness[0]=53;
        float before=augerFlow.turns;
        yield return wait;
        if(augerFlow.turns!=before || !augerFlow.HasProfile(0,changed,53)){
            Debug.LogError("Auger throttle or live profile update failed");Application.Quit(6);yield break;
        }
        augerCount=25000;
        augerWeights=new float[]{0,0,0,0,100};
        augerMat=false;
        RequestAugerReset();
        yield return wait;
        if(augerFlow==null || augerFlow.count!=25000 || augerFlow.matEnabled || !augerFlow.HasProfile(0,changed,53)){
            Debug.LogError("Auger refill lost the material profile or mat setting "+failure);Application.Quit(7);yield break;
        }
        var refill=new Vector4[25000];
        augerFlow.positions.GetData(refill);
        foreach(var p in refill)if(!float.IsFinite(p.x+p.y+p.z+p.w) || Mathf.Abs(p.w-.0016f)>1e-7f){
            Debug.LogError("Auger grain size refill failed");Application.Quit(8);yield break;
        }
        // Switching to the archived model ignores the mat and uses the original material controls.
        augerVersion=16;
        augerMat=true;
        grainStatic=.71f;
        augerRpm=150;
        RequestAugerReset();
        yield return wait;
        if(augerFlow==null || augerFlow.multi || augerFlow.matEnabled || augerFlow.count!=25000 ||
           augerFlow.turns<=0 || grainStatic!=.71f){
            Debug.LogError("Auger switch to EXAMM - 16 failed "+failure);Application.Quit(9);yield break;
        }
        augerFlow.positions.GetData(refill);
        foreach(var p in refill)if(!float.IsFinite(p.x+p.y+p.z+p.w) || Mathf.Abs(p.w-.0016f)>1e-7f){
            Debug.LogError("Auger EXAMM - 16 returned an invalid grain");Application.Quit(10);yield break;
        }
        Debug.Log("SIFT | PASS Auger transport, throttle, refill and sizes, live profiles, mat toggle and switch to EXAMM - 16");
        Application.Quit(0);
    }
}

internal sealed class AugerFlow : IDisposable {
    internal readonly ComputeBuffer positions,dust;
    readonly ComputeBuffer heads,links,pending,states,history,upperHistory,boundsData;
    readonly ComputeShader shader,deposit;
    readonly int bin,solve,relax,advance,mark;
    static readonly int StatesId=Shader.PropertyToID("states"),PendingId=Shader.PropertyToID("pending"),
                        MotorId=Shader.PropertyToID("motor"),ProfilesId=Shader.PropertyToID("profiles");
    readonly Vector4[] profiles;
    internal readonly bool multi,compact,matEnabled;
    internal readonly int count;
    internal float turns;
    int sub;
    public AugerFlow(int n,float[] weights,int version,bool mat){
        var seed=AugerSeed.Create(n,weights);
        count=n;
        multi=version>=17;
        compact=version==18;
        Debug.Log("SIFT | Auger EXAMM - "+version);
        matEnabled=multi && mat;
        shader=UnityEngine.Object.Instantiate(Resources.Load<ComputeShader>(compact?"Auger18":multi?"Auger17":"Auger"));
        try{
            var clear=shader.FindKernel("ClearGrid");
            bin=shader.FindKernel("Bin");solve=shader.FindKernel(multi?"Gather":"Solve");advance=shader.FindKernel("Advance");
            positions=new ComputeBuffer(n,16);positions.SetData(seed);
            heads=new ComputeBuffer(524288,4);
            links=new ComputeBuffer(n,4);
            pending=new ComputeBuffer(n,multi?48:64);
            states=new ComputeBuffer(n,48);
            if(multi){
                profiles=new Vector4[12];
                relax=shader.FindKernel("Relax");
                // ClearGrid zeros the active history count in each state before Gather reads it.
                history=new ComputeBuffer(n*12,32);
                upperHistory=new ComputeBuffer(n*12,32);
                shader.SetBuffer(relax,"upperHistory",upperHistory);
                shader.SetBuffer(solve,"upperHistory",upperHistory);
                boundsData=new ComputeBuffer(n,32);
                shader.SetBuffer(relax,"points",positions);
                shader.SetBuffer(relax,"history",history);
                shader.SetBuffer(relax,"boundsData",boundsData);
                shader.SetBuffer(solve,"history",history);
                shader.SetBuffer(solve,"boundsData",boundsData);
            }
            deposit=UnityEngine.Object.Instantiate(Resources.Load<ComputeShader>("AugerDust"));
            mark=deposit.FindKernel("Mark");
            dust=new ComputeBuffer(64*144,4);dust.SetData(new uint[64*144]);
            deposit.SetInt("_Count",n);
            deposit.SetBuffer(mark,"_Points",positions);
            deposit.SetBuffer(mark,"_Deposits",dust);
            shader.SetVector(MotorId,new Vector4(n,0,0,matEnabled?1:0));
            shader.SetBuffer(clear,"heads",heads);
            shader.SetBuffer(clear,"states",states);
            shader.Dispatch(clear,4096,1,1);
            foreach(int k in new[]{bin,solve,advance}){
                shader.SetBuffer(k,"points",positions);
                shader.SetBuffer(k,"heads",heads);
                if(k!=advance)shader.SetBuffer(k,"links",links);
                if(k!=bin){
                    shader.SetBuffer(k,PendingId,pending);
                    shader.SetBuffer(k,StatesId,states);
                }
            }
        }catch{Dispose();throw;}
    }
    internal bool HasProfile(int i,Vector4 material,float stiffness)=>
        multi && profiles[i]==material && profiles[i+6].x==stiffness;

    public void Tick(int steps,float rpm,Vector4 friction,Vector4[] materials,float[] stiffness){
        if(steps<=0)return;
        int blocks=(count+127)/128;
        if(multi){
            for(int j=0;j<6;j++){
                profiles[j]=materials[j];
                profiles[j+6].x=stiffness[j];
            }
            if(compact)profiles[6].y=count;
            shader.SetVectorArray(ProfilesId,profiles);
        }else shader.SetVector("material",friction);
        float omega=rpm*Mathf.PI/30;
        for(int i=0;i<steps;i++){
            bool flag=multi?matEnabled:sub==0;
            shader.SetVector(MotorId,new Vector4(count,turns,omega,flag?1:0));
            shader.Dispatch(bin,blocks,1,1);
            shader.Dispatch(solve,blocks,1,1);
            if(multi){
                // Gather writes pending. Even Jacobi passes leave the final result
                // there for Advance, with no in-place updates or buffer copies.
                for(int pass=0;pass<(compact?6:8);pass++){
                    bool even=(pass&1)==0;
                    shader.SetBuffer(relax,StatesId,even?pending:states);
                    shader.SetBuffer(relax,PendingId,even?states:pending);
                    shader.Dispatch(relax,blocks,1,1);
                }
            }
            shader.Dispatch(advance,blocks,1,1);
            turns=Mathf.Repeat(turns+rpm/72000f,1f);
            if(!multi)sub=(sub+1)%3;
        }
        deposit.Dispatch(mark,blocks,1,1);
    }
    public void Dispose(){
        positions?.Release();heads?.Release();links?.Release();pending?.Release();states?.Release();
        history?.Release();upperHistory?.Release();boundsData?.Release();dust?.Release();
        UnityEngine.Object.Destroy(deposit);UnityEngine.Object.Destroy(shader);
    }
}
