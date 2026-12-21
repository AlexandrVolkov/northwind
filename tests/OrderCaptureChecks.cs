using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private static byte[] ReplayCapture(JsonElement c, out byte[] ds)
    {
        const int pool = 0x40000, ai = 0x50000;
        byte B(string name) => c.GetProperty(name).GetByte();
        ds = new byte[0x80000]; byte[] memory = ds;
        void Put(int at, uint value) => BitConverter.TryWriteBytes(memory.AsSpan(at), value);
        for (int i = 0; i < 0x1a35; i++) ds[ai + i] = unchecked((byte)(i * 13 + B("salt")));
        int[][] schemes = [[], [1], [1, 37, 255], [37, 1, 37], Enumerable.Range(1, 50).ToArray()];
        int[] ids = schemes[c.GetProperty("scheme").GetInt32()]; ds[ai + 0x9df] = (byte)ids.Length;
        for (int i = 0; i < ids.Length; i++) { ds[ai + 0x9e0 + i * 0x52] = 0; ds[ai + 0x9e1 + i * 0x52] = (byte)ids[i]; }
        for (int i = 0; i < 0x400; i++) ds[pool + i] = unchecked((byte)(i * 29 + B("salt")));
        int[] types = [0, 1, 10, 20];
        for (int i = 0; i < types.Length; i++)
        {
            int at = pool + (i + 1) * 0x40;
            ds[at] = 2; ds[at + 3] = 0; ds[at + 0x0e] = (byte)types[i]; ds[at + 0x1b] = B("group"); Put(at + 0x10, 0x40);
        }
        ds[2] = 6; ds[3] = 7; ds[4] = B("buttons"); ds[13] = B("kind"); ds[18] = 2;
        Put(5, c.GetProperty("target").GetBoolean() ? pool + 0x300u : 0);
        Put(0xed20, ai); Put(0x6aa, pool); Put(0x1969, pool + 0x40);
        Put(0x1946, 0x11223344); Put(0x1965, 0x55667788);
        ds[0x19c0] = B("slot"); ds[0x19c1] = 0x55; ds[0x1a1b] = 0x42;
        ds[0x1c87] = B("group"); ds[0x1c89] = B("grouped");
        BitConverter.TryWriteBytes(ds.AsSpan(0x1c35), (ushort)c.GetProperty("scan").GetInt32());
        byte[] before = ds.AsSpan(pool, 0x400).ToArray();
        int sound = OriginalPointerCommands.ObjectOrder(ds);
        if (B("grouped") != 0 && !ds.AsSpan(pool, 0x400).SequenceEqual(before))
            throw new InvalidOperationException("Grouped capture changed an individual unit at click time");
        var output = new List<byte>(); output.AddRange(ds.AsSpan(ai, 0x1a35).ToArray()); output.AddRange(ds.AsSpan(pool, 0x400).ToArray());
        foreach (var (at, size) in new[] { (2, 2), (18, 1), (0x19c0, 3), (0x1a1b, 1), (0x1946, 4), (0x1965, 4) })
            output.AddRange(ds.AsSpan(at, size).ToArray());
        output.Add(sound == 0 ? (byte)0 : (byte)1);
        if (sound != 0) output.AddRange(BitConverter.GetBytes((uint)sound));
        return output.ToArray();
    }

    private void OrderCaptureChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/order-capture.json");
        var root = fixture.RootElement;
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        int count = 0, grouped = 0, firstMismatch = -1;
        foreach (var c in root.GetProperty("cases").EnumerateArray())
        {
            byte[] output = ReplayCapture(c, out _); digest.AppendData(output);
            if (c.GetProperty("grouped").GetInt32() != 0) grouped++;
            if (Convert.ToHexStringLower(SHA256.HashData(output))[..10] != c.GetProperty("sha256_prefix").GetString() && firstMismatch < 0)
                firstMismatch = count;
            count++;
        }
        Check(count == 400 && grouped == 200, "C105 400 capture cases: group/single, missing/duplicate/full squads, target classes and hover/click");
        Check(firstMismatch == -1, $"C105 capture record, squad and global bytes match native 52A6; first mismatch {firstMismatch}");
        Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == root.GetProperty("results").GetProperty("sha256").GetString(),
            "C105 group command 1FB9C and missing-squad cleanup match x86");
    }
}
