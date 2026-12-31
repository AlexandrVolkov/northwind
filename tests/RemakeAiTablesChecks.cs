using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using Northwind;

/// <summary>G197 (<c>remake-aitables</c>): how full the fixed tables of the AI block get in a long game of the remake (maps 1, 3, 6; TopAi, Hostile, HordeIncome and the rest of the
/// overlay policy; 30 minutes = 32 760 updates). The squads (+9DF, 50 records), the five lists of 20 records of 15h bytes (military +1AB, orders +34F, economy +4F3, plans +697, requests +83B;
/// a free record starts with FFh), the 256 squad numbers (+7B) and the diplomatic queue (8 messages a participant). Also the soldiers of the AI outside every squad who stand still for 2 minutes.</summary>
public partial class TestRunner
{
    private sealed class TableUse
    {
        public double SquadsFullAt = -1; public int Squads, SquadIds, Military, Orders, Economy, Plans, Requests, Messages, Soldiers, Loose, StuckLoose;
        public void Max(TableUse o) { Squads = Math.Max(Squads, o.Squads); SquadIds = Math.Max(SquadIds, o.SquadIds); Military = Math.Max(Military, o.Military); Orders = Math.Max(Orders, o.Orders); Economy = Math.Max(Economy, o.Economy);
            Plans = Math.Max(Plans, o.Plans); Requests = Math.Max(Requests, o.Requests); Messages = Math.Max(Messages, o.Messages); Soldiers = Math.Max(Soldiers, o.Soldiers); Loose = Math.Max(Loose, o.Loose); StuckLoose = Math.Max(StuckLoose, o.StuckLoose); }
        public override string ToString() => $"squads {Squads}/50{(SquadsFullAt >= 0 ? $" (full at {SquadsFullAt / 60:0.0} min)" : "")}, numbers {SquadIds}/255, military {Military}/20, orders {Orders}/20, economy {Economy}/20, plans {Plans}/20, requests {Requests}/20, messages {Messages}/8, soldiers {Soldiers}, outside squads {Loose}, of them standing 2 min {StuckLoose}";
    }

    private void RemakeAiTablesChecks()
    {
        int before = MapAssets.Current; int minutes = System.Environment.GetEnvironmentVariable("AITABLES_MINUTES") is { } m && int.TryParse(m, out int mm) ? mm : 30;
        try
        {
            var full = new List<string>(); var squadsFull = new List<string>();
            foreach (int map in new[] { 1, 3, 6 })
            {
                using var b = StrongBattle(map, 1); ApplyRemakeWorldPolicy(b);
                var slots = Enumerable.Range(0, b.Diplomacy.Count).Where(s => s != b.Rules.PlayerSlot && s is not (6 or 7) && b.AiBlockForTest(s) is { Length: > 0x9df }).ToList();
                var top = slots.ToDictionary(s => s, _ => new TableUse()); var still = new Dictionary<uint, (Vector2I Cell, double Since)>();
                int updates = (int)Math.Round(minutes * 60 * b.Rules.TicksPerSecond), sample = (int)Math.Round(10 * b.Rules.TicksPerSecond);
                for (int t = 1; t <= updates; t++)
                {
                    b.Advance(1 / b.Rules.TicksPerSecond);
                    if (t % sample != 0) continue;
                    foreach (int s in slots)
                    {
                        var ai = b.AiBlockForTest(s); int Used(int list) => Enumerable.Range(0, 20).Count(k => ai[list + k * 0x15] != 0xff);
                        var soldiers = b.Actors.Where(a => a.Alive && a.Record[3] == s && !a.Structure && !a.Worker && a.Rules.Damage > 0).ToList();
                        var loose = soldiers.Where(a => a.Record[0x1b] == 0).ToList(); int stuck = 0;
                        foreach (var a in soldiers)
                        {
                            if (!still.TryGetValue(a.Id, out var was) || was.Cell != a.Cell) still[a.Id] = (a.Cell, b.Elapsed);
                            else if (a.Record[0x1b] == 0 && b.Elapsed - was.Since >= 120) stuck++;
                        }
                        if (ai[0x9df] >= 50 && top[s].SquadsFullAt < 0) top[s].SquadsFullAt = b.Elapsed;
                        top[s].Max(new TableUse { Squads = ai[0x9df], SquadIds = Enumerable.Range(1, 255).Count(n => ai[0x7b + n] != 0), Military = Used(0x1ab), Orders = Used(0x34f), Economy = Used(0x4f3),
                            Plans = Used(0x697), Requests = Used(0x83b), Messages = Enumerable.Range(0, 8).Count(k => b.Diplomacy.Queue[s, k].Type != 0xff), Soldiers = soldiers.Count, Loose = loose.Count, StuckLoose = stuck });
                    }
                }
                foreach (int s in slots)
                {
                    var u = top[s]; GD.Print($"AITABLES map {map} slot {s}{(s == b.Rules.HordeSlot ? " (horde)" : "")} ({minutes} min): {u}");
                    if (u.Squads >= 50) squadsFull.Add($"map {map} slot {s}{(s == b.Rules.HordeSlot ? " (horde)" : "")} at {u.SquadsFullAt / 60:0.0} min"); if (u.SquadIds >= 255) full.Add($"map {map} slot {s}: squad numbers");
                    foreach (var (name, value) in new[] { ("military", u.Military), ("orders", u.Orders), ("economy", u.Economy), ("plans", u.Plans), ("requests", u.Requests) }) if (value >= 20) full.Add($"map {map} slot {s}: {name}");
                    if (u.Messages >= 8) full.Add($"map {map} slot {s}: messages");
                }
                Check(slots.Count > 0, $"Map {map}: the AI settlements were measured ({slots.Count})");
            }
            Check(full.Count == 0, $"No list of 20 records, no squad-number pool and no queue of messages of the AI is full in {minutes} minutes on the maps 1, 3, 6 ({string.Join("; ", full)})");
            // Measured 31.12 (G197): the 50 squads fill only for the horde of the map 3, after about 20 minutes; the record list sits between +9E0 and +19E4, where other fields of the block begin,
            // so the ported x86 (OriginalBlockG21*, OriginalUnitActions) cannot see more of them. Not extended: docs/remake.md, «Таблицы ИИ».
            GD.Print($"AITABLES squads full: {(squadsFull.Count == 0 ? "none" : string.Join("; ", squadsFull))}");
        }
        finally { MapAssets.Current = before; }
    }
}
