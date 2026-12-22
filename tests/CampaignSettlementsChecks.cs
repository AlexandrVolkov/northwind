using System.Text.Json;
using Godot;
using Northwind;
using System.Linq;

/// <summary>B04..B06: the settlements the scene loads on every map for every hero are those of the scenario (data/campaign_map_roles.json, G69), and a new unit is the cleared record of A758 on every map
/// (tests/fixtures/recruits-no-militia.json, G70), whatever objects the map has.</summary>
public partial class TestRunner
{
    private void CampaignSettlementsChecks()
    {
        using var roles = GameData.Read<JsonDocument>("res://data/campaign_map_roles.json"); using var recruits = GameData.Read<JsonDocument>("res://tests/fixtures/recruits-no-militia.json");
        var templates = GameData.Read<TemplatesData>("res://assets/imported/templates.json"); int previous = MapAssets.Current;
        try
        {
            foreach (var row in roles.RootElement.GetProperty("maps").EnumerateArray())
            {
                int map = row.GetProperty("map").GetInt32(); if (!MapAssets.Exists(map)) continue;
                MapAssets.Current = map; var data = GameData.Read<MapData>(MapAssets.Path("map.json")); var scenario = GameData.Read<ScenarioData>(MapAssets.Path("scenario.json"));
                foreach (var hero in row.GetProperty("by_hero").EnumerateObject())
                {
                    int player = int.Parse(hero.Name); using var battle = new Skirmish(data, scenario, templates, SkirmishMain.CampaignRules(scenario, player));
                    var expected = hero.Value.GetProperty("ai_settlement_slots").EnumerateArray().Select(s => s.GetInt32()).Order().ToList();
                    // the horde (4) and the animals and hermits (6, 7, 8) also hold single objects of ARMY__02, without a settlement
                    var loaded = battle.Actors.Where(a => a.Source.TemplateFile == "ARMY__02.DAT" && a.Record[3] != player && (a.Record[3] is < 4 or 5)).Select(a => (int)a.Record[3]).Distinct().Order().ToList();
                    Check(expected.SequenceEqual(loaded) && expected.All(battle.AiSlots.Contains), $"B04 map {map}, the participant {player}: the settlements of the AI {string.Join(',', loaded)} (roles {string.Join(',', expected)}; led {string.Join(',', battle.AiSlots)})");
                    var castles = hero.Value.GetProperty("castles").EnumerateObject().SelectMany(s => s.Value.EnumerateArray().Select(c => $"{s.Name}@{c.GetProperty("x").GetInt32()},{c.GetProperty("y").GetInt32()}")).Order().ToList();
                    var stand = battle.Actors.Where(a => a.Record[3] != player && a.Source.TemplateFile == "ARMY__02.DAT" && a.Source.TemplateName == "Замок").Select(a => $"{a.Record[3]}@{a.Cell.X},{a.Cell.Y}").Order().ToList();
                    Check(castles.SequenceEqual(stand), $"B04 map {map}, the participant {player}: the castles {string.Join(' ', stand)} (roles {string.Join(' ', castles)})");
                    Check(battle.HasObjective == castles.Any(c => c.StartsWith("3@")), $"B05 map {map}: the hint about the enemy's castle only where one stands");
                }
                foreach (var c in recruits.RootElement.GetProperty("cases").EnumerateArray().Where(c => c.GetProperty("map").GetInt32() == map && c.GetProperty("owner").GetInt32() == 0))
                {
                    using var battle = new Skirmish(data, scenario, templates, SkirmishMain.CampaignRules(scenario, 0));
                    var record = battle.SpawnForTest(c.GetProperty("tmpl").GetInt32(), new Vector2I(1, 1), 0).Record; var original = Convert.FromHexString(c.GetProperty("rec_hex").GetString()!);
                    // The point is the check's own; +0F and +2E are written by AH = 0 of the unit's script, which the fixture stubs; +28..+2B (FFFFFFFFh, no route) by the route the port attaches.
                    var differ = Enumerable.Range(0, Math.Max(record.Length, original.Length)).Where(i => i is not (>= 4 and <= 11 or 0x0f or 0x2e or >= 0x28 and <= 0x2b)).Where(i => i >= record.Length || i >= original.Length || record[i] != original[i]).ToList();
                    Check(differ.Count == 0, $"B06 map {map}: a new {c.GetProperty("name").GetString()} is the record of A758 (differs at {string.Join(' ', differ.Select(i => $"{i:X2}"))}: {Convert.ToHexString(record)})");
                }
            }
        }
        finally { MapAssets.Current = previous; }
    }
}
