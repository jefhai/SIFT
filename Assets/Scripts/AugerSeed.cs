using System;
using UnityEngine;

// Mirrored by auger-seed.js. Distances are in micrometres until the final
// conversion to metres. The two RNG streams never touch Unity's global state.
internal static class AugerSeed {
    internal static readonly Quaternion Tilt=Quaternion.AngleAxis(-10f,Vector3.forward);
    internal static readonly Vector3 Lift=Vector3.up*.0308f;
    static readonly int[] radii = {800, 1000, 1200, 1400, 1600};

    static uint Next(ref uint seed) {
        seed ^= seed << 13;
        seed ^= seed >> 17;
        seed ^= seed << 5;
        return seed;
    }

    public static Vector4[] Create(int count, float[] weights) {
        if (count < 1 || count > 300000 || weights == null || weights.Length != 5)
            throw new ArgumentException("Invalid auger charge");
        double total = 0;
        foreach (var w in weights) {
            if (w < 0 || float.IsNaN(w) || float.IsInfinity(w))
                throw new ArgumentException("Invalid grain weight");
            total += w;
        }
        if (!(total > 0)) throw new ArgumentException("Choose at least one grain size");
        var sizes = new ushort[count];
        double sum = 0;
        int start = 0, r = 0;
        for (int i = 0; i < 5; i++) {
            sum += weights[i];
            int end = (int)Math.Floor(count * sum / total + .5);
            if (end > start) r = radii[i];
            while (start < end) sizes[start++] = (ushort)radii[i];
        }
        uint rng = 0x52494654;
        for (int i = count - 1; i > 0; i--) {
            int j = (int)(Next(ref rng) % (uint)(i + 1));
            ushort tmp = sizes[i];
            sizes[i] = sizes[j];
            sizes[j] = tmp;
        }

        // ABAB close packing with 4 micrometres of clearance for rounding.
        int dx = 2 * r + 4, dz = (int)Math.Ceiling(dx * Math.Sqrt(.75));
        int dy = (int)Math.Ceiling(dx * Math.Sqrt(2.0 / 3));
        int wallX = 180000 - r, wallZ = 125000 - r;
        int corner = (30000 - r) * (30000 - r);
        long blade = 25L * (31920 + r) * (31920 + r), tube = 25L * (38100 + r) * (38100 + r);
        var bins = new int[2048];
        var points = new Vector4[count];

        // The first pass counts lattice sites by height under a rough cone.
        // The second pass visits the lowest sites in deterministic order.
        void Visit(int limit, int atLimit) {
            uint jitter = 0x1138a9bf;
            int n = 0;
            for (int layer = 0, y = r; y <= 116000 - r; y += dy, layer++) {
                if (limit >= 0 && y > limit * 250 + 250) break;
                for (int row = 0, z = -wallZ + (layer & 1) * (dz / 3); z <= wallZ; z += dz, row++) {
                    long zz = (long)z * z;
                    int edgeZ = Math.Max(0, Math.Abs(z) - 95000);
                    for (int x = -wallX + ((row + layer) & 1) * (dx / 2); x <= wallX; x += dx) {
                        int edgeX = Math.Max(0, Math.Abs(x) - 150000);
                        if (edgeX * edgeX + edgeZ * edgeZ > corner) continue;
                        int along = 4 * (x + 55000) + 3 * (y - 25500);
                        if (along >= -5 * r) {
                            long side = 3 * (x + 55000) - 4 * (y - 25500);
                            if (side * side + 25 * zz <= (along >= 5 * (10000 - r) ? tube : blade)) continue;
                        }
                        double h = y + .85 * Math.Sqrt((x + 65000L) * (x + 65000L) + zz) + (Next(ref jitter) & 2047);
                        int rank = (int)(h / 250);
                        if (limit < 0) { bins[rank]++; continue; }
                        if (rank > limit || (rank == limit && atLimit-- <= 0)) continue;
                        var world=Tilt*new Vector3(x/1e6f,y/1e6f,z/1e6f)+Lift;
                        points[n]=new Vector4(world.x,world.y,world.z,sizes[n]/1e6f);
                        if (++n == count) return;
                    }
                }
            }
        }

        Visit(-1, 0);
        int left = count;
        for (int i = 0; i < bins.Length; i++) {
            if (bins[i] >= left) {
                Visit(i, left);
                return points;
            }
            left -= bins[i];
        }
        throw new ArgumentException("Auger basin capacity exceeded");
    }
}
