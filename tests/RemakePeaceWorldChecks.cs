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
        int first = Opt("C155_SEED", 1), onlyCalm = Opt("C155_CALM", -1), meet = Opt("C155_MEET", -1);
        if (first < 1 || onlyCalm is < -1 or > 1 || meet < -1 || meet > seconds) throw new ArgumentOutOfRangeException();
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
                GD.Print($"C155 start {tag} seconds={seconds} peace={b.PeaceTime} meet={meet}");
                int ticks = (int)Math.Ceiling(seconds * b.Rules.TicksPerSecond), n = 0, actions = 0;
                bool introduced = false;
                for (; n < ticks && b.Outcome == ""; n++)
                {
                    bool introducing = meet >= 0 && !introduced && b.Elapsed >= meet;
                    if (introducing)
                    {
                        foreach (int s in slots) b.SendMessage(3, (byte)s, (byte)owner);
                        introduced = true;
                        GD.Print($"C155 scripted-contact {tag} tick={n+1} time={b.Elapsed:R} parties={slots.Length}");
                    }
                    if (profile != 0 && n % 50 == 0) actions += OpponentOrders(b, true, n + seed * 50, profile == 2);
                    long at = b.UpdatesRun;
                    b.Advance(1 / b.Rules.TicksPerSecond);
                    Check(b.UpdatesRun > at || b.Outcome != "", $"C155 clock {tag} tick={n}");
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
                GD.Print($"C155 end {tag} ticks={n}/{ticks} elapsed={b.Elapsed:R} outcome={b.Outcome} contacts={contacts.Count} arrivals={arrivals.Count} actions={actions}");
                Check(n == ticks || b.Outcome != "", $"C155 incomplete {tag}");
            }
        }
        finally { MapAssets.Current = previous; }
    }
}
