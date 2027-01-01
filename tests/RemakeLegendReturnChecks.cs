using Godot;
using Northwind;
using System.Buffers.Binary;

public partial class TestRunner
{
    // Controlled wounds/relocation isolate return decisions. All subsequent movement is native;
    // the natural player attack and actual archer flight are covered by remake-legend-territory.
    private void RemakeLegendReturnChecks()
    {
        int previous = MapAssets.Current;
        try
        {
            foreach (int index in new[] { 0, 1, 2 }) LegendFarReturnCheck(index);
            LegendNearReturnCheck(); LegendReturnInterruptedCheck();
        }
        finally { MapAssets.Current = previous; }
    }
    private static void QuietLegendNeighbours(Skirmish b)
    {
        foreach (var other in b.Actors.Where(a => a.LegendName == null)) other.Parameters[0x74] = 0;
    }
    private static void LegendControlledHit(Skirmish b, SkirmishActor source, SkirmishActor victim)
        => HealthCall(b, "ResolveImpact", source, victim, LegendImpact(source, victim, 0x80) with { X = (uint)victim.Position.X, Y = (uint)victim.Position.Y });
    private Vector2I LegendFarStart(Skirmish b, LocalLegend site)
    {
        var actor = site.Actor!; LegendControlledHit(b, b.Hero, actor);
        Check(site.LastAttacker == b.Hero.Id && site.WasHit, "The controlled wound went through the actual melee resolver");
        actor.Health = 200;
        // Find a nearby connected start with actual directional 7C63 admission. A bare far
        // point may be water or across the river; the native bounded route search is not a
        // connectivity oracle. Temporary probe coordinates are restored before real placement.
        var original = actor.Position; var queue = new Queue<Vector2I>(); var seen = new HashSet<Vector2I> { actor.Cell };
        queue.Enqueue(actor.Cell); Vector2I? found = null;
        try
        {
            while (queue.TryDequeue(out var cell))
            {
                if (Math.Max(Math.Abs(cell.X - site.Home.X), Math.Abs(cell.Y - site.Home.Y)) >= Skirmish.LegendFarCells + 8)   // Claude 31.12: +4 left the leshy 12 cells away after 56 updates of the chase on main
                { found = cell; break; }
                BinaryPrimitives.WriteUInt32LittleEndian(actor.Record.AsSpan(4), (uint)(cell.X * 32 + 16));
                BinaryPrimitives.WriteUInt32LittleEndian(actor.Record.AsSpan(8), (uint)(cell.Y * 32 + 16));
                foreach (var direction in new[] { Vector2I.Down, Vector2I.Up, Vector2I.Left, Vector2I.Right })
                {
                    var next = cell + direction;
                    if (!seen.Contains(next) && b.Inside(next) && b.CanStand(actor, next)) { seen.Add(next); queue.Enqueue(next); }
                }
            }
        }
        finally
        {
            BinaryPrimitives.WriteUInt32LittleEndian(actor.Record.AsSpan(4), (uint)original.X);
            BinaryPrimitives.WriteUInt32LittleEndian(actor.Record.AsSpan(8), (uint)original.Y);
        }
        var from = found ?? throw new InvalidOperationException($"No admitted connected distant start for {site.Key}");
        Teleport(b, actor, (uint)(from.X * 32 + 16), (uint)(from.Y * 32 + 16));
        return from;
    }
    private int LegendWaitForReturn(Skirmish b, LocalLegend site)
    {
        int spent = 0;
        for (; spent < 300 && !site.Returning; spent++) HordeSteps(b, 1);
        Check(site.Returning, $"{site.Key} actually entered the return state after the hit grace ({spent})");
        return spent;
    }
    private void LegendFarReturnCheck(int index)
    {
        using var b = LegendHitBattle(); QuietLegendNeighbours(b);
        var site = b.LocalLegends[index]; var actor = site.Actor!; var from = LegendFarStart(b, site);
        var blocker = b.SpawnForTest(0, site.Home, 0); b.ExtendVitalsForTest(blocker, 600); blocker.Parameters[0x74] = 0;
        int grace = LegendWaitForReturn(b, site);
        Check(site.HealOnReturn && actor.Health < actor.MaxHealth && actor.Health <= 200 + Skirmish.LegendHeal, "A distant return schedules healing without healing before arrival");
        int spent = 0;
        for (; spent < 5000 && site.Returning; spent++) HordeSteps(b, 1);
        GD.Print($"C167 return variant {site.Key}: {from}->{actor.Cell}, grace={grace}, return={spent}, hp={actor.Health}, blocked home={blocker.Cell}, goal={actor.Goal}, route={actor.Route.Count}");
        Check(!site.Returning && site.Square.HasPoint(actor.Cell) && actor.Health == actor.MaxHealth, $"{site.Key} returns and heals through its own original movement/brain");
        Check(blocker.Alive && blocker.Cell == site.Home && actor.Cell != site.Home, "The occupied home is not overwritten and does not prevent entering the square");
        Check(!site.HealOnReturn, "The scheduled restoration is consumed exactly on return");
    }
    private void LegendNearReturnCheck()
    {
        using var b = LegendHitBattle(); QuietLegendNeighbours(b);
        var site = b.LocalLegends[0]; var actor = site.Actor!;
        LegendControlledHit(b, b.Hero, actor); actor.Health = 190;
        var from = new Vector2I(site.Square.End.X + 1, site.Home.Y);
        Check(b.CanStand(actor, from), "The controlled near-return cell is admitted by the native terrain probe");
        Teleport(b, actor, (uint)(from.X * 32 + 16), (uint)(from.Y * 32 + 16));
        LegendWaitForReturn(b, site);
        Check(!site.HealOnReturn, "A close return does not schedule a free restoration");
        int spent = 0;
        for (; spent < 2000 && site.Returning; spent++) HordeSteps(b, 1);
        GD.Print($"C167 close return: {from}->{actor.Cell}, return={spent}, hp={actor.Health}");
        Check(!site.Returning && site.Square.HasPoint(actor.Cell) && actor.Health is >= 190 and < 200, "A close return ends in the square with the actual wound still present (the leader's healing takes back at most 3 of the last blow)");
    }
    private void LegendReturnInterruptedCheck()
    {
        using var b = LegendHitBattle(); QuietLegendNeighbours(b);
        var site = b.LocalLegends[0]; var actor = site.Actor!; LegendFarStart(b, site); LegendWaitForReturn(b, site);
        var at = new[] { Vector2I.Right, Vector2I.Left, Vector2I.Up, Vector2I.Down }.Select(d => actor.Cell + d * 3).First(c => b.CanStand(b.Hero, c));
        var attacker = b.SpawnForTest(0, at, 0); b.ExtendVitalsForTest(attacker, 600); attacker.Parameters[0x74] = 0;
        LegendControlledHit(b, attacker, actor); int health = actor.Health;
        Check(site.Returning && site.LastAttacker == attacker.Id && site.LastHitTick == b.LegendTicksForTest, "The new impact is saved before the next return decision");
        using var loaded = WorldImage.Read(WorldImage.Write(b), GameData.Read<TemplatesData>("res://assets/imported/templates.json"), b.Rules)!;
        Check(WorldImage.Differ(b, loaded) == "", "The interrupted-return checkpoint stores the whole pending decision exactly");
        HordeSteps(b, 1); HordeSteps(loaded, 1);
        Check(!site.Returning && !site.HealOnReturn && actor.Target == attacker.Id && actor.Health >= health && actor.Health <= health + Skirmish.LegendHeal, "A fresh hit cancels returning and healing (only the leader's 3 of the blow come back), choosing the actual new aggressor");
        string diff = WorldImage.Differ(b, loaded);
        Check(diff == "", $"The loaded hit cancels the return in exactly the same whole world ({diff})");
    }
}
