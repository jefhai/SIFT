using UnityEngine;
using System.Collections;
using System.IO;

// Both tools use the selected solver's world. A switch changes the boundary
// submitted at the next frame, without rebuilding grains or their history.
public partial class Studio {
    bool checkingBall,checkingAllBalls;
    static bool SupportsBall(string name)=>name!="Lab" && name!="EXAMM15" && name!="EXAMM16";
    bool supportsBall=>SupportsBall(mode);
    bool ballMode,swapTool,mouseLaunching,spaceLaunching;
    ImpactBall ballVisual;
    float repeatTime;
    const float BallRadius=.032f;
    const float RepeatInterval=.52f;
    void ClearLaunch(){
        mouseLaunching=spaceLaunching=false;
        repeatTime=0;
    }
    void BindTool(bool initial=false){
        if(!supportsBall || scene==null)return;
        ballVisual.SetVisible(ballMode);
        scoop.SetActive(!ballMode);
        if(ballMode){
            clay.SetBuffer("_ImpactBall",scene.Sphere);
            clay.EnableKeyword("SIFT_BALL_ON");
            scene.AdvanceBall(0);
        }else{
            clay.DisableKeyword("SIFT_BALL_ON");
            // ScenePhysics has already submitted the initial scoop pose.
            if(!initial)scene.Advance(pose,0);
        }
    }
    void ChangeTool(){
        swapTool=false;
        if(!supportsBall || scene==null || changing)return;
        held=finishStroke=false;
        ClearLaunch();
        rollTime=0;
        ballMode=!ballMode;
        pose=goal=Pose.Default(slats);
        pose.y=goal.y=.16f;
        BindTool();
        suppressThrough=frameNo+1;
    }
    void Launch(int steps,Vector2 screen){
        Ray ray=cam.ScreenPointToRay(screen);
        // Aim with the pointer in the initial bed plane. Near the horizon
        // use an orbit-facing plane, where a shallow ray is well conditioned.
        Vector3 focus=new Vector3(0,.048f,0);
        var plane=new Plane(Vector3.up,focus);
        if(ray.direction.y>-.08f || !plane.Raycast(ray,out float t) || t>3f)
            new Plane(cam.transform.forward,focus).Raycast(ray,out t);
        Vector3 point=ray.GetPoint(Mathf.Max(.12f,t));
        float span=Mathf.Min(.365f,.64f*Mathf.Max(t,.12f));
        Vector3 start=point-ray.direction*span;
        start.y=Mathf.Max(start.y,.149f);
        // Keep off-tray clicks local to the tabletop even at extreme zoom.
        Vector2 reach=Vector2.ClampMagnitude(new Vector2(point.x,point.z),.65f);
        point.x=reach.x;point.z=reach.y;
        Vector2 origin=Vector2.ClampMagnitude(new Vector2(start.x,start.z),.89f);
        start.x=origin.x;start.z=origin.y;
        float flight=Mathf.Clamp((start-point).magnitude*.50f,.115f,.29f);
        Vector3 velocity=(point-start)/flight+Vector3.up*(.5f*9.80665f*flight);
        scene.AdvanceBall(steps,new Vector4(start.x,start.y,start.z,BallRadius),velocity);
        disturbed=true;
        repeatTime=RepeatInterval;
    }
    void BallInput(int steps){
        bool blocked=frameNo<=suppressThrough || OverUI() || Input.GetMouseButton(1);
        bool click=Input.GetMouseButtonDown(0) && !blocked;
        bool center=Input.GetKeyDown(KeyCode.Space);
        if(click)mouseLaunching=true;
        if(center)spaceLaunching=true;
        if(!Input.GetMouseButton(0) || blocked)mouseLaunching=false;
        if(!Input.GetKey(KeyCode.Space))spaceLaunching=false;
        repeatTime-=steps/480f;
        if(click || center || (repeatTime<=0 && (mouseLaunching || spaceLaunching))){
            Vector2 screen=(click || (!center && mouseLaunching))?(Vector2)Input.mousePosition:
                new Vector2(cam.pixelWidth*.5f,cam.pixelHeight*.5f);
            Launch(steps,screen);
        }else if(disturbed && steps>0)scene.AdvanceBall(steps);
    }

    // Replays the same toggle, camera projection, launch and reset paths as input.
    // Only the diagnostic replays read the sphere back from the GPU.
    void DriveImpactCheck(int steps){
        if(frameNo==2 || frameNo==70 || frameNo==76)ChangeTool();
        if(frameNo==8 || frameNo==32 || frameNo==78 || frameNo==105){
            var point=new Vector2(cam.pixelWidth*.5f,cam.pixelHeight*.5f);
            if(frameNo==32)point.x+=cam.pixelWidth*.115f;
            Launch(steps,point);
        }
        else if(ballMode)scene.AdvanceBall(steps);
        else scene.Advance(pose,steps);
        if(frameNo==30){azimuth=135;elevation=61;}
        if(frameNo==75){azimuth=294;elevation=90;}
        if(frameNo==103){azimuth=65;elevation=14;}
        if(frameNo==98)ResetWorld();
    }
    IEnumerator ImpactChecks(){
        if(menu){yield return null;Switch("EXAMM13");yield break;}
        if(failure!=null || !supportsBall){Debug.LogError(failure);Application.Quit(3);yield break;}
        var state=new Vector4[1];
        for(;;){
            yield return new WaitForEndOfFrame();
            int f=frameNo;
            if(f==4 || f==12 || f==18 || f==27 || f==38 || f==59 || f==72 || f==77 || f==82 || f==97 || f==100 || f==112 || f==128){
                scene.Sphere.GetData(state);
                bool visible=(f>=9 && f<=70) || (f>=79 && f<=98) || f>=106;
                Debug.Log($"SIFT | sphere frame {f} state {state[0]:F5} tool {ballMode}");
                if(scoop.activeSelf==ballMode || visible!=(state[0].w>0) ||
                   (visible && Mathf.Abs(state[0].w-BallRadius)>.00001f)){
                    Debug.LogError("Wrong tool or inactive ball");Application.Quit(10);yield break;
                }
                if(!CheckWorld())yield break;
                CaptureImpact($"Impact-{f:D3}");
            }
            if(f>=128){Debug.Log("SIFT | PASS interactive ball");Application.Quit(0);yield break;}
        }
    }
    void CaptureImpact(string name){
        var saved=RenderTexture.active;
        RenderTexture.active=captureTarget;
        var pixels=new Texture2D(captureTarget.width,captureTarget.height,TextureFormat.RGB24,false);
        pixels.ReadPixels(new Rect(0,0,pixels.width,pixels.height),0,0);
        File.WriteAllBytes(Path.Combine(checkDir,name+".png"),pixels.EncodeToPNG());
        Destroy(pixels);
        RenderTexture.active=saved;
    }

    // -sift-all-impact runs through the menu, all impact scenes and every
    // EXAMM-10 variant. Pause across swaps so the grain comparison is exact.
    static int impactScene;
    int testLaunch;
    void DriveAllImpacts(int steps){
        if(!ballMode)return;
        if(testLaunch!=0){
            float x=testLaunch==1?.5f:.61f;
            testLaunch=0;
            Launch(steps,new Vector2(cam.pixelWidth*x,cam.pixelHeight*.5f));
        }else scene.AdvanceBall(steps);
    }
    IEnumerator AllImpactChecks(){
        var wait=new WaitForEndOfFrame();
        if(menu){
            yield return wait;
            while(impactScene<menuScenes.Length && !SupportsBall(menuScenes[impactScene].name))impactScene++;
            if(impactScene==menuScenes.Length){
                Debug.Log("SIFT | PASS all interactive scenes");
                Application.Quit(0);
            }else Switch(menuScenes[impactScene].name);
            yield break;
        }
        bool Expect(bool ok,string detail){
            if(ok)return true;
            Debug.LogError($"SIFT | FAIL impact {mode} variant {variant}, frame {frameNo} — {detail}");
            Application.Quit(11);
            return false;
        }
        if(!Expect(mode==menuScenes[impactScene].name && failure==null,failure??"Unexpected scene"))yield break;
        // An asynchronously loaded scene can enter Awake after Update.
        // Start scheduling actions only once the initial frame has ended.
        paused=true;
        yield return wait;
        var sphere=new Vector4[1];
        Vector4 Body(){
            scene.Sphere.GetData(sphere);
            return sphere[0];
        }
        bool Active(Vector4 b)=>Mathf.Abs(b.w-BallRadius)<.00001f && b.sqrMagnitude<4f;
        var before=new Vector4[scene.Data.count];
        var after=new Vector4[scene.Data.count];
        foreach(int selector in mode=="EXAMM10"?new[]{1,0,2}:new[]{variant}){
            paused=true;
            if(selector!=variant){
                pendingVariant=selector;
                yield return wait;
                if(!Expect(failure==null && variant==selector && settings,"Model change failed"))yield break;
                ToggleSettings();
            }
            string label=mode=="EXAMM10"?mode+"-"+variantNames[variant]:mode;
            if(!Expect(!ballMode && scoop.activeSelf && Body().w==0,"Dirty initial state"))yield break;
            var world=scene;
            double initialMass=scene.Kilograms;
            swapTool=true;
            yield return wait;
            if(!Expect(ballMode && !scoop.activeSelf && Body().w==0 && clay.IsKeywordEnabled("SIFT_BALL_ON"),"Ghost tool"))yield break;
            int seedCount=scene.Count;
            scene.Data.GetData(before,0,0,seedCount);
            testLaunch=1;
            paused=false;
            yield return wait;
            var initial=Body();
            if(!Expect(Active(initial),"First launch missing"))yield break;
            paused=true;
            yield return wait;
            if(!Expect(Body().Equals(initial),"Ball moved during pause"))yield break;
            paused=false;
            for(int i=0;i<18;i++)yield return wait;
            var landed=Body();
            if(!Expect(Active(landed) && initial.y-landed.y>.08f,"Ball did not descend"))yield break;
            if(!CheckWorld())yield break;
            int impactCount=scene.Count;
            scene.Data.GetData(after,0,0,impactCount);
            int moved=0;
            for(int i=0;i<Mathf.Min(seedCount,impactCount);i++){
                var p=before[i];
                if(p.x*p.x+p.z*p.z<.065f*.065f && (after[i]-p).sqrMagnitude>1e-6f)moved++;
            }
            if(!Expect(moved>32 && System.Math.Abs(scene.Kilograms-initialMass)<.00001,"No central response or mass changed"))yield break;
            CaptureImpact("Impact-"+label);
            testLaunch=2;
            yield return wait;
            var replacement=Body();
            if(!Expect(Active(replacement) && replacement.y>landed.y+.06f,"Relaunch failed"))yield break;
            paused=true;
            int retained=scene.Count;
            scene.Data.GetData(before,0,0,retained);
            swapTool=true;
            yield return wait;
            if(!Expect(scene==world && !ballMode && scoop.activeSelf && Body().w==0 && !clay.IsKeywordEnabled("SIFT_BALL_ON"),"Scoop restore failed"))yield break;
            if(!Expect(scene.Count==retained,"Tool switch changed display count"))yield break;
            scene.Data.GetData(after,0,0,retained);
            for(int i=0;i<retained;i++){
                if(!before[i].Equals(after[i])){
                    Expect(false,$"Paused switch changed grain {i}");yield break;
                }
            }
            swapTool=true;
            yield return wait;
            if(!Expect(Body().w==0 && ballMode && !scoop.activeSelf,"Old sphere reappeared"))yield break;
            swapTool=true;
            yield return wait;
            Debug.Log($"SIFT | impact pass {label}, central moved {moved}, y {initial.y:F4} to {landed.y:F4}, retained {retained}");
        }
        impactScene++;
        Switch("Lab");
    }
}
