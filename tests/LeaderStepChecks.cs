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
        ReplayLeaderStep(true, true);
    }

    private void ReplayLeaderStep(bool finish, bool corpse = false)
    {
        using var fixture = GameData.Read<JsonDocument>(corpse ? "res://tests/fixtures/leader-corpse.json" : finish
            ? "res://tests/fixtures/leader-release.json" : "res://tests/fixtures/leader-step.json");
        var root = fixture.RootElement;
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        byte[] ds = new byte[0x60000], template = new byte[171];
        Convert.FromHexString(root.GetProperty("frames").GetString()!).CopyTo(template, 72);
        void Put(int at, int value) => BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(at), value);
        BinaryPrimitives.WriteInt32LittleEndian(template.AsSpan(64), 0x200f00);
        template[0xa7] = 2;
        if (corpse) template.AsSpan(83,4).Fill(1);
        var effects = new EffectMemory { Base = 0xd0000, LimitX = 1024, LimitY = 1024 };
        byte[] random = corpse ? root.GetProperty("random").EnumerateArray().Select(x => x.GetByte()).ToArray() : [];
        int randomAt = 0;
        const int obj = 0x40000, cell = 0x50000 + 98*4;
        void Spawn(byte army, byte type, uint x, uint y)
        {
            var g = new ActionRegs { Eax = army, Ebx = type, Ecx = x, Edx = y };
            OriginalEffectPool.Create(effects, g, [obj, 0, 0], (a, b, c, d, address, f) =>
            {
                var effect = effects.Pool.AsSpan((int)(address-effects.Base), 34);
                if ((byte)a == 0 && (type & 0x7f) == 3) OriginalCorpseRules.CreateBlood(effect);
                else
                {
                    var blood = OriginalCorpseRules.Create(effect, ds.AsSpan(obj,64), false, 0, () => random[randomAt++ & 255]);
                    if (blood is { } point) Spawn(0, 0x83, point.X, point.Y);
                }
            });
        }
        ds[0x6c6] = 2;
        ds[0x1972] = 1;
        new byte[] { 1, 0, 255 }.CopyTo(ds, 0x1cb5);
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
            if (corpse)
            {
                Array.Clear(effects.Pool);
                for (int at = 0; at < 962*34; at += 34) effects.Pool[at] = 255;
                effects.HighWater = effects.Base;
                randomAt = (facing*31+kind*13+hp) & 255;
            }
            for (int step = 0; step < (finish ? 32 : 6); step++)
            {
                var world = new LeaderDeathProbe((byte)(corpse ? (lost ? 3 : 0) : (lost ? 2 : 1)), corpse ? Spawn : null);
                uint? voice = OriginalMissionRules.DeadLeaderStep(ds, obj, template, world, Refresh, (_, _, _) => drops++);
                if (voice == 2) voices++;
                if (finish && world.Calls.Contains("remove"))
                {
                    ds.AsSpan(obj, 64).CopyTo(pool.Pool.AsSpan(128));
                    OriginalPoolRelease.Remove(pool, 128, stats);
                }
                else if (world.Calls.Contains("clear"))
                {
                    Check(world.Calls[0] == "clear", "Leader occupancy");
                    Put(cell, 0);
                    clears++;
                }
                digest.AppendData(ds, obj, 64);
                digest.AppendData(ds, cell, 4);
                digest.AppendData(ds, 0x1cad, 4);
                digest.AppendData(ds, 0x1ce1, 1);
                if (corpse)
                {
                    digest.AppendData(effects.Pool,0,68);
                    digest.AppendData(BitConverter.GetBytes(effects.HighWater));
                    digest.AppendData(new byte[] { (byte)randomAt });
                }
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

    private sealed class LeaderDeathProbe(byte terrain, Action<byte, byte, uint, uint>? spawn) : IDeathWorld
    {
        public List<string> Calls { get; } = [];
        public void ClearOccupancy() => Calls.Add("clear");
        public void Corpse(byte army, byte code, uint x, uint y)
        {
            Calls.Add("corpse");
            spawn?.Invoke(army, code, x, y);
        }
        public void Remove() => Calls.Add("remove");
        public byte TerrainClass() => terrain;
    }
}
