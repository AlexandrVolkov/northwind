using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>The guidance (the port's AStar, docs/flow.md) recognises a closed place from its own side instead of searching the whole map from the unit: the way is the same as that of the plain search over the rings.</summary>
    private void GuidanceWayChecks()
    {
        static Vector2I[] Plain(AStarGrid2D grid, Vector2I from, Vector2I goal)
        {
            var way = grid.IsPointSolid(goal) ? [] : grid.GetIdPath(from, goal);
            for (int r = 1; way.Count == 0 && r <= 8; r++)
                for (int dy = -r; dy <= r && way.Count == 0; dy++)
                    for (int dx = -r; dx <= r && way.Count == 0; dx++)
                    {
                        var near = goal + new Vector2I(dx, dy);
                        if (Math.Max(Math.Abs(dx), Math.Abs(dy)) != r || !grid.IsInBoundsv(near) || grid.IsPointSolid(near)) continue;
                        way = grid.GetIdPath(from, near);
                    }
            return [.. way];
        }
        var random = new Random(24); int same = 0, direct = 0, moved = 0, none = 0; const int Cases = 600;
        for (int n = 0; n < Cases; n++)
        {
            int size = 40; using var grid = Skirmish.NewGuidanceGrid(size, size); int percent = 30 + n % 5 * 10;
            for (int y = 0; y < size; y++) for (int x = 0; x < size; x++) grid.SetPointSolid(new(x, y), random.Next(100) < percent);
            var from = new Vector2I(random.Next(size), random.Next(size)); var goal = new Vector2I(random.Next(size), random.Next(size)); grid.SetPointSolid(from, false);
            var plain = Plain(grid, from, goal); var way = Skirmish.GuidanceWay(grid, from, goal);
            if (plain.SequenceEqual(way)) same++;
            if (plain.Length == 0) none++; else if (plain[^1] == goal) direct++; else moved++;
        }
        Check(same == Cases && direct > 50 && moved > 50 && none > 50, $"The way of the guidance is that of the plain search ({same} of {Cases}: {direct} to the goal, {moved} beside it, {none} without a way)");
    }
}
