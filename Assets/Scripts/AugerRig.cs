using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

/// <summary>Straight pickup screw and moulded tub, in metres. No colliders or simulated motion.</summary>
internal sealed class AugerRig : System.IDisposable
{
    const float Tau = 2 * Mathf.PI, Pitch = .106f, Length = .53f;
    const float Shaft = .006f, Lip = .03192f, Half = .00115f;
    const float Inlet = .010f, Bore = .03302f, Outer = .03810f;
    static readonly Vector3 X = Vector3.right, Y = Vector3.up, Z = Vector3.forward;
    readonly GameObject root = new GameObject("Auger and wash basin");
    readonly List<Object> assets = new List<Object>();
    readonly Transform rotor;
    readonly GameObject mat;
    Material lining;
    public void BindDust(ComputeBuffer deposits) => lining.SetBuffer("_Deposits",deposits);

    public AugerRig()
    {
        Basin();
        mat = RubberMat();
        // Keep the mat in the room frame when tipping the tub and conveyor.
        root.transform.SetPositionAndRotation(AugerSeed.Lift,AugerSeed.Tilt);
        mat.transform.SetPositionAndRotation(new Vector3(.47f,-.006f,0),Quaternion.identity);
        var line = new GameObject("Inclined conveyor").transform;
        line.SetParent(root.transform, false);
        line.localPosition = new Vector3(-.055f, .0255f, 0);
        // Map local X, Y, Z to the solver's axis, zero-angle radial and across vectors.
        line.localRotation = Quaternion.LookRotation(Z, new Vector3(-.6f, .8f, 0));
        rotor = Mount(line, "Stainless screw", Flight(), new Material(Resources.Load<Shader>("AugerSteel")));
        Casing(line);
    }

    public void Pose(float phase) => rotor.localRotation = Quaternion.AngleAxis(-360f * phase, X);

    public void ShowMat(bool show)
    {
        mat.SetActive(show);
        Shader.SetGlobalFloat("_SiftAugerMat", show ? 1f : 0f);
    }

    public void Dispose()
    {
        Shader.SetGlobalFloat("_SiftAugerMat", 0f);
        if (root) root.SetActive(false);
        Object.Destroy(root);
        foreach (var a in assets) Object.Destroy(a);
        assets.Clear();
    }

    Transform Mount(Transform parent, string label, Surface s, Material material, bool clear = false)
    {
        var mesh = new Mesh { name = label };
        assets.Add(mesh);
        assets.Add(material);
        mesh.SetVertices(s.vertices);
        mesh.SetNormals(s.normals);
        mesh.SetTriangles(s.triangles, 0);
        mesh.UploadMeshData(true);
        var part = new GameObject(label);
        part.transform.SetParent(parent, false);
        part.AddComponent<MeshFilter>().sharedMesh = mesh;
        var renderer = part.AddComponent<MeshRenderer>();
        renderer.sharedMaterial = material;
        if (clear) renderer.shadowCastingMode = ShadowCastingMode.Off;
        return part.transform;
    }

    // All parts have explicit normals, including separate faces at the blade edges.
    sealed class Surface
    {
        public readonly List<Vector3> vertices = new List<Vector3>();
        public readonly List<Vector3> normals = new List<Vector3>();
        public readonly List<int> triangles = new List<int>();

        public int Add(Vector3 v, Vector3 n)
        {
            vertices.Add(v);
            normals.Add(n.normalized);
            return vertices.Count - 1;
        }

        public void Quad(int a, int b, int c, int d)
        {
            triangles.Add(a); triangles.Add(b); triangles.Add(c);
            triangles.Add(a); triangles.Add(c); triangles.Add(d);
        }

        public void Join(int first, int next, int count)
        {
            for (int i = 0; i < count; i++)
            {
                int j = (i + 1) % count;
                Quad(first + i, first + j, next + j, next + i);
            }
        }

        public void Cap(int ring, int count, Vector3 center, Vector3 normal, bool reverse)
        {
            int mid = Add(center, normal);
            for (int i = 0; i < count; i++)
            {
                int a = ring + i, b = ring + (i + 1) % count;
                triangles.Add(mid); triangles.Add(reverse ? b : a); triangles.Add(reverse ? a : b);
            }
        }

        public const int Sides = 96;
        public int Ring(float t, float r, float axial, float radial, int last = -1)
        {
            int start = vertices.Count;
            for (int i = 0; i < Sides; ++i)
            {
                float a = i * Tau / Sides;
                var n = Y * Mathf.Cos(a) + Z * Mathf.Sin(a);
                Add(X * t + n * r, X * axial + n * radial);
            }
            if (last >= 0) Join(last, start, Sides);
            return start;
        }
    }

    static Surface Flight()
    {
        // Adapted from DiscRoom's FeedAuger.AugerFlight. A straight section needs
        // just one immutable mesh and a rigid rotation, even during reversal.
        var s = new Surface();
        int start = s.Ring(0, Shaft - .00035f, -1, 0);
        s.Cap(start, Surface.Sides, Vector3.zero, -X, true);
        int a = s.Ring(.00035f, Shaft, 0, 1, start);
        a = s.Ring(Length - .00035f, Shaft, 0, 1, a);
        int end = s.Ring(Length, Shaft - .00035f, 1, 0, a);
        s.Cap(end, Surface.Sides, X * Length, X, false);

        const int steps = 5 * 96;
        int last = -1;
        for (int i = 0; i <= steps; i++)
        {
            float t = Mathf.Lerp(Half, Length - Half, i / (float)steps);
            float angle = Tau * t / Pitch;
            var radial = Y * Mathf.Cos(angle) + Z * Mathf.Sin(angle);
            var tangent = Vector3.Cross(X, radial);
            var root = X * t + radial * (Shaft - .00005f);
            var lip = X * t + radial * Lip;
            var h = X * Half;
            var nr = X * (Tau * Shaft / Pitch) - tangent;
            var nl = X * (Tau * Lip / Pitch) - tangent;
            int k = s.Add(root + h, nr);
            s.Add(lip + h, nl);
            s.Add(root - h, -nr);
            s.Add(lip - h, -nl);
            s.Add(lip + h, radial);
            s.Add(lip - h, radial);
            if (last >= 0)
            {
                s.Quad(last, last + 1, k + 1, k);
                s.Quad(last + 3, last + 2, k + 2, k + 3);
                s.Quad(last + 4, last + 5, k + 5, k + 4);
            }
            last = k;
            if (i == 0 || i == steps)
            {
                var n = i == 0 ? -tangent : tangent;
                int cap = s.Add(root - h, n);
                s.Add(lip - h, n); s.Add(lip + h, n); s.Add(root + h, n);
                if (i == 0) s.Quad(cap, cap + 1, cap + 2, cap + 3);
                else s.Quad(cap + 3, cap + 2, cap + 1, cap);
            }
        }
        return s;
    }

    void Casing(Transform line)
    {
        // The two thin, rounded cut ends are annuli. Nothing covers the bore.
        var clear = new Surface();
        const float bevel = .00045f;
        int a = clear.Ring(Inlet + bevel, Bore, 0, -1);
        a = clear.Ring(Inlet, Bore + bevel, -1, 0, a);
        a = clear.Ring(Inlet, Outer - bevel, -1, 0, a);
        a = clear.Ring(Inlet + bevel, Outer, 0, 1, a);
        a = clear.Ring(Length - bevel, Outer, 0, 1, a);
        a = clear.Ring(Length, Outer - bevel, 1, 0, a);
        a = clear.Ring(Length, Bore + bevel, 1, 0, a);
        clear.Ring(Length - bevel, Bore, 0, -1, a);
        var bore = new Surface();
        bore.Ring(Inlet + bevel, Bore, 0, -1, bore.Ring(Length - bevel, Bore, 0, -1));
        lining = new Material(Resources.Load<Shader>("AugerLining"));
        Mount(line, "Inner bore", bore, lining, true);
        Mount(line, "Clear feed tube", clear, new Material(Resources.Load<Shader>("AugerTube")), true);
    }

    const int CornerSteps = 20, RingCount = 4 * (CornerSteps + 1);
    static int RoundedRing(Surface s, float cx, float cz, float radius, float height,
                           float outward, float up, int previous)
    {
        int start = s.vertices.Count;
        for (int k = 0; k < 4; ++k)
        for (int i = 0; i <= CornerSteps; ++i)
        {
            float t = Tau * .25f * (k + i / (float)CornerSteps);
            var n = X * Mathf.Cos(t) + Z * Mathf.Sin(t);
            var corner = new Vector3(k == 0 || k == 3 ? cx : -cx, height, k < 2 ? cz : -cz);
            s.Add(corner + n * radius, n * outward + Y * up);
        }
        if (previous >= 0) s.Join(previous, start, RingCount);
        return start;
    }

    GameObject RubberMat()
    {
        var s = new Surface();
        int Ring(float r, float h, float side, float up, int previous = -1) =>
            RoundedRing(s, .187f, .167f, r, h, side, up, previous);
        // Match the solver's top plane. Ribbing and the inset welt are shading only.
        int a = Ring(.0218f, .004f, 0, 1);
        s.Cap(a, RingCount, Y * .004f, Y, true);
        a = Ring(.02265f, .00365f, .707f, .707f, a);
        a = Ring(.023f, .0028f, 1, 0, a);
        a = Ring(.023f, .0006f, 1, 0, a);
        a = Ring(.0224f, 0, 0, -1, a);
        s.Cap(a, RingCount, Vector3.zero, -Y, false);
        var pad = Mount(root.transform, "Ribbed rubber mat", s, new Material(Resources.Load<Shader>("AugerMat")));
        pad.localPosition = new Vector3(.47f, -.006f, 0);
        return pad.gameObject;
    }

    void Basin()
    {
        // As in Plastic.Tray, keep the whole inside vertical up to the rolled lip.
        int Ring(Surface s, float offset, float height, float outward, float up, int previous = -1) =>
            RoundedRing(s, .15f, .095f, .03f + offset, height, outward, up, previous);
        var body = new Surface();
        var rim = new Surface();
        int a = Ring(body, 0, 0, 0, 1);
        body.Cap(a, RingCount, Vector3.zero, Y, true);
        a = Ring(body, 0, 0, -1, 0);
        Ring(body, 0, .116f, -1, 0, a);

        a = Ring(rim, 0, .116f, -1, 0);
        a = Ring(rim, .0006f, .1174f, -.7f, .7f, a);
        a = Ring(rim, .002f, .118f, 0, 1, a);
        a = Ring(rim, .009f, .118f, 0, 1, a);
        a = Ring(rim, .0118f, .1168f, .7f, .7f, a);
        a = Ring(rim, .013f, .114f, 1, 0, a);
        a = Ring(rim, .013f, .108f, 1, 0, a);
        a = Ring(rim, .0124f, .1066f, .7f, -.7f, a);
        a = Ring(rim, .011f, .106f, 0, -1, a);
        a = Ring(rim, .009f, .108f, -1, 0, a);
        a = Ring(rim, .009f, .111f, -1, 0, a);
        a = Ring(rim, .0065f, .1135f, 0, -1, a);
        Ring(rim, .004f, .111f, 1, 0, a);

        a = Ring(body, .004f, .111f, 1, 0);
        a = Ring(body, .004f, .004f, 1, 0, a);
        a = Ring(body, .0032f, .0002f, .924f, -.383f, a);
        a = Ring(body, .0011f, -.0031f, .707f, -.707f, a);
        a = Ring(body, -.0022f, -.0052f, .383f, -.924f, a);
        a = Ring(body, -.006f, -.006f, 0, -1, a);
        body.Cap(a, RingCount, Y * -.006f, -Y, false);
        Handles(rim);
        Material Resin(Color32 c, float gloss)
        {
            var m = new Material(Resources.Load<Shader>("Polymer")) { color = c };
            m.SetFloat("_Tray", 1);
            m.SetFloat("_Glossiness", gloss);
            return m;
        }
        Mount(root.transform, "Lagoon basin", body, Resin(new Color32(31, 151, 155, 255), .44f));
        Mount(root.transform, "Sea glass rolled rim", rim, Resin(new Color32(78, 196, 188, 255), .62f));
    }

    static void Handles(Surface s)
    {
        const int sides = 24;
        for (int side = -1; side <= 1; side += 2)
        {
            int previous = -1;
            for (int end = -1; end <= 1; end += 2)
            for (int i = 0; i <= 16; i++)
            {
                float a = Tau * .25f * (i / 16f + (end < 0 ? -1 : 0));
                var outward = side * (X * Mathf.Cos(a) + Z * Mathf.Sin(a));
                var center = new Vector3(side * .1915f, .112f, side * end * .039f) + outward * .027f;
                int first = s.vertices.Count;
                for (int j = 0; j < sides; j++)
                {
                    float t = j * Tau / sides;
                    var u = outward * Mathf.Cos(t);
                    var v = Y * Mathf.Sin(t);
                    s.Add(center + u * .007f + v * .005f, u * 5 + v * 7);
                }
                if (previous >= 0) s.Join(previous, first, sides);
                previous = first;
            }
        }
    }
}
