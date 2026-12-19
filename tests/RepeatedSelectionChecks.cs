using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void RepeatedSelectionChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/repeated-selection.json");
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        byte[] ds = new byte[0x70000];
        void Put(int at, uint value) => BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(at), value);
        Put(0x6aa, 0x40000);
        Put(0x6ce, 0x50000);
        Put(0x18ce, 0x30000);
        Put(0x18d2, 0x30400);
        Put(0x18d6, 0x30800);
        Put(0x18da, 0x32000);
        Put(0x18de, 16);
        Put(0x18e2, 16);
        Put(0x18e6, 512);
        Put(0x18ea, 512);
        Put(0x18ee, 0x33000);
        Put(0x18fe, 0x34000);
        ds[0x1ca8] = 1;
        for (int j = 0; j < 4; j++)
        {
            int obj = 0x40040+64*j;
            Put(0x30000+4*(16*4+3+j), (uint)(64*(j+1)));
            ds[obj+14] = (byte)(j == 2 ? 1 : 0);
            ds[obj+15] = ds[obj+32] = 1;
            ds[obj+25] = 64;
        }
        int sequences = 0, polls = 0;
        for (byte owner = 0; owner < 2; owner++)
        for (int index = 0; index < 3; index++)
        foreach (int gap in new[] { 0, 1, 2, 4, 8, 16, 32 })
        for (int held = 1; held <= 3; held++)
        {
            ds.AsSpan(0,20).Clear();
            Put(0x193a, 0);
            Put(0x1965, 0);
            for (int j = 0; j < 4; j++) ds[0x40043+64*j] = owner;
            var pointer = new OriginalPointerCommands();
            OriginalPointerCommands.Cursor cursor = default;
            int second = held+gap+1;
            for (int tick = 0; tick <= second+held; tick++)
            {
                uint button = tick < held || (tick >= second && tick < second+held) ? 1u : 0;
                int cell = tick < second ? 0 : index;
                ds[0x19e4] = unchecked((byte)(253+tick));
                var hit = OriginalPointerCommands.Poll(ds, button, (ushort)(122+32*cell), 154);
                cursor = OriginalPointerCommands.Idle(cursor, hit.Address, ds[13], hit.Buttons);
                pointer.Drag((int)hit.X, (int)hit.Y, hit.Buttons, [], [],
                    (_,_,_) => throw new InvalidOperationException("Unexpected rectangle"),
                    _ => throw new InvalidOperationException(), (_,_) => throw new InvalidOperationException());
                ds[3] = cursor.Delay;
                Put(0x1946, cursor.Frames);
                Put(0x1965, cursor.Hotspot);
                Put(0x1969, cursor.Selected);
                ds[0x1c86] = pointer.DragState;
                digest.AppendData(ds, 3, 11);
                digest.AppendData(ds, 0x1946, 4);
                digest.AppendData(ds, 0x1965, 8);
                digest.AppendData(ds, 0x1c86, 1);
                polls++;
            }
            sequences++;
        }
        Check(sequences == fixture.RootElement.GetProperty("sequences").GetInt32() &&
            polls == fixture.RootElement.GetProperty("polls").GetInt32() &&
            Convert.ToHexStringLower(digest.GetHashAndReset()) == fixture.RootElement.GetProperty("sha256").GetString(),
            "Repeated left-click selection and drag state match the original");
    }
}
