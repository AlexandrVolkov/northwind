using Godot;
using Northwind;
using System.Buffers.Binary;
using System.Reflection;
using System.Text.Json;

public partial class TestRunner
{
    private static T LegendAiWorld<T>(Skirmish b, string type, int? owner = null) => (T)Activator.CreateInstance(
        typeof(Skirmish).GetNestedType(type, BindingFlags.NonPublic)!, BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic,
        null, owner is { } p ? [b, p] : [b], null)!;
    private static (uint X, uint Y) LegendBuildPoint(byte[] raw, Vector2I cell) =>
        ((uint)(cell.X * 32 + ((raw[3] << 4) & 16)), (uint)(cell.Y * 32 + ((raw[4] << 4) & 16)));
    private static void LegendQueueBuild(SkirmishActor builder, byte template, (uint X, uint Y) start, (uint X, uint Y) end)
    {
        builder.Record[0x22] = template; builder.Record[0x14] = 0x58;
        BinaryPrimitives.WriteUInt16LittleEndian(builder.Record.AsSpan(0x29), (ushort)start.X);
        BinaryPrimitives.WriteUInt16LittleEndian(builder.Record.AsSpan(0x2b), (ushort)start.Y);
        BinaryPrimitives.WriteUInt16LittleEndian(builder.Record.AsSpan(0x2d), (ushort)end.X);
        BinaryPrimitives.WriteUInt16LittleEndian(builder.Record.AsSpan(0x2f), (ushort)end.Y);
    }
    // Deliberately flat controlled terrain: the reservation must be the reason for rejection,
    // rather than pre-existing trees, range, occupancy or an unexplored square.
    private void LegendFlatBuildingArea(Skirmish b, Rect2I site)
    {
        var templates = GameData.Read<TemplatesData>("res://assets/imported/templates.json");
        var mask = templates.Armies["ARMY__02.DAT"].Templates[13].Construction.TerrainMask.ToArray();
        var properties = Convert.FromHexString(b.Map.SegmentPropertiesHex);
        uint tile = b.Map.Cells.Select(v => v & 0xffff).Distinct().First(t => OriginalConstructionRules.ProbePlacement(8, 8,
            Enumerable.Repeat(t, 64).ToArray(), properties, new uint[192], 2, 2, mask, 128, 128).Status == ConstructionPlacementStatus.Clear);
        var area = site.Grow(9).Intersection(new Rect2I(0, 0, b.Map.Width, b.Map.Height));
        for (int y = area.Position.Y; y < area.End.Y; y++) for (int x = area.Position.X; x < area.End.X; x++) b.Map.Cells[y * b.Map.Width + x] = tile;
        Array.Fill(b.FogMap, (byte)0);
    }
    private void RemakeLegendBuildingChecks()
    {
        int previous = MapAssets.Current;
        try
        {
            using var config = GameData.Read<JsonDocument>("res://data/remake_legends.json");
            foreach (var row in config.RootElement.GetProperty("legends").EnumerateArray())
            {
                var a = row.GetProperty("square"); var square = new Rect2I(a[0].GetInt32(), a[1].GetInt32(), a[2].GetInt32(), a[2].GetInt32());
                LegendBuildingGates(square, row.GetProperty("id").GetString()!);
            }
            LegendQueuedBuilding(false, true); LegendQueuedBuilding(true, true); LegendQueuedBuilding(true, false); LegendStrategicEligibilityCheck();
        }
        finally { MapAssets.Current = previous; }
    }
    private void LegendBuildingGates(Rect2I square, string key)
    {
        using var b = StrongBattle(1, 1); b.AiEnabled = false; LegendFlatBuildingArea(b, square);
        const byte owner = 3, army = 2, tower = 13;
        var castle = b.Actors.First(a => a.Record[3] == owner && a.Index02 == 2);
        var home = square.Position.X >= 5 ? square.Position + new Vector2I(-5, 2) : new Vector2I(square.End.X + 4, square.Position.Y + 2);   // Claude 31.12: Polevik's square lies at the left edge
        Teleport(b, castle, (uint)(home.X * 32), (uint)(home.Y * 32 + 16));
        var raw = Convert.FromHexString(GameData.Read<TemplatesData>("res://assets/imported/templates.json").Armies["ARMY__02.DAT"].Templates[tower].RawRecordHex);
        var cell = square.Position + Vector2I.One; var point = LegendBuildPoint(raw, cell);
        var probe = LegendAiWorld<IBuilderWorld>(b, "SkirmishBuilderWorld", owner);
        var check = LegendAiWorld<IBuildCheckWorld>(b, "SkirmishBuildCheckWorld", owner);
        var orders = LegendAiWorld<IAiOrdersWorld>(b, "AiSquadWorld");
        Check(probe.Probe(tower, army, point.X, point.Y, out _) == BuilderProbe.Clear, $"{key}: native builder admits the unreserved footprint");
        Check(check.CreationProbe(tower, army, (byte)(raw[0x77] & 3), point.X, point.Y) == BuilderProbe.Clear, "The actual creation probe also admits it before activation");
        Check(orders.PlacementAllowed(tower, army, owner, point.X, point.Y), "The real AI planning adapter allows this candidate before activation");
        var adjacentCells = Enumerable.Range(square.Position.Y + 1, square.Size.Y - 1)
            .SelectMany(y => new[] { new Vector2I(square.Position.X - 1, y), new Vector2I(square.End.X + 1, y) })
            .Concat(Enumerable.Range(square.Position.X + 1, square.Size.X - 1)
                .SelectMany(x => new[] { new Vector2I(x, square.Position.Y - 1), new Vector2I(x, square.End.Y + 1) }));
        var adjacent = adjacentCells.Select(c => LegendBuildPoint(raw, c)).First(p => probe.Probe(tower, army, p.X, p.Y, out _) == BuilderProbe.Clear);
        Check(probe.Probe(tower, army, adjacent.X, adjacent.Y, out _) == BuilderProbe.Clear, "The adjacent positive control is admitted before activation");
        var horde = LegendAiWorld<IBuilderWorld>(b, "SkirmishBuilderWorld", b.Rules.HordeSlot);
        Check(horde.Probe(10, 1, point.X, point.Y, out _) == BuilderProbe.Clear, "The actual ARMY01 horde tower is also admitted before activation");
        b.TakeLegends();
        Check(horde.Probe(10, 1, point.X, point.Y, out _) == BuilderProbe.Rejected, "The horde's own army is subject to the same reservation");
        Check(probe.Probe(tower, army, point.X, point.Y, out _) == BuilderProbe.Rejected, "The builder gate rejects an otherwise admitted reserved footprint");
        Check(check.CreationProbe(tower, army, (byte)(raw[0x77] & 3), point.X, point.Y) == BuilderProbe.Rejected, "The mine/mill creation-site gate rejects it too");
        Check(!orders.PlacementAllowed(tower, army, owner, point.X, point.Y), "The actual AI planning adapter cannot order the reserved candidate");
        var edge = LegendBuildPoint(raw, new(square.Position.X, square.Position.Y + 1));
        Check(probe.Probe(tower, army, edge.X, edge.Y, out _) == BuilderProbe.Rejected, "One overlapping column of an even-sized building is enough to reject it");
        Check(probe.Probe(tower, army, adjacent.X, adjacent.Y, out _) == BuilderProbe.Clear, "A footprint merely touching the reserved edge stays allowed for AI");
        var player = LegendAiWorld<IBuilderWorld>(b, "SkirmishBuilderWorld", b.Rules.PlayerSlot);
        Check(player.Probe(tower, army, point.X, point.Y, out _) == BuilderProbe.Clear, "The player's ordinary construction remains allowed");
        var resident = b.LocalLegends.Single(s => s.Key == key).Actor;
        if (resident != null) resident.Health = 0; // A changed terrain may instead keep the bear's birth pending.
        Check(probe.Probe(tower, army, point.X, point.Y, out _) == BuilderProbe.Rejected, "A dead or pending legend's square remains reserved for AI");
        GD.Print($"C167 building gates {key}: actual builder/creation/planner and player exemption PASS");
    }
    private void LegendQueuedBuilding(bool line, bool legends)
    {
        using var b = StrongBattle(1, 1); b.AiEnabled = false;
        var square = new Rect2I(1, 60, 8, 8); LegendFlatBuildingArea(b, square);
        var builder = b.Actors.First(a => a.Record[3] == 3 && a.Index02 == 2);
        Teleport(b, builder, 4 * 32, 55 * 32 + 16);   // Claude 31.12: the square lies at the left edge, so the line comes down into it
        byte index = line ? (byte)25 : (byte)13;
        var raw = Convert.FromHexString(GameData.Read<TemplatesData>("res://assets/imported/templates.json").Armies["ARMY__02.DAT"].Templates[index].RawRecordHex);
        var start = LegendBuildPoint(raw, line ? new(4, 57) : new(4, 61));
        var end = LegendBuildPoint(raw, line ? new(4, 71) : new(4, 61));
        LegendQueueBuild(builder, index, start, end); // The order predates rule activation.
        b.SetAiResources(3, new(10000, 10000, 10000, 1000));
        if (legends) b.TakeLegends();
        int count = b.Actors.Count; var money = b.AiResources(3); var occupancy = b.Occupancy.Cells.ToArray();
        using var loaded = legends ? WorldImage.Read(WorldImage.Write(b), GameData.Read<TemplatesData>("res://assets/imported/templates.json"), b.Rules) : null;
        b.EnemyBuild(b.Find(builder.Id)!); // Use the same public reference lookup on both worlds (including its lazy index).
        if (loaded != null)
        {
            loaded.EnemyBuild(loaded.Find(builder.Id)!);
            string diff = WorldImage.Differ(b, loaded);
            Check(diff == "", $"A saved pending construction is cancelled in the whole same world ({diff})");
        }
        GD.Print($"C167 queued build line={line} legends={legends}: made={b.Actors.Count - count}, money={money}->{b.AiResources(3)}");
        if (legends)
        {
            Check(b.Actors.Count == count && b.AiResources(3) == money && b.Occupancy.Cells.SequenceEqual(occupancy), "A pre-existing reserved command makes no object, writes no footprint and spends nothing");
            Check(builder.Record[0x22] == 0xff && (builder.Record[0x14] & 7) == 0, "The whole stale command is cancelled, including an allowed prefix of a crossing line");
        }
        else Check(b.Actors.Count > count && b.AiResources(3) != money, "The original unreserved line really builds and pays: the rule-off path is intact");
    }
    private void LegendStrategicEligibilityCheck()
    {
        using var b = LegendHitBattle(); var legend = b.LocalLegends[0].Actor!;
        var national = (uint[])b.Diplomacy.Hostile.Clone();
        var victim = b.SpawnForTest(0, legend.Cell + new Vector2I(2, 0), 1);
        LegendControlledHit(b, legend, victim);
        Check(!victim.Alive && b.Diplomacy.Hostile.SequenceEqual(national) && b.Diplomacy.Relations[3, Skirmish.LegendOwner] == 0,
            "An actual legend kill does not create a national contact or war with the neighbor");
        b.WarForTest(3, 0); // Positive control: a genuine national foe remains eligible.
        national = (uint[])b.Diplomacy.Hostile.Clone();
        var world = LegendAiWorld<IAiTurnWorld>(b, "AiTurnWorld");
        for (int k = 0; k < OriginalAiTurn.PlanCount; k++)
        {
            var plan = world.Block(3).Slice(OriginalAiTurn.Plans + k * OriginalAiTurn.PlanSize, OriginalAiTurn.PlanSize);
            plan.Clear(); plan[0] = 0xff;
        }
        // Controlled census strength, deliberately above the native weak threshold for both
        // the neutral legend chain and the positive-control foe. Zero relation must exclude 5.
        BinaryPrimitives.WriteUInt32LittleEndian(world.Block(3).Slice(0x19f1), 1000000);
        BinaryPrimitives.WriteUInt32LittleEndian(world.Block(0).Slice(0x19f1), 500000);
        BinaryPrimitives.WriteUInt32LittleEndian(world.Block(Skirmish.LegendOwner).Slice(0x19f1), 500000);
        world.Block(3)[0x1a27] |= 1;
        for (int n = 0; n < 8; n++)
        {
            BinaryPrimitives.WriteUInt32LittleEndian(world.Block(3).Slice(1), 0x3e); // +42h reaches the native decision phase.
            OriginalAiTurn.Decide(world, 3, 0, (uint)b.Map.Width, new uint[16]);
        }
        Check(!OriginalAiTurn.HasPlanFor(world.Block(3), Skirmish.LegendOwner), "The actual native strategic turn cannot nominate the nationally unknown legend chain");
        Check(OriginalAiTurn.HasPlanFor(world.Block(3), 0), "The same native turn still makes a plan against a genuine national foe");
        Check(b.Diplomacy.Hostile.SequenceEqual(national) && b.Diplomacy.Relations[3, Skirmish.LegendOwner] == 0,
            "Strategic evaluation preserves national masks and keeps legends outside diplomacy");
    }

}
