using Godot;
namespace Northwind.Remake;

/// <summary>The levels of the buildings on the command card (docs/remake.md, «Уровни зданий»): the button of the next level, which takes the work back while it goes on, and the improving by itself of the towers.</summary>
public sealed partial class RemakeCommands
{
    public static string Roman(int level) => new('I', level);
    private void AddGrade(List<RemakeCommand> card)
    {
        var b = game.Battle; if (!b.Rules.Grades || Single is not { Alive: true, Team: 0, ConstructionRemaining: <= 0 } house || !Skirmish.Gradable(house)) return;
        if (house.Index02 == 13) card.Add(new(9, "G", house.NoAutoGrade ? "Автоулучшение выключено" : "Автоулучшение включено", null, null, true, !house.NoAutoGrade, Grade: GradeAct.Auto, Why: "Башня улучшается сама, когда хватает запасов. Shift: для всех башен"));
        if (house.Grade >= Skirmish.MaxGrade) return;
        int[] places = [8, 7, 6, 5, 9, 4, 3, 2, 1, 0, 11]; int cell = places.FirstOrDefault(k => card.TrueForAll(c => c.Cell != k), -1);
        if (cell < 0) { cell = 12; card.RemoveAll(c => c.Cell == cell); }   // the full list of the castle: the repair by hand gives way, the one by itself has its own button
        bool busy = house.GradeLeft > 0; string why = busy ? "Щелчок отменяет и возвращает цену" : !b.CanImprove(house) ? "Сначала почините здание" : b.MissingResources(b.GradePrice(house, house.Grade + 1));
        card.Add(new(cell, busy ? "" : Grid[cell].ToString(), busy ? $"Улучшается до уровня {Roman(house.Grade + 1)}" : $"Улучшить до уровня {Roman(house.Grade + 1)}", null, null, busy || why == "", busy, Grade: GradeAct.Improve, Why: why));
    }
    /// <summary>«Перенести» (the wish of the user, 28.12.2026): the building goes to another place for half of its price.</summary>
    private void AddMove(List<RemakeCommand> card)
    {
        var b = game.Battle; if (Single is not { Team: 0 } house || !b.CanMove(house)) return;
        int[] places = [7, 6, 5, 9, 4, 3, 2, 1, 0]; int cell = places.FirstOrDefault(k => card.TrueForAll(c => c.Cell != k), -1); if (cell < 0) { cell = 12; if (card.Exists(c => c.Cell == 12 && c.Grade != GradeAct.None)) cell = 11; card.RemoveAll(c => c.Cell == cell); }
        string why = b.MissingResources(b.MovePrice(house)); card.Add(new(cell, Grid[cell].ToString(), "Перенести", null, null, why == "", game.MovingBuilding == house, Grade: GradeAct.Move, Why: why));
    }
    private bool Do(GradeAct act, bool all)
    {
        if (Single is not { } house) return false; var b = game.Battle; bool done;
        if (act == GradeAct.Move) { if (game.MovingBuilding == house) { game.EndPlacement(); return true; } game.BeginMove(house); ForgetPlacement(); return game.MovingBuilding == house; }
        if (act == GradeAct.Auto)
        {
            bool on = house.NoAutoGrade; done = b.SetAutoGrade(house, on);
            if (all) foreach (var tower in b.Actors.Where(a => a is { Team: 0, Alive: true, Index02: 13 } && a.NoAutoGrade == on).ToList()) b.SetAutoGrade(tower, on);
            return done;
        }
        done = house.GradeLeft > 0 ? b.CancelImprove(house) : b.Improve(house); if (done) game.InterfaceSound(SkirmishMain.OrderSound); return done;
    }
    /// <summary>What the level gives this building, in lines.</summary>
    public static List<string> GradeText(Skirmish b, SkirmishActor a, int level)
    {
        int share = Skirmish.GradeShare(level), tower = Skirmish.TowerShare(level); List<string> lines = a.Index02 switch
        {
            9 => [$"Людей больше на {share} %, а с ними и дани"], 4 => [$"С каждой ноши дерева: {10 + share / 10} (+{share} %)"], 6 => [$"С каждой ноши руды: {100 + share} (+{share} %)"],
            23 => [$"Наём, кузница, наука и улучшения", $"быстрее на {share} % (считается лучшая мельница)"], 24 => [$"Золота с налога больше на {share} %", "(считается лучшая церковь)"],
            3 or 15 or 22 => level == 1 ? ["Очередь: 8 заказов"] : [$"Очередь: {(level == 2 ? 10 : 15)} заказов", $"Готовит по {Math.Min(level, Skirmish.MaxGrade)} бойца сразу"],
            12 => [$"{(a.Smithy ? "Ковка" : "Исследования")} быстрее на {tower} % (вместе с мельницей)"],
            13 when a.TowerKind == TowerKind.Scout => [$"Видит на {Skirmish.ScoutRadius * (100 + tower) / 100} клеток"], 13 => [$"Урон и скорость +{tower} %, дальность +{level}"],
            2 => [$"Стройка быстрее, граница шире на {tower} %", $"Удары слабее на {Skirmish.CastleArmour * level} %, пожары тушатся сами"], _ => [],
        };
        lines.Add($"Прочность +{share} %"); return lines;
    }
    /// <summary>The same in a few words, for a panel that is taken by a queue.</summary>
    public static string GradeWord(SkirmishActor a) => a.Index02 switch
    {
        3 or 15 or 22 => a.Grade switch { 1 => "очередь 8", 2 => "очередь 10, по 2 сразу", _ => "очередь 15, по 3 сразу" },
        2 => $"стройка +{Skirmish.TowerShare(a.Grade)} %", 12 => $"работа +{Skirmish.TowerShare(a.Grade)} %", _ => "",
    };
}
public enum GradeAct { None, Improve, Auto, Move }

/// <summary>The levels in the panel: the picture and the hint of the button, the line under the name.</summary>
public partial class RemakePanel
{
    private void GradePicture(RemakeCommand command, Rect2 r, Color light)
    {
        var house = Selected()[0]; Face(house, r, light); if (house.TowerKind != TowerKind.Plain) TowerPicture(house.TowerKind, r, light); DrawRect(S(r), new Color(0, 0, 0, .3f)); var c = ToScreen(r.GetCenter()); float u = Unit;
        if (command.Grade == GradeAct.Move)
        {
            Vector2[] way = [new(-20, -6), new(3, -6), new(3, -15), new(20, 0), new(3, 15), new(3, 6), new(-20, 6)]; var sign = way.Select(v => c + v * u).ToArray(); DrawPolyline([.. sign, sign[0]], new Color(0, 0, 0, .85f), 5 * u, true); DrawColoredPolygon(sign, Ready * light); return;
        }
        if (command.Grade == GradeAct.Improve || command.Grade == GradeAct.Auto)
        {
            var tone = (command.Grade == GradeAct.Auto && !command.Armed ? new Color("8a7a66") : Ready) * light; Vector2[] arrow = [new(0, -19), new(14, -3), new(6, -3), new(6, 15), new(-6, 15), new(-6, -3), new(-14, -3)];
            float size = command.Grade == GradeAct.Auto ? .62f : 1; var shape = arrow.Select(v => c + v * u * size).ToArray(); DrawPolyline([.. shape, shape[0]], new Color(0, 0, 0, .85f), 5 * u, true); DrawColoredPolygon(shape, tone);
        }
        if (command.Grade == GradeAct.Auto)
        {   // the round arrow of the repair by itself
            float size = 23 * u; var tint = command.Armed ? new Color("8fe05a") : new Color("8a7a66"); DrawArc(c, size, .3f, 5.2f, 32, new Color(0, 0, 0, .7f), 6 * u, true); DrawArc(c, size, .3f, 5.2f, 32, tint, 3 * u, true);
            var tip = c + Vector2.Right.Rotated(5.2f) * size; var along = Vector2.Right.Rotated(5.2f + Mathf.Pi / 2); var across = Vector2.Right.Rotated(5.2f); DrawColoredPolygon([tip + along * 9 * u, tip + across * 7 * u, tip - across * 7 * u], tint); return;
        }
        for (int k = 0; k < Skirmish.MaxGrade; k++) { var pip = new Rect2(r.Position + new Vector2(5 + 13 * k, r.Size.Y - 9), new Vector2(11, 5)); DrawRect(S(pip.Grow(1)), new Color(0, 0, 0, .8f)); DrawRect(S(pip), k < house.Grade ? Ready : Vacant); }
        if (house.GradeLeft > 0) Bar(new Rect2(r.Position.X + 3, r.Position.Y + 22, r.Size.X - 6, 7), (float)game.Battle.GradeWork(house).Share, new Color("e0a63c"));
    }
    private void GradeHint(RemakeCommand command)
    {
        var b = game.Battle; var house = Selected()[0]; bool busy = house.GradeLeft > 0; bool move = command.Grade == GradeAct.Move; List<string> lines = move ? ["Сразу встаёт на новое место за половину цены.", "Уровень, прочность и заказы сохраняются."] : command.Grade == GradeAct.Improve ? RemakeCommands.GradeText(b, house, house.Grade + 1) : [$"Сейчас {(house.NoAutoGrade ? "только по вашему приказу" : "сама, когда хватает запасов")}"];
        bool priced = move || command.Grade == GradeAct.Improve && !busy; float width = Math.Max(400, Math.Max(TextWidth(_bold, command.Label, 21) + 80, lines.Append(command.Why).Max(l => TextWidth(_font, l, 18)) + 32)), height = 44 + 23 * lines.Count + (priced ? 32 : 0) + (command.Why != "" ? 26 : 0);
        var r = new Rect2(Wide - 16 - width, 756 - height, width, height); Box(r, new Color("160a05f0"), Bronze, 2); float x = r.Position.X + 16, y = r.Position.Y + 36;
        Write(command.Label, r.Position + new Vector2(16, 7), 21, Ink, true); if (command.Key != "") Write($"[{command.Key}]", new(r.End.X - 16, r.Position.Y + 7), 21, Dim, false, true);
        foreach (string line in lines) { Write(line, new(x, y), 18, Dim); y += 23; }
        if (priced)
        {
            y += 4; var price = move ? b.MovePrice(house) : b.GradePrice(house, house.Grade + 1);
            foreach (var (icon, value) in new[] { (1, price.First), (2, price.Second), (0, price.Third) })
                if (value > 0) { DrawTextureRectRegion(Picture("campaign_resources"), S(new Rect2(x, y + 2, 34, 19)), new Rect2(icon * 128, 0, 117, 64)); Write(value.ToString(), new(x + 38, y - 1), 19, Ink, true); x += 82; }
            if (!move) Write($"{Skirmish.GradeSeconds(house.Grade + 1) / b.MillSpeed(house.Record[3]):0} с", new(r.End.X - 16, y - 1), 19, Ink, true, true); y += 28;
        }
        if (command.Why != "") Write(command.Why, new(r.Position.X + 16, y), 17, priced ? new Color("ff8f6a") : Dim);
    }
    private string HouseLine(SkirmishActor house) => house.GradeLeft > 0 ? $"до уровня {RemakeCommands.Roman(house.Grade + 1)}: {Math.Ceiling(game.Battle.GradeWork(house).Left):0} с" : house.Grade == 0 ? "постройка" : Occupied(house) && RemakeCommands.GradeWord(house) is { Length: > 0 } word ? $"{RemakeCommands.Roman(house.Grade)}: {word}" : $"уровень {RemakeCommands.Roman(house.Grade)}";
    /// <summary>The panel shows the work of the building and has no room for the lines of its level.</summary>
    private bool Occupied(SkirmishActor house) => house.Smithy ? game.Battle.ForgeWork(house).Queue.Length > 0 : Skirmish.IsPlayerLab(house) ? game.Battle.Researching(house) != null : RallyPoints.Produces(house) && Skirmish.QueueCount(house) > 0 || game.Hud.QueueSlots().Any(s => s != 0xff);
    /// <summary>What the building has from its level (the wish of the user, 27.12.2026); nothing without a level.</summary>
    public List<string> GradeLines(SkirmishActor house)
    {
        if (house is not { Structure: true, Team: 0, Grade: > 0 }) return [];
        var lines = RemakeCommands.GradeText(game.Battle, house, house.Power);
        if (game.Battle.CalmLeft(house) is { } left)   // 01.01.2027: the calm of the last level
            lines.Add(left <= 0 ? "Без повреждений 5 минут: сила уровней IV и V" : $"Без повреждений ещё {Math.Ceiling(left / 60):0} мин: сила уровней IV и V");
        return lines;
    }
    private float DrawGradeLines(SkirmishActor house, Vector2 at, float room)
    {
        float down = 0; foreach (string line in GradeLines(house)) { if (at.Y + down + 20 > InfoRect.End.Y) break; Write(line, at + new Vector2(0, down), Fit(_font, line, 18, room), Ready); down += 23; }
        return down;
    }
    /// <summary>The health as the building bears it: with a level it is tougher.</summary>
    private string HealthText(SkirmishActor a) { int tough = game.Battle.Toughness(a); return $"{Math.Max(0, a.Health) * tough / 100} / {a.MaxHealth * tough / 100}"; }

    // ---- the queue ----
    /// <summary>The place of an order on the panel: a line of five, or two lines of smaller pictures for a longer queue.</summary>
    public Rect2 OrderRect(int slot, int limit)
    {
        if (limit <= 5) return QueueRect(slot); int columns = (limit + 1) / 2; float room = InfoRect.Size.X - TextLeft - 18, step = Math.Min(room / columns, 46);
        return new(InfoRect.Position + new Vector2(TextLeft + slot % columns * step, 82 + slot / columns * 38), new Vector2(step - 4, 34));
    }
    private void DrawOrders(SkirmishActor producer, Vector2 at, float room)
    {
        var b = game.Battle; var orders = b.Orders(producer); int limit = Math.Max(b.QueueLimit(producer), orders.Count); var template = b.TemplateOf(orders[0].Template); int busy = orders.Count(o => o.Share >= 0);
        string head = busy > 1 ? $"Готовятся сразу: {busy}" : busy == 1 ? $"Готовится: {b.TemplateOf(orders.First(o => o.Share >= 0).Template).Name}" : $"В очереди: {template.Name}", missing = busy > 0 ? "" : b.MissingForUnit(template); float share = busy > 0 ? orders.Max(o => o.Share) : 0;
        Write(head, at, Fit(_bold, head, 21, room - 130), Ink, true); Write(limit > 5 ? $"{orders.Count} из {limit}   {share * 100:0} %" : $"{share * 100:0} %", new(at.X + room, at.Y), 21, Dim, false, true); Bar(new Rect2(at + new Vector2(0, 32), new Vector2(room, 10)), share, new Color("e0a63c"));
        if (missing != "") Write(missing, at + new Vector2(0, 46), Fit(_font, missing, 17, room), new Color("ff8f6a"));
        for (int k = 0; k < limit; k++)
        {
            var r = OrderRect(k, limit); bool has = k < orders.Count, over = has && r.HasPoint(Mouse); if (has) Kind(orders[k].Template, r); else DrawRect(S(r), new Color(CellBack, .5f));
            Box(r, Colors.Transparent, over ? Gold : has ? Bronze : Edge); if (has && busy > 1 && orders[k].Share >= 0) Bar(new Rect2(r.Position.X + 2, r.End.Y - 7, r.Size.X - 4, 5), orders[k].Share, new Color("e0a63c"));
            if (over) Write("×", new(r.End.X - 5, r.Position.Y - 4), 24, new Color("ff8f6a"), true, true, true);
        }
    }
    private bool PressOrder(SkirmishActor producer, Vector2 p)
    {
        var orders = game.Battle.Orders(producer); int limit = Math.Max(game.Battle.QueueLimit(producer), orders.Count);
        for (int k = 0; k < orders.Count; k++) if (OrderRect(k, limit).HasPoint(p)) { overlay.Producers.Cancel(producer, orders[k].Place); return true; }
        return false;
    }
}
