using UnityEngine;

public partial class Studio
{
    float FunHeight=>TwoColumns?198:280;
    Texture2D coatIcons;
    void Face(float x,float y,float size,int coat){
        if(!coatIcons)coatIcons=Resources.Load<Texture2D>("CoatIcons");
        if(coatIcons)GUI.DrawTextureWithTexCoords(new Rect(x,y,size,size),coatIcons,
            new Rect((coat+.015f)/5f,0,.97f/5f,1));
    }
    void FunSection(float x,float y){
        Say(x+2,y-4,98,32,"FUN",20,Sea,bold);
        y+=32;
        var r=new Rect(x,y,CardWidth,74);
        Box(x,y+3,r.width,r.height,new Color(0,.06f,.06f,.065f),15);
        Box(x,y,r.width,r.height,Hit(r)?Hex(0xFAD8AA):Hex(0xFFE7C7),15);
        int faces=1;
        for(int i=0;i<faces;i++)Face(x+15+i*48,y+10+(i%2)*4,52,i);
        float left=x+29+faces*48;
        Say(left,y+6,220,31,"Cat Drop",24,Ink,bold);
        Say(left,y+37,306,24,"Five cats and festive drops.",16,Muted);
        float badge=x+r.width-55;
        Box(badge,y+19,35,35,Ink,10);
        Say(badge,y+18,35,35,"F9",17,Paper,bold,TextAnchor.MiddleCenter);
        if(Press(r))Switch("CatDrop");
        CleanupCard(TwoColumns?x+ColumnPitch:x,TwoColumns?y:y+82);
        AugerCard(x,TwoColumns?y+82:y+164);
    }
    void CatSelect(int list,Rect button,string title,string value){
        bool open=catList==list;
        Box(button.x,button.y,button.width,button.height,open?Ink:Hit(button)?Warm:Paper,12);
        float x=button.x+16;
        if(list==2){
            Face(x-1,button.y+10,38,nextCoat);
            x+=48;
        }
        Say(x,button.y+5,180,19,title,13,open?Hex(0xB4DAD5):Sea,bold);
        Say(x,button.y+20,208,30,value,18,open?Paper:Ink,bold);
        float cx=button.xMax-24;
        for(int i=-5;i<=5;i++)
            Box(cx+i*1.3f,button.y+27+(open?1:-1)*(Mathf.Abs(i)-2),2.6f,3,open?Paper:Sea,1);
        if(Press(button))catList=open?0:list;
    }
    void CatOptions(Rect button,bool solver){
        const float row=44;
        int rows=solver?(catModels.Length+1)/2:GrainCat.Coats.Length;
        int cols=solver?2:1;
        float x=button.x,y=button.yMax+8;
        float w=solver?246:button.width-20;
        var area=new Rect(x,y,20+w*cols,rows*row+56);
        Box(x,y+5,area.width,area.height,new Color(0,.06f,.06f,.1f),14);
        Box(x,y,area.width,area.height,Paper,14);
        for(int i=0;i<(solver?catModels.Length:GrainCat.Coats.Length);i++){
            var r=new Rect(x+10+i/rows*w,y+10+i%rows*row,w,row);
            bool active=i==(solver?catModel:nextCoat);
            if(active || Hit(r))Box(r.x,r.y,r.width,r.height,active?Hex(0xD8ECE2):Warm,9);
            if(!solver)Face(r.x+9,r.y+5,34,i);
            string title=solver?catModels[i].label:GrainCat.Coats[i];
            Say(r.x+(solver?14:53),r.y,194,row,title,17,active?Sea:Ink,active?bold:text);
            if(active)Box(r.xMax-22,r.y+18,8,8,Sea,4);
            if(Press(r)){
                if(solver && i!=catModel)changeCatModel=i;
                if(!solver)nextCoat=i;
                catList=0;
            }
        }
        Say(x+19,area.yMax-39,area.width-38,33,
            solver?"Changing the model empties the tray.":"Coats cycle after each pull.",15,Muted);
        if(!Hit(area) && Event.current.type==EventType.MouseDown)catList=0;
    }
    void CatUI(){
        if(Button(25,24,116,56,"‹   Scenes"))Switch("Lab");
        Box(151,24,152,56,Ink,12);
        for(int i=0;i<3;i++)Box(168+i*7,44+Mathf.Abs(i-1)*5,5,5,Orange,3);
        Box(175,56,5,5,Orange,3);
        Say(198,23,102,56,"Cat Drop",20,Paper,bold);
        var modelButton=new Rect(313,24,276,56);
        var coatButton=new Rect(599,24,258,56);
        CatSelect(1,modelButton,"AI MODEL",catModels[catModel].label);
        CatSelect(2,coatButton,"NEXT CAT",GrainCat.Coats[nextCoat]);
        float right=Width-25;
        if(Button(right-258,24,112,56,paused?"Resume":"Pause",paused))paused=!paused;
        if(Button(right-136,24,136,56,"Empty tray"))changeCatModel=catModel;

        float bottom=Height-82;
        Box(25,bottom,375,56,Paper,12);
        string drops=droppedCats==1?"1 drop":$"{droppedCats:N0} drops";
        Say(43,bottom,114,56,drops,19,Ink,bold);
        Box(154,bottom+15,1,26,Warm);
        Say(174,bottom,222,56,$"{(scene?.Count??0):N0} grains in tray",16,Sea,mono);
        string hint=paused?"Paused    ·    P to resume":
            pulls.Count>0?$"{pulls.Count} waiting    ·    {BatchSize:N0} grains per drop":
            presenting>=0?$"{FigureName}    ·    {BatchSize:N0} grains":
            droppedCats>=CatSlots?"Next drop replaces the oldest batch":
            "Left-click or pull a handle down";
        Say(417,bottom,Width-825,56,hint,17,Ink,bold,TextAnchor.MiddleCenter);
        Say(right-397,bottom,397,56,"Right-drag to orbit    ·    Scroll to zoom    ·    Home",16,Muted,bold,TextAnchor.MiddleRight);
        if(!paused && failure==null && catList==0){
            CordLabel(cord,"CATS   ↓",Hex(0xBC3E1A));
            CordLabel(festiveCord,"FESTIVE   ↓",Hex(0x0E7050));
        }
        if(HasGameMaterials)GameMaterialButton(Width-178,94);
        if(catList!=0)CatOptions(catList==1?modelButton:coatButton,catList==1);
    }
    void CordLabel(PullCord handle,string action,Color tint){
        var p=handle.HandlePixel/Scale;
        float y=Height-p.y+Screen.height*.076f/Scale;
        Box(p.x-54,y,108,32,handle.Hovered?Ink:tint,16);
        Say(p.x-54,y-1,108,32,action,15,Paper,bold,TextAnchor.MiddleCenter);
    }
}
