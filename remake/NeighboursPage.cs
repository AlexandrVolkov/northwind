using Godot;
namespace Northwind.Remake;

/// <summary>The floating window «Соседи» at the right edge (docs/remake.md, G190): known leaders, their relation, remaining peace timer and visible war preparation/march status. Unmet neighbours are never listed. The battle goes on meanwhile.</summary>
public partial class RemakePanel
{
    private const int NeighbourRows = 6;
    public bool NeighboursOpen { get; set; }
    private int _neighbourLine;
    private bool HasNeighbours => game.Battle is { MarchAlerts: true, HasPlayer: true };
    private bool NeighboursShown => NeighboursOpen && HasNeighbours && !overlay.WindowOpen;
    public Rect2 NeighboursRect => new(Wide - 492, 98, 480, 652);
    /// <summary>Button at the left edge (column 2, above AutoButton): opens «Соседи».</summary>
    public Rect2 NeighboursButton => new(78, 476, 66, 48);
    public Rect2 NeighbourRow(int row) => new(NeighboursRect.Position + new Vector2(16, 56 + row * 88), new Vector2(448, 82));
    public Rect2 NeighbourParleyRect => new(NeighboursRect.Position + new Vector2(16, NeighboursRect.Size.Y - 48), new Vector2(176, 36));

    public List<NeighbourInfo> Neighbours() => game.Battle.KnownNeighbours();
    private bool CoversNeighbours(Vector2 p) => HasNeighbours && NeighboursButton.HasPoint(p) || NeighboursShown && NeighboursRect.HasPoint(p);

    private bool PressNeighbours(Vector2 p, MouseButton button)
    {
        if (!CoversNeighbours(p)) return false;
        if (button != MouseButton.Left) return true;
        if (NeighboursButton.HasPoint(p))
        {
            NeighboursOpen = !NeighboursOpen;
            if (NeighboursOpen) HousesOpen = WorkersOpen = false;   // G191
            return true;
        }
        if (NeighbourParleyRect.HasPoint(p)) { NeighboursOpen = false; overlay.OpenDiplomacy(); return true; }
        var list = Neighbours();
        for (int row = 0; row < NeighbourRows && _neighbourLine + row < list.Count; row++)
        {
            if (!NeighbourRow(row).HasPoint(p)) continue;
            var item = list[_neighbourLine + row];
            if (item.MarchState > 0) game.FocusWorld(item.At);
            else { NeighboursOpen = false; overlay.OpenDiplomacy(); }
            return true;
        }
        return true;
    }

    private static string PeaceClock(double seconds)
    {
        int total = Math.Max(0, (int)Math.Ceiling(seconds));
        return $"{total / 60}:{total % 60:00}";
    }

    private void DrawNeighbours()
    {
        if (!HasNeighbours) return;
        var list = Neighbours();
        bool danger = list.Any(n => n.MarchState > 0);
        float u = Unit;
        bool flash = danger && Time.GetTicksMsec() / 450 % 2 == 0;
        var border = flash ? RemakeSettings.Bad : NeighboursOpen || NeighboursButton.HasPoint(Mouse) ? Gold : danger ? RemakeSettings.Warn : Bronze;
        Box(NeighboursButton, NeighboursOpen ? new Color("5a3416") : danger ? new Color("4d180e") : Well, border, NeighboursOpen || danger ? 3 : 2);
        // Shield/banner glyph on the button
        var c = ToScreen(NeighboursButton.GetCenter() + new Vector2(-4, 4));
        Vector2[] shield = [new(0, -14), new(12, -10), new(11, 4), new(0, 14), new(-11, 4), new(-12, -10)];
        DrawColoredPolygon([.. shield.Select(v => c + v * u)], danger ? RemakeSettings.Bad : Gold);
        DrawLine(c + new Vector2(0, -9) * u, c + new Vector2(0, 9) * u, Dark, Math.Max(1.5f, 2.5f * u), true);
        DrawLine(c + new Vector2(-7, -2) * u, c + new Vector2(7, -2) * u, Dark, Math.Max(1.5f, 2.5f * u), true);
        Write(KeySettings.Name("neighbours"), NeighboursButton.Position + new Vector2(4, 0), 14, Gold, true, false, true);
        Write(danger ? "!" : list.Count.ToString(), NeighboursButton.End - new Vector2(5, 25), 20, danger ? RemakeSettings.Warn : list.Count > 0 ? Gold : Dim, true, true, true);
        if (overlay.MapActive && NeighboursButton.HasPoint(Mouse))
            Write(danger ? "Соседи: готовится поход!" : $"Соседи: знакомых {list.Count}", new(152, NeighboursButton.Position.Y + 12), 19, Ink, true, false, true);
        if (!NeighboursShown || !overlay.MapActive) return;

        var box = S(NeighboursRect);
        DrawTextureRectRegion(Picture("wood"), box, new Rect2(0, 0, 480, 520), new Color(.7f, .7f, .7f));
        DrawRect(box, Dark, false, 9 * u);
        DrawRect(box, Bronze, false, 4 * u);
        var at = NeighboursRect.Position;
        Write("Соседи", at + new Vector2(16, 10), 25, Gold, true);
        Write(KeySettings.Name("neighbours"), new(NeighboursRect.End.X - 16, at.Y + 13), 20, Dim, false, true);

        _neighbourLine = Math.Clamp(_neighbourLine, 0, Math.Max(0, list.Count - NeighbourRows));
        if (list.Count == 0) Write("Вы пока ни с кем не познакомились", NeighbourRow(0).Position + new Vector2(4, 8), 20, Dim);
        for (int row = 0; row < NeighbourRows && _neighbourLine + row < list.Count; row++)
        {
            var n = list[_neighbourLine + row];
            var r = NeighbourRow(row);
            bool over = r.HasPoint(Mouse);
            var rowLine = n.MarchState >= 2 ? RemakeSettings.Bad : n.MarchState == 1 ? RemakeSettings.Warn : over ? Gold : Edge;
            Box(r, Well, rowLine, n.MarchState > 0 || over ? 2 : 1.5f);
            int sprite = game.Battle.ParticipantRecord(n.Slot)[0xb8];
            if (sprite <= 31) Cut("hero_portraits", _heroes.Region(0xc3 + sprite - _heroes.FirstSprite), new Rect2(r.Position + new Vector2(6, 8), new Vector2(64, 64)), .92f, Colors.White);

            var relColor = n.RelationKind switch { 0 => RemakeSettings.Bad.Lightened(.2f), 2 or 4 => RemakeSettings.Good.Lightened(.15f), 3 => RemakeSettings.Warn, _ => Ink };
            float tx = r.Position.X + 80, room = r.End.X - tx - 10;
            Write(n.Name, new(tx, r.Position.Y + 5), Fit(_bold, n.Name, 20, 175), Ink, true);
            Write(n.RelationText, new(r.End.X - 10, r.Position.Y + 6), Fit(_bold, n.RelationText, 18, 175), relColor, true, true);

            string peaceLine = n.RelationKind == 0
                ? "Идёт война"
                : n.PeaceLeft is > 0 and var left ? $"Мир ещё {PeaceClock(left)}"
                : n.PeaceLeft is <= 0 ? (n.HostileRule ? "Срок мира вышел: может напасть" : "Срок мира вышел")
                : "Отшельник";
            var peaceColor = n.RelationKind == 0 ? RemakeSettings.Bad.Lightened(.2f) : n.PeaceLeft is <= 0 && n.HostileRule ? RemakeSettings.Warn : Dim;
            Write(peaceLine, new(tx, r.Position.Y + 32), Fit(_font, peaceLine, 17, room), peaceColor);

            string marchLine = n.MarchState switch
            {
                2 => $"Войско в походе ({n.Direction})",
                1 => $"Готовит поход ({n.Direction})",
                _ => n.Warlike ? "Похода не видно" : "",
            };
            if (marchLine != "")
            {
                var marchColor = n.MarchState >= 2 ? RemakeSettings.Bad.Lightened(.15f) : n.MarchState == 1 ? RemakeSettings.Warn : Dim;
                Write(marchLine, new(tx, r.Position.Y + 55), Fit(_bold, marchLine, 17, room), marchColor, n.MarchState > 0);
            }
        }
        if (list.Count > NeighbourRows)
        {
            float room = NeighbourRows * 88 - 6, size = room * NeighbourRows / list.Count, y = (room - size) * _neighbourLine / (list.Count - NeighbourRows);
            DrawRect(S(new Rect2(NeighboursRect.End.X - 12, NeighbourRow(0).Position.Y + y, 5, size)), Bronze);
        }
        Choice(NeighbourParleyRect, "Переговоры", false);
        Write("Щелчок по походу — к войску", new(NeighboursRect.End.X - 16, NeighbourParleyRect.Position.Y + 7), 16, Dim, false, true);
    }
}
