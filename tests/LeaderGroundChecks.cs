using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void LeaderGroundChecks()
    {
        using var doc = GameData.Read<JsonDocument>("res://tests/fixtures/ground-items.json");
        var root = doc.RootElement;
        var table = GameData.Read<OriginalItemData>("res://data/original_items.json").Items;
        var rules = new OriginalItemRules(i => table[i].Handler, i => Convert.FromHexString(table[i].StaticHex));
        var m = new AllocMemory { First = new uint[3], End = new uint[3], Hint = new uint[3] };
        var world = new ItemTestWorld { GroundPool = m, TemplateLayers = new byte[30] };
        m.Size[0] = new byte[30]; m.Hp[0] = new byte[30];
        m.Frame[0] = new ushort[30]; m.Script[0] = new uint[30];
        foreach (var prop in root.GetProperty("templates").EnumerateObject())
        {
            int t = int.Parse(prop.Name);
            var a = prop.Value;
            m.Size[0][t] = a[0].GetByte(); m.Hp[0][t] = a[1].GetByte();
            m.Frame[0][t] = a[2].GetUInt16(); m.Script[0][t] = a[3].GetUInt32();
            world.TemplateLayers[t] = a[4].GetByte();
        }
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/leader-ground.json");
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        byte[] ds = new byte[0x50000];
        void Put(int at, int value) => System.Buffers.Binary.BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(at), value);
        ds[0x6c6] = 3;
        ds[0x1972] = 1;
        new byte[] { 1, 0, 2, 255 }.CopyTo(ds, 0x1cb5);
        int cases = 0, created = 0;
        for (byte owner = 0; owner < 3; owner++)
        for (byte item = 0; item < 36; item++)
        foreach (int filled in new[] { 0, 1309, 1310 })
        {
            ds[0x40003] = owner;
            Put(0x40004, 0x2345);
            Put(0x40008, 0x7ff);
            Put(0x1cad, 1);
            for (byte p = 0; p < 3; p++) ds[0x1ccb+22*p] = p;
            m.First[owner] = m.PoolBase;
            m.End[owner] = (uint)(filled*50);
            m.Hint[owner] = 0;
            Array.Clear(m.Pool);
            for (uint pos = 0; pos < m.End[owner]; pos += 50)
            {
                m.Pool[pos+14] = 2;
                m.Put(m.PoolBase+pos+16, 50);
            }
            byte[] inventory = world.Inventory(owner);
            Array.Clear(inventory);
            if (filled == 0)
                for (int i = 0; i < 20; i++) inventory[i] = (byte)((item+i) % 36);
            else
            {
                inventory[0] = item;
                inventory[1] = 4;
            }
            OriginalMissionRules.LeaderContinuation(ds, 0x40000, rules, world);
            digest.AppendData(inventory);
            digest.AppendData(BitConverter.GetBytes(m.End[owner]));
            digest.AppendData(BitConverter.GetBytes(m.Hint[owner]));
            digest.AppendData(m.Pool, 0, 65536);
            digest.AppendData(ds, 0x1ccb+22*owner, 1);
            created += (int)(m.End[owner]/50) - filled;
            cases++;
        }
        Check(cases == fixture.RootElement.GetProperty("cases").GetInt32() &&
            created == fixture.RootElement.GetProperty("created").GetInt32() &&
            Convert.ToHexStringLower(digest.GetHashAndReset()) == fixture.RootElement.GetProperty("sha256").GetString(),
            "Leader drops through A758 and ARMY__00.WRK");
    }
}
