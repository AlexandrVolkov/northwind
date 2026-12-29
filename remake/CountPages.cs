using Godot;
namespace Northwind.Remake;

/// <summary>The page «Статистика» of the journal: the stores on the left, the army on the right, the peoples above.</summary>
public partial class RemakePanel
{
    private static readonly (Statistics.Row? Row, string Text)[] CountRows =
    [
        (null, "Получено"), (Statistics.Row.Mined, "Шахты и лесопилка"), (Statistics.Row.Tax, "Налог с людей (фермы)"), (Statistics.Row.Gifts, "Дань и находки"), (Statistics.Row.Trade, "Торговля"),
        (null, "Потрачено"), (Statistics.Row.Army, "Бойцы и рабочие"), (Statistics.Row.Wages, "Жалованье"), (Statistics.Row.Build, "Постройки"), (Statistics.Row.Repair, "Ремонт"), (Statistics.Row.Research, "Исследования"),
        (null, "Потеряно"), (Statistics.Row.Dead, "Погибшие бойцы"), (Statistics.Row.Mutiny, "Мятежи"), (Statistics.Row.Ruined, "Разрушенные постройки"), (Statistics.Row.Taken, "Захвачено другими"),
    ];
    private List<int> CountPeoples() => [-1, .. overlay.Journal.Peoples];
    /// <summary>The button of the people number <paramref name="k"/> of the row above the tables: the player, then those he has met.</summary>
    public Rect2 CountRect(int k) { int n = CountPeoples().Count; float wide = Math.Min(130, (ReturnBox.Size.X - 48 + 6) / n - 6); return new(ReturnBox.Position + new Vector2(24 + k * (wide + 6), 58), new Vector2(wide, 32)); }
    public Rect2 CountScope(bool all) => new(ReturnBox.Position + new Vector2(all ? 164 : 24, 514), new Vector2(134, 32));
    /// <summary>C166: opens the per-people forge levels view beside the existing statistics scope buttons.</summary>
    public Rect2 CountForgeRect => new(ReturnBox.Position + new Vector2(304, 514), new Vector2(134, 32));
    private void PressCounts(Vector2 p)
    {
        var peoples = CountPeoples(); for (int k = 0; k < peoples.Count; k++) if (CountRect(k).HasPoint(p)) { overlay.CountsOf = peoples[k]; overlay.JournalScroll = 0; return; }
        // C166: forge levels are a view of the selected people, so changing this switch leaves the existing statistics controls alone.
        if (CountForgeRect.HasPoint(p)) { ForgeStatisticsView = !ForgeStatisticsView; return; }
        if (!ForgeStatisticsView && overlay.CountsOf < 0) foreach (bool all in new[] { false, true }) if (CountScope(all).HasPoint(p)) overlay.CountsAll = all;
    }
    private static string Clock(double seconds) => seconds >= 3600 ? $"{(int)seconds / 3600} ч {(int)seconds / 60 % 60:00} мин" : $"{(int)seconds / 60} мин {(int)seconds % 60:00} с";
    private static string Number(long n) => n == 0 ? "–" : Math.Abs(n) >= 1000000 ? $"{n / 1000} т" : n.ToString("#,0", System.Globalization.CultureInfo.InvariantCulture).Replace(',', ' ');
    private void DrawCounts()
    {
        var peoples = CountPeoples(); if (!peoples.Contains(overlay.CountsOf)) overlay.CountsOf = -1; int who = overlay.CountsOf; bool mine = who < 0;
        for (int k = 0; k < peoples.Count; k++) { var r = CountRect(k); Choice(r, "", peoples[k] == who); string name = peoples[k] < 0 ? "Вы" : overlay.Journal.NameOf(peoples[k]); float size = Fit(_bold, name, 19, r.Size.X - 10); Write(name, new(r.GetCenter().X - TextWidth(_bold, name, size) / 2, r.Position.Y + 5), size, peoples[k] == who ? Gold : Ink, true); }
        // C166: always draw the view switch; the helper owns the optional forge summary layout.
        if (DrawForgeStatistics(who)) return;
        var sum = overlay.Statistics.Sum(who, overlay.CountsAll); var now = overlay.Statistics.Now(who); float x = ReturnBox.Position.X + 24, top = ReturnBox.Position.Y + 100; float[] ends = [x + 268, x + 336, x + 408];
        // The stores.
        float y = top, step = sum.Of(Statistics.Row.Trade).All(g => g == 0) ? 23 : 21; string[] heads = ["мет.", "дер.", "зол."]; for (int k = 0; k < 3; k++) Write(heads[k], new(ends[k], y), 17, Dim, false, true); y += 22;
        void Line(string text, long[] goods, Color color) { Write(text, new(x, y), 18, color); for (int k = 0; k < 3; k++) Write(Number(goods[k]), new(ends[k], y), 18, color, false, true); y += step; }
        Line("В запасе сейчас", [now.Stores.First, now.Stores.Second, now.Stores.Third], Gold);
        foreach (var (row, text) in CountRows)
        {
            if (row is not { } kind) { Write(text, new(x, y + 3), 18, Dim, true); y += 25; continue; }
            var goods = sum.Of(kind); if (kind is Statistics.Row.Trade && goods.All(g => g == 0)) continue; if (kind is not Statistics.Row.Trade and not Statistics.Row.Gifts and not Statistics.Row.Mined and not Statistics.Row.Tax) goods = [.. goods.Select(Math.Abs)]; Line(text, goods, Ink);
        }
        // The army.
        float left = x + 440, right = ReturnBox.End.X - 24; y = top; float[] at = [right - 180, right - 122, right - 56, right]; string[] columns = ["есть", "нанято", "погибло", "ушло"];
        for (int k = 0; k < 4; k++) Write(columns[k], new(at[k], y), 15, Dim, false, true); y += 22;
        void Men(string text, int[] n, Color color) { Write(text, new(left, y), Fit(_font, text, 18, at[0] - left - 28), color); for (int k = 0; k < 4; k++) Write(Number(n[k]), new(at[k], y), 18, color, false, true); y += 23; }
        var kinds = sum.Units.Keys.Union(now.Units.Keys).OrderByDescending(k => now.Units.GetValueOrDefault(k)).ThenByDescending(k => sum.Units.GetValueOrDefault(k)?.Sum() ?? 0).ThenBy(k => k).ToList();
        int[] Row_(string kind) { var n = sum.Units.GetValueOrDefault(kind) ?? new int[4]; return [now.Units.GetValueOrDefault(kind), n[0], n[1], n[2] + n[3]]; }
        var rows = kinds.Select(k => (Name: k, N: Row_(k))).ToList(); Men("Всего", [.. Enumerable.Range(0, 4).Select(c => rows.Sum(r => r.N[c]))], Gold);
        foreach (var (name, n) in rows.Take(10)) Men(name, n, Ink);
        y = Math.Max(y + 8, top + 22 + 11 * 23); Write("Убито чужих бойцов", new(left, y), 18, Gold); Write(Number(sum.Slain), new(right, y), 18, Gold, false, true); y += 26; Write("Постройки", new(left, y), 18, Dim, true); y += 25;
        foreach (var (text, n) in new[] { ("Стоят сейчас", now.Buildings), ("Разрушены врагом", sum.Buildings[0]), ("Снесены вами", sum.Buildings[1]), ("Захвачены другими", sum.Buildings[2]) })
        { Write(mine || !text.EndsWith("вами") ? text : "Снесены хозяином", new(left, y), 18, Ink); Write(Number(n), new(right, y), 18, Ink, false, true); y += 23; }
        // C166: leave room for the forge switch beside the statistics scope and time.
        if (mine) { Choice(CountScope(false), "Эта карта", !overlay.CountsAll); Choice(CountScope(true), "Весь поход", overlay.CountsAll); }
        string time = mine ? $"{(overlay.CountsAll ? "В мире" : "На карте")}: {Clock(sum.Seconds)}. За игрой: {Clock(overlay.Statistics.Counts.Played)}" : $"На карте {MapAssets.Current}: {Clock(overlay.Statistics.Sum(-1, false).Seconds)}";
        Write(time, new(right, ReturnBox.Position.Y + 520), Fit(_font, time, 18, ReturnBox.End.X - 24 - CountForgeRect.End.X - 12), Dim, false, true);
    }
}
