namespace Northwind;

public sealed partial class SkirmishActor
{
    /// <summary>31.12: the topic the laboratory learns as a lesson (<see cref="Skirmish.LabLessons"/>), 0: none, and the seconds that have passed.</summary>
    [field: ImageDefault] internal byte LabTopic { get; set; }
    [field: ImageDefault] public double LabDone { get; internal set; }
}

/// <summary>NOT the original, never on in the port (docs/tech.md, «Исследования как умения», 31.12, Alexandr: «пусть будет как с умениями в кузнице»): the player's laboratory
/// learns a topic like a house a skill. He pays its gold at once, the lesson takes <see cref="LabLessonSeconds"/>, a click on it breaks it off and gives the gold back.
/// The stable opens once a factory stands (in place of the farms for 40 of the tree), the catapult and the ballista keep the conditions of the tree (the ballista: the bears).
/// The AI's laboratories go on as in the original (CCCB). An order of the journal, so that a mission begun before it gets it too.</summary>
public sealed partial class Skirmish
{
    public const uint LabLessonGold = 500;
    public const int LabLessonSeconds = 60;
    public static readonly byte[] LabTopics = [16, 22, 26];
    [field: ImageDefault] public bool LabLessons { get; private set; }
    public void TakeLabLessons() { if (LabLessons || _lessonsOffForTest) return; LogOrder("LabLessons", null); LabLessons = true; }
    /// <summary>Tests: a world of before 31.12, whose laboratory still pays as the original's.</summary>
    internal void LabLessonsForTest(bool on) { LabLessons = on; _lessonsOffForTest = !on; }
    [ImageSkip] private bool _lessonsOffForTest;
    /// <summary>A factory of the people stands built (ARMY__02 template 15).</summary>
    public bool HasFactory(int owner) => Actors.Any(a => a is { Alive: true, Structure: true } && a.Record[3] == owner && a.ConstructionRemaining <= 0 && (a.Source.TemplateFile, a.Source.TemplateIndex) is ("ARMY__02.DAT", 15));
    /// <summary>The topic may be learned now as a lesson: not learned yet and its condition met.</summary>
    private bool LabTopicOpen(byte[] tree, byte id) => OriginalTechRules.Find(tree, 0, id) is >= 0 and var at && (id == 22 ? HasFactory(Rules.PlayerSlot) : tree[at + 2] == 0);
    public static byte? LabTopicOf(SkirmishActor lab) => lab.LabTopic == 0 ? null : lab.LabTopic;
    public bool LabLearning(byte id) => Actors.Any(a => a.Alive && a.LabTopic == id);
    public bool StartLabLesson(SkirmishActor lab, byte id)
    {
        LogOrder("LabLesson", [lab.Id], id);
        if (Paused || Outcome != "" || !LabLessons || !IsPlayerLab(lab) || lab.LabTopic != 0 || lab.Record[0x15] != 0 || !LabTopics.Contains(id) || LabLearning(id)) return false;
        var tree = TreeOf(Rules.PlayerSlot); if (tree.Length == 0 || !LabTopicOpen(tree, id)) return false;
        var price = new ResourceQuad(0, 0, LabLessonGold, 0); var payment = OriginalConstructionRules.TryDebitUpfront(Resources, price);
        if (!payment.Accepted) { Log(MissingResources(price)); return false; }
        Book(LedgerKind.Research, lab.Record[3], Resources, payment.Balances); SetResources(payment.Balances);
        lab.LabTopic = id; lab.LabDone = 0; Log($"Исследование начато: {TechText(OriginalTechRules.Find(tree, 0, id))}."); return true;
    }
    public bool CancelLabLesson(SkirmishActor lab)
    {
        LogOrder("LabLessonCancel", [lab.Id]); if (Paused || Outcome != "" || lab.Team != 0 || lab.LabTopic == 0) return false;
        var back = Resources with { Third = Resources.Third + LabLessonGold }; Book(LedgerKind.Research, lab.Record[3], Resources, back); SetResources(back); lab.LabTopic = 0; lab.LabDone = 0; return true;
    }
    /// <summary>The lessons of the laboratories go on; one that has fallen or been taken learns no longer.</summary>
    private void StepLabLessons(double dt)
    {
        if (!LabLessons) return;
        for (int i = 0; i < Actors.Count; i++)
        {
            var lab = Actors[i]; if (lab.LabTopic == 0) continue; if (!IsPlayerLab(lab)) { lab.LabTopic = 0; continue; }
            lab.LabDone += dt * (Rules.Grades ? WorkSpeed(lab) : 1); if (lab.LabDone < LabLessonSeconds && !Cheat(SkirmishCheats.FastUnits)) continue;
            byte id = lab.LabTopic; lab.LabTopic = 0; lab.LabDone = 0; var tree = TreeOf(Rules.PlayerSlot); int at = OriginalTechRules.Find(tree, 0, id); if (at < 0) continue;
            // The stable leaves the farms of the tree behind: its record has to open the house (A673 asks +2 = 0).
            string text = TechText(at); tree[at + 2] = 0; OriginalTechRules.Complete(tree, 0, id); ClearBehindLab(lab); Log($"Исследование закончено: {text}.");
        }
    }
    /// <summary>The state of a topic as a lesson, for <see cref="ResearchTree"/>.</summary>
    private ResearchStep LabLessonStep(SkirmishActor lab, byte[] tree, byte id) => lab.LabTopic == id ? ResearchStep.Running : LabTopicOpen(tree, id) ? ResearchStep.Open : ResearchStep.Closed;
}
