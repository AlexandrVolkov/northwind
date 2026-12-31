using Godot;
namespace Northwind.Remake;

public sealed partial class RemakeCommands
{
    private static readonly Dictionary<byte, (string Title, string Closed, string Opens)> Topics = new()
    {
        [16] = ("Катапульта", "", "Завод делает катапульты и башни с катапультой"),
        [22] = ("Конюшня", "Сначала нужны фермы на 40 жителей", "Конюшня и всадники, затем мельница и церковь"),
        [26] = ("Баллиста", "Сначала найдите медвежьи жилы", "Завод делает баллисты и башни с баллистой"),
    };
    public static string Opens(byte topic) => Topics[topic].Opens;
    public static string Title(byte topic) => Topics[topic].Title;
    /// <summary>The tree of the laboratory: what is learned, what goes on, what may be chosen and what is still closed.</summary>
    private void AddResearch(List<RemakeCommand> card)
    {
        if (Single is not { } lab || !Skirmish.IsPlayerLab(lab) || !game.Battle.Rules.ChooseResearch) return; int cell = 1;
        if (game.Battle.LabLessons && lab.Record[0x15] == 0) { AddLabLessons(card, lab); return; }   // 31.12
        foreach (var (id, step, cost) in game.Battle.ResearchTree(lab))
        {
            var (title, closed, _) = Topics[id]; uint left = Skirmish.StillToPay(lab, id, cost);
            bool slow = step == Skirmish.ResearchStep.Running && game.Battle.QuickLab && lab.Record[0x23] < Skirmish.FullLabRate;
            string label = step switch { Skirmish.ResearchStep.Done => $"{title}: изучено", Skirmish.ResearchStep.Running => $"{title}: идёт исследование", _ => $"Исследовать: {title}" };
            string why = step switch { Skirmish.ResearchStep.Closed => closed, Skirmish.ResearchStep.Running => slow ? "Идёт медленно, щелчок ускорит" : LabTime(lab), Skirmish.ResearchStep.Open => left < cost ? $"Осталось заплатить: {left} золота из {cost}" : $"{cost} золота, понемногу", _ => "" };
            card.Add(new(cell, Grid[cell++].ToString(), label, null, null, step == Skirmish.ResearchStep.Open || slow, step == Skirmish.ResearchStep.Running, Research: id, Why: why));
        }
        if (!game.Battle.QuickLab) return; int staff = lab.Record[0x22]; bool full = lab.Record[0x23] >= Skirmish.FullLabRate;
        card.Add(new(0, "Q", full ? "Работа в полную силу" : "Работа медленная", null, null, true, full, Act: UnitAct.LabPace, Why: full ? "Щелчок: медленно, в 10 раз реже тратить золото" : "Щелчок: в полную силу"));
        card.Add(new(5, "A", $"Добавить работника: {staff} из {Skirmish.MostLabStaff}", null, null, staff < Skirmish.MostLabStaff && game.Battle.FreePeople > 0, false, Act: UnitAct.LabMore, Why: staff >= Skirmish.MostLabStaff ? "Больше работников не поместится" : game.Battle.FreePeople == 0 ? "Нет свободных людей" : "Каждый ускоряет исследование, золото тратится быстрее"));
        card.Add(new(6, "S", $"Отпустить работника: {staff} из {Skirmish.MostLabStaff}", null, null, staff > 1, false, Act: UnitAct.LabLess, Why: staff > 1 ? "Человек вернётся в свободные" : "Один работник остаётся всегда"));
    }
    /// <summary>31.12 (Alexandr: «пусть будет как с умениями в кузнице»): a topic is paid at once and learned in its time; a click on the one being learned breaks it off.</summary>
    private void AddLabLessons(List<RemakeCommand> card, SkirmishActor lab)
    {
        int cell = 1; var b = game.Battle;
        foreach (var (id, step, cost) in b.ResearchTree(lab))
        {
            var (title, closed, opens) = Topics[id]; if (id == 22) closed = "Сначала постройте завод";
            string label = step switch { Skirmish.ResearchStep.Done => $"{title}: изучено", Skirmish.ResearchStep.Running => $"{title}: изучается, нажмите для отмены", _ => $"Исследовать: {title}" };
            string why = step switch
            {
                Skirmish.ResearchStep.Done => "", Skirmish.ResearchStep.Running => LabLessonTime(lab), Skirmish.ResearchStep.Closed => closed,
                _ => Skirmish.LabTopicOf(lab) != null ? "Здесь уже идёт исследование" : b.LabLearning(id) ? "Уже изучается" : b.MissingResources(new ResourceQuad(0, 0, Skirmish.LabLessonGold, 0)),
            };
            bool open = step == Skirmish.ResearchStep.Open && why == "";
            if (open) why = $"{Skirmish.LabLessonGold} золота сразу, {Skirmish.LabLessonSeconds} с. {opens}";
            card.Add(new(cell, Grid[cell++].ToString(), label, null, null, open || step == Skirmish.ResearchStep.Running, step == Skirmish.ResearchStep.Running, Research: id, Why: why));
        }
    }
    /// <summary>What is left of the lesson of the laboratory, in words.</summary>
    public string LabLessonTime(SkirmishActor lab)
    {
        double speed = game.Battle.Rules.Grades ? game.Battle.WorkSpeed(lab) : 1; double seconds = Math.Max(0, (Skirmish.LabLessonSeconds - lab.LabDone) / Math.Max(.01, speed));
        return seconds < 60 ? $"осталось {Math.Ceiling(seconds):0} с" : $"осталось {(int)seconds / 60} мин {(int)seconds % 60:00} с";
    }
    private bool SetLab(UnitAct act)
    {
        if (Single is not { } lab || !(act == UnitAct.LabPace ? game.Battle.SetLabPace(lab, lab.Record[0x23] < Skirmish.FullLabRate) : game.Battle.StaffLab(lab, act == UnitAct.LabMore ? 1 : -1))) return false;
        game.InterfaceSound(SkirmishMain.OrderSound); return true;
    }
    /// <summary>What is left of the running research, in words.</summary>
    public string LabTime(SkirmishActor lab)
    {
        if (game.Battle.Researching(lab) is not { } now) return "";
        if (game.Battle.Gold < 10u * lab.Record[0x22]) return "Нет золота, исследование стоит";
        return game.Battle.LabSeconds(lab, now.Remaining) is not { } seconds ? "Исследование стоит" : seconds < 60 ? $"осталось {Math.Ceiling(seconds):0} с" : $"осталось {(int)seconds / 60} мин {(int)seconds % 60:00} с";
    }
}

/// <summary>What the panel tells about the chosen one, the one under the pointer and the marks of the small map.</summary>
public partial class RemakePanel
{
    private void ResearchPicture(RemakeCommand command, byte topic, Rect2 r, Color light)
    {
        bool done = command is { Enabled: false, Armed: false, Why: "" }; Kind(topic, r, done || command.Armed ? Colors.White : light);
        if (command.Armed && game.Battle.LabLessons && game.Battle.Find(game.Selection.Single()) is { LabTopic: > 0 } lab)   // 31.12: the lesson's bar, as that of a skill
            Bar(new Rect2(r.Position.X + 3, r.End.Y - 9, r.Size.X - 6, 6), (float)(lab.LabDone / Skirmish.LabLessonSeconds), new Color("e0a63c"));
        if (!done) return;
        var c = ToScreen(r.End - new Vector2(18, 16)); float u = Unit; Vector2[] tick = [c + new Vector2(-9, 0) * u, c + new Vector2(-3, 7) * u, c + new Vector2(9, -8) * u]; DrawPolyline(tick, new Color(0, 0, 0, .85f), 8 * u, true); DrawPolyline(tick, new Color("8fe05a"), 4 * u, true);
    }
    private void DrawResearch(SkirmishActor lab, Vector2 at, float room)
    {
        if (game.Battle.LabLessons && lab.Record[0x15] == 0) { DrawLabLesson(lab, at, room); return; }   // 31.12
        var tree = game.Battle.ResearchTree(lab); var now = tree.FirstOrDefault(t => t.Step == Skirmish.ResearchStep.Running);
        if (now.Cost == 0)
        {
            Write("Лаборатория", at, 26, Ink, true); string idle = tree.Count > 0 && tree.All(t => t.Step == Skirmish.ResearchStep.Done) ? "Всё изучено" : "Изучать пока нечего"; Write(idle, at + new Vector2(0, 34), 19, Dim); DrawGradeLines(lab, at + new Vector2(0, 62), room); return;
        }
        uint left = game.Battle.Researching(lab)!.Value.Remaining; float share = Math.Clamp(1 - (float)left / now.Cost, 0, 1); string head = game.Battle.Researching(lab)!.Value.Text;
        Write(head, at, Fit(_bold, head, 21, room - 60), Ink, true); Write($"{share * 100:0} %", new(at.X + room, at.Y), 21, Dim, false, true); Bar(new Rect2(at + new Vector2(0, 32), new Vector2(room, 10)), share, new Color("e0a63c"));
        string opens = RemakeCommands.Opens(now.Id); Write(opens, at + new Vector2(0, 50), Fit(_font, opens, 18, room), Dim); bool halt = game.Battle.Gold < 10u * lab.Record[0x22]; string pay = halt ? "Нет золота, исследование стоит" : $"Осталось заплатить: {left} золота, {Commands.LabTime(lab)}";
        Write(pay, at + new Vector2(0, 76), Fit(_font, pay, 18, room), halt ? new Color("ff8f6a") : Ink); string more = game.Battle.QuickLab && lab.Record[0x23] < Skirmish.FullLabRate ? "Идёт медленно. Щёлкните исследование справа, чтобы ускорить" : tree.Any(t => t.Step == Skirmish.ResearchStep.Open) ? "Другое исследование: кнопки справа, оплаченное не пропадёт" : "";
        if (more != "") Write(more, at + new Vector2(0, 102), Fit(_font, more, 17, room), Dim);
    }

    private void DrawLabLesson(SkirmishActor lab, Vector2 at, float room)
    {
        if (Skirmish.LabTopicOf(lab) is not { } topic)
        {
            var tree = game.Battle.ResearchTree(lab); bool all = tree.Count > 0 && tree.All(t => t.Step == Skirmish.ResearchStep.Done);
            Write("Лаборатория", at, 26, Ink, true); Write(all ? "Всё изучено" : tree.Any(t => t.Step == Skirmish.ResearchStep.Open) ? $"Выберите исследование: {Skirmish.LabLessonGold} золота, {Skirmish.LabLessonSeconds} с" : "Изучать пока нечего", at + new Vector2(0, 34), 19, Dim);
            return;
        }
        float share = Math.Clamp((float)(lab.LabDone / Skirmish.LabLessonSeconds), 0, 1); string head = $"Исследуется: {RemakeCommands.Title(topic)}";
        Write(head, at, Fit(_bold, head, 21, room - 60), Ink, true); Write($"{share * 100:0} %", new(at.X + room, at.Y), 21, Dim, false, true); Bar(new Rect2(at + new Vector2(0, 32), new Vector2(room, 10)), share, new Color("e0a63c"));
        string opens = RemakeCommands.Opens(topic); Write(opens, at + new Vector2(0, 50), Fit(_font, opens, 18, room), Dim);
        string left = Commands.LabLessonTime(lab); Write(left, at + new Vector2(0, 76), Fit(_font, left, 18, room), Ink);
    }
    /// <summary>The lines beside the pointer for the unit under it; none over the panel, over the own people (but what an improved building has from its level) or while a building is placed.</summary>
    public List<(string Text, bool Main)> TipLines()
    {
        var lines = new List<(string, bool)>(); if (!RemakeSettings.On("tips") || !overlay.MapActive || overlay.WindowOpen || game.PlacingBuilding) return lines;
        var point = GetViewport().GetMousePosition(); if (TipAt is null && (Covers(point) || !game.MapScreenRect.HasPoint(point))) return lines;
        var under = game.Pick(TipAt ?? game.GetGlobalMousePosition());
        if (under is { Alive: true } && GradeLines(under) is { Count: > 0 } level) { lines.Add(($"{under.Title}, уровень {RemakeCommands.Roman(under.Grade)}", true)); lines.AddRange(level.Select(l => (l, false))); return lines; }
        if (under is not { Team: not 0, Alive: true } found || found.Parameters.Length < 0x76 || Skirmish.IsHidden(found) || found.Scenery && !Skirmish.IsMageUnit(found)) return lines;
        if (game.Battle.IsLocalLegend(found)) // C167: identity comes from the actor, never from participant 5.
        {
            lines.Add((found.Title, true)); lines.Add((Skirmish.LocalLegendStatus, false));
            lines.Add(($"Здоровье {found.Health} из {found.MaxHealth}", false)); lines.Add((Fighter.Line(found, game.Battle), false));
            if (game.Battle.LegendStory(found) is { } story) lines.AddRange(Wrap(story, 18, Math.Min(560, Wide - 48)).Select(line => (line, false)));
            if (overlay.RightClick(found) is { Text: not "" } action) lines.Add((action.Text, true));
            return lines;
        }
        lines.Add((game.Hud.Leader(found)?.Name ?? found.Title, true)); lines.Add(($"Здоровье {found.Health * game.Battle.Toughness(found) / 100} из {found.MaxHealth * game.Battle.Toughness(found) / 100}{(found.Grade > 0 ? $", уровень {RemakeCommands.Roman(found.Grade)}" : "")}", false)); lines.Add((Fighter.Line(found), false));
        var own = game.Selection.Select(game.Battle.Find).OfType<SkirmishActor>().Where(a => a is { Team: 0, Alive: true, Structure: false, Worker: false }).ToList(); if (own.Count == 0) return lines;
        int? blows = Fighter.Blows(own, found, game.Battle); string about = blows != null && Fighter.Roughly(own, found, game.Battle) ? "примерно " : "";
        lines.Add((blows is not { } n ? "Выбранным его не пробить" : own.Count == 1 ? $"{own[0].Title}: упадёт {about}за {Fighter.Count(n, "удар", "удара", "ударов")}" : $"Отряд из {own.Count}: упадёт {about}за {(n == 1 ? "один общий удар" : Fighter.Count(n, "общий удар", "общих удара", "общих ударов"))}", true));
        if (overlay.RightClick(found) is { Text: not "" } click) lines.Add((click.Either ? $"{click.Text}   ({KeySettings.Name("swap")}: {(overlay.Smash ? "захватить" : "сломать")})" : click.Text, true));
        return lines;
    }
    /// <summary>Tests: a point of the world in place of the pointer.</summary>
    public Vector2? TipAt { get; set; }
    private void DrawTip()
    {
        var lines = TipLines(); if (lines.Count == 0) return; float wide = lines.Max(l => TextWidth(l.Main ? _bold : _font, l.Text, 18)) + 24; var at = ToLayout(TipAt is { } world ? game.GetCanvasTransform() * world : GetViewport().GetMousePosition()) + new Vector2(26, 22);
        var r = new Rect2(Math.Min(at.X, Wide - wide - 12), Math.Min(at.Y, 700 - lines.Count * 24), wide, lines.Count * 24 + 12); Box(r, new Color("160a05e6"), Bronze, 1.5f);
        for (int k = 0; k < lines.Count; k++) Write(lines[k].Text, r.Position + new Vector2(12, 5 + k * 24), 18, k == 0 ? Ink : lines[k].Main ? Gold : Dim, lines[k].Main);
    }

    private void DrawLands(Rect2 map, Vector2 world)
    {
        if (RemakeSettings.On("land")) foreach (var land in overlay.Lands.Lands()) DrawRect(new Rect2(map.Position + (Vector2)land.Cells.Position * 32 / world * map.Size, (Vector2)land.Cells.Size * 32 / world * map.Size), new Color(RemakeOverlay.LandTone(land), .8f), false, Math.Max(1, 1.5f * Unit));
    }
    private void DrawMarks(Rect2 map, Vector2 world)
    {
        float u = Unit; var dark = new Color(0, 0, 0, .9f);
        foreach (var mark in overlay.Marks.Marks)
        {
            var c = map.Position + ((Vector2)mark.Cell * 32 + Vector2.One * 16) / world * map.Size;
            switch (mark.Kind)
            {
                case MapMarks.Kind.Chest: DrawRect(new Rect2(c - new Vector2(5, 4) * u, new Vector2(10, 8) * u), dark); DrawRect(new Rect2(c - new Vector2(4, 3) * u, new Vector2(8, 6) * u), Gold); DrawRect(new Rect2(c - new Vector2(4, .5f) * u, new Vector2(8, 1.2f) * u), dark); break;
                case MapMarks.Kind.Thing: Diamond(c, 6 * u, dark); Diamond(c, 4.4f * u, new Color("7fe0ff")); break;
                case MapMarks.Kind.Hermit: DrawCircle(c, 5.5f * u, dark, true, -1, true); DrawCircle(c, 4.2f * u, new Color("d9a2ff"), true, -1, true); DrawCircle(c, 1.6f * u, dark, true, -1, true); break;
                case MapMarks.Kind.March: Diamond(c, 7.5f * u, dark); Diamond(c, 5.6f * u, mark.Direction > 0 ? RemakeSettings.Bad : RemakeSettings.Warn); DrawCircle(c, 2 * u, dark, true, -1, true); break;   // G190
                default:
                    Vector2 way = mark.Direction switch { 0 => Vector2.Up, 4 => Vector2.Down, 2 => Vector2.Right, _ => Vector2.Left }, side = way.Orthogonal(); c = c.Clamp(map.Position, map.End) - way * 9 * u;
                    foreach (var (grow, tone) in new[] { (2f, dark), (0f, Colors.White) }) DrawColoredPolygon([c + way * (8 + grow * 1.4f) * u, c + (side * (6.5f + grow) - way * (3 + grow)) * u, c - (side * (6.5f + grow) + way * (3 + grow)) * u], tone);
                    break;
            }
        }
        void Diamond(Vector2 c, float size, Color tone) => DrawColoredPolygon([c + Vector2.Up * size, c + Vector2.Right * size, c + Vector2.Down * size, c + Vector2.Left * size], tone);
    }
}
