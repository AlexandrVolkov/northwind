using Godot;
namespace Northwind.Remake;

/// <summary>The window «Уровни зданий» at the right edge: the buildings that can still be improved, the lowest first, with a button at each; and the big switch of the improving by itself, which also stands at the left edge. The battle goes on meanwhile.</summary>
public partial class RemakePanel
{
    private const int HouseRows = 10;
    public bool HousesOpen { get; set; }
    /// <summary>The level the list shows; −1: all below the last one.</summary>
    public int HouseLevel { get; private set; } = -1;
    private int _houseLine;
    private bool HasGrades => game.Battle is { Rules.Grades: true, PlayerCastle.Team: 0 };
    private bool HousesShown => HousesOpen && HasGrades && !overlay.WindowOpen;
    public Rect2 HousesRect => new(Wide - 492, 98, 480, 652);
    /// <summary>The two buttons at the left edge: the window, the switch.</summary>
    public Rect2 HousesButton => new(78, 586, 66, 48);
    public Rect2 AutoButton => new(78, 530, 66, 50);
    public Rect2 AutoRect => new(HousesRect.Position + new Vector2(16, 48), new Vector2(448, 40));
    public Rect2 LevelRect(int k) => new(HousesRect.Position + new Vector2(16 + k * 113, 122), new Vector2(109, 30));
    public Rect2 HouseRow(int row) => new(HousesRect.Position + new Vector2(16, 160 + row * 48), new Vector2(448, 45));
    public Rect2 RaiseRect(int row) { var r = HouseRow(row); return new(r.End.X - 178, r.Position.Y + 3, 175, 39); }

    private IEnumerable<SkirmishActor> LowHouses() => game.Battle.Actors.Where(a => a is { Team: 0, Structure: true, Alive: true, ConstructionRemaining: <= 0, Grade: < Skirmish.MaxGrade } && Skirmish.Gradable(a));
    /// <summary>The lines of the window: first what is being improved, then by the level and the kind.</summary>
    public List<SkirmishActor> Houses() => [.. LowHouses().Where(a => HouseLevel < 0 || a.Grade == HouseLevel).OrderBy(a => a.GradeLeft <= 0).ThenBy(a => a.Grade).ThenBy(Skirmish.GradeRank).ThenBy(a => a.Id)];
    private bool CoversHouses(Vector2 p) => HasGrades && (HousesButton.HasPoint(p) || AutoButton.HasPoint(p)) || HousesShown && HousesRect.HasPoint(p);

    private bool PressHouses(Vector2 p, MouseButton button)
    {
        if (!CoversHouses(p)) return false; if (button != MouseButton.Left) return true;
        if (HousesButton.HasPoint(p)) { HousesOpen = !HousesOpen; if (HousesOpen) NeighboursOpen = WorkersOpen = false; return true; }   // G190, G191
        if (AutoButton.HasPoint(p) || HousesShown && AutoRect.HasPoint(p)) { RemakeSettings.ImproveAlone(!RemakeSettings.AutoGrade); overlay.Tell(RemakeSettings.AutoGrade ? "Здания улучшаются сами, когда запасов в 10 раз больше цены" : "Здания улучшаются только по вашему приказу"); return true; }
        for (int k = 0; k < 4; k++) if (LevelRect(k).HasPoint(p)) { HouseLevel = k - 1; _houseLine = 0; return true; }
        var houses = Houses();
        for (int row = 0; row < HouseRows && _houseLine + row < houses.Count; row++)
        {
            var house = houses[_houseLine + row]; if (!HouseRow(row).HasPoint(p)) continue;
            if (RaiseRect(row).HasPoint(p)) { if (house.GradeLeft > 0 ? game.Battle.CancelImprove(house) : game.Battle.Improve(house)) game.InterfaceSound(SkirmishMain.OrderSound); else if (game.Battle.MissingResources(game.Battle.GradePrice(house, house.Grade + 1)) is { Length: > 0 } missing) overlay.Tell(missing); }
            else { game.SelectOne(house.Id); game.FocusWorld(house.Position); }
            break;
        }
        return true;
    }

    private void DrawHouses()
    {
        if (!HasGrades) return; var b = game.Battle; int low = LowHouses().Count(); float u = Unit; bool auto = RemakeSettings.AutoGrade;
        void Arrow(Vector2 middle, float size, Color color) { var c = ToScreen(middle); Vector2[] arrow = [new(0, -12), new(10, -1), new(4, -1), new(4, 10), new(-4, 10), new(-4, -1), new(-10, -1)]; DrawColoredPolygon([.. arrow.Select(v => c + v * u * size)], color); }
        foreach (var (r, on) in new[] { (HousesButton, HousesOpen), (AutoButton, auto) }) Box(r, on ? new Color("5a3416") : Well, on || r.HasPoint(Mouse) ? Gold : Bronze, on ? 3 : 2);
        var home = ToScreen(HousesButton.GetCenter() + new Vector2(-4, 4)); DrawColoredPolygon([home + new Vector2(-15, 0) * u, home + new Vector2(0, -14) * u, home + new Vector2(15, 0) * u], Gold); DrawRect(new Rect2(home + new Vector2(-10, 1) * u, new Vector2(20, 12) * u), Gold); DrawRect(new Rect2(home + new Vector2(-3, 5) * u, new Vector2(6, 8) * u), Dark);
        Write(KeySettings.Name("houses"), HousesButton.Position + new Vector2(4, 0), 15, Gold, true, false, true); Write(low.ToString(), HousesButton.End - new Vector2(5, 25), 20, low > 0 ? Gold : Dim, true, true, true);
        Arrow(AutoButton.GetCenter() + new Vector2(0, -6), 1, auto ? Ready : new Color("8a7a66")); string word = auto ? "АВТО" : "ВЫКЛ"; Write(word, new(AutoButton.GetCenter().X - TextWidth(_bold, word, 15) / 2, AutoButton.End.Y - 19), 15, auto ? Gold : Dim, true, false, true);
        if (overlay.MapActive && HousesButton.HasPoint(Mouse)) Write($"Уровни зданий: можно улучшить {low}", new(152, HousesButton.Position.Y + 12), 19, Ink, true, false, true);
        if (overlay.MapActive && AutoButton.HasPoint(Mouse)) Write(auto ? "Автоулучшение зданий включено" : "Автоулучшение зданий выключено", new(152, AutoButton.Position.Y + 12), 19, Ink, true, false, true);
        if (!HousesShown || !overlay.MapActive) return;

        var box = S(HousesRect); DrawTextureRectRegion(Picture("wood"), box, new Rect2(0, 0, 480, 520), new Color(.7f, .7f, .7f)); DrawRect(box, Dark, false, 9 * u); DrawRect(box, Bronze, false, 4 * u);
        var at = HousesRect.Position; Write("Уровни зданий", at + new Vector2(16, 10), 25, Gold, true); Write(KeySettings.Name("houses"), new(HousesRect.End.X - 16, at.Y + 13), 20, Dim, false, true);
        Choice(AutoRect, auto ? "Автоулучшение включено" : "Автоулучшение выключено", auto); Arrow(new(AutoRect.Position.X + 24, AutoRect.GetCenter().Y + 1), .9f, auto ? Ready : new Color("8a7a66"));
        string line = !auto ? "Здания улучшаются только по вашему приказу" : "Улучшаются все сразу, пока запасов в 10 раз больше цены";
        if (auto && b.NextAutoGrade() is { } next) { var need = b.AutoGradeNeeds(next); var have = b.Resources; if (have.First < need.First || have.Second < need.Second || have.Third < need.Third) line = $"Ждёт запасов ({string.Join(", ", new[] { ("металл", need.First, have.First), ("дерево", need.Second, have.Second), ("золото", need.Third, have.Third) }.Where(n => n.Item3 < n.Item2).Select(n => $"{n.Item1} {n.Item2.ToString("N0", Numbers)}"))}): {next.Title}"; }
        Write(line, at + new Vector2(16, 94), Fit(_font, line, 18, 448), Dim);
        for (int k = 0; k < 4; k++) Choice(LevelRect(k), k == 0 ? $"Все: {low}" : $"{(k == 1 ? "Без" : RemakeCommands.Roman(k - 1))}: {LowHouses().Count(a => a.Grade == k - 1)}", HouseLevel == k - 1);
        var houses = Houses(); _houseLine = Math.Clamp(_houseLine, 0, Math.Max(0, houses.Count - HouseRows));
        if (houses.Count == 0) Write(low == 0 ? "Все здания последнего уровня" : "Таких зданий нет", HouseRow(0).Position + new Vector2(4, 8), 20, Dim);
        for (int row = 0; row < HouseRows && _houseLine + row < houses.Count; row++)
        {
            var house = houses[_houseLine + row]; var r = HouseRow(row); var raise = RaiseRect(row); bool busy = house.GradeLeft > 0, over = r.HasPoint(Mouse) && !raise.HasPoint(Mouse); Box(r, Well, game.Selection.Contains(house.Id) || over ? Gold : Edge);
            var face = new Rect2(r.Position + new Vector2(3, 3), new Vector2(54, 39)); Face(house, face); if (house.TowerKind != TowerKind.Plain) TowerPicture(house.TowerKind, face, Colors.White);
            Write(house.Title, r.Position + new Vector2(66, 2), Fit(_bold, house.Title, 19, 196), Ink, true);
            for (int k = 0; k < Skirmish.MaxGrade; k++) { var pip = new Rect2(r.Position + new Vector2(66 + 20 * k, 29), new Vector2(17, 7)); DrawRect(S(pip.Grow(1)), new Color(0, 0, 0, .8f)); DrawRect(S(pip), k < house.Grade ? Ready : Vacant); }
            if (busy)
            {
                var (left, share) = b.GradeWork(house); Box(raise, new Color("2c1408"), raise.HasPoint(Mouse) ? Gold : Bronze); Bar(new Rect2(raise.Position + new Vector2(6, 26), new Vector2(raise.Size.X - 12, 8)), (float)share, new Color("e0a63c"));
                Write(raise.HasPoint(Mouse) ? "Отменить" : $"до {RemakeCommands.Roman(house.Grade + 1)}: {Math.Ceiling(left):0} с", raise.Position + new Vector2(8, 2), 18, Ink, true); continue;
            }
            var price = b.GradePrice(house, house.Grade + 1); bool can = b.CanImprove(house) && b.CanAfford(price); Box(raise, can ? new Color("5a3416") : Well, can && raise.HasPoint(Mouse) ? Gold : can ? Bronze : Edge, can ? 2 : 1.5f);
            Arrow(new(raise.Position.X + 16, raise.GetCenter().Y + 1), .8f, can ? Ready : new Color("8a7a66")); float x = raise.Position.X + 32;
            foreach (var (icon, value, have) in new[] { (1, price.First, b.Metal), (2, price.Second, b.Wood), (0, price.Third, b.Gold) })
            { if (value > 0) { DrawTextureRectRegion(Picture("campaign_resources"), S(new Rect2(x + 7, raise.Position.Y + 3, 28, 15)), new Rect2(icon * 128, 0, 117, 64)); string text = value.ToString(); Write(text, new(x + 21 - TextWidth(_bold, text, 16) / 2, raise.Position.Y + 18), 16, value > have ? new Color("ff8f6a") : Ink, true); } x += 47; }
        }
        if (houses.Count > HouseRows) { float room = HouseRows * 48 - 3, size = room * HouseRows / houses.Count, y = (room - size) * _houseLine / (houses.Count - HouseRows); DrawRect(S(new Rect2(HousesRect.End.X - 12, HouseRow(0).Position.Y + y, 5, size)), Bronze); }
    }
}
