using UnityEngine;
using UnityEngine.Rendering;

// The simulation owns the shared centre/radius buffer. Both renderer passes
// sample it directly, keeping the ball and its shadow on the same GPU frame.
public sealed class ImpactBall : System.IDisposable
{
    readonly GameObject body;
    readonly MeshRenderer renderer;

    public ImpactBall(ComputeBuffer state)
    {
        var iron = new Material(Resources.Load<Shader>("ImpactBall")) { name = "Dark cast iron" };
        iron.SetBuffer("_ImpactBall", state);
        body = new GameObject("Impact ball");
        body.AddComponent<MeshFilter>().sharedMesh = Sphere();
        renderer = body.AddComponent<MeshRenderer>();
        renderer.sharedMaterial = iron;
        renderer.shadowCastingMode = ShadowCastingMode.On;
        renderer.receiveShadows = true;
        renderer.enabled = false;
    }

    public void SetVisible(bool show) => renderer.enabled = show;

    public void Dispose()
    {
        if (!renderer) return;
        renderer.enabled = false;
        Plastic.Dispose(body);
    }

    // UVs are unnecessary. Sample the finish in 3D to avoid a seam and pinching.
    static Mesh Sphere()
    {
        const int columns = 64, rings = 31;
        var vertices = new Vector3[2 + columns * rings];
        var indices = new int[6 * columns * rings];
        int bottom = vertices.Length - 1, cursor = 0;
        vertices[0] = Vector3.up;
        vertices[bottom] = Vector3.down;
        void Triangle(int a, int b, int c)
        {
            indices[cursor++] = a;
            indices[cursor++] = b;
            indices[cursor++] = c;
        }
        for (int row = 0; row < rings; row++)
        {
            float theta = Mathf.PI * (row + 1) / (rings + 1);
            float r = Mathf.Sin(theta), y = Mathf.Cos(theta);
            int start = 1 + row * columns;
            for (int col = 0; col < columns; col++)
            {
                int a = start + col, b = start + (col + 1) % columns;
                float phi = 2 * Mathf.PI * col / columns;
                vertices[a] = new Vector3(r * Mathf.Cos(phi), y, r * Mathf.Sin(phi));
                if (row == 0) Triangle(0, b, a);
                if (row == rings - 1) Triangle(bottom, a, b);
                else
                {
                    Triangle(a, b, a + columns);
                    Triangle(b, b + columns, a + columns);
                }
            }
        }
        var mesh = new Mesh { name = "Unit impact sphere", vertices = vertices, normals = vertices };
        mesh.SetTriangles(indices, 0, false);
        // Unity cannot infer the GPU offset from the identity transform.
        mesh.bounds = new Bounds(Vector3.zero, Vector3.one * 20);
        mesh.UploadMeshData(true);
        return mesh;
    }
}
