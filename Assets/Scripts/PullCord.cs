using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

/// <summary>A camera-mounted pull switch. All input and spring motion are driven by Tick.</summary>
internal sealed class PullCord : IDisposable
{
    const float Travel = .11f;
    const float FireAt = .70f;
    readonly Color rest, hot;
    readonly bool festive;
    readonly Camera camera;
    readonly GameObject body;
    readonly Material frame;
    bool grabbed, fired;
    Vector2 start;
    float height, size, holdTime, startPull, startAngle, maxDrag;
    float pull, velocity, angle, spin, light;

    public Vector2 HandlePixel { get; private set; }
    public float Progress => Mathf.Clamp01(pull);
    public bool Hovered { get; private set; }

    public PullCord(Camera camera, bool festive = false)
    {
        this.camera = camera;
        this.festive = festive;
        rest = festive ? new Color32(26, 191, 91, 255) : new Color32(244, 68, 27, 255);
        hot = festive ? new Color32(87, 252, 133, 255) : new Color32(255, 127, 40, 255);
        var shader = Resources.Load<Shader>("Polymer");
        Material Finish(string label, int rgb, float gloss)
        {
            var mat = new Material(shader) { name = label };
            mat.color = new Color32((byte)(rgb >> 16), (byte)(rgb >> 8), (byte)rgb, 255);
            mat.SetFloat("_Glossiness", gloss);
            return mat;
        }
        frame = Finish(festive ? "Pine green" : "Signal vermilion", 0, .68f);
        frame.color = rest;
        var parts = new[] {
            frame, Finish("Grip rubber", 0x232e33, .19f), Finish("Raised ribs", 0x3e4a4d, .27f),
            Finish("Brushed ferrule", 0xa3b3b9, .9f), Finish("Ivory", 0xffedc6, .26f),
            Finish("Flax", 0xdfbd8a, .21f), Finish("Cord core", 0x97724c, .13f)
        };
        body = new GameObject(festive ? "Festive release • braided pull cord" : "Cat release • braided pull cord");
        body.transform.SetParent(camera.transform, false);
        body.AddComponent<MeshFilter>().sharedMesh = new Mould(parts.Length).Build();
        var renderer = body.AddComponent<MeshRenderer>();
        renderer.sharedMaterials = parts;
        renderer.shadowCastingMode = ShadowCastingMode.Off;
        renderer.receiveShadows = false;
        Pose();
    }

    void Pose()
    {
        Rect r = camera.pixelRect;
        height = Mathf.Max(1, r.height);
        // Keep a separate lane for each switch even with both swung inwards.
        // Each half-hitbox takes .074 of the design size and sway uses at most .022.
        size = Mathf.Min(height, 2.25f * r.width);
        float right = r.xMax - Mathf.Max(.10f * r.width, .105f * size);
        float gap = Mathf.Max(.13f * r.width, .205f * size);
        float restDrop = festive ? .205f : (gap < .07f * height ? .36f : .34f);
        float drop = (restDrop + Travel * pull) * height;
        float sway = Mathf.Clamp(Mathf.Sin(angle) * drop, -.022f * size, .022f * size);
        float tilt = Mathf.Asin(sway / drop);
        HandlePixel = new Vector2(right - (festive ? gap : 0) + sway,
                                  r.yMax - Mathf.Cos(tilt) * drop);
        float depth = Mathf.Max(.075f, camera.nearClipPlane * 2);
        float scale = 2 * depth * Mathf.Tan(.5f * Mathf.Deg2Rad * camera.fieldOfView);
        var t = body.transform;
        t.position = camera.ScreenToWorldPoint(new Vector3(HandlePixel.x, HandlePixel.y, depth));
        // Keep the braid long enough to pass beyond the screen on narrow windows.
        float transverse = scale * size / height;
        t.localScale = new Vector3(transverse, scale, transverse);
        t.localRotation = Quaternion.AngleAxis(Mathf.Rad2Deg * tilt, Vector3.forward)
                        * Quaternion.AngleAxis(12 + 28 * angle, Vector3.up);
    }

    public bool IsHit(Vector2 mousePixels)
    {
        if (!body || !camera) return false;
        Pose();
        var delta = mousePixels - HandlePixel;
        return Mathf.Abs(delta.x) <= .074f * size
            && Mathf.Abs(delta.y - .006f * height) <= .069f * height;
    }

    public bool Tick(float dt, Vector2 mousePixels, bool pressed, bool down, bool blocked)
    {
        if (!body || !camera) return false;
        bool hit = IsHit(mousePixels);
        if (blocked) grabbed = false;
        if (!blocked && pressed && hit && !grabbed)
        {
            grabbed = true;
            fired = false;
            start = mousePixels;
            startPull = Mathf.Clamp(pull, 0, .25f);
            startAngle = angle;
            holdTime = maxDrag = 0;
        }
        bool trigger = false;
        if (grabbed)
        {
            Vector2 drag = mousePixels - start;
            maxDrag = Mathf.Max(maxDrag, drag.magnitude);
            angle = Mathf.Clamp(startAngle + drag.x / (.5f * height), -.18f, .18f);
            pull = Mathf.Clamp(startPull + .045f - drag.y / (height * Travel), 0, 1);
            velocity = spin = 0;
            bool tap = !down && holdTime <= .24f && maxDrag < Mathf.Max(10, height * .024f);
            if (!fired && (pull >= FireAt || tap))
            {
                fired = trigger = true;
                if (tap) velocity = 30;
            }
            if (!down)
            {
                grabbed = false;
                spin = angle * 1.8f + (fired ? .44f : .08f);
            }
            holdTime += Mathf.Max(0, dt);
        }
        // Separate underdamped return spring and slower lateral sway. Substep
        // to keep the recoil bounded even during an expensive simulation frame.
        float elapsed = Mathf.Clamp(dt, 0, .10f);
        if (!grabbed)
        {
            int substeps = Mathf.Max(1, Mathf.CeilToInt(120 * elapsed));
            float h = elapsed / substeps;
            for (int i = 0; i < substeps; i++)
            {
                velocity -= (355 * pull + 22 * velocity) * h;
                pull += h * velocity;
                spin -= (55 * angle + 4.6f * spin) * h;
                angle += h * spin;
            }
        }
        Hovered = !blocked && (hit || grabbed);
        light = Mathf.MoveTowards(light, Hovered ? 1 : 0, elapsed * 8);
        frame.color = Color.Lerp(rest, hot, .58f * light + .42f * Progress);
        Pose();
        return trigger;
    }

    public void Dispose()
    {
        if (!body) return;
        body.SetActive(false);
        Plastic.Dispose(body);
    }

    // Every surface is swept around a centreline. Units are thousandths of
    // screen height. Shared ring vertices keep the rolled edges continuous.
    sealed class Mould
    {
        const int Red = 0, Grip = 1, Rib = 2, Metal = 3, Cream = 4, Linen = 5, Core = 6;
        const float Tau = 2 * Mathf.PI;
        static readonly Vector3 X = Vector3.right, Y = Vector3.up, Front = Vector3.back;
        readonly List<Vector3> vertices = new List<Vector3>();
        readonly List<int>[] faces;

        public Mould(int count)
        {
            faces = new List<int>[count];
            for (int i = 0; i < count; i++) faces[i] = new List<int>();
        }

        int Ring(Vector3 p, Vector3 u, Vector3 v, int sides)
        {
            int first = vertices.Count;
            for (int j = 0; j < sides; j++)
            {
                float a = Tau * j / sides;
                vertices.Add(.001f * (p + Mathf.Cos(a) * u + Mathf.Sin(a) * v));
            }
            return first;
        }

        void Join(int mat, int a, int b, int n)
        {
            var f = faces[mat];
            for (int j = 0; j < n; j++)
            {
                int k = (j + 1) % n;
                f.Add(a + j); f.Add(a + k); f.Add(b + j);
                f.Add(a + k); f.Add(b + k); f.Add(b + j);
            }
        }

        // Alternate station and radius. The ends of each collar tuck inside
        // the adjoining part so exposed cut edges have no visible open seams.
        void Turn(int mat, Vector3 origin, Vector3 axis, params float[] profile)
        {
            var outward = new Vector3(axis.y, -axis.x, 0);
            int prev = 0;
            for (int i = 0; i < profile.Length; i += 2)
            {
                float r = profile[i + 1];
                int ring = Ring(origin + axis * profile[i], outward * r, Front * r, 24);
                if (i != 0) Join(mat, prev, ring, 24);
                prev = ring;
            }
        }

        void Frame()
        {
            // A continuous D with broad lower corners and tapered shoulders.
            var path = new List<Vector3>();
            void Curve(Vector2 a, Vector2 b, Vector2 c, Vector2 d)
            {
                for (int i = 0; i < 16; i++)
                {
                    float t = i / 16f, s = 1 - t;
                    path.Add(s*s*s*a + 3*s*s*t*b + 3*s*t*t*c + t*t*t*d);
                }
            }
            Curve(new Vector2(-40,-31), new Vector2(-13,-31), new Vector2(13,-31), new Vector2(40,-31));
            Curve(new Vector2(40,-31), new Vector2(54,-31), new Vector2(56,-19), new Vector2(48,-9));
            Curve(new Vector2(48,-9), new Vector2(35,8), new Vector2(18,35), new Vector2(0,35));
            Curve(new Vector2(0,35), new Vector2(-18,35), new Vector2(-35,8), new Vector2(-48,-9));
            Curve(new Vector2(-48,-9), new Vector2(-56,-19), new Vector2(-54,-31), new Vector2(-40,-31));
            int n = path.Count, first = vertices.Count;
            for (int i = 0; i < n; i++)
            {
                var dir = (path[(i+1)%n] - path[(i+n-1)%n]).normalized;
                float thickness = 8.3f + 1.9f * Mathf.SmoothStep(0, 1, (path[i].y - 12) / 23);
                Ring(path[i], new Vector3(dir.y,-dir.x,0) * thickness, 8.5f * Front, 20);
            }
            for (int i = 0; i < n; i++)
                Join(Red, first + 20*i, first + 20*((i+1)%n), 20);

            Vector3 bar = -31 * Y;
            Turn(Grip, bar, X, -38,8, -37,10, -35,11.5f, -32,11.7f, 32,11.7f, 35,11.5f, 37,10, 38,8);
            foreach (int side in new[] {-1, 1})
            {
                Turn(Red, bar + side * 33 * X, X, -1.8f,11, -1.2f,12, 1.2f,12, 1.8f,11);
                for (int j = 0; j < 4; j++)
                    Turn(Rib, bar + side * (13 + j*5) * X, X, -1.5f,11.5f, -.8f,12.6f, .8f,12.6f, 1.5f,11.5f);
                // Recessed ivory direction mark in the clear centre of the grip.
                Vector3 tip = bar + 11.7f * Front - 3 * Y;
                Turn(Cream, tip, (side * 7 * X + 5 * Y).normalized, -.6f,.2f, 0,1.6f, 8,1.6f, 9,.2f);
            }
            Turn(Red, Vector3.zero, Y, 35,11, 40,11, 43,10, 46,9, 47,7);
            Turn(Grip, Vector3.zero, Y, 45,8, 46,9.3f, 49,9.3f, 50,8);
            Turn(Metal, Vector3.zero, Y, 48,7, 49,8.4f, 51,8.4f, 52,7, 58,7, 59,8, 61,8, 62,6);
            Turn(Grip, Vector3.zero, Y, 61,5, 62,6, 65,6, 66,4);
        }

        void Braid()
        {
            Turn(Core, Vector3.zero, Y, 62,3.35f, 510,3.35f);
            // Six plaits. Opposite windings alternate over and under at each crossing.
            for (int strand = 0; strand < 6; strand++)
            {
                int prev = 0, hand = strand < 3 ? 1 : -1;
                for (int j = 0; j <= 360; j++)
                {
                    float y = 63 + 1.24f*j, phase = Tau*y/43;
                    float a = hand*phase + Tau*(strand%3)/3;
                    var radial = new Vector3(Mathf.Cos(a), 0, Mathf.Sin(a));
                    float r = 3.2f + hand * .63f * Mathf.Cos(3*phase);
                    var p = y * Y + r * radial;
                    int next = Ring(p, radial * 1.38f, Vector3.Cross(Y, radial) * 1.85f, 8);
                    if (j > 0) Join(hand > 0 ? Cream : Linen, prev, next, 8);
                    prev = next;
                }
            }
        }

        public Mesh Build()
        {
            Frame();
            Braid();
            var mesh = new Mesh { name = "D pull • flared shoulders and woven cord" };
            mesh.SetVertices(vertices);
            mesh.subMeshCount = faces.Length;
            for (int i = 0; i < faces.Length; i++) mesh.SetTriangles(faces[i], i, false);
            mesh.RecalculateNormals();
            mesh.RecalculateBounds();
            mesh.UploadMeshData(true);
            return mesh;
        }
    }
}
