using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>The player's bridge (docs/bridges.md): a line across water is paid per segment and laid as bridge objects.</summary>

    private static void BuildTestFactory(Skirmish battle)
    {
        battle.GrantPeople(8);
        for (int r = 4; r < 14; r++)
            for (int dy = -r; dy <= r; dy++)
                for (int dx = -r; dx <= r; dx++)
                {
                    var cell = battle.PlayerCastle.Cell + new Vector2I(dx, dy);
                    if (Math.Max(Math.Abs(dx), Math.Abs(dy)) != r || battle.ProbeFactory(cell).Status != ConstructionPlacementStatus.Clear) continue;
                    var factory = battle.BuildFactory(cell);
                    if (factory == null) continue;
                    for (int t = 0; t < (int)(300 * 18.2) && factory.ConstructionRemaining > 0; t++) battle.Advance(1 / 18.2);
                    return;
                }
    }
    private void BridgeChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        var hero = battle.Hero;
        void Run(double seconds) { for (int t = 0; t < (int)(seconds * 18.2); t++) battle.Advance(1 / 18.2); }
        // Four water columns (the hero cannot stand on any of them) between two land cells: two segments of 2×2 at x+1 and x+3 cover them.
        Vector2I? start = null, end = null; int bx = 0, by = 0;
        for (int y = 3; y < battle.Map.Height - 3 && start == null; y++)
            for (int x = 3; x < battle.Map.Width - 8 && start == null; x++)
            {
                bool water = Enumerable.Range(0, 4).All(k => !battle.CanStand(hero, new(x + k, y)) && !battle.CanStand(hero, new(x + k, y - 1)));
                if (water && battle.CanStand(hero, new(x - 1, y)) && battle.CanStand(hero, new(x + 4, y)) && battle.BridgeCellFree(new(x + 1, y)) && battle.BridgeCellFree(new(x + 3, y)))
                { start = new(x, y - 1); end = new(x + 3, y - 1); bx = x; by = y; }
            }
        Check(start != null, "A river stretch for a bridge exists on the map");
        Check(battle.BuildBridge(start!.Value, end!.Value) == 0, "Without a factory no bridge is laid (they are built through the factory)");
        BuildTestFactory(battle);
        Check(battle.Actors.Any(Skirmish.IsFactory), "The player builds a factory");
        var before = battle.Resources; int actors = battle.Actors.Count;
        int laid = battle.BuildBridge(start!.Value, end!.Value);
        var cells = battle.BridgeCells(start.Value, end.Value);
        Check(laid > 0 && laid == cells.Count, $"The bridge lays one segment per step of the line ({laid} of {cells.Count})");
        Check(battle.Actors.Skip(actors).All(a => a.Source.TemplateIndex == 7 && a.Team == 0 && a.Record[3] == 0), "The segments are bridge objects of the player");
        var price = Skirmish.Price(battle.BridgeTemplate);
        Check(before.First - battle.Resources.First == price.First * (uint)laid && before.Second - battle.Resources.Second == price.Second * (uint)laid, "The wallet is charged per segment");
        Run(400);
        var built = battle.Actors.Skip(actors).Where(a => a.Index02 == 7).ToList();
        Check(built.All(a => a.ConstructionRemaining <= 0) && built.All(a => a.Record[0x0d] == 0), "The segments finish in the bridge plane 0");
        Check(cells.Select(c => battle.CanStand(hero, c)).Any(ok => ok) && built.Any(a => battle.CanStand(hero, a.Cell)), "A unit can stand on a finished bridge");
        // The hero walks across: the four columns are water, so he can only get over by the bridge.
        System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(hero.Record.AsSpan(4), (uint)((bx - 1) * 32 + 16)); System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(hero.Record.AsSpan(8), (uint)(by * 32 + 16));
        GD.Print("BRIDGECELLS " + string.Join(",", Enumerable.Range(-1, 6).Select(k => $"{bx + k}:{battle.CanStand(hero, new(bx + k, by))}")) + " segs " + string.Join(" ", built.Select(a => $"{a.Cell}/{a.Record[0x0d]}/{a.Health}/{a.Parameters[0x46]}")));
        battle.Move([hero.Id], new Vector2I(bx + 4, by)); Run(30);
        Check(hero.Cell.X >= bx + 3, $"The hero crosses the river by the bridge ({hero.Cell}, wanted {bx + 4},{by})");
        var kept = battle.Resources;   // the tax may have come since the bridge was laid (docs/tax.md)
        Check(battle.BuildBridge(new(0, 0), new(3, 0)) == 0 && battle.Resources == kept, "A refused first segment costs nothing");
    }
}

public partial class TestRunner
{
    /// <summary>The fence (ARMY__02 5, built through the factory like the bridge): a line of one-cell segments whose ends take their own shapes and which units cannot walk through.</summary>
    private void FenceChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        var hero = battle.Hero;
        BuildTestFactory(battle);
        battle.LineIndex = 5;
        Vector2I? start = null;
        for (int r = 6; r < 16 && start == null; r++)
            for (int dx = -r; dx <= r && start == null; dx++)
            {
                var c = battle.PlayerCastle.Cell + new Vector2I(dx, r);
                if (Enumerable.Range(0, 5).All(k => battle.BridgeCellFree(c + new Vector2I(k, 0)) && battle.CanStand(hero, c + new Vector2I(k, 0)))) start = c;
            }
        Check(start != null, "A free stretch for a fence exists");
        int laid = battle.BuildBridge(start!.Value, start.Value + new Vector2I(4, 0));
        Check(laid == 5, $"The fence lays one segment per cell ({laid})");
        for (int t = 0; t < (int)(200 * 18.2); t++) battle.Advance(1 / 18.2);
        var segments = battle.Actors.Where(a => a.Index02 == 5).OrderBy(a => a.Cell.X).ToList();
        Check(segments.Count == 5 && segments.All(a => a.Alive && a.ConstructionRemaining <= 0), "The fence segments are built");
        // A branch hanging from the middle makes a T: a horizontal line is shape 0 everywhere, the branch and the junction take other shapes.
        int branch = battle.BuildBridge(start.Value + new Vector2I(2, 1), start.Value + new Vector2I(2, 3));
        for (int t = 0; t < (int)(200 * 18.2); t++) battle.Advance(1 / 18.2);
        var all = battle.Actors.Where(a => a.Index02 == 5).ToList();
        Check(branch == 3 && all.Select(a => a.Record[0x22]).Distinct().Count() >= 2, $"A branch gives the fence more shapes ({string.Join(",", all.Select(a => a.Record[0x22]))})");
        Check(segments.All(a => !battle.CanStand(hero, a.Cell)), "Units cannot stand on a fence");
    }
}

public partial class TestRunner
{
    /// <summary>Repair (the «Ремонт» button) pays per condition step and restores a damaged building; a destroyed building falls apart and disappears.</summary>
    /// <summary>The ruins of the horde's buildings (map 3): ARMY__01 117B..11C0 make the types 16h..1Ah with the frame and the owner of the collapsed building, drawn from the ARMY__01 sprite.</summary>
    private void Army01RuinChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.EnemySlot = 4;   // the settlement of Teymur (ARMY__01): the skirmish loads the objects of the player's and the enemy's slots only
        using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(3) + "/map.json"), GameData.Read<ScenarioData>(MapAssets.Dir(3) + "/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules) { AiEnabled = false };
        var buildings = battle.Actors.Where(a => a.Alive && a.Structure && a.ConstructionRemaining <= 0 && a.Source.TemplateFile == "ARMY__01.DAT" && a.Parameters.Length > 0x50 && a.Parameters[0x50] is >= 0x16 and <= 0x1a).ToList();
        Check(buildings.Count > 0, $"Map 3 has buildings of the horde with a ruin DAT[50] ({buildings.Count})");
        var kill = typeof(Skirmish).GetMethod("Bury", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance)!;
        var types = new HashSet<byte>();
        foreach (var b in buildings.GroupBy(b => b.Parameters[0x50]).Select(g => g.First())) { b.Record[0x19] = 0; kill.Invoke(battle, [b]); types.Add(b.Parameters[0x50]); }
        for (int t = 0; t < 12 && buildings.Any(b => b.Collapsing); t++) battle.Advance(1 / 18.2);
        var ruins = battle.PoolRuins.Where(r => r[1] == 1).ToList();
        Check(ruins.Count == types.Count && ruins.All(r => types.Contains(r[0]) && BitConverter.ToUInt32(r, 0x18) > 0x1300), $"Each struck horde building leaves its ruin DAT[50] in the pool, ARMY__01 117B..11C0 ({string.Join(" ", ruins.Select(r => r[0].ToString("X2")))} for {string.Join(" ", types.Select(t => t.ToString("X2")))})");
        Check(ruins.All(r => buildings.Any(b => b.Record[3] == r[2] && b.Frame == BitConverter.ToUInt16(r, 3))), "The ruin keeps the frame (+3) and the owner (+2) of its building");
    }

    private void RepairChecks()
    {
        Army01RuinChecks();
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        void Run(double seconds) { for (int t = 0; t < (int)(seconds * 18.2); t++) battle.Advance(1 / 18.2); }
        BuildTestFactory(battle);
        var factory = battle.Actors.First(Skirmish.IsFactory);
        int full = factory.Template.InitialCondition;
        factory.Record[0x19] = (byte)(full - 30);
        var before = battle.Resources;
        Check(battle.StartRepair(factory) && factory.Record[0x14] == 0x48, "«Ремонт» gives the script the next action 1"); battle.Advance(1 / 18.2);
        Check(battle.Mending(factory), "The script mends the building with +0F = 1: the panel holds only «Отмена»");
        Check(battle.StopProduction(factory), "«Отмена» stops the repair"); battle.Advance(1 / 18.2); battle.Advance(1 / 18.2); Check(!battle.Mending(factory) && battle.StartRepair(factory), "The repair stops and starts again");
        Run(120);
        var after = battle.Resources;
        Check(factory.Record[0x19] >= full && !battle.Mending(factory), $"The repair restores the condition ({factory.Record[0x19]} of {full})");
        Check(after.First < before.First || after.Second < before.Second || after.Third < before.Third, "The repair is paid from the stores");
        Check(!battle.StartRepair(factory), "A sound building needs no repair");
        // The AI repairs its damaged buildings by itself, paying from its stores.
        var barracks = battle.Actors.First(x => x.Team == 1 && x.Alive && x.Source.TemplateName == "Казарма" && x.ConstructionRemaining <= 0);
        int fullB = barracks.Template.InitialCondition; barracks.Record[0x19] = (byte)(fullB - 25);
        var aiBefore = battle.AiResources(3);
        Run(90);
        Check(barracks.Record[0x19] >= fullB && !barracks.Repairing, $"The AI repairs a damaged barracks at once ({barracks.Record[0x19]} of {fullB})");
        var aiAfter = battle.AiResources(3);
        Check(aiAfter.First != aiBefore.First || aiAfter.Second != aiBefore.Second || aiAfter.Third != aiBefore.Third, "The AI's repair is paid from its stores");
        // Collapse: the construction frames run backwards, the building then vanishes for good.
        // «Разрушить»: the script's state 5 ends in FS:12D = CCC4 (condition 1), the frame tail C8E0 makes the condition negative and lets it fall to FAh, then removes the building (98CC).
        Check(battle.Demolish(factory) && factory.Alive && factory.Record[0x14] == 0x68, "The order «Разрушить» gives the factory script the next action 5"); battle.Advance(1 / 18.2); Check(factory.Alive && factory.Record[0x14] == 5, "The script takes the state 5 at the end of its turn");
        int updates = 0;
        for (; updates < 10 && factory.Alive; updates++) battle.Advance(1 / 18.2);
        Check(!factory.Alive && factory.Record[0x19] == 0xff && factory.Collapsing && battle.Ruins.Count == 0 && battle.PoolRuins.Count == 0, $"A demolished building is not removed at once: CCC4 leaves the condition 1, the frame tail C8E0 turns the drop into FFh and the building stays ({updates} updates, +19 {factory.Record[0x19]:X})");
        { int down = 0; var seen = new List<byte>();
          for (; down < 10 && factory.Collapsing; down++) { battle.Advance(1 / 18.2); seen.Add(factory.Record[0x19]); }
          Check(down == 5 && seen.Take(4).SequenceEqual(new byte[] { 0xfe, 0xfd, 0xfc, 0xfb }) && factory.Removed, $"The tail counts the condition down FFh→FAh, one per update, and removes the building at FAh (C8E0..C8FB, 98CC: {down} updates, {string.Join(" ", seen.Select(b => b.ToString("X2")))})");
          Check(battle.Ruins.Count > 0 && battle.PoolRuins.Count == 1 && battle.PoolRuins[0][0] == 0x21 && battle.PoolRuins[0][2] == factory.Record[3], $"The removed building leaves the ruin DAT[50] = 21h of the pool (CA28; {battle.PoolRuins.Count})"); }
        // A building whose condition drops to the frame share 0 (here the AI barracks, from full to 1): the tail C8E0 makes it FFh and the building is removed with its ruin (98CC, the skirmish's collapse).
        int ruins = battle.Ruins.Count; barracks.Record[0x19] = 1;
        for (int t = 0; t < 5 && barracks.Alive; t++) battle.Advance(1 / 18.2);
        Check(!barracks.Alive && barracks.Record[0x19] == 0xff && barracks.Collapsing && battle.Ruins.Count == ruins, $"A building beaten down to the frame share 0 waits for the countdown (+19 {barracks.Record[0x19]:X})");
        for (int t = 0; t < 10 && barracks.Collapsing; t++) battle.Advance(1 / 18.2);
        Check(barracks.Removed && battle.Ruins.Count > ruins, $"A building beaten down to the frame share 0 collapses into a ruin (+19 {barracks.Record[0x19]:X}, ruins {ruins} → {battle.Ruins.Count})");
        { // A building struck down by a blow (Kill): the condition 0 waits for the tail, which sees the drop (share 0 → FFh) and counts it down; the cells stay held until 98CC.
          var struck = battle.Actors.FirstOrDefault(x => x.Team == 1 && x.Alive && x.Structure && x.ConstructionRemaining <= 0 && x != barracks && battle.TailLed(x) && x.Source.TemplateName != "Замок");
          if (struck != null)
          {
              int ruinsBefore = battle.Ruins.Count; struck.Record[0x19] = 0;
              typeof(Skirmish).GetMethod("Bury", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance)!.Invoke(battle, [struck]);
              Check(struck.Collapsing && !struck.Removed && battle.Ruins.Count == ruinsBefore && battle.Occupancy.Cells.Contains(struck.Id), $"A struck-down {struck.Source.TemplateName} is left to the countdown of its frame tail, its cells held");
              int n = 0; for (; n < 10 && struck.Collapsing; n++) battle.Advance(1 / 18.2);
              Check(struck.Removed && n == 6 && battle.Ruins.Count > ruinsBefore, $"The tail turns the struck building's condition 0 into FFh, counts it down to FAh and removes it ({n} updates)");
          }
          else Check(false, "An AI building led by its script for the struck-down check"); }
        Run(2);
        Check(battle.Ruins.Count > 0 && battle.Dust.Count > 0, "The falling building raises dust");
        Run(Skirmish.CollapseTicks / 18.2 + 1);
        Check(battle.Ruins.Count == 0 && battle.PoolRuins.Count == 3, $"After the port's collapse the ruins of the pool stay ({battle.PoolRuins.Count} of the factory, the barracks and the struck building)");
        { // 1A65..: the ruin counts +18 down from 1388h by one at every step of the pool, two steps per update
          uint life = battle.PoolRuins.Min(r => System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(0x18))); int updates2 = 0;   // the records are copies: count them
          for (; updates2 < 3000 && battle.PoolRuins.Count == 3; updates2++) battle.Advance(1 / 18.2);
          Check(battle.PoolRuins.Count == 2 && Math.Abs(updates2 * 2 - (int)life) <= 2, $"The ruin of the pool is gone after 1388h steps, two per update ({updates2} updates for {life} steps)"); }
    }
}

public partial class TestRunner
{
    /// <summary>Flow around the buildings: recruits step off the exit, a blocked exit is cleared one unit at a time, idle units leave the rings of service buildings,
    /// workers retry their last order after a pause, mines and sawmills are built anywhere.</summary>
    private void FlowChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        void Run(double seconds) { for (int t = 0; t < (int)(seconds * 18.2); t++) battle.Advance(1 / 18.2); }
        battle.GrantPeople(20);
        // A far sawmill: outside the build radius of the castle.
        var far = battle.PlayerCastle.Cell; Vector2I? site = null;
        for (int r = 24; r < 60 && site == null; r += 2)
            for (int dx = -r; dx <= r && site == null; dx += 3)
                foreach (var dy in new[] { -r, r }) { var c = far + new Vector2I(dx, dy); if (battle.Inside(c) && battle.ProbeMill(c).Status == ConstructionPlacementStatus.Clear) { site = c; break; } }
        Check(site != null && (new Vector2(site.Value.X * 32, site.Value.Y * 32) - battle.PlayerCastle.Position).Length() > rules.Economy.BuildRadius, $"A sawmill site beyond the build radius is accepted ({site})");
        // A recruit steps away from the exit; units in the way of the exit are moved.
        battle.QueueWorker();
        Run(60);
        var workers = battle.Actors.Where(a => a.Team == 0 && a.Worker && a.Alive).ToList();
        Check(workers.Count >= 1, $"The castle produces a worker ({workers.Count})");
        var exitCell = battle.PlayerCastle.Cell;
        Check(battle.Actors.Where(a => a.Team == 0 && a.Worker && a.Id == battle.LastRecruitId).All(a => a.Stepping || a.Goal != null || Math.Max(Math.Abs(a.Cell.X - exitCell.X), Math.Abs(a.Cell.Y - exitCell.Y)) > 2), "The new worker walks away from the exit (out of the ring of the castle's exit: Chebyshev > 2 from its centre)");
        // An idle soldier standing right beside the castle is moved out of the ring.
        var soldier = battle.Actors.First(a => a.Team == 0 && a.Alive && !a.Structure && !a.Worker && !a.Hero);
        var ring = battle.PlayerCastle.Cell + new Vector2I(-battle.PlayerCastle.Parameters[3] / 2 - 1, 0);
        System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(soldier.Record.AsSpan(4), (uint)(ring.X * 32 + 16)); System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(soldier.Record.AsSpan(8), (uint)(ring.Y * 32 + 16));
        soldier.Goal = null; soldier.Target = 0; soldier.Route.Clear();
        Check(battle.IsServiceCell(soldier.Cell, 0), "The test cell lies in the ring of the castle");
        Run(6);
        Check(!battle.IsServiceCell(soldier.Cell, 0), $"An idle unit leaves the ring of the castle (now {soldier.Cell})");
        // A worker that lost its job takes up the last order again after a pause.
        var w = workers[0]; var tree = Enumerable.Range(0, 3000).Select(i => new Vector2I(i % battle.Map.Width, i / battle.Map.Width)).FirstOrDefault(c => battle.Harvestable(c));
        battle.GatherTimber([w.Id], tree);
        Check(w.LastJob is { Kind: WorkerJobKind.Timber } && battle.HasTimberOrder(w), "A felling order is remembered");
        w.Goal = null; w.Route.Clear(); w.Stepping = false; w.Record[0x14] = w.Record[0x15] = w.Record[0x2d] = 0; Run(2); Check(!battle.HasTimberOrder(w), "The job failed: the worker is idle");
        Run(Skirmish.WorkerRetrySeconds + 3);
        Check(battle.HasTimberOrder(w), "An idle worker tries its last order again after a pause");
        // A miner who waits in the ring (86B6, the phase 3: 256 updates) has an order: the sweep of the ring leaves him alone.
        System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(w.Record.AsSpan(4), (uint)(ring.X * 32 + 16)); System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(w.Record.AsSpan(8), (uint)(ring.Y * 32 + 16));
        w.Goal = null; w.Route.Clear(); w.Stepping = false; w.Record[0x2d] = w.Record[0x30] = w.Record[0x31] = 0; w.Record[0x14] = 4; w.Record[0x15] = 3; System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(w.Record.AsSpan(0x32), 0);
        Check(battle.IsServiceCell(w.Cell, 0), "The waiting miner stands in the ring"); Run(3);
        Check((w.Record[0x14] & 0x7f) == 4 && (w.Record[0x15] & 15) == 3 && battle.IsServiceCell(w.Cell, 0), $"A miner who waits is not idle and stays in the ring ({w.Record[0x14]:X}, {w.Record[0x15]:X}, {w.Cell})");
        battle.Move([w.Id], battle.PlayerCastle.Cell + new Vector2I(0, 8));
        Check(w.LastJob == null, "A move order makes the worker forget the job");
    }
}

public partial class TestRunner
{
    /// <summary>Two workers sent to the same tree both fell: the one that finds it taken goes to a neighbouring free tree instead of waiting.</summary>
    private void ChopNearbyChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        battle.GrantPeople(10);
        for (int i = 0; i < 3; i++) battle.QueueWorker();
        for (int t = 0; t < (int)(150 * 18.2); t++) battle.Advance(1 / 18.2);
        var workers = battle.Actors.Where(a => a.Team == 0 && a.Worker && a.Alive).Take(2).ToList();
        Check(workers.Count == 2, $"Two workers are available ({workers.Count})");
        // A tree with free land on both sides and more trees around it.
        Vector2I? tree = null;
        for (int y = 3; y < battle.Map.Height - 3 && tree == null; y++)
            for (int x = 3; x < battle.Map.Width - 3 && tree == null; x++)
            {
                var c = new Vector2I(x, y);
                if (battle.Harvestable(c) && battle.CanStand(workers[0], c + Vector2I.Left) && battle.CanStand(workers[1], c + Vector2I.Right)
                    && Enumerable.Range(-2, 5).SelectMany(dy => Enumerable.Range(-2, 5).Select(dx => c + new Vector2I(dx, dy))).Count(battle.Harvestable) >= 4) tree = c;
            }
        Check(tree != null, "A clump of trees with free sides exists");
        foreach (var (w, side) in workers.Zip([Vector2I.Left, Vector2I.Right]))
        {
            var at = tree!.Value + side;
            System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(w.Record.AsSpan(4), (uint)(at.X * 32 + 16)); System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(w.Record.AsSpan(8), (uint)(at.Y * 32 + 16));
            w.Goal = null; w.Route.Clear(); w.Stepping = false;
        }
        battle.GatherTimber(workers.Select(w => w.Id), tree!.Value);
        var chopped = new HashSet<uint>(); var trees = new HashSet<Vector2I>();
        for (int t = 0; t < 60 * 18; t++)
        {
            battle.Advance(1 / 18.2);
            foreach (var w in workers) if (w.JobText.StartsWith("Рубит")) { chopped.Add(w.Id); trees.Add(Skirmish.TreeOf(w)); }

        }
        Check(chopped.Count == 2, $"Both workers fell trees ({chopped.Count} of 2, trees {trees.Count})");
        Check(trees.Count >= 2, "The workers fell different trees instead of one waiting for the other");
        // One already fells, the other is sent to the same tree from a distance: he takes a neighbouring one on the way (the original lets both strike it).
        bool Fells(SkirmishActor w) => battle.HasTimberOrder(w) && (w.Record[0x14] & 0x47) == 3 && (w.Record[0x15] & 15) == 2;
        for (int k = 0; k < 2 && battle.Actors.Count(a => a.Team == 0 && a.Worker && a.Alive) < 4; k++) battle.QueueWorker();
        for (int t = 0; t < 4000 && battle.Actors.Count(a => a.Team == 0 && a.Worker && a.Alive && a.Record[0x31] == 0) < 2; t++) battle.Advance(1 / 18.2);
        var pair = battle.Actors.Where(a => a.Team == 0 && a.Worker && a.Alive && a.Record[0x31] == 0).Take(2).ToArray(); Check(pair.Length == 2, $"Two empty workers ({pair.Length})");
        var single = Enumerable.Range(0, battle.Map.Width * battle.Map.Height).Select(k => new Vector2I(k % battle.Map.Width, k / battle.Map.Width)).Where(battle.Harvestable)
            .Where(c => new[] { Vector2I.Up, Vector2I.Down, Vector2I.Left, Vector2I.Right }.All(d => battle.Inside(c + d) && battle.CanStand(pair[0], c + d))).OrderBy(c => (c - pair[0].Cell).LengthSquared()).First();
        battle.GatherTimber([pair[0].Id], single); for (int t = 0; t < 3000 && !Fells(pair[0]); t++) battle.Advance(1 / 18.2); Check(Fells(pair[0]), "The first one fells");
        single = Skirmish.TreeOf(pair[0]); battle.GatherTimber([pair[1].Id], single); int together = 0, second = 0;
        for (int t = 0; t < 2500 && second == 0 && pair[0].Record[0x31] == 0; t++) { battle.Advance(1 / 18.2); if (Fells(pair[1])) { second++; if (Fells(pair[0]) && Skirmish.TreeOf(pair[1]) == Skirmish.TreeOf(pair[0])) together++; } }
        Check(second > 0 && together == 0, $"The second one fells another tree while the first one is at work ({second}, together {together}; {pair[0].Cell} at {Skirmish.TreeOf(pair[0])}, {pair[1].Cell} at {Skirmish.TreeOf(pair[1])})");
        // The workers of the AI get this help with the improved AI only; those of the original one keep the tree of the order (85E2, 84AA).
        foreach (bool improved in new[] { true, false })
        {
            using var other = CreateFundedSkirmish(); other.AiEnabled = false; other.ImprovedAi = improved;
            var wood = Enumerable.Range(0, other.Map.Width * other.Map.Height).Select(k => new Vector2I(k % other.Map.Width, k / other.Map.Width)).Where(c => c.X > 3 && c.Y > 3 && other.Harvestable(c)).First(c =>
                new[] { c + Vector2I.Left, c + Vector2I.Right, c + new Vector2I(3, 0) }.All(n => other.Inside(n) && Free(other, n)) && Enumerable.Range(0, 25).Count(k => other.Harvestable(c + new Vector2I(k % 5 - 2, k / 5 - 2))) >= 4);
            var first = other.SpawnForTest(10, wood + Vector2I.Left, 1); var next = other.SpawnForTest(10, wood + new Vector2I(3, 0), 1);
            void Fell(SkirmishActor w, Vector2I wood) { w.Record[0x32] = (byte)wood.X; w.Record[0x33] = (byte)wood.Y; w.Record[0x14] = (byte)(w.Record[0x14] & 7 | 0x58); }
            Fell(first, wood); for (int t = 0; t < 400 && !((first.Record[0x14] & 0x47) == 3 && (first.Record[0x15] & 15) == 2); t++) other.Advance(1 / 18.2);
            wood = Skirmish.TreeOf(first); Check((first.Record[0x15] & 15) == 2 && other.Harvestable(wood), $"The AI's first worker fells ({first.Record[0x14]:X}, {first.Record[0x15]:X}, {wood})");
            Fell(next, wood); for (int t = 0; t < 2; t++) other.Advance(1 / 18.2);
            Check((Skirmish.TreeOf(next) != wood) == improved, $"The AI's second worker takes a neighbouring tree with the improved AI only (improved {improved}: {Skirmish.TreeOf(next)}, ordered {wood})");
        }
    }
}

public partial class TestRunner
{
    /// <summary>A felled tree strikes a worker standing in its cell only with a probability (1 % by default).</summary>
    private void TreeFallChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        Check(battle.TreeKillPercent == 1, "A felled tree kills a worker in its cell with a probability of 1 %");
        battle.GrantPeople(10);
        for (int i = 0; i < 4; i++) battle.QueueWorker();
        for (int t = 0; t < (int)(200 * 18.2); t++) battle.Advance(1 / 18.2);
        var workers = battle.Actors.Where(a => a.Team == 0 && a.Worker && a.Alive).Take(4).ToList();
        Check(workers.Count == 4, $"Four workers for the felling check ({workers.Count})");
        var trees = Enumerable.Range(0, battle.Map.Width * battle.Map.Height).Select(i => new Vector2I(i % battle.Map.Width, i / battle.Map.Width))
            .Where(c => c.X >= 4 && c.Y >= 4 && c.X < battle.Map.Width - 4 && c.Y < battle.Map.Height - 4 && battle.Harvestable(c) && battle.CanStand(workers[0], c + Vector2I.Left) && battle.CanStand(workers[0], c + 2 * Vector2I.Left)).Take(40).ToList();
        // The victim stands in the tree's cell; with 100 % the next felled load kills it, with 0 % it survives.
        int pair = 0;
        foreach (var (percent, expectDead) in new[] { (0, false), (100, true) })
        {
            var tree = trees[pair * 10]; int victimIndex = pair * 2 + 1, chopperIndex = pair * 2; pair++;
            battle.TreeKillPercent = percent;
            var victim = workers[victimIndex];
            System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(victim.Record.AsSpan(4), (uint)(tree.X * 32 + 16)); System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(victim.Record.AsSpan(8), (uint)(tree.Y * 32 + 16));
            var chopper = workers[chopperIndex];
            var at = tree + 2 * Vector2I.Left;   // two cells off: the first step of the original action 84AA goes toward the tree, and a worker beside it would step into its cell
            System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(chopper.Record.AsSpan(4), (uint)(at.X * 32 + 16)); System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(chopper.Record.AsSpan(8), (uint)(at.Y * 32 + 16));
            battle.GatherTimber([chopper.Id], tree);
            for (int t = 0; t < 40 * 18 && victim.Alive; t++) battle.Advance(1 / 18.2);
            Check(victim.Alive != expectDead, $"With {percent} % the worker in the felled cell {(expectDead ? "dies" : "survives")}");
        }
    }
}

public partial class TestRunner
{
    /// <summary>The player's development tree decides what the lists offer; a barracks hires the units of its row that the tree allows.</summary>
    private void ProducerChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        GD.Print("AVAILABLE " + string.Join(" ", new[] { 0, 1, 3, 4, 5, 6, 7, 9, 10, 12, 13, 14, 15, 16, 17, 18, 21, 22, 23, 24, 26 }.Select(i => $"{i}:{(battle.Available(i) ? "y" : "n")}")));
        Check(battle.Available(0) && battle.Available(3), "Militia and the barracks are available at the start");
        battle.GrantPeople(20);
        var barracks = battle.BuildIndex(3, battle.PlayerCastle.Cell + new Vector2I(8, 8)) ?? battle.BuildIndex(3, battle.PlayerCastle.Cell + new Vector2I(-8, 8)) ?? battle.BuildIndex(3, battle.PlayerCastle.Cell + new Vector2I(8, -8));
        Check(barracks != null, "A barracks is placed from the castle list");
        for (int t = 0; t < (int)(300 * 18.2) && barracks!.ConstructionRemaining > 0; t++) battle.Advance(1 / 18.2);
        Check(Skirmish.IsPlayerProducer(barracks!), "The barracks is a finished producer");
        Check(battle.QueueUnit(barracks!, 0), "The barracks queues a militiaman");
        for (int t = 0; t < (int)(120 * 18.2); t++) battle.Advance(1 / 18.2);
        Check(battle.Actors.Count(a => a.Team == 0 && a.Alive && a.Source.TemplateName == "Ополченец") >= 2, "The militiaman comes out of the barracks");
        Check(!battle.Available(15), "The factory needs both the barracks and the sawmill");
        var mill = battle.BuildIndex(4, battle.PlayerCastle.Cell + new Vector2I(-8, -8)) ?? battle.BuildIndex(4, battle.PlayerCastle.Cell + new Vector2I(0, -9)) ?? battle.BuildIndex(4, battle.PlayerCastle.Cell + new Vector2I(9, 0));
        for (int t = 0; t < (int)(300 * 18.2) && mill != null && mill.ConstructionRemaining > 0; t++) battle.Advance(1 / 18.2);
        Check(mill != null && battle.Available(15), "A finished barracks and sawmill open the factory in the player's tree");
        Check(!battle.Available(12) && !battle.Available(22), "The laboratory and the stable are still closed");
        bool archer = battle.Available(1);
        Check(battle.QueueUnit(barracks!, 1) == archer, $"The archer is queued only if the tree allows it ({archer})");
    }
}

public partial class TestRunner
{
    /// <summary>The player's producer (here the factory, ARMY__02.WRK F74: EDX = -2Bh, table F54) produces through its script: «Построить» (slot 4) gives the next action 4, the dispatcher leaves the state 0 (C8C9)
    /// and the state 4 calls FS:49 = A879, which pays the head of the queue from the template's DAT costs and counts +27 every interval of the table's line (the adapter TickProduction does not touch it).</summary>
    private void ScriptProductionChecks(Skirmish battle, SkirmishActor producer, byte template)
    {
        battle.GrantPeople(10);
        producer.Record.AsSpan(0x22, 5).Fill(0xff); producer.Record[0x22] = template;   // the queue 62EF..635C (the tree's check of QueueUnit is not the subject here)
        var stocks = battle.Resources; var t = battle.TemplateOf(template);
        Check(Skirmish.ScriptProducer(producer) && battle.StartProduction(producer) && (producer.Record[0x14] & 0x40) != 0, $"«Построить» of the {producer.Source.TemplateName} gives the next action 4 (+14 {producer.Record[0x14]:X})");
        battle.Advance(1 / 18.2);
        Check((producer.Record[0x14] & 7) == 4 && producer.Record[0x15] == 0, $"The dispatcher leaves the state 0 for the state 4 (C8C9; +14 {producer.Record[0x14]:X})");
        battle.Advance(1 / 18.2);
        var raw = Convert.FromHexString(t.RawRecordHex);
        var price = new ResourceQuad(System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(raw.AsSpan(0x7c)), System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(raw.AsSpan(0x80)),
            System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(raw.AsSpan(0x84)), System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(raw.AsSpan(0x88)));
        Check(producer.Record[0x15] == 1 && producer.Record[0x27] == 0 && battle.Resources == new ResourceQuad(stocks.First - price.First, stocks.Second - price.Second, stocks.Third - price.Third, stocks.Fourth - price.Fourth),
            $"FS:49 = A879 pays the {t.Name} from its DAT costs ({stocks} → {battle.Resources}, price {price})");
        byte interval = GameData.Read<ProductionData>("res://data/original_production.json").Interval(producer.Source.TemplateName, template);
        for (int i = 0; i < interval; i++) battle.Advance(1 / 18.2);
        Check(producer.Record[0x27] == 1 && producer.Record[0x22] == template, $"The step counts +27 once every {interval} calls of the table's line (+27 {producer.Record[0x27]}, +28 {producer.Record[0x28]})");
        Check(battle.CancelRecruitment(producer) && producer.Record[0x22] == 0xff, "The order is cancelled");
    }

    /// <summary>The AI's command «produce» (22F76: +22 = the template, +14 = (+14 &amp; 7) | 60h) on the enemy's castle: its script (ARMY__02.WRK k 9) answers it like the player's «Построить» — the idle handler
    /// gives ZF, C8C9 the state 4, and FS:49 = A879 pays the worker from the AI's participant (+18..+24) instead of the adapter TickProduction.</summary>
    private void AiScriptProductionChecks()
    {
        using var battle = CreateSkirmish(); battle.AiEnabled = false;   // the AI's own turns would give other commands
        var castle = battle.Actors.First(a => a.Alive && a.Team == 1 && a.Structure && a.Source.TemplateName == "Замок");
        for (int t = 0; t < 5 && (castle.Record[0x14] & 0x87) != 0; t++) battle.Advance(1 / 18.2);
        Check(battle.AiScriptProducer(castle) && battle.ScriptLed(castle), $"The enemy's castle is led by its WRK script (k {battle.ConstructionScriptKind(castle)}, table of data/original_producers.json = OriginalBuildingScripts.Tables)");
        var stocks = battle.EnemyResources; var worker = battle.TemplateOf(10); var raw = Convert.FromHexString(worker.RawRecordHex);
        uint Cost(int at) => System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(raw.AsSpan(at));
        castle.Record[0x22] = 10; castle.Record[0x14] = (byte)((castle.Record[0x14] & 7) | 0x60);
        battle.Advance(1 / 18.2);
        Check((castle.Record[0x14] & 7) == 4 && castle.Record[0x15] == 0, $"The command 60h leaves the state 0 for the state 4 in the script (C8C9; +14 {castle.Record[0x14]:X})");
        battle.Advance(1 / 18.2);
        Check(castle.Record[0x15] == 1 && battle.EnemyResources == new ResourceQuad(stocks.First - Cost(0x7c), stocks.Second - Cost(0x80), stocks.Third - Cost(0x84), stocks.Fourth - Cost(0x88)),
            $"FS:49 = A879 pays the worker from the AI's participant ({stocks} → {battle.EnemyResources})");
        int units = battle.Actors.Count(a => a.Team == 1 && a.Alive && !a.Structure);
        for (int t = 0; t < 400 && castle.Record[0x22] == 10; t++) battle.Advance(1 / 18.2);
        Check(castle.Record[0x22] == 0xff && battle.Actors.Count(a => a.Team == 1 && a.Alive && !a.Structure) == units + 1 && (castle.Record[0x14] & 7) == 0,
            $"The script releases the worker and finishes the action (+22 {castle.Record[0x22]:X}, +14 {castle.Record[0x14]:X}, +27 {castle.Record[0x27]})");
    }

    /// <summary>The player chooses a research in his laboratory; the executor pays gold and completes the item, which opens the next buildings and units.</summary>
    private void LabChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        battle.GrantPeople(30);
        SkirmishActor? Build(int index, params Vector2I[] offsets)
        {
            foreach (var o in offsets) if (battle.BuildIndex(index, battle.PlayerCastle.Cell + o) is { } b) { for (int t = 0; t < (int)(300 * 18.2) && b.ConstructionRemaining > 0; t++) battle.Advance(1 / 18.2); return b; }
            return null;
        }
        Check(Build(3, new(8, 8), new(-8, 8), new(8, -8)) != null && Build(4, new(-8, -8), new(0, -9), new(9, 0)) != null, "Barracks and sawmill built");
        var factory = Build(15, new(0, 10), new(10, 0), new(-10, 0), new(0, -11));
        Check(factory != null, "The factory is built");
        ScriptProductionChecks(battle, factory!, 16);
        var lab = Build(12, new(12, 12), new(-12, 12), new(12, -12), new(-12, -12), new(0, 13));
        Check(lab != null && Skirmish.IsPlayerLab(lab), "The laboratory is built");
        Check(battle.ConstructionScriptKind(lab!) == 29 && lab!.Record[0x0f] == 0x24 && (lab.Record[0x14] & 0x87) == 0,
            $"The laboratory is built by its WRK script (ARMY__02.WRK ACE = k 29, verified against x86): the state 1 handler C83 sets +0F = 24h and C8C9 completes the action (+0F {lab!.Record[0x0f]:X}, +14 {lab.Record[0x14]:X})");
        var rows = battle.ResearchRows();
        GD.Print("RESEARCH " + string.Join(" | ", rows.Select(r => $"{r.Id}:{r.Text}:{r.Cost}")));
        Check(rows.Count > 0 && rows.All(r => r.Text.Length > 0), $"The laboratory lists researchable items ({rows.Count})");
        // The original lets no player choose: the state 0 handler C91 calls FS:81 = CCCB, which takes a random researchable item for every owner (the screen «Вход» only sets the rate +23 and the staff +22).
        double gold = battle.Gold, taxed = 0;
        for (int t = 0; t < 5 && lab!.Record[0x15] == 0; t++) battle.Advance(1 / 18.2);
        byte item = lab!.Record[0x28];
        Check(lab.Record[0x15] == 1 && rows.Any(r => r.Id == item) && !battle.StartResearch(lab, rows[0]), $"The player's laboratory picks a random researchable item itself (CCCB through its script; item {item}) and takes no choice");
        for (int t = 0; t < (int)(4000 * 18.2) && lab.Record[0x28] == item && lab.Record[0x15] != 0; t++)
        {
            double held = battle.Gold; battle.Advance(1 / 18.2);
            uint turn = System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(battle.AiBlockForTest(battle.Rules.PlayerSlot).AsSpan(1)) + 0xd;
            if ((turn & 0x1fff) < 2) taxed += battle.Gold - held;   // the tax and the wages of this update (docs/tax.md) are no price of the research
        }
        Check(battle.Gold - taxed < gold && !battle.ResearchRows().Any(r => r.Id == item), $"The research is paid from the player's gold and finished (gold {gold} → {battle.Gold}, of it the tax {taxed}); the item leaves the list");
        lab.Record[0x15] = 0;   // the AI below starts with an idle laboratory
        // The laboratory of an AI participant: its WRK script (k 29) in the state 0 (C91) calls FS:81 = CCCB, which picks a random researchable item (+28, cost +24, flag +15).
        Check(battle.HandOver(lab!, (byte)battle.Rules.EnemySlot) && lab!.Team != 0, "The laboratory passes to the AI");
        for (int t = 0; t < 40 && lab!.Record[0x15] == 0; t++) battle.Advance(1 / 18.2);
        var open = OriginalTechRules.Researchable(battle.DevelopmentTree(battle.Rules.EnemySlot)).Count;
        Check(open == 0 ? lab!.Record[0x15] == 0 : lab!.Record[0x15] == 1 && (lab.Record[0x14] & 0x87) == 0,
            $"The AI laboratory researches through its script (state 0 → FS:81 = CCCB; {open} researchable items of the AI: +15 {lab.Record[0x15]}, item {lab.Record[0x28]}, cost {System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(lab.Record.AsSpan(0x24))})");
        // The state 5 of a building script (the order «Разрушить») ends in FS:12D = CCC4: the condition becomes 1 (the laboratory, k 29: handler CB3).
        byte full = lab!.Record[0x19]; lab.Record[0x14] = 5;
        for (int t = 0; t < 5 && lab.Record[0x19] == full; t++) battle.Advance(1 / 18.2);
        Check(lab.Record[0x19] == 1 || (sbyte)lab.Record[0x19] <= 0, $"The state 5 of the laboratory script calls FS:12D = CCC4 (the condition 1; +19 {full} → {lab.Record[0x19]}, +14 {lab.Record[0x14]:X})");
    }
}

public partial class TestRunner
{
    /// <summary>Diagnostic: the whole research chain of the player's laboratory (what each item opens and how long it takes).</summary>
    private void ResearchChainChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.PlayerStartBoost = 20;
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        battle.GrantPeople(30);
        SkirmishActor? Build(int index, params Vector2I[] offsets)
        {
            foreach (var o in offsets) if (battle.BuildIndex(index, battle.PlayerCastle.Cell + o) is { } b) { for (int t = 0; t < (int)(300 * 18.2) && b.ConstructionRemaining > 0; t++) battle.Advance(1 / 18.2); return b; }
            return null;
        }
        Build(3, new(8, 8), new(-8, 8)); Build(4, new(-8, -8), new(0, -9)); Build(15, new(0, 10), new(10, 0), new(-10, 0));
        var lab = Build(12, new(12, 12), new(-12, 12), new(12, -12), new(-12, -12), new(0, 13));
        Check(lab != null, "Lab built");
        int farms = 0;
        for (int r = 6; r < 19 && farms < 30; r++)
            for (int dy = -r; dy <= r && farms < 30; dy += 2)
                for (int dx = -r; dx <= r && farms < 30; dx += 2)
                {
                    if (Math.Max(Math.Abs(dx), Math.Abs(dy)) != r) continue;
                    var c = battle.PlayerCastle.Cell + new Vector2I(dx, dy);
                    if (battle.ProbeIndex(9, c).Status != ConstructionPlacementStatus.Clear) continue;
                    var f = battle.BuildIndex(9, c); if (f == null) continue;
                    for (int t = 0; t < (int)(300 * 18.2) && f.ConstructionRemaining > 0; t++) battle.Advance(1 / 18.2);
                    farms++; if (farms % 5 == 0) GD.Print($"CHAIN farms {farms} support {battle.Population.FarmSupport}");
                }
        int[] watch = [13, 14, 16, 17, 18, 19, 22, 23, 24, 26];
        double total = 0;
        for (int step = 0; step < 12; step++)
        {
            var rows = battle.ResearchRows(); if (rows.Count == 0) break;
            var row = rows[0]; double t0 = battle.Elapsed;
            battle.StartResearch(lab!, row);
            for (int t = 0; t < (int)(6000 * 18.2) && lab!.Record[0x15] != 0; t++) battle.Advance(1 / 18.2);
            total += battle.Elapsed - t0;
            GD.Print($"CHAIN {step}: {row.Text} ({row.Cost}) took {battle.Elapsed - t0:0} s; open: {string.Join(",", watch.Where(battle.Available))}; next: {string.Join(" | ", battle.ResearchRows().Select(r => r.Text))}");
        }
        GD.Print($"CHAIN total {total:0} s");
        Check(battle.Available(22) || battle.Available(23) || battle.Available(24), "The chain opens the stable, the mill or the church");
    }
}

public partial class TestRunner
{
    /// <summary>An idle worker of the player is led by the worker's table (state 0 = 82C3, 20.12), as the AI's are: a push (+17 bit 20h, 8B37) makes it step aside by 8B0F.</summary>
    private void IdleWorkerChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        battle.GrantPeople(10); battle.QueueWorker();
        SkirmishActor? worker = null;
        for (int t = 0; t < (int)(120 * 18.2) && worker == null; t++)
        {
            battle.Advance(1 / 18.2);
            worker = battle.Actors.FirstOrDefault(a => a.Team == 0 && a.Worker && a.Alive && a.Id == battle.LastRecruitId && !a.Stepping && a.Goal == null && a.Route.Count == 0 && (a.Record[0x14] & 0x7f) == 0);
        }
        Check(worker != null, "A new worker of the player stands idle");
        if (worker == null) return;
        for (int t = 0; t < 4; t++) battle.Advance(1 / 18.2);
        Check(worker.JobText == "Без задания", $"The idle worker of the player is led by the table 82C3 ({worker.JobText})");
        var cell = worker.Cell;
        worker.Record[0x17] |= 0x20;
        bool moved = false;
        for (int t = 0; t < 10 * 18 && !moved; t++) { battle.Advance(1 / 18.2); moved = worker.Cell != cell; }
        Check(moved, "A pushed idle worker of the player steps aside (8B37 → 8B0F)");
    }
}
