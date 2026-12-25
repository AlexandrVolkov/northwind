using System;
using System.Buffers.Binary;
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
        CirclesLeftChecks(doc.RootElement); CircleWalkChecks(); FarBlockChecks();
    }
    /// <summary>The exception the user asked for (25.12): the player's unit does not go round. The walks of the fixture through <see cref="Skirmish.SearchPath"/>, the unit put at the end of every route: the guidance takes over exactly where the
    /// original goes round (or stops, as before), the routes until then are those of 73F5; a journal before the version 17 and a unit of the original AI go round as the original does.</summary>
    private void CirclesLeftChecks(JsonElement fixture)
    {
        int circles = 0, arrived = 0, loops = 0, ended = 0;
        foreach (var entry in fixture.GetProperty("maps").EnumerateArray())
        {
            int map = entry.GetProperty("map").GetInt32();
            foreach (string who in new[] { "player", "old", "ai" })
            {
                using var battle = CircleBattle(map, who); int team = who == "ai" ? 1 : 0; int area = battle.Map.Width * battle.Map.Height;
                foreach (var a in battle.Actors.Where(a => a is { Structure: false, Scenery: false }).ToArray()) battle.Occupancy.ClearReference(a.Id);
                var unit = battle.SpawnForTest(20, battle.Hero.Cell, team); battle.Occupancy.ClearReference(unit.Id); var wrong = new List<string>(); int number = -1;
                foreach (var one in entry.GetProperty("cases").EnumerateArray())
                {
                    number++; Vector2I Cell(JsonElement c) => new(c[0].GetInt32(), c[1].GetInt32());
                    var goal = Cell(one.GetProperty("goal")); string how = one.GetProperty("how").GetString()!; var legs = one.GetProperty("legs").EnumerateArray().ToArray(); int left = battle.CirclesLeft, guided = battle.GuidedRouteSearches;
                    void Stand(Vector2I cell) { BinaryPrimitives.WriteUInt32LittleEndian(unit.Record.AsSpan(4), (uint)cell.X * 32 + 16); BinaryPrimitives.WriteUInt32LittleEndian(unit.Record.AsSpan(8), (uint)cell.Y * 32 + 16); }
                    unit.GuidanceGoal = unit.SearchedGoal = null; Stand(Cell(one.GetProperty("start"))); int leg = 0, at = -1; string native = "";
                    for (int k = 0; k < 60 && unit.Cell != goal; k++)
                    {
                        var path = battle.SearchPath(unit, goal); bool led = battle.GuidedRouteSearches > guided; if (led && at < 0) at = leg;
                        if (!led)
                        {
                            if (leg == legs.Length) { native = "round"; break; }   // the circle of the original is closed: it goes on so for ever
                            string route = string.Concat(path.Zip(path.Skip(1), (a, b) => (char)('0' + Array.FindIndex(OriginalRouteSearch.Deltas.ToArray(), d => new Vector2I(d.X, d.Y) == b - a)))); if (route != legs[leg][2].GetString()) { native = $"leg {leg} {route}"; break; }
                            leg++;
                        }
                        if (path.Count < 2) break; Stand(path[^1]);
                    }
                    int over = battle.CirclesLeft - left; bool circle = how == "circle"; if (who == "player" && circle) { circles++; if (unit.Cell == goal) arrived++; }
                    // A route that comes back to its own cell (the last leg of some circles) was no way for the guidance before the exception either. The others are seen at their last leg, the one that ends where a search has started.
                    int bx = 0, by = 0; if (circle) foreach (char d in legs[^1][2].GetString()!) { bx += OriginalRouteSearch.Deltas[d - '0'].X; by += OriginalRouteSearch.Deltas[d - '0'].Y; }
                    bool loop = circle && bx == 0 && by == 0; if (who == "player" && loop) loops++;
                    bool right = who switch { "player" => native == "" && over == (circle && !loop ? 1 : 0) && (how == "arrive" ? at < 0 : at == legs.Length - 1), "old" => over == 0 && (circle && !loop ? native == "round" && at < 0 : native == "" && at == (how == "arrive" ? -1 : legs.Length - 1)), _ => over == 0 && at < 0 && native == (circle ? "round" : "") };
                    if (!right) wrong.Add($"{number} {how}: {native}, {over} circles left, guided from the leg {at} of {legs.Length}"); ended++;
                }
                Check(wrong.Count == 0, $"circles-left: map {map}, {who}: {string.Join("; ", wrong.Take(4))}");
            }
        }
        GD.Print($"circles-left: {arrived} of {circles} circles of the original end at the goal, {loops} of them routes back to their own cell"); Check(circles >= 35 && arrived == circles, $"circles-left: {arrived} of {circles} circles end at the goal, {ended} walks");
    }
    private static Skirmish CircleBattle(int map, string who)
    {
        var scenario = GameData.Read<ScenarioData>(MapAssets.Dir(map) + "/scenario.json"); var rules = SkirmishMain.CampaignRules(scenario, 0); rules.OldCircles = who == "old";
        return new Skirmish(GameData.Read<MapData>(MapAssets.Dir(map) + "/map.json"), scenario, GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules) { AiEnabled = false, ImprovedAi = false };
    }
    /// <summary>The walk itself on the map 8, by the updates of the battle: the leader of the player gets one order from (1,52) to (127,73). The way out of the valley leads by (37,61) again. "plain": without the help of the flow, the way the units of the original AI take.</summary>
    private void CircleWalkChecks()
    {
        foreach (string who in new[] { "player", "old", "plain" })
        {
            using var battle = CircleBattle(8, who); battle.LocalVictory = false; var goal = new Vector2I(127, 73); battle.PlainPaths = who == "plain"; var hero = battle.SpawnForTest(20, new(1, 52), 0);
            foreach (var a in battle.Actors.Where(a => a is { Structure: false, Scenery: false } && a != hero).ToArray()) a.Health = 0;
            battle.Diplomacy.Hostile.AsSpan().Clear(); battle.Move([hero.Id], goal); int updates = 0, back = 0; bool there = false;
            for (; updates < 4000 && hero.Cell.X < 126; updates++) { battle.Advance(1 / 18.2); bool now = hero.Cell.DistanceSquaredTo(new(37, 61)) <= 2; if (now && !there) back++; there = now; }
            string end = $"{who}: {hero.Cell} after {updates} updates, {back} times at (37,61), {battle.CirclesLeft} circles left, {battle.GuidedRouteSearches} guided searches"; GD.Print("circle-walk " + end);
            Check(who == "player" ? hero.Cell.X >= 126 && back <= 2 && battle.CirclesLeft == 1 : hero.Cell.X < 60 && back > 3 && battle.CirclesLeft == 0 && battle.GuidedRouteSearches == 0, "circles-left: the walk over the map 8, " + end);
        }
    }
    /// <summary>A soldier who stands in the only passage of the map 8, (101,53), 24 cells from the unit: the guidance leads the unit up to him, before the version 17 it gave no way at all and the unit stood for good.</summary>
    private void FarBlockChecks()
    {
        foreach (string who in new[] { "player", "old" })
        {
            using var battle = CircleBattle(8, who); var goal = new Vector2I(127, 73); foreach (var a in battle.Actors.Where(a => a is { Structure: false, Scenery: false }).ToArray()) battle.Occupancy.ClearReference(a.Id);
            var hero = battle.SpawnForTest(20, new(77, 53), 0); hero.GuidanceGoal = goal; int free = battle.SearchPath(hero, goal).Count;
            battle.Rules.OldCircles = who == "old"; var plug = battle.SpawnForTest(11, new(101, 53), 0); for (int k = 0; k < 40; k++) battle.Advance(1 / 18.2);   // the grids are made again
            Teleport(battle, plug, 101 * 32 + 16, 53 * 32 + 16); Teleport(battle, hero, 77 * 32 + 16, 53 * 32 + 16); hero.GuidanceGoal = goal; var path = battle.SearchPath(hero, goal); string end = $"{free} steps without the soldier, {path.Count} with him ({path[^1]})";
            Check(free > 10 && path.Count > 10 == (who == "player"), $"circles-left: a soldier in the passage (101,53), {who}: {end}");
        }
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
