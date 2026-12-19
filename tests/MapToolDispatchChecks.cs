using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void MapToolDispatchChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/map-tool-dispatch.json");
        var expected = fixture.RootElement;
        Check(OriginalPointerCommands.MapHandlers.SequenceEqual(
            expected.GetProperty("handlers").EnumerateArray().Select(e => e.GetUInt32()).ToArray()),
            "All 14 map handlers match LE:3");
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        byte[] ds = new byte[0x10000];
        BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(0x194d), 510);
        BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(0x1951), 120);
        ds[0x1972] = 3;
        ds[0x4190] = 37;
        int count = 0, widgets = 0;
        for (byte tool = 0; tool < 14; tool++)
        foreach (ushort key in new ushort[] { 0, 1, 0x101 })
        for (byte previous = 0; previous < 4; previous++)
        for (byte grouped = 0; grouped < 2; grouped++)
        foreach (int item in new[] { 0, 19, 20 })
        {
            ds[2] = ds[18] = tool;
            ds[3] = 3;
            ds.AsSpan(5, 4).Fill(0xa5);
            BinaryPrimitives.WriteUInt16LittleEndian(ds.AsSpan(0x1c35), key);
            ds[0x194b] = previous;
            ds[0x1c89] = grouped;
            ds[0x19c2] = 0;
            ds[0x1a1b] = 0x42;
            const int inventory = 0x97a+245*3+0xcd;
            ds.AsSpan(inventory, 21).Clear();
            ds[inventory+item] = 37;
            var hit = OriginalPointerCommands.MapHover(ds);
            if (tool == 0)
                ds[3] = OriginalPointerCommands.Idle(new(ds[3], 0, 0, 0), hit.Address, ds[13], hit.Buttons).Delay;
            else
                OriginalPointerCommands.CancelOutsideMap(ds, template =>
                {
                    if (template == 0x1d1 && ds[2] == 7 && ds[18] == 0) widgets++;
                });
            digest.AppendData(ds, 2, 7);
            digest.AppendData(ds, 18, 1);
            digest.AppendData(ds, 0x19c2, 1);
            digest.AppendData(ds, 0x1a1b, 1);
            count++;
        }
        Check(count == expected.GetProperty("cases").GetInt32() &&
            Convert.ToHexStringLower(digest.GetHashAndReset()) == expected.GetProperty("sha256").GetString(),
            "Map cancellation and item availability match 486D");
        Check(widgets == 48, "Tool 10 returns to tool 7 with template 1D1");
    }
}
