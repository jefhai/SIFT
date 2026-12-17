using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

// One mesh per item. All modelling coordinates are millimetres with Y up.
// Each mesh owns its materials so disposal follows the same path as the scoop.
internal static class CleanupItems
{
    const float Pi = Mathf.PI, Tau = 2f*Pi;
    static readonly Vector3 X = Vector3.right, Y = Vector3.up, Z = Vector3.forward;
    static Vector3 V(float x,float y,float z) => new Vector3(x,y,z);
    static float Cos(float a) => Mathf.Cos(a);
    static float Sin(float a) => Mathf.Sin(a);
    static Vector3 Axis(float a) => X*Cos(a)+Z*Sin(a);

    sealed class Model
    {
        readonly List<Vector3> verts = new List<Vector3>();
        readonly List<List<int>> faces = new List<List<int>>();
        readonly List<Material> finishes = new List<Material>();

        public int Paint(string name, int rgb, float polish)
        {
            var m = new Material(Resources.Load<Shader>("Polymer")) { name=name };
            m.color = new Color32((byte)(rgb>>16), (byte)(rgb>>8), (byte)rgb, 255);
            m.SetFloat("_Glossiness",polish);
            finishes.Add(m);
            faces.Add(new List<int>());
            return faces.Count-1;
        }

        void Triangle(int mat,int a,int b,int c)
        {
            if (a==b || b==c || c==a) return;
            var indices=faces[mat];
            indices.Add(a); indices.Add(b); indices.Add(c);
        }

        // Join a series of cross-sections, merging the poles of closed solids.
        // Each section runs counterclockwise around the direction of travel.
        public void Loft(int mat,int slices,int rows,Func<int,int,Vector3> point,bool closed=false)
        {
            var first=new int[slices];
            var prev=new int[slices];
            var next=new int[slices];
            for (int j=0; j<rows+(closed?1:0); j++)
            {
                if (j==rows) next=first;
                else
                {
                    bool pole=(point(j,0)-point(j,slices/2)).sqrMagnitude<1e-8f;
                    for (int i=0; i<slices; i++)
                    {
                        if (pole && i>0) next[i]=next[0];
                        else { next[i]=verts.Count; verts.Add(point(j,i)); }
                    }
                    if (j==0) Array.Copy(next,first,slices);
                }
                if (j>0)
                    for (int i=0; i<slices; i++)
                    {
                        int k=(i+1)%slices;
                        Triangle(mat,prev[i],prev[k],next[i]);
                        Triangle(mat,prev[k],next[k],next[i]);
                    }
                var tmp=prev; prev=next; next=tmp;
            }
        }

        // Diameters are set by a profile of (radius, height) points.
        public void Turn(int mat,Vector3 c,Vector3 axis,int slices,params (float r,float h)[] path)
        {
            Vector3 u=Math.Abs(axis.x)<.9f ? Vector3.Cross(axis,X).normalized : Vector3.Cross(axis,Y).normalized;
            Vector3 v=Vector3.Cross(axis,u);
            Loft(mat,slices,path.Length,(j,i)=>{
                float a=Tau*i/slices;
                return c+axis*path[j].h+path[j].r*(u*Cos(a)+v*Sin(a));
            },path[0].r>0 && path[path.Length-1].r>0);
        }

        public void Oval(int mat,Vector3 c,float rx,float ry,float rz,float angle=0,int n=16)
        {
            Vector3 u=Axis(angle)*rx, v=V(-Sin(angle),0,Cos(angle))*rz;
            Loft(mat,n,n/2+1,(j,i)=>{
                float a=Tau*i/n, b=Tau*j/n-Pi*.5f;
                return c+u*Sin(b)+Cos(b)*(Y*(ry*Cos(a))+v*Sin(a));
            });
        }

        // A softly bevelled rectangular part. A positive bore connects the
        // upper and lower annuli with a real through-hole in the leather.
        public void Block(int mat,Vector3 c,float length,float height,float width,float round,
                          float angle=0,float bore=0)
        {
            Vector3 u=Axis(angle), v=Vector3.Cross(Y,u);
            float h=height*.5f, r=Math.Min(round,.49f*Math.Min(length,width)), e=Math.Min(h*.7f,r*.75f);
            int n=bore>0?10:4;
            Loft(mat,n*4,8,(j,i)=>{
                int q=i/n;
                float a=Pi*.5f*(q+(i%n)/(float)(n-1));
                float b=(j<=1 || j>=6)?r-e:r;
                float y=(j<4?-1f:1f)*((j==3 || j==4)?h-e:h);
                if (j==2 || j==5) { b=r-.28f*e; y*=1f-.28f*e/h; }
                float x=((q==0 || q==3)?1:-1)*(length*.5f-r)+b*Cos(a);
                float z=(q<2?1:-1)*(width*.5f-r)+b*Sin(a);
                if (j==0 || j==7)
                {
                    if (bore<=0) return c+y*Y;
                    float phi=Tau*(i+.5f)/(4*n);
                    return c+y*Y+bore*(Cos(phi)*u+Sin(phi)*v);
                }
                return c+u*x+Y*y+v*z;
            },bore>0);
        }

        public void Rod(int mat,Vector3 a,Vector3 b,float r,int n=10)
        {
            Vector3 d=b-a;
            float l=d.magnitude;
            Turn(mat,a,d/l,n,(0,0),(.82f*r,0),(r,.12f*l),(r,.88f*l),(.82f*r,l),(0,l));
        }

        public GameObject Bake(string name,Vector3 size)
        {
            var min=verts[0]; var max=min;
            foreach (var p in verts) { min=Vector3.Min(min,p); max=Vector3.Max(max,p); }
            // The watch uses the dial axis as its pivot. Its crown projects
            // beyond the case, but the lugs must align with centred straps.
            var mid=size.x>0 ? (max+min)*.5f : Vector3.zero;
            var extent=max-min;
            for (int i=0;i<verts.Count;i++)
            {
                var p=verts[i]-mid;
                if (size.x>0) p=V(p.x*size.x/extent.x,p.y*size.y/extent.y,p.z*size.z/extent.z);
                verts[i]=p*.001f;
            }
            var mesh=new Mesh { name=name };
            if (verts.Count>65535) mesh.indexFormat=IndexFormat.UInt32;
            mesh.SetVertices(verts);
            mesh.subMeshCount=faces.Count;
            for (int i=0;i<faces.Count;i++) mesh.SetTriangles(faces[i],i,false);
            mesh.RecalculateNormals();
            mesh.RecalculateBounds();
            mesh.UploadMeshData(true);
            var root=new GameObject(name);
            root.AddComponent<MeshFilter>().sharedMesh=mesh;
            var renderer=root.AddComponent<MeshRenderer>();
            renderer.sharedMaterials=finishes.ToArray();
            renderer.shadowCastingMode=ShadowCastingMode.On;
            renderer.receiveShadows=true;
            return root;
        }
    }

    static void Dropping(Model m,int kind)
    {
        int[] browns={0x70402a,0x583327,0x8a5030,0x653629};
        int clay=m.Paint("Organic brown",browns[kind],.08f);
        int speck=m.Paint("Oat flecks",0xc59466,.04f);
        int sand=m.Paint("Clinging litter",0xe2ccab,.05f);
        int n=36, rows=74;
        Vector3 Surface(float t,float a)
        {
            float phase=kind*1.9f, s=Tau*t;
            float z=kind==0 ? 5f*Sin(.62f*s) :
                    kind==1 ? 3.5f*Sin(s-.6f) :
                    kind==2 ? 4.3f*Cos(.76f*s)-1.2f*Sin(1.5f*s) :
                              3.9f*Cos(.96f*s+.45f);
            float y=1.2f*Sin(s+phase)+3.5f*t*t*t*t;
            float taper=Mathf.Pow(Math.Max(0f,Sin(Pi*t)),.42f)*(1.13f-.26f*t);
            float crease=.5f+.5f*Cos((kind%2==0?3.6f:2.8f)*s+phase+.32f*Sin(2*a+s));
            float ridges=1f-.21f*crease*crease*crease;
            float rough=1f+.043f*Cos(4*a+s)+.035f*Sin(3*a-3*s)+.012f*Sin(7*a+9*s);
            float r=taper*ridges*rough;
            return V(43f*(t-.5f),y+8.3f*r*Cos(a),z+9f*r*Sin(a));
        }
        m.Loft(clay,n,rows+1,(j,i)=>Surface(j/(float)rows,Tau*i/n));
        var rng=new System.Random(9189+kind);
        for (int i=0;i<33;i++)
        {
            float t=.08f+.84f*(float)rng.NextDouble(), a=Tau*(float)rng.NextDouble();
            float r=.21f+.47f*(float)rng.NextDouble();
            m.Oval(i%4==0?sand:speck,Surface(t,a),r,r*.72f,r*.89f,a,8);
        }
    }

    static void Coin(Model m)
    {
        int gold=m.Paint("Minted gold",0xf6ad24,.9f);
        int bright=m.Paint("Buffed edges",0xffdd65,1);
        int shadow=m.Paint("Incised bronze",0x9e5311,.58f);
        int field=m.Paint("Satin gold",0xd48411,.44f);
        m.Turn(gold,Vector3.zero,Y,96,(0,-1.87f),(14.6f,-1.87f),(15.25f,-1.5f),
            (15.25f,1.5f),(14.6f,1.87f),(0,1.87f));
        for (int i=0;i<64;i++)
        {
            float a=Tau*i/64;
            m.Block(i%2==0?bright:gold,Axis(a)*15.24f,.54f,2.73f,.72f,.2f,a);
        }
        foreach (float side in new[]{1f,-1f})
        {
            Vector3 n=Y*side;
            m.Turn(bright,Vector3.zero,n,96,(12.8f,1.78f),(15f,1.78f),(14.85f,2.16f),
                (14.48f,2.38f),(13.32f,2.38f),(12.8f,2.05f));
            m.Turn(field,Vector3.zero,n,80,(0,1.85f),(12.9f,1.85f),(12.9f,1.95f),(0,1.95f));
            for(int i=0;i<32;i++)
                m.Oval(bright,Axis(Tau*i/32)*11.74f+n*1.97f,.48f,.23f,.48f,0,8);
            // Embossed, mirrored paw with a dark die-cut reveal.
            void Pad(float x,float z,float w,float d,float a)
            {
                var p=V(x,0,z*side);
                m.Oval(shadow,p+n*1.96f,w+.52f,.25f,d+.52f,a*side,20);
                m.Oval(bright,p+n*2.15f,w,.36f,d,a*side,20);
            }
            Pad(0,-2.8f,5.9f,4.4f,0);
            for (int k=-1;k<=1;k+=2)
            {
                Pad(6.77f*k,2.52f,1.84f,2.7f,-.45f*k);
                Pad(2.55f*k,5.89f,1.98f,2.94f,-.16f*k);
            }
        }
    }

    static void Fish(Model m)
    {
        int orange=m.Paint("Tangerine enamel",0xff7132,.58f);
        int fin=m.Paint("Coral fins",0xe73b3b,.58f);
        int gold=m.Paint("Gilded scales",0xffbf48,.98f);
        int cream=m.Paint("Ivory belly",0xffefbc,.39f);
        int ink=m.Paint("Licorice",0x201d36,.36f);
        int pearl=m.Paint("Pearl white",0xfffbed,.8f);
        m.Oval(orange,V(-5,0,0),20,7.5f,11.5f,0,52);
        m.Oval(cream,V(-6,0,-5.4f),16.4f,5.85f,6.6f,0,36);
        m.Oval(fin,V(-1,0,10),9.3f,2.7f,3.6f,.12f,24);
        for (int k=-1;k<=1;k+=2)
        {
            m.Oval(fin,V(19,0,k*4.5f),10.5f,3.1f,4.2f,k*.60f,26);
            m.Oval(orange,V(17.8f,0,k*3.6f),8.2f,3.35f,2.8f,k*.6f,22);
        }
        foreach (float s in new[]{-1f,1f})
        {
            // A toy can turn over in the litter. Give both sides the same face.
            float Depth(float x,float z)
            {
                float q=(x+5f)/20f;
                return s*7.5f*Mathf.Sqrt(Math.Max(0f,1f-q*q-z*z/(11.5f*11.5f)));
            }
            Vector3 Skin(float x,float z) => V(x,Depth(x,z),z);
            m.Oval(pearl,V(-15.8f,5.6f*s,2.2f),4.22f,2.5f,4.22f,0,28);
            m.Oval(ink,V(-16.7f,7.38f*s,2.34f),2.85f,1.21f,2.94f,0,24);
            m.Oval(pearl,V(-17.72f,8.46f*s,3.7f),.93f,.32f,.93f,0,12);
            m.Oval(fin,V(-14.3f,5.94f*s,-3.08f),2.1f,.72f,1.16f,.14f);
            Vector3 Lip(float t)=>Skin(-22f+4f*t,-2.5f-1.1f*Sin(Pi*t))+Y*(.32f*s);
            for (int i=0;i<8;i++) m.Rod(ink,Lip(i/8f),Lip((i+1)/8f),.42f);
            // Three staggered rows of bright scallops follow the convex flank.
            for(int j=-1;j<=1;j++)
            for(int i=0;i<4;i++)
            {
                float x=-5.1f+4.1f*i+(j==0?1.78f:0), z=4.1f*j+1.4f;
                Vector3 Scale(float a) => Skin(x+1.32f*Cos(a),z+1.8f*Sin(a));
                for(int h=-2;h<2;h++)
                    m.Rod(gold,Scale(h*.65f),Scale((h+1)*.65f),.49f,8);
            }
            m.Oval(fin,V(-5,6.86f*s,-3.34f),5.75f,1.85f,2.92f,-.43f,22);
            m.Oval(orange,V(-5.7f,8.17f*s,-3.1f),3.9f,.64f,1.64f,-.43f,18);
        }
    }

    static void Watch(Model m)
    {
        int steel=m.Paint("Brushed steel",0xa9b9c9,.87f);
        int chrome=m.Paint("Polished bevel",0xeaf4fa,1);
        int edge=m.Paint("Gunmetal",0x374760,.74f);
        int dial=m.Paint("Midnight blue",0x0c2844,.12f);
        int lume=m.Paint("Luminous inserts",0xa8f9df,.21f);
        int seconds=m.Paint("Vermilion",0xff4d32,.54f);
        m.Turn(steel,Vector3.zero,Y,96,(0,-4.45f),(13,-4.45f),(14,-4.1f),(14,-3.4f),
            (15.7f,-3.4f),(16.48f,-2.62f),(16.48f,2.28f),(16,3.25f),(0,3.25f));
        m.Turn(edge,Vector3.zero,Y,96,(15.9f,1.6f),(16.53f,1.6f),(16.53f,2.2f),(15.9f,2.2f));
        m.Turn(chrome,Vector3.zero,Y,96,(13.61f,3.19f),(15.98f,3.19f),(15.5f,4f),
            (14.43f,4.52f),(13.96f,4.52f),(13.61f,4.04f));
        m.Turn(dial,Vector3.zero,Y,96,(0,3.2f),(13.69f,3.2f),(13.69f,3.48f),(0,3.48f));
        m.Turn(edge,Vector3.zero,Y,64,(0,-4.55f),(11,-4.55f),(11.8f,-4.4f),(0,-4.4f));
        foreach(float s in new[]{-1f,1f})
        {
            foreach(float k in new[]{-1f,1f})
                m.Block(steel,V(15.66f*s,-.46f,9.46f*k),8.4f,5.07f,3.2f,.84f,-.08f*s*k);
            m.Rod(edge,V(18.55f*s,-.49f,-8.45f),V(18.55f*s,-.49f,8.45f),.79f,16);
        }
        m.Turn(steel,Vector3.zero,-Z,32,(0,15),(1.84f,15),(1.84f,16.8f),(2.6f,16.8f),
            (2.6f,18.78f),(2.15f,19.2f),(0,19.2f));
        for(int i=0;i<20;i++)
        {
            float a=Tau*i/20;
            Vector3 p=V(2.58f*Cos(a),2.58f*Sin(a),-16.94f);
            m.Rod(chrome,p,p-1.71f*Z,.2f,8);
        }
        // Twelve points along the lugs (+X). The crown sits at three (-Z).
        for (int i=0;i<60;i++)
        {
            float a=-Tau*i/60;
            if (i%5!=0)
                m.Block(steel,Axis(a)*12.72f+3.52f*Y,.82f,.12f,.29f,.07f,a);
            else
            {
                var p=Axis(a)*11.47f+3.56f*Y;
                float width=i==0?2.14f:1.25f;
                m.Block(chrome,p,3.02f,.2f,width,.2f,a);
                m.Block(lume,p+.116f*Y,2.48f,.094f,width-.43f,.09f,a);
            }
        }
        // At ten past ten the two hands frame the upper dial.
        void Hand(float a,float length,float width,float h)
        {
            Vector3 p=Axis(a)*(length*.5f-.82f)+Y*h;
            m.Block(chrome,p,length+1.64f,.21f,width,.31f,a);
            m.Block(lume,p+Y*.12f,length-.34f,.11f,width*.57f,.15f,a);
        }
        Hand(Pi*1.03f/3f,7.79f,2.09f,3.83f);
        Hand(-Pi/3f,10.72f,1.33f,4.12f);
        m.Block(seconds,Axis(2.81f)*4.24f+4.37f*Y,15.82f,.13f,.47f,.09f,2.81f);
        m.Turn(chrome,Vector3.zero,Y,24,(0,4.29f),(.99f,4.29f),(.99f,4.54f),(.78f,4.67f),(0,4.67f));
    }

    static void Strap(Model m,int kind)
    {
        int leather=m.Paint("Chestnut leather",0x8b4328,.23f);
        int edge=m.Paint("Burnished edge",0x472522,.18f);
        int thread=m.Paint("Saddle stitch",0xf4cb91,.24f);
        int steel=m.Paint("Buckle steel",0xd1dfed,.92f);
        bool buckle=kind==8, tip=kind==9;
        float len=buckle?3.6f:9f, x=(len-9f)*.5f;
        m.Block(edge,V(x,0,0),len,3f,16f,tip?3.5f:.65f,0,tip?1.73f:0);
        m.Block(leather,V(x,.42f,0),len-.13f,2.54f,15.21f,tip?3.2f:.6f,0,tip?1.96f:0);
        foreach (float s in new[]{1f,-1f})
        {
            for(int i=0;i<(buckle?1:3);i++)
                m.Block(thread,V((i-1)*(tip?2.26f:3f),1.69f,6.06f*s),tip?1.54f:1.96f,.23f,.37f,.16f,.075f*s);
            if (buckle)
                m.Block(steel,V(1.42f,0,7.13f*s),6.13f,2.42f,1.71f,.64f);
            else if (!tip)
                m.Oval(steel,V(0,1.67f,4.36f*s),.74f,.21f,.74f,0,12);
        }
        if (buckle)
        {
            m.Rod(steel,V(-1.4f,0,-7.3f),V(-1.4f,0,7.3f),1.52f,20);
            m.Rod(steel,V(3.5f,0,-7.4f),V(3.5f,0,7.4f),1.06f,20);
            m.Rod(steel,V(-1.32f,0,0),V(3.79f,.94f,0),.69f,14);
        }
        if (tip)
            m.Turn(steel,Vector3.zero,Y,32,(1.67f,1.58f),(2.21f,1.58f),(2.1f,1.8f),(1.67f,1.8f));
    }

    static void Starfish(Model m)
    {
        int skin=m.Paint("Tangerine",0xFF6414,.26f), dots=m.Paint("Apricot",0xFFCB67,.34f);
        // Rounded rays taper away from a raised central disc.
        m.Loft(skin,120,25,(j,i)=>{
            float a=Tau*i/120, b=Pi*j/24-Pi*.5f;
            float lobe=.5f+.5f*Cos(5*a);
            float radius=(10+13*lobe*lobe)*Cos(b);
            return Axis(-a)*radius+Y*(5*Sin(b)*(1-.40f*lobe*Cos(b)));
        });
        for(int arm=0;arm<5;arm++){
            float a=Tau*arm/5;
            for(int j=0;j<5;j++){
                float r=4+j*3.6f, t=r/23, h=5*(float)Math.Sqrt(1-t*t)*(1-.4f*t);
                float size=1.28f-.14f*j;
                m.Oval(dots,Axis(a)*r+Y*h,size,size*.63f,size);
            }
        }
        m.Oval(dots,Y*5,1.6f,.85f,1.6f);
    }
    static void Shovel(Model m)
    {
        int blue=m.Paint("Pool blue",0x009BD9,.61f),grip=m.Paint("Sunshine",0xFFCE21,.53f);
        // A cupped blade with rolled shoulders and a thin cutting edge.
        float[] x={-29,-28,-26,-20,-12,-8,-5,-3,-2};
        float[] w={0,9,11.3f,11.5f,11,9,6,3,0};
        m.Loft(blue,48,x.Length,(j,i)=>{
            float a=Tau*i/48, z=w[j]*Sin(a);
            float rise=(j<3?j*.4f:1)*.042f*z*z;
            return V(x[j],-3+.014f*(x[j]+20)*(x[j]+20)+rise+w[j]*.08f*Cos(a),z);
        });
        m.Rod(blue,V(-12,-1,0),V(15,2,0),2.1f,20);
        m.Rod(grip,V(9,1.4f,0),V(15,2,0),2.55f,20);
        for(int side=-1;side<=1;side+=2){
            m.Rod(grip,V(14,2,0),V(24,2,side*7),1.45f,16);
            m.Oval(grip,V(24,2,side*7),2,2,2);
        }
        m.Rod(grip,V(24,2,-7),V(24,2,7),2.1f,20);
    }

    public static GameObject Make(int kind)
    {
        if (kind<0 || kind>11) throw new ArgumentOutOfRangeException(nameof(kind));
        var m=new Model();
        if (kind<=3) { Dropping(m,kind); return m.Bake("Dropping "+(kind+1),V(43,17,22)); }
        if (kind==4) { Coin(m); return m.Bake("Paw doubloon",V(31,5,31)); }
        if (kind==5) { Fish(m); return m.Bake("Coral fish",V(52,16,25)); }
        if (kind==6) { Watch(m); return m.Bake("Tide watch",Vector3.zero); }
        if(kind==10){ Starfish(m); return m.Bake("Sunset starfish",V(44,11,43)); }
        if(kind==11){ Shovel(m); return m.Bake("Beach spade",V(56,10,23)); }
        Strap(m,kind);
        return m.Bake(kind==7?"Strap link":kind==8?"Buckle":"Strap tip",V(9,3.5f,16));
    }

    public static void Dispose(GameObject root) => Plastic.Dispose(root);
}
