using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void LeaderDropChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/leader-drops.json");
        var table = GameData.Read<OriginalItemData>("res://data/original_items.json").Items;
        var items = new OriginalItemRules(code => table[code].Handler,
            code => Convert.FromHexString(table[code].StaticHex));
        var world = new ItemTestWorld
        {
            TemplateLayers = fixture.RootElement.GetProperty("layers").EnumerateArray().Select(x => x.GetByte()).ToArray()
        };
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        byte[] ds = new byte[0x50000];
        void Put(int at, int value) => BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(at), value);
        ds[0x6c6] = 3;
        ds[0x1972] = 1;
        new byte[] { 1, 0, 2, 255 }.CopyTo(ds, 0x1cb5);
        int cases = 0, requests = 0;
        for (byte owner = 0; owner < 3; owner++)
        for (byte item = 0; item < 36; item++)
        foreach (int slot in new[] { 0, 19, 20 })
        foreach (bool success in new[] { false, true })
        {
            world.Log.Clear();
            world.CreateOk = success;
            ds[0x40003] = owner;
            Put(0x40004, 0x2345);
            Put(0x40008, 0x7ff);
            Put(0x1cad, 1);
            for (byte p = 0; p < 3; p++) ds[0x1ccb+22*p] = p;
            byte[] inventory = world.Inventory(owner);
            Array.Clear(inventory);
            if (slot == 20)
                for (int i = 0; i < 20; i++) inventory[i] = (byte)((item+i) % 36);
            else inventory[slot] = item;
            OriginalMissionRules.LeaderContinuation(ds, 0x40000, items, world);
            digest.AppendData(inventory);
            digest.AppendData(world.Log.ToArray());
            digest.AppendData(ds, 0x1ccb+22*owner, 1);
            requests += world.Log.Count / 13;
            cases++;
        }
        Check(cases == fixture.RootElement.GetProperty("cases").GetInt32() &&
            requests == fixture.RootElement.GetProperty("requests").GetInt32() &&
            Convert.ToHexStringLower(digest.GetHashAndReset()) == fixture.RootElement.GetProperty("sha256").GetString(),
            "WRK leader inventory drop through 12588");
    }
}
