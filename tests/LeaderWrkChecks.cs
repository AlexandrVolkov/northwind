using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void LeaderWrkChecks()
    {
        var rules = new OriginalDiplomacyRules(GameData.Read<OriginalDiplomacyData>("res://data/original_diplomacy.json"));
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/leader-wrk.json");
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        byte[] ds = new byte[0x50000];
        void Put(int at, int value) => BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(at), value);
        ds[0x6c6] = 4;
        ds[0x1972] = 1;
        int events = 0, drops = 0, defeats = 0;
        byte[] drop = new byte[3];
        void Drop(byte player, byte x, byte y)
        {
            drop[0] = player;
            drop[1] = x;
            drop[2] = y;
            drops++;
        }
        foreach (byte owner in new byte[] { 0, 1, 3 })
        foreach (byte hp in new byte[] { 0, 1, 128, 255 })
        foreach (byte flags in new byte[] { 0, 128 })
        foreach (int timer in new[] { -1, 0, 1, 300 })
        foreach (byte[] order in new byte[][] { [1], [1,0], [3,1,2,0] })
        foreach (int lost in new[] { 0, 5, 13 })
        foreach (byte block in new byte[] { 0, 1 })
        {
            ds[0x40003] = owner;
            Put(0x40004, 0x2345);
            Put(0x40008, 0x7ff);
            ds[0x40017] = flags;
            ds[0x40019] = hp;
            Put(0x1974, owner == 1 ? 0x40000 : 0x41000);
            ds[0x41019] = 1;
            Put(0x1cad, timer);
            order.CopyTo(ds, 0x1cb5);
            ds[0x1cb5+order.Length] = 255;
            for (byte p = 0; p < 4; p++)
                ds[0x1ccb+22*p] = (lost & (1 << p)) != 0 ? (byte)255 : p;
            ds[0x19ea] = block;
            ds[0x1ec6] = 0;
            Array.Clear(drop);
            OriginalMissionRules.LeaderContinuation(ds, 0x40000, Drop);
            digest.AppendData(drop);
            var state = new DiplomacyState(4);
            for (int step = 0; step < 3; step++)
            {
                if (step != 0) OriginalMissionRules.CheckLeader(ds, rules, state, 0);
                digest.AppendData(ds, 0x1974, 4);
                digest.AppendData(ds, 0x1cad, 4);
                digest.AppendData(ds, 0x1ec6, 1);
                for (int p = 0; p < 4; p++) digest.AppendData(ds, 0x1ccb+22*p, 1);
                events++;
            }
            if (ds[0x1ec6] == 2) defeats++;
        }
        Check(events == fixture.RootElement.GetProperty("events").GetInt32() &&
            drops == fixture.RootElement.GetProperty("drops").GetInt32() &&
            defeats == fixture.RootElement.GetProperty("defeats").GetInt32() &&
            Convert.ToHexStringLower(digest.GetHashAndReset()) == fixture.RootElement.GetProperty("sha256").GetString(),
            "Leader continuation 116E through 8A54, 4473 and 44C0");
    }
}
