using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void ItemOrderChecks()
    {
        ReplayItemOrder(false);
        ReplayItemOrder(true);
    }

    private void ReplayItemOrder(bool hover)
    {
        using var fixture = GameData.Read<JsonDocument>(hover
            ? "res://tests/fixtures/item-hover.json" : "res://tests/fixtures/item-order.json");
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        byte[] ds = new byte[0x60000];
        void Put(int at, int value) => BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(at), value);
        if (hover)
        {
            Put(0x18da, 0x50100);
            Put(0x18d6, 0x50200);
            Put(0x18d2, 0x50300);
            Put(0x18ce, 0x50400);
            Put(0x18ee, 0x50500);
            Put(0x18fe, 0x50600);
            Put(0x6ce, 0x41000);
            Put(0x194d, 16);
            Put(0x1951, 16);
            ds[0x42345+25] = ds[0x42345+32] = ds[0x1ca8] = 1;
            ds[0x1971] = 255;
        }
        (int,int)[] regions = [(2,12), (18,1), (0x1946,4), (0x1965,4), (0x19c2,1), (0x1a1b,1)];
        int cases = 0, sounds = 0, calls = 0;
        foreach (byte mode in new byte[] { 12, 13 })
        foreach (byte owner in new byte[] { 0, 3, 7 })
        foreach (int slot in new[] { 0, 19, 20 })
        foreach (int flags in new[] { -1, 0, 8, 255 })
        foreach (byte buttons in new byte[] { 0, 1, 8, 9, 16, 25 })
        foreach (ushort key in new ushort[] { 0, 1, 257 })
        {
            byte item = (byte)(37 + owner);
            int entry = 0x4191 + 25*item;
            ds.AsSpan(entry, 25).Fill(0xa5);
            ds[0x4190] = item;
            ds[2] = mode;
            ds[3] = 7;
            ds[4] = buttons;
            Put(5, flags < 0 ? 0 : 0x42345);
            Put(9, 0x56789);
            ds[13] = unchecked((byte)flags);
            ds[18] = mode;
            Put(0x1946, 0);
            Put(0x1965, 0);
            Put(0x1955, 0x12345);
            Put(0x1959, 0xfff);
            ds[0x1972] = owner;
            ds[0x19c2] = 0;
            ds[0x1a1b] = 0x42;
            ds[0x1c89] = (byte)(owner == 0 ? 0 : 1);
            BinaryPrimitives.WriteUInt16LittleEndian(ds.AsSpan(0x1c35), key);
            Put(0x6aa, 0x30000);
            int inventory = 0x97a + 245*owner + 0xcd;
            ds.AsSpan(inventory, 21).Clear();
            ds[inventory+slot] = item;
            if (hover)
            {
                ds[0x194b] = (byte)(buttons >> 3);
                ds[0x50100] = flags == -1 ? (byte)255 : (byte)0;
                Put(0x50200, flags == 0 ? 0 : 0x12345);
                Put(0x41040, (flags == 8 ? 0x8000 : 0) | (slot == 0 ? 4 : slot == 19 ? 0x10000 : 0));
            }
            void Invoke(int at, byte action)
            {
                Check(at == entry && action == 3, "Item callback");
                calls++;
            }
            int sound = hover
                ? OriginalPointerCommands.HoverItemOrder(ds, 0x30123, Invoke)
                : OriginalPointerCommands.ItemOrder(ds, 0xabcd, 0x30123, Invoke);
            if (sound != 0) { Check(sound == 4, "Item order sound"); sounds++; }
            foreach (var (at,size) in regions) digest.AppendData(ds, at, size);
            digest.AppendData(ds, entry+15, 10);
            cases++;
        }
        Check(cases == fixture.RootElement.GetProperty("cases").GetInt32() &&
            calls == fixture.RootElement.GetProperty("calls").GetInt32() &&
            sounds == fixture.RootElement.GetProperty("sounds").GetInt32() &&
            Convert.ToHexStringLower(digest.GetHashAndReset()) == fixture.RootElement.GetProperty("sha256").GetString(),
            "Item orders 55E0 and 5679");
    }
}
