using Godot;
using Northwind;
using Northwind.Remake;
using System.Globalization;
using System.Reflection;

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
                b.SeedForTest((byte)(seed * 17), (byte)(seed * 43));
                b.SetLongPeace(calm);
                var slots = b.AiSlots.Where(s => s != owner && s < b.ParticipantCount).ToArray();
                var relations = slots.ToDictionary(s => s, s => b.Diplomacy.Relations[s, owner]);
                var contacts = new HashSet<int>(); var arrivals = new HashSet<int>();
                string tag = $"map={map} seed={seed} profile={profile} calm={calm} level={rules.AiLevel}";
                var diplomacy = (OriginalDiplomacyRules)typeof(Skirmish).GetField("_diplomacyRules", BindingFlags.Instance | BindingFlags.NonPublic)!.GetValue(b)!;
                var actualFilter = diplomacy.Refuses;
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
                GD.Print($"C155 start {tag} seconds={seconds} peace={b.PeaceTime} meet={meet} visit={visit}");
                int ticks = (int)Math.Ceiling(seconds * b.Rules.TicksPerSecond), n = 0, actions = 0;
                bool introduced = false, visitSent = false, entered = false, visitDone = false;
                uint visitor = 0; byte visitOwner = 0;
                double nextVisit = visit;
                Vector2I? visitDestination = null;
                for (; n < ticks && b.Outcome == ""; n++)
                {
                    bool introducing = meet >= 0 && !introduced && b.Elapsed >= meet;
                    if (introducing)
                    {
                        foreach (int s in slots) b.SendMessage(3, (byte)s, (byte)owner);
                        introduced = true;
                        GD.Print($"C155 scripted-contact {tag} tick={n+1} time={b.Elapsed:R} parties={slots.Length}");
                    }
                    if (visit >= 0 && !visitDone && b.Elapsed >= nextVisit)
                    {
                        var town = b.Actors.FirstOrDefault(a => a.Standing && a.Index02 == 2 && slots.Contains((int)a.Record[3]));
                        var unit = visitSent ? b.Find(visitor) : b.Hero.Standing ? b.Hero : null;
                        if (town == null || unit == null) throw new InvalidOperationException($"C155 visit setup has no town or unit {tag}");
                        visitOwner = town.Record[3];
                        if (visitDestination == null || unit.Cell.DistanceSquaredTo(visitDestination.Value) <= 2)
                            visitDestination = PeaceVisitWaypoint(b, unit, visitOwner);
                        visitor = unit.Id; visitSent = true; nextVisit = b.Elapsed + 5;
                        if (visitDestination is {} destination)
                        {
                            if (b.Move([visitor], destination) == 0) throw new InvalidOperationException($"C155 visit command rejected {tag}");
                            var followers = b.Actors.Where(a => a.Team == 0 && a.Id != visitor && a.Standing && !a.Structure && !a.Worker && b.BrainLed(a)).Select(a => a.Id).ToArray();
                            b.Move(followers, unit.Cell);
                            GD.Print($"C155 scripted-visit {tag} tick={n+1} time={b.Elapsed:R} unit={visitor} slot={visitOwner} cell={destination}");
                        }
                        else GD.Print($"C155 visit-wait {tag} tick={n+1} time={b.Elapsed:R} unit={visitor} cell={unit.Cell}");
                    }
                    if (profile != 0 && n % 50 == 0) actions += OpponentOrders(b, true, n + seed * 50, profile == 2);
                    long at = b.UpdatesRun;
                    b.Advance(1 / b.Rules.TicksPerSecond);
                    Check(b.UpdatesRun > at || b.Outcome != "", $"C155 clock {tag} tick={n}");
                    if (visitSent && !visitDone && b.Find(visitor) is { Standing: true } guest)
                    {
                        var area = b.AiBlock(visitOwner);
                        if (guest.Cell.X >= area[0x63] && guest.Cell.X <= area[0x65] && guest.Cell.Y >= area[0x64] && guest.Cell.Y <= area[0x66])
                        {
                            if (!entered) GD.Print($"C155 entered {tag} tick={n+1} time={b.Elapsed:R} unit={visitor} slot={visitOwner}");
                            entered = true;
                            int mx = Math.Min(6, (area[0x65] - area[0x63]) / 4), my = Math.Min(6, (area[0x66] - area[0x64]) / 4);
                            visitDone = guest.Cell.X >= area[0x63] + mx && guest.Cell.X <= area[0x65] - mx && guest.Cell.Y >= area[0x64] + my && guest.Cell.Y <= area[0x66] - my;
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
                            GD.Print($"C155 sample {tag} tick={n+1} slot={s} relation={relation} them={b.Compare((byte)s).Own:R} player={b.Compare((byte)s).Foe:R}");
                    }
                }
                if (visitSent && b.Find(visitor) is {} last)
                {
                    var area = b.AiBlock(visitOwner);
                    GD.Print($"C155 visit-state {tag} unit={visitor} standing={last.Standing} cell={last.Cell} goal={last.Goal} target={last.Target} route={last.Route.Count} order={last.Record[0x14]:X2} state={last.Record[0x2d]:X2} area={area[0x63]},{area[0x64]}..{area[0x65]},{area[0x66]}");
                }
                GD.Print($"C155 end {tag} ticks={n}/{ticks} elapsed={b.Elapsed:R} outcome={b.Outcome} contacts={contacts.Count} arrivals={arrivals.Count} actions={actions} entered={entered}");
                Check(visit < 0 || entered || b.Outcome != "", $"C155 visit did not enter {tag}");
                Check(n == ticks || b.Outcome != "", $"C155 incomplete {tag}");
            }
        }
        finally { MapAssets.Current = previous; }
    }

    // The test player's route planning. Only ordinary Move orders affect the world.
    private static Vector2I? PeaceVisitWaypoint(Skirmish b, SkirmishActor unit, byte owner)
    {
        var area = b.AiBlock(owner);
        int left = area[0x63], top = area[0x64], right = area[0x65], bottom = area[0x66];
        int marginX = Math.Min(6, (right - left) / 4), marginY = Math.Min(6, (bottom - top) / 4);
        left += marginX; right -= marginX; top += marginY; bottom -= marginY;
        bool Inside(Vector2I cell) => cell.X >= left && cell.X <= right && cell.Y >= top && cell.Y <= bottom;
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
                if (next.X < 0 || next.Y < 0 || next.X >= b.Map.Width || next.Y >= b.Map.Height || previous.ContainsKey(next) || !b.CanStand(unit, next)) continue;
                previous[next] = cell; queue.Enqueue(next);
            }
        }
        return null;
    }
}
