using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void WrkDispatchTailChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/wrk-dispatch-tails.json");
        var root = fixture.RootElement;
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        int count = 0, firstMismatch = -1;
        bool allTargets = true;
        foreach (var c in root.GetProperty("cases").EnumerateArray())
        {
            byte B(string name) => c.GetProperty(name).GetByte();
            var v = root.GetProperty("variants")[B("variant")];
            uint[] live = v.GetProperty("live").GetString() == "standard" ? Skirmish.StandardUnitHandlers : Skirmish.CavalryUnitHandlers;
            allTargets &= live[1] == 0x8273;
            byte[] r = Enumerable.Range(0, 80).Select(i => unchecked((byte)(i * 29 + B("salt")))).ToArray();
            r[0x14] = (byte)(1 | (B("request") << 3) | B("entry"));
            r[0x19] = 1; r[0x17] = r[0x18] = 0;
            r[0x2e] = B("counter");
            // Existing C109 world records the ABI and rejects any other service.
            var world = new WrkTailReplay(r, v.GetProperty("table").GetUInt32(),
                v.GetProperty("handlers").EnumerateArray().Select(e => e.GetUInt32()).ToArray(), live, B("zf") != 0);
            world.Actions();
            byte[] output = [.. r, .. BitConverter.GetBytes(world.G50E), .. world.Log];
            digest.AppendData(output);
            if (Convert.ToHexStringLower(SHA256.HashData(output))[..10] != c.GetProperty("sha256_prefix").GetString() && firstMismatch < 0) firstMismatch = count;
            count++;
        }
        Check(allTargets && count == 1280 && firstMismatch == -1,
            $"C110 ten real WRK tables route state 1 to 8273: {count} native cases; first mismatch {firstMismatch}");
        Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == root.GetProperty("results").GetProperty("sha256").GetString(),
            "C110 ten FS:E9 tails, leaf ABI, 8227 continuation and whole records match native WRK");
    }
}
