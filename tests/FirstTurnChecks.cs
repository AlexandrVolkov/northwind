using System.Text.Json;
using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>The first turn of a unit without health (one killed in the update it was made in, a loaded carrier, a siege machine with and without a crew), and the old record of a unit handed over before its first turn, against NORWIND.EXE (tools/make_first_turn_oracle.py, docs/handover-pass.md): every byte of the record except its place
    /// and layer on the map, its owner, its stride and +1C, the turn it leaves the chain, the effects it asks for, and the fog it opens for its owner before it dies.</summary>
    private void FirstTurnChecks()
    {
        using var file = JsonDocument.Parse(Godot.FileAccess.GetFileAsString("res://tests/fixtures/first-turn.json"));
        foreach (var c in file.RootElement.GetProperty("cases").EnumerateArray()) FirstTurnCase(c);
    }
    private void FirstTurnCase(JsonElement c)
    {
        using var battle = CreateFundedSkirmish(); battle.AiEnabled = false; battle.LocalVictory = false;
        byte low = (byte)Math.Min(battle.Rules.PlayerSlot, battle.Rules.EnemySlot), high = (byte)Math.Max(battle.Rules.PlayerSlot, battle.Rules.EnemySlot); int template = c.GetProperty("template").GetInt32();
        bool given = c.GetProperty("given").GetBoolean(), first = c.GetProperty("owner").GetInt32() == 0; byte from = first ? low : high, to = first ? high : low; int team = from == battle.Rules.PlayerSlot ? 0 : 1;
        var home = battle.Hero.Cell; var spot = (from x in Enumerable.Range(10, battle.Map.Width - 20) from y in Enumerable.Range(10, battle.Map.Height - 20) let at = new Vector2I(x, y)
            where Math.Max(Math.Abs(x - home.X), Math.Abs(y - home.Y)) > 24 && battle.ProbeMill(at).Status == ConstructionPlacementStatus.Clear select at).First();
        foreach (var other in battle.Actors.Where(a => a != battle.Hero).ToArray()) { battle.Occupancy.ClearReference(other.Id); battle.DetachFromPool(other); battle.Actors.Remove(other); }
        battle.EnsureFog(); Array.Fill(battle.FogMap, (byte)0xff);
        var actor = battle.SpawnForTest(template, spot, team, c.GetProperty("army").GetInt32() == 1 ? "ARMY__01.DAT" : "ARMY__02.DAT"); var record = actor.Record; int place = actor.PoolRecord;
        var before = Convert.FromHexString(c.GetProperty("before").GetString()!); for (int k = 1; k < before.Length; k++) if (!Masked(k)) record[k] = before[k];
        var cell = actor.Cell; var wrong = new List<string>(); int pass = 0;
        string Fog(byte owner)
        {
            var open = Enumerable.Range(0, battle.FogMap.Length).Where(k => (battle.FogMap[k] >> owner & 1) == 0).Select(k => new Vector2I(k % battle.Map.Width, k / battle.Map.Width) - cell).Where(d => Math.Abs(d.X) <= 9 && Math.Abs(d.Y) <= 9).ToArray();
            if (open.Length == 0) return ""; int x = open.Min(d => d.X), y = open.Min(d => d.Y), w = open.Max(d => d.X) - x + 1, h = open.Max(d => d.Y) - y + 1; return w * h == open.Length ? $"{x},{y},{w},{h}" : "no rectangle";
        }
        var asked = new List<string>(); battle.Fx.Asked = (_, type, _, _) => { if (type != 0x83) asked.Add($"{pass}:{type:X2}"); };   // 83h is asked for by the script of the corpse itself (ARMY__02.WRK 1699, ARMY__01 10A9); the oracle has no effect pool
        if (given) { battle.HandOver(actor, to); record = battle.OldRecords[place].Record; }
        // +2E of the worker made anew by A9B is a random byte, and the port has drawn others for the hand-over.
        // +0F bit 10h of the leader (89F1): he may lay a castle, if the settlement has none and its tree offers one; the oracle has no tree, the skirmish has.
        foreach (var row in c.GetProperty("rows").EnumerateArray())
        {
            pass++; battle.Advance(1 / 18.2); var want = Convert.FromHexString(row.GetProperty("record").GetString()!); bool there = row.GetProperty("in_chain").GetBoolean();
            for (int k = 1; k < want.Length && there; k++) if (!Masked(k) && record[k] != want[k] && !(template == 20 && k == 0x0f && (record[k] ^ want[k]) == 0x10) && !(given && template == 8 && k == 0x2e)) wrong.Add($"{pass}: +{k:X2} {record[k]:X2} for {want[k]:X2}");
            if (battle.ObjectPool.Chain(from).Contains(place) != there) wrong.Add($"{pass}: in the chain {!there}");
            foreach (var (owner, name) in new[] { (from, "fog"), (to, "other") }) { string open = string.Join(',', row.GetProperty(name).EnumerateArray().Select(v => v.GetInt32())); if (Fog(owner) != open) wrong.Add($"{pass}: {name} {Fog(owner)} for {open}"); }
            if (!given && battle.Occupancy.Cells.Contains(actor.Id)) wrong.Add($"{pass}: on the planes");
        }
        string effects = string.Join(' ', c.GetProperty("effects").EnumerateArray().Select(e => $"{e[0].GetInt32()}:{e[2].GetInt32() & 0xff:X2}")); if (string.Join(' ', asked) != effects) wrong.Insert(0, $"effects {string.Join(' ', asked)} for {effects}");
        Check(wrong.Count == 0, $"{actor.Source.TemplateFile}:{template} of {from}{(given ? " given away" : "")}, +17 {before[0x17]:X2}{(before.Length > 0x31 ? $", +31 {before[0x31]:X2}" : "")}{(before[0x14] == 0x80 ? ", new" : "")}: the first turn as the original; {string.Join("; ", wrong.Take(8))}");
    }
}
