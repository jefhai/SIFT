using System;
using System.IO;
using System.Collections;
using UnityEngine;

// Opt-in standalone check with the real player, D3D11 callbacks and renderer.
public partial class Studio {
    static bool catsVerified;
    static IEnumerator SaveSceneCheck(string file){
        yield return new WaitForEndOfFrame();
        var image=ScreenCapture.CaptureScreenshotAsTexture();
        try { File.WriteAllBytes(file,image.EncodeToPNG()); }
        finally { UnityEngine.Object.Destroy(image); }
    }
    IEnumerator EnterCats(){
        yield return null;
        if(catsVerified){Debug.Log("SIFT CAT CHECK PASSED");Application.Quit(0);}
        else Switch("CatDrop");
    }
    void CheckDrop(bool ok,string item){
        if(ok)return;
        Debug.LogError("SIFT CAT FAILED "+item+" "+failure);
        Application.Quit(2);
        throw new InvalidOperationException(item);
    }
    void CheckPull(bool drag,bool festive=false){
        PullCord chosen=festive?festiveCord:cord;
        Vector2 p=chosen.HandlePixel;
        CheckDrop(!(festive?cord:festiveCord).IsHit(p),"overlapping handles");
        Vector2 q=drag?p-Vector2.up*cam.pixelHeight*.09f:p;
        const float dt=1f/60;
        CheckDrop(!chosen.Tick(dt,p,true,true,false),"premature drop");
        CheckDrop(chosen.Tick(dt,q,false,drag,false),"pull did not trigger");
        if(festive)PullFestive();else PullCat();
        CheckDrop(!chosen.Tick(dt,q,false,drag,false) && !chosen.Tick(dt,q,false,false,false),"repeated trigger");
    }
    float CheckPosition(int start){
        var samples=new Vector4[BatchSize];
        scene.Data.GetData(samples,0,start,BatchSize);
        double y=0;
        foreach(var p in samples){
            if(!(Mathf.Abs(p.x)<.27f && p.y>-.018f && p.y<.40f && Mathf.Abs(p.z)<.19f && p.w>.00079f && p.w<.00136f))
                CheckDrop(false,"invalid position "+p.ToString("F6"));
            y+=p.y;
        }
        return (float)(y/BatchSize);
    }
    IEnumerator CheckCats(string dir){
        Directory.CreateDirectory(dir);
        catCheck=true;
        bool quick=Array.IndexOf(Environment.GetCommandLineArgs(),"-sift-cat-smoke")>=0;
        captureTarget=new RenderTexture(Screen.width,Screen.height,24,RenderTextureFormat.ARGB32);
        cam.targetTexture=captureTarget;cam.enabled=false;
        var display=new GameObject("Probe display").AddComponent<Camera>();
        display.cullingMask=0;
        yield return null;
        CheckDrop(scene!=null && scene.Count==0 && !scoop && cord!=null && festiveCord!=null &&
            festiveCord.HandlePixel.x<cord.HandlePixel.x && festiveCord.HandlePixel.y>cord.HandlePixel.y,"empty start");
        yield return SaveSceneCheck(Path.Combine(dir,"Empty.png"));
        catList=1;
        yield return SaveSceneCheck(Path.Combine(dir,"Models.png"));
        catList=0;
        var empty=Vector2.zero;
        for(int i=0;i<(quick?2:CatSlots+1);i++){
            CheckDrop(nextCoat==i%5,"coat order");
            CheckPull(i%2==1);
            for(int j=0;j<4;j++){cord.Tick(1f/60,empty,false,false,false);yield return null;}
            CheckDrop(presenting==i%5,"presentation");
            if(i<5)yield return SaveSceneCheck(Path.Combine(dir,"Cat"+i+".png"));
            if(i==0){
                paused=true;
                float at=previewTime;
                yield return null;
                CheckDrop(previewTime==at,"pause");
                paused=false;
            }
            previewTime=PreviewSeconds;
            yield return null;
            CheckDrop(scene.Count==Math.Min(i+1,CatSlots)*BatchSize && droppedCats==i+1,"batch "+i);
            for(int j=0;j<24;j++){cord.Tick(1f/60,empty,false,false,false);yield return null;}
            float y=CheckPosition((i%CatSlots)*BatchSize);
            CheckDrop(y<MeanReleaseY()-.045f,"GPU descent "+y);
            Debug.Log($"SIFT CAT DROP {droppedCats} count={scene.Count} meanY={y:F5}");
            if(i==0 || i==CatSlots)yield return SaveSceneCheck(Path.Combine(dir,"Pile"+i+".png"));
        }
        int coat=nextCoat;
        int checkCount=quick?1:6;
        for(int j=0;j<checkCount;j++)CheckPull(j%2==0,true);
        int seen=0;
        for(int j=0;j<checkCount;j++){
            for(int frame=0;presenting<0 && frame<800;frame++){
                festiveCord.Tick(1f/60,empty,false,false,false);
                yield return null;
            }
            int kind=presenting-CoatCount;
            CheckDrop(kind>=0 && kind<6 && (seen&(1<<kind))==0 && nextCoat==coat,"festive cycle");
            seen|=1<<kind;
            string name=FigureName;
            yield return SaveSceneCheck(Path.Combine(dir,"Green"+kind+".png"));
            previewTime=PreviewSeconds;
            for(int frame=0;frame<22;frame++){
                festiveCord.Tick(1f/60,empty,false,false,false);
                yield return null;
            }
            float y=CheckPosition((int)((droppedCats-1)%CatSlots)*BatchSize);
            CheckDrop(y<MeanReleaseY()-.045f,"festive descent "+name);
            Debug.Log($"SIFT CAT FESTIVE {name} meanY={y:F5}");
        }
        for(int i=1;!quick && i<catModels.Length;i++){
            changeCatModel=i;
            yield return null;
            CheckDrop(failure==null && scene!=null && scene.Count==0 && droppedCats==0,"switch "+i);
            CheckPull(false);
            yield return null;
            previewTime=PreviewSeconds;
            for(int j=0;j<5;j++){cord.Tick(1f/60,empty,false,false,false);yield return null;}
            float start=MeanReleaseY();
            float y=CheckPosition(0);
            CheckDrop(y<start-.001f && scene.Count==BatchSize,"motion "+catModels[i].label+" "+y);
            Debug.Log($"SIFT CAT MODEL {catModels[i].label} height={y:F5}");
        }
        changeCatModel=0;
        yield return null;
        CheckDrop(scene!=null && scene.Count==0 && pulls.Count==0 && failure==null,"reset");
        catsVerified=true;Switch("Lab");
    }
    float MeanReleaseY(){
        double sum=0;
        foreach(var p in release){
            if(Mathf.Abs(p.x)+p.w>.25f || Mathf.Abs(p.z)+p.w>.175f)
                CheckDrop(false,"release outside tray "+p.ToString("F6"));
            sum+=p.y;
        }
        return (float)(sum/BatchSize);
    }
}
