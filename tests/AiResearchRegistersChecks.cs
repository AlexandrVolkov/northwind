using Northwind;
using System.Text.Json;

public partial class TestRunner
{
    /// <summary>G34 (docs/ai-research-registers.md): 520 runs of the whole 23C11 in Unicorn without stubs; the records that 1EB05 adds to
    /// +34F carry CL, CH, DL, DH and EBP (+4..+B). The inputs are rebuilt as tools/ai_research_registers_audit.py builds them.</summary>
    private void AiResearchRegistersChecks()
    {
        using var doc = GameData.Read<JsonDocument>("res://tests/fixtures/ai-research-registers.json");
        var root = doc.RootElement;
        var all = GameData.Read<TemplatesData>("res://assets/imported/templates.json")
            .Armies["ARMY__02.DAT"].Templates.Select(t => Convert.FromHexString(t.RawRecordHex)).ToArray();
        var rng = GameData.Read<OriginalTerrainData>("res://data/original_terrain.json").RandomValues.ToArray();
        uint Hex(string text) => Convert.ToUInt32(text, 16);
        var addresses = root.GetProperty("addresses");
        uint poolAt = Hex(addresses.GetProperty("pool_addr").GetString()!), datAt = Hex(addresses.GetProperty("dat_addr").GetString()!), treeAt = Hex(addresses.GetProperty("tree_addr").GetString()!);
        const byte army = 2;
        int cases = 0, bytes = 0, mismatches = 0; string first = "";
        foreach (var c in root.GetProperty("cases").EnumerateArray())
        {
            int idx = c.GetProperty("id").GetInt32(), regime = c.GetProperty("lab_regime").GetInt32(), pattern = c.GetProperty("req_pattern").GetInt32(), childIdx = c.GetProperty("child_idx").GetInt32();
            byte owner = (byte)c.GetProperty("owner").GetInt32();
            var templates = regime == 4 ? all[..12] : all;
            bool hasLab = regime == 1;
            int objects = 1 + idx % 3;
            var chain = new List<(byte[] Record, byte[] Template)>();
            for (int j = 0; j < objects; j++)
            {
                var record = new byte[64]; record[0] = army; record[3] = owner; record[14] = (byte)(hasLab && j == objects - 1 ? 12 : 2); record[16] = 64; record[25] = 60;
                chain.Add((record, templates[record[14]]));
            }
            static void Node(List<byte> into, byte kind, byte id, byte unmet, IEnumerable<(byte, byte)> children)
            {
                var list = children.ToList(); var node = new byte[16 + 2 * list.Count];
                node[0] = kind; node[1] = id; node[2] = unmet; node[15] = (byte)list.Count;
                for (int i = 0; i < list.Count; i++) { node[16 + 2 * i] = list[i].Item1; node[17 + 2 * i] = list[i].Item2; }
                into.AddRange(node);
            }
            var tree = new List<byte>();
            Node(tree, 0x80, 12, (byte)(regime == 2 ? 0 : 1), Enumerable.Repeat(((byte)1, (byte)1), idx % 3));
            Node(tree, 1, (byte)(3 + idx % 9), 0, Enumerable.Range(0, childIdx).Select(k => ((byte)9, (byte)(80 + k))).Append(((byte)2, (byte)9)));
            Node(tree, 2, 9, 1, []);
            Node(tree, 2, 11, 0, Enumerable.Repeat(((byte)1, (byte)2), 1 + idx % 3));
            Node(tree, 1, 21, 1, [(9, 90), (2, 12)]);
            Node(tree, 2, 12, 1, []);
            tree.Add(0xff); tree.Add(0xff);
            var treeBytes = tree.ToArray();
            var ai = new byte[OriginalAiRules.BlockSize]; ai[0] = owner;
            BitConverter.TryWriteBytes(ai.AsSpan(1), c.GetProperty("turn").GetUInt32());
            ai[0x53] = (byte)c.GetProperty("ai53").GetInt32(); ai[0x1a34] = 1;
            for (int k = 0; k < 20; k++) ai[OriginalAiResearch.Orders + 21 * k] = ai[OriginalAiResearch.Requests + 21 * k] = 0xff;
            (int Slot, byte Mode, byte B8, byte B9)[] requests = pattern switch
            {
                0 => [(0, 1, 1, 7)],
                1 => [(0, 2, 2, 9)],
                2 => [(0, 2, 2, 11), (1, 1, 1, 7)],
                3 => [(0, 2, 2, 12), (2, 1, 1, 5)],
                4 => [(0, 2, 2, 99), (1, 1, 1, 3)],
                _ => [(0, 2, 2, 9), (1, 1, 1, 7)],
            };
            foreach (var (slot, mode, b8, b9) in requests)
            {
                int at = OriginalAiResearch.Requests + 21 * slot;
                ai[at] = mode; ai[at + 8] = b8; ai[at + 9] = b9; ai[at + 10] = army;
            }
            byte index = (byte)c.GetProperty("rng_start").GetInt32();
            var regs = new ResearchRegisters { Ecx = Hex(c.GetProperty("ecx_in").GetString()!), Edx = Hex(c.GetProperty("edx_in").GetString()!), Ebp = Hex(c.GetProperty("ebp_in").GetString()!) };
            var at23c11 = new ResearchAddresses(datAt, treeAt, poolAt + 64 + 64 * (uint)objects);
            OriginalAiResearch.Step(ai, owner, army, treeBytes, templates, chain, () => rng[index++], at23c11, ref regs);
            var got = new List<string>();
            for (int k = 0; k < 20; k++)
            {
                var r = ai.AsSpan(OriginalAiResearch.Orders + 21 * k, 21);
                if (r[0] != 0xff) got.Add($"{k}:{r[0]}:{r[1]}:{r[3]}:{Convert.ToHexStringLower(r[4..12])}");
            }
            var want = c.GetProperty("out_34f").EnumerateArray().Select(o => $"{o.GetProperty("slot").GetInt32()}:{o.GetProperty("mode").GetInt32()}:{o.GetProperty("first").GetInt32()}:{o.GetProperty("third").GetInt32()}:{o.GetProperty("bytes_4_to_b").GetString()}").ToList();
            cases++; bytes += want.Count * 8;
            if (!got.SequenceEqual(want)) { mismatches++; if (first == "") first = $"case {idx}: [{string.Join(", ", got)}] vs [{string.Join(", ", want)}]"; }
        }
        Check(cases == 520 && mismatches == 0, $"23C11 adds its records with the registers of x86 (1EB05: +4..+B = CL, CH, DL, DH, EBP) on all {cases} Unicorn runs of G34 ({bytes} bytes; {mismatches} differ; {first})");
    }
}
