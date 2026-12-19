using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void LeaderStepChecks()
    {
        ReplayLeaderStep(false);
        ReplayLeaderStep(true);
    }

    private void ReplayLeaderStep(bool finish)
    {
        using var fixture = GameData.Read<JsonDocument>(finish
            ? "res://tests/fixtures/leader-release.json" : "res://tests/fixtures/leader-step.json");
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
        var pool = new AllocMemory { PoolBase = 0x3ff80 };
        pool.Flags[2] = new uint[21];
        pool.Flags[2][20] = 0x200f00;
        pool.First[1] = pool.PoolBase+64;
        pool.Hint[1] = 64;
        pool.Put(pool.PoolBase+64+16, 64);
        byte[] stats = new byte[2*0x1a35];
        const int losses = 0x1a35 + 0x19f9;
        int events = 0, drops = 0, voices = 0, clears = 0;
        void Refresh()
        {
            // The live template 2 satisfies 1ECA0 and all inventory slots are empty.
            if ((ds[obj+46] & 31) == 0) ds[obj+15] &= 0xcf;
        }
        foreach (byte hp in new byte[] { 0, 244, 245, 255 })
        for (byte kind = 0; kind < (finish ? 8 : 4); kind++)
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
            ds[obj+23] = (byte)(((kind & 3) << 3) | (kind >= 4 ? 128 : 0));
            ds[obj+25] = hp;
            ds[obj+37] = facing;
            Put(cell, 65536);
            Put(0x1cad, 300);
            ds[0x1ccb] = (byte)(lost ? 255 : 0);
            ds[0x1ce1] = 1;
            if (finish)
            {
                Put(obj+16, 64);
                pool.End[1] = 192;
                stats.AsSpan(losses, 4).Clear();
            }
            for (int step = 0; step < (finish ? 32 : 6); step++)
            {
                var world = new DeathProbe((byte)(lost ? 2 : 1));
                uint? voice = OriginalMissionRules.DeadLeaderStep(ds, obj, template, world, Refresh, (_, _, _) => drops++);
                if (voice == 2) voices++;
                if (finish && world.Calls.SequenceEqual(new[] { "[\"98DB\"]" }))
                {
                    ds.AsSpan(obj, 64).CopyTo(pool.Pool.AsSpan(128));
                    OriginalPoolRelease.Remove(pool, 128, stats);
                }
                else if (world.Calls.Count > 0)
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
                if (finish)
                {
                    digest.AppendData(BitConverter.GetBytes(pool.End[1]));
                    digest.AppendData(stats, losses, 4);
                    if (pool.End[1] == 128) break;
                }
            }
        }
        Check(events == root.GetProperty("events").GetInt32() &&
            drops == root.GetProperty("drops").GetInt32() && voices == root.GetProperty("voices").GetInt32() &&
            clears == root.GetProperty("clears").GetInt32() &&
            Convert.ToHexStringLower(digest.GetHashAndReset()) == root.GetProperty("sha256").GetString(),
            "Leader death from WRK 10F1");
    }
}
