using Godot;
namespace Northwind.Remake;

/// <summary>The window «Журнал» of the panel: the peoples, the talks, the events, the aims, the statistics (CountPages.cs).</summary>
public partial class RemakePanel
{
    private static readonly string[] Sheets = ["Народы", "Разговоры", "События", "Цели", "Статистика"];
    public Rect2 SheetRect(int page) => new(ReturnBox.Position + new Vector2(24 + page * 138, 12), new Vector2(132, 36));
    /// <summary>«Переговоры»: the windows of the port.</summary>
    public Rect2 ParleyRect => new(ReturnBox.Position + new Vector2(24, 506), new Vector2(170, 38));
    private const float Top = 62, Foot = 548;
    private readonly List<(Rect2 Row, Chronicle.Entry Entry)> _lines = [];
    /// <summary>The lines on the screen that lead to a place of this map.</summary>
    public IReadOnlyList<(Rect2 Row, Chronicle.Entry Entry)> JournalLines => _lines;

    private void PressJournal(Vector2 p, int page)
    {
        for (int k = 0; k < Sheets.Length; k++) if (SheetRect(k).HasPoint(p)) { overlay.ShowJournal(k); return; }
        if (page == 0 && ParleyRect.HasPoint(p)) { overlay.ShowJournal(null); overlay.OpenDiplomacy(); return; }
        if (page == 0 && BribeEntry.HasPoint(p) && game.Battle.Rules.Bribes) { overlay.ShowBribe(true); return; }
        if (page == 4) { PressCounts(p); return; }
        if (_lines.FirstOrDefault(l => l.Row.HasPoint(p)) is { Entry: { } entry }) { overlay.ShowJournal(null); game.FocusWorld(new(entry.X, entry.Y)); }
    }
    private List<string> Wrap(string text, float size, float room, bool bold = false)
    {
        var lines = new List<string>(); string line = "";
        foreach (string word in text.Split(' ')) { string longer = line == "" ? word : line + " " + word; if (line != "" && TextWidth(bold ? _bold : _font, longer, size) > room) { lines.Add(line); line = word; } else line = longer; }
        lines.Add(line); return lines;
    }
    private void DrawJournal()
    {
        _lines.Clear(); if (overlay.JournalPage is not { } page || !overlay.MapActive) return;
        DrawBox(); for (int k = 0; k < Sheets.Length; k++) Choice(SheetRect(k), Sheets[k], k == page); Write(KeySettings.Name("journal"), new(ReturnBox.End.X - 24, ReturnBox.Position.Y + 16), 21, Dim, false, true);
        if (page == 0) DrawPeoples(); else if (page == 4) DrawCounts(); else if (page == 3) DrawAims(); else DrawEntries([.. (page == 1 ? overlay.Journal.Talks : overlay.Journal.Events).Reverse()], page == 1 ? "Пока никто с вами не говорил" : "Пока ничего не случилось", Top);
    }
    private void DrawPeoples()
    {
        var journal = overlay.Journal; var peoples = journal.Peoples.ToList(); float y = ReturnBox.Position.Y + Top, x = ReturnBox.Position.X + 24, room = ReturnBox.Size.X - 48;
        if (peoples.Count == 0) Write("Вы пока ни с кем не познакомились", new(x, y + 6), 20, Dim);
        int shown = 6; overlay.JournalScroll = Math.Clamp(overlay.JournalScroll, 0, Math.Max(0, peoples.Count - shown));
        foreach (int people in peoples.Skip(overlay.JournalScroll).Take(shown))
        {
            var r = new Rect2(x, y, room, 68); Box(r, Well, Edge); int sprite = game.Battle.ParticipantRecord(people)[0xb8];
            if (sprite <= 31) Cut("hero_portraits", _heroes.Region(0xc3 + sprite - _heroes.FirstSprite), new Rect2(x + 5, y + 5, 58, 58), .92f, Colors.White);
            var (kind, text) = journal.Relation(people); var color = kind switch { 0 => RemakeSettings.Bad.Lightened(.2f), 2 or 4 => RemakeSettings.Good.Lightened(.15f), 3 => RemakeSettings.Warn, _ => Ink };
            Write(journal.NameOf(people), new(x + 76, y + 4), Fit(_bold, journal.NameOf(people), 21, 166), Ink, true); Write(text, new(x + 76, y + 34), 20, color, true);
            var foes = journal.Foes(people); var allies = journal.Allies(people); float at = x + 250, wide = r.End.X - at - 10;
            string bonds = string.Join(". ", new[] { foes.Count > 0 ? "Воюет: " + string.Join(", ", foes.Select(journal.NameOf)) : "", allies.Count > 0 ? "В союзе: " + string.Join(", ", allies.Select(journal.NameOf)) : "" }.Where(s => s != "")); if (bonds == "") bonds = "С другими знакомыми вам народами не воюет";
            Write(bonds, new(at, y + 3), Fit(_font, bonds, 17, wide), Dim);
            if (journal.Talks.LastOrDefault(e => e.Who == people && !e.Mine) is { } said) Write($"Сказал: {said.Text}", new(at, y + 23), Fit(_font, $"Сказал: {said.Text}", 17, wide), Ink);
            if (journal.Talks.LastOrDefault(e => e.Who == people && e.Mine) is { } mine) Write($"Вы: {mine.Text}", new(at, y + 43), Fit(_font, $"Вы: {mine.Text}", 17, wide), Gold);
            y += 73;
        }
        Choice(ParleyRect, "Переговоры", false); if (game.Battle.Rules.Bribes) Choice(BribeEntry, "Подкуп", false); if (peoples.Count > shown) Write($"Колесо мыши листает, народов: {peoples.Count}", new(ReturnBox.End.X - 24, ParleyRect.Position.Y + 8), 18, Dim, false, true);
    }
    private void DrawAims()
    {
        float x = ReturnBox.Position.X + 24, y = ReturnBox.Position.Y + Top, room = ReturnBox.Size.X - 48;
        foreach (string text in new[] { "Поход выигран, когда ваш человек войдёт в выход пещеры дракона на карте 10. С карты предводитель уходит через её край.", MapAssets.Current == 10 ? "Вы в пещере дракона: ищите выход." : $"Сейчас карта {MapAssets.Current}. Соседние карты видны на карте похода." })
            foreach (string line in Wrap(text, 19, room)) { Write(line, new(x, y), 19, Ink); y += 25; }
        y += 10; Write("Просьбы и советы", new(x, y), 21, Gold, true); DrawEntries([.. overlay.Journal.Tasks.Reverse()], "Пока никто ни о чём не просил", y + 32 - ReturnBox.Position.Y);
    }
    private void DrawEntries(List<Chronicle.Entry> entries, string none, float from)
    {
        float x = ReturnBox.Position.X + 24, y = ReturnBox.Position.Y + from, end = ReturnBox.Position.Y + Foot, room = ReturnBox.Size.X - 48 - 128;
        if (entries.Count == 0) { Write(none, new(x, y), 20, Dim); return; }
        overlay.JournalScroll = Math.Clamp(overlay.JournalScroll, 0, entries.Count - 1);
        foreach (var entry in entries.Skip(overlay.JournalScroll))
        {
            string who = entry.Who < 0 ? "" : entry.Mine ? $"Вы, {entry.Name}: " : $"{entry.Name}: "; bool waits = overlay.Journal.Waits(entry) && entry.Type >= 33; var lines = Wrap(who + entry.Text + (waits ? " (ждёт ответа)" : ""), 19, room);
            float high = lines.Count * 24 + 8; if (y + high > end) break;
            bool leads = entry.X >= 0 && entry.Map == MapAssets.Current; var r = new Rect2(x - 8, y - 2, ReturnBox.Size.X - 32, high - 2); bool over = leads && r.HasPoint(Mouse); if (leads) _lines.Add((r, entry)); if (over) DrawRect(S(r), new Color(Gold, .16f));
            Write($"к.{entry.Map}  {entry.Seconds / 60}:{entry.Seconds % 60:00}", new(x, y + 1), 17, Dim); foreach (string line in lines) { Write(line, new(x + 122, y), 19, entry.Mine ? Gold : entry.Who < 0 && entry.Type < 0 && entry.X < 0 ? Dim : Ink); y += 24; }
            y += 8;
        }
    }
}
