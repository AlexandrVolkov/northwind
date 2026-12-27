using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using Northwind;
using Northwind.Remake;

/// <summary>The ledger behind the statistics of the remake (docs/remake.md, «Статистика»). STAT_MAP=1,5 STAT_LEVEL=6 STAT_TICKS=9000.</summary>
public partial class TestRunner
{
    /// <summary>Whatever the purses of the peoples gain or lose has a line in the ledger, and so has every man who leaves the chain of his people.</summary>
    private void RemakeStatisticsChecks()
    {
        int[] List(string name, int[] other) => System.Environment.GetEnvironmentVariable(name) is { Length: > 0 } text ? text.Split(',').Select(int.Parse).ToArray() : other;
        int before = MapAssets.Current;
        try { foreach (int map in List("STAT_MAP", [1, 5, 7])) LedgerBalances(map, List("STAT_LEVEL", [6])[0], List("STAT_TICKS", [9000])[0]); }
        finally { MapAssets.Current = before; }
    }
    private void LedgerBalances(int map, int level, int ticks)
    {
        using var b = StrongBattle(map, level); b.Rules.TestMode = false; int me = b.Rules.PlayerSlot, count = b.ParticipantCount; var lines = new List<LedgerLine>(); var seen = new Dictionary<LedgerKind, int>();
        (long, long, long) Purse(int p) { var r = p == me ? b.Resources : b.AiResources(p); return (r.First, r.Second, r.Third); }
        var worker = b.SpawnForTest(10, b.PlayerCastle.Cell + new Vector2I(4, 6), 0); b.Booked = lines.Add; var had = Enumerable.Range(0, count).Select(Purse).ToArray(); var wrong = new Dictionary<string, int>(); var first = new List<string>();
        b.SetResources(new(20000, 20000, 20000, 60)); had[me] = Purse(me); b.GatherTimber([worker.Id], b.PlayerCastle.Cell + new Vector2I(0, 14));
        for (int k = 0; k < ticks; k++)
        {
            if (k == 20) { b.QueueWorker(); b.QueueMilitia(); } if (k == 400) for (int y = -14; y < 14 && lines.All(l => l.Kind != LedgerKind.Build || l.Slot != me); y++) for (int x = -14; x < 14; x++) if (b.ProbeMill(b.PlayerCastle.Cell + new Vector2I(x, y)).Status == ConstructionPlacementStatus.Clear) { b.BuildMill(b.PlayerCastle.Cell + new Vector2I(x, y)); break; }
            b.Advance(1 / 18.2);
            for (int p = 0; p < count; p++)
            {
                var now = Purse(p); long metal = 0, wood = 0, gold = 0;
                foreach (var l in lines)
                {
                    int sign = l.Kind is LedgerKind.Made or LedgerKind.Lost or LedgerKind.Demolished or LedgerKind.Passed or LedgerKind.Left or LedgerKind.MutinyEnds ? 0 : l.Kind == LedgerKind.MutinyBegins ? l.Slot == p ? -1 : l.Other == p ? 1 : 0 : l.Slot == p ? 1 : 0;
                    metal += sign * l.Metal; wood += sign * l.Wood; gold += sign * l.Gold;
                }
                var due = (had[p].Item1 + metal, had[p].Item2 + wood, had[p].Item3 + gold);
                if (due != now) { string what = $"{p}: ({now.Item1 - due.Item1}, {now.Item2 - due.Item2}, {now.Item3 - due.Item3})"; wrong[what] = wrong.GetValueOrDefault(what) + 1; if (first.Count < 6) first.Add($"update {k} people {what} beside {string.Join(" ", lines.Where(l => l.Slot == p).Select(l => $"{l.Kind} {l.Metal} {l.Wood} {l.Gold}"))}"); }
                had[p] = now;
            }
            foreach (var l in lines) seen[l.Kind] = seen.GetValueOrDefault(l.Kind) + 1; lines.Clear();
        }
        GD.Print($"map {map}: {string.Join(", ", seen.OrderBy(s => s.Key).Select(s => $"{s.Key} {s.Value}"))}");
        Check(wrong.Count == 0, $"Map {map}: every change of a purse has its line ({wrong.Values.Sum()} without: {string.Join("; ", first)})");
        Check(seen.ContainsKey(LedgerKind.Tax) && seen.ContainsKey(LedgerKind.Army) && seen.ContainsKey(LedgerKind.Made) && seen.ContainsKey(LedgerKind.Build), $"Map {map}: tax, recruits and buildings are told");
    }
}
