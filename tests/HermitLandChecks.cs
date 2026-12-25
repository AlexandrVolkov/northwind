using System.Text.Json;
using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>The land of a hermit (FS:163 = 11C1A) against NORWIND.EXE (tools/make_hermit_land_oracle.py, docs/hermit-land.md): what D7B1 lists in the territory of his participant, and whom his script writes into the mask +4B at
    /// [19EA] = 0: Руфин of the map 1 counts the buildings, Гарик of the map 6 the units too.</summary>
    private void HermitLandChecks()
    {
        using var file = JsonDocument.Parse(Godot.FileAccess.GetFileAsString("res://tests/fixtures/hermit-land.json")); var cases = file.RootElement.GetProperty("cases").EnumerateArray().ToArray(); int previous = MapAssets.Current;
        try { foreach (var (map, template, mask) in new[] { (1, 13, "buildings"), (6, 19, "everything") }) foreach (bool old in new[] { false, true }) HermitLandMap(map, template, mask, cases, old); }
        finally { MapAssets.Current = previous; }
    }
    private void HermitLandMap(int map, int template, string mask, JsonElement[] cases, bool old)
    {
        MapAssets.Current = map; var scenario = GameData.Read<ScenarioData>(MapAssets.Path("scenario.json")); int differ = 0;
        using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Path("map.json")), scenario, GameData.Read<TemplatesData>("res://assets/imported/templates.json"), SkirmishMain.CampaignRules(scenario, 0)); battle.AiEnabled = false; battle.LocalVictory = false; battle.Rules.OldHermitLand = old;
        var mage = battle.SceneryObjects.Concat(battle.Actors).First(a => a.Source.TemplateFile == "ARMY__03.DAT" && a.Source.TemplateIndex == template); var block = battle.AiBlockRaw(mage.Record[3]);
        Check(old || block[0x65] > block[0x63] && block[0x66] > block[0x64], $"Map {map}: the participant {mage.Record[3]} of the hermit has a land ({block[0x63]},{block[0x64]})..({block[0x65]},{block[0x66]}), he stands at {mage.Cell}");
        foreach (var other in battle.Actors.Where(a => a != battle.Hero && a != mage).ToArray()) { battle.Occupancy.ClearReference(other.Id); battle.DetachFromPool(other); }
        foreach (uint id in battle.Occupancy.Cells.ToArray().Distinct().Where(v => v != 0)) battle.Occupancy.ClearReference(id);
        byte[] slots = [battle.Rules.PlayerSlot > battle.Rules.EnemySlot ? (byte)battle.Rules.EnemySlot : (byte)battle.Rules.PlayerSlot, (byte)Math.Max(battle.Rules.PlayerSlot, battle.Rules.EnemySlot)]; int number = 0;
        foreach (var c in cases)
        {
            var made = new List<SkirmishActor>(); var shift = new Vector2I(8, 8); var land = c.GetProperty("land").EnumerateArray().Select(v => (byte)v.GetInt32()).ToArray(); bool none = land[2] == 0;
            foreach (var o in c.GetProperty("objects").EnumerateArray())
            {
                var actor = battle.SpawnForTest(o.GetProperty("template").GetInt32(), new Vector2I(o.GetProperty("x").GetInt32() >> 5, o.GetProperty("y").GetInt32() >> 5) + shift, slots[o.GetProperty("owner").GetInt32()] == battle.Rules.PlayerSlot ? 0 : 1, o.GetProperty("army").GetInt32() == 1 ? "ARMY__01.DAT" : "ARMY__02.DAT");
                Teleport(battle, actor, (uint)(o.GetProperty("x").GetInt32() + shift.X * 32), (uint)(o.GetProperty("y").GetInt32() + shift.Y * 32)); actor.Record[0x19] = (byte)o.GetProperty("health").GetInt32(); made.Add(actor);
            }
            for (int k = 0; k < 4; k++) block[0x63 + k] = none ? (byte)0 : (byte)(land[k] + 8);
            var listed = battle.HermitLand(mage).Select(r => made.FindIndex(a => ReferenceEquals(a.Record, r))).ToArray(); var want = c.GetProperty("listed").EnumerateArray().Select(v => v.GetInt32()).Where(k => (sbyte)made[k].Record[0x19] > 0).ToArray();   // the port does not list the dead: the scripts pass them by (+19 against DAT[46])
            battle.TakeClock(new WorldClock(0, 0, 0, 0)); mage.Record[0x4b] = 0xff; battle.VisitForTest(mage, 0);
            int trespass = Enumerable.Range(0, 2).Where(k => (mage.Record[0x4b] >> slots[k] & 1) != 0).Sum(k => 1 << k), expected = c.GetProperty(mask).GetInt32(); bool same = listed.SequenceEqual(want) && trespass == expected;
            if (!same) differ++;
            if (!old) Check(same, $"Map {map}, the case {number}: on the land {string.Join(',', listed)} for {string.Join(',', want)}, trespassers {trespass} for {expected}");
            number++;
            foreach (var actor in made) { battle.Occupancy.ClearReference(actor.Id); battle.DetachFromPool(actor); }   // they stay in the list of the battle: only the planes count
        }
        if (old) Check(differ > 10, $"Map {map}: the circle of the old journals gives something else in {differ} of {number} cases");
    }
}
