using System;
using System.Buffers.Binary;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Text;
using System.Text.Json;
using Godot;
using Northwind;

/// <summary>Long runs of the maps of the campaign without orders of the player (docs/campaign-soak.md): the AI settlements, the horde, the beasts and the scripts live on their own, and the invariants of the world are
/// looked over on the way. Without arguments every map runs for <see cref="ShortTicks"/> updates; SOAK_MAP=1,7 SOAK_TICKS=36400 SOAK_PLAYER=0 runs the given maps for longer (SOAK_RAID=1: with the troop of the player at war; SOAK_AI=original or improved: otherwise both) and prints a line per 100 s of the game.</summary>
public partial class TestRunner
{
    private const int ShortTicks = 2000;
    private void CampaignSoakChecks()
    {
        string Env(string name) => System.Environment.GetEnvironmentVariable(name) ?? "";
        var maps = Env("SOAK_MAP") is { Length: > 0 } list ? list.Split(',').Select(int.Parse).ToArray() : [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 21, 22];
        int ticks = Env("SOAK_TICKS") is { Length: > 0 } t ? int.Parse(t) : ShortTicks; bool talk = Env("SOAK_TICKS") != "";
        int? asked = Env("SOAK_PLAYER") is { Length: > 0 } p ? int.Parse(p) : null;
        bool raid = Env("SOAK_RAID") == "1";
        var templates = GameData.Read<TemplatesData>("res://assets/imported/templates.json"); int previous = MapAssets.Current;
        try
        {
            foreach (int map in maps) foreach (string ai in Env("SOAK_AI") is { Length: > 0 } one ? new[] { one } : ["improved", "original"])
            {
                MapAssets.Current = map; var scenario = GameData.Read<ScenarioData>(MapAssets.Path("scenario.json"));
                var rules = SkirmishMain.CampaignRules(scenario, asked ?? (map == 7 ? 1 : map == 9 ? 2 : 0)); rules.TestMode |= raid;
                using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Path("map.json")), scenario, templates, rules); battle.ImprovedAi = ai != "original";
                SkirmishMain.StartTweaks(battle);
                var dump = Env("SOAK_DUMP") is { Length: > 0 } when ? new SoakDump(when, Env("SOAK_DUMP_FILE")) : null;
                var watch = new SoakWatch(battle); string failure = ""; int tick = 0, lived = 0;
                try { for (; tick < ticks; tick++) { if (raid && tick % 200 == 100) Raid(battle); watch.Step(tick, () => battle.Advance(1 / 18.2)); dump?.After(battle, tick); if (tick % 40 == 0 && battle.Actors.Any(a => a.Alive && battle.AiSlots.Contains(a.Record[3]))) lived = tick; if (talk && tick % 1820 == 1819) GD.Print($"SOAK {map} {watch.Line(tick)}"); } }
                catch (Exception e) { failure = $"update {tick}: {e.GetType().Name} {e.Message} {e.StackTrace?.Split('\n').FirstOrDefault(l => l.Contains("Northwind"))?.Trim()}"; }
                Check(failure == "", $"Map {map}, {ai} AI: {ticks} updates run without an exception ({failure})");
                // The maps 10 (pits, living firs, a dragon) and 21 (the troop of a player) have no settlement in their scenario; on the others a run where nobody lives would prove nothing. The immortal leader of SOAK_RAID may put everybody down (the map 9, 23.12): there half of the run is enough.
                Check(battle.Actors.Any(a => a.Alive) && (map is 10 or 21 || lived >= (raid ? ticks / 2 : ticks - 40)), $"Map {map}, {ai} AI: somebody of the AI lives on it to the end (last seen at {lived} of {ticks})");
                Check(battle.Outcome == "" || battle.Hero != SkirmishActor.Nobody && !battle.Hero.Alive, $"Map {map}, {ai} AI: the battle goes on ({battle.Outcome})");   // an ended battle stands still and would prove nothing
                if (talk && battle.Outcome != "") GD.Print($"SOAK {map} ENDED {battle.Outcome}");
                Check(ai != "original" || battle.GuidedAiSearches == 0, $"Map {map}, {ai} AI: the port leads no unit of the AI along a path of its own ({battle.GuidedAiSearches} searches)");
                foreach (var (kind, found) in watch.Findings)
                {
                    if (talk) foreach (string line in found.Take(12)) GD.Print($"SOAK {map} FOUND {kind}: {line}");
                    Check(found.Count == 0, $"Map {map}, {ai} AI: {kind}: {found.Count} ({string.Join(" | ", found.Take(3))})");
                }
                string twin = ImageTwin(battle); Check(twin == "", $"Map {map}, {ai} AI: the image of the world at the end goes on as the world ({twin})"); if (talk) GD.Print($"SOAK {map} IMAGE {(twin == "" ? "the same" : $"FOUND {twin}")}");
                if (talk) foreach (var (kind, found) in watch.Notes) foreach (string line in found.Take(12)) GD.Print($"SOAK {map} NOTE {kind}: {line}");
            }
        }
        finally { MapAssets.Current = previous; }
    }

    /// <summary>SOAK_RAID=1: the player at war. His whole troop attacks the nearest living building of another settlement, again every 200 updates (Skirmish.Attack declares the war); the test mode of the game keeps the leader alive.</summary>
    private static void Raid(Skirmish battle)
    {
        var men = battle.Actors.Where(a => a.Alive && !a.Structure && !a.Worker && a.Record[3] == battle.Rules.PlayerSlot).ToArray(); if (men.Length == 0) return;
        var goal = battle.Actors.Where(a => a.Alive && a.Structure && a.Record[3] != battle.Rules.PlayerSlot && battle.AiSlots.Contains(a.Record[3])).OrderBy(a => a.Cell.DistanceSquaredTo(men[0].Cell)).FirstOrDefault();
        if (goal != null) battle.Attack(men.Select(a => a.Id), goal.Id);
    }
    /// <summary>SOAK_DUMP=UPDATE:COUNT with SOAK_DUMP_FILE: the state after the update and the records of the units after each of the next COUNT updates, for tools/compare_soak_with_original.py (the same state run by the original).</summary>
    private sealed class SoakDump(string when, string file)
    {
        private readonly int _at = int.Parse(when.Split(':')[0]), _count = int.Parse(when.Split(':')[1]); private object? _state; private readonly List<object> _frames = [];
        /// <summary>The turns of the pass since the last frame: the object, [19EB], [19EC] before its turn.</summary>
        private readonly List<uint[]> _turns = [];
        private HashSet<uint> _known = [];   // the objects of the dump; the others are made on the way and need their place
        /// <summary>An object without an actor goes by its place in the pool: that is the reference the traps write on the planes.</summary>
        private static uint LooseId(int place) => (uint)place;
        public void After(Skirmish battle, int tick)
        {
            if (System.Environment.GetEnvironmentVariable("SOAK_HIT") is { } hit && hit.Split(':') is ["work", ..] work)
            {
                if (tick == _at - WorkLead) BuildWork(battle);
                if (work.Length > 1 && tick == _at - int.Parse(work[1])) LayWork(battle);
            }
            if (System.Environment.GetEnvironmentVariable("SOAK_HIT") is { } dig && dig.Split(':') is ["dig", var lead, ..] && (tick == _at - int.Parse(lead) || tick == _at && lead != "0")) LayPit(battle, tick < _at || lead == "0", dig.EndsWith(":one"));
            if (tick < _at || tick > _at + _count) return;
            if (tick == _at)
            {
                var ids = new Dictionary<byte[], uint>(ReferenceEqualityComparer.Instance);
                battle.VisitedRecord = record =>
                {
                    if (!ids.TryGetValue(record, out uint id)) id = ids[record] = battle.Actors.FirstOrDefault(a => ReferenceEquals(a.Record, record))?.Id ?? LooseId(battle.LooseObjects.First(l => ReferenceEquals(l.Record, record)).Place);
                    _turns.Add([id, battle.RandomIndex, battle.SecondaryIndex]);
                };
                battle.PoolStepping = () => _steps.Add([battle.RandomIndex, battle.SecondaryIndex, (int)battle.Wind.X, (int)battle.Wind.Y, battle.Wind.Direction]);
            }
            if (tick > _at) 
            {
                var records = battle.Actors.Where(a => (a.Alive && !a.Removed || a.Scenery || a.Dying || a.Collapsing || battle.StruckDown(a) || Skirmish.IsWorkerPit(a)) && a.Record.Length >= 0x1a).Select(a => (a.Id, a.Record)).Concat(battle.LooseObjects.Select(l => (LooseId(l.Place), l.Record)));
                _frames.Add(new { counter = battle.GlobalTick, places = battle.Actors.Where(a => Skirmish.IsWorkerPit(a) || a.PoolRecord >= 0 && !_known.Contains(a.Id)).ToDictionary(p => p.Id.ToString(), p => p.PoolRecord), peoples = Enumerable.Range(0, battle.Diplomacy.Count).Select(k => new { hostile = battle.Diplomacy.Hostile[k], contacts = Enumerable.Range(0, 16).Select(q => (int)battle.Diplomacy.Relations[k, q]).ToArray(), stores = Convert.ToHexString(battle.ParticipantView((byte)k), 0x18, 16) }).ToArray(), pits = battle.Actors.Where(Skirmish.IsWorkerPit).ToDictionary(p => p.Id.ToString(), p => Enumerable.Range(0, battle.Occupancy.Cells.Length).Where(k => battle.Occupancy.Cells[k] == p.Id).ToArray()), stores = System.Convert.ToHexString(battle.ParticipantView((byte)battle.Rules.PlayerSlot).AsSpan(0x18, 16)), turns = _turns.ToArray(), steps = _steps.ToArray(), effects = PoolOf(battle), records = records.ToDictionary(r => r.Item1.ToString(), r => Convert.ToHexString(r.Item2, 0, Math.Min(0x36, r.Item2.Length))) }); _turns.Clear(); _steps.Clear();
            }
            else
            {
                string how = System.Environment.GetEnvironmentVariable("SOAK_HIT") ?? ""; if (how == "loot") LayLoot(battle); else if (how is "chest" or "chest-war" or "chest-order") LayChest(battle, how); else if (how == "work") LayWork(battle); else if (!how.StartsWith("dig")) HitMages(battle, how); battle.SyncObjectPool();
                _state = battle.Actors.Where(a => a.Record.Length >= 0x1a).Select(a => new { id = a.Id, pool = a.PoolRecord, alive = (a.Alive || a.Scenery) && !a.Removed, structure = a.Structure, record = Convert.ToHexString(a.Record) })
                    .Concat(battle.LooseObjects.Select(l => new { id = LooseId(l.Place), pool = l.Place, alive = true, structure = false, record = Convert.ToHexString(l.Record) })).ToArray();
                _known = [.. battle.Actors.Select(a => a.Id)]; _planes = battle.Occupancy.Cells.ToArray(); _cells = [.. battle.Map.Cells]; _routes = Convert.ToHexString(battle.RoutePool.Bytes); _blocks = [.. Enumerable.Range(0, SkirmishObjectPool.Owners).Select(k => Convert.ToHexString(battle.AiBlock(k)))]; _participants = [.. Enumerable.Range(0, SkirmishObjectPool.Owners).Select(k => Convert.ToHexString(battle.ParticipantView((byte)k)))]; _hostile = [.. battle.Diplomacy.Hostile]; _trees = [.. Enumerable.Range(0, SkirmishObjectPool.Owners).Select(k => Convert.ToHexString(battle.TreeOf(k)))];
                _effects = PoolOf(battle);   // the pool of 96CD: what flies and burns at the moment of the dump
            }
            if (tick == _at + _count) System.IO.File.WriteAllText(file, JsonSerializer.Serialize(new { player = battle.Rules.PlayerSlot, width = battle.Map.Width, height = battle.Map.Height, armies = Enumerable.Range(0, 6).Select(k => battle.ArmyFileName((byte)k)).Where(f => f.EndsWith(".DAT")).ToArray(), cells = _cells, properties = battle.Map.SegmentPropertiesHex, planes = _planes, hostile = _hostile, routes = _routes, blocks = _blocks, participants = _participants, trees = _trees, effects = _effects, units = _state, frames = _frames }));
        }
        private const int WorkLead = 1500;
        private SkirmishActor? _mine;
        /// <summary>SOAK_HIT=work, some time before the dump: a sawmill and a mine of the player, so that they stand ready in it.</summary>
        private void BuildWork(Skirmish battle)
        {
            battle.FlowAdapters = false; battle.PlainPaths = true;   // the scene is about the orders of the original alone
            battle.GrantPeople(10); foreach (var stock in new[] { "Metal", "Wood", "Gold" }) typeof(Skirmish).GetProperty(stock)!.SetValue(battle, 20000u);
            if (battle.PlayerCastle.Source.TemplateName != "Замок" || battle.PlayerCastle.Parameters.Length == 0) return;
            var home = battle.PlayerCastle.Cell;
            Vector2I[] Sites(Func<Vector2I, ConstructionPlacement> probe) => Enumerable.Range(0, 61 * 61).Select(k => home + new Vector2I(k % 61 - 30, k / 61 - 30)).Where(c => battle.Inside(c) && probe(c).Status == ConstructionPlacementStatus.Clear).OrderBy(c => c.DistanceSquaredTo(home)).ToArray();
            var mill = Sites(battle.ProbeMill).Where(c => c.DistanceSquaredTo(home) > 36).Select(battle.BuildMill).FirstOrDefault(m => m != null);
            _mine = Sites(battle.ProbeMine).OrderByDescending(c => battle.MineDepositAt(c).Count > 0).Select(battle.BuildMine).FirstOrDefault(m => m != null);
            GD.Print($"SOAK WORK castle {home} sawmill {mill?.Id:X} at {mill?.Cell} mine {_mine?.Id:X} at {_mine?.Cell}");
        }
        /// <summary>SOAK_HIT=work at the dump, work:N so many updates before it (the felling, the mine and the loads under way): workers of the player with every order one worker can get (4D50, 50F4 at a tree and at a bare cell, 53D3, «Отнести бревно», «Стоять»).</summary>
        private void LayWork(Skirmish battle)
        {
            if (battle.PlayerCastle.Source.TemplateName != "Замок" || battle.PlayerCastle.Parameters.Length == 0) { GD.Print("SOAK WORK no castle of the player on this map"); return; }
            var home = battle.PlayerCastle.Cell; var trees = Enumerable.Range(0, battle.Map.Width * battle.Map.Height).Select(k => new Vector2I(k % battle.Map.Width, k / battle.Map.Width)).Where(battle.Harvestable).OrderBy(c => c.DistanceSquaredTo(home)).ToArray();
            SkirmishActor Put(string name, int template, Vector2I near)
            {
                var probe = battle.Hero; var at = Enumerable.Range(0, 441).Select(k => near + new Vector2I(k % 21 - 10, k / 21 - 10)).Where(c => battle.Inside(c) && battle.CanStand(probe, c)).OrderBy(c => c.DistanceSquaredTo(near)).First();
                var unit = battle.SpawnForTest(template, at, 0); GD.Print($"SOAK WORK {name} {unit.Id:X} template {template} at {at}"); return unit;
            }
            var beside = Put("tree beside", 10, trees[0]); battle.GatherTimber([beside.Id], trees[0]);
            var far = Put("tree far", 10, home + new Vector2I(4, 4)); battle.GatherTimber([far.Id], trees[Math.Min(40, trees.Length - 1)]);
            var bare = Put("bare cell", 10, trees[^1]); battle.GatherTimber([bare.Id], bare.Cell);
            var move = Put("move", 10, home + new Vector2I(5, 0)); battle.Move([move.Id], move.Cell + new Vector2I(3, 3));
            var load = Put("timber", 11, home + new Vector2I(0, 5)); load.Record[0x31] = 3; battle.CarryLoad([load.Id]);
            var stop = Put("stop", 10, home + new Vector2I(-5, 5)); battle.GatherTimber([stop.Id], trees[0]); battle.Stop([stop.Id]);
            var fight = Put("attack", 10, home + new Vector2I(8, 8)); var foe = battle.Actors.Where(a => a.Alive && battle.Attackable(a) && !battle.InForest(a)).OrderBy(a => (a.Cell - fight.Cell).LengthSquared()).First();
            if (!battle.Attack([fight.Id], foe.Id)) battle.Attack([fight.Id], foe.Id); GD.Print($"SOAK WORK foe {foe.Id:X} {foe.Source.TemplateName} at {foe.Cell}");
            if (_mine != null) { var dig = Put("mine", 10, _mine.Cell + new Vector2I(-3, 2)); battle.WorkMine([dig.Id], _mine.Id); }
            foreach (var w in battle.Actors.Where(a => a.Team == 0 && a.Worker)) GD.Print($"SOAK WORK order {w.Id:X} +14 {w.Record[0x14]:X2} +1C {BitConverter.ToUInt32(w.Record, 0x1c):X} +22 {w.Record[0x22]},{w.Record[0x23]} +32 {w.Record[0x32]},{w.Record[0x33]}");
        }
        private Vector2I _pit; private SkirmishActor? _blocker;
        /// <summary>SOAK_HIT=dig:N, N updates before the dump («Вырыть яму», docs/worker-orders.md): two workers with places that overlap (the second meets the pit of the first: AC63) and one with a soldier in the last row of his 4 × 4 cells, whom DE0C does not see.
        /// At the dump with N above 0: two knights of an enemy (dig:N:one: a single militiaman, too light for it) on a pit that is ready, another ready one near the end of its decay.</summary>
        private void LayPit(Skirmish battle, bool order, bool one)
        {
            battle.FlowAdapters = false; battle.PlainPaths = true;
            if (battle.PlayerCastle.Source.TemplateName != "Замок" || battle.PlayerCastle.Parameters.Length == 0) { GD.Print("SOAK PIT no castle of the player on this map"); return; }
            bool Open(Vector2I c) => battle.Inside(c) && battle.CanStand(battle.Hero, c);
            if (order)
            {
                foreach (var stock in new[] { "Metal", "Wood", "Gold" }) typeof(Skirmish).GetProperty(stock)!.SetValue(battle, 2000u);
                var home = battle.PlayerCastle.Cell; var probe = battle.SpawnForTest(10, Enumerable.Range(0, 441).Select(k => home + new Vector2I(k % 21 - 10, k / 21 - 10)).First(Open), 0);
                var sites = Enumerable.Range(0, 81 * 81).Select(k => home + new Vector2I(k % 81 - 40, k / 81 - 40)).OrderBy(c => c.DistanceSquaredTo(home)).Where(c => c.X > 5 && c.Y > 5 && battle.PitGround((uint)c.X << 5, (uint)c.Y << 5) && Enumerable.Range(0, 63).All(k => Open(c + new Vector2I(k % 9 - 4, k / 9 - 3)))).ToArray();
                if (sites.Length == 0) { GD.Print("SOAK PIT no place"); return; }
                _pit = sites[0]; var other = sites.FirstOrDefault(c => (c - _pit).LengthSquared() > 100, new Vector2I(-1, -1));
                void Dig(SkirmishActor worker, Vector2I at) { worker.Record[0x32] = (byte)at.X; worker.Record[0x33] = (byte)at.Y; worker.Record[0x14] = (byte)(worker.Record[0x14] & 7 | 0x68); GD.Print($"SOAK PIT worker {worker.Id:X} {worker.Cell} digs at {at}"); }
                Dig(battle.SpawnForTest(10, _pit + new Vector2I(4, 0), 0), _pit); Dig(battle.SpawnForTest(10, _pit + new Vector2I(-4, 3), 0), _pit + new Vector2I(-1, 0));
                if (other.X >= 0) { _blocker = battle.SpawnForTest(1, other + new Vector2I(1, 1), 0); Dig(battle.SpawnForTest(10, other + new Vector2I(-3, 0), 0), other); }
                return;
            }
            if (_pit == default) return;
            byte player = (byte)battle.Rules.PlayerSlot, enemy = (byte)battle.Rules.EnemySlot; battle.Diplomacy.Hostile[enemy] |= 1u << player; battle.Diplomacy.Hostile[player] |= 1u << enemy;
            foreach (var pit in battle.Actors.Where(Skirmish.IsWorkerPit)) GD.Print($"SOAK PIT {pit.Id:X} at {pit.Cell} {System.Convert.ToHexString(pit.Record)}");
            var pits = battle.Actors.Where(Skirmish.IsWorkerPit).ToArray();
            if (pits.FirstOrDefault(p => p.Record[0x15] == 1) is { } trap)   // two of them: the worker who has dug it still stands on it, and it opens only under more enemies than others (DBAE)
                foreach (var at in new Vector2I[] { new(0, 0), new(-1, 0), new(0, -1), new(-1, -1) }.Select(d => trap.Cell + d).Where(Open).Take(one ? 1 : 2).ToArray()) { var foe = battle.SpawnForTest(one ? 0 : 18, at, battle.TeamOfSlot(enemy)); GD.Print($"SOAK PIT enemy {foe.Id:X} on the pit {foe.Cell} owner {foe.Record[3]}"); }
            if (pits.Length > 1 && pits[^1] is var old && old.Record[0x15] == 1) { old.Record[0x15] = 3; old.Record[0x19] = old.Record[0x1a] = 2; old.Record[0x20] = 0xff; old.Record[0x22] = 60; GD.Print($"SOAK PIT {old.Id:X} falls in"); }   // the last of its decay
        }
        /// <summary>SOAK_HIT=loot before the dump: an archer of the player beside an item on the ground, one beside the manuscript he may take, one beside each of two whole jugs and one beside a jug that stands open.</summary>
        private static void LayLoot(Skirmish battle)
        {
            byte player = (byte)battle.Rules.PlayerSlot; var spot = battle.Hero.Cell + new Vector2I(3, 0); battle.Inventory[0] = 0x0a; battle.DropItems(player, (byte)spot.X, (byte)spot.Y);
            var item = battle.GroundItems.Last(); var archer = battle.SpawnForTest(1, item.Cell + new Vector2I(1, 0), 0); GD.Print($"SOAK LOOT item {item.Id:X} at {item.Cell} archer {archer.Id:X} at {archer.Cell} strength {battle.AiStrength(player)}");
            if (battle.SceneryObjects.FirstOrDefault(Skirmish.IsManuscript) is { } page)
            {
                page.Record[0x28] |= (byte)(1 << player); archer = battle.SpawnForTest(1, page.Cell + new Vector2I(0, 1), 0); GD.Print($"SOAK LOOT manuscript {page.Id:X} at {page.Cell} archer {archer.Id:X} at {archer.Cell}");
            }
            foreach (var (jug, n) in battle.SceneryObjects.Where(a => Skirmish.IsContainer(a) && !Skirmish.IsPhantomJug(a) && a.Record[0x14] == 0 && a.Record[0x31] != 0).Take(3).ToArray().Select((a, n) => (a, n)))
            {
                if (n == 2) { jug.Record[0x19] = 70; jug.Record[0x14] = 1; }   // hit: it opens frame by frame
                archer = battle.SpawnForTest(1, jug.Cell + new Vector2I(0, 1), 0); GD.Print($"SOAK LOOT jug {jug.Id:X} type {jug.Source.TemplateIndex} item {jug.Record[0x31]:X} at {jug.Cell} archer {archer.Id:X} at {archer.Cell}");
            }
        }
        /// <summary>SOAK_HIT=chest before the dump: an archer and a swordsman of the player, each without an order, beside the whole chest of the hermit with the thing he asks for, at peace or (chest-war) at war with him; or (chest-order) one swordsman whom the player has ordered to strike it (the maps 1, 7, 9; docs/quest-chests.md).</summary>
        internal static void LayChest(Skirmish battle, string how)
        {
            var chest = battle.SceneryObjects.First(a => a.Source.TemplateFile == "ARMY__03.DAT" && a.Source.TemplateIndex is 9 or 10 or 11); byte player = (byte)battle.Rules.PlayerSlot;
            GD.Print($"SOAK CHEST {chest.Id:X} item {chest.Record[0x31]:X} at {chest.Cell}, strength {battle.AiStrength(player)}, war {battle.Diplomacy.AtWar(player, chest.Record[3])}");
            foreach (var (template, step) in new[] { (1, new Vector2I(0, 1)), (0, new Vector2I(1, 0)) })
            {
                if (how == "chest-order" && template == 1) continue;   // one swordsman with the order of the two clicks (4F02)
                var man = battle.SpawnForTest(template, chest.Cell + step, 0); GD.Print($"SOAK CHEST {man.Template.Name} {man.Id:X} at {man.Cell}");
                if (how == "chest-order") { chest.Record[0x20] = 0xff; battle.Attack([man.Id], chest.Id); GD.Print($"SOAK CHEST the second click: {battle.Attack([man.Id], chest.Id)}, war {battle.Diplomacy.AtWar(player, chest.Record[3])}"); }
            }
            if (how == "chest-war") battle.SendMessage(5, chest.Record[3], player);
        }
        /// <summary>SOAK_HIT before the dump: 1 wounds the mages (881B for Miron, Kevin and Efil, 878D for the others), kill takes their health, war sets three archers of the player beside each one and both at war.</summary>
        private static void HitMages(Skirmish battle, string how)
        {
            if (how == "") return;
            foreach (var mage in battle.Actors.Where(Skirmish.IsMageUnit).ToArray())
            {
                byte[] r = mage.Record; int player = battle.Rules.PlayerSlot;
                if (how == "kill") r[0x19] = 0;
                else if (how != "war") { if (mage.Source.TemplateIndex is 16 or 18 or 20) r[0x17] |= 1; else if (!Skirmish.IsPhantom(mage)) r[0x19] = 0x1c; }
                else if (mage.Scenery)
                {
                    r[0x31] = 5; battle.Diplomacy.Hostile[r[3]] |= 1u << player; battle.Diplomacy.Hostile[player] |= 1u << r[3];
                    for (int k = 0; k < 3; k++) battle.SpawnForTest(1, mage.Cell + new Vector2I(3, k - 1), 0);
                }
            }
        }
        private static Dictionary<string, string> PoolOf(Skirmish battle) => Enumerable.Range(0, EffectRecords.Slots).Where(k => battle.Stones[k] != null).ToDictionary(k => k.ToString(), k => Convert.ToHexString(battle.Stones[k]!));
        private readonly List<int[]> _steps = [];
        private uint[] _planes = [], _cells = [], _hostile = []; private Dictionary<string, string> _effects = []; private string _routes = ""; private string[] _blocks = [], _participants = [], _trees = [];
    }
    private sealed class SoakWatch(Skirmish battle)
    {
        public const string Ghosts = "cells held by a removed or unknown unit", Claims = "cells held by a living unit that is neither there nor on its way there", Bodies = "dead units nobody has buried", Lost = "living units not on the plane (neither inside a building, +17 bit 80h, nor of the kind 40000h of 81E3)", Routes = "blocks of the route pool nobody walks by",
            Stores = "stores below zero", Stuck = "units that walk without moving for 10 minutes";
        public readonly Dictionary<string, List<string>> Findings = new() { [Ghosts] = [], [Claims] = [], [Bodies] = [], [Lost] = [], [Routes] = [], [Stores] = [], [Stuck] = [] };
        /// <summary>What is printed but is not an error: the original does the same, or it ends by itself.</summary>
        public const string Jams = "units that walk without moving for 100 seconds", Inside = "soldiers inside a building for more than 2 minutes";
        public readonly Dictionary<string, List<string>> Notes = new() { [Jams] = [], [Inside] = [] };
        private readonly Dictionary<uint, int> _inside = [];
        private void Remark(string kind, uint id, int tick, string what) { if (_told.Add(kind + id)) Notes[kind].Add($"update {tick}: {what}"); }
        private readonly Dictionary<string, HashSet<string>> _pending = []; private readonly HashSet<string> _told = [];
        private readonly Dictionary<uint, (uint X, uint Y, int Since)> _still = []; private readonly Stopwatch _clock = new(); private double _worst; private int _spent;
        public void Step(int tick, Action advance)
        {
            long before = Stopwatch.GetTimestamp(); _clock.Start(); advance(); _clock.Stop(); _worst = Math.Max(_worst, Stopwatch.GetElapsedTime(before).TotalMilliseconds); _spent++;
            if (tick % 40 == 39) Look(tick);
        }
        /// <summary>What CB21 leaves of a soldier who died inside a building and was unlinked there (98DB at +19 = FAh): his reference stays on the cell of the entry, as in the original.</summary>
        private static bool LetOutDead(SkirmishActor a) => (a.Record[0x17] & 0xa0) == 0x20 && a.Record[0x14] == 0 && a.Record[0x15] == 0 && a.Record[0x19] == 0xfa;
        /// <summary>The cells of the unit on the map: its footprint, and from the start of a step (43B7 at 8114) to the middle of it (9B0D) the footprints of both ends of the step.</summary>
        private static bool Holds(SkirmishActor a, int plane, Vector2I cell)
        {
            var r = a.Record; if ((r[0x0d] & 3) != plane) return false;
            bool At(Vector2I c) { int left = c.X - a.Parameters[3] / 2, top = c.Y - a.Parameters[4] / 2; return cell.X >= left && cell.X < left + a.Parameters[3] && cell.Y >= top && cell.Y < top + a.Parameters[4]; }
            if (At(a.Cell)) return true;
            if ((r[0x2d] & 15) != 2 || (r[0x24] & 7) is not (3 or 4) || r[0x2c] < 0x10) return false;
            var d = new Vector2I[] { new(0, -1), new(1, -1), new(1, 0), new(1, 1), new(0, 1), new(-1, 1), new(-1, 0), new(-1, -1) }[r[0x25] >> 3 & 7];
            Vector2I Point(int along) => new((int)a.Position.X + d.X * along >> 5, (int)a.Position.Y + d.Y * along >> 5);
            return At(Point(r[0x2c])) || At(Point(r[0x2c] - 32));
        }
        /// <summary>A finding counts when two looks in a row (40 updates) see it: a unit may die or step in the middle of an update.</summary>
        private void Look(int tick)
        {
            var seen = new Dictionary<string, HashSet<string>>(); void Note(string kind, string what) { if (!seen.TryGetValue(kind, out var s)) seen[kind] = s = []; s.Add(what); }
            string Name(SkirmishActor a) => $"{a.Id:X} {a.Source.TemplateFile[..8]}:{a.Source.TemplateIndex} {a.Source.TemplateName} of {a.Record[3]}";
            var onPlane = new HashSet<uint>(); foreach (uint v in battle.Occupancy.Cells) if (v != 0) onPlane.Add(v);
            foreach (uint id in onPlane) if (battle.ActorOf(id) is { } a && a.Removed && !a.Structure && !LetOutDead(a)) Note(Ghosts, $"{Name(a)} {a.Cell}");
            for (int k = 0, area = battle.Occupancy.Width * battle.Occupancy.Height; k < battle.Occupancy.Cells.Length; k++)
                if (battle.Occupancy.Cells[k] is var id && id != 0 && battle.ActorOf(id) is { Alive: true, Removed: false, Structure: false } a && a.Record.Length >= 0x2e && !Holds(a, k / area, new Vector2I(k % area % battle.Occupancy.Width, k % area / battle.Occupancy.Width)))
                    Note(Claims, $"{Name(a)} {a.Cell} holds {k % area % battle.Occupancy.Width},{k % area / battle.Occupancy.Width} on {k / area} +0D {a.Record[0x0d]:X2} +24 {a.Record[0x24]:X2} +2C {a.Record[0x2c]:X2} +2D {a.Record[0x2d]:X2}");
            var held = new HashSet<int>();
            foreach (var a in battle.Actors)
            {
                if (a.Structure || a.Record.Length < 0x2e) continue;
                if (OriginalRoutePool.Cursor(a.Record) is var c && c / 2 < battle.RoutePool.Bytes.Length) held.Add((int)(c / 2) / OriginalRoutePool.BlockBytes);
                if (!a.Alive && !a.Removed && !a.Dying) Note(Bodies, $"{Name(a)} {a.Cell}");
                if (!a.Alive || a.Removed) { _still.Remove(a.Id); continue; }
                if (!onPlane.Contains(a.Id) && (a.Record[0x17] & 0x80) == 0 && (BinaryPrimitives.ReadUInt32LittleEndian(a.Parameters.AsSpan(0x40)) & 0x40000) == 0)
                    Note(Lost, $"{Name(a)} {a.Cell} +0D {a.Record[0x0d]:X2}");
                if ((a.Record[0x17] & 0x80) == 0 || (BinaryPrimitives.ReadUInt32LittleEndian(a.Parameters.AsSpan(0x40)) & 0x40000) != 0) _inside.Remove(a.Id); else if (!_inside.TryGetValue(a.Id, out int entered)) _inside[a.Id] = tick; else if (tick - entered > 2184) Remark(Inside, a.Id, tick, $"{Name(a)} {a.Cell}");
                uint x = BinaryPrimitives.ReadUInt32LittleEndian(a.Record.AsSpan(4)), y = BinaryPrimitives.ReadUInt32LittleEndian(a.Record.AsSpan(8));
                if ((a.Record[0x2d] & 15) != 2 || !_still.TryGetValue(a.Id, out var s) || s.X != x || s.Y != y) _still[a.Id] = (x, y, tick);
                else if (tick - s.Since > 1820 && tick - s.Since <= 10920) Remark(Jams, a.Id, tick, $"{Name(a)} {a.Cell} +14 {a.Record[0x14]:X2} +22 {a.Record[0x22]},{a.Record[0x23]}");
                else if (tick - s.Since > 10920) Note(Stuck, $"{Name(a)} {a.Cell} +14 {a.Record[0x14]:X2} +15 {a.Record[0x15]:X2} +22 {a.Record[0x22]},{a.Record[0x23]} +24 {a.Record[0x24]:X2} +25 {a.Record[0x25]:X2}");
            }
            for (int k = 0; k < battle.RoutePool.Bytes.Length / OriginalRoutePool.BlockBytes; k++) if (battle.RoutePool.Bytes[k * OriginalRoutePool.BlockBytes] != 255 && !held.Contains(k)) Note(Routes, $"block {k}");
            void Quad(string who, ResourceQuad q) { if ((int)q.First < 0 || (int)q.Second < 0 || (int)q.Third < 0 || (int)q.Fourth < 0) Note(Stores, $"{who} {q}"); }
            Quad("player", battle.Resources); foreach (int slot in battle.AiSlots) if (battle.AiBlock(slot).Length > 0) Quad($"participant {slot}", battle.AiResources(slot));
            foreach (var (kind, now) in seen) { foreach (string what in now) if (_pending.TryGetValue(kind, out var last) && last.Contains(what) && _told.Add(kind + what)) Findings[kind].Add($"update {tick}: {what}"); }
            _pending.Clear(); foreach (var (kind, now) in seen) _pending[kind] = now;
        }
        public string Line(int tick)
        {
            var s = new StringBuilder($"{(tick + 1) / 18.2 / 60:0.0} min, {_clock.Elapsed.TotalMilliseconds / Math.Max(1, _spent):0.0} ms (worst {_worst:0}):"); _clock.Reset(); _worst = 0; _spent = 0;
            foreach (int slot in battle.AiSlots.Append(battle.Rules.PlayerSlot).Distinct().Order())
            {
                var men = battle.Actors.Where(a => a.Alive && !a.Structure && a.Record[3] == slot).ToList(); int houses = battle.Actors.Count(a => a.Alive && a.Structure && a.Record[3] == slot);
                if (men.Count == 0 && houses == 0) continue;
                var q = slot == battle.Rules.PlayerSlot ? battle.Resources : battle.AiResources(slot);
                s.Append($" [{slot}] men {men.Count(a => !a.Worker)}+{men.Count(a => a.Worker)}w moving {men.Count(a => (a.Record[0x2d] & 15) == 2)} houses {houses} stores {q.First}/{q.Second}/{q.Third}/{q.Fourth} war {battle.Diplomacy.Hostile[slot]:X};");
            }
            return s.ToString();
        }
    }
}
