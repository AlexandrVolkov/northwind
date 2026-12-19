using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void ObjectOrderChecks()
    {
        ReplayMapOrder(false);
        ReplayMapOrder(true);
    }

    private void ReplayMapOrder(bool movement)
    {
        using var fixture = GameData.Read<JsonDocument>(movement
            ? "res://tests/fixtures/movement-order.json" : "res://tests/fixtures/object-order.json");
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        byte[] ds = new byte[0x60000];
        void Put(int at, int value) => BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(at), value);
        (int,int)[] regions = [(2,12), (18,1), (0x1946,4), (0x1965,4),
            (0x19c0,3), (0x1a1b,1), (0x40000,64), (0x509df,165)];
        int cases = 0, sounds = 0;
        foreach (byte mode in movement ? new byte[] { 1, 4 } : new byte[] { 6, 7, 8 })
        foreach (byte group in new byte[] { 0, 37, 38, 39 })
        foreach (int flags in new[] { -1, 0, 1, 2, 3, 16, 17, 18, 19, 20, 255 })
        foreach (byte buttons in new byte[] { 0, 1, 8, 9, 16, 25 })
        foreach (ushort key in movement ? new ushort[] { 0, 1, 257, 29, 285 } : new ushort[] { 0, 1, 257 })
        {
            ds[2] = mode;
            ds[3] = 7;
            ds[4] = buttons;
            Put(5, flags < 0 ? 0 : 0x42345);
            Put(9, 0x41000);
            ds[13] = unchecked((byte)flags);
            ds[18] = 2;
            Put(0x1946, 0);
            Put(0x1965, 0);
            Put(0x1969, 0x40000);
            Put(0x41040, ((flags & 15) | 0xa0) << 8);
            ds.AsSpan(0x40000, 64).Fill(0xfe);
            ds[0x19c0] = 0x58;
            ds[0x19c2] = 0;
            ds[0x1a1b] = 0x42;
            ds[0x1c87] = group;
            ds[0x1c89] = (byte)(group == 0 ? 0 : 1);
            BinaryPrimitives.WriteUInt16LittleEndian(ds.AsSpan(0x1c35), key);
            Put(0x6aa, 0x30000);
            Put(0xed20, 0x50000);
            ds[0x509df] = 2;
            ds.AsSpan(0x509e0, 164).Fill(0xa5);
            ds[0x509e1] = 37;
            ds[0x50a33] = 38;
            if (movement)
            {
                Put(0x1955, (flags & 255)*32+31);
                Put(0x1959, ((20-flags) & 255)*32);
                Put(0x18de, 21);
                Put(0x18e2, 19);
            }
            int sound = movement ? OriginalPointerCommands.MovementOrder(ds) : OriginalPointerCommands.ObjectOrder(ds);
            if (sound != 0) { Check(sound == 4, "Object order sound"); sounds++; }
            foreach (var (at,size) in regions) digest.AppendData(ds, at, size);
            cases++;
        }
        Check(cases == fixture.RootElement.GetProperty("cases").GetInt32() &&
            sounds == fixture.RootElement.GetProperty("sounds").GetInt32() &&
            Convert.ToHexStringLower(digest.GetHashAndReset()) == fixture.RootElement.GetProperty("sha256").GetString(),
            movement ? "Movement orders 4D50 and 50F4" : "Object orders 52A6 and 53D3 with 53A8 cancellation");
    }
}
