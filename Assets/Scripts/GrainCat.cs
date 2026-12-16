using System;
using System.Collections.Generic;
using UnityEngine;

/// <summary>A sitting cat sampled as independent loose spheres. No mesh, rigid core or joints.</summary>
public static class GrainCat
{
    public static readonly string[] Coats = { "Ginger Tabby", "Tuxedo", "Calico", "Siamese", "Silver Tabby" };
    // Parallel to Build() in stable particle order. Packed sRGB, red in the low byte.
    public static uint[][] Markings { get; private set; }

    // Design coordinates: X to the cat's left, Z towards the viewer, Y up.
    // Work in millimetres until final placement. Tilt the face up towards the camera.
    const float Width = 1.285f, Height = 1.175f, Depth = 1.335f;
    static float Sq(float a) { return a*a; }
    static bool Oval(float x, float y, float a, float b)
    {
        return Sq(x/a) + Sq(y/b) <= 1f;
    }
    static bool Solid(float x, float y, float z, float a, float b, float c)
    {
        return Sq(x/a) + Sq(y/b) + Sq(z/c) <= 1f;
    }

    // The low sweep behind the haunch leads into a raised, curled tip. A
    // tapered tube gives a continuous silhouette and a coordinate for rings.
    static readonly Vector3[] Curl = {
        new Vector3(32,24,-20), new Vector3(48,17,-24), new Vector3(61,13,-23),
        new Vector3(71,14,-21), new Vector3(79,19,-18), new Vector3(85,27,-16),
        new Vector3(89,38,-14), new Vector3(91,51,-13), new Vector3(94,67,-12),
        new Vector3(96,78,-10), new Vector3(95,87,-8), new Vector3(91,94,-6),
        new Vector3(85,98,-4), new Vector3(78,99,-3), new Vector3(72,96,-2)
    };

    static float Tail(float x, float y, float z)
    {
        float best = 144f, arc = -1f;
        if (x < 29f || x > 108f || y > 111f || z > 11f || z < -36f) return arc;
        for (int i=1; i<Curl.Length; ++i)
        {
            Vector3 a=Curl[i-1], b=Curl[i];
            float dx=b.x-a.x, dy=b.y-a.y, dz=b.z-a.z;
            float t=((x-a.x)*dx+(y-a.y)*dy+(z-a.z)*dz)/(dx*dx+dy*dy+dz*dz);
            t=Math.Max(0f, Math.Min(1f,t));
            float d=Sq(x-a.x-t*dx)+Sq(y-a.y-t*dy)+Sq(z-a.z-t*dz);
            if (d < best) { best=d; arc=i-1+t; }
        }
        return best <= Sq(11.9f-.185f*arc) ? arc : -1f;
    }

    enum Part : byte { Outside, Body, Paw, Head, Ear, Tail }

    static Part Shape(float x, float y, float z, out float arc)
    {
        arc=-1f;
        float u=Math.Abs(x);
        if (u < 50f && y > 62f)
        {
            float v=.9396926f*(y-107f)-.3420201f*(z-16f);
            float w=.3420201f*(y-107f)+.9396926f*(z-16f);
            // Skull, cheeks, whisker pads, chin, eyes and nose bridge.
            if (Solid(u,v,w,47f,35f,39f) || Solid(u-22f,v+9f,w-7f,24f,21f,29f) ||
                Solid(u-8f,v+10f,w-35f,12f,9f,9f) || Solid(u,v+17f,w-26f,16f,9f,11f) ||
                Solid(u-17f,v-4f,w-33f,9f,10f,6f) || Solid(u,v+5f,w-39f,5f,4f,6f))
                return Part.Head;
            if (v > 10f && v <= 51f)
            {
                float t=(v-10f)/41f;
                if (Oval(u-25f-14f*t,w+6f-3f*t,20f-18.8f*t,15f-13.6f*t))
                    return Part.Ear;
            }
        }
        if (u < 58f && y < 112f)
        {
            // Four rounded paws protrude beyond the haunches and front legs.
            if (y < 23f && (Solid(u-16.5f,y-10f,z-48f,15.5f,9.8f,22f) ||
                Solid(u-39f,y-11f,z-19f,18f,10.8f,22f))) return Part.Paw;
            if (Solid(u,y-48f,z+7f,43f,47f,46f) ||
                Solid(u,y-71f,z-5f,37f,40f,36f) ||
                Solid(u-34f,y-32f,z+11f,22f,31f,36f) ||
                Solid(u-16f,y-40f,z-50f+.25f*y,13.5f,36f,15f))
                return Part.Body;
        }
        arc=Tail(x,y,z);
        return arc < 0f ? Part.Outside : Part.Tail;
    }

    static uint Pack(uint rgb)
    {
        return 0xff000000u | ((rgb & 255u)<<16) | (rgb & 0xff00u) | (rgb>>16);
    }

    const uint Cream=0xffefce, Bib=0xfff6e6, Ink=0x353342, Ginger=0xee9d4b;
    static readonly uint[] Iris={0x78b4a3,0xf0bf52,0x98bf6b,0x72c7f7,0x9bca80};

    // Each pattern lives in the cat's volume. No camera-space textures, so
    // particles retain their original markings during flight and collapse.
    static void Paint(uint[][] colors, int i, Part part, float x, float y, float z, float arc)
    {
        float u=Math.Abs(x);
        bool white=false, stripe=false, point=false, blaze=false;
        uint detail=0;
        bool eye=false;
        float wave=1.8f*(float)Math.Sin(x*.19f+y*.14f+z*.23f);
        if (part == Part.Head || part == Part.Ear)
        {
            float v=.9396926f*(y-107f)-.3420201f*(z-16f);
            float w=.3420201f*(y-107f)+.9396926f*(z-16f);
            float irisX=u-17f, irisY=v-4f-.1f*irisX;
            if (part == Part.Ear)
            {
                point=true;
                if (w>-5f && v>23f && v<45f &&
                    Math.Abs(u-31.5f-.34f*(v-23f)) < .39f*(46f-v)) detail=0xf19189;
            }
            else if (w>24f && Oval(irisX,irisY,9.3f,10.3f))
            {
                detail=0x221923;
                eye=Oval(irisX,irisY,7.25f,8.4f) && !Oval(irisX+.55f,irisY,4.35f,7.2f);
                if (Oval(irisX+(x<0f ? -2.8f : 2.8f),irisY-3.9f,2.6f,2.6f))
                {
                    detail=0xffffff;
                    eye=false;
                }
            }
            else if (w>18f)
            {
                white=Oval(u-8f,v+12f,13.5f,10.5f) || (v<-14f && u<13f);
                blaze=v<13f && u<.36f*(13f-v);
                point=Oval(u,v+2f,33f+wave,24f);
                if (w>36f && v< -2f && v> -9f && u<.8f+.72f*(v+9f))
                    detail=0xd86868;
                else if (w>32f && ((u<1.2f && v< -8f && v> -13f) ||
                    (u<9f && Math.Abs(v+14.6f-.125f*Sq(u-4.5f))<1.15f)))
                    detail=0x633c35;
                else if (u>15f && u<38f && (Math.Abs(v+10f-.21f*(u-16f))<1f ||
                    Math.Abs(v+13f+.07f*(u-16f))<1f || Math.Abs(v+16f+.33f*(u-16f))<1f))
                    detail=0xfff8e4;
            }
            // Crown markings taper down the forehead. Paired stripes wrap the cheeks.
            stripe=(v>11f && (u<.17f*(v-8f) || (v>15f && Math.Abs(u-.44f*v)<.18f*(v-11f)))) ||
                (u>28f && (Math.Abs(v-.44f*(u-30f))<.21f*(u-26f) ||
                 Math.Abs(v+8f-.28f*(u-30f))<.18f*(u-25f)));
            if (part==Part.Ear) stripe=false;
        }
        else if (part == Part.Tail)
        {
            white=arc>12.6f;
            stripe=arc>2f && (arc+.4f)%2.5f<1.05f;
            point=true;
        }
        else
        {
            point=part==Part.Paw || (y<29f+wave && z>18f);
            white=part==Part.Paw || (z>8f && y>23f && u<8f+.34f*(y-23f)+wave);
            float band=y-.34f*z+.0028f*z*z+.75f*wave;
            stripe=(u>24f || z<0f || (y<49f && z>28f)) && (band+60f)%20f<6f;
        }

        // Asymmetrical calico patches and a narrow white blaze on the tuxedo.
        bool orange=Solid(x-27f,y-132f,z-9f,34f,38f,48f) ||
            Solid(x+35f,y-47f,z+wave,31f,26f,40f) || Solid(x-9f,y-63f,z+38f,29f,25f,22f);
        bool dark=Solid(x+28f,y-117f,z+wave-12f,26f,34f,44f) ||
            Solid(x-37f,y-31f,z+6f,27f,27f,44f) || Solid(x+23f,y-89f,z+28f,34f,28f,36f);
        if (part==Part.Tail) { dark=arc>6f; orange=!dark; }
        uint ginger=white ? Cream : stripe ? 0xaf5027u : Ginger;
        uint tux=white || blaze ? Bib : Ink;
        uint calico=white ? Bib : orange ? Ginger : dark ? Ink : Bib;
        uint siam=point ? 0x59403eu : 0xeedaba;
        uint silver=white ? Bib : stripe ? 0x41404au : 0xaba8ab;
        if (part==Part.Paw && z>61f && Math.Abs(Math.Abs(u-16.5f)-5f)<1.1f)
        {
            ginger=tux=calico=silver=0xccaf98;
            siam=0x402e32;
        }
        if (detail!=0)
        {
            for (int j=0; j<colors.Length; ++j)
                colors[j][i]=Pack(eye ? Iris[j] : detail);
            if (detail==0xfff8e4 && calico==Bib) colors[2][i]=Pack(0x866252);
            if (detail==0x633c35) colors[3][i]=Pack(0x241627);
            return;
        }
        colors[0][i]=Pack(ginger);
        colors[1][i]=Pack(tux);
        colors[2][i]=Pack(calico);
        colors[3][i]=Pack(siam);
        colors[4][i]=Pack(silver);
    }

    // A local integer stream keeps the layout repeatable without consuming
    // Unity's shared random state or relying on platform-specific noise.
    static float Sample(ref uint seed)
    {
        seed ^= seed << 13;
        seed ^= seed >> 17;
        seed ^= seed << 5;
        return (seed >> 8) * (1f/16777216f);
    }

    public static Vector4[] Build()
    {
        // Jittered face-centered cubic sites, rotated around Y to avoid rows
        // aligned with the face. Even parity gives twelve nearest sites.
        // The next shell stays farther than two maximum radii after jitter.
        const float pitch = 1.46f, jitter = .055f, gap = .002f;
        const float cos = .9816272f, sin = .1908090f;
        const int halfX = 105, halfZ = 77, stride = halfX*2+3;
        const int layer = stride*(2*halfZ+3);
        var prior = new int[layer];
        var row = new int[layer];
        var grains = new List<Vector4>(310000);
        var parts = new List<Part>(310000);
        var arcs = new List<float>(310000);
        uint rng = 0x49B25CE1u;
        float bottom = float.MaxValue;
        for (int iy=0; iy<=132; ++iy)
        {
            Array.Clear(row, 0, layer);
            for (int iz=-halfZ; iz<=halfZ; ++iz)
            for (int ix=-halfX+((iy+iz+halfX)&1); ix<=halfX; ix+=2)
            {
                float x = pitch*(ix*cos - iz*sin) + jitter*(2f*Sample(ref rng)-1f);
                float y = pitch*iy + jitter*(2f*Sample(ref rng)-1f);
                float z = pitch*(iz*cos + ix*sin) + jitter*(2f*Sample(ref rng)-1f);
                float arc;
                Part part = Shape(x/Width,y/Height,z/Depth,out arc);
                if (part == Part.Outside) continue;
                int at = (iz+halfZ+1)*stride + ix+halfX+1;
                float radius = .8f + .55f*Sample(ref rng);
                // Only six of the twelve neighbors have been visited. The
                // index arrays store one plus the grain index, with 0 empty.
                for (int k=0; k<6; ++k)
                {
                    int neighbor;
                    if (k < 2) neighbor = row[at-stride+(k==0 ? -1 : 1)];
                    else if (k < 4) neighbor = prior[at+(k==2 ? -1 : 1)];
                    else neighbor = prior[at+(k==4 ? -stride : stride)];
                    if (neighbor == 0) continue;
                    Vector4 p = grains[neighbor-1];
                    float dx=x-p.x, dy=y-p.y, dz=z-p.z;
                    radius = Math.Min(radius, (float)Math.Sqrt(dx*dx+dy*dy+dz*dz)-p.w-gap);
                }
                if (radius < .8f) continue;
                grains.Add(new Vector4(x,y,z,radius));
                parts.Add(part);
                arcs.Add(arc);
                row[at] = grains.Count;
                bottom = Math.Min(bottom, y-radius);
            }
            var swap=prior; prior=row; row=swap;
        }
        // Whole work groups, without trimming ears or adding dummy grains.
        // Remove at most 255 scattered sites deep inside the torso.
        int skip = grains.Count % 256;
        var result = new Vector4[grains.Count-skip];
        var colors = new uint[Coats.Length][];
        for (int j=0; j<colors.Length; ++j) colors[j]=new uint[result.Length];
        for (int i=0, n=0; i<grains.Count; ++i)
        {
            Vector4 p=grains[i];
            if (skip>0 && i%31==0 && p.y>33f && p.y<73f &&
                Sq(p.x)+Sq(p.z+8f)<Sq(25f)) { --skip; continue; }
            Paint(colors,n,parts[i],p.x/Width,p.y/Height,p.z/Depth,arcs[i]);
            // Align the lowest grain surface with zero. Face the initial camera.
            float x=.9363292f*p.x-.3511234f*p.z;
            float z=-.3511234f*p.x-.9363292f*p.z;
            result[n++]=new Vector4(.001f*x,.001f*(p.y-bottom),.001f*z,.001f*p.w);
        }
        Markings=colors;
        return result;
    }
}
