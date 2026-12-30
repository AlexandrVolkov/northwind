using Godot;
namespace Northwind.Remake;

/// <summary>How many men work at each mine and for each sawmill of the player (docs/remake.md, «Рабочие у шахт и лесопилок»): a mine counts those sent to it, a sawmill the cutters whose trees are nearest to it.</summary>
public static class Crews
{
    public static Dictionary<uint, int> Count(Skirmish b)
    {
        var counts = new Dictionary<uint, int>(); var mills = b.Actors.Where(a => a is { Team: 0, Alive: true, Structure: true, ConstructionRemaining: <= 0 } && a.Index02 == 4).ToList();
        foreach (var w in b.Actors.Where(a => a is { Team: 0, Alive: true, Worker: true } && a.LastJob != null))
        {
            var job = w.LastJob!;
            if (job.Kind == WorkerJobKind.Mine) { counts[job.Id] = counts.GetValueOrDefault(job.Id) + 1; continue; }
            if (mills.Count == 0) continue; var mill = mills.OrderBy(m => Math.Max(Math.Abs(m.Cell.X - job.Cell.X), Math.Abs(m.Cell.Y - job.Cell.Y))).ThenBy(m => m.Id).First();
            counts[mill.Id] = counts.GetValueOrDefault(mill.Id) + 1;
        }
        return counts;
    }
    public static string Words(int n) => (n % 10, n % 100) switch { (1, not 11) => $"{n} рабочий", (>= 2 and <= 4, < 12 or > 14) => $"{n} рабочих", _ => $"{n} рабочих" };
}
public partial class RemakeOverlay
{
    private (long Time, Dictionary<uint, int> Counts) _crews = (-1, []);
    private void DrawCrews(Rect2 view, IReadOnlyList<SkirmishActor> visible)   // G195
    {
        if (!RemakeSettings.On("crews")) return; var b = game.Battle; long now = b.UpdatesRun / 16; if (_crews.Time != now) _crews = (now, Crews.Count(b));
        float vMinX = view.Position.X, vMinY = view.Position.Y, vMaxX = view.End.X, vMaxY = view.End.Y;
        for (int i = 0; i < visible.Count; i++)
        {
            var a = visible[i];
            if (a.Team != 0 || !a.Alive || !a.Structure || a.ConstructionRemaining > 0) continue;
            if (!Skirmish.IsMine(a) && a.Index02 != 4) continue;
            var pos = a.Position;
            if (pos.X < vMinX || pos.X > vMaxX || pos.Y < vMinY || pos.Y > vMaxY) continue;
            int n = _crews.Counts.GetValueOrDefault(a.Id); var box = game.Battle.Bounds(a); string text = n == 0 ? "нет рабочих" : Crews.Words(n);
            var at = new Vector2(pos.X - 150, box.Position.Y - 14); var tone = n == 0 ? RemakeSettings.Warn.Lightened(.2f) : new Color("e8dcc0");
            DrawStringOutline(ThemeDB.FallbackFont, at, text, HorizontalAlignment.Center, 300, 12, 4, new Color(0, 0, 0, .85f)); DrawString(ThemeDB.FallbackFont, at, text, HorizontalAlignment.Center, 300, 12, tone);
        }
    }
    private (int Key, List<(Vector2 From, Vector2 To)> Lines) _home = (0, []);
    /// <summary>The border of the player's settlement, always (docs/remake.md, «Граница поселения»): the same line as while a building is placed.</summary>
    public List<(Vector2 From, Vector2 To)> HomeBorder()
    {
        var b = game.Battle; if (!b.HasPlayer || !RemakeSettings.On("border")) return [];
        var circles = b.ReachCentres().ToArray(); int key = circles.Aggregate(17, (h, c) => HashCode.Combine(h, c.Centre, c.Radius));
        if (key == _home.Key) return _home.Lines;
        const int Parts = 120; var lines = new List<(Vector2, Vector2)>();
        foreach (var (c, radius) in circles)
            for (int k = 0; k < Parts; k++)
            {
                var from = c + Vector2.Right.Rotated(k * Mathf.Tau / Parts) * radius; var to = c + Vector2.Right.Rotated((k + 1) * Mathf.Tau / Parts) * radius; var middle = (from + to) / 2;
                if (!circles.Any(o => (o.Centre != c || o.Radius != radius) && o.Centre.DistanceTo(middle) < o.Radius - 1)) lines.Add((from, to));
            }
        _home = (key, lines); return lines;
    }
    private void DrawHome(Rect2 view)
    {
        if (game.PlacingBuilding) return; var color = new Color("ffd36b", .3f);
        foreach (var (from, to) in HomeBorder()) if (view.HasPoint(from) || view.HasPoint(to)) DrawLine(from, to, color, 1.5f, true);
    }
}
