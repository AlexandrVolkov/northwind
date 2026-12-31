using Godot;
namespace Northwind.Remake;

/// <summary>The strip at the left edge (№ 63): what is being built, trained, learned and forged, and which of these buildings stands idle. A click chooses the building and shows it.</summary>
public partial class RemakePanel
{
    /// <summary>One building of the strip. <paramref name="Queue"/>: how many orders stand in it. <paramref name="Stuck"/>: the stores have no more for the work.</summary>
    public sealed record Work(SkirmishActor Building, string Text, float Share, int Queue, bool Idle, bool Stuck);
    private const int StripRows = 6, StripMost = 3 * StripRows;   // six of them stand above the button of the gates, more columns to the right
    public Rect2 WorkRect(int place) => new(8 + place / StripRows * 72, 428 - place % StripRows * 44, 66, 40);
    private static int Order(SkirmishActor a) => a.ConstructionRemaining > 0 ? 9 : a.Smithy ? 6 : a.Source.TemplateName switch { "Казарма" => 1, "Конюшня" => 2, "Завод" => 3, "Замок" => 4, _ => 5 };
    public List<Work> Works()
    {
        var b = game.Battle;
        if (!b.HasPlayer || !RemakeSettings.On("strip")) return [];
        var list = new List<Work>();
        var ownBuildings = new List<SkirmishActor>();
        var actors = b.Actors;
        for (int i = 0; i < actors.Count; i++) { var a = actors[i]; if (a.Team == 0 && a.Alive && a.Structure) ownBuildings.Add(a); }
        ownBuildings.Sort(static (x, y) => { int c = Order(x).CompareTo(Order(y)); return c != 0 ? c : x.Id.CompareTo(y.Id); });
        for (int i = 0; i < ownBuildings.Count; i++)
        {
            var a = ownBuildings[i];
            if (list.Count == StripMost) break;
            if (a.ConstructionRemaining > 0) { list.Add(new(a, $"строится, ещё {Math.Ceiling(a.ConstructionRemaining):0} с", 1 - (float)(a.ConstructionRemaining / Math.Max(1, a.ConstructionDuration)), 0, false, false)); continue; }
            if (Skirmish.IsSmithy(a))
            {
                var (queue, done, whole) = b.ForgeWork(a); list.Add(queue.Length == 0 ? new(a, "без дела", 0, 0, true, false) : new(a, $"куётся {RemakeCommands.LevelName(queue[0], b.UpgradeLevel(a.Record[3], queue[0]) + 1)}", (float)(done / Math.Max(1, whole)), queue.Length, false, false));
            }
            else if (RallyPoints.Produces(a))
            {
                var row = a.Record.AsSpan(0x22, 5).ToArray().Where(t => t != 0xff).ToArray(); if (row.Length == 0) { list.Add(new(a, "без дела", 0, 0, true, false)); continue; }
                var made = b.TemplateOf(row[0]); bool stuck = a.Record[0x15] == 0 && b.MissingForUnit(made) != ""; list.Add(new(a, stuck ? $"{made.Name}: {b.MissingResources(made)}" : $"готовится {made.Name}", a.Record[0x15] == 0 ? 0 : Math.Min(1, (float)a.Record[0x27] / Math.Max(1, (int)made.InitialCondition)), b.Orders(a).Count, false, stuck));
            }
            else if (Skirmish.IsPlayerLab(a))
            {
                if (Skirmish.LabTopicOf(a) is { } lesson) { list.Add(new(a, $"изучается {RemakeCommands.Title(lesson)}", (float)Math.Min(1, a.LabDone / Skirmish.LabLessonSeconds), 1, false, false)); continue; }   // 31.12
                if (b.Researching(a) is not { } topic) { list.Add(new(a, b.ResearchTree(a).Any(t => t.Step == Skirmish.ResearchStep.Open) ? "без дела" : "пока нечего изучать", 0, 0, b.ResearchTree(a).Any(t => t.Step == Skirmish.ResearchStep.Open), false)); continue; }
                uint cost = b.ResearchTree(a).FirstOrDefault(t => t.Id == a.Record[0x28]).Cost; list.Add(new(a, topic.Text, cost == 0 ? 0 : 1 - Math.Min(1, (float)topic.Remaining / cost), 1, false, false));
            }
        }
        // A house that rises to the next level is not idle.
        for (int i = 0; i < ownBuildings.Count; i++)
        {
            var a = ownBuildings[i];
            if (a.GradeLeft <= 0) continue;
            var (left, share) = b.GradeWork(a); var work = new Work(a, $"улучшается до уровня {a.Grade + 1}, ещё {Math.Ceiling(left):0} с", (float)share, 0, false, false); int k = list.FindIndex(w => w.Building == a);
            if (k < 0 && list.Count < StripMost) list.Add(work); else if (k >= 0 && list[k].Queue == 0) list[k] = work;
        }
        return list;
    }
    private int WorkAt(Vector2 p) => p.X > 300 || p.Y < 190 || p.Y > 470 ? -1 : Works().Select((_, k) => k).FirstOrDefault(k => WorkRect(k).HasPoint(p), -1);
    private bool PressWork(Vector2 p)
    {
        int at = WorkAt(p); if (at < 0) return false; var building = Works()[at].Building; game.CancelOrder(); game.SelectOne(building.Id); game.FocusWorld(building.Position); return true;
    }
    private void DrawWorks()
    {
        if (!overlay.MapActive || overlay.WindowOpen) return; var works = Works(); int over = -1;
        for (int k = 0; k < works.Count; k++)
        {
            var (building, _, share, queue, idle, stuck) = works[k]; var r = WorkRect(k); if (r.HasPoint(Mouse)) over = k; bool raised = building.ConstructionRemaining > 0;
            Face(building, r, idle ? new Color(.42f, .42f, .46f) : raised ? new Color(.75f, .68f, .55f) : null); Box(r, Colors.Transparent, over == k || game.Selection.Contains(building.Id) ? Gold : stuck ? RemakeSettings.Bad : idle ? new Color("c9a877") : Bronze, idle || stuck || over == k ? 2.5f : 2);
            if (idle) { Write("ждёт", new(r.GetCenter().X - TextWidth(_bold, "ждёт", 18) / 2, r.Position.Y + 8), 18, new Color("ffd9a0"), true, false, true); continue; }
            Bar(new Rect2(r.Position.X + 3, r.End.Y - 9, r.Size.X - 6, 7), share, stuck ? RemakeSettings.Bad : raised ? new Color("7fb8e0") : new Color("e0a63c")); if (queue > 1) Write(queue.ToString(), new(r.End.X - 4, r.Position.Y - 2), 18, Ink, true, true, true);
        }
        if (over < 0) return; var work = works[over]; string text = $"{work.Building.Title}: {work.Text}"; var place = WorkRect(over); float left = WorkRect(works.Count - 1).End.X + 8, wide = TextWidth(_font, text, 19) + 24;
        var hint = new Rect2(left, place.Position.Y + 4, wide, 32); Box(hint, new Color("160a05f0"), Bronze, 2); Write(text, hint.Position + new Vector2(12, 3), 19, work.Stuck ? new Color("ff8f6a") : Ink);
    }
}
