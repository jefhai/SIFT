using UnityEngine;

public partial class Studio {
    static readonly string[] cleanupModels={"Grain","EXAMM16","EXAMM17","EXAMM18","EXAMM19","EXAMM20"};
    static readonly string[] cleanupLabels={"GPU","EXAMM - 16","EXAMM - 17","EXAMM - 18","EXAMM - 19","EXAMM - 20"};
    static int cleanupModel;
    bool cleanupList,gameMaterialsOpen;
    string GameModel=>mode=="Cleanup"?cleanupModels[cleanupModel]:catModels[catModel].id;
    bool HasGameMaterials=>GameModel=="EXAMM16" || GameModel=="EXAMM17" || GameModel=="EXAMM18" || GameModel=="EXAMM19" || GameModel=="EXAMM20";
    void ApplyGameMaterials(){
        if(HasGameMaterials)scene?.SetGameMaterials(
            new Vector4(grainStatic,grainSliding,surfaceRatio,rollingResistance),augerMaterials,augerStiffness);
    }
    void GameMaterialButton(float x,float y){
        if(Button(x,y,154,44,"Materials",gameMaterialsOpen)){
            gameMaterialsOpen=!gameMaterialsOpen;
            catList=0;
            cleanupList=false;
            augerPanel=AugerPanel.Friction;
        }
    }
    void GameMaterialOverlay(){
        if(cleanupList){
            Box(148,90,252,73+48*cleanupModels.Length,Paper,14);
            Say(164,97,210,28,"AI Model",18,Ink,bold);
            Say(164,125,230,23,"Changing resets the tray",15,Muted);
            for(int i=0;i<cleanupModels.Length;i++){
                if(!Button(160,154+48*i,228,43,cleanupLabels[i],cleanupModel==i))continue;
                cleanupList=false;
                if(cleanupModel!=i){cleanupModel=i;resetCleanup=true;}
            }
            return;
        }
        if(!gameMaterialsOpen || !HasGameMaterials || catList!=0)return;
        bool multi=GameModel=="EXAMM17" || GameModel=="EXAMM18" || GameModel=="EXAMM19" || GameModel=="EXAMM20";
        float x=Width-451,y=Mathf.Min(147,Height-(multi?502:410));
        Box(x,y,422,multi?490:396,Paper,16);
        Say(x+20,y+11,180,38,"Materials",21,Ink,bold);
        if(Button(x+185,y+10,108,38,"Defaults",true)){
            if(multi){
                augerMaterials[0]=new Vector4(.56f,.448f,.04f,.20f);
                augerMaterials[1]=new Vector4(.38f,.30f,.015f,.30f);
                augerMaterials[3]=new Vector4(.32f,.24f,.01f,.4f);
                augerStiffness[0]=augerStiffness[1]=36;
                augerStiffness[3]=70;
            }else{
                grainStatic=DefaultStatic;grainSliding=DefaultSliding;
                surfaceRatio=DefaultSurface;rollingResistance=DefaultRolling;
            }
        }
        if(Button(x+302,y+10,100,38,"Done",true))gameMaterialsOpen=false;
        if(multi)AugerMaterialSettings(x+20,y+57,true);
        else AugerFriction(x+20,y+57);
        if(Event.current.type!=EventType.Repaint)ApplyGameMaterials();
    }
}
