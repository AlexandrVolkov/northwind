using Godot;
namespace Northwind.Remake;

/// <summary>«Построиться»: the swordsmen and the horsemen in front, the archers behind them, then the machines, the leader and the workers, with the face to the side of the click. Every one gets an ordinary «Идти» to his own cell.
/// The computer of the original has such lines (docs/formations.md), but only for nine men.</summary>
public static class Formation
{
    public sealed record Place(SkirmishActor Unit, Vector2I Cell);
    private static int Row(SkirmishActor a) => a.Worker ? 4 : a.Hero ? 3 : a.Parameters[3] > 2 || a.Parameters[4] > 2 || a.Source.TemplateName is "Катапульта" or "Баллиста" ? 2 : Fighter.Range(a) > 1 ? 1 : 0;
    /// <summary>The step of one of the eight sides from the squad to the click.</summary>
    private static Vector2I Side(Vector2 way) => way.LengthSquared() < 1 ? Vector2I.Down : new(Mathf.RoundToInt(Mathf.Cos(Eighth(way))), Mathf.RoundToInt(Mathf.Sin(Eighth(way))));
    private static float Eighth(Vector2 way) => Mathf.Round(way.Angle() / (Mathf.Pi / 4)) * Mathf.Pi / 4;

    /// <summary>The front line stands across the way, its middle in the cell of the click.</summary>
    public static List<Place> Plan(Skirmish b, IEnumerable<uint> ids, Vector2I front)
    {
        var units = ids.Select(b.Find).OfType<SkirmishActor>().Where(a => a is { Team: 0, Alive: true, Structure: false }).OrderBy(a => a.Id).ToList(); if (units.Count == 0) return [];
        var from = units.Aggregate(Vector2.Zero, (sum, a) => sum + (Vector2)a.Cell) / units.Count; var side = Side((Vector2)front - from); var along = new Vector2I(-side.Y, side.X);
        int wide = Math.Clamp(Mathf.CeilToInt(Mathf.Sqrt(units.Count * 2.5f)), 3, 12), depth = 0; var used = new HashSet<Vector2I>(); var plan = new List<Place>();
        foreach (var row in units.GroupBy(Row).OrderBy(g => g.Key))
        {
            int gap = row.Key == 2 ? 2 : 1, room = Math.Max(1, wide / gap);
            // Whoever stands more to the left goes to the left, so nobody's way crosses another's.
            var line = row.OrderBy(a => ((Vector2)a.Cell).Dot(along)).ThenBy(a => a.Id).ToList();
            for (int k = 0; k < line.Count; k += room)
            {
                var men = line.Skip(k).Take(room).ToList();
                for (int m = 0; m < men.Count; m++)
                {
                    var cell = front - side * depth + along * ((2 * m - men.Count + 1) * gap / 2);
                    if (Near(b, men[m], cell, used) is { } free) { used.Add(free); plan.Add(new(men[m], free)); }
                }
                depth += gap;
            }
        }
        return plan;
    }
    private static Vector2I? Near(Skirmish b, SkirmishActor unit, Vector2I cell, HashSet<Vector2I> used)
    {
        for (int r = 0; r <= 4; r++) for (int y = -r; y <= r; y++) for (int x = -r; x <= r; x++)
            if (Math.Max(Math.Abs(x), Math.Abs(y)) == r && cell + new Vector2I(x, y) is var c && !used.Contains(c) && b.Inside(c) && (b.CanStand(unit, c) || b.Actors.Any(a => a.Cell == c && a is { Team: 0, Alive: true, Structure: false }))) return c;
        return null;
    }
    public static bool Order(Skirmish b, IEnumerable<uint> ids, Vector2I front)
    {
        var plan = Plan(b, ids, front); if (plan.Count == 0) return false;
        AttackMove.LeaveSquads(b, plan.Select(p => p.Unit)); int sent = 0; foreach (var (unit, cell) in plan) if (unit.Cell == cell && unit.Goal == null || b.Move([unit.Id], cell) > 0) sent++;
        return sent > 0;
    }
}
