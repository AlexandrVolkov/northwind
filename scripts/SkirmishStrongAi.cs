using System.Buffers.Binary;
using Godot;
namespace Northwind;

/// <summary>The strong settlement of the remake (NOT the original's, asked for by the user, 26.12; <see cref="SkirmishRules.AiLevel"/>, 0 in the port). It stands on the improved AI (docs/ai-modes.md) and gives its
/// orders through the lists of the original's planner, so everything is paid for and built by the castle and the factory as before. With the level grow the farms, the mines and the sawmills it wants, its towers and
/// fences, and the size of its waves; on the first maps it comes late and in small troops.</summary>
public sealed partial class Skirmish
{
    /// <summary>The level the settlements play at: that of the map, or 10 once <see cref="TopAi"/> is taken on a map with the strong AI.</summary>
    private int Level => TopAi && MapLevel > 0 ? 10 : MapLevel;
    /// <summary>The level of the map itself (<see cref="SkirmishRules.AiLevel"/>): it keeps the terms of the peace.</summary>
    private int MapLevel => Math.Clamp(Rules.AiLevel, 0, 10);
    /// <summary>NOT the original (docs/remake.md, asked for by the user, 28.12): every settlement of the strong AI plays at the highest level, 10, as on the last maps. An order of the journal, so it works in the maps begun before it.</summary>
    [field: ImageDefault] public bool TopAi { get; private set; }
    public void TakeTopAi() { if (TopAi || MapLevel == 0) return; LogOrder("TopAi", null); TopAi = true; }
    private double WavePause => Level == 0 ? 90 : 330 - 24 * Level;
    /// <summary>Nobody marches before this moment of the map.</summary>
    private double FirstWave => Level == 0 ? 0 : 1020 - 90 * Level;
    /// <summary>How many of the ready soldiers go; the strong AI keeps a third at home for the defence.</summary>
    private int WaveTake(int ready) => Level == 0 ? Math.Max(WaveStrength / 2, ready * 4 / 5) : Math.Min(Math.Max(WaveStrength / 2, ready * 2 / 3), 6 + 5 * Level);

    private const byte FenceTemplate = 5, TowerIndex = 13;
    /// <summary>The key (+1) of the orders of this class in the list +34F of the planner.</summary>
    private const byte StrongKey = 0x71;
    /// <summary>Towers with a machine or a scout, also where the scenario has given enough plain ones.</summary>
    public int CrownsWanted => Level < 3 || !Rules.TowerKinds ? 0 : Level / 2;
    public int TowersWanted => Level == 0 ? 0 : TowerRings && TowerClusters ? int.MaxValue : TowerRings ? Math.Max(RingTowers, 2 + Level) : 2 + Level;   // 02.01.2027, Alexandr: «40 это как ориентир … если есть ресурсы то можно расширяться бесконечно»
    /// <summary>02.01.2027 (Alexandr: «противники активнее создавали круговую оборону из башен, огороженных забором, суммарно должно быть около 40шт как минимум»): the towers of the ring of every strong neighbour.</summary>
    public const int RingTowers = 40;
    [field: ImageDefault] public bool TowerRings { get; private set; }
    public void TakeTowerRings() { if (TowerRings) return; LogOrder("TowerRings", null); TowerRings = true; }
    public int SoldiersWanted => Level == 0 ? 0 : 20 + 9 * Level;
    public int FencesWanted => Level < 2 ? 0 : Math.Min(6, Level);   // lines, not segments
    private const int FenceLength = 6;
    public int FenceLines(int slot) => (Actors.Count(a => a.Alive && a.Index02 == FenceTemplate && a.Record[3] == slot) + FenceLength - 1) / FenceLength;

    private void StrongSettlement(int slot)
    {
        if (Level > 0 && slot != Rules.PlayerSlot) { Hunt(slot); ForgeAi(slot); GradeAi(slot); LearnAi(slot); }
        if (Level == 0 || slot == Rules.PlayerSlot || _participants[slot][0] != 2 || _aiBlocks[slot] is not { } ai) return;
        if (Rules.TowerKinds && Level >= 3) foreach (var t in Actors) if (t.Index02 == TowerIndex && t.Record[3] == slot && t is { Alive: true, TowerThought: false, ConstructionRemaining: > 0 }) CrownTower(t, slot);
        TidyOrders(ai, slot);   // after every turn: an order of the planner is carried out in the turn that makes it, and the barracks takes the money in the next update
        if (((_globalTick + slot * 16) & 127) != 0) { if (TowerRings && ((_globalTick + slot * 16) & 31) == 0) Defend(slot, ai); return; }   // the ring is looked after four times as often
        FreeDoors(slot);
        // What the planner wants (the bytes of the character): people fed by farms, sawmills by the load, other buildings, mines of gold and metal.
        W32(ai, 0x4e, (uint)Math.Min(200, 90 + 12 * Level)); ai[0x1b] = (byte)(4 + Level / 3); ai[0x20] = (byte)(3 + Level / 3);
        ai[0x27] = ai[0x28] = (byte)(16 * Math.Min(4, 1 + (Level + 1) / 3));
        var own = Actors.Where(a => a.Alive && a.Structure && a.Record[3] == slot).ToList(); if (!own.Any(a => a.Index02 == 2)) return;
        // The planner of the original counts its towers as strength and stops hiring with people to spare: free people go to the guard up to the size of the level, and with many of them there is work for more barracks.
        var stores = AiResources(slot); if (stores.Fourth >= 6 && Soldiers(slot) < SoldiersWanted) OriginalAiMilitary.Request(ai, OriginalAiMilitary.Orders, 1, StrongKey + 1, 0x60, 0, 0, 0x88, 0, 60);
        int barracks = own.Count(a => a.Index02 == 3);
        if (barracks > 0 && !own.Any(a => a.Index02 == 15) && KnowsBuilding(15, slot)) OriginalAiMilitary.Request(ai, OriginalAiMilitary.Orders, 5, StrongKey + 3, 0xc4, 0, 0, 0, 0, 15 | 2u << 8);
        if (barracks > 0 && barracks < 1 + Level / 3 && stores.Fourth >= 25 && stores is { First: > 400, Second: > 600, Third: > 1200 }) OriginalAiMilitary.Request(ai, OriginalAiMilitary.Orders, 5, StrongKey + 2, 0x70, 0, 0, 0, 0, 3 | 2u << 8);
        Defend(slot, ai);
    }
    /// <summary>One order of the defence: a side of fence round a finished tower, else a new tower.</summary>
    private void Defend(int slot, byte[] ai)
    {
        for (int k = 0; k < 20; k++) if (ai[OriginalAiMilitary.Orders + k * 0x15] != 0xff && ai[OriginalAiMilitary.Orders + k * 0x15 + 1] == StrongKey) return;   // one of ours is still waiting
        var own = Actors.Where(a => a.Alive && a.Structure && a.Record[3] == slot).ToList(); if (!own.Any(a => a.Index02 == 2)) return; var stores = AiResources(slot);
        // The defence comes after the first farms and never takes the last of the stores; the ring (02.01.2027) wants less gold put by.
        if (own.Count(a => a.Index02 == 9) < 4 || !own.Any(a => a.Index02 == 4) || stores.Second < 450 || stores.Third < (ai[0x1a02] > 0 || TowerRings ? 500 : 1800)) return;
        var towers = own.Where(a => a.Index02 == TowerIndex).ToList();
        bool groups = TowerRings && TowerClusters;
        // Beyond the forty the ring grows on while the stores are rich: the economy and the army first.
        bool rich = stores is { First: >= 600, Second: >= 1500, Third: >= 2500 }, more = groups && towers.Count >= RingTowers;   // 02.01.2027: towers in groups of four, one fence round each group
        if (FencesWanted > 0 && (groups ? ClusterSide(slot, towers) : RingSide(slot, towers)) is { } line)   // 01.01.2027: every tower standing is closed in by a fence on all four sides
            OriginalAiMilitary.Request(ai, OriginalAiMilitary.Orders, 3, StrongKey, 0xc4, (byte)line.From.X, (byte)line.From.Y, (byte)line.To.X, (byte)line.To.Y, FenceTemplate | 2u << 8);
        else if ((towers.Count < TowersWanted || towers.Count(t => t.TowerKind != TowerKind.Plain) < CrownsWanted) && (!more || rich) && (groups ? ClusterTower(slot, own, towers) : TowerPlace(slot, own, towers)) is { } cell)
            OriginalAiMilitary.Request(ai, OriginalAiMilitary.Orders, 3, StrongKey, 0xc4, (byte)cell.X, (byte)cell.Y, (byte)cell.X, (byte)cell.Y, TowerIndex | 2u << 8);
    }

    /// <summary>Another run of the random numbers, for the measures.</summary>
    internal void StirForTest() { _terrainCatalog.NextRandomByte(); _terrainCatalog.NextSecondaryByte(); }
    private bool KnowsBuilding(byte template, int slot) => OriginalTechRules.Available(TreeOf(slot), template);
    private int Soldiers(int slot) => Actors.Count(a => a.Alive && !a.Structure && !a.Worker && a.Record[3] == slot);

    /// <summary>What the strong AI takes out of the list of orders of the original's planner. There one building may be asked for many times over until nothing else has a place, and an empty treasury gives every coin of the tax
    /// to one more soldier. Here every building is asked for once, the army has the size of the level, and without a gold mine the last gold is for the mine, the sawmill and the workers: free people pay the tax (docs/tax.md).</summary>
    private void TidyOrders(byte[] ai, int slot)
    {
        uint gold = AiResources(slot).Third; bool poor = gold < 400, noMine = gold < 800 && ai[0x1a02] == 0; int soldiers = Soldiers(slot); uint asked = 0;
        // The factory and the towers take men too (5 and 4): while one of them is due the barracks leaves the few there are.
        bool due = !Actors.Any(a => a.Alive && a.Index02 == 15 && a.Record[3] == slot); for (int k = 0; k < 20; k++) due |= ai[OriginalAiMilitary.Orders + k * 0x15] != 0xff && ai[OriginalAiMilitary.Orders + k * 0x15 + 1] == StrongKey;
        bool enough = soldiers >= SoldiersWanted || soldiers >= 12 && (poor || due && AiResources(slot).Fourth < 8);
        for (int k = 0; k < 20; k++)
        {
            int at = OriginalAiMilitary.Orders + k * 0x15; byte mode = ai[at], template = ai[at + 8]; if (mode == 0xff) continue;
            bool line = mode == 3 && template is 5 or 7 or 14 or 25, build = mode is 3 or 4 or 5 or 8 && !line, drop = mode == 1 && (enough || noMine && soldiers >= 6);
            if (build && template < 32) { drop |= (asked & 1u << template) != 0 || noMine && template is not (2 or 4 or 6); asked |= 1u << template; }
            if (drop) ai[at] = 0xff;
        }
        // A barracks waits with its man in the queue and takes the first coins that come in: one that has not been paid for yet is sent away with the orders.
        if (enough || noMine && soldiers >= 6)
            foreach (var b in Actors) if (b.Alive && b.Index02 == 3 && b.Record[3] == slot && b.ConstructionRemaining <= 0 && b.Record[0x22] != 0xff && b.Record[0x15] == 0) { b.Record[0x22] = 0xff; b.Record[0x14] &= 0xf8; }
        ai[0x53] = (byte)(ai[0x1a02] == 0 && gold < 2500 ? 0 : 1);   // the laboratory waits for the gold mine
    }

    /// <summary>The nearest castle or tent of somebody else: the defence looks that way.</summary>
    private Vector2 Threat(int slot, Vector2 home) =>
        Actors.Where(a => a.Alive && a.Structure && a.Index02 == 2 && a.Record[3] != slot).Select(a => a.Position).OrderBy(p => p.DistanceSquaredTo(home)).ThenBy(p => p.X).Cast<Vector2?>().FirstOrDefault() ?? new Vector2(Map.Width, Map.Height) * 16;

    private bool Free(byte template, int slot, Vector2I cell) => Inside(cell) && OriginalBuildCheck.Allowed(new SkirmishBuildCheckWorld(this, slot), _aiTemplates[template], template, 2, (byte)slot, (uint)(cell.X * 32 + 16), (uint)(cell.Y * 32 + 16)) && (template == FenceTemplate || WalkedRound(_aiTemplates[template], slot, cell));

    /// <summary>01.01.2027 (Alexandr: «противник башни должен ставить по своему периметру, закрывать их забором так, чтобы их нельзя было уничтожать воинам ближнего боя, т.е. со всех сторон»):
    /// a place on the edge of the settlement, three to five cells beyond its farthest house, as far round from the other towers as there is, rather on the side of the enemy.
    /// The ring of fence round it (<see cref="Ring"/>) must find its twelve cells free, and men must still walk round it.</summary>
    private Vector2I? TowerPlace(int slot, List<SkirmishActor> own, List<SkirmishActor> towers)
    {
        var home = own.First(a => a.Index02 == 2).Position; var way = (Threat(slot, home) - home).Normalized(); Vector2I? best = null; float worth = float.MinValue;
        var houses = own.Where(a => a.Index02 is not (TowerIndex or FenceTemplate or 7 or 14 or 25)).ToList(); if (houses.Count == 0) return null;
        float edge = houses.Max(a => a.Position.DistanceTo(home)) / 32; var walker = Actors.FirstOrDefault(a => a.Alive && !a.Structure && a.Record[3] == slot);
        float Angle(Vector2 at) => (at - home).Angle();
        static float Apart(float a, float b) { float d = Math.Abs(Mathf.Wrap(a - b, -Mathf.Pi, Mathf.Pi)); return d; }
        // 02.01.2027 (TowerRings): forty towers do not fit in one circle three to five cells out, so the ring grows outwards, the inner circles first, a cell of way between two fences.
        // A far mine makes the farthest house a poor measure of the edge there: the ring looks from the middle distance of the houses outwards, and then also between them.
        float middle = TowerRings ? houses.Select(a => a.Position.DistanceTo(home) / 32).OrderBy(d => d).ElementAt(houses.Count / 2) : edge;
        int angles = TowerRings ? 96 : 48, apart = TowerRings ? 5 : 6; float nearest = TowerRings ? 4 : edge + 3, farthest = TowerRings ? edge + 12 : edge + 5, inward = TowerRings ? 0.4f : 0.05f;
        for (int k = 0; k < angles; k++)
            for (float reach = nearest; reach <= farthest; reach += 1)
            {
                float angle = k * Mathf.Tau / angles; var cell = (Vector2I)(home / 32 + Vector2.FromAngle(angle) * reach).Round(); var at = (Vector2)cell * 32;
                float gap = towers.Count == 0 ? Mathf.Pi : towers.Min(t => Apart(Angle(t.Position), angle)), score = 4 * gap + 0.6f * Vector2.FromAngle(angle).Dot(way) - inward * Math.Abs(reach - (TowerRings ? middle + 4 : edge));
                if (towers.Any(t => t.Cell.DistanceTo(cell) < apart) || score <= worth || !Free(TowerIndex, slot, cell)) continue;
                if (walker != null && !RingFits(slot, walker, cell)) continue;
                worth = score; best = cell;
            }
        return best ?? (TowerRings ? null : NearTowerPlace(slot, own, towers));   // the ring takes no tower it cannot close in
    }
    /// <summary>The twelve cells round a tower of 2 × 2 whose point is the cell (the footprint is cell − 1 .. cell), as four straight sides: top, bottom, left, right.</summary>
    private static (Vector2I From, Vector2I To)[] Ring(Vector2I cell) =>
    [
        (cell + new Vector2I(-2, -2), cell + new Vector2I(1, -2)), (cell + new Vector2I(-2, 1), cell + new Vector2I(1, 1)),
        (cell + new Vector2I(-2, -1), cell + new Vector2I(-2, 0)), (cell + new Vector2I(1, -1), cell + new Vector2I(1, 0)),
    ];
    private static IEnumerable<Vector2I> Cells((Vector2I From, Vector2I To) side)
    {
        var step = new Vector2I(Math.Sign(side.To.X - side.From.X), Math.Sign(side.To.Y - side.From.Y)); int n = Math.Max(Math.Abs(side.To.X - side.From.X), Math.Abs(side.To.Y - side.From.Y));
        for (int k = 0; k <= n; k++) yield return side.From + step * k;
    }
    /// <summary>The ring can stand: its cells are free and ground a man stands on, and men still go round it (left to right, above to below).</summary>
    private bool RingFits(int slot, SkirmishActor walker, Vector2I cell)
    {
        var closed = new HashSet<Vector2I>(Ring(cell).SelectMany(Cells)); for (int y = -1; y <= 0; y++) for (int x = -1; x <= 0; x++) closed.Add(cell + new Vector2I(x, y));
        foreach (var c in Ring(cell).SelectMany(Cells)) if (!Inside(c) || !CanStand(walker, c) || !Free(FenceTemplate, slot, c)) return false;
        return Joined(walker, cell + new Vector2I(-3, 0), cell + new Vector2I(2, 0), closed) && Joined(walker, cell + new Vector2I(0, -3), cell + new Vector2I(0, 2), closed);
    }
    /// <summary>The next side of the ring of a finished tower that is still open and can be built now; null when all are closed or none can be.</summary>
    private (Vector2I From, Vector2I To)? RingSide(int slot, List<SkirmishActor> towers)
    {
        var fences = Actors.Where(a => a.Alive && a.Index02 == FenceTemplate && a.Record[3] == slot).Select(a => a.Cell).ToHashSet();
        foreach (var tower in towers.Where(t => t.ConstructionRemaining <= 0).OrderBy(t => t.Id))
            foreach (var side in Ring(tower.Cell))
            {
                var open = Cells(side).Where(c => !fences.Contains(c)).ToList(); if (open.Count == 0) continue;
                if (TowerRings) ClearRingCells(slot, tower.Cell, open);   // 02.01.2027: his own men standing on the line of the fence step out of the ring
                if (open.All(c => Free(FenceTemplate, slot, c))) return (open[0], open[^1]) is var (a, b) && (a.X == b.X || a.Y == b.Y) && open.Count == Math.Max(Math.Abs(b.X - a.X), Math.Abs(b.Y - a.Y)) + 1 ? (a, b) : (open[0], open[0]);
            }
        return null;
    }

    internal string TowerPlaceStatsForTest(int slot)
    {
        var own = Actors.Where(a => a.Alive && a.Structure && a.Record[3] == slot).ToList(); var towers = own.Where(a => a.Index02 == TowerIndex).ToList(); var home = own.First(a => a.Index02 == 2).Position;
        var houses = own.Where(a => a.Index02 is not (TowerIndex or FenceTemplate or 7 or 14 or 25)).ToList(); float edge = houses.Max(a => a.Position.DistanceTo(home)) / 32; var walker = Actors.FirstOrDefault(a => a.Alive && !a.Structure && a.Record[3] == slot);
        int near = 0, notFree = 0, ring = 0, ok = 0, outside = 0;
        for (int k = 0; k < 96; k++) for (float reach = 4; reach <= edge + 12; reach += 1)
        {
            var cell = (Vector2I)(home / 32 + Vector2.FromAngle(k * Mathf.Tau / 96) * reach).Round();
            if (!Inside(cell)) { outside++; continue; } if (towers.Any(t => t.Cell.DistanceTo(cell) < 5)) { near++; continue; } if (!Free(TowerIndex, slot, cell)) { notFree++; continue; } if (walker != null && !RingFits(slot, walker, cell)) { ring++; continue; } ok++;
        }
        return $"edge {edge:0}, outside {outside}, near {near}, notFree {notFree}, ring {ring}, ok {ok}";
    }
    /// <summary>The own men that stand on the cells of a side of the fence are sent three cells further out, away from the tower; the fence goes up when they have gone.</summary>
    private void ClearRingCells(int slot, Vector2I tower, List<Vector2I> cells)
    {
        int area = Map.Width * Map.Height;
        foreach (var c in cells)
            for (int plane = 1; plane <= 2; plane++)
                if (Inside(c) && ActorOf(Occupancy.Cells[(plane - 1) * area + c.Y * Map.Width + c.X]) is { Alive: true, Structure: false } man && man.Record[3] == slot && !man.Stepping && man.Target == 0)
                {
                    var away = c - tower; var step = new Vector2I(Math.Sign(away.X), Math.Sign(away.Y)); if (step == Vector2I.Zero) step = Vector2I.Down;
                    OrderMove(man, c + step * 3, 3);
                }
    }
    /// <summary>The place of before: 3..6 cells from one of the buildings, far from the other towers and rather on the side of the enemy (when the edge has none).</summary>
    private Vector2I? NearTowerPlace(int slot, List<SkirmishActor> own, List<SkirmishActor> towers)
    {
        var home = own.First(a => a.Index02 == 2).Position; var way = (Threat(slot, home) - home).Normalized(); Vector2I? best = null; float worth = float.MinValue;
        foreach (var b in own.Where(a => a.Index02 is not (TowerIndex or FenceTemplate or 7 or 14 or 25)))
            for (int k = 0; k < 16; k++)
            {
                var cell = b.Cell + (Vector2I)(Vector2.FromAngle(k * Mathf.Tau / 16) * (4 + (k & 1) * 2)).Round(); var at = (Vector2)cell * 32;
                float near = towers.Count == 0 ? 12 : Math.Min(12, towers.Min(t => t.Position.DistanceTo(at)) / 32), score = 3 * near + (at - home).Dot(way) / 32;
                if (near < 5 || score <= worth || !Free(TowerIndex, slot, cell)) continue;
                worth = score; best = cell;
            }
        return best;
    }

    /// <summary>A walker comes from one side of the fence to the other round it within some 40 cells.</summary>
    private bool Joined(SkirmishActor walker, Vector2I from, Vector2I to, HashSet<Vector2I> closed)
    {
        var seen = new HashSet<Vector2I> { from }; var queue = new Queue<Vector2I>(seen);
        while (queue.Count > 0 && seen.Count < 1600)
        {
            var c = queue.Dequeue(); if (c == to) return true;
            foreach (var d in new[] { Vector2I.Up, Vector2I.Down, Vector2I.Left, Vector2I.Right }) { var n = c + d; if (Inside(n) && !closed.Contains(n) && !seen.Contains(n) && CanStand(walker, n)) { seen.Add(n); queue.Enqueue(n); } }
        }
        return false;
    }

    /// <summary>What stands on a tower the AI has begun: a catapult, a scout, a ballista in turn, if the people know them; it pays the difference to the plain tower like the player.</summary>
    private void CrownTower(SkirmishActor tower, int slot)
    {
        tower.TowerThought = true; var others = Actors.Where(a => a.Alive && a.Index02 == TowerIndex && a.Record[3] == slot && a != tower).ToList(); int crowned = others.Count(t => t.TowerKind != TowerKind.Plain);
        if (crowned * 2 > others.Count && crowned >= CrownsWanted) return;   // the plain one shoots faster and is good against men
        var kind = (crowned % 3) switch { 0 => TowerKind.Catapult, 1 => TowerKind.Scout, _ => TowerKind.Ballista };
        if (!KnowsTower(kind, slot)) kind = KnowsTower(TowerKind.Catapult, slot) ? TowerKind.Catapult : TowerKind.Scout;
        ResourceQuad plain = TowerPrice(TowerKind.Plain), price = TowerPrice(kind), have = AiResources(slot);
        long First = (long)have.First + plain.First - price.First, Second = (long)have.Second + plain.Second - price.Second, Third = (long)have.Third + plain.Third - price.Third; if (First < 0 || Second < 0 || Third < 0) return;
        var rest = have with { First = (uint)First, Second = (uint)Second, Third = (uint)Third }; Book(LedgerKind.Build, slot, have, rest); SetAiResources(slot, rest); tower.TowerKind = kind; tower.TowerFacing = 4;
    }
}
