using UnityEngine;

public partial class Studio {
    void CleanupCard(float x,float y){
        var r=new Rect(x,y,CardWidth,74);
        Box(x,y+3,r.width,r.height,new Color(0,.06f,.06f,.065f),15);
        Box(x,y,r.width,r.height,Hit(r)?Hex(0xB1DDC9):Hex(0xD2ECDD),15);
        // Match the coral pedal bin and the paw coin on the worktop.
        Box(x+22,y+24,29,34,Hex(0xB84324),6);
        Box(x+22,y+24,27,31,Orange,5);
        Box(x+18,y+19,36,7,Hex(0xB84324),3);
        Box(x+30,y+14,13,7,Hex(0xB84324),3);
        for(int i=0;i<3;i++)Box(x+28+i*6,y+31,2,16,Paper,1);
        Box(x+41,y+35,26,26,Hex(0xAD6819),13);
        Box(x+42,y+34,24,24,Hex(0xFFC54A),12);
        Box(x+47,y+44,14,5,Paper,2);Box(x+52,y+39,4,15,Paper,2);
        Say(x+81,y+6,245,31,"Poop Patrol",24,Ink,bold);
        Say(x+81,y+37,275,24,"Save treasure and waste less litter.",16,Muted);
        float badge=x+r.width-60;
        Box(badge,y+19,41,35,Ink,10);
        Say(badge,y+18,41,35,"F10",16,Paper,bold,TextAnchor.MiddleCenter);
        if(Press(r))Switch("Cleanup");
    }
    void CleanStat(float x,float w,string title,string value,Color color){
        Box(x,23,w,61,Paper,13);
        Say(x+16,28,w-22,19,title,13,Muted,bold);
        Say(x+16,44,w-22,32,value,21,color,bold);
    }
    Vector2 ScreenUI(Vector3 p){
        var point=ScreenPoint(p);return new Vector2(point.x,Screen.height-point.y)/Scale;
    }
    void TargetTag(Vector3 pos,bool treasure){
        bool requested=CanSend && picked.treasure==treasure;
        if(sweep!=Sweep.Aim && !requested)return;
        var p=ScreenUI(pos);
        string label=treasure?"Treasure tray":"Trash";
        if(requested)label=sendWhenReady?"Queued":treasure?"Save here  ↓":"Drop here  ↓";
        float w=treasure || requested?144:90;
        float x=Mathf.Clamp(p.x-w/2,9,Width-w-9),y=p.y-17;
        if(y<97 || y>Height-131)return;
        var rect=new Rect(x,y,w,34);
        Color accent=treasure?Sea:Hex(0xBA4322);
        Box(x,y+2,w,34,new Color(0,.05f,.04f,.13f),17);
        Box(x,y,w,34,requested?(Hit(rect)?Ink:accent):Paper,17);
        Say(x,y-1,w,34,label,16,requested?Paper:accent,bold,TextAnchor.MiddleCenter);
        if(requested && Press(rect))RequestDump();
    }
    void CleanupUI(){
        if(Button(24,23,114,61,"‹   Scenes"))Switch("Lab");
        var selector=new Rect(148,23,172,61);
        Box(148,23,172,61,Hit(selector)?Sea:Ink,13);
        Say(164,28,136,20,"AI MODEL",13,Paper,bold);
        Say(164,46,146,31,cleanupLabels[cleanupModel]+"   ▾",18,Paper,bold);
        if(Press(selector)){
            cleanupList=!cleanupList;
            gameMaterialsOpen=false;
        }
        if(HasGameMaterials)GameMaterialButton(Width-178,94);
        float w=Mathf.Min(180,(Width-607)/4);
        CleanStat(330,w,"SCORE",points.ToString("N0"),Ink);
        CleanStat(340+w,w,"CLEANED",$"{cleaned} / 4",Ink);
        CleanStat(350+2*w,w,"TREASURES",$"{rescued} / {TotalItems-4}",Sea);
        CleanStat(360+3*w,w,"LITTER LOST",$"{lostGrams:F1} g",lostGrams>0?Hex(0xB74A27):Ink);
        if(Button(Width-230,23,104,61,paused?"Resume":"Pause",paused))paused=!paused;
        if(Button(Width-116,23,92,61,"Reset"))resetCleanup=true;
        if(failure!=null)return;
        if(paused){
            Box(Width*.5f-135,Height*.5f-45,270,90,Paper,16);
            Say(Width*.5f-135,Height*.5f-38,270,39,"Paused",25,Ink,bold,TextAnchor.MiddleCenter);
            Say(Width*.5f-135,Height*.5f+1,270,32,"P to resume",16,Muted,text,TextAnchor.MiddleCenter);
            return;
        }
        TargetTag(BinBase+Vector3.up*.203f,false);
        TargetTag(DishBase+new Vector3(0,.014f,-.093f),true);
        if(sweep==Sweep.Aim && hoverPiece>=0){
            var item=pieces[hoverPiece];
            Vector2 p=ScreenUI(item.Center);
            float dx=item.id==6?82:41;
            for(int i=-1;i<=1;i+=2)for(int j=-1;j<=1;j+=2){
                float bx=p.x+i*dx,by=p.y+j*25;
                Box(bx+(i<0?0:-10),by,13,3,Paper,1);
                Box(bx,by+(j<0?0:-10),3,13,Paper,1);
            }
            Box(p.x-76,p.y-68,152,33,Ink,16);
            Say(p.x-76,p.y-69,152,33,item.Label,16,Paper,bold,TextAnchor.MiddleCenter);
        }
        float y=Height-89;
        if(sweep==Sweep.Won){
            Box(Width/2-382,y-24,764,90,Ink,18);
            Say(Width/2-357,y-18,530,44,$"All clean!    {points:N0} points",26,Paper,bold);
            Say(Width/2-357,y+21,570,31,$"{rescued} treasures saved    ·    {lostGrams:F1} g lost    ·    {scene.Count:N0} grains kept",16,Paper);
            if(Button(Width/2+192,y-6,166,54,"Play again"))resetCleanup=true;
            return;
        }
        if(CanSend){
            float left=Width/2-527;
            Box(left,y,1054,66,Paper,16);
            Say(left+20,y+3,170,30,picked.Label,19,Ink,bold);
            bool ready=sweep==Sweep.Ready || sweep==Sweep.Sift;
            Say(left+20,y+32,227,24,ready?$"≈ {bed.BasketGrams:F1} g of litter":"Scooping…",16,Sea,mono);
            string textHint=noticeTime>0?notice:sendWhenReady?"Ready to unload":sweep==Sweep.Sift?"Shaking litter back into the box…":
                picked.treasure?"Sift, then click the treasure tray.":"Sift, then click the orange bin.";
            Say(left+205,y,421,66,textHint,17,Ink,bold,TextAnchor.MiddleCenter);
            if(Button(left+638,y+9,178,48,sifting?"Sift queued":sweep==Sweep.Sift?"Sifting…":"Sift   /   Space"))RequestSift();
            if(Button(left+825,y+9,219,48,sendWhenReady?"Queued":picked.treasure?"Save treasure  ↵":"Dump in bin  ↵",true))RequestDump();
        }else{
            float left=Width/2-485;
            Box(left,y,970,64,Paper,15);
            string tip=noticeTime>0?notice:sweep==Sweep.Aim?"Click a clump or treasure to scoop it.":"Unloading…";
            Box(left+15,y+12,39,39,Ink,20);
            Say(left+15,y+11,39,39,(cleaned+rescued+1).ToString(),18,Paper,bold,TextAnchor.MiddleCenter);
            Say(left+67,y,426,64,tip,18,Ink,bold);
            Box(left+487,y+14,1,36,Warm);
            Say(left+505,y,443,64,"Sift out litter for more points.   Right-drag to orbit.",17,Sea,bold,TextAnchor.MiddleCenter);
        }
    }
}
