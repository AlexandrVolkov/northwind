using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void GroundItemChecks()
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
        using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        int visits = 0;
        for (byte item = 0; item < 36; item++)
        for (byte slot = 0; slot < 20; slot++)
        {
            int owner = slot%3;
            var inventory = world.Inventory(owner);
            Array.Clear(inventory);
            inventory[slot] = item;
            m.First[owner] = m.PoolBase;
            m.Hint[owner] = 0;
            m.End[owner] = slot == 19 ? 65500u : 0;
            if (slot == 19)
            {
                Array.Clear(m.Pool);
                for (uint p = 0; p < 65500; p += 50)
                {
                    m.Pool[p+14] = 2;
                    m.Put(m.PoolBase+p+16, 50);
                }
            }
            rules.DropAll(world, owner, item, (byte)(255-slot));
            hash.AppendData(inventory);
            hash.AppendData(BitConverter.GetBytes(m.End[owner]));
            if (table[item].Class == 0 || slot == 19) continue;
            var record = m.Pool.AsSpan(0, 50);
            hash.AppendData(record);
            hash.AppendData(new byte[] { OriginalObjectScripts.TakeGroundItem(record) });
            hash.AppendData(record);
            visits++;
        }
        Check(visits == root.GetProperty("visits").GetInt32(), "Ground visits");
        Check(Convert.ToHexStringLower(hash.GetHashAndReset()) == root.GetProperty("sha256").GetString(), "Ground records");
    }
}
