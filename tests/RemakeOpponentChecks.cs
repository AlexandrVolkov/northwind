using Godot;
using System.Reflection;
using Northwind;
using Northwind.Remake;

public partial class TestRunner
{
    private void RemakeOpponentChecks()
    {
        int previous = MapAssets.Current;
        int seconds = int.Parse(System.Environment.GetEnvironmentVariable("OPP_SECONDS") ?? "60");
        int only = int.Parse(System.Environment.GetEnvironmentVariable("OPP_MAP") ?? "0");
        if (seconds is < 1 or > 2400 || only is not (0 or 1 or 7 or 9)) throw new ArgumentOutOfRangeException();
        try
        {
            foreach (var (map, owner) in new[] { (1, 0), (7, 1), (9, 2) })
            foreach (bool careful in new[] { false, true })
            {
                if (only != 0 && only != map) continue;
                MapAssets.Current = map;
                var scenario = GameData.Read<ScenarioData>(MapAssets.Path("scenario.json"));
                var rules = SkirmishMain.CampaignRules(scenario, owner);
                RemakeDirector.Rules(rules);
                rules.AiLevel = 1;
                rules.TestMode = false;
                using var b = new Skirmish(GameData.Read<MapData>(MapAssets.Path("map.json")), scenario,
                    GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules)
                    { ImprovedAi = true, FrameBudgetMs = 0, SearchTimeLimitMs = 0 };
                SkirmishMain.StartTweaks(b);
                string tag = $"map={map} owner={owner} careful={careful} level={rules.AiLevel}";
                Check(b.PlayerCastle.Standing && rules.PlayerSlot == owner, $"C148 starting castle {tag}");
                var troops = new HashSet<SkirmishActor>();
                int actions = 0, wave = 0, tick = 0;
                double first = -1;
                int attacker = -1;
                const BindingFlags flags = BindingFlags.Instance | BindingFlags.NonPublic;
                var paths = (Dictionary<int, (uint Goal, double Until, List<Vector2I> Path)>)
                    typeof(Skirmish).GetField("_wavePath", flags)!.GetValue(b)!;
                var sizes = (Dictionary<int, int>)typeof(Skirmish).GetField("_waveSize", flags)!.GetValue(b)!;
                var active = new HashSet<int>();
                GD.Print($"C148-start {tag} seconds={seconds}");
                int launches = 0;
                for (; b.Elapsed < seconds && b.Outcome == ""; tick++)
                {
                    if (tick % 50 == 0) actions += OpponentOrders(b, careful, tick);
                    active.Clear();
                    foreach (var a in b.Actors)
                    {
                        if (!a.Alive || a.Structure || a.Worker) continue;
                        if (a.Detached) active.Add(a.Record[3]);
                        if (a.Team == 0 && !a.Hero && a.Source.TemplateFile == "ARMY__02.DAT") troops.Add(a);
                    }
                    long before = b.UpdatesRun;
                    b.Advance(1 / rules.TicksPerSecond);
                    if (b.UpdatesRun == before && b.Outcome == "") throw new InvalidOperationException($"C148 stalled {tag} {tick}");
                    if (b.WavesLaunched == launches) continue;
                    var slots = b.Actors.Where(a => a.Detached && a.Alive && !a.Structure && !a.Worker)
                        .Select(a => (int)a.Record[3]).Distinct().Where(slot => !active.Contains(slot)).ToList();
                    Check(slots.Count == b.WavesLaunched - launches, $"C148 ambiguous launch {tag} tick={tick}");
                    launches = b.WavesLaunched;
                    foreach (int slot in slots)
                    {
                        int target = paths.TryGetValue(slot, out var path) && b.Find(path.Goal) is {} goal ? goal.Record[3] : -1;
                        GD.Print($"C148-wave {tag} time={b.Elapsed:F1} slot={slot} target={target} size={sizes[slot]}");
                        if (first >= 0 || target != owner) continue;
                        first = b.Elapsed;
                        attacker = slot;
                        wave = sizes[slot];
                    }
                }
                GD.Print($"C148 {tag} elapsed={b.Elapsed:F1} actions={actions} first={first:F1} wave={wave} attacker={attacker} troops={troops.Count} lost={troops.Count(a => !a.Alive)} stores={b.Resources} outcome={b.Outcome}");
                Check(actions > 0 && (b.Elapsed >= seconds || b.Outcome != ""), $"C148 inactive {tag}");
            }
        }
        finally { MapAssets.Current = previous; }
    }

    private static int OpponentOrders(Skirmish b, bool careful, int tick, bool campaign = true)
    {
        var home = b.PlayerCastle;
        if (!home.Standing) return 0;
        var own = b.Actors.Where(a => a.Team == 0 && a.Standing).ToArray();
        var troops = own.Where(a => !a.Structure && !a.Worker && !a.Hero).ToArray();
        var workers = own.Where(a => a.Worker).ToArray();
        int actions = 0;
        int Buildings(int k) => own.Count(a => a.Index02 == k);
        IEnumerable<Vector2I> Sites(int radius)
        {
            for (int r = 3; r <= radius; r++)
            for (int x = -r; x <= r; x++)
            for (int y = -r; y <= r; y++)
            {
                if (Math.Max(Math.Abs(x), Math.Abs(y)) != r) continue;
                var p = home.Cell + new Vector2I(x, y);
                if (p.X > 1 && p.Y > 1 && p.X < b.Map.Width-2 && p.Y < b.Map.Height-2) yield return p;
            }
        }
        bool Place(int k)
        {
            if (!b.CanAfford(b.TemplateOf(k)) || !b.Available(k)) return false;
            var site = Sites(14).FirstOrDefault(p => b.ProbeIndex(k, p).Status == ConstructionPlacementStatus.Clear);
            if (site == default) return false;
            return (k switch { 9 => b.BuildFarm(site), 3 => b.BuildBarracks(site), 4 => b.BuildMill(site), _ => b.BuildIndex(k, site) }) != null;
        }
        if (Buildings(9) < (careful ? 3 : 1) && Place(9)) actions++;
        if (Buildings(3) == 0 && Place(3)) actions++;
        if (Buildings(4) == 0 && Place(4)) actions++;
        if (workers.Length < (careful ? 3 : 1) && b.FreePeople > 0 && b.RecruitmentCount == 0 &&
            b.OrderUnit(home, 10) && b.StartProduction(home)) actions++;
        if (tick % 500 == 0 && workers.Length > 0)
        {
            var tree = Sites(20).FirstOrDefault(p => b.Harvestable(p));
            if (tree != default) actions += b.GatherTimber(workers.Select(a => a.Id).ToArray(), tree);
        }
        if (b.PlayerBarracks is { ConstructionRemaining: <= 0 } barracks && b.BarracksRecruitmentCount == 0 &&
            troops.Length < (careful ? 18 : 4) && b.FreePeople > 0 && b.OrderUnit(barracks, 0) && b.StartProduction(barracks)) actions++;
        if (!careful) return actions;
        if (Buildings(15) == 0 && Place(15)) actions++;
        if (own.Any(a => a.Index02 == 15 && a.ConstructionRemaining <= 0))
        {
            if (Buildings(13) < 2 && Place(13)) actions++;
            if (Buildings(5) < 5 && tick % 500 == 0)
            {
                int old = b.LineIndex;
                try
                {
                    b.LineIndex = 5;
                    var from = home.Cell + new Vector2I(-4, 8);
                    if (b.CanAffordBridge(5)) actions += b.BuildBridge(from, from + new Vector2I(4, 0));
                }
                finally { b.LineIndex = old; }
            }
        }
        if (troops.Length > 0 && tick % 200 == 0)
        {
            var enemy = b.Actors.Where(a => a.Standing && b.Attackable(a) && b.AtWar(home, a) &&
                (a.VisibleTo & (1 << b.Rules.PlayerSlot)) != 0).OrderBy(a => a.Cell.DistanceSquaredTo(home.Cell)).FirstOrDefault();
            if (enemy != null && (enemy.Cell.DistanceSquaredTo(home.Cell) < 400 || campaign && troops.Length >= 12) &&
                b.Attack(troops.Select(a => a.Id).ToArray(), enemy.Id)) actions++;
        }
        return actions;
    }
}
