using Godot;
using Northwind;
using System.Text.Json;

public partial class TestRunner
{
    private void CampaignRandomChecks(bool remake = false)
    {
        static int Option(string key, int fallback) => int.Parse(System.Environment.GetEnvironmentVariable(key) ?? fallback.ToString());
        string label = remake ? "C150" : "C143";
        bool full = Option("RANDOM_LONG", 0) == 1;
        int count = Option("RANDOM_COUNT", full ? (remake ? 10 : 20) : 1), ticks = Option("RANDOM_TICKS", full ? (remake ? 20000 : 10000) : 200);
        int first = Option("RANDOM_SEED", 1), only = Option("RANDOM_MAP", 0);
        if (ticks < 2 || count < 1 || only is < 0 or > 10) throw new ArgumentOutOfRangeException();
        var templates = GameData.Read<TemplatesData>("res://assets/imported/templates.json");
        var fresh = GameData.Read<TemplatesData>("res://assets/imported/templates.json");
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/player-maps.json");
        int trace = Option("RANDOM_TRACE", 0);
        if (trace < 0) throw new ArgumentOutOfRangeException("RANDOM_TRACE");
        bool delivery = Option("RANDOM_DELIVERY", 0) == 1;
        if (delivery && only != 1) throw new ArgumentException("RANDOM_DELIVERY requires RANDOM_MAP=1");
        int previous = MapAssets.Current;
        try
        {
            for (int map = 1; map <= 10; map++)
            {
                if (only != 0 && only != map) continue;
                MapAssets.Current = map;
                string scene = map == 1 ? "town" : map == 10 ? "road" : "stand";
                var row = fixture.RootElement.GetProperty("rows").EnumerateArray().Single(r =>
                    r.GetProperty("map").GetInt32() == map && r.GetProperty("scene").GetString() == scene);
                int owner = row.GetProperty("owner").GetInt32();
                for (int n = 0; n < count; n++)
                {
                    int seed = checked(first + n);
                    GD.Print($"{label} start map={map} seed={seed} ticks={ticks}");
                    var scenario = GameData.Read<ScenarioData>(MapAssets.Path("scenario.json"));
                    var rules = SkirmishMain.CampaignRules(scenario, owner);
                    if (remake)
                    {
                        Northwind.Remake.RemakeDirector.Rules(rules);
                        rules.AiLevel = Option("RANDOM_LEVEL", map switch { 1 or 7 or 9 => 1, 2 or 4 => 2, 3 or 5 => 3, 6 or 8 => 4, _ => 6 });
                        rules.TestMode = false;
                    }
                    using var b = new Skirmish(GameData.Read<MapData>(MapAssets.Path("map.json")), scenario, templates,
                        rules) { ImprovedAi = remake, FrameBudgetMs = 0, SearchTimeLimitMs = 0 };
                    SkirmishMain.StartTweaks(b);
                    foreach (var a in row.GetProperty("actors").EnumerateArray())
                    {
                        int slot = a.GetProperty("slot").GetInt32();
                        b.SpawnForTest(a.GetProperty("k").GetInt32(), new(a.GetProperty("x").GetInt32(), a.GetProperty("y").GetInt32()),
                            b.TeamOfSlot(slot), a.GetProperty("army").GetInt32() == 1 ? "ARMY__01.DAT" : "ARMY__02.DAT");
                    }
                    if (remake) { ApplyRemakeWorldPolicy(b); b.CurrentDialog(); b.ResearchRows(); } // the live policy and the same tables before the snapshot and the orders
                    b.Recording = true;
                    byte[]? initial = remake ? WorldImage.Write(b) : null;
                    var watch = new SoakWatch(b);
                    Skirmish? twin = null;
                    var orders = new List<string>();
                    int tick = 0, continued = 0;
                    uint miner = 0;
                    bool delivered = false;
                    int checkpoint = ticks / 2, horizon = Math.Min(remake ? 2000 : 1000, ticks - checkpoint);
                    void Compare()
                    {
                        string diff = WorldImage.Differ(b, twin!);
                        if (diff != "") throw new InvalidOperationException($"image {diff}");
                    }
                    try
                    {
                        for (; tick < ticks && b.Outcome == ""; tick++)
                        {
                            if (trace > 0 && tick % trace == 0)
                                GD.Print($"{label} progress map={map} seed={seed} completed={tick} compared={continued}");
                            if (tick == checkpoint)
                            {
                                twin = WorldImage.Read(WorldImage.Write(b), fresh, b.Rules) ?? throw new InvalidDataException(WorldImage.Refused);
                                Compare();
                            }
                            if (tick % 25 == 0)
                            {
                                int key = unchecked(seed * 100003 + map * 1009 + tick);
                                bool preparing = remake && Option("RANDOM_PREPARE", 0) == 1 && tick < 6000;
                                bool economy = map == 1 && seed % 5 == 0 && tick < 6000;
                                string Issue(Skirmish world) => preparing ? RemakePreparationOrder(world) : remake ? RemakeOrder(world, key, tick) : RandomOrder(world, key, economy);
                                string order = delivery && miner != 0 && !delivered ? "wait cargo" : Issue(b);
                                if (delivery && miner == 0 && order.StartsWith("mine ") && order.EndsWith(" True"))
                                    miner = uint.Parse(order.Split(' ')[1]);
                                orders.Add($"{tick}:{order}");
                                if (trace > 0) GD.Print($"{label} order tick={tick} {order}");
                                if (remake && Option("RANDOM_DETAIL", 0) == 1 && (order.EndsWith("False") || order.EndsWith(" 0")))
                                    GD.Print($"C150 detail tick={tick} castle={b.PlayerCastle.Alive} standing={b.PlayerCastle.Standing} wallet={b.Resources} event={b.Events.LastOrDefault()}");
                                if (twin != null && order != "wait cargo" && Issue(twin) != order) throw new InvalidOperationException("order divergence");
                            }
                            long before = b.UpdatesRun;
                            var carrier = miner != 0 && !delivered ? b.Find(miner) : null;
                            byte cargo = carrier?.Record[0x31] ?? 0;
                            uint gold = b.ProducedGold, metal = b.ProducedMetal;
                            watch.Step(tick, () => b.Advance(1 / b.Rules.TicksPerSecond));
                            if (cargo is 1 or 2 && carrier!.Alive && carrier.Record[0x31] == 0 &&
                                (cargo == 1 ? b.ProducedGold - gold == 100 : b.ProducedMetal - metal == 100))
                            {
                                delivered = true;
                                GD.Print($"{label} delivery tick={tick + 1} worker={miner} cargo={cargo} gold={b.ProducedGold - gold} metal={b.ProducedMetal - metal}");
                            }
                            if (b.UpdatesRun == before && b.Outcome == "") throw new InvalidOperationException("clock stalled");
                            if (twin != null)
                            {
                                twin.Advance(1 / twin.Rules.TicksPerSecond);
                                continued++;
                                if (continued % 100 == 0 || continued == horizon || b.Outcome != "") Compare();
                                if (continued == horizon) { twin.Dispose(); twin = null; }
                            }
                            if (tick % 40 == 39 || tick == ticks - 1)
                            {
                                if (remake) CheckRemakeActors(b);
                                foreach (var a in b.Actors)
                                    if (a.Alive && a.Record[3] >= b.ParticipantCount) throw new InvalidOperationException($"owner {a.Id} {a.Record[3]}");
                                foreach (var pair in watch.Findings)
                                    if (pair.Value.Count > 0) throw new InvalidOperationException($"{pair.Key}: {pair.Value[0]}");
                            }
                        }
                        if (initial != null)
                        {
                            using var replay = WorldImage.Read(initial, fresh, b.Rules)
                                ?? throw new InvalidDataException(WorldImage.Refused);
                            replay.Replay(b.Journal, b.SearchCuts, b.HealKept);
                            b.SyncObjectPool();
                            replay.SyncObjectPool();
                            b.Sounds.Clear(); // Replay clears the delivered sound events too, as in WorldImageChecks.
                            replay.Sounds.Clear();
                            string diff = WorldImage.Differ(b, replay, WorldImage.OfReplay);
                            if (diff != "") GD.Print($"C150 replay diagnostic updates={tick} records={BuildEventsDigest(b, true) == BuildEventsDigest(replay, true)} rng={b.RandomIndices.AsSpan().SequenceEqual(replay.RandomIndices)} actors={b.Actors.Count}/{replay.Actors.Count}");
                            Check(diff == "" && b.UpdatesRun == replay.UpdatesRun,
                                $"C150 replay {diff} ticks={b.UpdatesRun}/{replay.UpdatesRun}");
                            GD.Print($"C150 replay map={map} seed={seed} ticks={tick} events={b.Journal.Count}");
                        }
                        GD.Print($"{label} end map={map} seed={seed} tick={tick} compared={continued} outcome={b.Outcome} orders={string.Join(";", orders)}");
                        if (delivery) Check(delivered, $"{label} missing delivery worker={miner}");
                        Check(continued == horizon, $"{label} incomplete continuation {continued}/{horizon}");
                    }
                    catch (Exception error)
                    {
                        throw new InvalidOperationException($"{label} map={map} seed={seed} tick={tick} orders={string.Join(";", orders)}", error);
                    }
                    finally { twin?.Dispose(); }
                }
            }
        }
        finally { MapAssets.Current = previous; }
    }

    private static string RandomOrder(Skirmish b, int key, bool economy)
    {
        var rng = new Random(key);
        if (b.CurrentDialog() is { Answers.Count: > 0 } line)
        {
            byte answer = line.Answers[rng.Next(line.Answers.Count)].Type;
            b.AnswerDialog(line, answer);
            return $"answer {line.Speaker} {answer}";
        }
        var own = b.Actors.Where(a => a.Team == 0 && a.Standing && !a.Removed).ToArray();
        var units = own.Where(a => !a.Structure).ToArray();
        if (units.Length == 0) return "empty";
        var actor = units[rng.Next(units.Length)];
        var foes = b.Actors.Where(a => a.Standing && b.Attackable(a) && (a.VisibleTo & (1 << b.Rules.PlayerSlot)) != 0).ToArray();
        var worker = units.FirstOrDefault(a => a.Worker);
        var castle = own.FirstOrDefault(a => a.Structure && a.Record[14] == 2);
        Vector2I Near(Vector2I cell) => new(Math.Clamp(cell.X + rng.Next(-9,10), 1, b.Map.Width-2),
            Math.Clamp(cell.Y + rng.Next(-9,10), 1, b.Map.Height-2));
        var point = Near(actor.Cell);
        // Every fifth seed reserves people for a mine before spending them on recruitment.
        bool opening = economy && castle != null && !units.Any(b.HasMineOrder);
        if (opening && !own.Any(a => a.Index02 == 9) && b.CanAfford(b.FarmTemplate))
        {
            var farm = FarmSite(b);
            return $"farm {farm} {b.BuildFarm(farm) != null}";
        }
        if (!opening && b.Hero.Standing && b.GroundItems.FirstOrDefault(a => a.Standing &&
            (a.VisibleTo & (1 << b.Rules.PlayerSlot)) != 0) is {} item && rng.Next(5) == 0)
            return $"pickup-move {item.Id} {b.Move([b.Hero.Id],item.Cell)}";
        bool needWorker = opening && own.Any(Skirmish.IsMine) && worker == null;
        if (needWorker && (b.RecruitmentCount > 0 || b.FreePeople == 0)) return "wait worker";
        switch (opening ? (needWorker ? 5 : 3) : rng.Next(11))
        {
            case 0 when foes.Length > 0:
                var enemy = foes[rng.Next(foes.Length)];
                return $"attack {actor.Id} {enemy.Id} {b.Attack([actor.Id], enemy.Id)}";
            case 1 when foes.FirstOrDefault(a => a.Structure) is {} fort:
                return $"capture {actor.Id} {fort.Id} {b.OrderCapture(actor, fort.Id)}";
            case 2 when worker != null:
                for (int i=0;i<32;i++)
                {
                    var tree = Near(worker.Cell);
                    if (b.Harvestable(tree)) return $"wood {worker.Id} {tree} {b.GatherTimber([worker.Id], tree)}";
                }
                break;
            case 3 when worker != null && own.FirstOrDefault(a => a.Structure && Skirmish.IsMine(a) && a.ConstructionRemaining <= 0) is {} mine:
                return $"mine {worker.Id} {mine.Id} {b.WorkMine([worker.Id],mine.Id)}";
            case 3 when castle != null && b.CanAfford(b.MineTemplate) && !own.Any(Skirmish.IsMine):
                var sites = from y in Enumerable.Range(castle.Cell.Y - 20, 41)
                            from x in Enumerable.Range(castle.Cell.X - 20, 41)
                            where x > 0 && y > 0 && x < b.Map.Width - 1 && y < b.Map.Height - 1
                            let cell = new Vector2I(x, y)
                            where b.ProbeMine(cell).Status == ConstructionPlacementStatus.Clear
                            let ore = b.MineDepositAt(cell).Count
                            where ore > 0
                            orderby ore descending
                            select cell;
                var deposit = sites.FirstOrDefault();
                if (deposit != default)
                    return $"build-mine {deposit} {b.BuildMine(deposit) != null}";
                break;
            case 4 when castle != null:
                var site = Near(castle.Cell);
                return $"mill {site} {b.BuildMill(site) != null}";
            case 5 when castle != null && b.Available(10):
                return $"hire {b.OrderUnit(castle,10) && b.StartProduction(castle)}";
            case 6 when castle != null && b.RecruitmentCount > 0:
                return $"cancel {b.CancelOrderAt(castle,0)}";
            case 7 when own.FirstOrDefault(a => a.Structure && a.Health < a.MaxHealth && !a.Repairing && !a.Ruined && a.ConstructionRemaining <= 0) is {} hurt:
                return $"repair {hurt.Id} {b.StartRepair(hurt)}";
            case 8 when own.FirstOrDefault(a => a.Structure && a != castle) is {} building:
                return $"demolish {building.Id} {b.Demolish(building)}";
            case 9 when units.Length > 1:
                var squad = b.SelectBox(actor.Cell, units[rng.Next(units.Length)].Cell).Squad;
                if (squad != 0) return $"group {squad} {point} {b.SquadMove(squad,point)}";
                break;
        }
        if (opening) return "wait mine";
        return $"move {actor.Id} {point} {b.Move([actor.Id],point)}";
    }
}
