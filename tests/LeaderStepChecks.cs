using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void LeaderStepChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/leader-step.json");
        var root = fixture.RootElement;
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        byte[] ds = new byte[0x60000], template = new byte[171];
        Convert.FromHexString(root.GetProperty("frames").GetString()!).CopyTo(template, 72);
        void Put(int at, int value) => BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(at), value);
        BinaryPrimitives.WriteInt32LittleEndian(template.AsSpan(64), 0x200f00);
        template[0xa7] = 2;
        ds[0x6c6] = 2;
        ds[0x1972] = 1;
        new byte[] { 1, 0, 255 }.CopyTo(ds, 0x1cb5);
        const int obj = 0x40000, cell = 0x50000 + 98*4;
        int events = 0, drops = 0, voices = 0, clears = 0;
        void Refresh()
        {
            // The live template 2 satisfies 1ECA0 and all inventory slots are empty.
            if ((ds[obj+46] & 31) == 0) ds[obj+15] &= 0xcf;
        }
        foreach (byte hp in new byte[] { 0, 244, 245, 255 })
        for (byte kind = 0; kind < 4; kind++)
        for (byte facing = 0; facing < 8; facing++)
        foreach (bool lost in new[] { false, true })
        {
            ds.AsSpan(obj,64).Clear();
            ds[obj] = 2;
            ds[obj+3] = 1;
            Put(obj+4, 80);
            Put(obj+8, 112);
            ds[obj+14] = 20;
            ds[obj+15] = 0x37;
            ds[obj+23] = (byte)(kind << 3);
            ds[obj+25] = hp;
            ds[obj+37] = facing;
            Put(cell, 65536);
            Put(0x1cad, 300);
            ds[0x1ccb] = (byte)(lost ? 255 : 0);
            ds[0x1ce1] = 1;
            for (int step = 0; step < 6; step++)
            {
                var world = new DeathProbe(0);
                uint? voice = OriginalMissionRules.DeadLeaderStep(ds, obj, template, world, Refresh, (_, _, _) => drops++);
                if (voice == 2) voices++;
                if (world.Calls.Count > 0)
                {
                    Check(world.Calls.SequenceEqual(new[] { "[\"9A8E\"]", "[\"43B0\", 0]" }), "Leader occupancy");
                    Put(cell, 0);
                    clears++;
                }
                digest.AppendData(ds, obj, 64);
                digest.AppendData(ds, cell, 4);
                digest.AppendData(ds, 0x1cad, 4);
                digest.AppendData(ds, 0x1ce1, 1);
                events++;
            }
        }
        Check(events == root.GetProperty("events").GetInt32() &&
            drops == root.GetProperty("drops").GetInt32() && voices == root.GetProperty("voices").GetInt32() &&
            clears == root.GetProperty("clears").GetInt32() &&
            Convert.ToHexStringLower(digest.GetHashAndReset()) == root.GetProperty("sha256").GetString(),
            "Leader death from WRK 10F1");
    }
}
