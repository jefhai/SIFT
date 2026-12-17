using UnityEngine;

public partial class Studio {
    static readonly int[] augerCounts={25000,60000,120000,180000,300000};
    static readonly string[] augerSizes={"1.6","2.0","2.4","2.8","3.2"};
    enum AugerPanel { None, Count, Friction, Mix, Model, Contact }
    AugerPanel augerPanel;
    readonly float[] augerDraft=new float[5];

    void AugerUI(){
        const float x=24,top=24;
        float dock=Height-76;
        if(Button(x,top,105,48,"‹   Scenes"))Switch("Lab");
        if(Button(x+113,top,193,48,$"{augerCount:N0} grains   ▾",augerPanel==AugerPanel.Count))
            augerPanel=augerPanel==AugerPanel.Count?AugerPanel.None:AugerPanel.Count;
        if(Button(x+314,top,94,48,paused?"Resume":"Pause",paused))paused=!paused;
        if(Button(x+416,top,87,48,"Refill")){
            augerPanel=AugerPanel.None;
            RequestAugerReset();
        }
        if(Button(x+511,top,157,48,$"{AugerModelLabel}   ▾",augerPanel==AugerPanel.Model))
            augerPanel=augerPanel==AugerPanel.Model?AugerPanel.None:AugerPanel.Model;
        if(augerMulti && Button(x+676,top,160,48,augerMat?"Rubber mat   On":"Rubber mat   Off",augerMat)){
            augerPanel=AugerPanel.None;
            augerMat=!augerMat;
            RequestAugerReset();
        }

        Box(x,dock,286,52,Paper,13);
        var track=new Rect(x+102,dock+7,164,38);
        augerRpm=AugerDrag(track,augerRpm,240,false);
        Say(x+12,dock,84,52,$"{augerRpm:F0} RPM",18,Ink,mono,TextAnchor.MiddleCenter);
        float fill=track.width*augerRpm/240;
        Box(track.x,dock+23,track.width,6,Warm,3);
        if(fill>6)Box(track.x,dock+23,fill,6,Sea,3);
        Box(track.x+fill-10,dock+16,20,20,Orange,10);
        bool editing=augerPanel==AugerPanel.Friction || augerPanel==AugerPanel.Contact;
        if(Button(x+294,dock,102,52,augerMulti?"Materials":"Friction",editing))
            augerPanel=editing?AugerPanel.None:AugerPanel.Friction;
        if(Button(x+404,dock,118,52,"Grain mix",augerPanel==AugerPanel.Mix)){
            augerPanel=augerPanel==AugerPanel.Mix?AugerPanel.None:AugerPanel.Mix;
            if(augerPanel==AugerPanel.Mix)augerWeights.CopyTo(augerDraft,0);
        }

        if(augerPanel==AugerPanel.None)return;
        Rect bounds;
        if(augerPanel==AugerPanel.Model){
            bounds=new Rect(x+511,top+56,157,226);
            Box(bounds.x,bounds.y,bounds.width,bounds.height,Paper,14);
            for(int i=0;i<5;i++){
                int selected=20-i;
                bool fast=selected==20;
                if(!Button(bounds.x+6,bounds.y+6+43*i,145,41,$"EXAMM - {selected}",selected==augerVersion && fast==augerFast))continue;
                augerPanel=AugerPanel.None;
                if(augerVersion!=selected || fast!=augerFast){augerVersion=selected;augerFast=fast;RequestAugerReset();}
            }
        }else if(augerPanel==AugerPanel.Count){
            bounds=new Rect(x+113,top+56,193,226);
            Box(bounds.x,bounds.y,bounds.width,bounds.height,Paper,14);
            for(int i=0;i<augerCounts.Length;i++){
                int n=augerCounts[i];
                if(!Button(bounds.x+6,bounds.y+6+43*i,181,41,$"{n:N0}",n==augerCount))continue;
                augerPanel=AugerPanel.None;
                if(augerCount!=n){augerCount=n;RequestAugerReset();}
            }
        }else{
            bool mix=augerPanel==AugerPanel.Mix;
            float h=mix?320:augerMulti?501:394;
            bounds=new Rect(x,dock-h-10,422,h);
            Box(x,bounds.y,422,h,Paper,18);
            Say(x+20,bounds.y+11,166,38,mix?"Grain mix":augerMulti?"Materials":"Friction",23,Ink,bold);
            Say(x+156,bounds.y+13,196,36,mix?"Diameter in mm":$"{AugerModelLabel}   ·   Live",16,Muted);
            if(Button(x+367,bounds.y+9,42,40,"×")){augerPanel=AugerPanel.None;return;}
            if(mix)AugerMix(x+20,bounds.y+57);
            else if(augerMulti)AugerMaterialSettings(x+20,bounds.y+57);
            else AugerFriction(x+20,bounds.y+57);
        }
        if(Event.current.type==EventType.MouseDown && !Hit(bounds))augerPanel=AugerPanel.None;
    }

    // Capture the slider so users can drag past either end or release outside its panel.
    float AugerDrag(Rect track,float value,float maximum,bool vertical){
        var e=Event.current;
        var hit=vertical?track:new Rect(track.x-10,track.y,track.width+20,track.height);
        int id=GUIUtility.GetControlID(FocusType.Passive,hit);
        if(e.type==EventType.MouseDown && e.button==0 && Hit(hit))GUIUtility.hotControl=id;
        if(GUIUtility.hotControl!=id)return value;
        if(e.type==EventType.MouseDown || e.type==EventType.MouseDrag){
            float t=vertical?(track.yMax-e.mousePosition.y)/track.height:(e.mousePosition.x-track.x)/track.width;
            value=Mathf.Round(Mathf.Clamp01(t)*maximum);
            e.Use();
        }else if(e.rawType==EventType.MouseUp){GUIUtility.hotControl=0;e.Use();}
        return value;
    }

    void AugerFriction(float x,float y){
        grainStatic=FrictionSlider(x,y,"Static friction",grainStatic,.25f,.95f,.01f);
        grainSliding=FrictionSlider(x,y+74,"Sliding friction",grainSliding,.35f*grainStatic,grainStatic,.001f);
        surfaceRatio=FrictionSlider(x,y+148,"Surface multiplier",surfaceRatio,.35f,1.35f,.01f,"×");
        rollingResistance=FrictionSlider(x,y+222,"Rolling resistance",rollingResistance,0,.12f,.001f);
        Say(x,y+296,382,26,"Sliding friction stays within 35–100% of static.",16,Muted);
    }

    void AugerMix(float x,float y){
        int sum=0;
        for(int i=0;i<augerDraft.Length;i++){
            var track=new Rect(x+78*i+5,y+31,60,135);
            augerDraft[i]=AugerDrag(track,augerDraft[i],100,true);
            sum+=(int)augerDraft[i];
        }
        // Round cumulative boundaries as in the web client. Individual bin
        // counts always add up to the requested fill, even for uneven splits.
        int subtotal=0,previous=0;
        for(int i=0;i<augerDraft.Length;i++){
            subtotal+=(int)augerDraft[i];
            int end=sum==0?0:(augerCount*subtotal+sum/2)/sum;
            float left=x+78*i;
            Say(left,y,70,26,$"{end-previous:N0}",16,Ink,mono,TextAnchor.MiddleCenter);
            previous=end;
            Box(left+5,y+31,60,135,Warm,9);
            float height=1.35f*augerDraft[i];
            if(height>0)Box(left+5,y+166-height,60,height,Sea,Mathf.Min(9,(int)height/2));
            Box(left+22,y+164-height,26,4,Orange,2);
            Say(left,y+172,70,24,augerSizes[i],16,Muted,mono,TextAnchor.MiddleCenter);
        }
        Say(x,y+205,220,41,sum>0?"Drag to set relative amounts.":"Raise at least one bar.",16,sum>0?Muted:Ink);
        if(sum==0){
            Box(x+230,y+205,152,41,Warm,12);
            Say(x+230,y+205,152,41,"Apply & refill",17,Muted,bold,TextAnchor.MiddleCenter);
        }else if(Button(x+230,y+205,152,41,"Apply & refill",true)){
            augerDraft.CopyTo(augerWeights,0);
            augerPanel=AugerPanel.None;
            RequestAugerReset();
        }
    }
}
