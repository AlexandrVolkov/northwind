using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void PointOrderChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/point-order.json");
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        byte[] ds = new byte[0x50000];
        void Put(int at, int value) => BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(at), value);
        (int,int)[] regions = [(2,3), (18,1), (0x4f0,16), (0x1946,4), (0x1965,4),
            (0x19c0,3), (0x1a1b,1), (0x40000,64)];
        int events = 0, sounds = 0, widgets = 0;
        void Open(int template)
        {
            Check(template == 0x1d1, "Placement widget");
            widgets++;
        }
        foreach (byte tool in new byte[] { 3, 5, 10 })
        foreach (int flags in new[] { 0, 128, 256 })
        foreach (byte grouped in new byte[] { 0, 1 })
        foreach (int x in new[] { 0, 0x12345 })
        foreach (byte valid in new byte[] { 0, 1 })
        foreach (byte buttons in new byte[] { 0, 1, 8, 9, 16, 25 })
        foreach (ushort key in new ushort[] { 0, 1, 257 })
        {
            ds[2] = tool;
            ds[3] = 7;
            ds[18] = 2;
            ds.AsSpan(0x4f0, 8).Clear();
            Put(0x1946, 0);
            Put(0x1965, 0);
            Put(0x1969, 0x40000);
            Put(0x2849, 0x41000);
            Put(0x41040, flags);
            ds.AsSpan(0x40000, 64).Fill(0xfe);
            ds[0x19c0] = 0x58;
            ds[0x19c2] = 0;
            ds[0x1a1b] = 0x42;
            ds[0x1c89] = grouped;
            for (int i = 0; i < 2 && ds[2] == tool; i++)
            {
                Put(0x4f8, i == 0 ? x : 71);
                Put(0x4fc, i == 0 ? -3 : 83);
                ds[4] = i == 0 ? buttons : (byte)9;
                ds[0x27f4] = i == 0 ? valid : (byte)1;
                BinaryPrimitives.WriteUInt16LittleEndian(ds.AsSpan(0x1c35), i == 0 ? key : (ushort)0);
                int sound = OriginalPointerCommands.PointOrder(ds, Open);
                if (sound != 0) { Check(sound == 6, "Placement sound"); sounds++; }
                foreach (var (at,size) in regions) digest.AppendData(ds, at, size);
                events++;
            }
        }
        Check(events == fixture.RootElement.GetProperty("events").GetInt32() &&
            widgets == fixture.RootElement.GetProperty("widgets").GetInt32() &&
            sounds == fixture.RootElement.GetProperty("sounds").GetInt32() &&
            Convert.ToHexStringLower(digest.GetHashAndReset()) == fixture.RootElement.GetProperty("sha256").GetString(),
            "Placement command 500D");
    }
}
