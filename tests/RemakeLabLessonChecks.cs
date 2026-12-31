using System.Linq;
using Godot;
using Northwind;

/// <summary>31.12 (<c>remake-lab-lessons</c>): the laboratory of the remake learns like a house its skills (docs/tech.md, «Исследования как умения»).</summary>
public partial class TestRunner
{
    private void RemakeLabLessonChecks()
    {
        int previous = MapAssets.Current;
        try
        {
            using var port = StrongBattle(1, 1); port.AiEnabled = false; var oldLab = port.SpawnForTest(12, port.PlayerCastle.Cell + new Vector2I(8, 6), 0);
            Check(!port.LabLessons && port.ResearchTree(oldLab).Single(t => t.Id == 22).Cost == 1000, $"Without the order the laboratory is that of the original ({string.Join(", ", port.ResearchTree(oldLab).Select(t => $"{t.Id} {t.Step} {t.Cost}"))})");

            using var b = StrongBattle(1, 1); b.AiEnabled = false; b.FrameBudgetMs = b.SearchTimeLimitMs = 0; b.Recording = true; b.TakeLabLessons(); b.TakeLabLessons();
            var home = b.PlayerCastle.Cell; var lab = b.SpawnForTest(12, home + new Vector2I(8, 6), 0); var other = b.SpawnForTest(12, home + new Vector2I(-8, 6), 0);
            Check(!b.HasFactory(b.Rules.PlayerSlot), "No factory at the start of the map");
            Check(Skirmish.IsPlayerLab(lab) && b.Journal.Count(e => e.Op == "LabLessons") == 1, "A laboratory stands; the order is in the journal once");
            var tree = b.ResearchTree(lab).ToDictionary(t => t.Id);
            Check(tree.Values.All(t => t.Step == Skirmish.ResearchStep.Done || t.Cost == Skirmish.LabLessonGold), $"Each topic costs {Skirmish.LabLessonGold} gold");
            Check(tree[22].Step == Skirmish.ResearchStep.Closed && !b.StartLabLesson(lab, 22), $"The stable waits for a factory ({tree[22].Step})");
            Check(tree[26].Step == Skirmish.ResearchStep.Closed && !b.StartLabLesson(lab, 26), $"The ballista waits for the bears, as before ({tree[26].Step})");
            for (int i = 0; i < 400; i++) b.Advance(1 / b.Rules.TicksPerSecond);
            Check(lab.Record[0x15] == 0 && lab.LabTopic == 0, "An idle laboratory picks nothing by itself");

            b.SetResources(b.Resources with { Third = 400 }); Check(tree[16].Step == Skirmish.ResearchStep.Open && !b.StartLabLesson(lab, 16) && b.Gold == 400, "Short of gold, nothing begins");
            b.SetResources(b.Resources with { Third = 1200 });
            Check(b.StartLabLesson(lab, 16) && b.Gold == 700 && Skirmish.LabTopicOf(lab) == 16 && b.ResearchTree(lab).Single(t => t.Id == 16).Step == Skirmish.ResearchStep.Running, "The catapult is paid at once and learned");
            Check(!b.StartLabLesson(other, 16) && !b.StartLabLesson(lab, 22), "Not twice at once, and one topic at a time in a laboratory");
            Check(b.CancelLabLesson(lab) && b.Gold == 1200 && lab.LabTopic == 0, "A cancel gives the gold back");
            Check(b.StartLabLesson(lab, 16), "and it begins again");
            double half = Skirmish.LabLessonSeconds / 2.0; for (int i = 0; i < half * b.Rules.TicksPerSecond; i++) b.Advance(1 / b.Rules.TicksPerSecond);
            Check(lab.LabTopic == 16 && lab.LabDone > half * .5 && lab.LabDone < Skirmish.LabLessonSeconds, $"Half way ({lab.LabDone:0.0} s, {OriginalTechRules.Find(b.TreeOf(b.Rules.PlayerSlot), 0, 16)})");
            for (int i = 0; i < 6 * Skirmish.LabLessonSeconds * b.Rules.TicksPerSecond && lab.LabTopic != 0; i++) b.Advance(1 / b.Rules.TicksPerSecond);
            Check(lab.LabTopic == 0 && b.ResearchTree(lab).Single(t => t.Id == 16).Step == Skirmish.ResearchStep.Done && b.Events.Any(e => e.StartsWith("Исследование закончено")), $"The catapult is learned and told ({lab.LabTopic} {lab.LabDone:0.0} {b.ResearchTree(lab).Single(t => t.Id == 16).Step} alive={lab.Alive} lab={Skirmish.IsPlayerLab(lab)} find={OriginalTechRules.Find(b.TreeOf(b.Rules.PlayerSlot), 0, 16)} find80={OriginalTechRules.Find(b.TreeOf(b.Rules.PlayerSlot), 0x80, 16)}, {b.Events.LastOrDefault(e => e.Contains("сслед"))})");

            var factory = b.SpawnForTest(15, home + new Vector2I(10, -8), 0); for (int i = 0; i < 4; i++) b.Advance(1 / b.Rules.TicksPerSecond);
            Check(factory.ConstructionRemaining <= 0 && b.HasFactory(b.Rules.PlayerSlot) && b.ResearchTree(lab).Single(t => t.Id == 22).Step == Skirmish.ResearchStep.Open, "With a factory the stable opens");
            uint had = b.Gold; Check(b.StartLabLesson(lab, 22) && b.Gold == had - Skirmish.LabLessonGold, $"and is paid ({had} -> {b.Gold}, {lab.LabTopic} {lab.Record[0x15]})");
            for (int i = 0; i < 6 * Skirmish.LabLessonSeconds * b.Rules.TicksPerSecond && lab.LabTopic != 0; i++) b.Advance(1 / b.Rules.TicksPerSecond);
            Check(b.ResearchTree(lab).Single(t => t.Id == 22).Step == Skirmish.ResearchStep.Done && OriginalTechRules.Available(b.TreeOf(b.Rules.PlayerSlot), 22), $"The stable may be built ({b.ResearchTree(lab).Single(t => t.Id == 22).Step})");
            Check(b.Journal.Count(e => e.Op == "LabLesson") >= 5 && b.Journal.Count(e => e.Op == "LabLessonCancel") == 1, "The orders are in the journal");
        }
        finally { MapAssets.Current = previous; }
    }
}
