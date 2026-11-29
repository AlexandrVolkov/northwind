using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>Diagnostic (mode action-inventory, not a check): runs the ported unit step 8227 on a copy of every unit of a live skirmish and prints what stops it first (a call that is not mapped or memory the skirmish does not give):
    /// the list of what is missing for driving the original brain of the units (docs/unit-motion.md).</summary>
    private void ActionInventory()
    {
        using var battle = CreateSkirmish();
        var tally = new SortedDictionary<string, int>(); var states = new SortedDictionary<int, int>(); int total = 0, ran = 0;
        for (int sample = 0; sample < 60; sample++)
        {
            for (int i = 0; i < 100; i++) battle.Advance(.1);
            foreach (var actor in battle.Actors.Where(a => a.Alive && !a.Structure))
            {
                total++; states[actor.Record[0x14] & 7] = states.GetValueOrDefault(actor.Record[0x14] & 7) + 1;
                string? missing = battle.TryUnitStep(actor, out _);
                if (missing == null) { ran++; continue; }
                tally[missing] = tally.GetValueOrDefault(missing) + 1;
            }
        }
        GD.Print("States +14 & 7 seen: " + string.Join(", ", states.Select(p => $"{p.Key}: {p.Value}")));
        GD.Print($"Unit step 8227 over {total} units: {ran} ran through");
        foreach (var (what, count) in tally.OrderByDescending(p => p.Value)) GD.Print($"  {count,4}  {what}");
    }

    /// <summary>Diagnostic (mode brain-perf): the time of one minute of the skirmish with the original brain, by stage.</summary>
    private void BrainPerf()
    {
        using var battle = CreateSkirmish(); battle.OriginalBrain = System.Environment.GetEnvironmentVariable("ORIGINAL_BRAIN") == "1"; battle.ProfileOn = true;
        var watch = System.Diagnostics.Stopwatch.StartNew();
        for (int i = 0; i < 600; i++) battle.Advance(.1);
        GD.Print($"600 ticks: {watch.ElapsedMilliseconds} ms, brain {battle.OriginalBrain}");
        foreach (var (name, (ms, calls)) in battle.Profile.OrderByDescending(p => p.Value.Ms).Take(8)) GD.Print($"  {name}: {ms:F0} ms in {calls} calls");
    }

    /// <summary>Diagnostic (mode script-kinds): the scripts (army file, offset) of the units of a skirmish and how many of each.</summary>
    private void ScriptKinds()
    {
        using var battle = CreateSkirmish();
        foreach (var g in battle.Actors.Where(a => !a.Structure).GroupBy(a => $"{a.Source.TemplateFile}:{BitConverter.ToUInt32(a.Parameters, 0x3b):X} {a.Source.TemplateName}")) GD.Print($"  {g.Key}: {g.Count()}");
    }
}
