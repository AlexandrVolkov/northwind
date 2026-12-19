using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void MinimapSequenceChecks()
    {
        MinimapSequenceChecks(false);
        MinimapSequenceChecks(true);
    }

    private void MinimapSequenceChecks(bool frame)
    {
        using var fixture = GameData.Read<JsonDocument>(frame ? "res://tests/fixtures/minimap-frame.json"
            : "res://tests/fixtures/minimap-sequence.json");
        int origin = frame ? 510 : 310;
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        var ds = new byte[0x70000];
        const int pool = 0x40000;
        void Put(int at, int value) => BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(at), value);
        for (int i = 0; i < 4; i++) Put(0x18ce+4*i, 0x20000+0x3000*i);
        Put(0x18de, 48);
        Put(0x18e2, 48);
        Put(0x18ee, 0x2a000);
        Put(0x18fe, 0x2d000);
        Put(0x1c58, origin);
        Put(0x1c5c, 120);
        Put(0x6aa, pool);
        Put(0x6ce, 0x60000);
        Put(0x1969, pool+64);
        Put(0x6ba, 0x50000-0x1a35);
        Put(0xed20, frame ? 0 : 0x50000);
        Put(0x983+245, 192);
        Put(0x988+245, 64);
        ds[0x1972] = 1;
        ds[0x1ca8] = 2;
        ds[0x1c87] = 37;
        ds[0x1986] = ds[0x198a] = 1;
        (int, int, int, byte)[] events = [(10,12,0,1), (11,12,9,0), (11,12,9,1),
            (10,12,17,1), (47,47,3,1), (0,0,3,1)];
        (int, int)[] regions = [(0,20), (0x1906,16), (0x1946,4), (0x1965,4),
            (0x19c0,3), (0x1a1b,1), (0x33c,784), (pool,256), (0x509df,83)];
        int cases = 0;
        for (byte mode = 0; mode < 3; mode++)
        for (byte group = 0; group < 2; group++)
        foreach (int flags in new[] { 0, 4, 0x20020, 0x8000 })
        foreach (byte hidden in new byte[] { 0, 2 })
        {
            ds.AsSpan(0,20).Clear();
            ds[18] = mode;
            ds[0x1c89] = group;
            ds[0x19c0] = 0x48;
            ds[0x19c2] = 0;
            ds[0x1a1b] = 0x42;
            ds[0x509df] = 1;
            ds[0x509e1] = 37;
            ds.AsSpan(0x509e2,80).Fill(0xa5);
            ds.AsSpan(pool,256).Clear();
            for (int offset = 64; offset <= 128; offset += 64)
            {
                ds[pool+offset+15] = 2;
                Put(pool+offset+16, 64);
                ds[pool+offset+27] = 37;
            }
            ds[pool+195] = ds[pool+224] = 2;
            Put(0x60040, flags);
            Put(0x26000+4*(48*12+10), 192);
            ds[0x29000+48*12+10] = hidden;
            ds.AsSpan(0x1906,16).Clear();
            Put(0x1946, 0);
            Put(0x1965, 0);
            ds.AsSpan(0x33c,784).Clear();
            foreach (var (x,y,buttons,enabled) in events)
            {
                Put(0x194d, origin+x);
                Put(0x1951, 120+y);
                ds[0x194b] = (byte)(buttons >> 3);
                ds[0x193a] = (byte)((buttons >> 1) & 3);
                ds[0x1c60] = enabled;
                if (frame)
                {
                    // 4543, empty widget list and default map tool outside the main viewport.
                    Put(0xed20, BinaryPrimitives.ReadInt32LittleEndian(ds.AsSpan(0x6ba))+0x1a35*ds[0x1972]);
                    Put(0x1946, 0x12345678);
                    Put(0x1965, 0);
                    var hit = OriginalPointerCommands.MapHover(ds);
                    var cursor = OriginalPointerCommands.Idle(new(ds[3], 0x12345678, 0, pool+64),
                        hit.Address, ds[13], hit.Buttons);
                    ds[3] = cursor.Delay;
                    Put(0x1946, (int)cursor.Frames);
                    Put(0x1965, (int)cursor.Hotspot);
                    digest.AppendData(ds, 0xed20, 4);
                }
                OriginalPointerCommands.ProcessMinimap(ds);
                foreach (var (at,size) in regions) digest.AppendData(ds, at, size);
                cases++;
            }
        }
        Check(cases == fixture.RootElement.GetProperty("cases").GetInt32() &&
            Convert.ToHexStringLower(digest.GetHashAndReset()) == fixture.RootElement.GetProperty("sha256").GetString(),
            frame ? "Minimap sequences from 4543" : "Complete minimap sequences through 4580");
    }
    private void MinimapTargetChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/minimap-targets.json");
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        var ds = new byte[0x50000];
        const int pool = 0x40000;
        void Put(int at, int value) => BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(at), value);
        Put(0x6aa, pool);
        Put(0x1969, pool+64);
        ds[0x1972] = 3;
        ds[0x1c87] = 37;
        Put(0x983+245*3, 640);
        int cases = 0;
        byte[] masks = [0, 1, 8, 9], slots = [0x40, 0x48, 0x58, 0x78];
        for (int mode = 0; mode < 3; mode++)
        for (int target = 0; target < 5; target++)
        for (byte kind = 0; kind < 16; kind++)
        foreach (byte buttons in masks)
        foreach (byte slot in slots)
        {
            ds[2] = 3;
            ds[3] = 4;
            Put(5, target == 0 ? 0 : pool+64*target);
            ds[13] = kind;
            ds[18] = 2;
            ds[19] = buttons;
            Put(0x1946, 0);
            Put(0x1965, 0);
            ds[0x19c0] = slot;
            ds[0x19c2] = 0;
            ds[0x1a1b] = 0x42;
            ds[0x1c89] = (byte)(mode == 0 ? 0 : 1);
            Put(0x988+245*3, mode == 2 ? 640 : 64);
            ds.AsSpan(pool, 704).Fill(0xa5);
            for (int j = 1; j <= 9; j++)
            {
                int obj = pool+64*j;
                ds[obj+3] = (byte)(j == 4 ? 4 : 3);
                ds[obj+15] = (byte)(1 << (j % 8));
                Put(obj+16, 64);
                ds[obj+27] = (byte)(j == 3 ? 38 : 37);
            }
            if (OriginalPointerCommands.DispatchMinimap(ds)) cases++;
            digest.AppendData(ds, 2, 18);
            digest.AppendData(ds, 0x1946, 4);
            digest.AppendData(ds, 0x1965, 4);
            digest.AppendData(ds, 0x19c0, 3);
            digest.AppendData(ds, 0x1a1b, 1);
            digest.AppendData(ds, pool, 704);
        }
        Check(cases == fixture.RootElement.GetProperty("cases").GetInt32() &&
            Convert.ToHexStringLower(digest.GetHashAndReset()) == fixture.RootElement.GetProperty("sha256").GetString(),
            "Minimap target 478D and squad members B851");
    }
    private void MinimapMoveChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/minimap-orders.json");
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        var ds = new byte[0x52000];
        void Put(int at, int value) => BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(at), value);
        Put(0x18de, 64);
        Put(0x18e2, 48);
        Put(0x1c58, 310);
        Put(0x1c5c, 120);
        Put(0x1969, 0x40000);
        Put(0xed20, 0x50000);
        (int, int)[] positions = [(0,0), (6,7), (7,8), (10,12), (56,40), (57,41), (63,47)];
        (int, int)[] regions = [(2,2), (18,2), (0x33b,786), (0x1906,16), (0x1946,4),
            (0x1965,4), (0x19c0,3), (0x1a1b,1), (0x40000,64), (0x509df,83)];
        int cases = 0;
        for (byte mode = 0; mode < 2; mode++)
        for (byte buttons = 0; buttons < 32; buttons++)
        for (byte group = 0; group < 3; group++)
        for (byte enabled = 0; enabled < 3; enabled++)
        foreach (var (x,y) in positions)
        {
            ds[2] = 17;
            ds[3] = 19;
            ds[18] = mode;
            ds[19] = buttons;
            ds.AsSpan(0x33b, 786).Fill(0xa5);
            Put(0x1906, 3);
            Put(0x190a, 5);
            Put(0x190e, 96);
            Put(0x1912, 160);
            Put(0x1946, 0);
            Put(0x194d, 310+x);
            Put(0x1951, 120+y);
            Put(0x1965, 0);
            ds[0x1986] = (byte)(enabled == 0 ? 0 : 1);
            ds[0x198a] = enabled;
            ds[0x19c0] = 0x58;
            ds[0x19c2] = 0;
            ds[0x1a1b] = 0x42;
            ds[0x1c87] = 37;
            ds[0x1c89] = (byte)(group == 0 ? 0 : 1);
            ds.AsSpan(0x40000, 64).Fill(0xa5);
            ds[0x509df] = 1;
            ds[0x509e1] = (byte)(group == 2 ? 38 : 37);
            ds.AsSpan(0x509e2, 80).Fill(0xa5);
            if (OriginalPointerCommands.DispatchMinimap(ds)) cases++;
            foreach (var (at, length) in regions) digest.AppendData(ds, at, length);
        }
        Check(cases == fixture.RootElement.GetProperty("cases").GetInt32() &&
            Convert.ToHexStringLower(digest.GetHashAndReset()) == fixture.RootElement.GetProperty("sha256").GetString(),
            "Minimap camera and movement 4658");
    }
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
