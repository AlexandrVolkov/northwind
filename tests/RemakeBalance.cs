using System.Text.RegularExpressions;
using Godot;
using Northwind;
using Northwind.Remake;

public partial class TestRunner
{
    /// <summary>A measurement, not a check (docs/remake.md, «Баланс»): what every upgrade and skill of the troops is worth in a fight. Twelve men with it fight n without it; the number of foes they are equal to, by twelve, is the strength
    /// of the upgrade. BALANCE: a regular expression for the names of the rows; BALANCE_SEEDS: fights for every n.</summary>
    private void RemakeBalance()
    {
        var director = RemakeDirector.Install(GetTree()); var game = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(game); game.SetProcess(false);
        var filter = new Regex(OS.GetEnvironment("BALANCE")); int seeds = int.TryParse(OS.GetEnvironment("BALANCE_SEEDS"), out int s) ? s : 6; Skirmish b = null!; int me = 0, he = 0; Vector2I at = default;
        void Fresh()
        {
            SkirmishMain.ExtraRules = x => { RemakeDirector.Rules(x); x.PlayerStartBoost = 20; x.Fauna = false; x.AiLevel = 0; }; game.Restart(); b = game.Battle; b.GrantPeople(60); me = b.Rules.PlayerSlot; he = b.Rules.EnemySlot;
            b.Diplomacy.Hostile[me] |= 1u << he; b.Diplomacy.Hostile[he] |= 1u << me; b.Diplomacy.Relations[me, he] = b.Diplomacy.Relations[he, me] = 1; at = Field();
        }
        Vector2I Field(int wide = 24, int high = 9)
        {
            var home = b.PlayerCastle.Cell; (Vector2I, int) best = (default, -1);
            for (int r = 8; r < 90; r++) for (int y = -r; y <= r; y++) for (int x = -r; x <= r; x += Math.Abs(y) == r ? 1 : 2 * r)
            {
                var c = home + new Vector2I(x, y); if (b.Actors.Any(a => a.Structure && a.Alive && (a.Cell - c - new Vector2I(wide / 2, 0)).LengthSquared() < 18 * 18)) continue;
                if (Enumerable.Range(-1, wide).All(k => Enumerable.Range(-high / 2, high).All(v => b.CanStand(b.Hero, c + new Vector2I(k, v)) && !b.InForestCell(c + new Vector2I(k, v))))) return c;
            }
            throw new InvalidOperationException("no field");
        }
        // The share of the strength left on either side: 1 the first side has lost nobody, −1 it has fallen without a loss for the other one.
        float Fight(int[] mine, int[] theirs, int n, Action<int> arm, int exp, byte seed)
        {   // the sides of the map and of the war change with the seed
            Fresh(); int own = seed & 1; arm(own == 0 ? me : he); b.SeedForTest((byte)(seed * 41 + 7), (byte)(seed * 13)); int gap = 9;
            SkirmishActor[] Line(int[] kinds, int count, int team) => Enumerable.Range(0, count).Select(k => { var a = b.SpawnForTest(Math.Abs(kinds[k % kinds.Length]), at + new Vector2I(team == 0 ? 5 - k / 8 : 5 + gap + k / 8, k % 8 - 4), team, kinds[k % kinds.Length] < 0 ? "ARMY__01.DAT" : "ARMY__02.DAT"); a.Detached = true; if (team == own) a.Record[0x16] = (byte)exp; return a; }).ToArray();
            var ours = Line(mine, 12, own); var foes = Line(theirs, n, 1 - own); double Left(SkirmishActor[] side) => side.Where(a => a.Alive).Sum(a => .5 + .5 * a.Health / a.MaxHealth) / side.Length;
            for (int t = 0; t < 90; t++)
            {
                foreach (var (side, other) in new[] { (ours, foes), (foes, ours) }) foreach (var a in side) if (a.Alive && (a.Target == 0 || b.Find(a.Target) is not { Alive: true }) && other.Where(o => o.Alive).OrderBy(o => o.Position.DistanceSquaredTo(a.Position)).ThenBy(o => o.Id).FirstOrDefault() is { } next) a.Target = next.Id;
                for (int k = 0; k < 18; k++) b.Advance(1 / b.Rules.TicksPerSecond); if (!ours.Any(a => a.Alive) || !foes.Any(a => a.Alive)) break;
                if (OS.GetEnvironment("BALANCE_TRACE") != "" && t % 5 == 0) GD.Print($"TRACE {t}: ours {ours.Count(a => a.Alive)} hp {ours.Where(a => a.Alive).Sum(a => a.Health)} busy {ours.Count(a => a.Alive && a.Target != 0)} at {string.Join(" ", ours.Where(a => a.Alive).Take(5).Select(a => a.Cell - at))} | foes {foes.Count(a => a.Alive)} hp {foes.Where(a => a.Alive).Sum(a => a.Health)} busy {foes.Count(a => a.Alive && a.Target != 0)} at {string.Join(" ", foes.Where(a => a.Alive).Take(5).Select(a => a.Cell - at))}");
            }
            return (float)(Left(ours) - Left(foes));
        }
        var counts = new[] { 8, 12, 16, 20, 26, 32 };
        void Row(string name, int[] mine, int[] theirs, Action<int> arm, int exp = 0)
        {
            if (!filter.IsMatch(name)) return; var clock = System.Diagnostics.Stopwatch.StartNew(); var line = new List<float>(); float even = float.NaN;
            foreach (int n in counts) { line.Add(Enumerable.Range(0, seeds).Average(k => Fight(mine, theirs, n, arm, exp, (byte)k))); if (line[^1] < 0) break; }
            if (line[0] < 0) even = -counts[0]; else if (line[^1] >= 0) even = counts[^1]; else { int k = line.Count - 1; even = counts[k - 1] + (counts[k] - counts[k - 1]) * line[k - 1] / (line[k - 1] - line[k]); }
            GD.Print($"BALANCE {name,-34} equal to {even / 12:0.00}   [{string.Join(" ", line.Select(v => v.ToString("0.00")))}] {clock.Elapsed.TotalSeconds:0} s");
        }
        void Up(int owner, UpgradeKind kind, int level) => b.SetUpgradeForTest(owner, kind, level);
        var units = new (string Name, int[] Kind, UpgradeBranch Branch)[] { ("foot", [0], UpgradeBranch.Foot), ("knights", [18], UpgradeBranch.Foot), ("archers", [1], UpgradeBranch.Archers), ("riders", [21], UpgradeBranch.Horse), ("mix", [0, 1, 18], UpgradeBranch.Foot) };
        foreach (var (name, kind, branch) in units)
        {
            var attack = (UpgradeKind)branch; var armour = (UpgradeKind)((int)branch + 4);
            Row($"{name} plain", kind, kind, _ => { });
            foreach (int level in new[] { 1, 2, 3 }) { Row($"{name} attack {level}", kind, kind, o => Up(o, attack, level)); Row($"{name} armour {level}", kind, kind, o => Up(o, armour, level)); }
            Row($"{name} both 3", kind, kind, o => { Up(o, attack, 3); Up(o, armour, 3); });
            foreach (int exp in new[] { 24, 40, 80 }) Row($"{name} experience {exp}", kind, kind, _ => { }, exp);
        }
        foreach (var (name, kind) in new[] { ("foot", 0), ("knights", 18), ("archers", 1), ("riders", 21) }) Row($"training {name}", [kind], [kind], _ => { }, 28);
        Row("archers reach", [1], [1], o => Up(o, UpgradeKind.ArchersReach, 1)); Row("archers reach on foot", [1], [0], o => Up(o, UpgradeKind.ArchersReach, 1)); Row("archers plain on foot", [1], [0], _ => { });
        Row("riders speed", [21], [21], o => Up(o, UpgradeKind.HorseSpeed, 1)); Row("riders speed on archers", [21], [1], o => Up(o, UpgradeKind.HorseSpeed, 1)); Row("riders plain on archers", [21], [1], _ => { });
        foreach (var (name, foe) in new[] { ("foot", 0), ("knights", 18), ("riders", 21) })
        {
            Row($"archers on {name} plain", [1], [foe], _ => { }); Row($"archers on {name} attack 3", [1], [foe], o => Up(o, UpgradeKind.ArchersAttack, 3)); Row($"archers on {name} armour 3", [1], [foe], o => Up(o, UpgradeKind.ArchersArmour, 3));
            Row($"archers on {name} reach", [1], [foe], o => Up(o, UpgradeKind.ArchersReach, 1)); Row($"archers on {name} volley", [1], [foe], o => b.TeachForTest(o, SkillKind.Volley));
        }
        foreach (var (name, gun, skill) in new[] { ("catapults", 16, SkillKind.Grapeshot), ("ballistas", 26, SkillKind.PiercingBolt) })
        {
            int[] party = [0, 0, gun]; Row($"{name} plain", party, [0], _ => { }); Row($"{name} attack 3", party, [0], o => Up(o, UpgradeKind.SiegeAttack, 3)); Row($"{name} armour 3", party, [0], o => Up(o, UpgradeKind.SiegeArmour, 3));
            Row($"{name} aim", party, [0], o => Up(o, UpgradeKind.SiegeAim, 1)); Row($"{name} skill", party, [0], o => b.TeachForTest(o, skill)); Row($"{name} skill and aim", party, [0], o => { b.TeachForTest(o, skill); Up(o, UpgradeKind.SiegeAim, 1); });
        }
        foreach (int foe in new[] { 0, 1 }) { string name = foe == 0 ? "foot" : "archers"; Row($"riders on {name} plain", [21], [foe], _ => { }); Row($"riders on {name} charge", [21], [foe], o => b.TeachForTest(o, SkillKind.Charge)); Row($"shields on {name} plain", [0], [foe], _ => { }); Row($"shields on {name} with", [0], [foe], o => b.TeachForTest(o, SkillKind.Shields)); }
        Row("arsonists plain", [17], [17], _ => { }); Row("moors plain", [-5], [-5], _ => { }); Row("moors rage", [-5], [-5], o => b.TeachForTest(o, SkillKind.Rage));
        foreach (int exp in new[] { 0, 40, 80 }) foreach (var (skill, kind) in new[] { (SkillKind.Shields, 0), (SkillKind.Volley, 1), (SkillKind.HeavyBlow, 18), (SkillKind.Charge, 21) })
        { string who = skill.ToString(); Row($"skill {who} {exp} without", [kind], [kind], _ => { }, exp); Row($"skill {who} {exp} with", [kind], [kind], o => b.TeachForTest(o, skill), exp); }
        director.QueueFree(); game.QueueFree();
    }
}
