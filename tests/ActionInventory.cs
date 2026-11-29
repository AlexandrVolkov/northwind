using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>Diagnostic (mode action-inventory, not a check): runs the ported unit step 8227 on a copy of every unit of a live skirmish and prints what stops it first (a call that is not mapped or memory the skirmish does not give):
    /// the list of what is missing for driving the original brain of the units (docs/unit-motion.md).</summary>
    private void ActionInventory()
    {
        using var battle = CreateSkirmish();
        for (int i = 0; i < 300; i++) battle.Advance(.1);
        var tally = new SortedDictionary<string, int>(); int total = 0, ran = 0;
        foreach (var actor in battle.Actors.Where(a => a.Alive && !a.Structure))
        {
            total++; string? missing = battle.TryUnitStep(actor, out _);
            if (missing == null) { ran++; continue; }
            tally[missing] = tally.GetValueOrDefault(missing) + 1;
        }
        GD.Print($"Unit step 8227 over {total} units: {ran} ran through");
        foreach (var (what, count) in tally.OrderByDescending(p => p.Value)) GD.Print($"  {count,4}  {what}");
    }
}
