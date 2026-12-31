using System.Collections.Generic;
using System.Linq;
using Godot;
using Northwind;
using Northwind.Remake;

/// <summary>«80 лучших» of the window «В поход» (31.12): half knights, the rest by kinds in turn, the infantry only when the others are too few.</summary>
public partial class TestRunner
{
    private void RemakeBestChecks()
    {
        int previous = MapAssets.Current;
        try
        {
            List<SkirmishActor> Army(Skirmish b, params (int Template, int Count)[] kinds)
            {
                var men = new List<SkirmishActor>(); int k = 0;
                foreach (var (template, count) in kinds)
                    for (int n = 0; n < count; n++, k++)
                    {
                        var a = b.SpawnForTest(template, new Vector2I(20 + k % 40, 30 + k / 40), 0); a.Record[0x16] = (byte)((k * 37) % 128); men.Add(a);
                    }
                return men;
            }
            using (var b = StrongBattle(1, 1))
            {
                var men = Army(b, (18, 60), (0, 50), (1, 20), (21, 10), (17, 5), (8, 10));
                var best = Trek.PickBest(men.Append(b.Hero)); var knights = men.Where(Trek.Knight).OrderByDescending(Trek.Experience).ToList();
                Check(best.Count == 80 && best.Count(Trek.Knight) >= 40 && best.Where(Trek.Knight).Take(40).Min(Trek.Experience) >= knights[39].Record[0x16] && best.TrueForAll(a => !a.Worker && !a.Hero),
                    $"At least half are the most experienced knights, no workers and no leader ({best.Count(Trek.Knight)})");
                Check(best.Count(a => a.Source.TemplateIndex == 17) == 5 && best.Count(a => a.Source.TemplateIndex == 21) == 10 && best.Count(a => a.Source.TemplateIndex == 1) == 20 && best.Count(Trek.Infantry) == 0 && best.Count(Trek.Knight) == 45,
                    $"Too few others (35 for 40 places): all of them, the 5 left go to more knights, not to the militia ({string.Join(", ", best.GroupBy(a => a.Source.TemplateName).Select(g => $"{g.Key} {g.Count()}"))}; {string.Join(", ", men.GroupBy(a => a.Source.TemplateName + (a.Worker ? "w" : "") + (a.Alive ? "" : "d")).Select(g => $"{g.Key} {g.Count()}"))})");
            }
            using (var b = StrongBattle(1, 1))
            {
                var men = Army(b, (18, 60), (0, 50), (1, 40), (21, 20));
                var best = Trek.PickBest(men);
                Check(best.Count == 80 && best.Count(Trek.Knight) == 40 && best.Count(Trek.Infantry) == 0 && best.Count(a => a.Source.TemplateIndex == 1) == 20 && best.Count(a => a.Source.TemplateIndex == 21) == 20,
                    "Enough others: no militia, archers and horsemen evenly (20 and 20)");
                var archers = men.Where(a => a.Source.TemplateIndex == 1).OrderByDescending(Trek.Experience).ToList();
                Check(best.Where(a => a.Source.TemplateIndex == 1).Min(Trek.Experience) >= archers[19].Record[0x16], "the most experienced of each kind");
            }
            using (var b = StrongBattle(1, 1))
            {
                var men = Army(b, (18, 10), (1, 5), (0, 100));
                var best = Trek.PickBest(men);
                Check(best.Count == 80 && best.Count(Trek.Knight) == 10 && best.Count(a => a.Source.TemplateIndex == 1) == 5 && best.Count(Trek.Infantry) == 65, "Few knights and others: the militia fills the rest");
            }
        }
        finally { MapAssets.Current = previous; }
    }
}
