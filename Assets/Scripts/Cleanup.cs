using System;
using UnityEngine;

public partial class Studio
{
    enum Sweep { Aim, Approach, Dip, Slide, Lift, Ready, Sift, Extract, Carry, Tip, Return, Won }
    const int TotalItems=9, CleanupSlats=14;
    static readonly Vector3 BinBase=new Vector3(.384f,-.011f,.063f), DishBase=new Vector3(.385f,-.011f,-.11f);
    static readonly Vector2[] spots={
        new Vector2(-.173f,.101f),new Vector2(.076f,-.097f),
        new Vector2(.160f,.061f),new Vector2(-.177f,-.097f),
        new Vector2(-.051f,.081f),new Vector2(.063f,.105f),new Vector2(-.050f,-.087f),
        new Vector2(-.092f,-.001f),new Vector2(.161f,-.034f)
    };
    // Approach from the open centre without crossing any neighbouring pickup.
    static readonly float[] entryYaw={.0868f,2.9703f,.9368f,3.0807f,-.9731f,-.0243f,-2.1837f,-1.6288f,2.0146f};
    static readonly float[] angles={21,-29,37,-16,0,18,-8,14,-32};
    static readonly Vector3[] dishSlots={
        new Vector3(-.066f,.008f,.019f),new Vector3(-.016f,.008f,.019f),
        new Vector3(-.027f,.008f,-.021f),new Vector3(.056f,.008f,.018f),
        new Vector3(.055f,.008f,-.021f)
    };
    readonly CleanupPiece[] pieces=new CleanupPiece[TotalItems];
    CleanupBed bed;
    GameObject can,dish;
    CleanupPiece picked;
    Sweep sweep;
    int hoverPiece=-1,cleaned,rescued,points,lastAward,wasteCount;
    double lostGrams,basketLoss;
    float elapsed,loadPad,shakeDuration,noticeTime,settle;
    string notice;
    Pose fromPose;
    Vector3 landing;
    Quaternion itemOffset;
    bool previewCleanup,resetCleanup,sendWhenReady,sifting,attached;
    static Pose Tool(float x,float y,float z,float pitch=0,float yaw=0)=>
        new Pose{x=x,y=y,z=z,pitch=pitch,yaw=yaw,slats=CleanupSlats};
    static Pose Rack=>Tool(-.342f,-.0079f,.109f);
    static Pose Between(Pose a,Pose b,float u){
        Vector3 p=Vector3.Lerp(a.position,b.position,u);
        return Tool(p.x,p.y,p.z,Mathf.Lerp(a.pitch,b.pitch,u),Mathf.Lerp(a.yaw,b.yaw,u));
    }
    bool OnTray=>sweep==Sweep.Dip || sweep==Sweep.Slide || sweep==Sweep.Lift || sweep==Sweep.Ready || sweep==Sweep.Sift;
    bool CanSend=>picked!=null && (OnTray || sweep==Sweep.Approach);
    void OpenCleanup(){
        can=CleanupBin.Make();can.transform.position=BinBase;
        dish=CleanupBin.Dish();dish.transform.position=DishBase;
        scoop=Plastic.Scoop(CleanupSlats);
        lastMouse=Input.mousePosition;
        CleanHome();ResetCleanup();
    }
    void CleanHome(){range=1.035f;azimuth=0;elevation=57;}
    void CleanLook(){
        Vector3 m=Input.mousePosition;
        if(!previewCleanup){
            if(Input.GetKeyDown(KeyCode.Home))CleanHome();
            if(Input.GetMouseButton(1)){
                azimuth+=(m.x-lastMouse.x)*215/Screen.height;
                elevation=Mathf.Clamp(elevation-(m.y-lastMouse.y)*133/Screen.height,30,84);
            }
            range=Mathf.Clamp(range*Mathf.Exp(-Input.mouseScrollDelta.y*.075f),.72f,1.48f);
        }
        lastMouse=m;
        var q=Quaternion.Euler(elevation,azimuth,0);
        float d=range*Mathf.Max(1,1.54f/cam.aspect);
        cam.transform.SetPositionAndRotation(new Vector3(.041f,.052f,-.005f)-q*Vector3.forward*d,q);
    }
    void ResetCleanup(){
        ClearPieces();
        scene?.Dispose();scene=null;
        bed?.Dispose();bed=null;
        tossTime=-1;
        cleanupList=gameMaterialsOpen=false;
        paused=resetCleanup=sendWhenReady=sifting=attached=false;
        picked=null;sweep=Sweep.Aim;pose=Rack;
        cleaned=rescued=points=lastAward=wasteCount=0;
        lostGrams=basketLoss=0;
        failure=notice=null;hoverPiece=-1;
        accumulator=elapsed=settle=noticeTime=0;
        try{
            bed=new CleanupBed();
            scene=new ScenePhysics(cleanupModels[cleanupModel],parkedTool,cleanup:true);
            ApplyGameMaterials();
            for(int i=0;i<TotalItems;i++)pieces[i]=new CleanupPiece(i,spots[i],angles[i]);
            bed.Sample(scene,parkedTool);
        }catch(Exception ex){failure=ex.Message;Debug.LogException(ex);}
    }
    void ClearPieces(){
        for(int i=0;i<pieces.Length;i++){pieces[i]?.Dispose();pieces[i]=null;}
    }
    void CloseCleanup(){
        ClearPieces();bed?.Dispose();
        CleanupBin.Dispose(can);CleanupBin.Dispose(dish);
    }
    void Note(string message,float seconds=2f){notice=message;noticeTime=seconds;}
    Vector2 ScreenPoint(Vector3 p)=>cam.WorldToScreenPoint(p);
    int ClosestPiece(Vector2 pointer){
        int hit=-1;
        float radius=Mathf.Clamp(Screen.height*.068f,26,100);
        for(int i=0;i<pieces.Length;i++){
            var piece=pieces[i];
            if(piece.saved)continue;
            float d=(ScreenPoint(piece.Center)-pointer).magnitude;
            if(i==6){
                var axis=piece.Rotation*Vector3.right*.042f;
                Vector2 a=ScreenPoint(piece.Center-axis),b=ScreenPoint(piece.Center+axis);
                float t=Mathf.Clamp01(Vector2.Dot(pointer-a,b-a)/Mathf.Max(1,(b-a).sqrMagnitude));
                d=Vector2.Distance(pointer,Vector2.Lerp(a,b,t));
            }
            if(d<radius){radius=d;hit=i;}
        }
        return hit;
    }
    bool InDestination(Vector2 pointer,bool treasure){
        var ray=cam.ScreenPointToRay(pointer);
        if(treasure){
            return new Bounds(DishBase+Vector3.up*.009f,new Vector3(.219f,.05f,.137f)).IntersectRay(ray);
        }
        return new Bounds(BinBase+Vector3.up*.077f,new Vector3(.19f,.177f,.185f)).IntersectRay(ray);
    }
    float tossTime=-1;
    readonly Vector3[] binRest=new Vector3[4];
    bool Pedal(Vector2 pointer){
        var pedal=new Bounds(BinBase+new Vector3(0,.013f,-.088f),new Vector3(.066f,.026f,.046f));
        if(!pedal.IntersectRay(cam.ScreenPointToRay(pointer)))return false;
        if(tossTime>=0)return true;
        if(cleaned==0){Note("Drop a clump in the bin first.");return true;}
        if(sweep==Sweep.Tip || sweep==Sweep.Carry){Note("Wait for the scoop to clear.");return true;}
        for(int i=0;i<4;i++)binRest[i]=pieces[i].Center;
        tossTime=0;
        return true;
    }
    void TossContents(float dt){
        if(tossTime<0)return;
        tossTime+=dt;
        for(int i=0;i<4;i++){
            if(!pieces[i].saved)continue;
            float t=Mathf.Max(0,tossTime-.015f*i),duration=.45f+.007f*i;
            // Ease time only after the apex, including the tumble.
            float fall=Mathf.Max(0,t-duration*.5f);
            t-=.28f*fall*fall/duration;
            float h=4.903325f*t*Mathf.Max(0,duration-t);
            float spread=Mathf.SmoothStep(0,.027f,(h-.17f)/.10f);
            var offset=new Vector3(i%2==0?-spread:spread,h,i<2?spread:-spread);
            pieces[i].Place(binRest[i]+offset,Quaternion.AngleAxis(360*Mathf.Min(1,t/duration),new Vector3(1,i*.3f,1)));
        }
        if(tossTime>=.64f)tossTime=-1;
        bed.Toss(tossTime);
    }
    void Choose(Vector2 pointer){
        if(Pedal(pointer))return;
        if(sweep==Sweep.Aim){
            int index=ClosestPiece(pointer);
            if(index<0){Note("Click a clump or treasure to scoop it.");return;}
            picked=pieces[index];
            noticeTime=0;sendWhenReady=sifting=attached=false;
            loadPad=.011f;
            StartSweep(Sweep.Approach);
        }else if(CanSend){
            if(InDestination(pointer,picked.treasure))RequestDump();
            else Note(picked.treasure?"Save the treasure on the teal tray.":"Tip the clump into the orange bin.",1.5f);
        }
    }
    void RequestDump(){
        if(!CanSend || paused)return;
        sendWhenReady=true;
        noticeTime=0;
    }
    void RequestSift(){
        if(!CanSend || paused || sweep==Sweep.Sift || sendWhenReady)return;
        sifting=true;
    }
    void StartSweep(Sweep next){
        sweep=next;elapsed=0;fromPose=pose;
    }
    float Blend(float duration)=>Mathf.SmoothStep(0,1,elapsed/duration);
    static readonly float[] itemReach={.026f,.026f,.026f,.026f,.017f,.030f,.057f,.032f,.032f};
    float ApproachDistance=>.078f+itemReach[picked.id];
    Pose Stroke(float y,float pitch,float behind){
        Vector2 p=spots[picked.id];
        float yaw=entryYaw[picked.id];
        return Tool(p.x-Mathf.Sin(yaw)*behind,y,p.y-Mathf.Cos(yaw)*behind,pitch,yaw);
    }
    static Pose CrossRim(Pose a,Pose b,float t){
        // Lift before swinging the grip across the 116 mm rim.
        var p=Between(a,b,Mathf.SmoothStep(0,1,(t-.22f)/.56f));
        float lift=Mathf.SmoothStep(0,1,Mathf.Min(t,1-t)/.28f);
        p.y=Mathf.Lerp(t<.5f?a.y:b.y,Mathf.Max(.22f,Mathf.Max(a.y,b.y)),lift);
        return p;
    }
    void ToolMotion(float dt,int ticks){
        elapsed+=dt;
        switch(sweep){
            case Sweep.Aim:case Sweep.Won:break;
            case Sweep.Approach:{
                float f=Mathf.Clamp01(elapsed/.56f);
                pose=CrossRim(fromPose,Stroke(.092f,.17f,ApproachDistance),f);
                if(f>=1)StartSweep(Sweep.Dip);
                break;
            }
            case Sweep.Dip:
                pose=Between(fromPose,Stroke(.033f,.19f,ApproachDistance),Blend(.19f));
                if(elapsed>=.19f)StartSweep(Sweep.Slide);
                break;
            case Sweep.Slide:
                pose=Between(fromPose,Stroke(.028f,.092f,0),Blend(.285f));
                if(elapsed>=.285f){
                    // Only accept an item whose centre is inside the actual
                    // basket footprint with the blade beneath its underside.
                    var local=Quaternion.Inverse(pose.rotation)*(picked.Center-pose.position);
                    if(Mathf.Abs(local.x)>.052f || Mathf.Abs(local.z)>.05f || local.y<-.003f){
                        Note("Missed it. Try again.",1.5f);
                        picked=null;
                        StartSweep(Sweep.Return);
                        break;
                    }
                    StartSweep(Sweep.Lift);
                }
                break;
            case Sweep.Lift:
                pose=Between(fromPose,Stroke(.145f,-.22f,0),Blend(.354f));
                if(elapsed>=.354f)StartSweep(Sweep.Ready);
                break;
            case Sweep.Ready:
                if(sifting){
                    sifting=false;shakeDuration=.52f;
                    StartSweep(Sweep.Sift);
                }else if(sendWhenReady && attached){
                    sendWhenReady=false;
                    scene.Extract(pose);
                    StartSweep(Sweep.Extract);
                }
                break;
            case Sweep.Sift:{
                float progress=Mathf.Clamp01(elapsed/shakeDuration);
                float strength=Mathf.Sin(progress*Mathf.PI);
                float wave=progress*Mathf.PI*6;
                pose=fromPose;
                pose.x+=.0085f*Mathf.Sin(wave)*strength;
                pose.y+=.0019f*Mathf.Sin(wave*2)*strength;
                pose.pitch+=.205f*strength;
                if(progress>=1){pose=fromPose;StartSweep(Sweep.Ready);}
                break;
            }
            case Sweep.Extract:
                if(scene.TryCollect(out var removed)){
                    scene.Advance(parkedTool,0);
                    basketLoss=bed.Receive(removed);
                    wasteCount+=removed.Length;
                    landing=picked.treasure ? DishBase+dishSlots[picked.id-4] :
                        BinBase+new Vector3(cleaned%2==0?-.021f:.021f,.015f+.005f*cleaned,cleaned<2?.016f:-.014f);
                    StartSweep(Sweep.Carry);
                }else if(elapsed>6)throw new TimeoutException("Basket transfer timed out");
                break;
            case Sweep.Carry:{
                float f=Blend(.56f);
                pose=Between(fromPose,Tool(landing.x,picked.treasure?.142f:.235f,landing.z-.050f,-.19f),f);
                pose.y+=.073f*Mathf.Sin(f*Mathf.PI);
                bed.Move(pose,landing,picked.treasure,0);
                if(f>=1)StartSweep(Sweep.Tip);
                break;
            }
            case Sweep.Tip:{
                pose=fromPose;pose.pitch=Mathf.Lerp(fromPose.pitch,1.02f,Blend(.22f));
                bed.Move(pose,landing,picked.treasure,elapsed-.115f);
                if(elapsed>=.68f){
                    bed.Deposit(picked.treasure);
                    DepositItem();
                    StartSweep(Sweep.Return);
                }
                break;
            }
            case Sweep.Return:{
                float f=Mathf.Clamp01(elapsed/.68f);
                pose=CrossRim(fromPose,Rack,f);
                if(f>=1)StartSweep(cleaned+rescued==TotalItems?Sweep.Won:Sweep.Aim);
                break;
            }
        }
        if(sweep!=Sweep.Extract && ticks>0){
            if(OnTray){
                scene.Advance(pose,ticks);
                settle=.33f;
            }else if(settle>0){
                scene.Advance(parkedTool,ticks);
                settle-=ticks/480f;
            }
        }
    }
    static int Award(bool treasure,double grams){
        int bonus=(int)Math.Round(120.0/(1.0+grams/45.0));
        return (treasure?150:100)+bonus;
    }
    void DepositItem(){
        lastAward=Award(picked.treasure,basketLoss);
        points+=lastAward;lostGrams+=basketLoss;
        picked.saved=true;
        if(picked.treasure)rescued++;else cleaned++;
        Note($"+{lastAward} pts   ·   {basketLoss:F1} g lost",2.1f);
        picked=null;attached=false;
    }
    void UpdateObjects(float dt){
        foreach(var piece in pieces){
            if(piece==picked && sweep==Sweep.Lift && !attached){
                float y=(Quaternion.Inverse(pose.rotation)*(piece.Center-pose.position)).y;
                if(y<=piece.half+loadPad){
                    itemOffset=Quaternion.Inverse(pose.rotation)*piece.Rotation;
                    attached=true;
                }
            }
            if(piece!=picked || !attached){
                if(piece==picked && (sweep==Sweep.Slide || sweep==Sweep.Lift)){
                    Vector3 q=Quaternion.Inverse(pose.rotation)*(piece.Center-pose.position);
                    float u=Mathf.SmoothStep(0,1,(ApproachDistance-q.z)/.012f);
                    if(Mathf.Abs(q.x)<.051f && u>0){
                        var normalUp=pose.rotation*Vector3.up;
                        var level=pose.rotation*Quaternion.Euler(0,piece.yaw-pose.yaw*Mathf.Rad2Deg,0);
                        var p=piece.Center;
                        float rise=(piece.half+.0008f-q.y)/normalUp.y;
                        p.y=Mathf.Max(Mathf.Max(p.y-9.80665f*dt*dt,bed.Surface(p.x,p.z)+.28f*piece.half),p.y+rise*u);
                        piece.Place(p,Quaternion.Slerp(piece.Rotation,level,u));
                        piece.Articulate(dt,null,pose.position+.001f*normalUp,normalUp);
                        continue;
                    }
                }
                if(!piece.saved)piece.Rest(bed,dt);
                piece.Articulate(dt,piece.saved?null:bed,DishBase+Vector3.up*.008f,Vector3.up);
                continue;
            }
            if(sweep==Sweep.Ready || sweep==Sweep.Sift){
                float load=.002f+Mathf.Min(.024f,bed.BasketGrams*.00013f);
                loadPad=Mathf.MoveTowards(loadPad,load,.055f*dt);
            }
            float t=sweep==Sweep.Tip?Mathf.Max(0,elapsed-.14f):0;
            float slide=.5f*7.3f*t*t;
            float clear=.066f+itemReach[piece.id];
            var itemCenter=pose.position+pose.rotation*new Vector3(0,piece.half+loadPad,Mathf.Min(clear,slide));
            var itemRotation=pose.rotation*itemOffset;
            var support=pose.position+pose.rotation*Vector3.up*loadPad;
            var normal=pose.rotation*Vector3.up;
            if(slide>=clear){
                float fall=t-Mathf.Sqrt(2*clear/7.3f);
                float height=Mathf.Clamp((float)basketLoss*.0001f,0,.0055f);
                var target=landing+Vector3.up*(piece.half+.0002f+height);
                float f=Mathf.Clamp01(fall/.154f);
                itemCenter=Vector3.Lerp(itemCenter,target,f);
                itemCenter.y=Mathf.Max(target.y,itemCenter.y-.5f*9.80665f*fall*fall);
                itemRotation=Quaternion.Slerp(itemRotation,Quaternion.identity,f);
                support=landing;normal=Vector3.up;
            }
            piece.Place(itemCenter,itemRotation);
            piece.Articulate(dt,null,support,normal);
        }
    }
    void UpdateCleanup(){
        if(resetCleanup)ResetCleanup();
        float dt=previewCleanup?1f/48:Mathf.Min(.05f,Time.unscaledDeltaTime);
        CleanLook();
        if(!previewCleanup){
            if(Input.GetKeyDown(KeyCode.Escape)){Switch("Lab");return;}
            if(Input.GetKeyDown(KeyCode.R))resetCleanup=true;
            if(Input.GetKeyDown(KeyCode.P))paused=!paused;
        }
        try{
            if(failure==null && bed!=null && scene!=null){
                bed.Poll();
                if(!paused){
                    noticeTime-=dt;
                    if(!previewCleanup){
                        bool ignore=cleanupList || gameMaterialsOpen || OverUI() || frameNo<2;
                        hoverPiece=!ignore && sweep==Sweep.Aim?ClosestPiece(Input.mousePosition):-1;
                        if(!ignore && Input.GetMouseButtonDown(0))Choose(Input.mousePosition);
                        if(Input.GetKeyDown(KeyCode.Space))RequestSift();
                        if(Input.GetKeyDown(KeyCode.Return))RequestDump();
                    }
                    accumulator=Mathf.Min(12,accumulator+480*dt);
                    int ticks=(int)accumulator;accumulator-=ticks;
                    float step=OnTray?ticks/480f:dt;
                    ToolMotion(step,ticks);
                    UpdateObjects(step);
                    TossContents(dt);
                    if(sweep!=Sweep.Extract && (!bed.HasSurface || ((OnTray || settle>0) && frameNo%3==0)))
                        bed.Sample(scene,OnTray?pose:parkedTool);
                }
                scoop.transform.SetPositionAndRotation(pose.position,pose.rotation);
                bed.Draw(clay,cam,scene,scoop.transform,CleanupSlats);
                bed.Shadows(cam,pieces,BinBase,DishBase,pose);
            }
        }catch(Exception e){failure=e.Message;Debug.LogException(e);}
        if(captureTarget)cam.Render();
        frameNo++;
    }
}
