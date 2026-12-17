using System;
using System.Collections.Generic;
using UnityEngine;

public partial class Studio {
    // Read down each column. A portrait window keeps the original single list.
    const float CardWidth=392,ColumnPitch=CardWidth+14,RowPitch=75;
    bool TwoColumns=>Screen.width>=Screen.height;
    int MenuRows=>TwoColumns?(menuScenes.Length+1)/2:menuScenes.Length;
    bool FooterInGrid=>TwoColumns && menuScenes.Length%2==1;
    float MenuWidth=>TwoColumns?ColumnPitch+CardWidth:CardWidth;
    float MenuHeight=>176+FunHeight+RowPitch*MenuRows+(FooterInGrid?0:87);
    float Scale=>menu ? Mathf.Min(Screen.height/(MenuHeight+52),Screen.width/(TwoColumns?1520f:970f))
                      : Mathf.Min(Screen.height/900f,Screen.width/1160f);
    float Width=>Screen.width/Scale;
    float Height=>Screen.height/Scale;
    float CardX=>Width*(TwoColumns?.035f:.059f);
    Color Ink=>Hex(0x17383A);
    Color Muted=>Hex(0x4B6161);
    Color Paper=>Hex(0xFCFBF6);
    Color Orange=>Hex(0xE96038);
    Color Warm=>Hex(0xE8E8DF);
    Color Sea=>Hex(0x226861);
    static Color Hex(int n)=>new Color32((byte)(n>>16),(byte)(n>>8),(byte)n,255);
    Font text,bold,heavy,mono;
    GUIStyle label;
    readonly Dictionary<(Font,int,Color,TextAnchor),GUIStyle> styles=new Dictionary<(Font,int,Color,TextAnchor),GUIStyle>();
    void InitUI(){
        if(label!=null)return;
        text=Font.CreateDynamicFontFromOSFont("Segoe UI",22);
        bold=Font.CreateDynamicFontFromOSFont("Segoe UI",22);
        heavy=Font.CreateDynamicFontFromOSFont("Segoe UI",64);
        mono=Font.CreateDynamicFontFromOSFont("Consolas",18);
        label=new GUIStyle(GUI.skin.label){padding=new RectOffset(),margin=new RectOffset(),wordWrap=false,clipping=TextClipping.Overflow,richText=false};
    }
    void ReleaseUI(){
        styles.Clear();
        if(text)Destroy(text);if(bold)Destroy(bold);if(heavy)Destroy(heavy);if(mono)Destroy(mono);
    }
    void Box(float x,float y,float w,float h,Color col,int r=0){
        GUI.DrawTexture(new Rect(x,y,w,h),Texture2D.whiteTexture,ScaleMode.StretchToFill,true,0,col,0,r);
    }
    void Say(float x,float y,float w,float h,string s,int size,Color c,Font font=null,TextAnchor a=TextAnchor.MiddleLeft){
        var key=(font?font:text,size,c,a);
        if(!styles.TryGetValue(key,out var style)){
            style=new GUIStyle(label){font=key.Item1,fontSize=size,alignment=a,fontStyle=(font==bold || font==heavy)?FontStyle.Bold:FontStyle.Normal};
            style.normal.textColor=c;
            styles.Add(key,style);
        }
        GUI.Label(new Rect(x,y,w,h),new GUIContent(s),style);
    }
    bool Hit(Rect r)=>r.Contains(Event.current.mousePosition);
    bool Press(Rect r){
        bool on=Hit(r);
        if(on && Event.current.type==EventType.MouseDown && Event.current.button==0){Event.current.Use();return true;}
        return false;
    }
    bool Button(float x,float y,float w,float h,string title,bool solid=false){
        Rect r=new Rect(x,y,w,h);bool hover=Hit(r);
        Box(x,y,w,h,solid?(hover?Sea:Ink):(hover?Warm:Paper),Mathf.Min(12,(int)h/2));
        Say(x,y-1,w,h,title,17,solid?Paper:Ink,bold,TextAnchor.MiddleCenter);
        return Press(r);
    }
    void Logo(float x,float y,float s){
        for(int i=0;i<6;i++){
            float d=i%3==0?9:8;
            float dx=i<3?i*12:i<5?(i-3)*12+6:12;
            float dy=i<3?0:i<5?11:22;
            Box(x+dx*s,y+dy*s,d*s,d*s,i==5?Orange:Ink,(int)(d*s/2));
        }
    }
    static string SceneLabel(string name)=>name switch {
        "Grain"=>"Grain · GPU",
        "EXAMM2"=>"EXAMM - 2",
        "EXAMM3"=>"EXAMM - 3",
        "EXAMM4"=>"EXAMM - 4",
        "EXAMM5"=>"EXAMM - 5",
        "EXAMM6"=>"EXAMM - 6",
        "EXAMM7"=>"EXAMM - 7",
        "EXAMM8"=>"EXAMM - 8",
        "EXAMM9"=>"EXAMM - 9",
        "EXAMM10"=>"EXAMM - 10",
        "EXAMM11"=>"EXAMM - 11",
        "EXAMM12"=>"EXAMM - 12",
        "EXAMM13"=>"EXAMM - 13",
        "EXAMM14"=>"EXAMM - 14",
        "EXAMM16"=>"EXAMM - 16",
        _=>name
    };
    void Entry(float x,float y,int key,string name,string caption){
        bool primary=name==defaultScene;
        var r=new Rect(x,y,CardWidth,67);
        bool hover=Hit(r);
        Box(x,y+3,r.width,r.height,new Color(0,.06f,.06f,.062f),15);
        Box(x,y,r.width,r.height,primary?(hover?Sea:Ink):(hover?Warm:Paper),15);
        Color fg=primary?Paper:Ink;
        Say(x+20,y+5,290,30,SceneLabel(name),23,fg,bold);
        Say(x+20,y+34,306,24,caption,16,primary?Hex(0xC2D8D1):Muted);
        float badge=x+r.width-55;
        if(primary)Say(badge-66,y+16,54,35,"ENTER",15,Paper,mono,TextAnchor.MiddleRight);
        Box(badge,y+16,35,35,primary?Orange:Hex(0xE4EBE4),10);
        Say(badge,y+15,35,35,key<0?"F"+(-key):key.ToString(),19,primary?Paper:Sea,bold,TextAnchor.MiddleCenter);
        if(Press(r))Switch(name);
    }
    void MainMenu(){
        float x=CardX,y=(Height-MenuHeight)*.5f;
        Logo(x+2,y,1);
        Say(x+51,y-1,300,30,"G R A N U L A R   P H Y S I C S",15,Muted,bold);
        Say(x-5,y+19,360,117,"Sift",92,Ink,heavy);
        FunSection(x,y+132);
        y+=FunHeight;
        Say(x+2,y+138,170,30,TwoColumns?"Earlier scenes":"Select a scene",21,Ink,bold);
        if(TwoColumns)Say(x+ColumnPitch+2,y+138,170,30,"Later scenes",21,Ink,bold);
        Say(x+MenuWidth-227,y+138,227,30,"B   Scoop / cannonball",16,Sea,bold,TextAnchor.MiddleRight);
        int rows=MenuRows;
        for(int i=0;i<menuScenes.Length;i++){
            var item=menuScenes[i];
            Entry(x+ColumnPitch*(i/rows),y+176+RowPitch*(i%rows),item.key,item.name,item.caption);
        }
        float footer=y+176+RowPitch*(FooterInGrid?rows-1:rows)+5;
        if(FooterInGrid){
            float right=x+ColumnPitch;
            Say(right+8,footer,280,26,"Dry bentonite  /  8.36 kg  /  50 mm fill",16,Muted);
            Say(right+8,footer+28,280,26,"GPU scenes  ·  1,850,398 grains",15,Muted,mono);
            if(Button(right+CardWidth-92,footer+7,92,42,"Quit"))Application.Quit();
        }else{
            Say(x+2,footer,CardWidth,26,"Dry bentonite    /    8.36 kg    /    50 mm fill",16,Muted);
            if(Button(x,footer+40,92,42,"Quit"))Application.Quit();
            Say(x+104,footer+40,CardWidth-104,42,"GPU scenes   ·   1,850,398 grains",15,Muted,mono,TextAnchor.MiddleRight);
        }
    }
    bool OverUI(){
        var m=new Vector2(Input.mousePosition.x,Screen.height-Input.mousePosition.y)/Scale;
        return ((mode=="Cleanup"||mode=="CatDrop")&&HasGameMaterials&&m.x>Width-190&&m.y<148) || m.y<102 || m.y>Height-91 || settings ||
               (neural && !ballMode && stackedStats && new Rect(154,85,313,49).Contains(m));
    }
    // The virtual width can fall to 1160. Reserve the main row for tool
    // selection and use a second row for the scoop forecast on narrow displays.
    bool stackedStats=>Width<1430;
    void Dashboard(){
        float right=Width-30;
        if(Button(30,27,114,49,"‹   Scenes"))Switch("Lab");
        bool wide=contactStats || mode=="EXAMM8" || mode=="EXAMM9" || mode=="EXAMM11" || mode=="EXAMM12" || mode=="EXAMM13" || mode=="EXAMM14" || mode=="EXAMM16";
        float titleWidth=mode=="EXAMM10"?440:wide?324:mode=="EXAMM"?300:mode=="Grain"?279:234;
        float countX=mode=="EXAMM10"?425:wide?309:mode=="EXAMM"?285:263;
        Box(154,27,titleWidth,49,Paper,12);
        Box(174,47,10,10,(paused||settings)?Orange:Hex(0x388C76),5);
        string title=mode=="EXAMM10"?SceneLabel(mode)+"  /  "+variantNames[variant]:
            !learned && mode=="EXAMM7"?"E7 · Uniform":!learned && mode=="EXAMM6"?"E6 · Control":
            mode=="EXAMM5" && !learned?"E5 · Control":SceneLabel(mode);
        Say(196,26,countX-196,49,title,19,Ink,bold);
        Say(countX,27,155,49,scene!=null && scene.Full?"1,850,398 grains":"Hybrid bed",16,Muted,mono);
        float tools=164+titleWidth;
        if(neural && !ballMode && scene!=null){
            var t=scene.ReadStatus();
            float panel=stackedStats?154:tools+279,py=stackedStats?85:27;
            Box(panel,py,313,49,Paper,12);
            Say(panel+16,py,125,49,$"Zone  {t.grams:F0} g",16,Ink,mono);
            Box(panel+143,py+12,1,25,Warm);
            Say(panel+161,py,141,49,$"+100 ms  {t.forecast:F0} g",16,Sea,mono);
            string details=$"Local passes   {t.level} / 8 steps";
            Color detailColor=Muted;
            if(contactStats){
                var pairs=scene.ReadContacts();
                string rate=pairs.evaluations==0?"—":$"{100.0*pairs.retained/pairs.evaluations:F0}%";
                string activity=substeps?(shortSteps?$"+{t.level} substeps / 8 steps":"Substeps off"):$"Passes {t.level}/8";
                string history=pairs.overflow==0?$"History kept {rate}":$"Cache misses {pairs.overflow:N0}";
                if(pairs.overflow!=0)detailColor=Hex(0xAD431D);
                details=$"Pair evals {pairs.evaluations:N0}  ·  {history}  ·  {activity}";
            }
            Say(0,Height-116,Width,30,details,contactStats && Width<1300?14:16,detailColor,mono,TextAnchor.MiddleCenter);
        }
        if(supportsBall){
            float bar=Mathf.Min(269,right-325-tools);
            float left=Mathf.Floor(bar*.35f);
            Box(tools,27,bar,49,Paper,12);
            if(Button(tools+4,31,left,41,ballMode?"Scoop  B":"Scoop",!ballMode) && ballMode)swapTool=true;
            if(Button(tools+left+7,31,bar-left-11,41,ballMode?"Cannonball":"Cannonball  B",ballMode) && !ballMode)swapTool=true;
        }
        if(mode=="EXAMM16")FrictionButton(tools);
        if(Button(right-315,27,90,49,"Reset"))ResetWorld();
        if(Button(right-215,27,91,49,paused?"Play":"Pause")){paused=!paused;ClearLaunch();}
        if(Button(right-114,27,114,49,"Settings",true))ToggleSettings();
        Box(30,Height-76,Width-60,50,Ink,13);
        string[] key={"LMB","RMB","WHEEL","SPACE","T","TAB"};
        string[] act={"Dig & release","Orbit","Zoom","Shake","Tip","Controls"};
        float[] factors={.215f,.154f,.175f,.18f,.11f,.166f};
        if(ballMode){
            key=new[]{"LMB","RMB","WHEEL","SPACE","B","TAB"};
            act=new[]{"Launch / hold","Orbit","Zoom","Fire centre","Scoop","Controls"};
            factors=new[]{.215f,.15f,.16f,.20f,.12f,.155f};
        }
        float x=53;
        for(int i=0;i<key.Length;i++){
            float kw=key[i].Length*9+16;
            Box(x,Height-64,kw,26,Hex(0x355356),6);
            Say(x,Height-65,kw,28,key[i],15,Paper,mono,TextAnchor.MiddleCenter);
            Say(x+kw+10,Height-77,135,50,act[i],16,Paper);
            x+=(Width-91)*factors[i];
        }
        float gap=109f/(slats+1)-3;
        Say(35,Height-116,410,30,ballMode?"Unlimited rounds    /    Hold to repeat":$"{slats} slats    /    {gap:F2} mm gap",16,Ink,bold);
        Say(Width-384,Height-116,349,30,(tilt?gyro.Source+"   /   ":"")+$"{fps:F0} fps",16,Muted,mono,TextAnchor.MiddleRight);
        if(paused&&!settings)Say(Width/2-54,87,108,30,"PAUSED",16,Ink,bold,TextAnchor.MiddleCenter);
    }
    void SetShortSteps(bool enabled){
        scene?.UseShortSteps(enabled);
        shortSteps=enabled;
    }
    void Options(){
        Box(0,0,Width,Height,new Color(.015f,.052f,.054f,.32f));
        bool learnedControl=mode=="EXAMM5" || mode=="EXAMM6" || mode=="EXAMM7";
        bool scoopSubsteps=substeps && !ballMode;
        float h=710+(mode=="EXAMM10"?142:0)+(learnedControl?82:0)+(scoopSubsteps?82:0);
        float w=442,x=Width-w-30,y=(Height-h)/2;
        if(mode=="EXAMM16")FrictionSettings(x-w-16,y,w,h);
        Box(x,y,w,h,Paper,22);
        x+=30;
        Say(x,y+22,280,46,"Settings",32,Ink,bold);
        if(Button(x+305,y+27,77,40,"Done",true))ToggleSettings();
        if(ballMode){
            Say(x,y+93,340,30,"Cannonball",21,Ink,bold);
            Say(x,y+130,375,29,"Aim with the pointer and click to launch.",17,Ink);
            Say(x,y+158,375,29,"Hold for unlimited rounds. Each launch",17,Muted);
            Say(x,y+184,375,29,"replaces the last ball and keeps the bed.",17,Muted);
        }else{
        Say(x,y+93,250,30,"Scoop slats",19,Ink,bold);
        Say(x+260,y+93,122,30,slats.ToString(),22,Ink,mono,TextAnchor.MiddleRight);
        float sx=x+55,sy=y+150;
        if(Button(x,sy-18,37,37,"−",true))SetSlats(slats-1);
        if(Button(x+345,sy-18,37,37,"+",true))SetSlats(slats+1);
        Box(sx,sy-3,272,6,Warm,3);
        float mark=(slats-5)*272/18f;
        if(mark>6)Box(sx,sy-3,mark,6,Sea,3);
        Box(sx+mark-10,sy-10,20,20,Orange,10);
        if(Hit(new Rect(sx-12,sy-19,296,38)) && (Event.current.type==EventType.MouseDown||Event.current.type==EventType.MouseDrag) && Event.current.button==0){
            SetSlats(Mathf.RoundToInt((Event.current.mousePosition.x-sx)/272*18)+5);Event.current.Use();
        }
        Say(x,y+180,390,24,$"{109f/(slats+1)-3:F2} mm openings   ·   3 mm bars",16,Muted);
        }
        Box(x,y+224,382,1,Warm);
        Say(x,y+241,290,29,"Gyro orbit",19,Ink,bold);
        Say(x,y+268,245,28,gyro.Source,16,Muted);
        if(Button(x+271,y+248,111,42,tilt?"On":"Off",tilt)){tilt=!tilt;gyro.Recenter();}
        Box(x,y+310,382,1,Warm);
        if(mode=="EXAMM10"){
            Say(x,y+325,382,29,"Motion model",19,Ink,bold);
            Say(x,y+352,382,25,"Changing the model refills the tray.",16,Muted);
            for(int i=0;i<variantNames.Length;i++)
                if(Button(x+130*i,y+388,122,43,variantNames[i],i==variant) && i!=variant)pendingVariant=i;
            y+=142;
            Box(x,y+310,382,1,Warm);
        }
        if(scoopSubsteps){
            Say(x,y+325,262,29,"Scoop substeps",19,Ink,bold);
            Say(x,y+352,262,28,(mode=="EXAMM5" || mode=="EXAMM6" || mode=="EXAMM7")?"Half or quarter steps near scoop":"Half steps near a moving scoop",16,Muted);
            if(Button(x+271,y+332,111,42,shortSteps?"Auto":"Off",shortSteps))SetShortSteps(!shortSteps);
            y+=82;
            Box(x,y+310,382,1,Warm);
        }
        if(learnedControl){
            Say(x,y+325,262,29,mode=="EXAMM7"?"Neighbour attention":"Learned impulses",19,Ink,bold);
            Say(x,y+352,262,28,mode=="EXAMM7"?(learned?"Learned contact weights":"Uniform contact weights"):learned?(mode=="EXAMM6"?"Recurrent surface response":"EXAMM contact corrections"):"Analytical contacts only",16,Muted);
            if(Button(x+271,y+332,111,42,learned?"On":"Off",learned)){
                learned=!learned;
                scene?.UseLearned(learned);
            }
            y+=82;
            Box(x,y+310,382,1,Warm);
        }
        Say(x,y+325,390,38,"Controls",21,Ink,bold);
        string[] names={"Drag to dig, release to lift","Move across tray","Lower / raise","Turn / tilt","Shake / pour","Orbit / zoom","Toggle gyro / calibrate","Reset camera / refill","Pause / return to scenes"};
        string[] keys={"LEFT MOUSE","W A S D","Q  E","Z C  /  X V","SPACE  /  T","RMB  /  WHEEL","G  /  H","HOME  /  R","P  /  ESC"};
        if(ballMode){
            names=new[]{"Launch at pointer","Repeat","Launch at centre","Switch to scoop","Orbit / zoom","Orbit with keyboard","Toggle gyro / calibrate","Reset camera / refill","Pause / return to scenes"};
            keys=new[]{"LEFT MOUSE","HOLD","SPACE","B","RMB  /  WHEEL","ARROWS","G  /  H","HOME  /  R","P  /  ESC"};
        }
        for(int i=0;i<names.Length;i++){
            Say(x,y+370+34*i,268,32,names[i],17,Ink);
            Say(x+232,y+370+34*i,150,32,keys[i],16,Sea,mono,TextAnchor.MiddleRight);
        }
    }
    void OnGUI(){
        if(reel)return;
        var restore=RenderTexture.active;
        if(captureTarget && Event.current.type==EventType.Repaint)RenderTexture.active=captureTarget;
        InitUI();
        GUI.matrix=Matrix4x4.Scale(new Vector3(Scale,Scale,1));
        if(mode=="CatDrop")CatUI();
        else if(mode=="Auger")AugerUI();
        else if(mode=="Cleanup")CleanupUI();
        else if(menu)MainMenu();
        else if(settings)Options();
        else Dashboard();
        if(mode=="CatDrop" || mode=="Cleanup")GameMaterialOverlay();
        if(failure!=null){
            Box(Width/2-300,Height/2-57,600,114,Paper,14);
            Say(Width/2-280,Height/2-45,555,45,failure,16,Ink);
            if(Button(Width/2-54,Height/2+3,108,40,"Scenes",true))Switch("Lab");
        }
        if(captureTarget)RenderTexture.active=restore;
    }
}
