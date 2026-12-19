using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void MinimapPointerChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/minimap-pointer.json");
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        var ds = new byte[0x50000];
        void Put(int at, int value) => BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(at), value);
        for (int i = 0; i < 4; i++) Put(0x18ce+4*i, 0x20000+4096*i);
        Put(0x18de, 16);
        Put(0x18e2, 12);
        Put(0x18ee, 0x24000);
        Put(0x18fe, 0x25000);
        Put(0x6aa, 0x30000);
        Put(0x6ce, 0x40000);
        Put(0x1c58, 310);
        Put(0x1c5c, 120);
        ds[0x1971] = 7;
        ds[0x1972] = 1;
        ds[0x1ca8] = 2;
        ds[0x98c+245] = 8;
        byte[] owners = [1, 2, 3, 7];
        int[] attributes = [0, 32, 0x20000, 0x20020];
        for (int i = 0; i < 2048; i++)
        {
            int mode = i % 16;
            ds[0] = mode switch { 1 => 1, 2 => 42, _ => 0 };
            ds.AsSpan(5, 15).Fill(0xa5);
            ds[0x1c60] = (byte)(mode == 0 ? 0 : 1);
            ds[0x194b] = (byte)(i % 3);
            ds[0x193a] = (byte)(i/3 % 3);
            Put(0x194d, mode switch { 3 => 309, 4 => 326, _ => 315 });
            Put(0x1951, mode switch { 5 => 119, 6 => 132, _ => 123 });
            const int cell = 53;
            for (int layer = 0; layer < 3; layer++)
            {
                int offset = 64*(layer+1);
                Put(0x20000+4096*layer+4*cell, layer <= mode % 3 && mode != 7 ? offset : 0);
                int obj = 0x30000+offset;
                ds[obj+3] = owners[i/16 % 4];
                ds[obj+14] = (byte)layer;
                ds[obj+25] = (byte)(i % 2);
                ds[obj+32] = (byte)(mode == 8 ? 0 : 2);
                int flags = attributes[i/256 % 4] | ((i & 64) != 0 ? 4 : 0)
                    | ((i & 128) != 0 ? 0x10000 : 0) | ((i & 1024) != 0 ? 0x8000 : 0);
                Put(0x40040+171*layer, flags);
            }
            ds[0x23000+cell] = (byte)(mode == 9 ? 2 : 0);
            ds[0x25000] = (byte)(mode == 10 ? 1 : 0);
            OriginalPointerCommands.UpdateMinimapHover(ds);
            digest.AppendData(ds, 5, 15);
        }
        Check(fixture.RootElement.GetProperty("cases").GetInt32() == 2048 &&
            fixture.RootElement.GetProperty("sha256").GetString() == Convert.ToHexStringLower(digest.GetHashAndReset()),
            "Minimap hover 4580 matches original pointers, kind and buttons");
    }
}
