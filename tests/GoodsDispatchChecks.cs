using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void GoodsDispatchChecks()
    {
        using var doc = GameData.Read<JsonDocument>("res://tests/fixtures/goods-dispatch.json");
        var root = doc.RootElement;
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        void Result((byte Al, bool Zf) result) =>
            digest.AppendData(new byte[] { result.Al, (byte)(result.Zf ? 1 : 0) });
        int index = 0;
        foreach (var spec in root.GetProperty("receivers").EnumerateArray())
        {
            byte army = spec[0].GetByte(), kind = spec[1].GetByte();
            for (int i = 0; i < 516; i++)
            {
                var r = new byte[80];
                r[0] = army; r[14] = kind; r[20] = 0x93; r[37] = 17; r[49] = (byte)((i>>8)&1);
                r[25] = i < 512 ? (byte)1 : new byte[] { 0, 127, 128, 255 }[i-512];
                var log = new List<byte>();
                var world = new UnitScriptReplay(0, [77], log);
                uint address = 0;
                Result(OriginalGoodsDispatch.Grant(world, r, (byte)i, (a, t) =>
                    (0x40000u, spec[2].GetUInt32(), spec[3].GetUInt32()), ref address));
                digest.AppendData(r);
                digest.AppendData(BitConverter.GetBytes(address));
                digest.AppendData(log.ToArray());
            }
            Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == root.GetProperty("hashes")[index++].GetString(),
                $"123D3 army {army} template {kind}");
        }
        index = 0;
        var rules = new OriginalItemRules(item => item switch
        {
            1 => "11EB0", 2 => "11ECB", 5 => "11F5B", 24 or 26 => "11EFF", _ => ""
        });
        foreach (byte item in new byte[] { 0, 1, 2, 5, 24, 26 })
        {
            for (int i = 0; i < 88; i++)
            {
                int owner = 6+i%2;
                var world = new ItemTestWorld
                {
                    PlayerOwner = 6, ParticipantCount = 8, Stats = new uint[16],
                    Participants = Enumerable.Range(0, 8).Select(_ => new byte[245]).ToArray(),
                    Inventories = Enumerable.Range(0, 8).Select(_ => new byte[20]).ToArray()
                };
                var slots = world.Inventory(owner);
                Array.Fill(slots, (byte)5);
                if (i/2%22 < 20) slots[i/2%22] = 0;
                if (i >= 44) slots[7] = 25;
                var window = new OriginalInventoryWindow();
                Result(rules.Pickup(world, item, owner, window));
                slots.CopyTo(world.Participants[owner], 0xcd);
                digest.AppendData(world.Participants[owner]);
                digest.AppendData(BitConverter.GetBytes(world.Stats[owner*2]));
                digest.AppendData(BitConverter.GetBytes(world.Stats[owner*2+1]));
                digest.AppendData(window.Ds.AsSpan(0, 20));
                int end = BitConverter.ToInt32(window.Ds, 0xdce);
                digest.AppendData(window.Ds.AsSpan(0x7f2, end-0x7f2));
                for (int j = 0; j < world.Log.Count; j += 2)
                {
                    if (world.Log[j] != 'S') throw new InvalidOperationException();
                    digest.AppendData(BitConverter.GetBytes((uint)world.Log[j+1]));
                    digest.AppendData(BitConverter.GetBytes(0x101));
                }
            }
            Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == root.GetProperty("inventory")[index++].GetString(),
                $"1243A item {item} with local panel and sound");
        }
    }
}
