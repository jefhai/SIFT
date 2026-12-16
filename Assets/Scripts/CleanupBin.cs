using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

/// <summary>Presentation geometry for cleanup. Dimensions are millimetres until the mesh is baked.</summary>
internal static class CleanupBin
{
    static readonly Vector3 X = Vector3.right, Y = Vector3.up, Front = Vector3.back;

    sealed class Shell
    {
        readonly List<Vector3> points = new List<Vector3>();
        readonly List<Vector3> normals = new List<Vector3>();
        readonly List<Material> finishes = new List<Material>();
        readonly List<List<int>> faces = new List<List<int>>();
        readonly Shader shader = Resources.Load<Shader>("Polymer");
        readonly bool tray;
        int last, count;

        public Shell(bool tray = false) { this.tray = tray; }

        public int Finish(string name, int rgb, float gloss)
        {
            var mat = new Material(shader) { name = name };
            mat.color = new Color32((byte)(rgb >> 16), (byte)(rgb >> 8), (byte)rgb, 255);
            mat.SetFloat("_Glossiness", gloss);
            mat.SetFloat("_Tray", tray ? 1 : 0);
            finishes.Add(mat);
            faces.Add(new List<int>());
            return faces.Count - 1;
        }

        int Point(Vector3 p)
        {
            points.Add(p);
            normals.Add(Vector3.zero);
            return points.Count - 1;
        }

        void Face(int finish, int a, int b, int c)
        {
            var ab = points[b] - points[a];
            var ac = points[c] - points[a];
            var n = Vector3.Cross(ab, ac);
            float area = n.magnitude;
            if (area < 1e-6f) return;
            n /= area;
            // Weight by corner angles. Broad side panels meet millimetre-wide bevels.
            float u = Mathf.Atan2(area, Vector3.Dot(ab, ac));
            float v = Mathf.Atan2(area, Vector3.Dot(ab, ab-ac));
            normals[a] += n * u;
            normals[b] += n * v;
            normals[c] += n * (Mathf.PI-u-v);
            var f = faces[finish];
            f.Add(a); f.Add(b); f.Add(c);
        }

        public void Begin(Vector3[] row, int mat)
        {
            last = points.Count;
            count = row.Length;
            foreach (var p in row) Point(p);
            Cap(mat, false);
        }

        public void Next(Vector3[] row, int mat)
        {
            int start = points.Count;
            foreach (var p in row) Point(p);
            for (int i = 0; i < count; i++)
            {
                int j = (i + 1) % count;
                Face(mat, last+i, last+j, start+i);
                Face(mat, last+j, start+j, start+i);
            }
            last = start;
        }

        public void Cap(int mat, bool top = true)
        {
            Vector3 mid = Vector3.zero;
            for (int i = 0; i < count; i++) mid += points[last+i];
            int center = Point(mid / count);
            for (int i = 0; i < count; i++)
            {
                int a = last+i, b = last+(i+1)%count;
                if (top) Face(mat, center, a, b);
                else Face(mat, center, b, a);
            }
        }

        public GameObject Bake(string label)
        {
            for (int i = 0; i < points.Count; i++)
            {
                points[i] *= .001f;
                normals[i] = normals[i].normalized;
            }
            var mesh = new Mesh { name = label };
            mesh.SetVertices(points);
            mesh.SetNormals(normals);
            mesh.subMeshCount = faces.Count;
            for (int i = 0; i < faces.Count; i++) mesh.SetTriangles(faces[i], i, false);
            mesh.RecalculateBounds();
            mesh.UploadMeshData(true);
            var root = new GameObject(label);
            root.AddComponent<MeshFilter>().sharedMesh = mesh;
            var render = root.AddComponent<MeshRenderer>();
            render.sharedMaterials = finishes.ToArray();
            render.shadowCastingMode = ShadowCastingMode.On;
            render.receiveShadows = true;
            return root;
        }
    }

    static Vector3[] Rectangle(float w, float d, float y, float r, int slices = 10)
    {
        var result = new Vector3[4 * (slices + 1)];
        for (int k = 0; k < 4; k++)
        {
            Vector3 center = Y*y + X*((k == 0 || k == 3) ? w-r : r-w) + Front*(k < 2 ? d-r : r-d);
            for (int i = 0; i <= slices; i++)
            {
                float a = (k + i/(float)slices) * Mathf.PI * .5f;
                result[k*(slices+1)+i] = center + r * (Mathf.Cos(a)*X + Mathf.Sin(a)*Front);
            }
        }
        return result;
    }

    // A soft rolled liner with folds which continue over the lip and down inside.
    static Vector3[] Loop(float radius, float y, float relief = 0, float drape = 0)
    {
        const int sides = 192;
        var result = new Vector3[sides];
        for (int i = 0; i < sides; i++)
        {
            float a = i * (2 * Mathf.PI / sides);
            float seam = Mathf.Sin(21*a + 1.7f*Mathf.Sin(5*a) + .005f*y);
            float ripple = .62f * seam + .24f*Mathf.Cos(37*a) + .14f*Mathf.Sin(11*a);
            float fall = .61f*Mathf.Sin(7*a) + .39f*Mathf.Cos(13*a);
            result[i] = (radius + relief*ripple) * (Mathf.Cos(a)*X + Mathf.Sin(a)*Front)
                      + (y + drape*fall)*Y;
        }
        return result;
    }

    // Wrap the logo, mounts and fasteners around the drafted wall.
    static void Badge(Shell s, int mat, float heading, float x, float y,
                      float w, float h, float corner, float lift, float thick, float taper = 0)
    {
        Vector3[] Contour(float inset, float depth, float scale = 1)
        {
            // Straight chords would cut through the shell at the centre of
            // the wider characters. Subdivide before wrapping each contour.
            var outline = Rectangle(w*.5f-inset, h*.5f-inset, 0, corner-inset, 6);
            var p = new Vector3[56];
            int k = 0;
            for (int j = 0; j < outline.Length; j++)
            {
                p[k++] = outline[j];
                if ((j+1)%7 == 0)
                    for (int m = 1; m < 8; m++)
                        p[k++] = Vector3.Lerp(outline[j], outline[(j+1)%outline.Length], m/8f);
            }
            for (int i = 0; i < p.Length; i++)
            {
                float height = y+scale*p[i].z;
                float distance = x + scale*p[i].x * (1 + taper*scale*p[i].z/h);
                float angle = heading + distance / (72 + .096f*y);
                float r = 72 + .096f*height + depth;
                p[i] = height*Y + r*(Mathf.Sin(angle)*X + Mathf.Cos(angle)*Front);
            }
            return p;
        }
        float edge = Mathf.Min(.85f, Mathf.Min(corner*.65f, thick*.55f));
        s.Begin(Contour(0, lift), mat);
        s.Next(Contour(0, lift+thick-edge), mat);
        s.Next(Contour(.29f*edge, lift+thick-.29f*edge), mat);
        s.Next(Contour(edge, lift+thick), mat);
        for (int j = 3; j > 0; j--)
            s.Next(Contour(edge, lift+thick, j*.25f), mat);
        s.Cap(mat);
    }

    public static GameObject Make()
    {
        var s = new Shell();
        int body = s.Finish("Paprika enamel", 0xe4572f, .56f);
        int edge = s.Finish("Coral rolled edge", 0xff7545, .63f);
        int dark = s.Finish("Recessed enamel", 0x993421, .38f);
        int rubber = s.Finish("Charcoal tread", 0x263336, .18f);
        int steel = s.Finish("Satin nickel", 0xb4c4c5, .87f);
        int chalk = s.Finish("Porcelain badge", 0xfff6db, .38f);
        int cuff = s.Finish("Folded liner", 0x596869, .4f);
        int liner = s.Finish("Graphite liner", 0x34484a, .32f);
        int well = s.Finish("Liner base", 0x213437, .2f);

        // Continuous bottom, anti-slip shoe, enamel shell, rolled rim and open cavity.
        s.Begin(Loop(66,0), rubber);
        s.Next(Loop(69,0), rubber);
        s.Next(Loop(70.5f,.6f), rubber);
        s.Next(Loop(71,2), rubber);
        s.Next(Loop(71,6), rubber);
        s.Next(Loop(70.3f,7), rubber);
        s.Next(Loop(70,8), dark);
        s.Next(Loop(72,9), dark);
        s.Next(Loop(73,11), body);
        s.Next(Loop(72+.096f*14,14), body);
        s.Next(Loop(72+.096f*130,130), body);
        s.Next(Loop(84.7f,132), dark);
        s.Next(Loop(85.2f,133), dark);
        s.Next(Loop(89,134), body);
        s.Next(Loop(90.5f,135), edge);
        s.Next(Loop(91,136.5f), edge);
        s.Next(Loop(91,140), edge);
        s.Next(Loop(90.5f,141), edge);
        s.Next(Loop(89.5f,141.5f), body);
        s.Next(Loop(89.4f,142,.2f,.6f), rubber);
        s.Next(Loop(90.4f,143,.5f,.9f), liner);
        s.Next(Loop(90.5f,145,.45f,.9f), cuff);
        s.Next(Loop(90.2f,149,.65f,.55f), cuff);
        s.Next(Loop(89.4f,151,.5f,.4f), cuff);
        s.Next(Loop(88,152.5f,.3f,.2f), cuff);
        s.Next(Loop(86,153,.25f), cuff);
        s.Next(Loop(84,152.6f,.2f), cuff);
        s.Next(Loop(82.2f,151.3f,.15f), cuff);
        s.Next(Loop(81.5f,149), liner);
        s.Next(Loop(81.5f,145), liner);
        s.Next(Loop(79.5f,127,1.25f), liner);
        s.Next(Loop(69,25,1.8f), liner);
        s.Next(Loop(68,15,1.4f), well);
        s.Next(Loop(66,11,.85f), well);
        s.Next(Loop(63,9,.35f), well);
        s.Next(Loop(59,8), well);
        s.Next(Loop(54,8), well);
        s.Cap(well);

        // A moulded white wastebasket pictogram with three recessed vents.
        Badge(s, chalk, 0, 0, 85, 35, 38, 4, -.35f, 2.1f, .19f);
        for (int i = -1; i <= 1; i++)
            Badge(s, dark, 0, 9*i, 85, 3.5f, 25, 1.65f, 1.6f, .65f);
        Badge(s, chalk, 0, 0, 110, 45, 6, 2.9f, -.3f, 2.05f);
        Badge(s, chalk, 0, 0, 115, 18, 8, 3, -.35f, 2);
        Badge(s, dark, 0, 0, 115.2f, 10, 2.7f, 1.3f, 1.45f, .65f);
        for (int sign = -1; sign <= 1; sign += 2)
        {
            float a = sign*Mathf.PI*.5f;
            Badge(s, dark, a, 0, 112, 57, 21, 6, -.5f, 2);
            Badge(s, rubber, a, 0, 110, 40, 10, 4.9f, 1, 1.55f);
            Badge(s, edge, a, 0, 119, 55, 9, 4, 1, 5.5f);
            foreach (int x in new[] {-23, 23})
                Badge(s, steel, a, x, 110, 4.8f, 4.8f, 2.3f, 1.2f, 1.5f);
        }

        // The tread tilts toward the player. A steel reveal follows the entire pedal.
        Vector3[] Pedal(float halfW, float halfD, float y, float radius, float z = -86)
        {
            var p = Rectangle(halfW, halfD, y, radius);
            for (int i = 0; i < p.Length; i++)
                p[i] += z*Vector3.forward + Y*(.11f*p[i].z);
            return p;
        }
        s.Begin(Pedal(24,19,7,6), rubber);
        s.Next(Pedal(27,20,8.5f,7), rubber);
        s.Next(Pedal(28,20,11,7), steel);
        s.Next(Pedal(27.5f,19.5f,12,6.5f), steel);
        s.Next(Pedal(26,18,12.5f,5.5f), steel);
        s.Next(Pedal(24,16,12.5f,5), steel);
        s.Next(Pedal(23,15,13.4f,4), rubber);
        s.Cap(rubber);
        for (int k = -2; k <= 2; k++)
        {
            float z = -86 + k*5;
            float y = 13.2f + .55f*k;
            s.Begin(Pedal(19,1.2f,y,1,z), rubber);
            s.Next(Pedal(19,.95f,y+.95f,.8f,z), rubber);
            s.Next(Pedal(18.7f,.6f,y+1.3f,.5f,z), rubber);
            s.Cap(rubber);
        }
        return s.Bake("Cleanup • pedal bin");
    }

    public static GameObject Dish()
    {
        var s = new Shell(true);
        int foot = s.Finish("Suede foot", 0x123739, .10f);
        int enamel = s.Finish("Peacock enamel", 0x166160, .69f);
        int gold = s.Finish("Antique brass", 0xc28030, .83f);
        int rim = s.Finish("Champagne gilt", 0xffcd69, .92f);
        int welt = s.Finish("Velvet piping", 0x38817a, .12f);
        int inset = s.Finish("Shadow seam", 0x11393c, .07f);
        int pad = s.Finish("Lagoon velvet", 0x205d5d, .035f);
        Vector3[] Row(float insetMM, float y) =>
            Rectangle(99-insetMM, 56-insetMM, y, 22-insetMM, 16);

        s.Begin(Row(9,0), foot);
        s.Next(Row(6,0), foot);
        s.Next(Row(5,1), foot);
        s.Next(Row(5,2), foot);
        s.Next(Row(3,2.5f), gold);
        s.Next(Row(2.3f,3.1f), rim);
        s.Next(Row(2,4), rim);
        s.Next(Row(2,4.6f), gold);
        s.Next(Row(1,5.4f), enamel);
        s.Next(Row(.4f,6.7f), enamel);
        s.Next(Row(0,11.3f), enamel);
        s.Next(Row(.3f,12.8f), enamel);
        s.Next(Row(1,14), gold);
        s.Next(Row(2,14.8f), rim);
        s.Next(Row(3.5f,15), rim);
        s.Next(Row(4.8f,14.7f), rim);
        s.Next(Row(5.5f,14), gold);
        s.Next(Row(6.2f,12.8f), enamel);
        s.Next(Row(6.7f,10.5f), enamel);
        s.Next(Row(7.4f,8), inset);
        s.Next(Row(8,7.4f), inset);
        s.Next(Row(8.5f,7.4f), inset);
        s.Next(Row(9,8), welt);
        s.Next(Row(9.4f,8.35f), welt);
        s.Next(Row(10,8.35f), welt);
        s.Next(Row(10.4f,8), pad);
        s.Next(Row(11,8), pad);
        s.Cap(pad);
        return s.Bake("Keepsakes • gilt velvet tray");
    }

    public static void Dispose(GameObject root) => Plastic.Dispose(root);
}
