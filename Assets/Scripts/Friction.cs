using System.Collections;
using UnityEngine;

public partial class Studio {
    // The model takes absolute grain coefficients and a shared contact
    // multiplier for the scoop and tray. No friction is resolved in Unity.
    const float DefaultStatic=.56f, DefaultSliding=.448f, DefaultSurface=.68f, DefaultRolling=.02f;
    float grainStatic=DefaultStatic,grainSliding=DefaultSliding,surfaceRatio=DefaultSurface,rollingResistance=DefaultRolling;

    void ApplyFriction(){
        scene.SetFriction(grainStatic,grainSliding,surfaceRatio,rollingResistance);
    }

    void FrictionButton(float x){
        Box(x,27,310,49,Paper,12);
        if(Button(x+4,31,104,41,"Friction",true))ToggleSettings();
        Say(x+119,27,184,49,$"μs {grainStatic:F2}  μk {grainSliding:F3}",16,Sea,mono);
    }

    float FrictionSlider(float x,float y,string title,float value,float low,float high,float step,string suffix=""){
        const float track=272;
        var e=Event.current;
        float left=x+55,cy=y+48;
        var hit=new Rect(left-12,cy-19,track+24,38);
        int id=GUIUtility.GetControlID(FocusType.Passive,hit);
        if(e.type==EventType.MouseDown && e.button==0 && Hit(hit))GUIUtility.hotControl=id;
        if(GUIUtility.hotControl==id){
            if(e.type==EventType.MouseDown || e.type==EventType.MouseDrag){
                float t=Mathf.Clamp01((e.mousePosition.x-left)/track);
                value=Mathf.Round(Mathf.Lerp(low,high,t)/step)*step;
                e.Use();
            }else if(e.rawType==EventType.MouseUp){GUIUtility.hotControl=0;e.Use();}
        }
        if(Button(x,cy-18,37,37,"−",true))value-=step;
        if(Button(x+345,cy-18,37,37,"+",true))value+=step;
        value=Mathf.Clamp(value,low,high);
        Say(x,y,255,26,title,18,Ink,bold);
        Say(x+256,y,126,26,value.ToString(step<.01f?"F3":"F2")+suffix,19,Sea,mono,TextAnchor.MiddleRight);
        float mark=track*Mathf.InverseLerp(low,high,value);
        Box(left,cy-3,track,6,Warm,3);
        if(mark>6)Box(left,cy-3,mark,6,Sea,3);
        Box(left+mark-10,cy-10,20,20,Orange,10);
        return value;
    }

    void FrictionSettings(float x,float y,float w,float h){
        Box(x,y,w,h,Paper,22);
        x+=30;
        Say(x,y+22,260,46,"Friction",32,Ink,bold);
        bool reset=Button(x+279,y+27,103,40,"Defaults",true);
        Say(x,y+73,382,26,"EXAMM - 16   /   Experimental",16,Muted,bold);
        Box(x,y+116,382,1,Warm);
        var before=(grainStatic,grainSliding,surfaceRatio,rollingResistance);
        if(reset){
            grainStatic=DefaultStatic;grainSliding=DefaultSliding;
            surfaceRatio=DefaultSurface;rollingResistance=DefaultRolling;
        }
        grainStatic=FrictionSlider(x,y+134,"Grain static friction",grainStatic,.25f,.95f,.01f);
        grainSliding=FrictionSlider(x,y+220,"Grain sliding friction",grainSliding,.35f*grainStatic,grainStatic,.001f);
        Say(x,y+294,382,23,"Sliding range is 35–100% of static friction.",16,Muted);
        Box(x,y+334,382,1,Warm);
        surfaceRatio=FrictionSlider(x,y+353,"Scoop and tray multiplier",surfaceRatio,.35f,1.35f,.01f,"×");
        Say(x,y+428,382,28,$"Surface    μs {grainStatic*surfaceRatio:F3}   μk {grainSliding*surfaceRatio:F3}",17,Sea,mono);
        rollingResistance=FrictionSlider(x,y+479,"Rolling resistance",rollingResistance,0,.12f,.001f);
        if(scene!=null && before!=(grainStatic,grainSliding,surfaceRatio,rollingResistance))ApplyFriction();
        Box(x,y+578,382,1,Warm);
        Say(x,y+598,382,27,"Close settings to resume with these values.",16,Ink);
        Say(x,y+630,382,27,"Refilling the tray keeps these coefficients.",16,Muted);
    }

    // -sift-friction-check <directory> exercises native coefficient updates,
    // follows the shared scoop stroke and checks a refill. Capture the
    // camera render target so this also works on a hidden desktop.
    IEnumerator CheckFriction(){
        var wait=new WaitForEndOfFrame();
        yield return wait;
        if(menu){
            CaptureImpact("FrictionMenu");
            Switch("EXAMM16");
            yield break;
        }
        if(mode!="EXAMM16" || failure!=null || scene==null || supportsBall || scene.Count!=ScenePhysics.FullCount){
            Debug.LogError("SIFT | EXAMM - 16 initialization failed "+failure);
            Application.Quit(3);yield break;
        }
        ToggleSettings();
        grainStatic=.71f;grainSliding=.52f;surfaceRatio=.79f;rollingResistance=.035f;
        ApplyFriction();
        yield return wait;
        CaptureImpact("FrictionSettings");
        ToggleSettings();
        while(frameNo<74)yield return wait;
        if(!CheckWorld())yield break;
        CaptureImpact("FrictionStroke");
        ResetWorld();
        yield return wait;
        if(failure!=null || scene==null || grainStatic!=.71f || grainSliding!=.52f ||
           surfaceRatio!=.79f || rollingResistance!=.035f){
            Debug.LogError("SIFT | EXAMM - 16 refill failed "+failure);
            Application.Quit(8);yield break;
        }
        if(!CheckWorld())yield break;
        Debug.Log("SIFT | PASS EXAMM - 16 friction scene");
        Application.Quit(0);
    }
}
