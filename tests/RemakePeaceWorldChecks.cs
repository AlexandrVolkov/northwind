using Godot;
using Northwind;
using Northwind.Remake;
using System.Globalization;
using System.Reflection;
using System.Text.Json;

public partial class TestRunner
{
    private void RemakePeaceWorldChecks()
    {
        static int Opt(string name, int fallback) => int.Parse(System.Environment.GetEnvironmentVariable(name) ?? fallback.ToString(), CultureInfo.InvariantCulture);
        int map = Opt("C155_MAP", 1), count = Opt("C155_COUNT", 1), seconds = Opt("C155_SECONDS", 60), profile = Opt("C155_PROFILE", 0);
        int first = Opt("C155_SEED", 1), onlyCalm = Opt("C155_CALM", -1), meet = Opt("C155_MEET", -1), visit = Opt("C155_VISIT", -1);
        if (first < 1 || onlyCalm is < -1 or > 1 || meet < -1 || meet > seconds || visit < -1 || visit > seconds) throw new ArgumentOutOfRangeException();
        if (map is < 1 or > 10 || count < 1 || seconds is < 1 or > 5400 || profile is < 0 or > 2) throw new ArgumentOutOfRangeException();
        int previous = MapAssets.Current;
        try
        {
            MapAssets.Current = map;
            for (int seed = first; seed < checked(first + count); seed++)
            foreach (bool calm in new[] { false, true })
            {
                if (onlyCalm >= 0 && calm != (onlyCalm == 1)) continue;
                var scenario = GameData.Read<ScenarioData>(MapAssets.Path("scenario.json"));
                int owner = map == 7 ? 1 : map == 9 ? 2 : 0;
                var rules = SkirmishMain.CampaignRules(scenario, owner);
                RemakeDirector.Rules(rules);
                rules.AiLevel = map switch { 1 or 7 or 9 => 1, 2 or 4 => 2, 3 or 5 => 3, 6 or 8 => 4, _ => 6 };
                rules.TestMode = false;
                using var b = new Skirmish(GameData.Read<MapData>(MapAssets.Path("map.json")), scenario,
                    GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules)
                    { ImprovedAi = true, FrameBudgetMs = 0, SearchTimeLimitMs = 0 };
                SkirmishMain.StartTweaks(b);
                ApplyRemakeWorldPolicy(b);
                b.SeedForTest((byte)(seed * 17), (byte)(seed * 43));
                b.SetLongPeace(calm);
                var slots = b.AiSlots.Where(s => s != owner && s < b.ParticipantCount).ToArray();
                var relations = slots.ToDictionary(s => s, s => b.Diplomacy.Relations[s, owner]);
                var contacts = new HashSet<int>(); var arrivals = new HashSet<int>();
                string tag = $"map={map} seed={seed} profile={profile} calm={calm} level={rules.AiLevel}";
                var actualBook = b.Booked;
                b.Booked = line =>
                {
                    actualBook?.Invoke(line);
                    if (line.Actor is {} a && a.Record[3] == owner && line.Kind is LedgerKind.Made or LedgerKind.Lost or LedgerKind.Slain)
                    {
                        var by = line.Other >= 0 ? b.Find((uint)line.Other) : null;
                        GD.Print($"C155 life {tag} tick={b.UpdatesRun} time={b.Elapsed:R} kind={line.Kind} unit={a.Id} name={a.Source.TemplateName} cell={a.Cell} hp={a.Health}/{a.MaxHealth} by={line.Other} attacker={by?.Source.TemplateName}");
                    }
                };
                var diplomacy = (OriginalDiplomacyRules)typeof(Skirmish).GetField("_diplomacyRules", BindingFlags.Instance | BindingFlags.NonPublic)!.GetValue(b)!;
                var actualFilter = diplomacy.Refuses;
                var turnWorld = (IAiTurnWorld)Activator.CreateInstance(typeof(Skirmish).GetNestedType("AiTurnWorld", BindingFlags.NonPublic)!,
                    BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic, null, [b], null)!;
                diplomacy.Refuses = (me, other) =>
                {
                    bool held = actualFilter?.Invoke(me, other) ?? false;
                    byte enemy = me == owner ? other : me;
                    if ((me == owner || other == owner) && slots.Contains((int)enemy))
                    {
                        var power = b.Compare(enemy);
                        GD.Print($"C155 attempt {tag} update={b.UpdatesRun} time={b.Elapsed:R} sender={me} other={other} held={held} war={b.Diplomacy.AtWar(me,other)} since={b.PeaceSinceForTest(enemy):R} them={power.Own:R} player={power.Foe:R}");
                    }
                    return held;
                };
                GD.Print($"C155 start {tag} seconds={seconds} peace={b.PeaceTime} meet={meet} visit={visit} rate={b.Rules.TicksPerSecond:R}");
                int ticks = (int)Math.Ceiling(seconds * b.Rules.TicksPerSecond), n = 0, actions = 0;
                bool introduced = false, visitSent = false, entered = false;
                uint visitor = 0; byte visitOwner = 0;
                double nextVisit = visit;
                var visitDestinations = new Dictionary<uint, Vector2I>();
                Vector2I? partyWaypoint = null;
                bool partyRallied = false;
                for (; n < ticks && b.Outcome == ""; n++)
                {
                    bool introducing = meet >= 0 && !introduced && b.Elapsed >= meet;
                    if (introducing)
                    {
                        foreach (int s in slots) b.SendMessage(3, (byte)s, (byte)owner);
                        introduced = true;
                        GD.Print($"C155 scripted-contact {tag} tick={n+1} time={b.Elapsed:R} parties={slots.Length}");
                    }
                    if (visit >= 0 && b.Elapsed >= nextVisit)
                    {
                        var town = b.Actors.FirstOrDefault(a => a.Standing && a.Index02 == 2 && slots.Contains((int)a.Record[3]));
                        var unit = visitSent ? b.Find(visitor) : b.Hero.Standing ? b.Hero : null;
                        if (town == null || unit == null || !unit.Standing)
                        {
                            if (!visitSent) throw new InvalidOperationException($"C155 visit setup has no town or unit {tag}");
                            GD.Print($"C155 march-ended {tag} tick={n+1} time={b.Elapsed:R} town={town?.Id} unit={unit?.Id} standing={unit?.Standing}");
                            nextVisit = double.PositiveInfinity;
                        }
                        else
                        {
                            visitOwner = town.Record[3];
                            nextVisit = b.Elapsed + 5;
                            var party = b.Actors.Where(a => a.Team == 0 && a.Standing && !a.Structure && !a.Worker && b.BrainLed(a)).ToArray();
                            if (profile != 2 || visitSent || party.Count(a => !a.Hero) >= 18)
                            {
                                visitor = unit.Id; visitSent = true;
                                if (profile == 2)
                                {
                                    PeacePartyMarch(b, party, unit, visitOwner, ref partyRallied, ref partyWaypoint);
                                }
                                else
                                {
                                    var area = b.AiBlock(visitOwner);
                                    int left = area[0x63], top = area[0x64], right = area[0x65], bottom = area[0x66];
                                    int mx = Math.Min(6, (right-left)/4), my = Math.Min(6, (bottom-top)/4);
                                    foreach (var man in b.Actors.Where(a => a.Team == 0 && a.Standing && !a.Structure && !a.Worker && b.BrainLed(a)).ToArray())
                                    {
                                        if (man.Cell.X >= left + mx && man.Cell.X <= right - mx && man.Cell.Y >= top + my && man.Cell.Y <= bottom - my) continue;
                                        bool had = visitDestinations.TryGetValue(man.Id, out var before);
                                        Vector2I? destination = !had || man.Cell.DistanceSquaredTo(before) <= 2 ? PeaceVisitWaypoint(b, man, visitOwner) : before;
                                        if (destination is {} goal)
                                        {
                                            if (b.Move([man.Id], goal) == 0) throw new InvalidOperationException($"C155 visit command rejected {tag} unit={man.Id}");
                                            visitDestinations[man.Id] = goal;
                                            if (!had || goal != before) GD.Print($"C155 scripted-visit {tag} tick={n+1} time={b.Elapsed:R} unit={man.Id} slot={visitOwner} cell={goal}");
                                        }
                                    }
                                }
                            }
                        }
                    }
                    if (profile != 0 && n % 50 == 0)
                        actions += profile == 2 && visit >= 0 ? PeaceArmyOrders(b) : OpponentOrders(b, true, n + seed * 50, profile == 2);
                    long at = b.UpdatesRun;
                    b.Advance(1 / b.Rules.TicksPerSecond);
                    Check(b.UpdatesRun > at || b.Outcome != "", $"C155 clock {tag} tick={n}");
                    if (visitSent && !entered && b.Find(visitor) is { Standing: true } guest)
                    {
                        var area = b.AiBlock(visitOwner);
                        if (guest.Cell.X >= area[0x63] && guest.Cell.X <= area[0x65] && guest.Cell.Y >= area[0x64] && guest.Cell.Y <= area[0x66])
                        {
                            GD.Print($"C155 entered {tag} tick={n+1} time={b.Elapsed:R} unit={visitor} slot={visitOwner}");
                            entered = true;
                        }
                    }
                    if (introducing)
                        foreach (int s in slots) Check(b.Diplomacy.Relations[s, owner] != 0 && b.Diplomacy.Relations[owner, s] != 0,
                            $"C155 contact input {tag} slot={s}");
                    foreach (int s in slots)
                    {
                        byte relation = b.Diplomacy.Relations[s, owner];
                        if (relation != relations[s])
                        {
                            GD.Print($"C155 relation {tag} tick={n+1} time={b.Elapsed:R} slot={s} before={relations[s]} after={relation} them={b.Compare((byte)s).Own:R} player={b.Compare((byte)s).Foe:R}");
                            relations[s] = relation;
                        }
                        if (relation != 0 && contacts.Add(s)) GD.Print($"C155 contact {tag} tick={n+1} slot={s}");
                        if (b.PlayerCastle.Standing && !arrivals.Contains(s) && b.Actors.Any(a => a.Alive && !a.Structure && !a.Worker && a.Record[3] == s &&
                            a.Cell.DistanceSquaredTo(b.PlayerCastle.Cell) < 400 && b.Find(a.Target)?.Record[3] == owner))
                        {
                            arrivals.Add(s); GD.Print($"C155 arrival {tag} tick={n+1} slot={s}");
                        }
                        if (n == 0 || (n + 1) % 1092 == 0)
                        {
                            var ai = b.AiBlock(s); uint native = BitConverter.ToUInt32(ai[0x19f1..]), gate = BitConverter.ToUInt32(ai[0x3d..]);
                            uint threat = OriginalAiRules.Threat(ai, turnWorld)[owner], playerNative = BitConverter.ToUInt32(b.AiBlock(owner)[0x19f1..]);
                            GD.Print($"C155 sample {tag} tick={n+1} slot={s} relation={relation} them={b.Compare((byte)s).Own:R} player={b.Compare((byte)s).Foe:R} native={native} gate={gate} guests={threat} player_native={playerNative}");
                        }
                    }
                }
                if (visitSent && b.Find(visitor) is {} last)
                {
                    var area = b.AiBlock(visitOwner);
                    var foe = b.Find(last.Target);
                    GD.Print($"C155 visit-state {tag} unit={visitor} standing={last.Standing} cell={last.Cell} goal={last.Goal} target={last.Target} target_name={foe?.Source.TemplateName} target_slot={foe?.Record[3]} target_cell={foe?.Cell} route={last.Route.Count} order={last.Record[0x14]:X2} state={last.Record[0x2d]:X2} rallied={partyRallied} waypoint={partyWaypoint} area={area[0x63]},{area[0x64]}..{area[0x65]},{area[0x66]}");
                    GD.Print("C155 party-state " + JsonSerializer.Serialize(b.Actors.Where(a => a.Team == 0 && a.Alive && !a.Structure && !a.Worker).Select(a => new {
                        a.Id, a.Standing, x=a.Cell.X, y=a.Cell.Y, gx=a.Goal?.X, gy=a.Goal?.Y, a.Target, a.Health, a.Hero,
                        name=a.Source.TemplateName, route=a.Route.Count, order=a.Record[0x14], state=a.Record[0x2d]
                    })));
                }
                GD.Print($"C155 end {tag} ticks={n}/{ticks} elapsed={b.Elapsed:R} outcome={b.Outcome} contacts={contacts.Count} arrivals={arrivals.Count} actions={actions} entered={entered}");
                Check(visit < 0 || entered || b.Outcome != "", $"C155 visit did not enter {tag}");
                Check(n == ticks || b.Outcome != "", $"C155 incomplete {tag}");
            }
        }
        finally { MapAssets.Current = previous; }
    }

    // The incursion control reserves the ordinary starting stores for farms, a barracks and militia.
    private static int PeaceArmyOrders(Skirmish b)
    {
        b.SetAutoGrades(false);
        if (!b.PlayerCastle.Standing) return 0;
        var own = b.Actors.Where(a => a.Team == 0 && a.Alive && !a.Removed).ToArray();
        int kind = own.Count(a => a.Index02 == 9) < 5 ? 9 : own.Any(a => a.Index02 == 3) ? -1 : 3;
        if (kind >= 0)
        {
            if (!b.Available(kind) || !b.CanAfford(b.TemplateOf(kind))) return 0;
            var home = b.PlayerCastle.Cell;
            for (int r = 6; r <= 18; r++)
                for (int x = -r; x <= r; x++)
                    for (int y = -r; y <= r; y++)
                    {
                        if (Math.Max(Math.Abs(x), Math.Abs(y)) != r) continue;
                        var cell = home + new Vector2I(x,y);
                        if (cell.X < 1 || cell.Y < 1 || cell.X >= b.Map.Width-1 || cell.Y >= b.Map.Height-1 || own.Any(a => a.Structure && a.Cell.DistanceSquaredTo(cell) < 36)) continue;
                        if (b.ProbeIndex(kind, cell).Status == ConstructionPlacementStatus.Clear)
                            return (kind == 9 ? b.BuildFarm(cell) : b.BuildBarracks(cell)) != null ? 1 : 0;
                    }
            return 0;
        }
        var barracks = own.FirstOrDefault(a => a.Index02 == 3 && a.ConstructionRemaining <= 0);
        if (barracks != null && own.Count(a => !a.Structure && !a.Worker && !a.Hero && b.BrainLed(a)) < 18 &&
            b.FreePeople > 0 && b.BarracksRecruitmentCount == 0 && b.OrderUnit(barracks, 0) && b.StartProduction(barracks)) return 1;
        return 0;
    }

    private static void PeacePartyMarch(Skirmish b, SkirmishActor[] party, SkirmishActor hero, byte owner,
        ref bool rallied, ref Vector2I? waypoint)
    {
        uint[] ids = party.Select(a => a.Id).ToArray();
        b.WalkTogether(ids, true);
        if (!rallied)
        {
            b.Move(ids, hero.Cell); rallied = true;
            return;
        }
        // Wild animals are the last participant and can be attacked without declaring a settlement war (4EF9..4F02).
        bool Dangerous(SkirmishActor a) => a.Alive && a.Record[3] == b.ParticipantCount - 1 && a.Source.TemplateFile == "ARMY__05.DAT"
            && a.Source.TemplateIndex is 2 or 3 && a.Cell.DistanceSquaredTo(hero.Cell) <= 144;
        var beast = party.Select(a => b.Find(a.Target)).OfType<SkirmishActor>().FirstOrDefault(Dangerous)
            ?? b.Actors.Where(a => Dangerous(a) && b.Attackable(a)
                && a.Cell.DistanceSquaredTo(hero.Cell) <= 36).OrderBy(a => a.Cell.DistanceSquaredTo(hero.Cell)).FirstOrDefault();
        if (beast != null)
        {
            if (party.Any(a => a.Target != beast.Id)) b.Attack(ids, beast.Id);
            return; // do not replace an ongoing fight by another movement request
        }
        var far = party.Where(a => Math.Max(Math.Abs(a.Cell.X - hero.Cell.X), Math.Abs(a.Cell.Y - hero.Cell.Y)) > 8).ToArray();
        if (far.Length > 0)
        {
            b.Move(far.Select(a => a.Id), hero.Cell);
            return;
        }
        if (waypoint == null || hero.Cell.DistanceSquaredTo(waypoint.Value) <= 2 || hero.Goal == null)
        {
            waypoint = PeaceVisitWaypoint(b, hero, owner);
            if (waypoint is {} goal && hero.Cell.DistanceSquaredTo(goal) > 2) b.Move(ids, goal);
        }
    }

    // The test player's route planning. Only ordinary Move orders affect the world.
    private static Vector2I? PeaceVisitWaypoint(Skirmish b, SkirmishActor unit, byte owner)
    {
        var area = b.AiBlock(owner);
        int left = area[0x63], top = area[0x64], right = area[0x65], bottom = area[0x66];
        int marginX = Math.Min(6, (right - left) / 4), marginY = Math.Min(6, (bottom - top) / 4);
        left += marginX; right -= marginX; top += marginY; bottom -= marginY;
        bool Inside(Vector2I cell) => cell.X >= left && cell.X <= right && cell.Y >= top && cell.Y <= bottom;
        // The player plans a group order: equally sized friendly movers can leave these cells together.
        // This only chooses click points; the game's own movement still performs every admission check.
        var friends = b.Actors.Where(a => a.Team == unit.Team && a.Standing && !a.Structure && !a.Worker && b.BrainLed(a)
            && a.Parameters[3] == unit.Parameters[3] && a.Parameters[4] == unit.Parameters[4] && (a.Record[0x0d] & 3) == (unit.Record[0x0d] & 3))
            .Select(a => a.Cell).ToHashSet();
        var previous = new Dictionary<Vector2I, Vector2I> { [unit.Cell] = unit.Cell };
        var queue = new Queue<Vector2I>(); queue.Enqueue(unit.Cell);
        Vector2I[] directions = [Vector2I.Left, Vector2I.Up, Vector2I.Right, Vector2I.Down];
        while (queue.TryDequeue(out var cell))
        {
            if (Inside(cell))
            {
                var path = new List<Vector2I> { cell };
                while (path[^1] != unit.Cell) path.Add(previous[path[^1]]);
                path.Reverse();
                return path[Math.Min(8, path.Count - 1)];
            }
            foreach (var direction in directions)
            {
                var next = cell + direction;
                if (next.X < 0 || next.Y < 0 || next.X >= b.Map.Width || next.Y >= b.Map.Height || previous.ContainsKey(next) || !friends.Contains(next) && !b.CanStand(unit, next)) continue;
                previous[next] = cell; queue.Enqueue(next);
            }
        }
        return null;
    }
}
