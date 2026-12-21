using Northwind;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

public partial class TestRunner
{
    private sealed class PointerTemplateWorld(uint[] tables) : StubActionWorld("C114 template lookup")
    {
        public override uint ArmyTable(byte army) => tables[army];
    }
    private void TemplatePointerChecks()
    {
        string? game = System.Environment.GetEnvironmentVariable("NORTHWIND_GAME"); if (string.IsNullOrEmpty(game)) return;
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/template-pointer.json"); int loads = 0, lookups = 0, bad = 0;
        foreach (var row in fixture.RootElement.GetProperty("rows").EnumerateArray())
        {
            var c = row.GetProperty("case"); var ds = new byte[0x4000000]; Array.Fill(ds, (byte)0xa5); SeedFullScenario(c, game).CopyTo(ds, 0); ds.AsSpan(0x200000, 0xe0000).Fill(0xa5);
            for (int i = 0x6ca; i < 0x6ca + 6 * 86; i++) ds[i] = (byte)(i * 37 + 11);
            foreach (var (at, name) in new[] { (0x180, row.GetProperty("episode").GetString()!), (0x1a0, "army__00.spr"), (0x1b0, "army__00.dat"), (0x1c0, "army__00.wrk"), (0x1e0, "army__00.fx"), (0x1f0, "army__00.tre") }) Encoding.ASCII.GetBytes(name + "\0").CopyTo(ds, at);
            var files = new FullScenarioFiles(game, 0, ""); files.BeginPhase(row.GetProperty("base").GetUInt32()); var loaded = OriginalScenarioLoad.LoadEpisode(ds, files, 0x10000);
            bool layout = !loaded.Carry && RevisitU(ds, 0x6a2) == row.GetProperty("base").GetUInt32();
            var tables = row.GetProperty("armies").EnumerateArray().Select(a => a.GetProperty("pointer").GetUInt32()).ToArray(); var world = new PointerTemplateWorld(tables);
            using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            foreach (var army in row.GetProperty("armies").EnumerateArray())
            {
                int slot = army.GetProperty("slot").GetInt32(); int count = army.GetProperty("templates").GetInt32();
                layout &= RevisitU(ds, 0x6ce + slot * 86) == tables[slot] && ds[0x6ca + slot * 86 + 0x55] == count;
                for (int template = 0; template < count; template++)
                {
                    var g = new ActionRegs { Eax = (uint)(slot << 8 | template), Ecx = 0x11223344 };
                    OriginalUnitActions.F68A0(world, g); var ai = Enumerable.Repeat((byte)0xa5, 0x1a35).ToArray();
                    for (int i = 0; i < 20; i++) ai[OriginalAiResearch.Orders + 21 * i] = 255;
                    var registers = new ResearchRegisters { Ecx = 0x11223344, Edx = g.Edi, Ebp = 0x12345678 };
                    OriginalAiResearch.Add(ai, OriginalAiResearch.Orders, 0x6a, 0x50, 0x7f, registers);
                    var record = ai.AsSpan(OriginalAiResearch.Orders, 21); hash.AppendData(BitConverter.GetBytes(g.Edi)); hash.AppendData(record);
                    var expected = row.GetProperty("words")[slot][template]; if (record[6] != expected[0].GetByte() || record[7] != expected[1].GetByte()) bad++;
                    lookups++;
                }
            }
            Check(layout && Convert.ToHexStringLower(hash.GetHashAndReset()) == row.GetProperty("sha256").GetString(), $"C114 {row.GetProperty("episode")} sound={row.GetProperty("sound")} page={row.GetProperty("page")}: loaded DAT pointers and full 6Ah records match x86"); loads++;
        }
        Check(loads == 96 && lookups > 11000 && bad == 0, $"C114 all aligned low words: {loads} loads, {lookups} template records, byte mismatches {bad}");
    }
}
