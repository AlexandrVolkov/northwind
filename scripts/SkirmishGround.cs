using Godot;
namespace Northwind;

/// <summary>The ground of a settlement, NOT as in the original (docs/remake.md, asked for by the user, 27.12): the workers cut the bushes, and every building carries the border of the settlement further. The port has both rules off.</summary>
public sealed partial class Skirmish
{
    /// <summary>A bush or a lone tree of the scenery (the forest class with the subtype 8): the original neither fells it nor lets a building stand on it.</summary>
    public bool Bush(Vector2I cell) => Rules.ClearBushes && Inside(cell) && OriginalForestryRules.TerrainCode(OriginalForestryRules.Property(_properties, Map.Cells[cell.Y * Map.Width + cell.X])) == 0x801;
    /// <summary>What a worker can be sent to cut.</summary>
    public bool Fellable(Vector2I cell) => Harvestable(cell) || Bush(cell);
    /// <summary>The worker has cut the bush: grass grows in its place (a tree of four cells goes at once), he carries nothing home and goes on with the next bush near by.</summary>
    private bool ClearBush(SkirmishActor worker)
    {
        var first = TreeOf(worker); if (!Bush(first)) return false; var cells = new List<Vector2I> { first };
        for (int k = 0; k < cells.Count && cells.Count < 4; k++) foreach (var d in new[] { Vector2I.Up, Vector2I.Down, Vector2I.Left, Vector2I.Right }) if (cells.Count < 4 && Bush(cells[k] + d) && !cells.Contains(cells[k] + d)) cells.Add(cells[k] + d);
        if (Bush(worker.Cell) && !cells.Contains(worker.Cell)) cells.Add(worker.Cell);   // and the one he stands in
        var grass = cells.Select(PlainNear).ToList();
        for (int k = 0; k < cells.Count; k++) if (grass[k] is { } tile) { int at = cells[k].Y * Map.Width + cells[k].X; Map.Cells[at] = Map.Cells[at] & 0xffff0000 | tile; TerrainRevision++; ClearedGroves.Add(cells[k]); }
        worker.Record[0x34] = 0; WriteOrder(worker, 0x40);   // 61C7: he stands
        if (worker.Clearing && NearestFreeTree(worker, first, 6) is { } next) OrderWorker(worker, new(9, 0x58, 0x50f4), next); else worker.Clearing = false;
        return true;
    }

    /// <summary>The nearest plain ground: a bush is drawn on it and not blended into its neighbours, so its tile takes the place of the bush.</summary>
    private ushort? PlainNear(Vector2I cell)
    {
        for (int r = 1; r <= 12; r++) for (int y = -r; y <= r; y++) for (int x = -r; x <= r; x += Math.Abs(y) == r ? 1 : 2 * r)
        {
            var c = cell + new Vector2I(x, y); if (!Inside(c)) continue; uint tile = Map.Cells[c.Y * Map.Width + c.X] & 0xffff, d = OriginalForestryRules.Property(_properties, tile);
            if (OriginalForestryRules.TerrainCode(d) == 0 && (byte)(d >> 16) == (byte)(d >> 24) && (d >> 16 & 15) == (d >> 20 & 15)) return (ushort)tile;
        }
        return null;
    }

    /// <summary>The buildings that carry the border: all but the fences, the gates and the bridges.</summary>
    public IEnumerable<(Vector2 Centre, float Radius)> ReachCentres(SkirmishActor? without = null)
    {
        yield return (PlayerCastle.Position, ReachOf(PlayerCastle)); if (!Rules.GrowingReach) yield break;
        foreach (var a in Actors) if (a != PlayerCastle && a != without && a is { Team: 0, Standing: true, Structure: true, ConstructionRemaining: <= 0 } && a.Index02 is not (-1 or 5 or 7 or 14 or 19 or 25)) yield return (a.Position, ReachOf(a));
    }
    private bool InReach(Vector2 point, SkirmishActor? without = null) => ReachCentres(without).Any(c => c.Centre.DistanceTo(point) <= c.Radius);
    /// <summary>Nothing but men stands on ground that suits the building: they will go away.</summary>
    private bool OnlyMen(TemplateEntry template, Vector2I cell)
    {
        if (!Inside(cell)) return false; int count = Map.Width * Map.Height, at = cell.Y * Map.Width + cell.X;
        for (int plane = 0; plane < 3; plane++) if (Occupancy.Cells[plane * count + at] is not 0 and var who && ActorOf(who) is not { Structure: false, Scenery: false }) return false;
        return template.Construction.TerrainMask[_properties[(int)(Map.Cells[at] & 0xffff) * 8] & 7] != 0;
    }
    /// <summary>A building could stand here if the workers cut the bushes; false when nothing or something else is in the way.</summary>
    public bool WantsClearing(TemplateEntry template, Vector2I cell, out List<Vector2I> bushes)
    {
        bushes = []; int w = template.Construction.FootprintWidth, h = template.Construction.FootprintHeight; if (!PlayerCastle.Alive || NearCastleOnly(template) && !InReach((Vector2)cell * 32 + Vector2.One * 16)) return false;
        for (int k = 0; k < w * h; k++) { var at = cell - new Vector2I(w / 2, h / 2) + new Vector2I(k % w, k / w); if (Bush(at)) bushes.Add(at); else if (!BuildCellFree(template, at) && !OnlyMen(template, at)) return false; }
        return bushes.Count > 0;
    }
}
