using Godot;
namespace Northwind.Remake;

/// <summary>The smithy in the panel: the pictures of the upgrades (the portrait of the troops with a sign over it), the hint with the price and the time, the queue, the levels of the selected troops.</summary>
public partial class RemakePanel
{
    private static readonly Color Steel = new("dfe6f0"), Ready = new("ffd36b"), Vacant = new("5a4630");
    private void SmithyFace(Rect2 layout, Color? light = null) => Cut("smithy_portrait", new Rect2(0, 0, 80, 50), layout, .86f, light);

    private void UpgradePicture(UpgradeKind kind, Rect2 r, Color light, bool pips)
    {
        int face = Skirmish.BranchOf(kind) switch { UpgradeBranch.Archers => 1, UpgradeBranch.Foot => 0, UpgradeBranch.Horse => 21, UpgradeBranch.Siege => 16, _ => kind == UpgradeKind.Walls ? 13 : 3 };
        Kind(face, r, light); DrawRect(S(r), new Color(0, 0, 0, .18f));
        var c = r.End - new Vector2(17, pips ? 24 : 17); DrawCircle(ToScreen(c), 16 * Unit, new Color(.07f, .03f, .01f, .82f), true, -1, true); DrawArc(ToScreen(c), 16 * Unit, 0, Mathf.Tau, 32, Bronze * light, 1.5f * Unit, true);
        Sign(kind, c, light);
        if (!pips) return;
        int whole = Skirmish.MaxLevel(kind), level = game.Battle.UpgradeLevel(game.Battle.Rules.PlayerSlot, kind);
        for (int k = 0; k < whole; k++) { var pip = new Rect2(r.Position + new Vector2(5 + 13 * k, r.Size.Y - 9), new Vector2(11, 5)); DrawRect(S(pip.Grow(1)), new Color(0, 0, 0, .8f)); DrawRect(S(pip), k < level ? Ready : Vacant); }
    }
    /// <summary>The sign in a circle of 32 points around the middle.</summary>
    private void Sign(UpgradeKind kind, Vector2 c, Color light)
    {
        Color steel = Steel * light, gold = Ready * light, red = new Color("e0523a") * light;
        Vector2 P(float x, float y) => ToScreen(c + new Vector2(x, y));
        void Line(Color colour, float width, params (float X, float Y)[] points) => DrawPolyline([.. points.Select(p => P(p.X, p.Y))], colour, width * Unit, true);
        void Fill(Color colour, params (float X, float Y)[] points) => DrawColoredPolygon([.. points.Select(p => P(p.X, p.Y))], colour);
        if (Skirmish.IsAttack(kind))
        {   // a sword
            Fill(steel, (-7, 5), (-5, 7), (8, -6), (9, -9), (6, -8)); Line(gold, 2.5f, (-8, 2), (-2, 8)); Line(gold, 2.5f, (-6, 6), (-10, 10));
        }
        else if (Skirmish.IsArmour(kind)) { Fill(steel, (-8, -9), (0, -11), (8, -9), (8, 0), (5, 6), (0, 10), (-5, 6), (-8, 0)); Line(new Color("5a6a86") * light, 2, (0, -8), (0, 7)); Line(new Color("5a6a86") * light, 2, (-6, -3), (6, -3)); }
        else switch (kind)
        {
            case UpgradeKind.Walls: for (int row = 0; row < 3; row++) for (int k = 0; k < 2; k++) DrawRect(new Rect2(P(-10 + k * 10.5f + (row == 1 ? 2.5f : 0), -8 + row * 6), new Vector2(row == 1 ? 7 : 9, 4.6f) * Unit), steel); break;
            case UpgradeKind.ArchersReach: Line(gold, 2.2f, (-10, 0), (8, 0)); Fill(gold, (11, 0), (4, -5), (4, 5)); Line(steel, 2, (-10, 0), (-13, -4)); Line(steel, 2, (-10, 0), (-13, 4)); break;
            case UpgradeKind.FootBandage: DrawRect(new Rect2(P(-3, -9), new Vector2(6, 18) * Unit), red); DrawRect(new Rect2(P(-9, -3), new Vector2(18, 6) * Unit), red); break;
            case UpgradeKind.HorseSpeed: foreach (float x in new[] { -8f, -1, 6 }) Line(gold, 2.6f, (x - 2, -7), (x + 4, 0), (x - 2, 7)); break;
            case UpgradeKind.SiegeAim: DrawArc(P(0, 0), 8 * Unit, 0, Mathf.Tau, 28, red, 2 * Unit, true); Line(steel, 1.6f, (-12, 0), (-4, 0)); Line(steel, 1.6f, (4, 0), (12, 0)); Line(steel, 1.6f, (0, -12), (0, -4)); Line(steel, 1.6f, (0, 4), (0, 12)); break;
            default: Fill(gold, [.. Enumerable.Range(0, 10).Select(k => { var v = Vector2.Up.Rotated(k * Mathf.Pi / 5) * (k % 2 == 0 ? 11 : 4.6f); return (v.X, v.Y); })]); break;
        }
    }
    private void PagePicture(int page, Rect2 r, Color light)
    {
        if (page == 2) { SkillPicture(game.Battle.Find(game.Selection.Single()) is { } house ? RemakeCommands.Lessons(house)[0] : SkillKind.Shields, r, light); return; }
        SmithyFace(r, light); DrawRect(S(r), new Color(0, 0, 0, .35f)); var c = r.GetCenter(); if (page == 1) { Sign(UpgradeKind.Training, c, light); return; }
        var tint = Ready * light; DrawPolyline([ToScreen(c + new Vector2(6, -11)), ToScreen(c + new Vector2(-7, 0)), ToScreen(c + new Vector2(6, 11))], tint, 4 * Unit, true);
    }

    private void UpgradeHint(RemakeCommand command, UpgradeKind kind)
    {
        int whole = Skirmish.MaxLevel(kind), level = game.Battle.UpgradeLevel(game.Battle.Rules.PlayerSlot, kind); bool done = level >= whole; var (price, seconds) = game.Battle.UpgradeCost(kind, Math.Min(level + 1, whole));
        string text = game.Battle.UpgradeText(kind, done ? whole : level + 1); float height = 66 + (done ? 0 : 32) + (command.Why != "" ? 26 : 0), width = Math.Max(400, Math.Max(TextWidth(_bold, command.Label, 21) + 80, TextWidth(_font, text, 18) + 32));
        var r = new Rect2(Wide - 16 - width, 756 - height, width, height); Box(r, new Color("160a05f0"), Bronze, 2); float x = r.Position.X + 16, y = r.Position.Y + 64;
        Write(command.Label, r.Position + new Vector2(16, 7), 21, Ink, true); Write($"[{command.Key}]", new(r.End.X - 16, r.Position.Y + 7), 21, Dim, false, true); Write(text, r.Position + new Vector2(16, 36), 18, Dim);
        if (!done)
        {
            foreach (var (icon, value) in new[] { (1, price.First), (2, price.Second), (0, price.Third) })
                if (value > 0) { DrawTextureRectRegion(Picture("campaign_resources"), S(new Rect2(x, y + 2, 34, 19)), new Rect2(icon * 128, 0, 117, 64)); Write(value.ToString(), new(x + 38, y - 1), 19, Ink, true); x += 82; }
            Write((game.Battle.Cheats & SkirmishCheats.FastUnits) != 0 ? "сразу" : $"{seconds / game.Battle.WorkSpeed(Selected()[0]):0} с", new(r.End.X - 16, y - 1), 19, Ink, true, true); y += 30;
        }
        if (command.Why != "") Write(command.Why, new(r.Position.X + 16, y), 17, done ? new Color("a9dc7a") : command.Armed ? Gold : new Color("ff8f6a"));
    }

    private void DrawForge(SkirmishActor smithy, Vector2 at, float room)
    {
        var b = game.Battle; var (queue, done, whole) = b.ForgeWork(smithy); int me = smithy.Record[3];
        if (queue.Length == 0) { Write("Кузница", at, 26, Ink, true); const string line = "Выберите улучшение: оно действует на всех воинов сразу"; Write(line, at + new Vector2(0, 34), Fit(_font, line, 19, room), Dim); DrawGradeLines(smithy, at + new Vector2(0, 62), room); return; }
        string head = $"Куётся: {RemakeCommands.LevelName(queue[0], b.UpgradeLevel(me, queue[0]) + 1)}"; Write(head, at, Fit(_bold, head, 21, room - 80), Ink, true); Write($"{Math.Max(0, Math.Ceiling((whole - done) / b.WorkSpeed(smithy))):0} с", new(at.X + room, at.Y), 21, Dim, false, true);
        Bar(new Rect2(at + new Vector2(0, 32), new Vector2(room, 10)), (float)(done / Math.Max(1, whole)), new Color("e0a63c"));
        for (int k = 0; k < Skirmish.ForgeQueue; k++)
        {
            var r = QueueRect(k); if (k < queue.Length) UpgradePicture(queue[k], r, Colors.White, false); else DrawRect(S(r), new Color(CellBack, .5f)); bool over = k < queue.Length && r.HasPoint(Mouse); Box(r, Colors.Transparent, over ? Gold : k < queue.Length ? Bronze : Edge);
            if (!over) continue; var c = ToScreen(r.GetCenter()); float arm = 13 * Unit; DrawLine(c - Vector2.One * arm, c + Vector2.One * arm, new Color("ff6a4a"), 4 * Unit, true); DrawLine(c + new Vector2(-arm, arm), c + new Vector2(arm, -arm), new Color("ff6a4a"), 4 * Unit, true);
        }
    }
    /// <summary>What the smithy has given to the troops of the selected unit or to a building of the player.</summary>
    private void DrawBonuses(SkirmishActor unit, Vector2 at, float room)
    {
        var b = game.Battle; if (!b.Rules.Smithy || unit.Team != 0) return; int me = unit.Record[3]; var known = Enumerable.Range(0, Skirmish.UpgradeKinds).Select(k => (UpgradeKind)k)
            .Where(k => b.UpgradeLevel(me, k) > 0 && (unit.Structure ? k == UpgradeKind.Walls : Skirmish.BranchOf(unit) is { } branch && Skirmish.BranchOf(k) == branch)).ToList();
        foreach (var kind in known)
        {
            if (at.X + 60 > InfoRect.End.X) return; Sign(kind, at + new Vector2(14, 14), Colors.White); int level = b.UpgradeLevel(me, kind);
            if (Skirmish.MaxLevel(kind) > 1) Write(new string('I', level), at + new Vector2(30, 2), 19, Gold, true); at.X += Skirmish.MaxLevel(kind) > 1 ? 62 : 40;
        }
    }
}
