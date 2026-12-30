using Godot;
using Northwind;
using Northwind.Remake;
using System.Buffers.Binary;
using System.Globalization;
using System.Reflection;
using System.Text.Json;

public partial class TestRunner
{
    private void RemakeHostileWorldChecks()
    {
        static int Opt(string name, int fallback) => int.Parse(System.Environment.GetEnvironmentVariable(name) ?? fallback.ToString(), CultureInfo.InvariantCulture);
        int map = Opt("C160_MAP", 1), seed = Opt("C160_SEED", 1), profile = Opt("C160_PROFILE", 0);
        int seconds = Opt("C160_SECONDS", 5400), meet = Opt("C160_MEET", 120), only = Opt("C160_HOSTILE", -1);
        if (map is < 1 or > 10 || seed < 1 || profile is < 0 or > 2 || seconds is < 1 or > 5400 || meet < -1 || meet > seconds || only is < -1 or > 1) throw new ArgumentOutOfRangeException();
        int previous = MapAssets.Current;
        try
        {
            MapAssets.Current = map;
            foreach (bool hostile in new[] { false, true })
            {
                if (only >= 0 && hostile != (only == 1)) continue;
                using var world = new HostileCampaignWorld(map, hostile);
                var b = world.Battle; var rules = b.Rules; int owner = rules.PlayerSlot;
                ApplyRemakeWorldPolicyForHostility(b, hostile);
                b.SeedForTest(unchecked((byte)(seed * 17)), unchecked((byte)(seed * 43)));
                Check(b.Hostile == hostile && b.LongPeace && b.TopAi, "C160 policy control");
                Check(b.Map.MapNumber != 1 || b.Survival || b.Legends, "C160 current campaign encounter policy");
                Check(b.HasPlayer && b.Hero.Standing, "C160 real player or campaign arrival");
                if (world.Route.Count == 1) Check(b.PlayerCastle.Standing, "C160 real starting settlement");
                var slots = b.AiSlots.Where(s => s != owner && s >= 0 && s < b.ParticipantCount).Distinct().ToArray();
                var trace = new HostileTrace(b, slots, (kind, data) => GD.Print("C160 " + JsonSerializer.Serialize(new {
                    kind, map, seed, profile, hostile, meet, seconds, tick = b.UpdatesRun, time = b.Elapsed, data
                })));
                var diplomacy = (OriginalDiplomacyRules)typeof(Skirmish).GetField("_diplomacyRules", BindingFlags.Instance | BindingFlags.NonPublic)!.GetValue(b)!;
                var actualFilter = diplomacy.Refuses;
                diplomacy.Refuses = (me, other) => {
                    trace.Plans(me, "war-filter");
                    bool held = actualFilter?.Invoke(me, other) ?? false;
                    int enemy = me == owner ? other : me;
                    if ((me == owner || other == owner) && slots.Contains(enemy)) trace.Emit("attempt", new { sender = me, other, held, at_war = b.Diplomacy.AtWar(me, other),
                        since = b.PeaceSinceForTest(enemy) });
                    return held;
                };
                trace.Emit("start", new { rate = rules.TicksPerSecond, map_level = rules.AiLevel, top_ai = b.TopAi, long_peace = b.LongPeace, peace = b.PeaceTime, slots,
                    horde_forge = b.HordeForge, legends = b.Legends,
                    legend_sites = b.LocalLegends.Select(s => new { key = s.Key, born = s.Actor != null, alive = s.Actor?.Alive, health = s.Actor?.Health,
                        cell = s.Actor is { } a ? new[] { a.Cell.X, a.Cell.Y } : null }).ToArray(),
                    owner, route = world.Route, arrival_clock = b.ArrivalClock, arrival_steps = world.Route.Count > 1 ? 5 : 0,
                    campaign_world_time = b.Clock.Time, castle_present = b.PlayerCastle.Alive,
                    detached_partition = "wave: Hunting==0; hunt: Hunting!=0",
                    plan_scope = "player-directed plans1..3 and military5/7; changes and removals",
                    observation = "post-update and diplomacy-filter boundaries; transient creation+cancel inside one native turn can be missed" });
                trace.Observe(true);
                double began = b.Elapsed;
                int total = (int)Math.Ceiling(seconds * rules.TicksPerSecond), n = 0, actions = 0;
                var exploredGoals = new HashSet<Vector2I>();
                bool introduced = false;
                for (; n < total && b.Outcome == ""; n++)
                {
                    if (meet >= 0 && !introduced && b.Elapsed - began >= meet)
                    {
                        foreach (int slot in slots) b.SendMessage(3, (byte)slot, (byte)owner);
                        introduced = true; trace.Emit("scripted-contact", new { slots });
                    }
                    if (profile != 0 && n % 50 == 0)
                    {
                        if (!b.PlayerCastle.Alive) actions += HostileFoundingOrder(b, trace, exploredGoals);
                        actions += OpponentOrders(b, true, n + seed * 50, profile == 2);
                    }
                    long before = b.UpdatesRun; b.Advance(1 / rules.TicksPerSecond);
                    Check(b.UpdatesRun > before || b.Outcome != "", "C160 world clock");
                    trace.Observe(n == 0 || (n + 1) % 1092 == 0);
                }
                trace.Observe(true);
                trace.Emit("end", new { total, ticks = n, actions, outcome = b.Outcome });
                Check(n == total || b.Outcome != "", "C160 incomplete world");
            }
        }
        finally { MapAssets.Current = previous; }
    }

    private static int HostileFoundingOrder(Skirmish b, HostileTrace trace, HashSet<Vector2I> exploredGoals)
    {
        var hero = b.Hero;
        // Keep an accepted request or a walk in progress. Reissuing every 50 updates can cancel the build.
        if (!hero.Standing || hero.Goal != null || (hero.Record[0x14] & 0xf8) != 0) return 0;
        for (int r = 1; r <= 12; r++)
        for (int x = -r; x <= r; x++)
        for (int y = -r; y <= r; y++)
        {
            if (Math.Max(Math.Abs(x), Math.Abs(y)) != r) continue;
            var cell = hero.Cell + new Vector2I(x, y);
            if (b.ProbeLeaderBuild(hero, cell).Status != ConstructionPlacementStatus.Clear) continue;
            bool accepted = b.OrderLeaderBuild(hero, cell);
            trace.Emit("founding-order", new { cell = new[] { cell.X, cell.Y }, accepted });
            return accepted ? 1 : 0;
        }
        // No legal plot was discovered near the arrival point. Explore through ordinary Move
        // commands instead of revealing fog or planting a castle by changing the world.
        exploredGoals.Add(hero.Cell);
        bool Known(Vector2I p) => (b.FogMap[p.Y * b.Map.Width + p.X] & (1 << b.Rules.PlayerSlot)) == 0;
        bool Inside(Vector2I p) => p.X > 0 && p.Y > 0 && p.X < b.Map.Width - 1 && p.Y < b.Map.Height - 1;
        Vector2I[] directions = [Vector2I.Left, Vector2I.Up, Vector2I.Right, Vector2I.Down];
        var previous = new Dictionary<Vector2I, Vector2I> { [hero.Cell] = hero.Cell };
        var queue = new Queue<Vector2I>(); queue.Enqueue(hero.Cell);
        Vector2I? goal = null; int best = -1;
        while (queue.TryDequeue(out var cell))
        {
            if (cell != hero.Cell && !exploredGoals.Contains(cell))
            {
                int frontier = directions.Count(d => Inside(cell + d) && !Known(cell + d));
                int score = frontier * 10000 + Math.Abs(cell.X - hero.Cell.X) + Math.Abs(cell.Y - hero.Cell.Y);
                if (score > best) { best = score; goal = cell; }
            }
            foreach (var d in directions)
            {
                var next = cell + d;
                if (!Inside(next) || previous.ContainsKey(next) || !Known(next) || !b.CanStand(hero, next)) continue;
                previous[next] = cell; queue.Enqueue(next);
            }
        }
        if (goal is not { } destination) { trace.Emit("founding-blocked", new { reason = "no-known-reachable-site-or-frontier" }); return 0; }
        var path = new List<Vector2I> { destination };
        while (path[^1] != hero.Cell) path.Add(previous[path[^1]]);
        path.Reverse(); var stage = path[Math.Min(8, path.Count - 1)];
        int moved = b.Move([hero.Id], stage);
        if (moved > 0) exploredGoals.Add(stage);
        trace.Emit("founding-explore", new { cell = new[] { stage.X, stage.Y }, moved });
        return moved;
    }

    private sealed class HostileTrace(Skirmish battle, int[] slots, Action<string, object> emit)
    {
        private readonly Dictionary<(int Slot, int Index), ulong> _plans = [];
        private readonly Dictionary<(int Slot, int Id), (ulong A, ulong B)> _squads = [];
        private readonly Dictionary<int, (byte Relation, double Since)> _relations = [];
        private readonly IAiSquadWorld _native = (IAiSquadWorld)typeof(Skirmish).GetField("_aiSquadWorld", BindingFlags.Instance | BindingFlags.NonPublic)!.GetValue(battle)!;
        private readonly Dictionary<int, (uint Goal, double Until, List<Vector2I> Path)> _paths =
            (Dictionary<int, (uint Goal, double Until, List<Vector2I> Path)>)typeof(Skirmish).GetField("_wavePath", BindingFlags.Instance | BindingFlags.NonPublic)!.GetValue(battle)!;
        private readonly Dictionary<int, int> _sizes = (Dictionary<int, int>)typeof(Skirmish).GetField("_waveSize", BindingFlags.Instance | BindingFlags.NonPublic)!.GetValue(battle)!;
        private readonly HashSet<uint> _detached = [];
        private readonly Dictionary<uint, uint> _hunters = [];
        private int _launches;
        private SkirmishActor? _castle;
        private int _castleHealth;
        private readonly HashSet<uint> _readyCastles = [];
        public void Emit(string kind, object data) => emit(kind, data);
        private static uint Read(ReadOnlySpan<byte> bytes, int at) => BinaryPrimitives.ReadUInt32LittleEndian(bytes[at..]);
        public void Plans(int slot, string where)
        {
            if (!slots.Contains(slot)) return;
            var ai = battle.AiBlock(slot);
            foreach (int list in new[] { OriginalAiPlans.Plans, OriginalAiPlans.Military })
            for (int k = 0; k < OriginalAiPlans.Count; k++)
            {
                int at = list + k * OriginalAiPlans.Size;
                byte mode = ai[at], phase = ai[at + 2], target = ai[at + 4]; uint parameter = Read(ai, at + 8);
                bool tracked = target == battle.Rules.PlayerSlot && (list == OriginalAiPlans.Plans ? mode is 1 or 2 or 3 : mode is 5 or 7);
                ulong key = !tracked ? 0 : mode | (ulong)phase << 8 | (ulong)target << 16 | (ulong)parameter << 24;
                var index = (slot, at);
                if (_plans.TryGetValue(index, out ulong old) && old == key || !_plans.ContainsKey(index) && key == 0) continue;
                _plans[index] = key;
                Emit("plan", new { slot, where, list, index = k, mode, phase, target, parameter, tracked, counter = Read(ai, at + 0x10) });
            }
        }
        public void Observe(bool sample)
        {
            if (sample)
            {
                var hero = battle.Hero;
                Emit("player", new { id = hero.Id, x = hero.Cell.X, y = hero.Cell.Y, health = hero.Health,
                    state = hero.Record.Length > 0x14 ? hero.Record[0x14] : 0, flags = hero.Record.Length > 0x0f ? hero.Record[0x0f] : 0,
                    goal = hero.Goal is { } g ? new[] { g.X, g.Y } : null, resources = battle.Resources });
            }
            if (_castle != null)
            {
                if (_castle.Health < _castleHealth) Emit("castle-damage", new { id = _castle.Id, before = _castleHealth, after = _castle.Health });
                _castleHealth = _castle.Health;
            }
            var currentCastle = battle.PlayerCastle;
            if (currentCastle.Alive && (_castle == null || !_castle.Alive && currentCastle.Id != _castle.Id))
            {
                uint? previous = _castle?.Id;
                _castle = currentCastle; _castleHealth = _castle.Health;
                Emit("castle", new { id = _castle.Id, previous, x = _castle.Cell.X, y = _castle.Cell.Y,
                    health = _castleHealth, construction = _castle.ConstructionRemaining });
            }
            if (_castle is { Alive: true, ConstructionRemaining: <= 0 } && _readyCastles.Add(_castle.Id))
                Emit("castle-ready", new { id = _castle.Id });
            if (sample && _castle != null)
            {
                Emit("castle-sample", new { id = _castle.Id, health = _castle.Health, alive = _castle.Alive,
                    standing = _castle.Standing, construction = _castle.ConstructionRemaining });
            }
            int owner = battle.Rules.PlayerSlot;
            Dictionary<byte[], SkirmishActor>? actorsByRecord = null;
            foreach (int slot in slots)
            {
                byte relation = battle.Diplomacy.Relations[slot, owner]; double since = battle.PeaceSinceForTest(slot);
                if (!_relations.TryGetValue(slot, out var old) || old != (relation, since))
                {
                    Emit("relation", new { slot, relation, since, deadline = since == 0 ? 0 : since + battle.PeaceTime });
                    _relations[slot] = (relation, since);
                }
                Plans(slot, "post-update");
                var ai = battle.AiBlock(slot);
                if (sample)
                {
                    // C160: passive gates only. Provoked/Defies would create or consume a demand.
                    var demand = battle.Demand(slot); uint ownStrength = Read(ai, 0x19f1), threshold = Read(ai, 0x3d);
                    uint targetStrength = Read(battle.AiBlock(owner), 0x19f1), turn = Read(ai, 1);
                    Emit("decision-state", new { slot, relation, since, peace_left = battle.PeaceLeft(slot),
                        hostile_rule = battle.Hostile, long_peace = battle.LongPeace, no_peeking = battle.NoPeeking,
                        knows_home = battle.KnowsHome(slot), treaties = battle.Treaties,
                        demand = demand is { } d ? new { gold = d.Gold, left = d.Left } : null,
                        own_strength = ownStrength, own_threshold = threshold, target_strength = targetStrength,
                        weak_strength = OriginalAiTurn.WeakStrength, own_sufficient = ownStrength >= threshold,
                        target_above_weak = targetStrength > OriginalAiTurn.WeakStrength,
                        native_flags = ai[0x1a27], native_turn = turn, native_relation_phase = (turn & 0x7f) == 0,
                        restrained = battle.Restrained((byte)slot, (byte)owner),
                        observation = "post-update sampled state, not the exact Decide branch" });
                }
                if (ai[OriginalAiSquads.List] > OriginalAiSquads.Capacity) throw new InvalidDataException("C160 invalid squad count");
                IReadOnlyList<(byte[] Record, byte[] Template)>? chain = null;
                for (int k = 0; k < ai[OriginalAiSquads.List]; k++)
                {
                    int at = OriginalAiSquads.Record(k); byte id = ai[at + 1], state = ai[at + 2], step = ai[at + 0x4a], pending = ai[at + 0x4b];
                    uint target = Read(ai, at + 0x0f), census = Read(ai, at + 0x22);
                    ulong akey = state | (ulong)step << 8 | (ulong)pending << 16 | (ulong)ai[at + 0x0d] << 24 | (ulong)ai[at + 0x0e] << 32
                        | (ulong)ai[at + 0x4d] << 40 | (ulong)ai[at + 0x4e] << 48;
                    var key = (akey, target | (ulong)census << 32);
                    if (!sample && _squads.TryGetValue((slot, id), out var before) && before == key) continue;
                    _squads[(slot, id)] = key;
                    chain ??= _native.Chain((byte)slot);
                    if (actorsByRecord == null)
                    {
                        actorsByRecord = [];
                        foreach (var actor in battle.Actors) actorsByRecord.TryAdd(actor.Record, actor);
                    }
                    var members = chain.Where(o => (sbyte)o.Record[0x19] > 0 && o.Record[0x1b] == id).Select(o => {
                        actorsByRecord.TryGetValue(o.Record, out var actor);
                        int x = (int)(Read(o.Record, 4) >> 5), y = (int)(Read(o.Record, 8) >> 5);
                        return new { id = actor?.Id, x, y, target = o.Record.Length >= 0x20 ? Read(o.Record, 0x1c) : 0,
                            worker = actor?.Worker, structure = (Read(o.Template, 0x40) & 8) != 0, strength = o.Template[0x76], native_only = actor == null };
                    }).ToArray();
                    Emit("squad", new { slot, id, state, step, pending, target, census,
                        goal = new[] { (int)ai[at + 0x0d], ai[at + 0x0e] }, step_goal = new[] { (int)ai[at + 0x4d], ai[at + 0x4e] },
                        members,
                        castle_distance_squared = _castle == null || members.Length == 0 ? -1L : members.Min(a => (long)(a.x - _castle.Cell.X) * (a.x - _castle.Cell.X) + (long)(a.y - _castle.Cell.Y) * (a.y - _castle.Cell.Y)),
                        targeting_castle = _castle == null ? 0 : members.Count(a => a.target == _castle.Id) });
                }
                if (sample) Emit("sample", new { slot, relation, since, native_strength = Read(ai, 0x19f1), squads = ai[OriginalAiSquads.List], kind = battle.ParticipantRecord(slot)[0],
                    men = battle.Actors.Count(a => a.Alive && !a.Worker && !a.Structure && a.Record[3] == slot) });
            }
            var detached = battle.Actors.Where(a => a.Detached && a.Hunting == 0 && a.Alive && !a.Worker && !a.Structure).ToArray();
            foreach (var wave in detached.GroupBy(a => (int)a.Record[3]))
            {
                var fresh = wave.Where(a => !_detached.Contains(a.Id)).ToArray();
                if (!sample && fresh.Length == 0 && battle.WavesLaunched == _launches) continue;
                bool found = _paths.TryGetValue(wave.Key, out var path);
                var goal = found ? battle.Actors.FirstOrDefault(a => a.Id == path.Goal) : null;
                Emit("wave", new { slot = wave.Key, launches = battle.WavesLaunched, fresh = fresh.Length, declared_size = _sizes.GetValueOrDefault(wave.Key),
                    goal = found ? path.Goal : 0, goal_owner = goal == null ? -1 : (int)goal.Record[3],
                    path = found ? path.Path.Select(c => new[] { c.X, c.Y }).ToArray() : [],
                    members = wave.Select(a => new { id = a.Id, x = a.Cell.X, y = a.Cell.Y, target = a.Target }),
                    castle_distance_squared = _castle == null ? -1L : wave.Min(a => (long)(a.Cell.X - _castle.Cell.X) * (a.Cell.X - _castle.Cell.X) + (long)(a.Cell.Y - _castle.Cell.Y) * (a.Cell.Y - _castle.Cell.Y)),
                    targeting_castle = _castle == null ? 0 : wave.Count(a => a.Target == _castle.Id) });
            }
            if (battle.WavesLaunched != _launches) Emit("wave-counter", new { before = _launches, after = battle.WavesLaunched });
            _launches = battle.WavesLaunched; _detached.Clear(); foreach (var actor in detached) _detached.Add(actor.Id);
            var hunters = battle.Actors.Where(a => a.Detached && a.Hunting != 0 && a.Alive && !a.Worker && !a.Structure).ToArray();
            foreach (var hunt in hunters.GroupBy(a => (Slot: (int)a.Record[3], Goal: a.Hunting)))
            {
                int fresh = hunt.Count(a => !_hunters.TryGetValue(a.Id, out uint previous) || previous != a.Hunting);
                if (!sample && fresh == 0) continue;
                var goal = battle.Find(hunt.Key.Goal);
                Emit("hunt", new { slot = hunt.Key.Slot, goal = hunt.Key.Goal, goal_owner = goal == null ? -1 : (int)goal.Record[3], fresh,
                    members = hunt.Select(a => new { id = a.Id, x = a.Cell.X, y = a.Cell.Y, target = a.Target, hunting = a.Hunting }),
                    castle_distance_squared = _castle == null ? -1L : hunt.Min(a => (long)(a.Cell.X - _castle.Cell.X) * (a.Cell.X - _castle.Cell.X) + (long)(a.Cell.Y - _castle.Cell.Y) * (a.Cell.Y - _castle.Cell.Y)),
                    targeting_castle = _castle == null ? 0 : hunt.Count(a => a.Target == _castle.Id) });
            }
            _hunters.Clear(); foreach (var hunter in hunters) _hunters[hunter.Id] = hunter.Hunting;
        }
    }
}
