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
    /// <summary>The tree of the laboratory: what is learned, what goes on, what may be chosen and what is still closed.</summary>
    private void AddResearch(List<RemakeCommand> card)
    {
        if (Single is not { } lab || !Skirmish.IsPlayerLab(lab) || !game.Battle.Rules.ChooseResearch) return; int cell = 1;
        foreach (var (id, step, cost) in game.Battle.ResearchTree(lab))
        {
            var (title, closed, _) = Topics[id]; uint left = Skirmish.StillToPay(lab, id, cost);
            string label = step switch { Skirmish.ResearchStep.Done => $"{title}: изучено", Skirmish.ResearchStep.Running => $"{title}: идёт исследование", _ => $"Исследовать: {title}" };
            card.Add(new(cell, Grid[cell++].ToString(), label, null, null, step == Skirmish.ResearchStep.Open, step == Skirmish.ResearchStep.Running, Research: id, Why: step == Skirmish.ResearchStep.Closed ? closed : step != Skirmish.ResearchStep.Open ? "" : left < cost ? $"Осталось заплатить: {left} золота из {cost}" : $"{cost} золота, понемногу"));
        }
    }
}

/// <summary>What the panel tells about the chosen one, the one under the pointer and the marks of the small map.</summary>
public partial class RemakePanel
{
    private void ResearchPicture(RemakeCommand command, byte topic, Rect2 r, Color light)
    {
        bool done = command is { Enabled: false, Armed: false, Why: "" }; Kind(topic, r, done || command.Armed ? Colors.White : light); if (!done) return;
        var c = ToScreen(r.End - new Vector2(18, 16)); float u = Unit; Vector2[] tick = [c + new Vector2(-9, 0) * u, c + new Vector2(-3, 7) * u, c + new Vector2(9, -8) * u]; DrawPolyline(tick, new Color(0, 0, 0, .85f), 8 * u, true); DrawPolyline(tick, new Color("8fe05a"), 4 * u, true);
    }
    private void DrawResearch(SkirmishActor lab, Vector2 at, float room)
    {
        var tree = game.Battle.ResearchTree(lab); var now = tree.FirstOrDefault(t => t.Step == Skirmish.ResearchStep.Running);
        if (now.Cost == 0)
        {
            Write("Лаборатория", at, 26, Ink, true); string idle = tree.Count > 0 && tree.All(t => t.Step == Skirmish.ResearchStep.Done) ? "Всё изучено" : "Изучать пока нечего"; Write(idle, at + new Vector2(0, 34), 19, Dim); return;
        }
        uint left = game.Battle.Researching(lab)!.Value.Remaining; float share = Math.Clamp(1 - (float)left / now.Cost, 0, 1); string head = game.Battle.Researching(lab)!.Value.Text;
        Write(head, at, Fit(_bold, head, 21, room - 60), Ink, true); Write($"{share * 100:0} %", new(at.X + room, at.Y), 21, Dim, false, true); Bar(new Rect2(at + new Vector2(0, 32), new Vector2(room, 10)), share, new Color("e0a63c"));
        string opens = RemakeCommands.Opens(now.Id); Write(opens, at + new Vector2(0, 50), Fit(_font, opens, 18, room), Dim); string pay = game.Battle.Gold == 0 ? "Нет золота, исследование стоит" : $"Осталось заплатить: {left} золота";
        Write(pay, at + new Vector2(0, 76), Fit(_font, pay, 18, room), game.Battle.Gold == 0 ? new Color("ff8f6a") : Ink); if (tree.Any(t => t.Step == Skirmish.ResearchStep.Open)) { const string choose = "Другое исследование: кнопки справа, оплаченное не пропадёт"; Write(choose, at + new Vector2(0, 102), Fit(_font, choose, 17, room), Dim); }
    }

    /// <summary>The lines beside the pointer for the unit under it; none over the panel, over the own people or while a building is placed.</summary>
    public List<(string Text, bool Main)> TipLines()
    {
        var lines = new List<(string, bool)>(); if (!RemakeSettings.On("tips") || !overlay.MapActive || overlay.WindowOpen || game.PlacingBuilding) return lines;
        var point = GetViewport().GetMousePosition(); if (TipAt is null && (Covers(point) || !game.MapScreenRect.HasPoint(point))) return lines;
        if (game.Pick(TipAt ?? game.GetGlobalMousePosition()) is not { Team: not 0, Alive: true } found || found.Parameters.Length < 0x76 || Skirmish.IsHidden(found) || found.Scenery && !Skirmish.IsMageUnit(found)) return lines;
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
                default:
                    Vector2 way = mark.Direction switch { 0 => Vector2.Up, 4 => Vector2.Down, 2 => Vector2.Right, _ => Vector2.Left }, side = way.Orthogonal(); c = c.Clamp(map.Position, map.End) - way * 9 * u;
                    foreach (var (grow, tone) in new[] { (2f, dark), (0f, Colors.White) }) DrawColoredPolygon([c + way * (8 + grow * 1.4f) * u, c + (side * (6.5f + grow) - way * (3 + grow)) * u, c - (side * (6.5f + grow) + way * (3 + grow)) * u], tone);
                    break;
            }
        }
        void Diamond(Vector2 c, float size, Color tone) => DrawColoredPolygon([c + Vector2.Up * size, c + Vector2.Right * size, c + Vector2.Down * size, c + Vector2.Left * size], tone);
    }
}
