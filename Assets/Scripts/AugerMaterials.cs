using UnityEngine;

public partial class Studio {
    int augerVersion=17;
    bool augerFast;
    string AugerModelLabel=>$"EXAMM - {augerVersion}";
    bool augerMulti=>augerVersion>=17;
    bool augerMat=true;
    int augerContact;
    static readonly string[] augerContacts={
        "Grain to grain","Basin","Pipe","Blade + shaft","Floor","Rubber mat"
    };
    // Order follows contact IDs in the Auger solver. Changes take effect on the next tick.
    // Each vector holds static and sliding friction, rolling resistance and restitution.
    readonly Vector4[] augerMaterials={
        new Vector4(.56f,.448f,.04f,.20f),
        new Vector4(.38f,.30f,.015f,.30f),
        new Vector4(.25f,.18f,.01f,.35f),
        new Vector4(.32f,.24f,.01f,.40f),
        new Vector4(.42f,.32f,.025f,.45f),
        new Vector4(.85f,.70f,.08f,.05f)
    };
    readonly float[] augerStiffness={36,36,48,70,52,14};

    void AugerMaterialSettings(float x,float y,bool game=false){
        string ContactName(int i)=>game?(i==1?"Litter box":i==3?"Scoop":augerContacts[i]):augerContacts[i];
        bool picking=augerPanel==AugerPanel.Contact;
        Say(x,y,100,42,"Contact",17,Muted,bold);
        if(Button(x+94,y,288,42,ContactName(augerContact)+"   ▾",true))
            augerPanel=picking?AugerPanel.Friction:AugerPanel.Contact;
        if(augerPanel==AugerPanel.Contact){
            for(int i=0;i<augerContacts.Length;i++){
                if(game && i!=0 && i!=1 && (i!=3 || mode!="Cleanup"))continue;
                int row=game && i==3?2:i;
                if(!Button(x+94,y+48+row*45,288,42,ContactName(i),i==augerContact))continue;
                augerContact=i;
                augerPanel=AugerPanel.Friction;
            }
            return;
        }
        var m=augerMaterials[augerContact];
        m.x=FrictionSlider(x,y+57,"Static friction",m.x,.1f,1.2f,.01f);
        m.y=FrictionSlider(x,y+131,"Sliding friction",m.y,.05f,m.x,.001f);
        m.z=FrictionSlider(x,y+205,"Rolling resistance",m.z,0,.15f,.001f);
        m.w=FrictionSlider(x,y+279,"Restitution",m.w,0,1,.01f);
        augerMaterials[augerContact]=m;
        augerStiffness[augerContact]=FrictionSlider(x,y+353,"Stiffness",augerStiffness[augerContact],10,80,1," N/m");
    }
}
