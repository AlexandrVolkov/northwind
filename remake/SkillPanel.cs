using Godot;
namespace Northwind.Remake;

/// <summary>The skills in the panel: the row over the command card with the time left to wait, the pictures and the hints; and on the map the shields, the rage and the place of the fire.</summary>
public partial class RemakePanel
{
    /// <summary>The place of a skill: a row between the edge of the panel and the card.</summary>
    public Rect2 SkillRect(int k) => new(Wide - 462 + k * 64, 777, 58, 46);
    private static readonly Color Calm = new("8fe05a");

    private void DrawSkills()
    {
        if (game.Battle.Outcome != "") return; var row = Commands.Skills(); bool live = overlay.MapActive; SkillButton? hover = null;
        for (int k = 0; k < row.Count; k++)
        {
            var button = row[k]; var r = SkillRect(k); if (r.End.X > Wide - 20) break; bool over = live && r.HasPoint(Mouse), passive = Skirmish.SkillPassive(button.Kind), lit = button.Known && (passive || button.Ready > 0 || button.Working > 0); if (over) hover = button;
            var light = !lit || !live ? new Color(.4f, .4f, .4f) : over && !passive ? new Color(1.18f, 1.18f, 1.18f) : Colors.White; SkillPicture(button.Kind, r, light);
            if (button.Wait > 0)
            {   // the shade goes down as the time passes
                float share = Mathf.Clamp((float)(button.Wait / button.Pause), 0, 1); DrawRect(S(new Rect2(r.Position, new Vector2(r.Size.X, r.Size.Y * share))), new Color(0, 0, 0, .45f)); string left = $"{Math.Ceiling(button.Wait):0}"; Write(left, r.GetCenter() - new Vector2(TextWidth(_bold, left, 24) / 2, 15), 24, Ink, true, false, true);
            }
            if (button.Auto && button.Known) RoundArrow(r.End - new Vector2(11, 11), 7);
            Box(r, Colors.Transparent, button.Armed || button.Working > 0 ? Gold : over ? Gold : passive ? Edge : Bronze, button.Armed || button.Working > 0 ? 3 : 1.5f);
            if (button.Key != "") Write(button.Key, r.Position + new Vector2(4, -1), 15, new Color("ffe2a0"), true, false, true);
        }
        if (hover != null) SkillHint(hover);
    }
    /// <summary>By itself: the same mark as on the repair.</summary>
    private void RoundArrow(Vector2 at, float radius)
    {
        var c = ToScreen(at); float size = radius * Unit; var tip = c + Vector2.Right.Rotated(5.2f) * size; var along = Vector2.Right.Rotated(5.2f + Mathf.Pi / 2); var across = Vector2.Right.Rotated(5.2f);
        DrawCircle(c, size * 1.45f, new Color(0, 0, 0, .7f), true, -1, true); DrawArc(c, size, .3f, 5.2f, 24, Calm, 2.2f * Unit, true); DrawColoredPolygon([tip + along * 5 * Unit, tip + across * 4 * Unit, tip - across * 4 * Unit], Calm);
    }
    private bool PressSkills(Vector2 p, MouseButton button)
    {
        var row = Commands.Skills(); int hit = Enumerable.Range(0, row.Count).FirstOrDefault(k => SkillRect(k).HasPoint(p), -1); if (hit < 0) return false;
        if (button == MouseButton.Left) Commands.PressSkill(row[hit]); else if (button == MouseButton.Right && Skirmish.SkillHasAuto(row[hit].Kind)) Commands.PressSkill(row[hit], true); return true;
    }

    /// <summary>The portrait of the man, darkened, with the sign of the skill over it.</summary>
    private void SkillPicture(SkillKind kind, Rect2 r, Color light)
    {
        int template = Skirmish.SkillTemplate(kind); DrawRect(S(r), CellBack); if (Skirmish.IsGift(kind)) DrawRect(S(r), new Color("6a2412") * light); else if (template >= 0) Kind(template, r, light); else Cut("army01_portraits", _armies[1].Portraits.Region(_armies[1].Templates[5].Portrait), r, .86f, light);
        if (!Skirmish.IsGift(kind)) DrawRect(S(r), new Color(0, 0, 0, .45f)); SkillSign(kind, r.GetCenter(), Math.Min(r.Size.X, r.Size.Y) / 46, light);
    }
    private void SkillSign(SkillKind kind, Vector2 at, float scale, Color light)
    {
        var c = ToScreen(at); float u = Unit * scale; Color steel = Steel * light, gold = Ready * light, red = new Color("ff6a3a") * light, dark = new(0, 0, 0, .8f);
        Vector2 P(float x, float y) => c + new Vector2(x, y) * u;
        void Line(Color tone, float wide, params (float X, float Y)[] way) { var p = way.Select(v => P(v.X, v.Y)).ToArray(); DrawPolyline(p, dark, (wide + 3) * u, true); DrawPolyline(p, tone, wide * u, true); }
        void Fill(Color tone, params (float X, float Y)[] way) { var p = way.Select(v => P(v.X, v.Y)).ToArray(); DrawPolyline([.. p, p[0]], dark, 3 * u, true); DrawColoredPolygon(p, tone); }
        void Arrow(float x, float y, float length, Color tone) { Line(tone, 2.4f, (x, y), (x + length, y)); Fill(tone, (x + length + 6, y), (x + length - 1, y - 4), (x + length - 1, y + 4)); }
        void Flame(float x, float y, float s) { Fill(red, (x - 5 * s, y), (x - 6 * s, y - 6 * s), (x - 2 * s, y - 9 * s), (x, y - 17 * s), (x + 4 * s, y - 9 * s), (x + 6 * s, y - 5 * s), (x + 4 * s, y)); DrawColoredPolygon([P(x - 2 * s, y), P(x, y - 8 * s), P(x + 2.4f * s, y)], gold); }
        switch (kind)
        {
            case SkillKind.Shields: foreach (float x in new[] { -11f, 11, 0 }) Fill(x == 0 ? gold : steel, (x - 8, -11), (x + 8, -11), (x + 8, 2), (x, 13), (x - 8, 2)); break;
            case SkillKind.Volley: Arrow(-16, -9, 22, steel); Arrow(-10, 0, 22, gold); Arrow(-16, 9, 22, steel); break;
            case SkillKind.Ambush: Fill(new Color("5fa04a") * light, (-19, 12), (-10, -14), (-1, 12)); Fill(new Color("4a8038") * light, (-9, 14), (0, -8), (9, 14)); Arrow(1, 2, 13, gold); break;
            case SkillKind.HeavyBlow: Fill(steel, (-14, 8), (-9, 13), (13, -8), (15, -15), (8, -13)); Line(gold, 3, (-15, 3), (-4, 14)); for (int k = -1; k <= 1; k++) Line(red, 2, (15 + k * 3 - 2, 3 + k * 2), (19 + k, 10 - k * 4)); break;
            case SkillKind.Charge: foreach (float x in new[] { -15f, -4, 7 }) Line(gold, 4, (x, -11), (x + 9, 0), (x, 11)); break;
            case SkillKind.BurningGround: Flame(-11, 13, .9f); Flame(11, 13, .9f); Flame(0, 14, 1.4f); break;
            case SkillKind.Grapeshot: foreach (var (x, y, s) in new[] { (-9f, -8f, 5f), (4, -11, 4), (12, 0, 5), (-1, 1, 6), (-13, 6, 4), (4, 12, 5) }) { DrawCircle(P(x, y), (s + 1.5f) * u, dark, true, -1, true); DrawCircle(P(x, y), s * u, steel, true, -1, true); } break;
            case SkillKind.PiercingBolt: foreach (float x in new[] { -9f, 1, 11 }) Line(steel, 2.5f, (x, -12), (x, 12)); Arrow(-19, 0, 31, gold); break;
            case SkillKind.FieldRepair: Line(new Color("b98a4a") * light, 4, (-12, 13), (5, -4)); Fill(steel, (-3, -9), (4, -15), (15, -4), (9, 3)); break;
            case SkillKind.Inspire: Line(steel, 2.6f, (-9, 15), (-9, -15)); Fill(gold, (-8, -15), (15, -9), (6, -4), (14, 2), (-8, 3)); break;
            case SkillKind.March: Fill(gold, (-15, -13), (-5, -13), (-3, 3), (12, 7), (13, 13), (-15, 13)); for (int k = 0; k < 3; k++) Line(steel, 2, (4, -13 + k * 6), (17 - k * 3, -13 + k * 6)); break;
            case SkillKind.Raise: Fill(red, (-16, -5), (-10, -5), (-10, -11), (-4, -11), (-4, -5), (2, -5), (2, 1), (-4, 1), (-4, 7), (-10, 7), (-10, 1), (-16, 1)); Line(gold, 3, (11, 14), (11, -6)); Fill(gold, (11, -14), (17, -5), (5, -5)); break;
            case SkillKind.Rage: Line(red, 4, (-13, -13), (12, 12)); Line(red, 4, (13, -13), (-12, 12)); DrawArc(c, 17 * u, 0, Mathf.Tau, 32, gold, 2 * u, true); break;
        }
    }
    private void SkillHint(SkillButton button)
    {
        var kind = button.Kind; bool gift = Skirmish.IsGift(kind); var ranks = button.Men.Select(a => gift ? Math.Max(1, game.Battle.GiftRank(kind)) : Skirmish.SkillRank(a)).Distinct().Order().ToList(); int best = ranks[^1]; string rank = ranks.Count == 1 ? $"ступень {best}" : $"ступени {ranks[0]}–{best}";
        var lines = new List<(string, Color)> { (game.Battle.SkillText(kind, best), Dim) };
        if (ranks.Count > 1) { lines[0] = ($"Ступень {best}: {game.Battle.SkillText(kind, best)}", Dim); lines.Add(($"Ступень {ranks[0]}: {game.Battle.SkillText(kind, ranks[0])}", Dim)); }
        if (game.Battle.SkillPause(kind, best) is > 0 and var pause) lines.Add(($"Перезарядка {pause:0} с", Dim));
        if (best < 3) lines.Add(($"Ступень {best + 1}: {(gift ? Skirmish.GiftSteps[Array.IndexOf(Skirmish.Gifts, kind)][best] : best == 1 ? Skirmish.SecondRank : Skirmish.ThirdRank)} опыта у {(gift ? "предводителя" : "бойца")}", Dim));
        if (gift && !button.Known) lines.Add(($"Откроется при {Skirmish.GiftSteps[Array.IndexOf(Skirmish.Gifts, kind)][0]} опыта, сейчас {Math.Max(0, (int)(sbyte)game.Battle.Hero.Record[0x16])}", new Color("ff8f6a")));
        else if (!button.Known) lines.Add(($"Не изучено: {Where(kind)}, {Skirmish.SkillPrice(kind).Third} золота", new Color("ff8f6a")));
        else if (Skirmish.SkillPassive(kind)) lines.Add(("Действует само", Calm));
        else if (Skirmish.SkillHasAuto(kind)) lines.Add((button.Auto ? "Применяют сами. Правая кнопка: только по приказу" : "Только по приказу. Правая кнопка: применять самим", button.Auto ? Calm : Dim));
        else if (Skirmish.IsGift(kind)) lines.Add(($"Действует на своих в {Skirmish.GiftReach} клетках от предводителя", Dim));
        else lines.Add((kind == SkillKind.FieldRepair ? "Нажмите и укажите машину" : "Нажмите и укажите место", Dim));
        HintBox($"{Skirmish.SkillName(kind)}, {rank}", button.Key, lines);
    }
    private static string Where(SkillKind kind) => kind switch { SkillKind.FieldRepair => "замок", SkillKind.Charge => "конюшня", SkillKind.Grapeshot or SkillKind.PiercingBolt => "завод", _ => "казарма" };
    private void HintBox(string title, string key, List<(string Text, Color Color)> lines, uint gold = 0)
    {
        float width = Math.Max(360, Math.Max(TextWidth(_bold, title, 21) + 90, lines.Max(l => TextWidth(_font, l.Text, 18)) + 32)), height = 42 + 25 * lines.Count + (gold > 0 ? 30 : 0);
        var r = new Rect2(Wide - 16 - width, 756 - height, width, height); Box(r, new Color("160a05f0"), Bronze, 2); Write(title, r.Position + new Vector2(16, 7), 21, Ink, true); if (key != "") Write($"[{key}]", new(r.End.X - 16, r.Position.Y + 7), 21, Dim, false, true); float y = r.Position.Y + 36;
        foreach (var (text, color) in lines) { Write(text, new(r.Position.X + 16, y), 18, color); y += 25; }
        if (gold == 0) return; DrawTextureRectRegion(Picture("campaign_resources"), S(new Rect2(r.Position.X + 16, y + 4, 34, 19)), new Rect2(0, 0, 117, 64)); Write(gold.ToString(), new(r.Position.X + 54, y + 1), 19, Ink, true); Write((game.Battle.Cheats & SkirmishCheats.FastUnits) != 0 ? "сразу" : $"{Skirmish.LessonSeconds / game.Battle.MillSpeed(game.Battle.Rules.PlayerSlot):0} с", new(r.End.X - 16, y + 1), 19, Ink, true, true);
    }
    private void LessonPicture(RemakeCommand command, SkillKind kind, Rect2 r, Color light)
    {
        bool done = game.Battle.HasLearned(game.Battle.Rules.PlayerSlot, kind); SkillPicture(kind, r, done || command.Armed ? Colors.White : light);
        if (command.Armed && game.Battle.Find(game.Selection.Single()) is { } house) { string left = $"{Math.Max(0, Math.Ceiling((Skirmish.LessonSeconds - house.LessonDone) / game.Battle.MillSpeed(house.Record[3]))):0}"; Bar(new Rect2(r.Position.X + 3, r.End.Y - 9, r.Size.X - 6, 6), (float)(house.LessonDone / Skirmish.LessonSeconds), new Color("e0a63c")); Write(left, new(r.End.X - 5, r.Position.Y), 19, Gold, true, true, true); }
        if (!done) return; var c = ToScreen(r.End - new Vector2(18, 16)); float u = Unit; Vector2[] tick = [c + new Vector2(-9, 0) * u, c + new Vector2(-3, 7) * u, c + new Vector2(9, -8) * u]; DrawPolyline(tick, new Color(0, 0, 0, .85f), 8 * u, true); DrawPolyline(tick, Calm, 4 * u, true);
    }
    private void LessonHint(RemakeCommand command, SkillKind kind)
    {
        bool done = game.Battle.HasLearned(game.Battle.Rules.PlayerSlot, kind); var lines = new List<(string, Color)> { ($"Кто умеет: {Skirmish.SkillOwner(kind).ToLower()}", Dim) };
        for (int rank = 1; rank <= 3; rank++) { string pause = game.Battle.SkillPause(kind, rank) is > 0 and var s ? $"; перезарядка {s:0} с" : ""; lines.Add(($"{new string('I', rank)}. {game.Battle.SkillText(kind, rank)}{pause}", Ink)); }
        lines.Add(($"Ступень растёт с опытом бойца: {Skirmish.SecondRank} и {Skirmish.ThirdRank}", Dim)); if (command.Why != "") lines.Add((command.Why, done ? new Color("a9dc7a") : new Color("ff8f6a")));
        HintBox(command.Label, command.Key, lines, done ? 0 : Skirmish.SkillPrice(kind).Third);
    }
}

public partial class RemakeOverlay
{
    /// <summary>What the skills do on the map: a ring for closed shields, a red one for the rage, the place where the fire will burn.</summary>
    private void DrawSkillMarks()
    {
        if (!game.Battle.Rules.Skills) return; var view = game.VisibleWorld().Grow(64);
        var visible = game.VisibleDrawn(view);   // G195
        float vMinX = view.Position.X, vMinY = view.Position.Y, vMaxX = view.End.X, vMaxY = view.End.Y;
        var b = game.Battle; int me = b.Rules.PlayerSlot; bool gift = b.GiftWorks;
        for (int i = 0; i < visible.Count; i++)
        {
            var a = visible[i];
            if (!a.Alive || (a.SkillLeft <= 0 && !(a.Hero && a.Team == 0 && gift))) continue;
            var pos = a.Position;
            if (pos.X < vMinX || pos.X > vMaxX || pos.Y < vMinY || pos.Y > vMaxY || !game.Explored(a.Cell)) continue;
            if (a.Team != 0 && game.HiddenFromPlayer(a)) continue;
            var at = pos + Motion.Of(a) + new Vector2(0, 4); bool rage = Skirmish.HasSkill(a, SkillKind.Rage); var tone = rage ? new Color("ff4a2a") : new Color("9fc8ff");
            if (a.Hero) { float reach = (Skirmish.GiftReach + .5f) * 32; DrawArc(at, reach, 0, Mathf.Tau, 96, new Color(1, .8f, .3f, .35f), 2, true); tone = new Color("ffd24a"); }
            DrawArc(at, 15, 0, Mathf.Tau, 28, new Color(0, 0, 0, .5f), 3, true); DrawArc(at, 15, 0, Mathf.Tau, 28, tone, 1.6f, true);
        }
        foreach (uint id in game.Selection) if (b.Find(id) is { Alive: true, SkillPoint: { } place }) FirePlace(place, .5f);
        if (Panel.Commands.Aiming == SkillKind.BurningGround && MapActive && game.MapScreenRect.HasPoint(GetViewport().GetMousePosition())) FirePlace(CellOf(GetGlobalMousePosition()), 1);
    }
    private void FirePlace(Vector2I cell, float strength)
    {
        var r = new Rect2((Vector2)(cell - Vector2I.One) * 32, Vector2.One * 96); DrawRect(r, new Color(1, .35f, .1f, .22f * strength)); DrawRect(r, new Color(1, .5f, .2f, .9f * strength), false, 1.5f);
    }
    private bool AimSkill(Vector2 world, MouseButton button)
    {
        if (Panel.Commands.Aiming is not { } kind) return false; if (button == MouseButton.Right) { Panel.Commands.Aiming = null; return true; }
        if (Panel.Commands.AimAt(CellOf(world), game.Pick(world)) is { } why) Tell(why); else { game.InterfaceSound(SkirmishMain.OrderSound); Mark(world, new Color(kind == SkillKind.BurningGround ? "ff6a4a" : "7fe08a")); } return true;
    }
}
