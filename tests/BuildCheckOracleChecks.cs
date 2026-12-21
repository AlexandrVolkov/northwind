using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private sealed class LeaderBuildOracleWorld : IBuildCheckWorld
    {
        public required byte Width, Height;
        public required byte[] Template, Properties, Fog;
        public required uint[] Cells, Occupancy;
        public required Dictionary<uint, byte[]> Blockers;
        public readonly List<byte> Log = [];
        public BuilderProbe Probe(byte template, byte army, uint x, uint y, out byte[]? blocker)
        {
            if (template != 2 || army != 2) throw new InvalidOperationException("Unexpected leader template");
            blocker = null;
            var result = OriginalConstructionRules.ProbePlacement(Width, Height, Cells, Properties, Occupancy,
                Template[3], Template[4], Template.AsSpan(0x58, 8), x, y);
            if (result.Status == ConstructionPlacementStatus.Rejected) return BuilderProbe.Rejected;
            if (result.Status == ConstructionPlacementStatus.Clear) return BuilderProbe.Clear;
            blocker = Blockers[result.BlockingObjectOffset]; return BuilderProbe.Blocked;
        }
        public IEnumerable<(byte[] Record, byte[] Template)> Objects(byte participant) =>
            throw new InvalidOperationException("Castle DAT[4E]=FF must bypass participant scans");
        public bool Hook(byte template, byte army, uint x, uint y)
        {
            Log.Add((byte)'H'); Log.AddRange(BitConverter.GetBytes(x)); Log.AddRange(BitConverter.GetBytes(y));
            return true; // ARMY__02.WRK FE..116 with AH=4 returns ZF=0 (executed by the oracle).
        }
        public bool Explored(byte participant, uint x, uint y) => (Fog[(y >> 5) * Width + (x >> 5)] & (1 << participant)) == 0;
        public bool Line(byte template, byte army, uint x, uint y) => throw new InvalidOperationException("Castle is not a line");
        public BuilderProbe CreationProbe(byte template, byte army, byte plane, uint x, uint y) =>
            throw new InvalidOperationException("AF07 uses AD5F, not AC63");
    }

    private void BuildCheckOracleChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/leader-buildcheck.json");
        var root = fixture.RootElement;
        var templates = GameData.Read<TemplatesData>("res://assets/imported/templates.json").Armies["ARMY__02.DAT"].Templates;
        byte[] tp = Convert.FromHexString(templates[2].RawRecordHex);
        Check(tp[3] == 4 && tp[4] == 3 && tp[0x4e] == 255 &&
              Convert.ToHexStringLower(SHA256.HashData(tp)) == root.GetProperty("template_sha256").GetString(),
            "C104 castle is native template 2, 4x3, unlimited range");
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        int count = 0, allowed = 0, hooks = 0, firstMismatch = -1;
        var scenarios = new HashSet<string>(); var owners = new HashSet<byte>(); var dimensions = new HashSet<(int, int)>();
        foreach (var c in root.GetProperty("cases").EnumerateArray())
        {
            int w = c.GetProperty("width").GetInt32(), h = c.GetProperty("height").GetInt32(), n = w * h;
            uint x = c.GetProperty("point")[0].GetUInt32(), y = c.GetProperty("point")[1].GetUInt32();
            byte owner = c.GetProperty("owner").GetByte(); string scenario = c.GetProperty("scenario").GetString()!;
            owners.Add(owner); scenarios.Add(scenario); dimensions.Add((w, h));
            var world = new LeaderBuildOracleWorld
            {
                Width = (byte)w, Height = (byte)h, Template = tp, Properties = new byte[n * 8], Fog = new byte[n],
                Cells = Enumerable.Range(0, n).Select(i => (uint)i).ToArray(), Occupancy = new uint[n * 3], Blockers = []
            };
            if (c.GetProperty("water").ValueKind != JsonValueKind.Null)
            {
                int wx = c.GetProperty("water")[0].GetInt32(), wy = c.GetProperty("water")[1].GetInt32();
                world.Properties[(wy * w + wx) * 8] = 2;
            }
            world.Fog[(y >> 5) * w + (x >> 5)] = c.GetProperty("fog").GetByte();
            int index = 0;
            foreach (var b in c.GetProperty("blockers").EnumerateArray())
            {
                uint reference = (uint)(0x200 + index++ * 0x40);
                int bx = b.GetProperty("cell")[0].GetInt32(), by = b.GetProperty("cell")[1].GetInt32();
                var raw = new byte[0x40]; raw[0] = b.GetProperty("army").GetByte(); raw[3] = b.GetProperty("owner").GetByte();
                raw[0x0e] = b.GetProperty("template").GetByte(); raw[0x19] = 100;
                BitConverter.GetBytes((uint)(bx * 32)).CopyTo(raw, 4); BitConverter.GetBytes((uint)(by * 32 + 16)).CopyTo(raw, 8);
                world.Blockers.Add(reference, raw); world.Occupancy[b.GetProperty("plane").GetInt32() * n + by * w + bx] = reference;
            }
            bool ok = OriginalBuildCheck.Allowed(world, tp, 2, 2, owner, x, y);
            if (ok) allowed++; if (world.Log.Count != 0) hooks++;
            byte[] output = [(byte)(ok ? 1 : 0), .. world.Log]; digest.AppendData(output);
            if (Convert.ToHexStringLower(SHA256.HashData(output))[..10] != c.GetProperty("sha256_prefix").GetString() && firstMismatch < 0)
                firstMismatch = count;
            count++;
        }
        Check(count == 512 && scenarios.Count == 16 && owners.Count == 8 && dimensions.Count == 4 && allowed == 192 && hooks == 224,
            $"C104 native map coverage: {count}, {scenarios.Count} scenarios, {owners.Count} owners, allowed {allowed}, hooks {hooks}");
        Check(firstMismatch == -1, $"C104 AF07 replay first mismatch {firstMismatch}");
        Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == root.GetProperty("results").GetProperty("sha256").GetString(),
            "C104 OriginalBuildCheck with memory-backed fake world matches full native castle AF07");
    }
}
