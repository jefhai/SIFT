using System.Collections;
using System.IO;
using UnityEngine;

// Player regression, including the actual render-thread handoff.
public partial class Studio {
    static bool cleanVerified;
    IEnumerator EnterCleanup(){
        yield return null;
        if(cleanVerified){Debug.Log("SIFT CLEANUP CHECK PASSED");Application.Quit(0);}
        else Switch("Cleanup");
    }
    void ExpectCleanup(bool ok,string step){
        if(ok && failure==null)return;
        string message=$"SIFT CLEANUP FAIL {step}, phase {sweep}, {failure}";
        Debug.LogError(message);Application.Quit(2);
        throw new System.Exception(message);
    }
    IEnumerator AwaitSweep(Sweep expected){
        int count=0;
        while(sweep!=expected && count++<240 && failure==null)yield return null;
        ExpectCleanup(sweep==expected,"expected "+expected);
    }
    IEnumerator CheckCleanup(string dir){
        Directory.CreateDirectory(dir);
        previewCleanup=true;
        bool quick=System.Array.IndexOf(System.Environment.GetCommandLineArgs(),"-sift-cleanup-smoke")>=0;
        captureTarget=new RenderTexture(Screen.width,Screen.height,24,RenderTextureFormat.ARGB32);
        cam.targetTexture=captureTarget;cam.enabled=false;
        var display=new GameObject("Probe display").AddComponent<Camera>();display.cullingMask=0;
        for(int k=0;k<9;k++)yield return null;
        ExpectCleanup(scene!=null && scene.Count==ScenePhysics.FullCount && bed.HasSurface,"full bed");
        yield return SaveSceneCheck(Path.Combine(dir,"Start.png"));
        double baseline=0;
        int[] order=quick?new[]{0,6}:new[]{0,0,6,1,4,5,7,8,2,3};
        for(int i=0;i<order.Length;i++){
            int index=order[i];
            if(!quick && i==1){
                baseline=basketLoss;
                resetCleanup=true;
                for(int k=0;k<5;k++)yield return null;
                ExpectCleanup(points==0 && wasteCount==0 && scene.Count==ScenePhysics.FullCount,"reset");
            }
            var item=pieces[index];
            foreach(var part in pieces)if(!part.saved){
                float h=bed.Surface(part.Center.x,part.Center.z);
                ExpectCleanup(part.Center.y>=h-(part.treasure?.002f:.003f) && h>.018f,"support "+part.id+" "+part.Center.y+" / "+h);
            }
            Choose(ScreenPoint(item.Center));
            ExpectCleanup(picked==item,"hit "+index);
            yield return AwaitSweep(Sweep.Ready);
            ExpectCleanup(attached && item.Center.y>.128f,"lift "+index);
            if(index==0 || index==6)yield return SaveSceneCheck(Path.Combine(dir,"Lift"+index+".png"));
            Choose(ScreenPoint(item.treasure?BinBase+Vector3.up*.15f:DishBase+Vector3.up*.01f));
            ExpectCleanup(!sendWhenReady,"wrong destination");
            if(i==1 || index==6 || index==5){
                RequestSift();
                yield return null;
                yield return AwaitSweep(Sweep.Ready);
            }
            // Match the time spent above the bed when comparing with a shake.
            if(!quick && i==0)for(int k=0;k<26;k++)yield return null;
            Choose(ScreenPoint(item.treasure?DishBase+Vector3.up*.01f:BinBase+Vector3.up*.15f));
            ExpectCleanup(sendWhenReady,"destination "+index);
            int n=scene.Count,score=points;
            yield return AwaitSweep(Sweep.Tip);
            if(index==0 || index==6)yield return SaveSceneCheck(Path.Combine(dir,"Tip"+index+".png"));
            yield return AwaitSweep(!quick && i==order.Length-1?Sweep.Won:Sweep.Aim);
            ExpectCleanup(item.saved && points-score==Award(item.treasure,basketLoss) && n>=scene.Count &&
                scene.Count+wasteCount==ScenePhysics.FullCount && basketLoss>=0,"transfer");
            ExpectCleanup(item.PinError<.00002f,"watch hinge gap");
            Debug.Log($"SIFT CLEANUP item={index} grains={n-scene.Count} mass={basketLoss:F3}g award={lastAward} total={points} flex={item.Flex:F5} gap={item.PinError:F8}");
            if(!quick && i==1){
                Debug.Log($"SIFT CLEANUP initial={baseline:F2}g sifted={basketLoss:F2}g");
                ExpectCleanup(baseline>basketLoss && Award(false,baseline)<Award(false,basketLoss),"sifting saves litter");
            }
        }
        Vector3 rest=pieces[0].Center;
        int oldScore=points;
        Choose(ScreenPoint(BinBase+new Vector3(0,.013f,-.09f)));
        for(int j=0;j<12;j++)yield return null;
        ExpectCleanup(pieces[0].Center.y>rest.y+.20f,"pedal launch");
        yield return SaveSceneCheck(Path.Combine(dir,"Pedal.png"));
        for(int j=0;j<33;j++)yield return null;
        ExpectCleanup(pieces[0].Center==rest && points==oldScore,"pedal return");
        ExpectCleanup(pieces[6].Flex>.02f,"watch articulation");
        if(!quick)ExpectCleanup(cleaned==4 && rescued==TotalItems-4 && lostGrams>0 && points>850,"round");
        yield return SaveSceneCheck(Path.Combine(dir,"Finish.png"));
        cleanVerified=true;Switch("Lab");
    }
}
