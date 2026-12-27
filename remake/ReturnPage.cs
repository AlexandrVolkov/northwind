using Godot;
namespace Northwind.Remake;

/// <summary>Where the player has stopped (№ 68): shown over the map after a save has been loaded, the time stands until a key or a click.</summary>
public partial class RemakePanel
{
    public (string Head, List<string> Tasks, List<string> Waiting, List<string> Events) Summary()
    {
        var b = game.Battle; var journal = overlay.Journal; var own = b.Actors.Where(a => a is { Team: 0, Alive: true }).ToList(); int minutes = (int)(b.Elapsed / 60), men = own.Count(a => !a.Structure && !a.Worker), workers = own.Count(a => a.Worker), houses = own.Count(a => a.Structure);
        string When(Chronicle.Entry e) => $"{(e.Map == MapAssets.Current ? "" : $"карта {e.Map}, ")}{e.Seconds / 60}:{e.Seconds % 60:00}  "; var waits = journal.Talks.Where(e => journal.Waits(e) && e.Type >= 33).ToList();
        return ($"Карта {MapAssets.Current}, вы на ней {(minutes < 60 ? $"{minutes} мин" : $"{minutes / 60} ч {minutes % 60} мин")}. Воинов {men}, рабочих {workers}, построек {houses}.",
            [.. journal.Tasks.TakeLast(3).Reverse().Select(e => $"{e.Name}: {e.Text}")], [.. waits.TakeLast(3).Select(e => $"{e.Name}: {e.Text}")], [.. journal.Events.TakeLast(5).Reverse().Select(e => When(e) + e.Text)]);
    }
    private void DrawSummary()
    {
        if (!overlay.SummaryOpen || !overlay.MapActive) return; DrawBox(); var (head, tasks, waiting, events) = Summary(); float x = ReturnBox.Position.X + 24, y = ReturnBox.Position.Y + 14, room = ReturnBox.Size.X - 48, end = ReturnBox.End.Y - 48;
        Write("Где вы остановились", new(x, y), 27, Gold, true); y += 42; Write(head, new(x, y), Fit(_font, head, 20, room), Ink); y += 36;
        void Part(string title, List<string> lines, string none, Color tone)
        {
            if (y + 54 > end || lines.Count == 0 && none == "") return; Write(title, new(x, y), 21, tone, true); y += 28; if (lines.Count == 0) { Write(none, new(x, y), 19, Dim); y += 34; return; }
            foreach (string line in lines) { var rows = Wrap(line, 19, room - 16); if (rows.Count > 2) rows = [rows[0], rows[1] + "…"]; if (y + rows.Count * 24 > end) break; foreach (string row in rows) { Write(row, new(x + 16, y), 19, Ink); y += 24; } y += 4; } y += 8;
        }
        Part("Ждут вашего ответа", waiting, "", new Color("ffc07a")); Part("Просьбы и советы", tasks, "Пока никто ни о чём не просил", Gold); Part("Последние события", events, "Событий пока не было", Gold);
        const string foot = "Любая клавиша или щелчок: играть дальше"; Write(foot, new(ReturnBox.GetCenter().X - TextWidth(_font, foot, 20) / 2, ReturnBox.End.Y - 38), 20, Dim);
    }
}
public partial class RemakeOverlay
{
    /// <summary>The window «Где вы остановились» is open.</summary>
    public bool SummaryOpen { get; private set; }
    public void ShowSummary(bool open) { if (open) { SettingsPage = null; ReturnList = null; JournalPage = null; TrekOpen = BribeOpen = false; } SummaryOpen = open; }
}
