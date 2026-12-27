using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using Godot;
using Northwind;

/// <summary>The step of a walker on the live occupancy map (docs/campaign-soak.md, «Бронь шага»): tools/make_step_footprint_oracle.py runs 70B0 with all it calls in the original (7FA7, 7C63, 73F5, BB26, 43B0, 43B7, 9B0D, 9A8E);
/// here the units of the skirmish walk the same scenes through the code of the game, and every update the records and the planes must be the same.</summary>
public partial class TestRunner
{
    private void StepFootprintChecks()
    {
        using var document = JsonDocument.Parse(Godot.FileAccess.GetFileAsString("res://tests/fixtures/step-footprint.json")); var file = document.RootElement; int origin = file.GetProperty("origin").GetInt32(), updates = 0;
        var army = GameData.Read<TemplatesData>("res://assets/imported/templates.json").Armies["ARMY__02.DAT"].Templates;
        foreach (var scene in file.GetProperty("cases").EnumerateArray())
        {
            string name = scene.GetProperty("name").GetString()!; bool war = scene.TryGetProperty("war", out var w) && w.GetBoolean();
            using var battle = CreateSkirmish(); var grid = battle.Occupancy; battle.OriginalBrain = true; battle.ImprovedAi = battle.ProvisionalGuidance = false; battle.PlainPaths = true;   // the guidance of the improved mode (SearchPath) is not a part of 73F5

            var properties = Convert.FromHexString(battle.Map.SegmentPropertiesHex); uint plain = (uint)Enumerable.Range(0, properties.Length / 8).First(k => properties[8 * k] == 0);
            Array.Fill(battle.Map.Cells, plain); grid.LoadCells(new uint[grid.Cells.Length]);
            var units = scene.GetProperty("units").EnumerateArray().ToArray(); var actors = battle.Actors.Where(a => a.Alive && !a.Structure && a.Record.Length >= 0x2e).Take(units.Length).ToArray();
            Check(actors.Length == units.Length, $"{name}: the skirmish has units enough");
            uint tower = battle.Actors.First(a => a.Alive && a.Structure).Id;
            if (scene.TryGetProperty("walls", out var walls)) foreach (var cell in walls.EnumerateArray()) grid.SetCell((cell[1].GetInt32() + origin) * grid.Width + cell[0].GetInt32() + origin, tower);
            battle.Diplomacy.Hostile[0] = war ? 1u << 2 : 0; battle.Diplomacy.Hostile[2] = war ? 1u : 0;
            var walking = new HashSet<int>(); var goals = new Vector2I[units.Length];
            for (int i = 0; i < units.Length; i++)
            {
                var u = units[i]; var a = actors[i]; var template = Convert.FromHexString(army[u.GetProperty("template").GetInt32()].RawRecordHex);
                if (u.GetProperty("size").ValueKind == JsonValueKind.Array) { template[3] = (byte)u.GetProperty("size")[0].GetInt32(); template[4] = (byte)u.GetProperty("size")[1].GetInt32(); }
                a.Route.Clear(); a.Parameters = template; a.Goal = a.ResumeGoal = null; a.Target = 0; a.Stepping = false; var r = a.Record;
                Array.Clear(r, 0x14, 0x2e - 0x14); Array.Fill(r, (byte)0xff, 0x28, 4);
                r[3] = (byte)u.GetProperty("owner").GetInt32(); r[0x0d] = 0; r[0x14] = (byte)u.GetProperty("f14").GetInt32(); r[0x19] = 40; r[0x25] = (byte)u.GetProperty("heading").GetInt32();
                uint x = (uint)((u.GetProperty("cell")[0].GetInt32() + origin) * 32 + 16), y = (uint)((u.GetProperty("cell")[1].GetInt32() + origin) * 32 + 16);
                BitConverter.TryWriteBytes(r.AsSpan(4), x); BitConverter.TryWriteBytes(r.AsSpan(8), y);
                grid.WriteFootprint(template[3], template[4], 0, x, y, a.Id);
                if (u.GetProperty("goal").ValueKind != JsonValueKind.Array) continue;
                goals[i] = new(u.GetProperty("goal")[0].GetInt32() + origin, u.GetProperty("goal")[1].GetInt32() + origin); a.Goal = goals[i] + new Vector2I(template[3] / 2, template[4] / 2);   // 74EF compares the goal with the first cell of the footprint; SearchPath takes the cell of the middle (docs/native-route-search.md; nobody who walks in the data is larger than one cell)
                r[0x2d] = 0x22; r[0x22] = (byte)goals[i].X; r[0x23] = (byte)goals[i].Y; walking.Add(i);
                if (!u.TryGetProperty("route", out var route)) continue;
                var way = new List<Vector2I> { new((int)(x >> 5), (int)(y >> 5)) };
                foreach (int step in route.EnumerateArray().Select(q => q.GetInt32()).Where(q => q != 8)) way.Add(way[^1] + new Vector2I(OriginalRouteSearch.Deltas[step].X, OriginalRouteSearch.Deltas[step].Y));
                a.Route.Set(way); for (int k = 0; k < 3; k++) r[0x24 + k] = (byte)u.GetProperty("phase")[k].GetInt32(); a.Stepping = true;
            }
            var numbers = actors.Select((a, i) => (a.Id, i)).ToDictionary(p => p.Id, p => p.i); int stopAt = -1, stopped = -1;
            if (scene.TryGetProperty("stop", out var stop)) { stopAt = stop[0].GetInt32(); stopped = stop[1].GetInt32(); }
            var bleed = scene.TryGetProperty("bleed", out var b) ? (At: b[0].GetInt32(), Who: b[1].GetInt32()) : (At: -1, Who: -1);
            int tick = 0; string difference = "";
            foreach (var frame in scene.GetProperty("frames").EnumerateArray())
            {
                battle.StepBudget = 5;
                for (int i = 0; i < actors.Length; i++)
                {
                    var r = actors[i].Record;
                    if (i == bleed.Who && tick >= bleed.At)   // 912E takes the last point: the whole turn, the step of this update is still made, and he lies down at the next one
                    {
                        if (tick == bleed.At) { r[0x19] = r[0x1a] = 1; walking.Remove(i); }
                        battle.VisitForTest(actors[i], scene.GetProperty("random").GetByte());
                    }
                    else if (tick == stopAt && i == stopped) { battle.EndStep(actors[i]); r[0x2d] = 0; walking.Remove(i); }
                    else if (walking.Contains(i) && (battle.StepWalk(actors[i]) & 0xc0) != 0) { r[0x2d] = 0; r[0x24] = 0; walking.Remove(i); }
                }
                string now = string.Join(' ', actors.Select(a =>
                {
                    var r = a.Record; return $"{BitConverter.ToUInt32(r, 4) - origin * 32},{BitConverter.ToUInt32(r, 8) - origin * 32},{Convert.ToHexStringLower(r.AsSpan(0x24, 4))}{r[0x2c]:x2},{r[0x17]:x2}{r[0x19]:x2}," +
                        (BitConverter.ToUInt32(r, 0x28) == uint.MaxValue ? "-" : $"{r[0x28] & 0x7f:x2}");
                })) + " | ";
                var cells = new List<string>(); for (int k = 0; k < grid.Cells.Length; k++) if (grid.Cells[k] is var id && id != 0 && id != tower) cells.Add($"{k % grid.Width - origin},{k / grid.Width - origin}={(numbers.TryGetValue(id, out int n) ? n : -1)}");
                now += string.Join(' ', cells); updates++;
                if (now != frame.GetString()) { difference = $"update {tick}\n  original {frame.GetString()}\n  port     {now}"; break; }
                tick++;
            }
            Check(difference == "", $"The step on the occupancy map, {name}: {tick} updates as in the original {difference}");
        }
        Check(updates > 3000, $"The scenes of the step were walked ({updates} updates)");
    }
}
