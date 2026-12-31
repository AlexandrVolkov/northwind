using Godot;
namespace Northwind.Remake;

/// <summary>The window «В поход»: the side, who goes, what the leader takes along, what the settlement may do without him.</summary>
public partial class RemakePanel
{
    public static readonly string[] Absences = ["Как в оригинале", "Только оборона", "Ничего не тратить"];
    private static readonly string[] AbsenceTexts = ["Поселение строит, нанимает, исследует и может само начать войну.", "Добывает, строит и нанимает для обороны. Войн и исследований не начинает.", "Запасы не тратятся: ни построек, ни найма, ни починки. Жалованье платится."];
    public Rect2 SideRect(int k) => new(ReturnBox.Position + new Vector2(24 + k * 186, 62), new Vector2(178, 62));
    public Rect2 AbsenceRect(int k) => new(ReturnBox.Position + new Vector2(24 + k * 248, 402), new Vector2(240, 38));
    public Rect2 GoRect => new(ReturnBox.End - new Vector2(224, 60), new Vector2(200, 42));
    /// <summary>«80 лучших» beside «Идут» (31.12).</summary>
    public Rect2 BestRect => new(ReturnBox.Position + new Vector2(150, 134), new Vector2(200, 38));
    private void PressTrek(Vector2 p)
    {
        var trek = overlay.Trek;
        for (int k = 0; k < Trek.Sides.Length; k++) if (SideRect(k).HasPoint(p) && trek.Ways.Exists(w => w.Direction == Trek.Sides[k].Direction && w.Edge.Count > 0)) { trek.Chosen = Trek.Sides[k].Direction; return; }
        for (int k = 0; k < Absences.Length; k++) if (AbsenceRect(k).HasPoint(p)) { RemakeSettings.Leave((AbsenceOrder)k); return; }
        if (BestRect.HasPoint(p)) { trek.TakeBest(); ControlGroups.SelectUnits(game, [.. trek.Men.Select(a => a.Id)]); game.InterfaceSound(SkirmishMain.OrderSound); return; }
        if (GoRect.HasPoint(p) && trek.Start()) { overlay.ShowTrek(false); game.InterfaceSound(SkirmishMain.OrderSound); }
    }
    private void DrawTrek()
    {
        if (!overlay.TrekOpen || !overlay.MapActive) return;
        DrawBox(); var trek = overlay.Trek; var at = ReturnBox.Position; Write("В поход", at + new Vector2(24, 14), 27, Gold, true); Write("Esc", new(ReturnBox.End.X - 24, at.Y + 18), 20, Dim, false, true);
        for (int k = 0; k < Trek.Sides.Length; k++)
        {
            var r = SideRect(k); var way = trek.Ways.Find(w => w.Direction == Trek.Sides[k].Direction); bool open = way is { Edge.Count: > 0 }, on = open && trek.Chosen == way!.Direction;
            Box(r, on ? new Color("5a3416") : Well, on || open && r.HasPoint(Mouse) ? Gold : Edge, on ? 2.5f : 1.5f);
            Write(Trek.Sides[k].Name, r.Position + new Vector2(12, 6), 21, on ? Gold : open ? Ink : Dim, true); Write(way == null ? "земли нет" : !open ? "не пройти" : way.Known ? $"карта {way.Map}, вы там были" : $"карта {way.Map}", r.Position + new Vector2(12, 33), 17, Dim);
        }
        // Who goes.
        int fits = trek.Fits; float y = at.Y + 142; Write("Идут", new(at.X + 24, y), 21, Gold, true); Choice(BestRect, $"{Trek.BestCount} лучших", true); y += 30; Write("Предводитель", new(at.X + 24, y), 19, Ink); y += 25;
        var kinds = trek.Men.Take(fits).GroupBy(a => a.Source.TemplateName).OrderByDescending(g => g.Count()).ToList();
        foreach (var kind in kinds.Take(5)) { Write($"{kind.Key}: {kind.Count()}", new(at.X + 24, y), 19, Ink); y += 25; }
        if (kinds.Count > 5) { Write($"и ещё {kinds.Skip(5).Sum(g => g.Count())}", new(at.X + 24, y), 19, Dim); y += 25; }
        if (trek.Men.Count == 0) Write($"Войско не выбрано ({KeySettings.Name("army")}: всё войско)", new(at.X + 24, y), 17, Dim);
        else if (fits < trek.Men.Count) Write($"Не поместятся и останутся: {trek.Men.Count - fits}", new(at.X + 24, y), 18, new Color("ff8f6a"));
        // The stores: the leader takes a half of each (106F4).
        float x = at.X + 400; y = at.Y + 142; var stores = game.Battle.Resources; Write("Запасы", new(x, y), 21, Gold, true); Write("с собой", new(x + 230, y + 2), 18, Dim, false, true); Write("здесь", new(x + 340, y + 2), 18, Dim, false, true); y += 32;
        foreach (var (name, stock) in new[] { ("Металл", stores.First), ("Дерево", stores.Second), ("Золото", stores.Third) })
        { Write(name, new(x, y), 19, Ink); Write((stock / 2).ToString("N0", Numbers), new(x + 230, y), 19, Ink, true, true); Write((stock / 2).ToString("N0", Numbers), new(x + 340, y), 19, Ink, true, true); y += 27; }
        // The settlement without him.
        Write("Поселение без вас", new(at.X + 24, at.Y + 366), 21, Gold, true); for (int k = 0; k < Absences.Length; k++) Choice(AbsenceRect(k), Absences[k], (int)RemakeSettings.Absence == k);
        string text = AbsenceTexts[(int)RemakeSettings.Absence]; Write(text, new(at.X + 24, at.Y + 450), Fit(_font, text, 18, 736), Dim); Write("Предводитель уходит последним.", new(at.X + 24, ReturnBox.End.Y - 48), 18, Dim);
        bool ready = trek.Side is { Edge.Count: > 0 }; Choice(GoRect, ready ? "Выступить" : "Пути нет", ready);
    }
}
