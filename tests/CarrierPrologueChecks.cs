using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private sealed class CarrierPrologueReplay(byte[] record, byte seed, byte[] random) : IUnitScriptWorld
    {
        public readonly List<byte> Log = [];
        public byte Index = seed;
        private void Note(byte letter) { Log.Add(letter); Log.AddRange(record); }
        public byte Random() { byte result = random[Index]; Index = unchecked((byte)(Index + 1)); return result; }
        public void Appearance(byte army) { Log.Add((byte)'N'); Log.AddRange(BitConverter.GetBytes((uint)army)); Log.AddRange(record); }
        public void Redraw() => Note((byte)'D');
        public void Vitals() => Note((byte)'V');
        public void Actions() => Note((byte)'U');
        public void Effect(byte al, byte bl, byte bh, uint x, uint y)
        {
            Log.Add((byte)'E'); Log.AddRange([al, bl, bh]);
            Log.AddRange(BitConverter.GetBytes(x)); Log.AddRange(BitConverter.GetBytes(y)); Log.AddRange(record);
        }
        public void Voice() => throw new InvalidOperationException("Unexpected voice in AH=1");
        public void Service1BB() => throw new InvalidOperationException("Unexpected service 1BB in AH=1");
    }

    private void CarrierPrologueChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/carrier-prologue.json");
        var root = fixture.RootElement;
        byte[] random = root.GetProperty("random_values").EnumerateArray().Select(v => v.GetByte()).ToArray();
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        int count = 0, firstMismatch = -1, deadWithCargo = 0, emptyAlive = 0;
        var variants = new HashSet<int>();
        foreach (var c in root.GetProperty("cases").EnumerateArray())
        {
            byte B(string name) => c.GetProperty(name).GetByte();
            int variant = c.GetProperty("variant").GetInt32(); variants.Add(variant);
            byte[] r = Enumerable.Range(0, 0x50).Select(i => unchecked((byte)(i * 29 + B("salt")))).ToArray();
            r[0] = variant < 2 ? (byte)2 : (byte)1;
            r[0x0e] = new byte[] { 11, 8, 16, 17 }[variant];
            r[0x14] = B("flags"); r[0x15] = B("phase"); r[0x19] = B("hp");
            r[0x25] = B("direction"); r[0x31] = B("cargo");
            BitConverter.GetBytes(c.GetProperty("x").GetUInt32()).CopyTo(r, 4);
            BitConverter.GetBytes(c.GetProperty("y").GetUInt32()).CopyTo(r, 8);
            var world = new CarrierPrologueReplay(r, B("seed"), random);
            if ((sbyte)B("hp") <= 0 && B("cargo") != 0) deadWithCargo++;
            if ((sbyte)B("hp") > 0 && B("cargo") == 0) emptyAlive++;
            if (variant < 2) OriginalUnitScript.Worker2(world, r, 1, B("bl"), variant + 1);
            else OriginalUnitScript.Worker(world, r, 1, B("bl"), variant - 1);
            byte[] output = [.. r, world.Index, .. world.Log]; digest.AppendData(output);
            if (Convert.ToHexStringLower(SHA256.HashData(output))[..10] != c.GetProperty("sha256_prefix").GetString() && firstMismatch < 0)
                firstMismatch = count;
            count++;
        }
        Check(count == 2304 && variants.Count == 4 && deadWithCargo == 1218 && emptyAlive == 97,
            $"C103 carrier coverage: {count} cases, {variants.Count} scripts, dead/cargo {deadWithCargo}, alive/empty {emptyAlive}");
        Check(firstMismatch == -1, $"C103 carrier AH=1 record and callback snapshots match x86; first mismatch {firstMismatch}");
        Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == root.GetProperty("results").GetProperty("sha256").GetString(),
            "C103 carrier aggregate matches native WRK prologues and worker initialization");
    }
}
