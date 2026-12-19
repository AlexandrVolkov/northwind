using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void DirectSquadOrderChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/direct-squad-order.json");
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        byte[] ds = new byte[0x50000];
        const int pool = 0x40000, widget = 0x9000;
        void Put(int at, int value) => BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(at), value);
        Put(0x6aa, pool);
        Put(0x1969, pool+64);
        ds[0x1c87] = 37;
        (int,int)[] regions = [(2,2), (18,1), (0x19c0,3), (0x1a1b,1),
            (widget+2,2), (widget+26,2), (pool,1152)];
        int cases = 0, groups = 0;
        foreach (byte player in new byte[] { 0, 1, 3, 7 })
        for (byte slot = 0; slot < 6; slot++)
        for (int mode = 0; mode < 4; mode++)
        foreach (byte state in new byte[] { 0, 1, 3, 9 })
        foreach (ushort key in new ushort[] { 0, 0x23, 0x123 })
        {
            ds[0x1972] = player;
            ds[2] = ds[18] = 2;
            ds[3] = 9;
            ds[0x1a1b] = 0x42;
            ds[0x19c0] = 0x58;
            ds[0x19c2] = 0;
            ds[0x1c89] = (byte)(mode == 0 ? 0 : 1);
            Put(0x983+245*player, 1088);
            Put(0x988+245*player, mode == 2 ? 1088 : 64);
            BinaryPrimitives.WriteUInt16LittleEndian(ds.AsSpan(0x1c35), key);
            ds[0x1978+slot*12+9] = 0x23;
            ds.AsSpan(widget,30).Clear();
            ds[widget+1] = 43;
            ds[widget+2] = slot;
            ds[widget+3] = state;
            ds.AsSpan(pool,1152).Fill(0xa5);
            for (int j = 0; j < 16; j++)
            {
                int obj = pool+64*(j+1);
                ds[obj+15] = (byte)(1 << (j%8));
                Put(obj+16,64);
                ds[obj+20] = (byte)(0xf4 ^ j);
                ds[obj+27] = (byte)(mode == 3 || j < 8 ? 38 : 37);
            }
            if (OriginalPointerCommands.ActivateDirectOrder(ds, ds.AsSpan(widget,30)) && mode != 0) groups++;
            foreach (var (at,size) in regions) digest.AppendData(ds, at, size);
            cases++;
        }
        Check(cases == fixture.RootElement.GetProperty("cases").GetInt32() &&
            groups == fixture.RootElement.GetProperty("calls").GetInt32() &&
            Convert.ToHexStringLower(digest.GetHashAndReset()) == fixture.RootElement.GetProperty("sha256").GetString(),
            "Direct commands from 616F through B8A2");
    }
}
