using System.Buffers.Binary;
using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>B08: the units of the player that come to rest on the border of the map go over to the neighbouring place (92F1..9342, 10799 → 103EC) and wait there for the leader (10802). The orders are those of the
    /// player, the exit of the leader is the one the frame of the game takes (<see cref="Skirmish.TakeLeaderExit"/>).</summary>
    private async System.Threading.Tasks.Task CampaignArmyChecks()
    {
        var before = (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current);
        int slot = 9850; while (new[] { "game", "campaign", "auto" }.Any(k => System.IO.File.Exists(SkirmishMain.SlotFile(k, slot)))) slot++;
        (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.LoadPath) = (slot, "Олег", 0, false, true, null);
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); scene.ProcessMode = ProcessModeEnum.Disabled; AddChild(scene);
        try
        {
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            void Play(int updates) { for (int i = 0; i < updates; i++) { long was = scene.Battle.UpdatesRun; scene.Battle.Advance(1 / scene.Battle.Rules.TicksPerSecond); scene.Campaign.Count((int)(scene.Battle.UpdatesRun - was)); } }
            static int Row(SkirmishActor a) => a.Cell.Y;
            // before the first update, for the game and for every replay of it: no beasts (two bites kill a soldier, and where they walk depends on every change of the world), and the invention the leader will take along
            // (made later it would be a change the journal does not hold, and the settlement acts by its tree while the leader is away)
            void Prepare(Skirmish b)
            {
                foreach (var a in b.Actors.Where(a => a.Alive && a.Source.TemplateName is "Волк" or "Медведь").ToList()) b.LeaveWorldForTest(a);
                var made = b.DevelopmentTree(b.Rules.PlayerSlot); int at = OriginalTechRules.Find(made, 0, 16); Check(at >= 0 && (made[at] & 0x80) == 0, "B08: the catapult is not invented yet"); OriginalTechRules.Complete(made, 0, 16);
            }
            Skirmish Again(Skirmish b, int map)
            {
                int was = MapAssets.Current; MapAssets.Current = map;
                try { return SkirmishSave.Restore(SkirmishSave.Unpack(SkirmishSave.Pack(SkirmishSave.Capture(b, "", map))), GameData.Read<MapData>(MapAssets.Path("map.json")), GameData.Read<ScenarioData>(MapAssets.Path("scenario.json")),
                    GameData.Read<TemplatesData>("res://assets/imported/templates.json"), b => { SkirmishMain.StartTweaks(b); if (map == 1) Prepare(b); }); }
                finally { MapAssets.Current = was; }
            }
            // the way to the edge past the wolves (two bites kill a soldier): the points a player would send them by; the last one is the cell of the border
            List<Vector2I> Way(SkirmishActor unit, int direction, int far)
            {
                var b = scene.Battle; var beasts = b.Actors.Where(o => o.Alive && o.Source.TemplateName is "Волк" or "Медведь").Where(o => o.Alive && ((Vector2)(o.Cell - unit.Cell)).Length() >= far).Select(o => o.Cell).ToList();
                var from = new Dictionary<Vector2I, Vector2I> { [unit.Cell] = unit.Cell }; var queue = new Queue<Vector2I>([unit.Cell]);
                while (queue.TryDequeue(out var c))
                {
                    int edge = OriginalCampaignExit.Direction(c.X, c.Y, b.Map.Width, b.Map.Height);
                    if (edge == direction && (b.TerrainByte(c) & 7) != 1)
                    {
                        var way = new List<Vector2I> { c }; while (from[c] != c) { c = from[c]; way.Add(c); }
                        way.Reverse(); return [.. way.Where((_, i) => i % 10 == 9 && i < way.Count - 5), way[^1]];
                    }
                    if (edge >= 0 && c != unit.Cell) continue;
                    for (int dy = -1; dy <= 1; dy++) for (int dx = -1; dx <= 1; dx++) { var n = c + new Vector2I(dx, dy); if (b.Inside(n) && !from.ContainsKey(n) && b.CanStand(unit, n) && beasts.All(o => ((Vector2)(o - n)).Length() >= far)) { from[n] = c; queue.Enqueue(n); } }
                }
                return far > 0 ? Way(unit, direction, far - 3) : throw new InvalidOperationException($"No way from {unit.Cell} to the edge {direction}");
            }
            // walks until all of them have left (or the updates are over); the orders are repeated: a soldier on the way turns to every enemy he sees, and a crowd at the edge ends some walks beside the goal
            var lastHealth = new Dictionary<uint, int>();   // a man heals on the way: the health of his last update on the map
            int WalkOff(List<SkirmishActor> units, int direction, int limit, bool untilEdge = false)
            {
                var way = Way(scene.Battle.Hero, direction, 9); int spent = 0, at = 0, last = -1000;
                for (; spent < limit && units.Any(u => u.Alive) && !(untilEdge && units[0].Cell == way[^1] && (units[0].Record[0x2d] & 15) == 0); spent++)
                {
                    var alive = units.Where(u => u.Alive).OrderByDescending(u => (u.Cell - way[^1]).LengthSquared()).ToList();   // the last one leads: the others wait at his point, nobody meets the wolves alone
                    if (at < way.Count - 1 && ((Vector2)(alive[0].Cell - way[at])).Length() < 5) { at++; last = -1000; }   // the one the way starts from: with the others at his point he would get a new order every update
                    if (spent - last >= 60) { last = spent; if (!untilEdge && spent > 0) { way = Way(alive[0], direction, 9); at = 0; }   // the beasts walk about: a new way past them
                        scene.Battle.Move(alive.Select(u => u.Id), way[at]); }
                    Play(1); foreach (var u in units) if (u.Alive) lastHealth[u.Id] = u.Health;
                }
                return spent;
            }
            bool LeaderOff(int direction, int map)
            {
                var hero = scene.Battle.Hero; var way = Way(hero, direction, 9); int at = 0, last = -1000;
                for (int spent = 0; spent < 6000 && hero.Alive; spent++)
                {
                    if (at < way.Count - 1 && ((Vector2)(hero.Cell - way[at])).Length() < 4) { at++; last = -1000; }
                    if (spent - last >= 400) { last = spent; scene.Battle.Move([hero.Id], way[at]); }
                    var was = scene.Battle; Play(1); if (!was.TakeLeaderExit()) continue; Check(was.HalfStep, "The loop 319F ends with the step in which the leader left"); if (scene.CheckBorderCrossing()) return MapAssets.Current == map;
                }
                return false;
            }
            var home = scene.Battle; int height = home.Map.Height; Check(home.UpdatesRun == 0, "The world is prepared before its first update"); Prepare(home); Play(2);
            for (int n = 0; n < 2; n++) { Check(home.QueueWorker(), "B08: a worker is ordered"); int had = home.Actors.Count(a => a.Team == 0 && a.Alive && a.Worker); for (int i = 0; i < 2500 && home.Actors.Count(a => a.Team == 0 && a.Alive && a.Worker) == had; i++) Play(1); }
            var soldiers = home.Actors.Where(a => a.Team == 0 && a.Alive && !a.Structure && !a.Hero && !a.Worker).Take(3).ToList(); var worker = home.Actors.First(a => a.Team == 0 && a.Alive && a.Worker);
            Check(soldiers.Count == 3 && home.CampaignFile == scene.CampaignSavePath && home.CampaignPlace == (0, 0), $"B08: the map 1 has three soldiers for the walk ({soldiers.Count})");
            var south = Way(home.Hero, 4, 9)[^1]; GD.Print($"B08: the edge {south}, the soldiers {string.Join(" ", soldiers.Select(s => s.Cell))}, the worker {worker.Cell}");

            // the squad goes over the southern border by one order
            var picked = home.FormSquad(soldiers.Select(s => s.Id)); int own = home.Actors.Count(a => a.Team == 0 && a.Alive); uint gold = home.Gold;
            scene.Selection.Clear(); foreach (var s in soldiers) scene.Selection.Add(s.Id);
            static int Cells(Skirmish b, List<SkirmishActor> units) => b.Occupancy.Cells.ToArray().Count(c => units.Any(u => c == u.Id)); int men = Cells(home, soldiers);
            int spent = WalkOff(soldiers, 4, 6000); var health = soldiers.ToDictionary(s => s.Id, s => lastHealth[s.Id]);
            GD.Print($"B08: the soldiers have left after {spent} updates: {string.Join(" ", soldiers.Select(s => $"{s.Cell} alive {s.Alive}"))}");
            Check(soldiers.All(s => !s.Alive && s.Removed && !s.Dying && Row(s) == height - 1), "B08: the soldiers have left by the southern row, they are not dead bodies");
            Play(1); Check(!home.Actors.Any(a => soldiers.Contains(a) && a.Alive) && men > 0 && Cells(home, soldiers) == 0, "B08: no cell keeps them");
            Check(home.PlayerSquads().Count == 0 && picked.Squad != 0 && home.SquadMembers(picked.Squad).Count == 0, "B08: their squad is empty");
            Check(home.Hero.Alive && home.Outcome == "" && MapAssets.Current == 1 && !home.LeaderExit, "B08: the leader and the game stay on the map 1");
            Check(home.Actors.Count(a => a.Team == 0 && a.Alive) <= own - 3 && home.Gold >= gold, "B08: the army is three men smaller and the stores are not touched (only the leader takes half of them)");

            // a worker too
            spent = WalkOff([worker], 4, 6000); Check(!worker.Alive && worker.Removed && Row(worker) == height - 1, $"B08: a worker goes over as well (after {spent}, {worker.Cell})");

            // the west of the place (0, 0) is outside the grid: 103EC answers FFh and the unit stays
            var other = home.Actors.First(a => a.Team == 0 && a.Alive && !a.Structure && !a.Hero);
            void Put(SkirmishActor a, Vector2I cell)
            {   // a direct placement (not an order: only for the cases that are not replayed)
                scene.Battle.Occupancy.ClearReference(a.Id); BinaryPrimitives.WriteUInt32LittleEndian(a.Record.AsSpan(4), (uint)cell.X * 32 + 16); BinaryPrimitives.WriteUInt32LittleEndian(a.Record.AsSpan(8), (uint)cell.Y * 32 + 16);
                scene.Battle.Occupancy.WriteFootprint(a.Parameters[3], a.Parameters[4], a.Record[0x0d], (uint)cell.X * 32 + 16, (uint)cell.Y * 32 + 16, a.Id);
            }
            string now = WorldFingerprint(home); using (var again = Again(home, 1)) Check(WorldFingerprint(again) == now, "B08: the journal repeats the departures");
            string save = System.IO.Path.ChangeExtension(ProjectSettings.GlobalizePath(SkirmishMain.SavePath), ".army"); scene.SaveGame(save, "Игра"); var file = System.IO.File.ReadAllBytes(ProjectSettings.GlobalizePath(scene.CampaignSavePath));

            // rest and passing
            var border = new Vector2I(south.X, height - 1); Vector2I inside = border + new Vector2I(0, -3);
            Put(other, border); Play(40); Check(other.Alive && other.Cell == border, "B08: a unit that stands on the border without having walked stays (92CA runs only when a movement ends)");
            home.Move([other.Id], inside); int passed = 0; for (int i = 0; i < 400 && other.Alive && other.Cell != inside; i++) { Play(1); if (other.Cell.Y == height - 1) passed++; }
            Check(other.Alive && passed > 0 && other.Cell == inside, $"B08: a unit that walks through the border cells does not leave ({passed} updates on the border, {other.Cell})");
            var west = ReachableEdge(home, 6); Put(other, west + new Vector2I(3, 0)); home.Move([other.Id], west); Play(300);
            Check(other.Alive && other.Cell == west, $"B08: there is no place west of (0, 0): the unit stays on the border ({other.Cell})");
            // D12C: the terrain class 1 under the unit forbids the exit; the same place with another class lets it go
            int hard = Enumerable.Range(0, home.Map.Cells.Length).Select(i => new Vector2I(i % home.Map.Width, i / home.Map.Width)).Where(c => (home.TerrainByte(c) & 7) == 1 && home.CanStand(other, c)).Select(c => c.Y * home.Map.Width + c.X).FirstOrDefault(-1);
            Check(hard >= 0, "B08: the map 1 has a cell of the class 1 where a unit can stand"); int edge = border.Y * home.Map.Width + border.X; var tile = home.Map.Cells[edge];
            if (hard >= 0) home.Map.Cells[edge] = home.Map.Cells[hard]; Put(other, inside); home.Move([other.Id], border); Play(200);
            Check(other.Alive && other.Cell == border, $"B08: the class 1 of the border cell forbids the exit ({other.Cell}, alive {other.Alive})");
            home.Map.Cells[edge] = tile; Put(other, inside); home.Move([other.Id], border); Play(200); Check(!other.Alive && other.Removed, $"B08: without it he leaves ({other.Cell})");

            // the save of the map left by the troops, then the leader
            Check(scene.LoadGame(save) && WorldFingerprint(scene.Battle) == now && System.IO.File.ReadAllBytes(ProjectSettings.GlobalizePath(scene.CampaignSavePath)).SequenceEqual(file), "B08: F5/F9 gives back the world and the men on the way");
            home = scene.Battle; var known = home.DevelopmentTree(home.Rules.PlayerSlot).ToArray();
            Check(LeaderOff(4, 4), $"B08: the leader comes to rest on the border and goes to the map 4 ({MapAssets.Current})"); var next = scene.Battle;
            var came = next.Actors.Where(a => a.Team == 0 && a.Alive && !a.Structure).ToList();
            Check(came.Count(a => a.Hero) == 1 && came.Count(a => a.Worker) == 1 && came.Count == 5, $"B08: three soldiers and a worker meet him there ({string.Join(", ", came.Select(a => $"{a.Source.TemplateName} {a.Cell}"))})");
            Check(came.Where(a => !a.Hero && !a.Worker).Select(a => a.Health).Order().SequenceEqual(health.Values.Order()), $"B08: with the health they left with ({string.Join(" ", health.Values.Order())} / {string.Join(" ", came.Where(a => !a.Hero && !a.Worker).Select(a => a.Health).Order())})");
            Check(came.All(a => a.Cell.Y < 40 && a.Record[0x1b] == 0), "B08: near the northern border, in no squad");
            Check(next.DevelopmentTree(next.Rules.PlayerSlot).SequenceEqual(known), "B08: the inventions go with the leader (10A1E)");
            Play(20); var man = came.First(a => !a.Hero && !a.Worker && a.Alive); var step = man.Cell + new Vector2I(0, 4); next.Move([man.Id], step); var from = man.Cell; Play(150);
            Check(man.Alive && man.Cell != from, $"B08: they obey ({from} → {man.Cell})");
            now = WorldFingerprint(next); using (var again = Again(next, 4)) Check(WorldFingerprint(again) == now && again.DevelopmentTree(0).SequenceEqual(known), "B08: the journal repeats the arrival of the army");

            // the inventions of the map 4 go back with him too (the record is replaced, not doubled)
            var tree4 = next.DevelopmentTree(next.Rules.PlayerSlot); OriginalTechRules.Complete(tree4, 0, 19); OriginalTechRules.Complete(tree4, 2, 9); OriginalTechRules.Complete(tree4, 0, 17); var known4 = tree4.ToArray();
            Check(!known4.SequenceEqual(known), "B08: something new is invented on the map 4");
            // back: one soldier first, then the leader; the return is replayed
            spent = WalkOff([man], 0, 3000); Check(!man.Alive && man.Removed, $"B08: the soldier goes back to the map 1 (after {spent}, {man.Cell})");
            int there = home.Actors.Count(a => a.Team == 0 && a.Alive && !a.Structure && !a.Worker);   // the settlement trains workers without him
            int filled = 0;
            {   // strangers fill the record (the place of the map 4, 0x22) before the leader reads the file on his return, so that the file of the journal holds them
                var filler = came.First(a => !a.Hero && !a.Worker && a.Alive); var record = filler.Record.ToArray(); var dos = new FileSaveDos(scene.CampaignSavePath);
                while (filled < 400 && next.SendToMap(filler, 0, 1, 1000, 80, dos)) { filled++; record.CopyTo(filler.Record, 0); }
                dos.Close(); record.CopyTo(filler.Record, 0); next.Occupancy.WriteFootprint(filler.Parameters[3], filler.Parameters[4], record[0x0d], BitConverter.ToUInt32(record, 4), BitConverter.ToUInt32(record, 8), filler.Id);
            }
            // this time by the frames of the game itself
            var row = Way(next.Hero, 0, 9)[^1]; for (int i = 0; i < 3000 && next.Hero.Cell.Y > 3; i++) { if (i % 400 == 0) next.Move([next.Hero.Id], row); Play(1); }
            next.Move([next.Hero.Id], row); scene.ProcessMode = ProcessModeEnum.Inherit;
            for (int i = 0; i < 3000 && scene.Battle == next && next.Hero.Alive; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            scene.ProcessMode = ProcessModeEnum.Disabled;
            Check(MapAssets.Current == 1 && scene.Battle == home, "B08: the leader follows"); int here = home.Actors.Count(a => a.Team == 0 && a.Alive && !a.Structure && !a.Worker);
            Check(here == there + 2, $"B08: the map 1 has the two of them again ({there} → {here})");
            Check(home.DevelopmentTree(home.Rules.PlayerSlot).SequenceEqual(known4), "B08: the map 1 has the inventions of the map 4");
            // the segment of the player in the record 0x22 of the map 4 is full: 103EC answers FFh, the soldier stays on the border; a replay must refuse him as well
            var back = home.Actors.Where(a => a.Team == 0 && a.Alive && !a.Hero && !a.Structure && !a.Worker).MaxBy(a => a.Cell.Y)!; WalkOff([back], 4, 1200, true);
            Check(filled > 50 && back.Alive && back.Cell.Y == height - 1, $"B08: with {filled} men on the way the next one is refused ({back.Cell}, alive {back.Alive})");
            now = WorldFingerprint(home); using (var again = Again(home, 1)) Check(WorldFingerprint(again) == now, "B08: the journal repeats the refusal");
            // the men left on the map 4 wait there
            Check(next.Actors.Count(a => a.Team == 0 && a.Alive && !a.Structure) == 3 && next.LeaderAway, "B08: the other three wait on the map 4");
            Play(50);
        }
        finally
        {
            RemoveChild(scene); scene.QueueFree(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            System.IO.Directory.CreateDirectory(System.IO.Path.GetDirectoryName(SkirmishMain.SlotFile("game", slot))!);
            foreach (var kind in new[] { "game", "campaign", "auto" }) System.IO.File.Delete(SkirmishMain.SlotFile(kind, slot));
            System.IO.File.Delete(System.IO.Path.ChangeExtension(SkirmishMain.SlotFile("game", slot), ".army"));
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current) = before;
        }
        await CampaignSameMapChecks();
    }

    /// <summary>The map 10 fills the column x = 3 of the grid: from (3, 0) to the south is (3, 1), another world of the same map (its own record 0x11), and the way back leads to the world left.</summary>
    private async System.Threading.Tasks.Task CampaignSameMapChecks()
    {
        int previous = MapAssets.Current; MapAssets.Current = 1; string file = System.IO.Path.Combine(System.IO.Path.GetTempPath(), $"nw-column-{System.Environment.ProcessId}.sav"); System.IO.File.Delete(file);
        GameSession.NewGame = true; GameSession.HeroRecord = 0;
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); scene.CampaignSavePath = file; scene.ProcessMode = ProcessModeEnum.Disabled; AddChild(scene);
        try
        {
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            bool Leave(int direction)
            {   // the leader is put on the edge (not an order: only the choice of the place is checked)
                int w = scene.Battle.Map.Width, h = scene.Battle.Map.Height;
                for (int i = 2; i < w - 2; i++)
                {
                    var c = direction switch { 0 => new Vector2I(i, 0), 2 => new Vector2I(w - 1, i), 4 => new Vector2I(i, h - 1), _ => new Vector2I(0, i) }; var hero = scene.Battle.Hero;
                    BinaryPrimitives.WriteUInt32LittleEndian(hero.Record.AsSpan(4), (uint)c.X * 32 + 16); BinaryPrimitives.WriteUInt32LittleEndian(hero.Record.AsSpan(8), (uint)c.Y * 32 + 16);
                    if (scene.CheckBorderCrossing()) return true;
                }
                return false;
            }
            Check(Leave(2) && Leave(2) && Leave(2) && MapAssets.Current == 10 && scene.CurrentPlace() == (3, 0), $"B08: the leader comes to the map 10 by its northern place ({MapAssets.Current}, {scene.CurrentPlace()})");
            var north = scene.Battle; Check(Leave(4) && MapAssets.Current == 10 && scene.CurrentPlace() == (3, 1) && scene.Battle != north && scene.Battle.Hero.Alive && scene.LeftPlaces.Contains((3, 0)), $"B08: the south of (3, 0) is (3, 1), a world of its own ({scene.CurrentPlace()})");
            Check(Leave(0) && scene.CurrentPlace() == (3, 0) && scene.Battle == north && north.Hero.Alive, "B08: and the way back leads to the world left");
        }
        finally { scene.QueueFree(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); MapAssets.Current = previous; System.IO.File.Delete(file); }
    }
}
