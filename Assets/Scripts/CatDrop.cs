using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

public partial class Studio
{
    // Keep the archival scene identifiers. Talus is a heightfield and
    // EXAMM-15 has a 2D continuum state, neither accepts 3D grain insertions.
    // EXAMM-8 and EXAMM-10 MPM stalled in free flight in the dense drop check.
    static readonly (string id, int variant, string label)[] catModels = {
        ("Grain",1,"Grain · GPU"), ("TRACE",1,"Compact TRACE"),
        ("EXAMM",1,"EXAMM"), ("EXAMM2",1,"EXAMM - 2"),
        ("EXAMM3",1,"EXAMM - 3"), ("EXAMM4",1,"EXAMM - 4"),
        ("EXAMM5",1,"EXAMM - 5"), ("EXAMM6",1,"EXAMM - 6"),
        ("EXAMM7",1,"EXAMM - 7"),
        ("EXAMM9",1,"EXAMM - 9"), ("EXAMM10",0,"EXAMM - 10 · Hybrid"),
        ("EXAMM10",1,"EXAMM - 10 · DEM"),
        ("EXAMM11",1,"EXAMM - 11"), ("EXAMM12",1,"EXAMM - 12"),
        ("EXAMM13",1,"EXAMM - 13"), ("EXAMM14",1,"EXAMM - 14"),
        ("EXAMM16",1,"EXAMM - 16"), ("EXAMM17",1,"EXAMM - 17"), ("EXAMM18",1,"EXAMM - 18"), ("EXAMM19",1,"EXAMM - 19"), ("EXAMM20",1,"EXAMM - 20")
    };
    static readonly Pose parkedTool=new Pose{y=.85f,slats=12};
    static int catModel;
    int changeCatModel=-1, nextCoat, presenting=-1, catList;
    long droppedCats;
    readonly Queue<int> pulls=new Queue<int>();
    PullCord cord, festiveCord;
    readonly System.Random surprises=new System.Random();
    int greenTurn,surpriseTurn;
    uint[] currentColors;
    static int CoatCount=>GrainCat.Coats.Length;
    string FigureName=>presenting<CoatCount?GrainCat.Coats[presenting]:FestiveGrains.Names[presenting-CoatCount];
    Vector4[] template, release;
    ComputeBuffer pigments, displayCat, displayColors;
    MaterialPropertyBlock pileBlock, formBlock;
    float previewTime, launchHeight;
    int flightTicks;
    const float PreviewSeconds=.68f;
    int BatchSize=>template.Length;
    int CatSlots=>ScenePhysics.FullCount/BatchSize;
    bool catCheck;

    void OpenCats(){
        CatHome();
        lastMouse=Input.mousePosition;
        cord=new PullCord(cam);
        festiveCord=new PullCord(cam,festive:true);
        clay=new Material(Resources.Load<Shader>("CatGrains"));
        template=GrainCat.Build();
        int n=BatchSize;
        if(n<250000 || n>300000 || n%256!=0 || GrainCat.Markings.Length!=5)
            throw new InvalidOperationException("Invalid cat template");
        FestiveGrains.Prepare(n);
        float top=0;
        foreach(var p in template)top=Mathf.Max(top,p.y+p.w);
        // Keep released particles in the vertical extent of the original grids.
        launchHeight=.312f-top;
        release=new Vector4[n];
        displayCat=new ComputeBuffer(n,16);
        displayColors=new ComputeBuffer(n,4);
        pigments=new ComputeBuffer(n*CatSlots,4);
        pileBlock=new MaterialPropertyBlock();
        formBlock=new MaterialPropertyBlock();
        formBlock.SetBuffer("_Grains",displayCat);
        formBlock.SetBuffer("_Pigments",displayColors);
        ResetCats(catModel);
    }
    void ResetCats(int index){
        gameMaterialsOpen=false;
        catModel=index;
        catList=0;changeCatModel=-1;
        presenting=-1;nextCoat=0;droppedCats=0;flightTicks=0;
        greenTurn=0;surpriseTurn=surprises.Next(1,6);
        pulls.Clear();
        paused=false;accumulator=0;failure=null;
        scene?.Dispose();scene=null;
        var model=catModels[catModel];
        try{
            scene=new ScenePhysics(model.id,parkedTool,model.variant,emptyTray:true);
            ApplyGameMaterials();
            scene.UseShortSteps(true);
            scene.UseLearned(true);
            pileBlock.SetBuffer("_Grains",scene.Data);
            pileBlock.SetBuffer("_Pigments",pigments);
        }catch(Exception ex){Debug.LogException(ex);failure=ex.Message;}
    }
    void CloseCats(){
        cord?.Dispose();festiveCord?.Dispose();
        displayCat?.Release();displayColors?.Release();pigments?.Release();
    }
    void CatHome(){azimuth=20;elevation=31;range=.99f;}
    void CatCamera(float dt){
        var m=Input.mousePosition;
        if(!catCheck && catList==0){
            if(Input.GetMouseButton(1)){
                azimuth+=(m.x-lastMouse.x)*255/Screen.height;
                elevation-=(m.y-lastMouse.y)*155/Screen.height;
            }
            azimuth+=Axis(KeyCode.RightArrow,KeyCode.LeftArrow)*dt*78;
            elevation+=Axis(KeyCode.UpArrow,KeyCode.DownArrow)*dt*64;
            elevation=Mathf.Clamp(elevation,9f,89.5f);
            range=Mathf.Clamp(range*Mathf.Exp(-.093f*Input.mouseScrollDelta.y),.30f,1.48f);
            if(Input.GetKeyDown(KeyCode.Home))CatHome();
        }
        lastMouse=m;
        var q=Quaternion.Euler(elevation,azimuth,0);
        float d=range*Mathf.Max(1,1.31f/cam.aspect);
        cam.transform.SetPositionAndRotation(new Vector3(0,.122f,0)-q*Vector3.forward*d,q);
    }
    void PullCat(){
        pulls.Enqueue(nextCoat);
        nextCoat=(nextCoat+1)%CoatCount;
    }
    void PullFestive(){
        // The five holiday shapes stay in order. Insert one surprise at a
        // different possible point in each set, always opening with a tree.
        int kind=greenTurn==surpriseTurn?5:greenTurn>surpriseTurn?greenTurn-1:greenTurn;
        pulls.Enqueue(CoatCount+kind);
        if(++greenTurn==6){greenTurn=0;surpriseTurn=surprises.Next(1,6);}
    }
    void PresentFigure(){
        int kind=pulls.Peek()-CoatCount;
        var winter=kind<0?null:FestiveGrains.Get(kind);
        if(winter!=null && !winter.IsCompleted)return;
        var figure=winter?.GetAwaiter().GetResult();
        var shape=figure?.points??template;
        presenting=pulls.Dequeue();
        currentColors=figure?.colors??GrainCat.Markings[presenting];
        previewTime=0;
        // Stagger the landings in a deterministic pattern across the bed.
        int k=(int)(droppedCats%6);
        bool mirror=k==2 || k==4;
        float x=k==0 || k==5 ? 0 : mirror?.138f:-.138f;
        float z=k==0?(droppedCats==0?0:-.063f):k==5?.088f:k<3?.072f:-.061f;
        if(figure!=null){
            x=Mathf.Clamp(x,-.122f,.122f);
            z=Mathf.Clamp(z,-.058f,.065f);
        }
        Vector3 offset=new Vector3(x,figure==null?launchHeight:.312f-figure.height,z);
        // Reflect about the cat's own midline so the tail points into the tray.
        Quaternion turn=Quaternion.Euler(0,mirror?40:0,0);
        for(int i=0;i<BatchSize;i++){
            var p=shape[i];
            if(mirror)p.x=-p.x;
            var center=turn*(Vector3)p+offset;
            release[i]=new Vector4(center.x,center.y,center.z,p.w);
        }
        displayCat.SetData(release);
        displayColors.SetData(currentColors);
    }
    void ReleaseFigure(){
        // Bounded FIFO by whole figures. Only this slot's particle IDs and pigment
        // are replaced, so existing grains keep their own dynamics and colors.
        int first=(int)(droppedCats%CatSlots)*BatchSize;
        scene.Drop(first,release);
        pigments.SetData(currentColors,0,first,BatchSize);
        droppedCats++;
        presenting=-1;
        flightTicks=168;
    }
    void AdvanceCats(float dt){
        if(presenting<0 && pulls.Count>0 && flightTicks<=0)PresentFigure();
        if(presenting>=0){
            previewTime+=dt;
            if(previewTime>=PreviewSeconds)ReleaseFigure();
        }
        if(scene.Count==0)return;
        accumulator=Mathf.Min(10,accumulator+dt*480);
        int steps=(int)accumulator;
        accumulator-=steps;
        if(steps>0){
            scene.Advance(parkedTool,steps);
            flightTicks=Math.Max(0,flightTicks-steps);
        }
    }
    void DrawCats(){
        var rp=new RenderParams(clay){
            worldBounds=new Bounds(new Vector3(0,.16f,0),new Vector3(.65f,.55f,.55f)),
            camera=cam,shadowCastingMode=ShadowCastingMode.On,receiveShadows=true
        };
        if(scene!=null && scene.Count>0){
            rp.matProps=pileBlock;
            Graphics.RenderPrimitives(rp,MeshTopology.Triangles,scene.Count*6);
        }
        if(presenting>=0){
            // A brief view of the formed grains above the box, easing into a
            // downward 0.08 m/s release. No proxy meshes or bonds after release.
            float t=previewTime/PreviewSeconds;
            formBlock.SetFloat("_Lift",.04f*(1-t)*(.65f*t+1));
            rp.matProps=formBlock;
            Graphics.RenderPrimitives(rp,MeshTopology.Triangles,BatchSize*6);
        }
    }
    void UpdateCats(){
        if(changeCatModel>=0)ResetCats(changeCatModel);
        float dt=catCheck?1f/60:Mathf.Min(.05f,Time.unscaledDeltaTime);
        if(!catCheck){
            if(Input.GetKeyDown(KeyCode.Escape)){
                if(catList!=0)catList=0;
                else {Switch("Lab");return;}
            }
            if(Input.GetKeyDown(KeyCode.R))ResetCats(catModel);
            if(Input.GetKeyDown(KeyCode.P))paused=!paused;
        }
        CatCamera(dt);
        if(!catCheck){
            bool blocked=gameMaterialsOpen || catList!=0 || paused || failure!=null || OverUI() || frameNo<2;
            bool pressed=Input.GetMouseButtonDown(0),down=Input.GetMouseButton(0);
            if(cord.Tick(dt,Input.mousePosition,pressed,down,blocked))PullCat();
            if(festiveCord.Tick(dt,Input.mousePosition,pressed,down,blocked))PullFestive();
        }
        if(!paused && failure==null && scene!=null){
            try{AdvanceCats(dt);}
            catch(Exception e){Debug.LogException(e);failure=e.Message;}
        }
        DrawCats();
        if(captureTarget)cam.Render();
        frameNo++;
    }
}
