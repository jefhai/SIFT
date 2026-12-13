using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

/// <summary>
/// Procedural injection-moulded parts. Dimensions in this file are millimetres
/// until Bake converts them to Unity metres. Up is Y, the cutting edge faces +Z.
/// </summary>
public static class Plastic
{
    const float Pi = Mathf.PI;
    static readonly Vector3 X = Vector3.right, Y = Vector3.up, Z = Vector3.forward;

    // Each loft joins successive, equally sampled contours. Material changes
    // share vertices so that a two-shot moulding has continuous shading.
    sealed class Part
    {
        readonly List<Vector3> vertices = new List<Vector3>();
        readonly List<Vector3> normals = new List<Vector3>();
        readonly List<Material> materials = new List<Material>();
        readonly List<List<int>> triangles = new List<List<int>>();
        int first, previous, count;

        public void Resin(string name, int rgb, float polish)
        {
            var material = new Material(Resources.Load<Shader>("Polymer"));
            material.SetFloat("_Tray", name=="Lagoon polypropylene" || name=="Sea glass rim" || name=="Non-slip foot" ? 1 : 0);
            material.name = name;
            material.color = new Color32((byte)(rgb >> 16), (byte)(rgb >> 8), (byte)rgb, 255);
            material.SetFloat("_Glossiness", polish);
            materials.Add(material);
            triangles.Add(new List<int>());
        }

        int Point(Vector3 p)
        {
            normals.Add(Vector3.zero);
            vertices.Add(p);
            return vertices.Count - 1;
        }

        void Triangle(int mat, int a, int b, int c)
        {
            var ba = vertices[b] - vertices[a];
            var ca = vertices[c] - vertices[a];
            var normal = Vector3.Cross(ba, ca);
            float area = normal.magnitude;
            if (area < 1e-6f) return;
            normal /= area;
            // Angle weighting keeps long flat panels from pulling the normals
            // off the tiny, tightly sampled fillets at their edges.
            float aa = Mathf.Atan2(area, Vector3.Dot(ba, ca));
            float ab = Mathf.Atan2(area, Vector3.Dot(ba, ba - ca));
            normals[a] += normal * aa;
            normals[b] += normal * ab;
            normals[c] += normal * (Pi - aa - ab);
            var indices = triangles[mat];
            indices.Add(a);
            indices.Add(b);
            indices.Add(c);
        }

        void Join(int mat, int a, int b, int skip = 0)
        {
            for (int i = skip; i < count; i++)
            {
                int j = (i + 1) % count;
                Triangle(mat, a + i, a + j, b + i);
                Triangle(mat, a + j, b + j, b + i);
            }
        }

        public void Start(Vector3[] contour)
        {
            count = contour.Length;
            first = previous = vertices.Count;
            foreach (var p in contour) Point(p);
        }

        public void Next(Vector3[] contour, int mat = 0, int skip = 0)
        {
            if (contour.Length != count) throw new ArgumentException("Mismatched contours");
            int start = vertices.Count;
            foreach (var p in contour) Point(p);
            Join(mat, previous, start, skip);
            previous = start;
        }

        public void Close(int mat = 0, int skip = 0) => Join(mat, previous, first, skip);

        // The first cap faces back along the extrusion, the last faces forward.
        public void Cap(bool end, int mat = 0)
        {
            int start = end ? previous : first;
            Vector3 center = Vector3.zero;
            for (int i = 0; i < count; i++) center += vertices[start + i];
            int mid = Point(center / count);
            for (int i = 0; i < count; i++)
            {
                int a = start + i, b = start + (i + 1) % count;
                if (end) Triangle(mat, mid, a, b);
                else Triangle(mat, mid, b, a);
            }
        }

        public GameObject Bake(string name)
        {
            for (int i = 0; i < vertices.Count; i++)
            {
                normals[i] = normals[i].normalized;
                vertices[i] *= .001f;
            }
            var mesh = new Mesh { name = name };
            if (vertices.Count > 65535) mesh.indexFormat = IndexFormat.UInt32;
            mesh.SetVertices(vertices);
            mesh.SetNormals(normals);
            mesh.subMeshCount = triangles.Count;
            for (int i = 0; i < triangles.Count; i++) mesh.SetTriangles(triangles[i], i, false);
            mesh.RecalculateBounds();
            mesh.UploadMeshData(true);
            var go = new GameObject(name);
            go.AddComponent<MeshFilter>().sharedMesh = mesh;
            var renderer = go.AddComponent<MeshRenderer>();
            renderer.sharedMaterials = materials.ToArray();
            renderer.shadowCastingMode = ShadowCastingMode.On;
            renderer.receiveShadows = true;
            return go;
        }
    }

    // Counterclockwise rounded rectangle in the u,v basis. Arguments are
    // half extents. Passing zero radius allows a fan to a sharp outer corner.
    static Vector3[] Round(Vector3 center, Vector3 u, Vector3 v, float w, float h, float radius, int steps)
    {
        var loop = new Vector3[4 * (steps + 1)];
        for (int k = 0; k < 4; k++)
        {
            var corner = center + u * ((k == 0 || k == 3) ? w - radius : radius - w)
                                + v * ((k < 2) ? h - radius : radius - h);
            for (int i = 0; i <= steps; i++)
            {
                float t = .5f * Pi * (k + i / (float)steps);
                loop[k * (steps + 1) + i] = corner + radius * (u * Mathf.Cos(t) + v * Mathf.Sin(t));
            }
        }
        return loop;
    }

    public static GameObject Tray()
    {
        var body = new Part();
        body.Resin("Lagoon polypropylene", 0x337B7D, .42f);
        body.Resin("Sea glass rim", 0x57A49F, .53f);
        body.Resin("Non-slip foot", 0x234E52, .24f);

        // The centre of each corner arc is fixed throughout the shell.
        // Follow the inside floor up the wall, out over the rolled rim,
        // back under its overhang, and down the subtly drafted exterior.
        Vector3[] Ring(float offset, float y) =>
            Round(Y * y, X, Z, 250 + offset, 175 + offset, 32 + offset, 20);
        void Section(float offset, float y, int resin = 0) => body.Next(Ring(offset, y), resin);
        body.Start(Ring(-4, 0));
        body.Cap(false);
        Section(-2, 0);
        Section(-1.235f, .152f);
        Section(-.586f, .586f);
        Section(-.152f, 1.235f);
        Section(0, 2);
        Section(0, 4);
        Section(0, 109);
        Section(0, 112);
        Section(.2f, 113.24f, 1);
        Section(.764f, 114.35f, 1);
        Section(1.65f, 115.24f, 1);
        Section(2.76f, 115.8f, 1);
        Section(4, 116, 1);
        Section(9, 116, 1);
        Section(10.85f, 115.71f, 1);
        Section(12.53f, 114.85f, 1);
        Section(13.85f, 113.53f, 1);
        Section(14.71f, 111.85f, 1);
        Section(15, 110, 1);
        Section(15, 105.5f, 1);
        Section(14.8f, 104.5f, 1);
        Section(14.27f, 103.73f, 1);
        Section(13.5f, 103.2f, 1);
        Section(12.5f, 103, 1);
        Section(11.5f, 103.2f);
        Section(10.73f, 103.73f);
        Section(10.2f, 104.5f);
        Section(10, 105.5f);
        Section(10, 108);
        Section(9.6f, 109.5f);
        Section(8.5f, 110.6f);
        Section(7, 111);
        Section(5.5f, 110.6f);
        Section(4.4f, 109.5f);
        Section(4, 108);
        Section(3.9f, 96);
        Section(3.25f, 8);
        Section(3, 5);
        Section(2.1f, 2.3f);
        Section(.55f, -.15f);
        Section(-1.5f, -2.2f);
        Section(-3.95f, -3.75f);
        Section(-6.65f, -4.65f);
        Section(-9.65f, -5);
        Section(-10.8f, -5.3f, 2);
        Section(-11.5f, -6.3f, 2);
        Section(-12, -9.5f, 2);
        Section(-12.6f, -10.6f, 2);
        Section(-13.6f, -11, 2);
        Section(-18, -11, 2);
        Section(-19, -10.6f, 2);
        Section(-19.6f, -9.5f, 2);
        Section(-20, -6.5f, 2);
        Section(-20.6f, -5.4f, 2);
        Section(-21.6f, -5, 2);
        Section(-23, -5);
        body.Cap(true);

        // Raised depth ticks every 10 mm on the far wall at both corners.
        for (int side = -1; side <= 1; side += 2)
        for (int i = 2; i <= 10; i++)
        {
            float half = i % 5 == 0 ? 10 : 4;
            Vector3 p = new Vector3(side * (199 - half), 10 * i, 174.45f);
            body.Start(Round(p, X, Y, half - .25f, .27f, .26f, 3));
            body.Cap(false, 1);
            body.Next(Round(p + Z * .12f, X, Y, half - .05f, .47f, .46f, 3), 1);
            body.Next(Round(p + Z * .3f, X, Y, half, .52f, .51f, 3), 1);
            body.Next(Round(p + Z * .6f, X, Y, half, .52f, .51f, 3), 1);
            body.Cap(true, 1);
        }
        return body.Bake("Sift  ·  500 × 350 mm pan");
    }

    public static GameObject Scoop(int slats)
    {
        if (slats < 5 || slats > 23) throw new ArgumentOutOfRangeException(nameof(slats));
        var tool = new Part();
        tool.Resin("Vanilla polypropylene", 0xFAEED8, .43f);
        tool.Resin("Persimmon overmould", 0xF5673E, .33f);
        tool.Resin("Grip ribs", 0xCE4526, .27f);

        // Build around each real aperture. The neighbouring half-webs meet
        // on the slat centreline, leaving a 3 mm web and equal clear openings.
        float pitch = 109f / (slats + 1);
        for (int i = 0; i <= slats; i++)
        {
            float x = -54.5f + (i + .5f) * pitch;
            Aperture(tool, x, pitch, -64.5f, -52, -2.5f, 0);
            Aperture(tool, x, pitch, 0, 2.5f, 53, 58);
        }
        Lip(tool);
        Wall(tool);
        Handle(tool);
        return tool.Bake("Sift  ·  " + slats + " slat scoop");
    }

    static void Aperture(Part part, float x, float pitch, float z0, float a, float b, float z1)
    {
        float w = (pitch - 3) * .5f;
        float r = Mathf.Min(1.5f, w * .92f);
        Vector3[] Slot(float expand, float y) => Round(new Vector3(x, y, .5f * (a + b)), X, Z,
            w + expand, .5f * (b - a) + expand, r + expand, 4);
        Vector3[] Edge(float y) => Round(new Vector3(x, y, .5f * (z0 + z1)), X, Z,
            pitch * .5f, .5f * (z1 - z0), 0, 4);
        part.Start(Edge(-3));
        part.Next(Slot(.78f, -3));
        part.Next(Slot(.44f, -3));
        part.Next(Slot(.13f, -2.87f));
        part.Next(Slot(0, -2.56f));
        part.Next(Slot(0, -.44f));
        part.Next(Slot(.13f, -.13f));
        part.Next(Slot(.44f, 0));
        part.Next(Slot(.78f, 0));
        part.Next(Edge(0));
    }

    static void Lip(Part part)
    {
        // A gently sharpened leading edge. The sides terminate inside the cheeks.
        Vector3[] Profile(float x) => new[] {
            new Vector3(x, -3, 58),
            new Vector3(x, 0, 58), new Vector3(x, 0, 59.25f),
            new Vector3(x, -.1f, 60), new Vector3(x, -1.67f, 63.6f),
            new Vector3(x, -1.91f, 63.9f), new Vector3(x, -2.3f, 64),
            new Vector3(x, -2.65f, 63.91f), new Vector3(x, -2.91f, 63.65f),
            new Vector3(x, -3, 63.3f)
        };
        part.Start(Profile(-54.5f));
        part.Next(Profile(54.5f), 0, 1);
    }

    static void Wall(Part part)
    {
        // A continuous U-shaped rail with radiused rear turns. The wall is
        // 3 mm thick and its inner face remains at x = ±53 and z = -64.
        Vector3[] Rail(float x, float z, float angle, float top, float inset = 0)
        {
            Vector3 outwards = new Vector3(Mathf.Cos(angle), 0, Mathf.Sin(angle));
            return Round(new Vector3(x, .5f * (top - 3), z), outwards, Y,
                1.5f - inset, .5f * (top + 3) - inset, .84f - inset, 5);
        }
        part.Start(Rail(-54.5f, 64, Pi, 6, .55f));
        part.Cap(false);
        part.Next(Rail(-54.5f, 63.84f, Pi, 6, .16f));
        part.Next(Rail(-54.5f, 63.45f, Pi, 6));
        part.Next(Rail(-54.5f, 62, Pi, 6.56f));
        for (int side = -1; side <= 1; side += 2)
        for (int i = 0; i <= 10; i++)
        {
            float a = Pi * ((side < 0 ? 1 : 1.5f) + i * .05f);
            float x = side * 50.5f + 4 * Mathf.Cos(a);
            float z = -61.5f + 4 * Mathf.Sin(a);
            part.Next(Rail(x, z, a, Mathf.Min(42, 6 + .28125f * (64 - z))));
        }
        part.Next(Rail(54.5f, 62, 0, 6.56f));
        part.Next(Rail(54.5f, 63.45f, 0, 6));
        part.Next(Rail(54.5f, 63.84f, 0, 6, .16f));
        part.Next(Rail(54.5f, 64, 0, 6, .55f));
        part.Cap(true);
    }

    // Tangent angle rises from the horizontal toward +Y, with distance
    // measured back from the basket along -Z.
    static Vector3[] Neck(float d, float height, float angle, float w, float h, float r)
    {
        float a = angle * Mathf.Deg2Rad;
        return Round(new Vector3(0, height, -d), -X, Y * Mathf.Cos(a) + Z * Mathf.Sin(a), w, h, r, 8);
    }

    static void Handle(Part part)
    {
        // Broad load-bearing saddle and narrow, arched neck.
        part.Start(Neck(65.5f, 22, 0, 33, 17.5f, 7));
        part.Cap(false);
        part.Next(Neck(68, 22.5f, 6, 33, 17, 7));
        part.Next(Neck(73, 25, 19, 29, 15.5f, 7));
        part.Next(Neck(79, 31, 32, 23, 12, 7));
        part.Next(Neck(85, 39, 45, 17, 9, 6.5f));
        part.Next(Neck(91, 48, 54, 13.5f, 7, 5.5f));
        part.Next(Neck(100, 62, 57, 12.5f, 6.5f, 5));
        part.Next(Neck(108, 74, 56, 12.5f, 6.5f, 5));
        part.Next(Neck(111, 78.4f, 55, 12.75f, 6.75f, 5.3f));
        part.Next(Neck(112, 79.8f, 54, 13, 7, 5.5f), 1);
        part.Next(Neck(113, 81.2f, 54, 13.1f, 7.1f, 5.6f), 1);
        part.Next(Neck(114, 82.6f, 54, 13.1f, 7.1f, 5.6f), 2);
        part.Next(Neck(118, 88.2f, 53, 13.6f, 7.6f, 6), 1);
        part.Next(Neck(128, 101, 49, 14.1f, 8.1f, 6.5f), 1);
        part.Next(Neck(139, 112, 42, 14.3f, 8.3f, 6.7f), 1);
        part.Next(Neck(151, 121.8f, 35, 14.25f, 8.25f, 6.7f), 1);
        part.Next(Neck(164, 130, 28, 14, 8, 6.6f), 1);
        part.Next(Neck(177, 136.1f, 21, 13.8f, 7.8f, 6.4f), 1);
        part.Next(Neck(190, 140.4f, 14, 14, 7.8f, 6.3f), 1);
        part.Next(Neck(201, 142.5f, 6, 14.65f, 7.6f, 6), 1);
        part.Next(Neck(208, 143, 1, 15, 7.5f, 6), 1);
        part.Next(Neck(211, 143, 0, 15, 7.5f, 6), 1);
        HangingEye(part);

        // Small raised thumb ribs are moulded around the saddle of the grip.
        foreach (var rib in new[] {
            new Vector3(128, 101, 49), new Vector3(133.5f, 106.8f, 45),
            new Vector3(139, 112, 42), new Vector3(145, 117.2f, 39),
            new Vector3(151, 121.8f, 35), new Vector3(157.5f, 126.2f, 32),
            new Vector3(164, 130, 28)
        })
        {
            float a = rib.z * Mathf.Deg2Rad;
            Vector3 tangent = Y * Mathf.Sin(a) - Z * Mathf.Cos(a);
            Vector3 normal = Y * Mathf.Cos(a) + Z * Mathf.Sin(a);
            var center = new Vector3(0, rib.y, -rib.x);
            Vector3[] Rib(float h, float r) =>
                Round(center + normal * h, X, tangent, 6 + r, r, r * .99f, 5);
            part.Start(Rib(7.45f, .92f));
            part.Next(Rib(8.4f, .92f), 2);
            part.Next(Rib(8.85f, .71f), 2);
            part.Next(Rib(9.1f, .29f), 2);
            part.Cap(true, 2);
        }
    }

    static void HangingEye(Part part)
    {
        // End the grip in a half-round D. The hole is a through-bore with
        // rolled edges on both faces, not a dark disc laid over the surface.
        const int front = 16, side = 8, arc = 32;
        Vector3[] Loop(float y, float radius, bool bore)
        {
            var ring = new Vector3[front + 2 * side + arc];
            float r = bore ? 9 : radius;
            for (int i = 0; i < ring.Length; i++)
            {
                Vector3 v;
                if (i < front)
                    v = new Vector3(r * (1 - 2f * i / front), 0, 8);
                else if (i < front + side)
                    v = new Vector3(-r, 0, 8 * (1 - (i - front) / (float)side));
                else if (i < front + side + arc)
                {
                    float a = Pi * (1 + (i - front - side) / (float)arc);
                    v = r * new Vector3(Mathf.Cos(a), 0, Mathf.Sin(a));
                }
                else
                    v = new Vector3(r, 0, 8 * (i - front - side - arc) / (float)side);
                if (bore) v = radius * v.normalized;
                ring[i] = new Vector3(0, 143 + y, -219) + v;
            }
            return ring;
        }
        part.Start(Loop(-7.5f, 9, false));
        part.Next(Loop(-7.5f, 6.8f, true), 1);
        part.Next(Loop(-7.2f, 5.9f, true), 2);
        part.Next(Loop(-6.5f, 5.35f, true), 2);
        part.Next(Loop(-5.8f, 5.2f, true), 2);
        part.Next(Loop(5.8f, 5.2f, true), 2);
        part.Next(Loop(6.5f, 5.35f, true), 2);
        part.Next(Loop(7.2f, 5.9f, true), 2);
        part.Next(Loop(7.5f, 6.8f, true), 2);
        part.Next(Loop(7.5f, 9, false), 1);
        for (int i = 1; i <= 8; i++)
        {
            float a = i * Pi / 16;
            part.Next(Loop(1.5f + 6 * Mathf.Cos(a), 9 + 6 * Mathf.Sin(a), false), 1, front);
        }
        for (int i = 0; i < 8; i++)
        {
            float a = i * Pi / 16;
            part.Next(Loop(-1.5f - 6 * Mathf.Sin(a), 9 + 6 * Mathf.Cos(a), false), 1, front);
        }
        part.Close(1, front);
    }

    /// <summary>Release the unique procedural assets returned by Tray or Scoop.</summary>
    public static void Dispose(GameObject go)
    {
        if (!go) return;
        var filter = go.GetComponent<MeshFilter>();
        var renderer = go.GetComponent<MeshRenderer>();
        if (filter && filter.sharedMesh) UnityEngine.Object.Destroy(filter.sharedMesh);
        if (renderer)
            foreach (var resin in renderer.sharedMaterials)
                if (resin) UnityEngine.Object.Destroy(resin);
        UnityEngine.Object.Destroy(go);
    }
}
