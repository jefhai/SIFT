using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;
using System;
using System.IO;
using System.Collections;

// Every archived scene owns one Studio, one camera, and one fresh simulation.
public partial class Studio : MonoBehaviour {
    string mode;
    bool menu=>mode=="Lab";
    bool neural=>ScenePhysics.HasForecast(mode);
    bool contactStats=>ScenePhysics.HasContacts(mode);
    bool substeps=>ScenePhysics.UsesSubsteps(mode);
    bool shortSteps=true,learned=true;
    const string defaultScene="EXAMM2";
    // Creation order, with compact TRACE beside its GPU comparator.
    // Preserve the published shortcuts when rearranging cards.
    static readonly (int key,string name,string caption)[] menuScenes={
        (1,"Talus","Heightfield and loose grains on CPU"),
        (2,"Grain","GPU contact baseline · uncalibrated"),
        (5,"TRACE","Compact TRACE · learned model"),
        (3,"EXAMM","Scoop forecast and local passes"),
        (4,defaultScene,"Learned grain contacts"),
        (6,"EXAMM3","Attention and an evolved cell"),
        (7,"EXAMM4","Evolved grain contacts · rotation"),
        (8,"EXAMM5","Learned impulses · scoop substeps"),
        (9,"EXAMM6","Learned surface contacts"),
        (0,"EXAMM7","Neural contact graph · gravity"),
        (-1,"EXAMM8","Learned grain motion · experimental"),
        (-2,"EXAMM9","Evolved grain motion · 120 Hz"),
        (-3,"EXAMM10","Evolved grain motion · 400 Hz"),
        (-4,"EXAMM11","Learned release and flight · 400 Hz"),
        (-5,"EXAMM12","Recurrent motion transfer · 400 Hz"),
        (-6,"EXAMM13","Load transport and release · 400 Hz"),
        (-7,"EXAMM14","Longer rollout training · 400 Hz"),
        (-11,"EXAMM16","Learned friction · scoop · 400 Hz")
    };
    Camera cam;
    GameObject tray,scoop,desk;
    Mesh ground;
    Material clay,table;
    ScenePhysics scene;
    GyroInput gyro;
    Pose pose,goal;
    int slats;
    static readonly string[] variantNames={"Hybrid","DEM","MPM"};
    int variant=1,pendingVariant=-1;
    float azimuth,elevation,range,rollTime,accumulator,fps=60;
    bool tilt,held,paused,settings,changing,finishStroke;
    int suppressThrough=1;
    string failure;
    Vector3 lastMouse;
    int frameNo;
    bool checking,reel;
    static readonly string[] reelScenes={"Grain","TRACE","EXAMM7"};
    // Full stroke, slat changes and reset for each solver, then short reloads.
    // Every solver switch goes through Lab in the same player process.
    static readonly string[] checkOrder={
        "EXAMM","Grain","Talus","EXAMM2","TRACE","EXAMM3","EXAMM4","EXAMM5","EXAMM6","EXAMM7","EXAMM8","EXAMM9","EXAMM10","EXAMM11","EXAMM12","EXAMM13","EXAMM14",
        "EXAMM","EXAMM2","TRACE","EXAMM3","EXAMM4","EXAMM5","EXAMM6","EXAMM7","EXAMM8","EXAMM9","EXAMM10","EXAMM11","EXAMM12","EXAMM13","EXAMM14"
    };
    static int phase;
    static string checkDir;
    static int lastSlots=-1;
    RenderTexture captureTarget;
    bool disturbed;
    void Awake(){
        mode=gameObject.scene.name;
        Debug.Log("SIFT | entering "+mode);
        string[] args=Environment.GetCommandLineArgs();
        int probeModel=Array.IndexOf(args,"-sift-game-model");
        if(probeModel>=0 && probeModel+1<args.Length){
            int index=Array.IndexOf(cleanupModels,args[probeModel+1]);
            if(index>0){
                cleanupModel=index;
                catModel=Array.FindIndex(catModels,m=>m.id==cleanupModels[index]);
            }
        }
        int augerProbe=Array.IndexOf(args,"-sift-auger-check");
        int cleanProbe=Array.IndexOf(args,"-sift-cleanup-check");
        if(menu && cleanProbe>=0 && cleanProbe+1<args.Length)StartCoroutine(EnterCleanup());
        int catProbe=Array.IndexOf(args,"-sift-cat-check");
        if(menu && catProbe>=0 && catProbe+1<args.Length)StartCoroutine(EnterCats());
        int test=Array.IndexOf(args,"-sift-check");
        if(augerProbe>=0)test=augerProbe;
        int frictionProbe=Array.IndexOf(args,"-sift-friction-check");
        if(frictionProbe>=0)test=frictionProbe;
        int checkBall=Array.IndexOf(args,"-sift-impact");
        checkingBall=checkBall>=0;
        if(checkingBall)test=checkBall;
        int allImpact=Array.IndexOf(args,"-sift-all-impact");
        checkingAllBalls=allImpact>=0 && allImpact+1<args.Length;
        if(checkingAllBalls)test=allImpact;
        int record=Array.IndexOf(args,"-sift-reel");
        reel=record>=0 && record+1<args.Length;
        if(reel)test=record;
        checking=test>=0 && test+1<args.Length;
        if(checking){checkDir=args[test+1];Directory.CreateDirectory(checkDir);}
        QualitySettings.vSyncCount=0;
        Application.targetFrameRate=menu?60:120;
        QualitySettings.antiAliasing=4;
        QualitySettings.shadows=ShadowQuality.All;
        QualitySettings.shadowDistance=1.9f;
        QualitySettings.shadowResolution=ShadowResolution.VeryHigh;
        QualitySettings.shadowCascades=2;
        QualitySettings.pixelLightCount=3;
        RenderSettings.ambientMode=AmbientMode.Flat;
        RenderSettings.ambientLight=new Color(.77f,.79f,.81f);
        RenderSettings.reflectionIntensity=.62f;
        RenderSettings.skybox=null;
        Light Key(string label,Vector3 towards,float power,Color tint,bool shadow){
            var light=new GameObject(label).AddComponent<Light>();
            light.type=LightType.Directional;
            light.transform.rotation=Quaternion.LookRotation(-towards);
            light.intensity=power;light.color=tint;
            if(shadow){light.shadows=LightShadows.Soft;light.shadowBias=.009f;light.shadowNormalBias=.12f;light.shadowStrength=.56f;light.shadowNearPlane=.02f;}
            return light;
        }
        RenderSettings.sun=Key("Window",new Vector3(-.42f,1,-.33f),1.1f,new Color(1,.96f,.89f),true);
        Key("Bounce",new Vector3(.7f,.56f,.8f),.54f,new Color(.89f,.95f,1),false);
        cam=new GameObject("Orbit").AddComponent<Camera>();
        cam.tag="MainCamera";
        cam.nearClipPlane=.007f;cam.farClipPlane=8;
        cam.fieldOfView=36;cam.clearFlags=CameraClearFlags.SolidColor;
        cam.backgroundColor=new Color(.89f,.89f,.855f);
        cam.allowHDR=false;
        if(checking){
            captureTarget=new RenderTexture(reel?832:Screen.width,reel?720:Screen.height,24,RenderTextureFormat.ARGB32);
            captureTarget.antiAliasing=1;
            cam.targetTexture=captureTarget;
            cam.enabled=false;
        }
        if(mode!="Auger")tray=Plastic.Tray();
        desk=new GameObject("Worktop");
        ground=new Mesh();
        ground.vertices=new[]{new Vector3(-5,-.011f,-5),new Vector3(-5,-.011f,5),new Vector3(5,-.011f,5),new Vector3(5,-.011f,-5)};
        ground.triangles=new[]{0,1,2,0,2,3};
        desk.AddComponent<MeshFilter>().sharedMesh=ground;
        table=new Material(Resources.Load<Shader>("Surface"));
        desk.AddComponent<MeshRenderer>().sharedMaterial=table;
        if(mode=="CatDrop"){
            OpenCats();
            if(catProbe>=0 && catProbe+1<args.Length)StartCoroutine(CheckCats(args[catProbe+1]));
            return;
        }
        clay=new Material(Resources.Load<Shader>("Bentonite"));
        if(mode=="Auger"){
            OpenAuger();
            if(checking)StartCoroutine(CheckAuger());
            return;
        }
        if(mode=="Cleanup"){
            OpenCleanup();
            if(cleanProbe>=0 && cleanProbe+1<args.Length)StartCoroutine(CheckCleanup(args[cleanProbe+1]));
            return;
        }
        slats=checking?12:Mathf.Clamp(lastSlots<0?PlayerPrefs.GetInt("slats",12):lastSlots,5,23);
        SetSlats(slats);
        CameraHome();
        if(!menu)gyro=new GyroInput();
        ResetWorld();
        lastMouse=Input.mousePosition;
        if(checking)StartCoroutine(augerProbe>=0?CheckAuger():checkingAllBalls?AllImpactChecks():checkingBall?ImpactChecks():reel?Comparison():frictionProbe>=0?CheckFriction():Checks());
    }
    void ResetWorld(){
        held=finishStroke=disturbed=false;paused=false;settings=false;accumulator=rollTime=0;
        pose=goal=Pose.Default(slats);
        if(menu){pose.x=-.049f;pose.y=.063f;pose.z=-.019f;pose.yaw=-2.30f;pose.pitch=.137f;}
        ClearLaunch();swapTool=false;
        ballVisual?.Dispose();ballVisual=null;
        scene?.Dispose();scene=null;
        try{
            scene=new ScenePhysics(mode,pose,variant);
            if(mode=="EXAMM16")ApplyFriction();
            if(supportsBall){
                ballVisual=new ImpactBall(scene.Sphere);
                BindTool(initial:true);
            }
            scene.UseShortSteps(shortSteps);scene.UseLearned(learned);failure=null;
            if(mode=="EXAMM10")Debug.Log("SIFT | EXAMM10 model "+variantNames[variant]);
        }
        catch(Exception e){Debug.LogException(e); failure=e.Message;}
    }
    void CameraHome(){azimuth=menu?-27:36;elevation=menu?38:48;range=menu?1.02f:1.035f;gyro?.Recenter();}
    void Switch(string name){
        if(changing)return;
        changing=true;
        SceneManager.LoadSceneAsync(name);
    }
    void SetSlats(int n){
        if(scoop && slats==n)return;
        slats=Mathf.Clamp(n,5,23);
        if(!checking){lastSlots=slats;PlayerPrefs.SetInt("slats",slats);}
        if(scoop)Plastic.Dispose(scoop);
        scoop=Plastic.Scoop(slats);
        scoop.SetActive(!ballMode);
        pose.slats=goal.slats=slats;
    }
    void Look(float dt){
        if(!menu && !settings && !checking){
            if(Input.GetKeyDown(KeyCode.G)){tilt=!tilt;gyro.Recenter();}
            if(Input.GetKeyDown(KeyCode.H))gyro.Recenter();
            var motion=gyro.Delta();
            if(tilt){azimuth+=motion.x;elevation+=motion.y;}
            if(Input.GetMouseButton(1)){
                Vector3 d=Input.mousePosition-lastMouse;
                azimuth+=d.x*260/Screen.height;elevation-=d.y*160/Screen.height;
            }
            if(Input.GetKeyDown(KeyCode.Home))CameraHome();
            azimuth+=Axis(KeyCode.RightArrow,KeyCode.LeftArrow)*dt*78;
            elevation+=Axis(KeyCode.UpArrow,KeyCode.DownArrow)*dt*64;
            if(!Input.GetKey(KeyCode.LeftShift))range*=Mathf.Exp(-.084f*Input.mouseScrollDelta.y);
            range=Mathf.Clamp(range,.24f,1.72f);
            elevation=Mathf.Clamp(elevation,ballMode?0:9,ballMode?90:89.4f);
        }
        lastMouse=Input.mousePosition;
        var q=Quaternion.Euler(elevation,azimuth,0);
        float aspect=cam.aspect;
        float gap=menu?Mathf.Clamp((CardX+MenuWidth+40)/Width,.27f,.59f):0;
        float dist=menu?Mathf.Max(.95f,1.09f/((1-gap)*aspect)):range*Mathf.Max(1,1.28f/aspect);
        cam.transform.SetPositionAndRotation(new Vector3(0,menu?.042f:.048f,0)-q*Vector3.forward*dist,q);
        cam.ResetProjectionMatrix();
        if(menu){var mat=cam.projectionMatrix;mat.m02=-gap*.92f;cam.projectionMatrix=mat;}
    }
    int Axis(KeyCode a,KeyCode b)=>(Input.GetKey(a)?1:0)-(Input.GetKey(b)?1:0);
    void Control(float dt){
        bool pressed=Input.GetMouseButtonDown(0) && frameNo>suppressThrough && !OverUI();
        if(pressed || held){
            var ray=cam.ScreenPointToRay(Input.mousePosition);
            if(new Plane(Vector3.up,Vector3.up*.05f).Raycast(ray,out float t)){
                var point=ray.GetPoint(t);
                if(pressed && Mathf.Abs(point.x)<.27f && Mathf.Abs(point.z)<.2f){
                    held=true;finishStroke=false;goal.y=.022f;goal.pitch=.21f;
                }
                if(held){goal.x=point.x;goal.z=point.z;}
            }
        }
        if(held && !Input.GetMouseButton(0)){held=false;finishStroke=true;}
        float speed=Input.GetKey(KeyCode.LeftShift)?.082f:.235f;
        Vector3 travel=Quaternion.Euler(0,azimuth,0)*new Vector3(Axis(KeyCode.D,KeyCode.A),0,Axis(KeyCode.W,KeyCode.S));
        goal.x+=travel.x*speed*dt;goal.z+=travel.z*speed*dt;
        goal.y+=Axis(KeyCode.E,KeyCode.Q)*dt*speed*.69f;
        if(Input.GetKey(KeyCode.LeftShift))goal.y+=.008f*Input.mouseScrollDelta.y;
        goal.yaw+=Axis(KeyCode.C,KeyCode.Z)*dt*1.59f;
        goal.pitch+=Axis(KeyCode.X,KeyCode.V)*dt*1.23f;
        goal.pitch=Mathf.Clamp(goal.pitch,-.38f,1.22f);
        goal.y=Mathf.Clamp(goal.y,.006f,.188f);
        goal.x=Mathf.Clamp(goal.x,-.189f,.189f);
        goal.z=Mathf.Clamp(goal.z,-.105f,.105f);
        if(Input.GetKeyDown(KeyCode.LeftBracket))SetSlats(slats-1);
        if(Input.GetKeyDown(KeyCode.RightBracket))SetSlats(slats+1);
        Pose target=goal;
        if(Input.GetKey(KeyCode.T))target.pitch=1.03f;
        if(Input.GetKey(KeyCode.Space)){
            rollTime+=dt;
            target.x+=.009f*Mathf.Sin(rollTime*33);
            target.z+=.004f*Mathf.Sin(rollTime*24);
        }
        float cy=Mathf.Abs(Mathf.Cos(target.yaw)),sy=Mathf.Abs(Mathf.Sin(target.yaw));
        float w=.245f-.057f*cy-.076f*sy;
        float l=.171f-.057f*sy-.076f*cy;
        target.x=Mathf.Clamp(target.x,-w,w);target.z=Mathf.Clamp(target.z,-l,l);
        target.y=Mathf.Max(target.y,.004f+.064f*Mathf.Abs(Mathf.Sin(target.pitch)));
        pose.pitch=Mathf.MoveTowards(pose.pitch,target.pitch,1.78f*dt);
        pose.yaw=Mathf.MoveTowards(pose.yaw,target.yaw,1.86f*dt);
        // Lower independently so a quick stroke across the pan still digs.
        Vector3 offset=target.position-pose.position;
        offset.y=0;
        Vector3 next=pose.position+Vector3.ClampMagnitude(offset,dt*.29f);
        next.y=Mathf.MoveTowards(pose.y,target.y,dt*.26f);
        pose.x=next.x;pose.z=next.z;
        pose.y=Mathf.Max(next.y,.004f+.064f*Mathf.Abs(Mathf.Sin(pose.pitch)));
        if(finishStroke && (offset.sqrMagnitude<.000064f && Mathf.Abs(pose.y-target.y)<.002f)){
            finishStroke=false;goal.y=.126f;goal.pitch=-.11f;
        }
    }
    void Update(){
        if(changing)return;
        if(mode=="Auger"){UpdateAuger();return;}
        if(mode=="CatDrop"){UpdateCats();return;}
        if(mode=="Cleanup"){UpdateCleanup();return;}
        // Swap only between rendered frames, with a fresh native world and bed.
        if(pendingVariant>=0){
            variant=pendingVariant;pendingVariant=-1;
            bool restorePause=paused;
            ResetWorld();
            paused=restorePause;settings=failure==null;
            suppressThrough=frameNo+2;
        }
        float dt=Mathf.Min(.05f,Time.unscaledDeltaTime);
        fps=Mathf.Lerp(fps,1/Mathf.Max(.0001f,Time.unscaledDeltaTime),.05f);
        if(!checking){
            if(Input.GetKeyDown(KeyCode.Escape)){
                if(settings)ToggleSettings();
                else if(!menu)Switch("Lab");
                else Application.Quit();
            }
            if(menu){
                if(Input.GetKeyDown(KeyCode.F9))Switch("CatDrop");
                if(Input.GetKeyDown(KeyCode.F10))Switch("Cleanup");
                if(Input.GetKeyDown(KeyCode.F12))Switch("Auger");
                if(Input.GetKeyDown(KeyCode.Return) || Input.GetKeyDown(KeyCode.KeypadEnter))Switch(defaultScene);
                foreach(var item in menuScenes){
                    if(item.key<0){
                        var shortcut=item.key switch {-1=>KeyCode.F1,-2=>KeyCode.F2,-3=>KeyCode.F3,-4=>KeyCode.F4,-5=>KeyCode.F5,-6=>KeyCode.F6,-7=>KeyCode.F7,-11=>KeyCode.F11,_=>KeyCode.None};
                        if(Input.GetKeyDown(shortcut))Switch(item.name);
                        continue;
                    }
                    if(Input.GetKeyDown((KeyCode)((int)KeyCode.Alpha0+item.key)) ||
                       Input.GetKeyDown((KeyCode)((int)KeyCode.Keypad0+item.key)))Switch(item.name);
                }
            }else{
                if(Input.GetKeyDown(KeyCode.Tab))ToggleSettings();
                if(Input.GetKeyDown(KeyCode.P)){paused=!paused;ClearLaunch();}
                if(supportsBall && !settings && Input.GetKeyDown(KeyCode.B))swapTool=true;
                if(Input.GetKeyDown(KeyCode.R))ResetWorld();
            }
        }
        if(swapTool)ChangeTool();
        Look(dt);
        if(scene!=null && !menu && !paused && !settings && !changing){
            accumulator=Mathf.Min(10f,accumulator+dt*480);
            int steps=checking?8:(int)accumulator;
            accumulator=checking?0:accumulator-steps;
            if(checkingAllBalls)DriveAllImpacts(steps);
            else if(checkingBall)DriveImpactCheck(steps);
            else if(ballMode)BallInput(steps);
            else if(steps>0){
                Pose before=pose;
                if(checking)DriveCheck();else Control(steps/480f);
                // A newly loaded bed is at rest until the first tool movement.
                disturbed |= checking || before.x!=pose.x || before.z!=pose.z || before.y!=pose.y
                    || before.pitch!=pose.pitch || before.yaw!=pose.yaw;
                if(disturbed)scene.Advance(pose,steps);
            }
        }
        scoop.transform.SetPositionAndRotation(pose.position,pose.rotation);
        if(scene!=null){
            clay.SetMatrix("_Scoop",scoop.transform.worldToLocalMatrix);
            clay.SetFloat("_Pitch",.109f/(slats+1));
            clay.SetBuffer("_Grains",scene.Data);
            var rp=new RenderParams(clay){worldBounds=new Bounds(Vector3.zero,Vector3.one*1.5f),camera=cam,shadowCastingMode=ShadowCastingMode.Off};
            if(!reel)Graphics.RenderPrimitives(rp,MeshTopology.Triangles,scene.Count*6);
        }
        if(reel && !menu && frameNo%3==0)RecordViews(frameNo+1);
        else if(captureTarget && !reel)cam.Render();
        frameNo++;
    }
    void ToggleSettings(){
        settings=!settings;
        ClearLaunch();
        suppressThrough=frameNo+2;
        held=false;
    }
    void OnDestroy(){
        if(mode=="CatDrop")CloseCats();
        if(mode=="Cleanup")CloseCleanup();
        if(mode=="Auger")CloseAuger();
        if(captureTarget){if(cam)cam.targetTexture=null;captureTarget.Release();Destroy(captureTarget);}
        ballVisual?.Dispose();scene?.Dispose();gyro?.Dispose();
        Plastic.Dispose(tray);Plastic.Dispose(scoop);
        Destroy(clay);Destroy(table);Destroy(ground);
        ReleaseUI();
    }
    // Scripted input path for reproducible in-player captures and GPU readback.
    void DriveCheck(){
        int f=frameNo;
        if(f<18)return;
        if(f<42){float t=(f-17)/24f;pose.y=Mathf.Lerp(.092f,.025f,t);pose.z=Mathf.Lerp(.012f,-.050f,t);}
        else if(f<74){float t=(f-41)/32f;pose.x=Mathf.Lerp(.085f,.066f,t);pose.z=Mathf.Lerp(-.05f,.05f,t);pose.y=Mathf.Lerp(.025f,.018f,t);pose.pitch=Mathf.Lerp(.22f,.10f,t);}
        else if(f<100){float t=(f-73)/26f;pose.y=Mathf.Lerp(.018f,.125f,t);pose.pitch=Mathf.Lerp(.10f,-.09f,t);}
        else if(f>=124 && f<165)pose.pitch=Mathf.Lerp(-.09f,1.05f,(f-123)/41f);
    }
    // Both views read exactly the same rendered particle buffer. No solver
    // step, pose update, camera smoothing or HUD is interleaved between them.
    void RecordViews(int frame){
        var saved=RenderTexture.active;
        var shot=new Texture2D(captureTarget.width,captureTarget.height,TextureFormat.RGB24,false);
        void View(string label,float angle,float pitch,float range,Vector3 focus){
            var rotation=Quaternion.Euler(pitch,angle,0);
            cam.aspect=(float)captureTarget.width/captureTarget.height;
            cam.transform.SetPositionAndRotation(focus-rotation*Vector3.forward*range,rotation);
            // An immediate camera render consumes the procedural draw.
            // Submit it once for each camera, including the second view.
            var draw=new RenderParams(clay){worldBounds=new Bounds(Vector3.zero,Vector3.one*1.5f),camera=cam,shadowCastingMode=ShadowCastingMode.Off};
            Graphics.RenderPrimitives(draw,MeshTopology.Triangles,scene.Count*6);
            cam.Render();
            RenderTexture.active=captureTarget;
            shot.ReadPixels(new Rect(0,0,shot.width,shot.height),0,0,false);
            File.WriteAllBytes(Path.Combine(checkDir,$"{label}-{mode}-{frame:D3}.png"),shot.EncodeToPNG());
        }
        View("basket",131f,53f,.427f,new Vector3(.072f,.073f,.010f));
        View("side",-116f,26f,.401f,new Vector3(.069f,.084f,.015f));
        RenderTexture.active=saved;
        Destroy(shot);
    }
    IEnumerator Comparison(){
        if(failure!=null){Debug.LogError(failure);Application.Quit(3);yield break;}
        if(menu){yield return null;Switch(reelScenes[0]);yield break;}
        int index=Array.IndexOf(reelScenes,mode);
        if(index<0 || slats!=12){Application.Quit(6);yield break;}
        for(;;){
            yield return new WaitForEndOfFrame();
            if((frameNo==1 || frameNo==101 || frameNo==184) && !CheckWorld())yield break;
            if(frameNo<184)continue;
            Debug.Log("SIFT | recorded 62 pairs of views for "+mode);
            if(index+1<reelScenes.Length)Switch(reelScenes[index+1]);
            else{Debug.Log("SIFT | PASS comparison capture");Application.Quit(0);}
            yield break;
        }
    }
    bool CheckWorld(){
        try{scene.Validate();return true;}
        catch(Exception e){Debug.LogException(e);Application.Quit(9);return false;}
    }
    IEnumerator Checks(){
        if(failure!=null){Debug.LogError(failure); Application.Quit(3);yield break;}
        float start=Time.realtimeSinceStartup;
        int index=phase/2;
        if(index>=checkOrder.Length || menu!=(phase%2==0) || (!menu && mode!=checkOrder[index])){
            Debug.LogError("Unexpected scene during Sift check: "+mode);Application.Quit(6);yield break;
        }
        bool repeat=!menu && Array.IndexOf(checkOrder,mode)<index;
        ScenePhysics.ContactStats peak=default;
        for(;;){
            yield return new WaitForEndOfFrame();
            if(frameNo==12 || (!menu && (frameNo==101||frameNo==184||frameNo==194))){
                if(!menu && !CheckWorld())yield break;
                string capture=Path.Combine(checkDir,phase+"-"+mode+"-"+frameNo+".png");
                var saved=RenderTexture.active;
                RenderTexture.active=captureTarget;
                var shot=new Texture2D(Screen.width,Screen.height,TextureFormat.RGB24,false);
                shot.ReadPixels(new Rect(0,0,Screen.width,Screen.height),0,0);
                shot.Apply();
                RenderTexture.active=saved;
                File.WriteAllBytes(capture,shot.EncodeToPNG());Destroy(shot);
                Debug.Log("SIFT | captured "+capture+" / "+fps.ToString("F1")+" fps");
            }
            if(menu && frameNo>=15){phase++;Switch(checkOrder[index]);yield break;}
            if(contactStats && frameNo<=184){
                var p=scene.ReadContacts();
                if(p.retained>p.evaluations || p.sliding>p.evaluations || p.overflow>p.evaluations){
                    Debug.LogError(mode+" contact counters invalid");Application.Quit(7);yield break;
                }
                peak.evaluations=Math.Max(peak.evaluations,p.evaluations);
                peak.retained=Math.Max(peak.retained,p.retained);
                peak.sliding=Math.Max(peak.sliding,p.sliding);
                peak.overflow=Math.Max(peak.overflow,p.overflow);
            }
            if(neural && frameNo==184){
                var t=scene.ReadStatus();
                string work=substeps?"extra substeps":"local passes";
                Debug.Log($"SIFT | {mode} observations {t.samples}, dropped {t.dropped}, bounded reads {t.waits}, {work} {t.passes}, zone {t.grams:F2} g, forecast {t.forecast:F2} g");
                if(t.samples<175 || t.passes==0 || t.dropped!=0 || !(t.forecast>=0 && t.forecast<=800) ||
                    !(t.grams>=0 && t.grams<=scene.Kilograms*1000) || t.level<0){
                    Debug.LogError(mode+" controller inactive or invalid");Application.Quit(4);yield break;
                }
                if(contactStats){
                    Debug.Log($"SIFT | {mode} peak directed counts: evaluations {peak.evaluations}, retained {peak.retained}, sliding {peak.sliding}, overflow {peak.overflow}");
                    if(peak.evaluations==0 || peak.retained==0 || peak.retained>peak.evaluations){
                        Debug.LogError(mode+" contact history inactive or invalid");Application.Quit(7);yield break;
                    }
                }
            }
            if(repeat && frameNo==16){
                var t=scene.ReadStatus();
                if((mode=="EXAMM8" || mode=="EXAMM9" || mode=="EXAMM10" || mode=="EXAMM11" || mode=="EXAMM12" || mode=="EXAMM13" || mode=="EXAMM14") && !CheckWorld())yield break;
                if(neural && (t.samples==0 || t.samples>16)){Debug.LogError(mode+" reload history invalid");Application.Quit(5);yield break;}
                Debug.Log("SIFT | fresh reload "+mode);
                if(index==checkOrder.Length-1){
                    Debug.Log("SIFT | PASS repeated scene load");Application.Quit(0);yield break;
                }
                phase++;Switch("Lab");yield break;
            }
            if(!menu && frameNo==185){ToggleSettings();SetSlats(21);}
            if(!menu && frameNo==196){
                if(substeps)SetShortSteps(false);
                if(mode=="EXAMM5" || mode=="EXAMM6" || mode=="EXAMM7"){learned=false;scene.UseLearned(false);}
                ToggleSettings();SetSlats(7);
            }
            if(!menu && frameNo==202){
                ResetWorld();
                var status=scene?.ReadStatus()??default(ScenePhysics.Telemetry);
                var contacts=scene?.ReadContacts()??default(ScenePhysics.ContactStats);
                if(failure!=null || scene==null || pose.slats!=7 || status.samples!=0 || status.passes!=0 ||
                    contacts.evaluations!=0 || contacts.retained!=0 || contacts.sliding!=0 || contacts.overflow!=0){
                    Debug.LogError(mode+" reset failed: "+failure);Application.Quit(8);yield break;
                }
            }
            if(!menu && frameNo==204){
                if(!CheckWorld())yield break;
                Debug.Log("SIFT | cycle "+mode+" in "+(Time.realtimeSinceStartup-start).ToString("F2")+" s");
                phase++;Switch("Lab");yield break;
            }
        }
    }
}
