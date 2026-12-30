using System.IO;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void OriginalRouteSearchChecks()
    {
        {   // docs/route-failure.md (C155): the start is forbidden, only (2,2) is free, the target (1,4): 75A5 loops for ever. The core stops at its guard; SearchPath takes it as «no way».
            static bool Free(byte x, byte y, byte d) => x == 2 && y == 2;
            bool threw = false; try { new OriginalRouteSearch().Find(5, 5, 1, 1, new(2, 1), new(1, 4), (x, y, d) => Free(x, y, d)); } catch (InvalidDataException) { threw = true; }
            int loops = Skirmish.SearchLoops; var safe = Skirmish.SafeFind(new OriginalRouteSearch(), 5, 5, 1, 1, new(2, 1), new(1, 4), (x, y, d) => Free(x, y, d));
            Check(threw && !safe.Found && safe.Directions.Length == 0 && Skirmish.SearchLoops == loops + 1, "The endless contour of a walker on a forbidden cell is no way, not a stopped game");
        }
        OriginalPixelDispatchChecks();
        RoutePreparationChecks();
        using var doc = GameData.Read<JsonDocument>("res://tests/fixtures/route-search.json"); var root = doc.RootElement;
        Check(root.GetProperty("format_version").GetInt32() == 1, "Contour search fixture version");
        using var aggregate = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        int count = 0, probes = 0, missing = 0, partial = 0;
        var search = new OriginalRouteSearch();
        foreach (var c in root.GetProperty("cases").EnumerateArray())
        {
            int[] Get(string name) => c.GetProperty(name).EnumerateArray().Select(v => v.GetInt32()).ToArray();
            var size = Get("size"); var footprint = Get("footprint"); var start = Get("start"); var target = Get("target");
            var blocked = Convert.FromHexString(c.GetProperty("blocked").GetString()!); var trace = new List<byte>();
            var terrain = blocked.Select(value => (uint)value).ToArray();
            byte[] properties = new byte[16]; properties[8] = 1;
            var occupancy = new uint[3 * blocked.Length];
            byte[] template = new byte[171]; template[3] = (byte)footprint[0]; template[4] = (byte)footprint[1]; template[0x58] = 8;
            bool Probe(byte x, byte y, byte direction)
            {
                trace.AddRange(new byte[] { x, y, direction });
                return OriginalMovementAdmission.ProbeArea((byte)size[0], (byte)size[1], terrain, properties,
                    occupancy, template, 1, x, y, direction, 0,
                    _ => throw new InvalidOperationException("No objects in the route fixture")).Clear;
            }
            var result = search.Find((byte)size[0], (byte)size[1], (byte)footprint[0], (byte)footprint[1],
                new((byte)start[0], (byte)start[1]), new((byte)target[0], (byte)target[1]), Probe);
            var integrated = search.FindWithAdmission((byte)size[0], (byte)size[1], terrain, properties,
                occupancy, template, 1, 0, _ => throw new InvalidOperationException("No objects in the route fixture"),
                new((byte)start[0], (byte)start[1]), new((byte)target[0], (byte)target[1]));
            Check(integrated.Found == result.Found && integrated.SearchEnd == result.SearchEnd &&
                integrated.Directions.SequenceEqual(result.Directions), $"Contour route with 7D4C admission: {c.GetProperty("name").GetString()}");
            using var stream = new MemoryStream(); using var writer = new BinaryWriter(stream);
            writer.Write(result.Found); writer.Write((ushort)result.Directions.Length); writer.Write(result.Directions);
            writer.Write(result.SearchEnd.X); writer.Write(result.SearchEnd.Y); writer.Write(trace.Count / 3); writer.Write(trace.ToArray()); writer.Flush();
            var bytes = stream.ToArray(); aggregate.AppendData(bytes);
            string hash = Convert.ToHexStringLower(SHA256.HashData(bytes));
            Check(hash == c.GetProperty("sha256").GetString(), $"Native contour route and probe order: {c.GetProperty("name").GetString()}, route={Convert.ToHexString(result.Directions)}, end={result.SearchEnd}, probes={trace.Count / 3}, hash={hash}");
            count++; probes += trace.Count / 3; if (!result.Found) missing++;
            int x = start[0], y = start[1];
            foreach (byte d in result.Directions) { var delta = OriginalRouteSearch.Deltas[d]; x += delta.X; y += delta.Y; }
            if (result.Found && (x != target[0] || y != target[1])) partial++;
        }
        var expected = root.GetProperty("result");
        Check(count == expected.GetProperty("case_count").GetInt32() && probes == expected.GetProperty("probe_count").GetInt32(), "Contour route and probe coverage");
        Check(missing == expected.GetProperty("no_route_count").GetInt32() && partial == expected.GetProperty("partial_count").GetInt32(), "Contour no-path and partial-route outcomes match x86");
        Check(Convert.ToHexStringLower(aggregate.GetHashAndReset()) == expected.GetProperty("sha256").GetString(), "All contour results match original x86");
        OriginalRoutePlanChecks();
    }

    /// <summary>Replays tests/fixtures/route-plan.json (tools/verify_route_plan.py): the planner 72FE with explicit parameters.</summary>
    private void OriginalRoutePlanChecks()
    {
        using var doc = GameData.Read<JsonDocument>("res://tests/fixtures/route-plan.json"); var root = doc.RootElement;
        using var aggregate = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        int count = 0, foundCount = 0; var search = new OriginalRouteSearch();
        foreach (var c in root.GetProperty("cases").EnumerateArray())
        {
            int[] Get(string name) => c.GetProperty(name).EnumerateArray().Select(v => v.GetInt32()).ToArray();
            var size = Get("size"); var footprint = Get("footprint"); var start = Get("start"); var target = Get("target");
            var blocked = Convert.FromHexString(c.GetProperty("blocked").GetString()!); var trace = new List<byte>();
            bool Probe(byte x, byte y, byte direction)
            {
                trace.AddRange(new byte[] { x, y, direction });
                if (x > size[0] - footprint[0] || y > size[1] - footprint[1]) return false;
                for (int yy = y; yy < y + footprint[1]; yy++) for (int xx = x; xx < x + footprint[0]; xx++)
                    if (blocked[yy * size[0] + xx] != 0) return false;
                return true;
            }
            byte half = (byte)(footprint[0] >> 1);
            var result = search.Plan72FE((byte)size[0], (byte)size[1], (byte)footprint[0], new((byte)(start[0] + half), (byte)(start[1] + half)), new((byte)(target[0] + half), (byte)(target[1] + half)), Probe);
            using var stream = new MemoryStream(); using var writer = new BinaryWriter(stream);
            writer.Write(result.Found); writer.Write((ushort)result.Route.Length); writer.Write(result.Route);
            writer.Write(result.End.X); writer.Write(result.End.Y); writer.Write(result.Left); writer.Write(trace.Count / 3); writer.Write(trace.ToArray()); writer.Flush();
            var bytes = stream.ToArray(); aggregate.AppendData(bytes);
            Check(Convert.ToHexStringLower(SHA256.HashData(bytes)) == c.GetProperty("sha256").GetString(), $"Native planner 72FE: {c.GetProperty("name").GetString()}, route={Convert.ToHexString(result.Route)}, end={result.End}, left={result.Left}, probes={trace.Count / 3}");
            count++; if (result.Found) foundCount++;
        }
        var expected = root.GetProperty("result");
        Check(count == expected.GetProperty("case_count").GetInt32() && foundCount == expected.GetProperty("found_count").GetInt32(), "Planner 72FE coverage and outcomes");
        Check(Convert.ToHexStringLower(aggregate.GetHashAndReset()) == expected.GetProperty("sha256").GetString(), "All planner 72FE results match original x86");
    }
}

public partial class TestRunner
{
    private void RouteSearchIntegrationChecks()
    {
        using var battle = CreateSkirmish(); var hero = battle.Hero;
        int width = battle.Map.Width;
        var properties = Convert.FromHexString(battle.Map.SegmentPropertiesHex);
        uint ground = (uint)Enumerable.Range(0, properties.Length / 8).First(i => properties[i * 8] == 0 && battle.Map.Terrain[i] == "ground");
        uint water = (uint)Enumerable.Range(0, properties.Length / 8).First(i => battle.Map.Terrain[i] == "water");
        Array.Fill(battle.Map.Cells, ground); battle.Occupancy.LoadCells(new uint[battle.Occupancy.Cells.Length]);
        foreach (var actor in battle.Actors.Where(a => a != hero)) actor.Health = 0;
        battle.Objective.Health = 100;
        System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(hero.Record.AsSpan(4), 50 * 32 + 16);
        System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(hero.Record.AsSpan(8), 50 * 32 + 16);
        battle.Occupancy.WriteFootprint(1, 1, hero.Record[0x0d], 50 * 32 + 16, 50 * 32 + 16, hero.Id);
        // The native candidate test checks the destination footprint, permitting this diagonal.
        battle.Map.Cells[50 * width + 51] = water; battle.Map.Cells[51 * width + 50] = water;
        battle.ShadowSteps = true;   // 7FA7 of the original runs beside every step of the hero (SkirmishStepShadow)
        var goal = new Godot.Vector2I(53,53);
        int Order(Godot.Vector2I to) => battle.Move([hero.Id], to);   // the original brain only requests the walk (8CA1); 7FA7 searches the route when it starts, so the shape of the route is checked for the adapter only
        Check(Order(goal) == 1 && (battle.IsBrainLed(hero) || hero.Route.SequenceEqual(new Godot.Vector2I[] { new(51,51),new(52,52),new(53,53) })),
            "Live native search chooses three diagonal steps, including original destination-only corner admission");
        for (int i = 0; i < 300 && (hero.Cell != goal || hero.Stepping); i++) battle.Advance(.1);
        Check(hero.Cell == goal && !hero.Stepping && (hero.Record[0x25] & 7) == 3 && battle.GuidedRouteSearches == 0,
            "Ordinary diagonal movement completes on native kernels without distant-order guidance");
        Check(battle.Occupancy.Cells.ToArray().Count(v => v == hero.Id) == 1, "Diagonal movement transfers occupancy without leaving stale cells");
        for (int y = 47; y <= 57; y++) battle.Map.Cells[y * width + 57] = water;
        goal = new(62,53);
        Check(Order(goal) == 1 && (battle.IsBrainLed(hero) || hero.Route.Any(c => c.Y != 53)), "Native contour search starts an ordinary detour around a wall");
        var newlyBlocked = default(Godot.Vector2I);
        if (!battle.IsBrainLed(hero))
        {
        // Invalidate the planned first step; the actor must reject it and keep the final order.
        newlyBlocked = hero.Route.Peek(); battle.Map.Cells[newlyBlocked.Y * width + newlyBlocked.X] = water;
        battle.Advance(1.0 / battle.Rules.TicksPerSecond);
        // 7FF0: a refused step (FFh) releases the route and searches again from the current cell (8120, 73F5, 802C), within the allowance [1C61].
        Check(hero.Cell != newlyBlocked && hero.Goal == goal && !hero.Route.Contains(newlyBlocked),
            "A newly blocked native route is released and searched again before entry while preserving its destination");
        }
        for (int i = 0; i < 1200 && (hero.Cell != goal || hero.Stepping); i++) battle.Advance(.1);
        Check(hero.Cell == goal && !hero.Stepping, $"Movement rebuilds an obstructed route and reaches the far side: {hero.Cell}");
        Check(battle.Occupancy.Cells.ToArray().Count(v => v == hero.Id) == 1, "Obstacle replanning preserves a single live occupancy footprint");        if (!battle.IsBrainLed(hero))
        // A route that ends short of the goal of the order is rebuilt by the step itself (7FA7: the end of the route, the cell is not the goal, 73F5), not left to the planner of the skirmish.
        {
            int before = Skirmish.RouteEndRebuilds; var start = hero.Cell; var farGoal = new Godot.Vector2I(start.X, start.Y + 8);
            for (int y = 1; y <= 8; y++) battle.Map.Cells[(start.Y + y) * width + start.X] = ground;
            hero.Goal = farGoal; hero.ReplanTimer = 1000;
            Check(hero.Route.Set([start, new(start.X, start.Y + 1), new(start.X, start.Y + 2), new(start.X, start.Y + 3)]), "The short route is stored");
            for (int i = 0; i < 400 && (hero.Cell != farGoal || hero.Stepping); i++) battle.Advance(.1);
            Check(hero.Cell == farGoal && Skirmish.RouteEndRebuilds > before, $"A route that ends short of the goal is rebuilt at its end and the unit arrives: {hero.Cell}, rebuilds {Skirmish.RouteEndRebuilds - before}");
        }
        if (!battle.IsBrainLed(hero)) Check(battle.ShadowStepCount >= 10 && battle.ShadowStepDifferences == 0,
            $"The ported route step 7FA7 gives the answer of the adapter on every step of the hero ({battle.ShadowStepCount} steps, {battle.ShadowStepSkipped} not shadowed, {battle.ShadowStepDifferences} differences: {battle.ShadowStepFirstDifference})");
    }

    /// <summary>The path of the port (AStar, <see cref="Skirmish.ProvisionalGuidance"/>) is not for the units of the original AI: at the bottom of a long pocket 73F5 gives no step, and the walk ends (8021..802A, AH = 1), as in the original.
    /// The player's units and the improved AI still get it.</summary>
    private void GuidanceOwnerChecks()
    {
        (int Searches, int OfAi, int Walked, Godot.Vector2I Cell) Run(byte team, bool improved)
        {
            using var battle = CreateSkirmish(); battle.AiEnabled = false; battle.ImprovedAi = improved; int width = battle.Map.Width;
            var properties = Convert.FromHexString(battle.Map.SegmentPropertiesHex); uint Tile(string kind) => (uint)Enumerable.Range(0, properties.Length / 8).First(i => battle.Map.Terrain[i] == kind && (kind != "ground" || properties[i * 8] == 0));
            foreach (var actor in battle.Actors.Where(a => a != battle.Hero)) actor.Health = 0; battle.Objective.Health = 100;   // the battle goes on
            Array.Fill(battle.Map.Cells, Tile("ground")); battle.Occupancy.LoadCells(new uint[battle.Occupancy.Cells.Length]); uint water = Tile("water");
            for (int x = 20; x <= 51; x++) battle.Map.Cells[49 * width + x] = battle.Map.Cells[51 * width + x] = water;
            battle.Map.Cells[50 * width + 51] = water;
            var unit = battle.SpawnForTest(11, new(50, 50), team); battle.Diplomacy.Hostile.AsSpan().Clear();
            void Order() { unit.Goal = new(60, 50); unit.Record[0x22] = 60; unit.Record[0x23] = 50; unit.Record[0x2d] = 0x20; unit.Record[0x14] = 1; }
            Order(); int walked = 0;
            for (int t = 0; t < 120; t++) { battle.Advance(1 / 18.2); if (unit.Cell.X < 50) walked = Math.Max(walked, 50 - unit.Cell.X); }
            return (battle.GuidedRouteSearches, battle.GuidedAiSearches, walked, unit.Cell);
        }
        var ai = Run(1, false); var player = Run(0, false); var improvedAi = Run(1, true);
        Check(ai is { Searches: 0, Walked: 0 }, $"A unit of the original AI stops where 73F5 gives no step ({ai})");
        Check(player.Searches > 0 && player.OfAi == 0 && player.Walked > 3 && improvedAi.OfAi > 0 && improvedAi.Walked > 3, $"The path of the port still leads the player's unit and the improved AI's ({player}, {improvedAi})");
    }

    /// <summary>tests/fixtures/route-oracle.json: the original 73F5 on a snapshot of the live game (tools/verify_snapshot_route.py) gives the same partial paths for far goals as the port with the admission of the skirmish.</summary>
    private void RouteOracleChecks()
    {
        using var battle = CreateSkirmish(); battle.ProvisionalGuidance = false;
        var u = battle.Actors.First(a => a.Team == 0 && a.Source.TemplateName == "Ополченец");
        using var reference = GameData.Read<System.Text.Json.JsonDocument>("res://tests/fixtures/route-oracle.json");
        var search = new OriginalRouteSearch(); int matched = 0, total = 0;
        foreach (var c in reference.RootElement.GetProperty("cases").EnumerateArray())
        {
            var goal = c.GetProperty("goal"); total++;
            var r = search.Find((byte)battle.Map.Width, (byte)battle.Map.Height, 1, 1, new(21, 29), new((byte)goal[0].GetInt32(), (byte)goal[1].GetInt32()), (l, t, d) => battle.CanStand(u, new Godot.Vector2I(l, t)));
            if (string.Concat(r.Directions) == c.GetProperty("directions").GetString()) matched++;
        }
        Check(matched == total && total == 4, $"Far-goal partial paths equal the original's on the live snapshot ({matched} of {total})");
    }
}
