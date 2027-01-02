using System.Linq;
using Godot;
using Northwind;

/// <summary>01.01.2027: the units the player sends somewhere get there, all of them (docs/remake.md, «Войско доходит»).</summary>
public partial class TestRunner
{
    private (Skirmish Battle, System.Collections.Generic.List<SkirmishActor> Men, Vector2I Goal) MarchBattle(bool steady, int count)
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        var b = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"), GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        b.AiEnabled = false; b.Recording = true; if (steady) b.TakeSteadyMarch();
        var home = b.PlayerCastle.Cell; var men = new System.Collections.Generic.List<SkirmishActor>();
        for (int r = 3; r < 14 && men.Count < count; r++)
            for (int y = -r; y <= r && men.Count < count; y++)
                for (int x = -r; x <= r && men.Count < count; x++)
                {
                    var c = home + new Vector2I(x, y); if (System.Math.Max(System.Math.Abs(x), System.Math.Abs(y)) != r || !b.Inside(c)) continue;
                    var man = b.SpawnForTest(0, c, 0); if (b.CanStand(man, c) || true) men.Add(man);
                }
        // The far side of the map, where the men can stand.
        var goal = home; int best = -1;
        // A place some twenty cells away over open ground: every cell of the straight way and around the end can be stood on.
        bool Open(Vector2I c) => Enumerable.Range(-1, 3).All(dy => Enumerable.Range(-1, 3).All(dx => b.Inside(c + new Vector2I(dx, dy)) && b.CanStand(men[0], c + new Vector2I(dx, dy))));
        for (int y = 2; y < b.Map.Height - 2; y++) for (int x = 2; x < b.Map.Width - 2; x++)
        {
            var c = new Vector2I(x, y); int d = System.Math.Max(System.Math.Abs(c.X - home.X), System.Math.Abs(c.Y - home.Y)); if (d < 18 || d > 26 || d <= best) continue;
            var from = men[0].Cell; bool clear = Enumerable.Range(0, 41).All(k => Open(from + new Vector2I((int)System.Math.Round((c.X - from.X) * k / 40.0), (int)System.Math.Round((c.Y - from.Y) * k / 40.0)))
                || from.DistanceTo(from + new Vector2I((int)System.Math.Round((c.X - from.X) * k / 40.0), (int)System.Math.Round((c.Y - from.Y) * k / 40.0))) < 4);
            if (clear) { best = d; goal = c; }
        }
        return (b, men, goal);
    }
    private void RemakeSteadyMarchChecks()
    {
        void Run(Skirmish b, double seconds) { for (int k = 0; k < seconds * 18.2; k++) b.Advance(1 / b.Rules.TicksPerSecond); }
        // One man whose walk gives up on the way: without the rule he stands, with it he goes on.
        int Stopped(bool steady, out SkirmishActor man, out Vector2I goal)
        {
            var (b, men, g) = MarchBattle(steady, 1); man = men[0]; goal = g; var start = man.Cell; int took = b.Move([man.Id], goal); Run(b, 4); var at = man.Cell; b.GiveUpForTest(man); Run(b, 60);
            int far = System.Math.Max(System.Math.Abs(man.Cell.X - goal.X), System.Math.Abs(man.Cell.Y - goal.Y)); b.Dispose(); return far;
        }
        int plain = Stopped(false, out _, out _), steady = Stopped(true, out var walker, out _);
        Check(plain > 3, $"In the original a walk that gives up ends where it is ({plain} cells short)");
        Check(steady <= Skirmish.MarchRoom && walker.MarchResends > 0, $"With the rule the man is sent again and gets there ({steady} cells short, sent again {walker.MarchResends} times)");
        // Another order of the player ends it.
        {
            var (b, men, goal) = MarchBattle(true, 1); using var _ = b; var man = men[0]; b.Move([man.Id], goal); Run(b, 3);
            Check(man.MarchCell > 0, "«Идти» remembers the cell"); b.Stop([man.Id]); Check(man.MarchCell == 0, "«Стоп» forgets it");
            b.Move([man.Id], goal); Run(b, 2); b.GiveUpForTest(man); b.Move([man.Id], man.Cell); Run(b, 10);
            Check(man.MarchCell == 0 || man.MarchResends == 0, "A new «Идти» takes the place of the old one");
        }
        // A crowd whose walks all give up on the way (a gate shut for a moment): with the rule everyone gets there.
        int Arrived(bool on)
        {
            var (b, men, goal) = MarchBattle(on, 30); b.Move(men.Select(m => m.Id), goal); Run(b, 5); foreach (var m in men) b.GiveUpForTest(m); Run(b, 115);
            int n = men.Count(m => m.Alive && System.Math.Max(System.Math.Abs(m.Cell.X - goal.X), System.Math.Abs(m.Cell.Y - goal.Y)) <= 8); GD.Print($"March: {n} of {men.Count} arrived (steady {on})"); b.Dispose(); return n;
        }
        int before = Arrived(false), after = Arrived(true);
        Check(before < 10 && after >= 27, $"Thirty men stopped on the way go on and get there ({before} without the rule, {after} with it)");
        {
            var (b, _, _) = MarchBattle(false, 1); using var __ = b; b.TakeSteadyMarch(); b.TakeSteadyMarch(); Check(b.SteadyMarch && b.Journal.Count(e => e.Op == "SteadyMarch") == 1, "The rule is one order of the journal");
        }
    }
}
