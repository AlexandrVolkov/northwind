using Northwind;
using System.Security.Cryptography;
using System.Text.Json;

public partial class TestRunner
{
    private void OccupiedRouteChecks()
    {
        using var doc = GameData.Read<JsonDocument>("res://tests/fixtures/occupied-routes.json");
        var search = new OriginalRouteSearch();
        var objects = new Dictionary<uint, MovementObject>();
        for (byte k = 1; k <= 9; k++)
        {
            byte[] r = new byte[54], t = new byte[171];
            r[0] = 2;
            r[3] = k == 5 ? (byte)2 : (byte)1;
            r[14] = k;
            if (k == 1) r[20] = 64;
            if (k == 2) { r[45] = 32; r[37] = 6; }
            if (k >= 4) t[64] = 8;
            if (k >= 6)
            {
                r[25] = k switch { 6 => 11, 7 => 10, 8 => 128, _ => 30 };
                t[64] = 2;
                t[70] = 10;
                t[63] = k == 9 ? (byte)9 : (byte)10;
            }
            objects[64u*k] = new(r, t);
        }
        var mover = new byte[171];
        mover[0x3f] = 10;
        mover[0x58] = 8;
        var terrain = new uint[120];
        var properties = new byte[16];
        properties[8] = 1;
        int index = 0;
        foreach (var c in doc.RootElement.EnumerateArray())
        {
            mover[3] = c[0].GetByte();
            mover[4] = c[1].GetByte();
            var occupancy = Enumerable.Repeat(256u, 360).ToArray();
            var grid = Convert.FromHexString(c[3].GetString()!);
            for (int k = 0; k < grid.Length; k++) occupancy[120+k] = 64u * grid[k];
            if (c.GetArrayLength() == 8)
            {
                terrain = Convert.FromHexString(c[6].GetString()!).Select(b => (uint)b).ToArray();
                var support = Convert.FromHexString(c[7].GetString()!);
                for (int k = 0; k < support.Length; k++) occupancy[k] = 64u * support[k];
            }
            RouteCell start = new(0, 4), target = new(10, c[2].GetByte());
            var trace = new List<byte>();
            bool Probe(byte x, byte y, byte d)
            {
                trace.Add(x); trace.Add(y); trace.Add(d);
                return OriginalMovementAdmission.ProbeArea(12, 10, terrain, properties, occupancy,
                    mover, 1, x, y, d, 4, reference => objects[reference]).Code != 255;
            }
            var route = search.Find(12, 10, mover[3], mover[4], start, target, Probe);
            using var data = new MemoryStream();
            using var writer = new BinaryWriter(data);
            writer.Write(route.Found);
            writer.Write((ushort)route.Directions.Length);
            writer.Write(route.Directions);
            writer.Write(route.SearchEnd.X);
            writer.Write(route.SearchEnd.Y);
            writer.Write(trace.Count/3);
            writer.Write(trace.ToArray());
            Check(Convert.ToHexStringLower(SHA256.HashData(data.ToArray())) == c[5].GetString(),
                $"Occupied route {index} native probe order");
            var integrated = search.FindWithAdmission(12, 10, terrain, properties, occupancy, mover, 1, 4,
                reference => objects[reference], start, target);
            Check(integrated.Found == route.Found && integrated.SearchEnd == route.SearchEnd &&
                Convert.ToHexStringLower(integrated.Directions) == c[4].GetString(), $"Occupied route {index++} admission");
        }
        Check(index == 240, "All occupied routes checked");
    }
}
