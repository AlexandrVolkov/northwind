using System.Buffers.Binary;
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Threading.Tasks;
using Godot;
using Northwind;

/// <summary>A campaign played by a bot with the orders of the player alone (docs/campaign-tour.md): he builds and recruits on the map of the hero, wages war, takes the troop over the edge of the map, saves and loads on the
/// way, goes on to the next map and comes back to the ones he has left. The invariants of <see cref="SoakWatch"/> are looked over all the time. TOUR_HERO=0,1,2 TOUR_VISITS=12 TOUR_TICKS=6000 TOUR_AI=original|improved
/// makes a longer tour and prints a line for every visit.</summary>
public partial class TestRunner
{
    private async Task CampaignTourChecks()
    {
        string Env(string name) => System.Environment.GetEnvironmentVariable(name) ?? "";
        int Number(string name, int other) => Env(name) is { Length: > 0 } text ? int.Parse(text) : other;
        bool talk = Env("TOUR_TICKS") != "" || Env("TOUR_VISITS") != "";
        var heroes = Env("TOUR_HERO") is { Length: > 0 } list ? list.Split(',').Select(int.Parse).ToArray() : [0, 1];
        int visits = Number("TOUR_VISITS", 3), ticks = Number("TOUR_TICKS", 700);
        var previous = (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current);
        string root = ProjectSettings.GlobalizePath("user://checks/campaign-tour-" + Guid.NewGuid().ToString("N")); System.IO.Directory.CreateDirectory(root);
        int blows = 0, crossed = 0;
        try
        {
            foreach (int hero in heroes)
            {
                string who = new[] { "Олег", "Игорь", "Эйрик" }[hero];
                GameSession.Slot = 9800 + hero; GameSession.HeroName = who; GameSession.HeroRecord = hero; GameSession.TestMode = true; GameSession.NewGame = true; GameSession.LoadPath = null; GameSession.StartMap = 0; MapAssets.Current = 1;
                var start = CampaignEpisode.Load().HeroPlace(hero); GameSession.StartMap = CampaignEpisode.Load().MapAt(start.X, start.Y);
                var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); scene.ProcessMode = ProcessModeEnum.Disabled; scene.CampaignSavePath = System.IO.Path.Combine(root, $"{hero}-campaign.sav");
                AddChild(scene); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                var tour = new CampaignTour(scene, System.IO.Path.Combine(root, $"{hero}.sav"), talk, who);
                try
                {
                    if (Env("TOUR_AI") is { Length: > 0 } ai) scene.Battle.ImprovedAi = ai != "original";
                    await tour.Run(visits, ticks);
                }
                catch (Exception e) { tour.Problems.Add($"map {MapAssets.Current}, update {tour.Updates}: {e.GetType().Name} {e.Message} {string.Join(" < ", e.StackTrace?.Split('\n').Where(l => l.Contains("Northwind") || l.Contains("Tour")).Take(5).Select(l => l.Trim()) ?? [])}"); }
                finally { RemoveChild(scene); scene.QueueFree(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
                if (talk) foreach (string line in tour.Problems) GD.Print($"TOUR {who} FOUND {line}");
                Check(tour.Problems.Count == 0, $"The campaign of {who}: {tour.Path} without a finding ({string.Join(" | ", tour.Problems.Take(4))})");
                Check(tour.Visits == visits && tour.Loads >= visits - 1 && tour.Returns > 0, $"The campaign of {who}: {tour.Visits} visits, {tour.Loads} loads, {tour.Returns} returns ({tour.Path})");
                Check(tour.Recruits > 0 && tour.Walked > 0, $"The campaign of {who}: he recruits ({tour.Recruits}), he walks over the border {tour.Walked} times, with {tour.Crossed} soldiers, {tour.Blows} fall in the war"); blows += tour.Blows; crossed += tour.Crossed;
            }
            Check(crossed > 0, $"Soldiers go over the borders with a hero ({crossed}); a troop may also fall to the last man before that");
            Check(blows > 0, $"Somebody falls in the wars of the campaigns ({blows})");
        }
        finally
        {
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current) = previous;
            System.IO.Directory.Delete(root, true);
        }
    }

    private sealed class CampaignTour(SkirmishMain scene, string save, bool talk, string who)
    {
        public readonly List<string> Problems = []; public int Updates, Visits, Loads, Returns, Recruits, Crossed, Blows, Falls, Walked, Clicks; public string Path = "";
        private readonly Random _random = new(7); private readonly Dictionary<(int, int), int> _seen = [];
        private Skirmish Battle => scene.Battle;
        /// <summary>The row of the barracks: the militiaman, the archer, the arsonist, the knight.</summary>
        private static readonly int[] Hired = [0, 1, 17, 18];
        private Skirmish? _watched; private SoakWatch? _watch; private int _tick; private double _worst, _crossing; private readonly HashSet<string> _told = [];
        private bool Mine(SkirmishActor a) => a.Alive && a.Record[3] == Battle.Rules.PlayerSlot;
        private SkirmishActor[] Men => [.. Battle.Actors.Where(a => Mine(a) && !a.Structure && !a.Worker && !a.Hero)];
        private (int X, int Y) Place => scene.CurrentPlace()!.Value;

        public async Task Run(int visits, int ticks)
        {
            for (int visit = 0; visit < visits; visit++)
            {
                Visits++; Path += (Path == "" ? "" : "→") + MapAssets.Current; bool back = !_seen.TryAdd(Place, 1); if (back) { _seen[Place]++; Returns++; }
                long began = Stopwatch.GetTimestamp(); int dead = Battle.Actors.Count(a => !a.Alive), first = Updates; _worst = 0;
                bool home = Battle.PlayerCastle.Alive;
                for (int k = 0; k < ticks; k++)
                {
                    if (home && k % 100 == 20) Settle();
                    if (k % 30 == 7) scene.Camera.Position = new Vector2(_random.Next(8, Battle.Map.Width - 8), _random.Next(8, Battle.Map.Height - 8)) * 32;   // the player looks about: nothing of the world may depend on it
                    if ((!home || k >= ticks / 2) && k % 200 == 60) War();
                    await Step();
                    if (k == ticks * 3 / 4) Reload();
                }
                Blows += Math.Max(0, Battle.Actors.Count(a => !a.Alive) - dead);
                if (talk) GD.Print($"TOUR {who} visit {visit + 1} map {MapAssets.Current} {(back ? "again" : "")} {Updates - first} updates, {Stopwatch.GetElapsedTime(began).TotalMilliseconds / Math.Max(1, Updates - first):0.0} ms (worst {_worst:0}, the way here {_crossing:0}), men {Men.Length} foes {Battle.Actors.Count(a => a.Alive && !Mine(a) && !a.Scenery)} outcome '{Battle.Outcome}'");
                if (visit + 1 < visits) await Leave();
            }
            Collect();
        }
        /// <summary>A frame of the game's scene for every update: its clock, the campaign, the border, the sounds and the windows go as in the game.</summary>
        private async Task Step()
        {
            if (Battle != _watched) { Collect(); _watched = Battle; _watch = new SoakWatch(Battle); _tick = 0; }
            var battle = Battle; long before = battle.UpdatesRun, at = Stopwatch.GetTimestamp();
            _watch!.Step(_tick++, () => { for (int k = 0; k < 8 && scene.Battle == battle && battle.UpdatesRun == before; k++) scene._Process(1 / 36.4); });
            double ms = Stopwatch.GetElapsedTime(at).TotalMilliseconds; if (Battle != battle) _crossing = ms; else _worst = Math.Max(_worst, ms); Updates++;   // the way to another map apart: 10EC3 steps a map come back to 800h times under «Имитация изменений на карте...»
            if (Updates % 16 == 0) await scene.ToSignal(scene.GetTree(), SceneTree.SignalName.ProcessFrame);   // the engine frees the windows the scene has thrown away
            if (Battle.Outcome == "") return;
            // The leader of the test mode can still fall within one update: the player loads his last save.
            Falls++; if (talk) GD.Print($"TOUR {who} map {MapAssets.Current}, update {Updates}: {Battle.Outcome} ({Battle.Events.LastOrDefault()})");
            if (!Battle.Outcome.StartsWith("Поражение") || !System.IO.File.Exists(save) || !scene.LoadGame(save) || Battle.Outcome != "") throw new InvalidOperationException($"the battle ended: {Battle.Outcome}");
        }
        private void Collect()
        {
            if (_watch == null) return;
            foreach (var (kind, found) in _watch.Findings) foreach (string line in found) Problems.Add($"visit {Visits}: {kind}: {line}");
            _watch = null;
        }
        /// <summary>The player at home: a barracks and a farm, workers at the trees, soldiers.</summary>
        private void Settle()
        {
            var home = Battle.PlayerCastle.Cell;
            Vector2I? Site(Func<Vector2I, ConstructionPlacement> probe) => Enumerable.Range(0, 41 * 41).Select(k => home + new Vector2I(k % 41 - 20, k / 41 - 20)).Where(c => Battle.Inside(c) && c.DistanceSquaredTo(home) > 30 && probe(c).Status == ConstructionPlacementStatus.Clear).OrderBy(c => c.DistanceSquaredTo(home)).Cast<Vector2I?>().FirstOrDefault();
            var barracks = Battle.Actors.Where(a => Mine(a) && Skirmish.IsBarracks(a)).ToArray();
            if (barracks.Length == 0) { if (Site(Battle.ProbeBarracks) is { } cell) Battle.BuildBarracks(cell); }
            else if (!Battle.Actors.Any(a => Mine(a) && a.Source.TemplateName == "Лесопилка")) { if (Site(Battle.ProbeMill) is { } cell) Battle.BuildMill(cell); }
            var workers = Battle.Actors.Where(a => Mine(a) && a.Worker).ToArray(); if (workers.Length < 6) Battle.QueueWorker();
            var idle = workers.Where(a => (a.Record[0x14] & 7) == 0).Select(a => a.Id).ToArray();
            if (idle.Length > 0 && Enumerable.Range(0, Battle.Map.Width * Battle.Map.Height).Select(k => new Vector2I(k % Battle.Map.Width, k / Battle.Map.Width)).Where(Battle.Harvestable).OrderBy(c => c.DistanceSquaredTo(home)).Cast<Vector2I?>().FirstOrDefault() is { } tree) Battle.GatherTimber(idle, tree);
            foreach (var house in barracks) if (Men.Length < 40 && Battle.QueueUnit(house, Hired[_random.Next(Hired.Length)]) || Battle.QueueBarracksMilitia(house)) Recruits++;
        }
        /// <summary>The troop and the leader attack the nearest building or unit of the settlements of the others.</summary>
        private void War()
        {
            var men = Men.Append(Battle.Hero).Where(a => a.Alive).ToArray(); if (men.Length == 0) return;
            var goal = Battle.Actors.Where(a => a.Alive && !Mine(a) && !a.Scenery && Battle.AiSlots.Contains(a.Record[3]) && Battle.Attackable(a)).OrderBy(a => a.Cell.DistanceSquaredTo(men[0].Cell)).FirstOrDefault();
            if (goal != null) Battle.Attack(men.Select(a => a.Id), goal.Id);
        }
        /// <summary>F5 and F9: the world of the save is the world that was saved, byte for byte (record 0x11). Before the load the world that is played is held in every field against that of the image of the save and against that of its journal
        /// run again: the world that is played has itself been loaded from images on the way, so the journal proves that they went on as the world would have without them.</summary>
        private void Reload()
        {
            string before = WalkPublicState(scene); scene.SaveGame(save, "Игра"); Compare(); long at = Stopwatch.GetTimestamp();
            if (!scene.LoadGame(save)) { Problems.Add($"visit {Visits}, map {MapAssets.Current}: the save does not load"); return; }
            var differ = SkirmishSave.VerifyState(save, Battle, (scene.Campaign.PlaceX, scene.Campaign.PlaceY)); Loads++;
            if (differ is not { Length: 0 } || before != WalkPublicState(scene)) Problems.Add($"visit {Visits}, map {MapAssets.Current}: the loaded world differs: {(differ == null ? "no record 0x11" : string.Join(',', differ))}");
            if (talk) GD.Print($"TOUR {who} loaded in {Stopwatch.GetElapsedTime(at).TotalSeconds:0.0} s, map {MapAssets.Current}, {(differ is { Length: 0 } ? "the same" : "DIFFERS")}");
        }
        private void Compare()
        {
            var data = SkirmishSave.Read(save); if (data.Image == null) { Problems.Add($"visit {Visits}, map {MapAssets.Current}: no image in the save ({Battle.Events.LastOrDefault(e => e.Contains("образа"))})"); return; }
            string[] scene = ["<CampaignFile>k__BackingField", "<Events>k__BackingField"];   // the scene gives the file; it writes its own lines among those of the world (the save, the load)
            Battle.SyncObjectPool();   // the writing of the record 0x11 does it, every reader of the pool too
            string Differ(Skirmish other, string[] more) { other.SyncObjectPool(); return WorldImage.Differ(Battle, other, [.. scene, .. more]); }
            using (var world = SkirmishMain.RestoreSkirmish(data)) { string way = world.LoadedFromImage ? Differ(world, []) : "the image is not read"; if (way != "") Problems.Add($"visit {Visits}, map {MapAssets.Current}: the world of the image differs: {way}"); }
            foreach (string shared in WorldImage.SharedWithStatics(Battle)) Problems.Add($"visit {Visits}, map {MapAssets.Current}: a static object in the world: {shared}");
            long at = Stopwatch.GetTimestamp(); using var again = SkirmishMain.RestoreSkirmish(data with { Image = null }); string differ = Differ(again, WorldImage.OfReplay);
            if (differ != "") Problems.Add($"visit {Visits}, map {MapAssets.Current}: the world of the journal differs: {differ}");
            if (talk) GD.Print($"TOUR {who} map {MapAssets.Current}: image {data.Image.Length / 1024} KB, the journal in {Stopwatch.GetElapsedTime(at).TotalSeconds:0.0} s {(differ == "" ? "the same" : "DIFFERS")}");
        }
        /// <summary>The cells the leader can walk to now: other units do not count as walls.</summary>
        private HashSet<Vector2I> Reachable(Func<Vector2I, bool>? avoid = null)
        {
            var battle = Battle; var hero = battle.Hero; var seen = new HashSet<Vector2I> { hero.Cell }; var queue = new Queue<Vector2I>(seen); int area = battle.Map.Width * battle.Map.Height;
            bool Open(Vector2I c) => battle.Inside(c) && avoid?.Invoke(c) != true && (battle.CanStand(hero, c) || battle.ActorOf(battle.Occupancy.Cells[area + c.Y * battle.Map.Width + c.X]) is { Structure: false, Scenery: false });
            while (queue.Count > 0) { var c = queue.Dequeue(); for (int dy = -1; dy <= 1; dy++) for (int dx = -1; dx <= 1; dx++) { var n = c + new Vector2I(dx, dy); if (!seen.Contains(n) && Open(n)) { seen.Add(n); queue.Enqueue(n); } } }
            return seen;
        }
        /// <summary>The troop, then the leader go over the edge to a neighbouring place: one not seen yet, every third time one that was left.</summary>
        private async Task Leave(int fallen = 0)
        {
            var episode = CampaignEpisode.Load(); var here = Place; int from = MapAssets.Current; var battle = Battle;
            var traps = battle.Pits.Select(r => new Vector2I((int)(BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(4)) >> 5), (int)(BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(8)) >> 5))).ToList();
            var reach = Reachable();
            // A pit covers its cell and the cells left of and above it (the leader fell at (1, 40) and (2, 39) by the pit (2, 40) of the map 2).
            int Room(Vector2I c) => traps.Count == 0 ? 99 : traps.Min(t => Math.Max(Math.Max(t.X - 1 - c.X, c.X - t.X), Math.Max(t.Y - 1 - c.Y, c.Y - t.Y)));
            var clear = Reachable(c => Room(c) < 1);   // the cells the leader reaches without stepping into a pit
            bool Safe(Vector2I c) => Room(c) >= 1 && clear.Contains(c);
            var ways = new[] { 0, 2, 4, 6 }.Select(d => (Direction: d, To: (X: here.X + OriginalCampaignExit.Steps[d].Item1, Y: here.Y + OriginalCampaignExit.Steps[d].Item2)))
                .Where(w => episode.MapAt(w.To.X, w.To.Y) is var m && m != 0 && m != from && m != 10).Select(w => (w.Direction, w.To, Edge: reach.Where(c => OriginalCampaignExit.Direction(c.X, c.Y, battle.Map.Width, battle.Map.Height) == w.Direction).OrderBy(c => c.DistanceSquaredTo(battle.Hero.Cell)).ToArray())).ToArray();
            if (talk) GD.Print($"TOUR {who} map {from}: the leader at {battle.Hero.Cell}, reach {reach.Count} cells, edges {string.Join(" ", ways.Select(w => $"{w.Direction}:{w.Edge.Length}"))}");
            bool again = Visits % 3 == 2; var way = ways.OrderBy(w => w.Edge.Length == 0).ThenBy(w => _seen.GetValueOrDefault(w.To) * (again ? -1 : 1)).ThenBy(w => !w.Edge.Any(Safe)).ThenBy(_ => _random.Next()).First();
            // The traps of the original lie before some edges (map 1: (126, 39), (126, 43); map 2: (1, 36), (2, 40)): the leader is not sent onto them, nor the troop, and an edge with no cell clear of them is taken last.
            var edge = way.Edge.Where(Safe).OrderByDescending(c => Math.Min(Room(c), 3)).ThenBy(c => c.DistanceSquaredTo(battle.Hero.Cell)).ToArray(); if (edge.Length == 0) edge = way.Edge;
            // Near a pit (map 1: (126, 39), (126, 43) before the eastern edge; map 2: (1, 36), (2, 40) on the western one) the leader first walks to a cell
            // a few steps inside, clear of the pits, and from there straight on to the edge, so that the path does not cut across a pit.
            Vector2I? Stage(Vector2I goal) => Room(goal) >= 6 ? null : clear.Where(c => Math.Max(Math.Abs(c.X - goal.X), Math.Abs(c.Y - goal.Y)) is >= 3 and <= 5 && Room(c) >= 2)
                .OrderByDescending(c => Math.Min(Room(c), 4)).ThenBy(c => c.DistanceSquaredTo(goal)).Select(c => (Vector2I?)c).FirstOrDefault();
            var men = Men.OrderBy(a => a.Cell.DistanceSquaredTo(battle.Hero.Cell)).Take(12).ToArray();
            for (int attempt = 0; attempt < 3 && Battle == battle && edge.Length > 0; attempt++)
            {
                var goal = edge[attempt * (edge.Length - 1) / 3]; var gate = edge.OrderBy(c => c.DistanceSquaredTo(goal)).Take(7).ToArray();
                for (int k = 0; k < men.Length; k++) if (men[k].Alive && !men[k].Removed) battle.Move([men[k].Id], gate[Math.Min(gate.Length - 1, 1 + k % 6)]);
                // the troop goes ahead, up to the edge (a far edge takes the men a while; a troop left behind does not go over with the leader)
                for (int k = 0; k < 4000 && Battle == battle && men.Any(a => a.Alive && !a.Removed && (k < 300 || a.Cell.DistanceSquaredTo(goal) > 8 * 8)); k++) { await Step(); if (k % 400 == 399) for (int m = 0; m < men.Length; m++) if (men[m].Alive && !men[m].Removed && (men[m].Record[0x2d] & 15) != 2) battle.Move([men[m].Id], gate[Math.Min(gate.Length - 1, 1 + m % 6)]); }
                if (Stage(goal) is { } side) { battle.Move([battle.Hero.Id], side); for (int k = 0; k < 6000 && Battle == battle && battle.Hero.Alive && battle.Hero.Cell.DistanceSquaredTo(side) > 1; k++) { await Step(); if (k % 100 == 99 && (battle.Hero.Record[0x2d] & 15) != 2) battle.Move([battle.Hero.Id], side); } if (Battle != battle) break; }
                var last = battle.Hero.Cell; battle.Move([battle.Hero.Id], goal);
                for (int k = 0, still = 0; k < 8000 && still < 8 && Battle == battle; k++)
                {
                    await Step(); if (Battle != battle) break;
                    if (k % 100 == 99 && battle.Hero.Alive && (battle.Hero.Record[0x2d] & 15) != 2) { Clicks++; battle.Move([battle.Hero.Id], goal); }   // somebody stood in the way and the walk is over: another click
                    if (k % 200 == 199) { still = battle.Hero.Cell == last ? still + 1 : 0; last = battle.Hero.Cell; }
                }
            }
            if (Battle != battle && MapAssets.Current == from)
            {   // the leader fell on the way and the last save of this map was loaded: once more from there
                if (fallen < 3) { await Leave(fallen + 1); return; }
                battle = Battle;
            }
            if (MapAssets.Current != from)
            {
                int with = Men.Count(a => a.Cell.DistanceSquaredTo(Battle.Hero.Cell) <= 15 * 15); Crossed += with; Walked++;
                if (talk) GD.Print($"TOUR {who} map {from} left by the edge {way.Direction} for {MapAssets.Current}, with {with} men, {Clicks} repeated clicks so far"); return;
            }
            // On the map 1 two pits of the original lie before the eastern edge ((126, 39) and (126, 43), docs/campaign-items.md) and the bot walks into them. With HeroReturns the leader is away for 30 s then, and the travel needs him.
            for (int k = 0; k < 1500 && !Battle.Hero.Alive && Battle.HeroReturnsIn > 0; k++) await Step();
            // The bot found no way on foot (a river, a wall, a siege): the travel of the test mode (F2).
            if (talk) GD.Print($"TOUR {who} map {from}: no way on foot to {episode.MapAt(way.To.X, way.To.Y)} (edge cells {edge.Length}, the leader at {battle.Hero.Cell}, {Clicks} repeated clicks so far)");
            if (!scene.TravelTo(episode.MapAt(way.To.X, way.To.Y))) Problems.Add($"visit {Visits}: map {from} cannot be left");
        }
    }
}
