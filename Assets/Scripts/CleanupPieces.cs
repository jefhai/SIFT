using UnityEngine;

// Low-count rigid items sit on an independently sampled support surface.
// They do not change the training inputs, weights, or grain contact shader.
internal sealed class CleanupPiece : System.IDisposable
{
    internal readonly int id;
    internal readonly GameObject body;
    internal readonly float half;
    internal readonly float yaw;
    internal bool saved;
    internal Vector3 Center=>body.transform.position;
    internal Quaternion Rotation=>body.transform.rotation;
    internal bool treasure=>id>=4;
    internal string Label=>id<4?"Cat poop":id==4?"Gold coin":id==5?"Fish":id==6?"Wristwatch":id==7?"Starfish":"Beach shovel";
    readonly Band[] bands;
    float vy;
    public float PinError=>bands==null?0:Mathf.Max(bands[0].PinError,bands[1].PinError);
    public float Flex=>bands==null?0:Mathf.Max(bands[0].Flex,bands[1].Flex);

    // Sink the middle of each clump below the surveyed surface and bury one end.
    static readonly float[] rolls={17,-14,19,-16};
    Quaternion RestRotation=>Quaternion.Euler(0,yaw,0)*Quaternion.AngleAxis(id<4?rolls[id]:0,Vector3.forward);
    float RestHeight(float surface)=>id<4?Mathf.Max(half,surface-.0022f):
        surface+half-Mathf.Min(.72f*half,.55f*surface);
    public CleanupPiece(int index,Vector2 xz,float angle){
        id=index;yaw=angle;
        half=id<4?.0085f:id==4?.0025f:id==5?.008f:id==6?.0046f:id==7?.0055f:.005f;
        body=CleanupItems.Make(index<7?index:index+3); // Mesh IDs 7–9 belong to the strap.
        body.transform.SetPositionAndRotation(new Vector3(xz.x,RestHeight(.05f),xz.y),RestRotation);
        if(index==6)bands=new[]{new Band(-1,body.transform),new Band(1,body.transform)};
    }
    public void Rest(CleanupBed bed,float dt){
        if(saved)return;
        var p=Center;
        float x=id==6?.015f:id==4?.011f:.018f;
        float west=bed.Surface(p.x-x,p.z),east=bed.Surface(p.x+x,p.z);
        float south=bed.Surface(p.x,p.z-.009f),north=bed.Surface(p.x,p.z+.009f);
        float middle=bed.Surface(p.x,p.z);
        // Combine contacts across the footprint so a hole under a single
        // corner cannot drag the whole object down. Follow genuine excavations.
        float baseY=Mathf.Max((west+east+south+north)*.25f,middle);
        float target=RestHeight(baseY);
        vy-=9.80665f*dt;
        p.y+=vy*dt;
        if(p.y<=target){p.y=target;vy=0;}
        var tilt=Quaternion.FromToRotation(Vector3.up,
            new Vector3(Mathf.Clamp((west-east)/(2*x),-.2f,.2f),1,Mathf.Clamp((south-north)/.018f,-.2f,.2f)));
        body.transform.SetPositionAndRotation(p,Quaternion.Slerp(Rotation,tilt*RestRotation,1-Mathf.Exp(-12*dt)));
    }
    public void Place(Vector3 center,Quaternion q){
        body.transform.SetPositionAndRotation(center,q);
    }
    // A world-space plane supports the strap on the scoop or the velvet dish.
    // On the bed each pin samples its own patch of litter.
    public void Articulate(float dt,CleanupBed bed,Vector3 planePoint,Vector3 normal){
        if(bands==null || dt<=0)return;
        foreach(var b in bands)b.Step(body.transform,dt,bed,planePoint,normal);
    }
    public void Dispose(){
        CleanupItems.Dispose(body);
        if(bands!=null)foreach(var b in bands)b.Dispose();
    }

    // Four 9 mm rigid links per side. Endpoints share exact hinge pins.
    // The first pin is the face lug. Each hinge rotates around the local
    // transverse axis, with bending limits and damping in the moving frame.
    sealed class Band {
        const int N=4;
        const float length=.009f, lug=.0185f;
        readonly GameObject[] links=new GameObject[N];
        readonly Vector3[] pins=new Vector3[N+1],last=new Vector3[N+1];
        readonly int side;
        Vector3 prevRoot;
        Quaternion prevRot;
        float previousStep;
        public float PinError {get;private set;}
        public float Flex {get;private set;}
        public Band(int sign,Transform face){
            side=sign;
            for(int i=0;i<N;i++)links[i]=CleanupItems.Make(i<N-1?7:side<0?8:9);
            prevRot=face.rotation;
            prevRoot=face.position+face.right*(side*lug);
            for(int j=0;j<=N;j++)last[j]=pins[j]=prevRoot+face.right*(side*j*length);
            Publish(face);
        }
        public void Step(Transform face,float dt,CleanupBed bed,Vector3 plane,Vector3 normal){
            var root=face.position+face.right*(side*lug);
            int steps=Mathf.Max(1,Mathf.CeilToInt(dt*240));
            float h=dt/steps;
            float weight=previousStep>0?Mathf.Clamp(h/previousStep,.25f,3f):1;
            previousStep=h;
            for(int s=1;s<=steps;s++){
                float f=(float)s/steps;
                var rotation=Quaternion.Slerp(prevRot,face.rotation,f);
                var axis=rotation*Vector3.right*side;
                var up=rotation*Vector3.up;
                var across=rotation*Vector3.forward;
                pins[0]=Vector3.Lerp(prevRoot,root,f);
                for(int j=1;j<=N;j++){
                    Vector3 p=pins[j];
                    var v=(p-last[j])*(s==1?weight:1)*Mathf.Exp(-12*h);
                    last[j]=p;
                    p+=Vector3.ClampMagnitude(v,h*2.4f)+Vector3.down*(9.80665f*h*h);
                    pins[j]=p-across*Vector3.Dot(p-pins[0],across);
                }
                for(int k=0;k<5;k++){
                    for(int j=N;j>=1;j--){
                        var delta=pins[j]-pins[j-1];
                        var error=delta-delta.normalized*length;
                        pins[j]-=j==1?error:error*.5f;
                        if(j>1)pins[j-1]+=error*.5f;
                    }
                    float bend=0;
                    for(int j=1;j<=N;j++){
                        var p=pins[j];
                        float gap=bed!=null?p.y-bed.Surface(p.x,p.z):Vector3.Dot(p-plane,normal);
                        if(gap<.0017f)p+=normal*(.0017f-gap);
                        var d=p-pins[j-1];
                        float raw=Mathf.Atan2(Vector3.Dot(d,up),Vector3.Dot(d,axis));
                        float angle=bend+Mathf.Clamp(Mathf.DeltaAngle(bend*Mathf.Rad2Deg,raw*Mathf.Rad2Deg)*Mathf.Deg2Rad,-.79f,.79f);
                        bend=Mathf.Clamp(angle,-1.55f,1.55f);
                        if(bed==null && Vector3.Dot(up,normal)>.99999f){
                            float room=Vector3.Dot(pins[j-1]-plane,normal)-.0034f;
                            float lower=Mathf.Asin(Mathf.Clamp(-room/length,-1,1));
                            bend=Mathf.Max(bend,Mathf.Max(lower,j<N?-.79f:-1.55f));
                        }
                        pins[j]=pins[j-1]+length*(Mathf.Cos(bend)*axis+Mathf.Sin(bend)*up);
                    }
                }
            }
            prevRoot=root;prevRot=face.rotation;
            Publish(face);
        }
        void Publish(Transform face){
            for(int i=0;i<N;i++){
                Vector3 along=pins[i+1]-pins[i];
                Vector3 z=face.forward*side;
                Quaternion q=Quaternion.LookRotation(z,Vector3.Cross(z,along.normalized));
                var t=links[i].transform;
                t.SetPositionAndRotation((pins[i]+pins[i+1])*.5f,q);
                PinError=Mathf.Max(PinError,Vector3.Distance(t.position-t.right*(length*.5f),pins[i]),
                    Vector3.Distance(t.position+t.right*(length*.5f),pins[i+1]));
                Flex=Mathf.Max(Flex,Mathf.Abs(Vector3.Dot(face.up,along.normalized)));
            }
        }
        public void Dispose(){foreach(var o in links)CleanupItems.Dispose(o);}
    }
}
