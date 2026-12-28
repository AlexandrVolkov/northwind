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
    public int TowersWanted => Level == 0 ? 0 : 2 + Level;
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
        if (((_globalTick + slot * 16) & 127) != 0) return;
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
        for (int k = 0; k < 20; k++) if (ai[OriginalAiMilitary.Orders + k * 0x15] != 0xff && ai[OriginalAiMilitary.Orders + k * 0x15 + 1] == StrongKey) return;   // one of ours is still waiting
        // The defence comes after the first farms and never takes the last of the stores.
        if (own.Count(a => a.Index02 == 9) < 4 || !own.Any(a => a.Index02 == 4) || stores.Second < 450 || stores.Third < (ai[0x1a02] > 0 ? 500 : 1800)) return;
        var towers = own.Where(a => a.Index02 == TowerIndex).ToList(); int lines = FenceLines(slot);
        if (lines < FencesWanted && towers.Count >= lines + 2 && FencePlace(slot, own, towers) is { } line)
            OriginalAiMilitary.Request(ai, OriginalAiMilitary.Orders, 3, StrongKey, 0xc4, (byte)line.From.X, (byte)line.From.Y, (byte)line.To.X, (byte)line.To.Y, FenceTemplate | 2u << 8);
        else if ((towers.Count < TowersWanted || towers.Count(t => t.TowerKind != TowerKind.Plain) < CrownsWanted) && TowerPlace(slot, own, towers) is { } cell)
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

    /// <summary>A free place 3..6 cells from one of the buildings, far from the other towers and rather on the side of the enemy.</summary>
    private Vector2I? TowerPlace(int slot, List<SkirmishActor> own, List<SkirmishActor> towers)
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

    /// <summary>A straight fence of five to nine cells before one of the towers, across the way to the enemy; the longest one there is place for. It must leave the way out of the settlement open.</summary>
    private (Vector2I From, Vector2I To)? FencePlace(int slot, List<SkirmishActor> own, List<SkirmishActor> towers)
    {
        var home = own.First(a => a.Index02 == 2).Position; var way = Threat(slot, home) - home; var fences = own.Where(a => a.Index02 == FenceTemplate).ToList();
        bool across = Math.Abs(way.X) >= Math.Abs(way.Y); var ahead = across ? new Vector2I(Math.Sign(way.X), 0) : new Vector2I(0, Math.Sign(way.Y)); var side = across ? Vector2I.Down : Vector2I.Right;
        var walker = Actors.FirstOrDefault(a => a.Alive && !a.Structure && a.Record[3] == slot); if (walker == null) return null;
        (Vector2I From, Vector2I To)? best = null; int longest = 4;
        foreach (var tower in towers)
            for (int far = 2; far <= 6; far++)
            {
                var middle = tower.Cell + ahead * far; if (fences.Any(f => Math.Max(Math.Abs(f.Cell.X - middle.X), Math.Abs(f.Cell.Y - middle.Y)) <= 6)) continue;
                for (int at = -4, run = 0; at <= 4; at++)
                {
                    var c = middle + side * at; run = Inside(c) && CanStand(walker, c) && Free(FenceTemplate, slot, c) ? run + 1 : 0; if (run <= longest) continue;
                    var from = c - side * (run - 1); var closed = Enumerable.Range(0, run).Select(k => from + side * k).ToHashSet(); var centre = from + side * (run / 2);
                    if (Joined(walker, centre - ahead, centre + ahead, closed)) { best = (from, c); longest = run; }
                }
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
