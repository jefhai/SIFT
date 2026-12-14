using UnityEngine;
using System.Collections;
using System.IO;

// Both tools use the same EXAMM-13 world. A switch changes the boundary
// submitted at the next frame, without rebuilding grains or their history.
public partial class Studio {
    bool checkingBall;
    bool supportsBall=>mode=="EXAMM13";
    bool ballMode,swapTool,mouseLaunching,spaceLaunching;
    ImpactBall ballVisual;
    float repeatTime;
    const float BallRadius=.032f;
    const float RepeatInterval=.52f;
    void ClearLaunch(){
        mouseLaunching=spaceLaunching=false;
        repeatTime=0;
    }
    void BindTool(){
        if(!supportsBall || scene==null)return;
        ballVisual.SetVisible(ballMode);
        scoop.SetActive(!ballMode);
        if(ballMode){
            clay.SetBuffer("_ImpactBall",scene.Sphere);
            clay.EnableKeyword("SIFT_BALL_ON");
            scene.AdvanceBall(0);
        }else{
            clay.DisableKeyword("SIFT_BALL_ON");
            scene.Advance(pose,0);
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
    // Only this diagnostic mode reads the sphere back from the GPU.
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
                var saved=RenderTexture.active;
                RenderTexture.active=captureTarget;
                var pixels=new Texture2D(captureTarget.width,captureTarget.height,TextureFormat.RGB24,false);
                pixels.ReadPixels(new Rect(0,0,pixels.width,pixels.height),0,0);
                File.WriteAllBytes(Path.Combine(checkDir,$"Impact-{f:D3}.png"),pixels.EncodeToPNG());
                Destroy(pixels);
                RenderTexture.active=saved;
            }
            if(f>=128){Debug.Log("SIFT | PASS interactive ball");Application.Quit(0);yield break;}
        }
    }
}
