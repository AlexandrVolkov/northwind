using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Text.Json;
using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>Whole walks on the grids of the real maps (docs/route-circles.md, tools/make_route_circles_oracle.py): the search of the port gives the partial routes of 73F5 leg by leg, also where the original goes round for ever.
    /// ROUTE_CIRCLES_GRIDS=file writes the grids for the oracle.</summary>
    private void RouteCircleChecks()
    {
        using var doc = GameData.Read<JsonDocument>("res://tests/fixtures/route-circles.json"); var written = new List<string>(); int legs = 0, circles = 0, cases = 0;
        foreach (var entry in doc.RootElement.GetProperty("maps").EnumerateArray())
        {
            int map = entry.GetProperty("map").GetInt32(); var (open, width, height) = LandGrid(map);
            var bits = new StringBuilder(); for (int i = 0; i < open.Length; i += 4) bits.Append(Convert.ToString((open[i] ? 0 : 8) | (open[i + 1] ? 0 : 4) | (open[i + 2] ? 0 : 2) | (open[i + 3] ? 0 : 1), 16));
            written.Add($"{{\"map\":{map},\"blocked\":\"{bits}\"}}");
            Check(bits.ToString() == entry.GetProperty("blocked").GetString(), $"route-circles: the grid of the map {map} is that of the fixture");
            var search = new OriginalRouteSearch();
            foreach (var one in entry.GetProperty("cases").EnumerateArray())
            {
                int[] Pair(string name) => [.. one.GetProperty(name).EnumerateArray().Select(v => v.GetInt32())];
                var start = Pair("start"); var goal = Pair("goal"); int x = start[0], y = start[1]; string how = one.GetProperty("how").GetString()!, wrong = ""; var seen = new HashSet<(int, int)>(); cases++;
                foreach (var leg in one.GetProperty("legs").EnumerateArray())
                {
                    if (leg[0].GetInt32() != x || leg[1].GetInt32() != y || !seen.Add((x, y))) { wrong = $"the leg {legs} starts at {x},{y}"; break; }
                    var found = search.Find((byte)width, (byte)height, 1, 1, new((byte)x, (byte)y), new((byte)goal[0], (byte)goal[1]), (left, top, _) => left < width && top < height && open[top * width + left]);
                    string route = string.Concat(found.Directions.Select(d => (char)('0' + d))); legs++;
                    if (route != leg[2].GetString()) { wrong = $"from {x},{y} the port goes {route}, the original {leg[2].GetString()}"; break; }
                    foreach (byte d in found.Directions) { x += OriginalRouteSearch.Deltas[d].X; y += OriginalRouteSearch.Deltas[d].Y; }
                }
                bool there = x == goal[0] && y == goal[1], again = seen.Contains((x, y)); if (how == "circle") circles++;
                Check(wrong == "" && there == (how == "arrive") && (how != "circle" || again), $"route-circles: map {map} {start[0]},{start[1]} → {goal[0]},{goal[1]} {how}: {wrong}");
            }
        }
        if (System.Environment.GetEnvironmentVariable("ROUTE_CIRCLES_GRIDS") is { Length: > 0 } file) System.IO.File.WriteAllText(file, $"{{\"maps\":[{string.Join(",", written)}]}}");
        Check(cases >= 100 && circles >= 35 && legs > 300, $"route-circles: {cases} walks, {circles} go round, {legs} searches");
    }
    /// <summary>The cells the leader (ARMY__02 20, one cell; the soldiers walk by the same terrain) can stand on when the map has been loaded, as 7D4C asks for the search; other units do not count as walls.</summary>
    private static (bool[] Open, int Width, int Height) LandGrid(int map)
    {
        var scenario = GameData.Read<ScenarioData>(MapAssets.Dir(map) + "/scenario.json"); var templates = GameData.Read<TemplatesData>("res://assets/imported/templates.json");
        using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(map) + "/map.json"), scenario, templates, SkirmishMain.CampaignRules(scenario, 0));
        var record = new byte[0x36]; record[0] = 2; record[0x0d] = 1; record[0x0e] = 20; record[0x19] = 50; record[4] = record[8] = 16;
        var leader = new SkirmishActor { Source = new ObjectRecord { RuntimeReference = uint.MaxValue }, Record = record, Parameters = Convert.FromHexString(templates.Armies["ARMY__02.DAT"].Templates[20].RawRecordHex) };
        int width = battle.Map.Width, height = battle.Map.Height; var open = new bool[width * height];
        for (int y = 0; y < height; y++) for (int x = 0; x < width; x++) open[y * width + x] = battle.StepAdmission(leader, new Vector2I(x, y)) != 0xff || battle.ActorOf(battle.Occupancy.Cells[width * height + y * width + x]) is { Structure: false, Scenery: false };
        return (open, width, height);
    }
}
