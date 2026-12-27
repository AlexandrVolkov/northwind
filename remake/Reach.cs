using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using Northwind;

namespace Northwind.Remake;

/// <summary>How far the chosen shooters and towers reach. The original looks for an enemy in a rectangle of cells (D895: the size DAT[3], DAT[4] of the unit and DAT[72] cells on every side),
/// so the border is drawn along the cells and not as a circle; the rectangles of a squad are joined into one.</summary>
public static class Reach
{
    /// <summary>Units that strike the next cell have nothing to show.</summary>
    public static bool Shoots(ReadOnlySpan<byte> template) => template[0x72] > 1 && template[0x71] > 0;
    public static Rect2I Area(Vector2I cell, ReadOnlySpan<byte> template, int radius)
    {
        var size = new Vector2I(template[3] + 2 * radius, template[4] + 2 * radius); return new Rect2I(cell - size / 2, size);
    }
    public static Rect2I? Of(SkirmishActor a)
    {
        if (!a.Alive || a.ConstructionRemaining > 0) return null;
        if (a.TowerKind == TowerKind.Scout) return Sight(a.Cell, Skirmish.ScoutSight(a));
        return Shoots(a.Parameters) ? Area(a.Cell, a.Parameters, a.Parameters[0x72]) : null;
    }
    /// <summary>The scout tower looks the same number of cells to every side of its middle.</summary>
    public static Rect2I Sight(Vector2I cell, int radius = Skirmish.ScoutRadius) => new(cell - Vector2I.One * radius, Vector2I.One * (2 * radius + 1));

    /// <summary>The border of the areas together: the sides of cells with an area on one hand only.</summary>
    public static List<(Vector2I From, Vector2I To)> Border(IReadOnlyCollection<Rect2I> areas)
    {
        var lines = new List<(Vector2I, Vector2I)>(); if (areas.Count == 0) return lines;
        var all = areas.Aggregate((a, b) => a.Merge(b)); int w = all.Size.X + 2, h = all.Size.Y + 2; var inside = new bool[w * h];
        foreach (var a in areas)
            for (int y = 0; y < a.Size.Y; y++) Array.Fill(inside, true, (a.Position.Y - all.Position.Y + y + 1) * w + a.Position.X - all.Position.X + 1, a.Size.X);
        var corner = all.Position - Vector2I.One;
        for (int y = 1; y < h; y++)
            for (int x = 1; x < w; x++)
            {
                if (inside[y * w + x] != inside[(y - 1) * w + x]) Add(new(x, y), new(x + 1, y));
                if (inside[y * w + x] != inside[y * w + x - 1]) Add(new(x, y), new(x, y + 1));
            }
        return lines;
        void Add(Vector2I a, Vector2I b) => lines.Add((a + corner, b + corner));
    }
}
