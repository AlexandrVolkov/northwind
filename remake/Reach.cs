using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using Northwind;

namespace Northwind.Remake;

/// <summary>How far the chosen towers reach: the circle of <see cref="RoundReach"/>, in which the middle of a man must be to be shot. The circles of several towers are joined into one border.</summary>
public static class Reach
{
    public readonly record struct Circle(Vector2 Centre, float Radius);
    /// <summary>Units that strike the next cell have nothing to show.</summary>
    public static bool Shoots(ReadOnlySpan<byte> template) => RoundReach.Shoots(template) && template[0x71] > 0;
    public static Circle Area(Vector2 centre, ReadOnlySpan<byte> template, int radius) => new(centre, RoundReach.Radius(template[3], template[4], radius));
    public static Circle? Of(SkirmishActor a)
    {
        if (!a.Alive || a.ConstructionRemaining > 0) return null;
        if (a.TowerKind == TowerKind.Scout) return Sight(a.Cell, Skirmish.ScoutSight(a));
        return Shoots(a.Parameters) ? Area(a.Position, a.Parameters, a.Parameters[0x72]) : null;
    }
    /// <summary>The scout tower looks the same number of cells to every side of its cell.</summary>
    public static Circle Sight(Vector2I cell, int radius = Skirmish.ScoutRadius) => new((Vector2)cell * 32 + Vector2.One * 16, RoundReach.Radius(1, 1, radius));

    private const int Points = 180;
    /// <summary>The border of the circles together: the parts of every circle that lie in no other.</summary>
    public static List<Vector2[]> Border(IReadOnlyCollection<Circle> circles)
    {
        var lines = new List<Vector2[]>(); var all = circles.Distinct().ToList();
        foreach (var c in all)
        {
            var rim = Enumerable.Range(0, Points).Select(k => c.Centre + Vector2.Right.Rotated(k * Mathf.Tau / Points) * c.Radius).ToArray();
            var open = rim.Select(p => all.TrueForAll(o => o == c || o.Centre.DistanceTo(p) >= o.Radius)).ToArray();
            if (open.All(x => x)) { lines.Add([.. rim, rim[0]]); continue; }
            int start = Array.FindIndex(open, x => !x); var part = new List<Vector2>();
            for (int k = 1; k <= Points; k++)
            {
                int at = (start + k) % Points; if (open[at]) { part.Add(rim[at]); continue; }
                if (part.Count > 1) lines.Add([.. part]); part.Clear();
            }
        }
        return lines;
    }
}
