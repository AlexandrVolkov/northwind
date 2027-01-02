using Godot;
namespace Northwind;

/// <summary>NOT the original, never on in the port (docs/remake.md, «Кольцо башен», 02.01.2027, Alexandr: «можно не обносить каждую башню отдельно забором, а группировать по 3-4 башни»). With <see cref="TowerRings"/>
/// the strong neighbour builds its towers four to a group, 2 × 2 towers (a block of 4 × 4 cells), and one fence of 6 × 6 cells closes the whole group in; a group whose last place cannot be built any more stays of three.
/// The groups stand a cell apart at least, so that men go round them. The places of the groups are kept (<see cref="_clusters"/>), so that the next tower goes into the group begun. An order of the journal.</summary>
public sealed partial class Skirmish
{
    [field: ImageDefault] public bool TowerClusters { get; private set; }
    public void TakeTowerClusters() { if (TowerClusters) return; LogOrder("TowerClusters", null); TowerClusters = true; }
    /// <summary>The groups begun: participant · 65536 + y · 256 + x of the point of its first tower.</summary>
    [ImageDefault] private List<int>? _clusters;
    [ImageDefault] private int[]? _clusterRest;
    private const int CrownOwners = 32;
    public const int ClusterTowers = 4;
    private static Vector2I[] ClusterPoints(Vector2I a) => [a, a + new Vector2I(2, 0), a + new Vector2I(0, 2), a + new Vector2I(2, 2)];
    /// <summary>The fence of 6 × 6 round the block a − 1 .. a + 2: top, bottom, left, right.</summary>
    private static (Vector2I From, Vector2I To)[] ClusterRing(Vector2I a) =>
    [
        (a + new Vector2I(-2, -2), a + new Vector2I(3, -2)), (a + new Vector2I(-2, 3), a + new Vector2I(3, 3)),
        (a + new Vector2I(-2, -1), a + new Vector2I(-2, 2)), (a + new Vector2I(3, -1), a + new Vector2I(3, 2)),
    ];
    public IEnumerable<Vector2I> ClustersOf(int slot) => (_clusters ?? []).Where(c => c >> 16 == slot).Select(c => new Vector2I(c & 0xff, c >> 8 & 0xff));
    private bool TowerAt(List<SkirmishActor> towers, Vector2I p) => towers.Any(t => t.Cell == p);
    /// <summary>The group is as full as it will be: four towers, or three and the last place taken by something else.</summary>
    private bool ClusterDone(int slot, List<SkirmishActor> towers, Vector2I a)
    {
        var points = ClusterPoints(a); int built = points.Count(p => TowerAt(towers, p));
        return built == ClusterTowers || built >= ClusterTowers - 1 && points.Where(p => !TowerAt(towers, p)).All(p => !Free(TowerIndex, slot, p));
    }
    /// <summary>The place of the next tower: the next one of a group begun, else the first of a new group.</summary>
    private Vector2I? ClusterTower(int slot, List<SkirmishActor> own, List<SkirmishActor> towers)
    {
        foreach (var a in ClustersOf(slot))
            foreach (var p in ClusterPoints(a)) if (!TowerAt(towers, p) && Free(TowerIndex, slot, p)) return p;
        // A search that found nothing waits 64 looks (about half a minute with the ring) before the next one: the land may change, the ring grows outwards.
        _clusterRest ??= new int[CrownOwners]; if (_clusterRest[slot] > 0) { _clusterRest[slot]--; return null; }
        var home = own.First(a => a.Index02 == 2).Position; var way = (Threat(slot, home) - home).Normalized();
        var houses = own.Where(a => a.Index02 is not (TowerIndex or FenceTemplate or 7 or 14 or 25)).ToList(); if (houses.Count == 0) return null;
        float edge = houses.Max(a => a.Position.DistanceTo(home)) / 32, middle = houses.Select(a => a.Position.DistanceTo(home) / 32).OrderBy(d => d).ElementAt(houses.Count / 2);
        var walker = Actors.FirstOrDefault(a => a.Alive && !a.Structure && a.Record[3] == slot); var anchors = ClustersOf(slot).ToList(); Vector2I? best = null; float worth = float.MinValue;
        static float Apart(float a, float b) => Math.Abs(Mathf.Wrap(a - b, -Mathf.Pi, Mathf.Pi));
        for (int k = 0; k < 96; k++)
            for (float reach = 4; reach <= edge + 12 + anchors.Count; reach += 1)   // every group lets the ring reach a cell further
            {
                float angle = k * Mathf.Tau / 96; var a = (Vector2I)(home / 32 + Vector2.FromAngle(angle) * reach).Round(); var centre = (Vector2)(a + Vector2I.One) * 32;
                float gap = anchors.Count == 0 ? Mathf.Pi : anchors.Min(c => Apart(((Vector2)(c + Vector2I.One) * 32 - home).Angle(), angle)), score = 4 * gap + 0.6f * Vector2.FromAngle(angle).Dot(way) - 0.4f * Math.Abs(reach - (middle + 4));
                if (score <= worth || anchors.Any(c => Math.Max(Math.Abs(c.X - a.X), Math.Abs(c.Y - a.Y)) < 7) || towers.Any(t => t.Cell.X >= a.X - 3 && t.Cell.X <= a.X + 4 && t.Cell.Y >= a.Y - 3 && t.Cell.Y <= a.Y + 4)) continue;
                if (!ClusterPoints(a).All(p => Free(TowerIndex, slot, p)) || walker != null && !ClusterFits(slot, walker, a)) continue;
                worth = score; best = a;
            }
        if (best is not { } found) { _clusterRest[slot] = 64; return null; }
        (_clusters ??= []).Add(slot << 16 | found.Y << 8 | found.X); return found;
    }
    /// <summary>The fence of the group can stand, and men still go round it.</summary>
    private bool ClusterFits(int slot, SkirmishActor walker, Vector2I a)
    {
        var closed = new HashSet<Vector2I>(ClusterRing(a).SelectMany(Cells)); for (int y = -1; y <= 2; y++) for (int x = -1; x <= 2; x++) closed.Add(a + new Vector2I(x, y));
        foreach (var c in ClusterRing(a).SelectMany(Cells)) if (!Inside(c) || !CanStand(walker, c) || !Free(FenceTemplate, slot, c)) return false;
        return Joined(walker, a + new Vector2I(-3, 0), a + new Vector2I(4, 0), closed) && Joined(walker, a + new Vector2I(0, -3), a + new Vector2I(0, 4), closed);
    }
    /// <summary>The next side of the fence of a finished group that is still open and can be built now.</summary>
    private (Vector2I From, Vector2I To)? ClusterSide(int slot, List<SkirmishActor> towers)
    {
        var fences = Actors.Where(a => a.Alive && a.Index02 == FenceTemplate && a.Record[3] == slot).Select(a => a.Cell).ToHashSet();
        foreach (var a in ClustersOf(slot))
        {
            if (!ClusterDone(slot, towers, a) || ClusterPoints(a).Any(p => towers.Any(t => t.Cell == p && t.ConstructionRemaining > 0))) continue;
            foreach (var side in ClusterRing(a))
            {
                var open = Cells(side).Where(c => !fences.Contains(c)).ToList(); if (open.Count == 0) continue;
                ClearRingCells(slot, a + Vector2I.One, open);
                if (open.All(c => Free(FenceTemplate, slot, c))) return (open[0], open[^1]) is var (f, t) && (f.X == t.X || f.Y == t.Y) && open.Count == Math.Max(Math.Abs(t.X - f.X), Math.Abs(t.Y - f.Y)) + 1 ? (f, t) : (open[0], open[0]);
            }
        }
        return null;
    }
}
public sealed partial class Skirmish
{
    internal string ClusterStatsForTest(int slot)
    {
        var own = Actors.Where(a => a.Alive && a.Structure && a.Record[3] == slot).ToList(); var towers = own.Where(a => a.Index02 == TowerIndex).ToList(); var home = own.First(a => a.Index02 == 2).Position;
        var houses = own.Where(a => a.Index02 is not (TowerIndex or FenceTemplate or 7 or 14 or 25)).ToList(); float edge = houses.Max(a => a.Position.DistanceTo(home)) / 32;
        var walker = Actors.FirstOrDefault(a => a.Alive && !a.Structure && a.Record[3] == slot); var anchors = ClustersOf(slot).ToList(); int outside = 0, near = 0, notFree = 0, ring = 0, ok = 0;
        for (int k = 0; k < 96; k++) for (float reach = 4; reach <= edge + 12 + anchors.Count; reach += 1)
        {
            var a = (Vector2I)(home / 32 + Vector2.FromAngle(k * Mathf.Tau / 96) * reach).Round();
            if (!Inside(a)) { outside++; continue; }
            if (anchors.Any(c => Math.Max(Math.Abs(c.X - a.X), Math.Abs(c.Y - a.Y)) < 7) || towers.Any(t => t.Cell.X >= a.X - 3 && t.Cell.X <= a.X + 4 && t.Cell.Y >= a.Y - 3 && t.Cell.Y <= a.Y + 4)) { near++; continue; }
            if (!ClusterPoints(a).All(p => Free(TowerIndex, slot, p))) { notFree++; continue; } if (walker != null && !ClusterFits(slot, walker, a)) { ring++; continue; } ok++;
        }
        return $"edge {edge:0}, rest {_clusterRest?[slot]}, outside {outside}, near {near}, notFree {notFree}, ring {ring}, ok {ok}, walker {walker != null}";
    }
}
