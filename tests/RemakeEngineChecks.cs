using System;
using System.Diagnostics;
using System.Linq;
using Godot;
using Northwind;

/// <summary>Gemini's engine ideas taken up by Claude (31.12, docs/remake.md): the pool of the effects grows with BigPools, <see cref="Skirmish.At"/> looks only near the point.</summary>
public partial class TestRunner
{
    private void RemakeEngineChecks()
    {
        int before = MapAssets.Current;
        try
        {
            // The pool of the effects: 963 slots in the port, as many as needed with BigPools.
            using (var port = StrongBattle(1, 0))
            {
                int added = 0; for (int k = 0; k < 2000; k++) if (port.Stones.Add(new byte[0x22])) added++;
                Check(!port.BigPools && port.Stones.Capacity == EffectRecords.Slots && added <= EffectRecords.Slots && !port.Stones.Add(new byte[0x22]), $"The port keeps 963 effects ({added}, capacity {port.Stones.Capacity})");
            }
            using (var big = StrongBattle(1, 1))
            {
                big.TakeBigPools(); int had = big.Stones.Count, added = 0; for (int k = 0; k < 3000; k++) if (big.Stones.Add(new byte[0x22])) added++;
                Check(added == 3000 && big.Stones.Count == had + 3000 && big.Stones.Capacity >= had + 3000, $"With BigPools the pool grows ({added}, capacity {big.Stones.Capacity})");
                var first = big.Stones[0]!; big.Stones.Remove(first); var fresh = new byte[0x22]; big.Stones.Add(fresh);
                Check(big.Stones.SlotOf(fresh) == 0, "and a new effect still takes the lowest free slot");
                big.Recording = true; for (int k = 0; k < 40; k++) big.Advance(1 / big.Rules.TicksPerSecond);
                var kept = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(big, "engine", image: true));
                Check(kept.Stones.Grow && kept.Stones.Capacity == big.Stones.Capacity, $"The image keeps the grown pool ({kept.Stones.Capacity})"); kept.Dispose();
            }
            // The pointer: the same object as the walk over every object, also in a crowd.
            using (var crowd = StrongBattle(1, 1))
            {
                crowd.TakeSurvival(); for (int w = 0; w < 9; w++) { crowd.CallWaveForTest(); crowd.Advance(1 / crowd.Rules.TicksPerSecond); }
                int k0 = 0; for (int y = 4; y < crowd.Map.Height - 4 && crowd.Actors.Count < 2400; y += 2) for (int x = 4; x < crowd.Map.Width - 4 && crowd.Actors.Count < 2400; x += 2)
                    if (crowd.CanStand(crowd.Hero, new Vector2I(x, y)) && Math.Max(Math.Abs(x - crowd.PlayerCastle.Cell.X), Math.Abs(y - crowd.PlayerCastle.Cell.Y)) > 20) crowd.SpawnForTest(new[] { 0, 1, 5, 7, 12 }[k0++ % 5], new Vector2I(x, y), 1, "ARMY__01.DAT", (byte)(k0 & 7));
                for (int k = 0; k < 400; k++) crowd.Advance(1 / crowd.Rules.TicksPerSecond);
                var rng = new Random(7); int same = 0, hits = 0, points = 4000; long slow = 0, fast = 0;
                var men = crowd.Actors.Where(a => a.Alive).ToList();
                for (int k = 0; k < points; k++)
                {
                    var p = k % 2 == 0 ? men[rng.Next(men.Count)].Position + new Vector2(rng.Next(-40, 41), rng.Next(-70, 21)) : new Vector2(rng.Next(crowd.Map.Width * 32), rng.Next(crowd.Map.Height * 32));
                    long t0 = Stopwatch.GetTimestamp(); var a = crowd.AtEveryObject(p); long t1 = Stopwatch.GetTimestamp(); var b = crowd.At(p); long t2 = Stopwatch.GetTimestamp();
                    slow += t1 - t0; fast += t2 - t1; if (ReferenceEquals(a, b)) same++; if (a != null) hits++;
                }
                double ms(long ticks) => ticks * 1000.0 / Stopwatch.Frequency / points;
                GD.Print($"ENGINE pick: {crowd.Actors.Count} objects, {points} points ({hits} on an object): every object {ms(slow):0.000} ms, by cells {ms(fast):0.000} ms a call");
                Check(same == points && hits > points / 4, $"The pointer finds the same object ({same} of {points}, {hits} on an object)");
            }
        }
        finally { MapAssets.Current = before; }
    }
}
