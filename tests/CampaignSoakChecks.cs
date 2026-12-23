using System;
using System.Buffers.Binary;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Text;
using Godot;
using Northwind;

/// <summary>Long runs of the maps of the campaign without orders of the player (docs/campaign-soak.md): the AI settlements, the horde, the beasts and the scripts live on their own, and the invariants of the world are
/// looked over on the way. Without arguments every map runs for <see cref="ShortTicks"/> updates; SOAK_MAP=1,7 SOAK_TICKS=36400 SOAK_PLAYER=0 runs the given maps for longer (SOAK_RAID=1: with the troop of the player at war) and prints a line per 100 s of the game.</summary>
public partial class TestRunner
{
    private const int ShortTicks = 2000;
    private void CampaignSoakChecks()
    {
        string Env(string name) => System.Environment.GetEnvironmentVariable(name) ?? "";
        var maps = Env("SOAK_MAP") is { Length: > 0 } list ? list.Split(',').Select(int.Parse).ToArray() : [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 21, 22];
        int ticks = Env("SOAK_TICKS") is { Length: > 0 } t ? int.Parse(t) : ShortTicks; bool talk = Env("SOAK_TICKS") != "";
        int? asked = Env("SOAK_PLAYER") is { Length: > 0 } p ? int.Parse(p) : null;
        bool raid = Env("SOAK_RAID") == "1";
        var templates = GameData.Read<TemplatesData>("res://assets/imported/templates.json"); int previous = MapAssets.Current;
        try
        {
            foreach (int map in maps)
            {
                MapAssets.Current = map; var scenario = GameData.Read<ScenarioData>(MapAssets.Path("scenario.json"));
                var rules = SkirmishMain.CampaignRules(scenario, asked ?? (map == 7 ? 1 : map == 9 ? 2 : 0)); rules.TestMode |= raid;
                using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Path("map.json")), scenario, templates, rules);
                SkirmishMain.StartTweaks(battle);
                var watch = new SoakWatch(battle); string failure = ""; int tick = 0;
                try { for (; tick < ticks; tick++) { if (raid && tick % 200 == 100) Raid(battle); watch.Step(tick, () => battle.Advance(1 / 18.2)); if (talk && tick % 1820 == 1819) GD.Print($"SOAK {map} {watch.Line(tick)}"); } }
                catch (Exception e) { failure = $"update {tick}: {e.GetType().Name} {e.Message} {e.StackTrace?.Split('\n').FirstOrDefault(l => l.Contains("Northwind"))?.Trim()}"; }
                Check(failure == "", $"Map {map}: {ticks} updates run without an exception ({failure})");
                foreach (var (kind, found) in watch.Findings)
                {
                    if (talk) foreach (string line in found.Take(12)) GD.Print($"SOAK {map} FOUND {kind}: {line}");
                    Check(found.Count == 0, $"Map {map}: {kind}: {found.Count} ({string.Join(" | ", found.Take(3))})");
                }
            }
        }
        finally { MapAssets.Current = previous; }
    }

    /// <summary>SOAK_RAID=1: the player at war. His whole troop attacks the nearest living building of another settlement, again every 200 updates (Skirmish.Attack declares the war); the test mode of the game keeps the leader alive.</summary>
    private static void Raid(Skirmish battle)
    {
        var men = battle.Actors.Where(a => a.Alive && !a.Structure && !a.Worker && a.Record[3] == battle.Rules.PlayerSlot).ToArray(); if (men.Length == 0) return;
        var goal = battle.Actors.Where(a => a.Alive && a.Structure && a.Record[3] != battle.Rules.PlayerSlot && battle.AiSlots.Contains(a.Record[3])).OrderBy(a => a.Cell.DistanceSquaredTo(men[0].Cell)).FirstOrDefault();
        if (goal != null) battle.Attack(men.Select(a => a.Id), goal.Id);
    }
    private sealed class SoakWatch(Skirmish battle)
    {
        public const string Ghosts = "cells held by a removed or unknown unit", Bodies = "dead units nobody has buried", Lost = "living units not on the plane (neither inside a building, +17 bit 80h, nor of the kind 40000h of 81E3)", Routes = "blocks of the route pool nobody walks by",
            Stores = "stores below zero", Stuck = "units that walk without moving for 10 minutes";
        public readonly Dictionary<string, List<string>> Findings = new() { [Ghosts] = [], [Bodies] = [], [Lost] = [], [Routes] = [], [Stores] = [], [Stuck] = [] };
        private readonly Dictionary<string, HashSet<string>> _pending = []; private readonly HashSet<string> _told = [];
        private readonly Dictionary<uint, (uint X, uint Y, int Since)> _still = []; private readonly Stopwatch _clock = new(); private double _worst; private int _spent;
        public void Step(int tick, Action advance)
        {
            long before = Stopwatch.GetTimestamp(); _clock.Start(); advance(); _clock.Stop(); _worst = Math.Max(_worst, Stopwatch.GetElapsedTime(before).TotalMilliseconds); _spent++;
            if (tick % 40 == 39) Look(tick);
        }
        /// <summary>A finding counts when two looks in a row (40 updates) see it: a unit may die or step in the middle of an update.</summary>
        private void Look(int tick)
        {
            var seen = new Dictionary<string, HashSet<string>>(); void Note(string kind, string what) { if (!seen.TryGetValue(kind, out var s)) seen[kind] = s = []; s.Add(what); }
            string Name(SkirmishActor a) => $"{a.Id:X} {a.Source.TemplateFile[..8]}:{a.Source.TemplateIndex} {a.Source.TemplateName} of {a.Record[3]}";
            var onPlane = new HashSet<uint>(); foreach (uint v in battle.Occupancy.Cells) if (v != 0) onPlane.Add(v);
            foreach (uint id in onPlane) if (battle.ActorOf(id) is { } a && a.Removed && !a.Structure && (a.Record[0x17] & 0x20) == 0) Note(Ghosts, $"{Name(a)} {a.Cell}");   // 20h: CB21 let a dead soldier out of a building, as the original does
            var held = new HashSet<int>();
            foreach (var a in battle.Actors)
            {
                if (a.Structure || a.Record.Length < 0x2e) continue;
                if (OriginalRoutePool.Cursor(a.Record) is var c && c / 2 < battle.RoutePool.Bytes.Length) held.Add((int)(c / 2) / OriginalRoutePool.BlockBytes);
                if (!a.Alive && !a.Removed && !a.Dying) Note(Bodies, $"{Name(a)} {a.Cell}");
                if (!a.Alive || a.Removed) { _still.Remove(a.Id); continue; }
                if (!onPlane.Contains(a.Id) && (a.Record[0x17] & 0x80) == 0 && (BinaryPrimitives.ReadUInt32LittleEndian(a.Parameters.AsSpan(0x40)) & 0x40000) == 0) Note(Lost, $"{Name(a)} {a.Cell} +0D {a.Record[0x0d]:X2}");
                uint x = BinaryPrimitives.ReadUInt32LittleEndian(a.Record.AsSpan(4)), y = BinaryPrimitives.ReadUInt32LittleEndian(a.Record.AsSpan(8));
                if ((a.Record[0x2d] & 15) != 2 || !_still.TryGetValue(a.Id, out var s) || s.X != x || s.Y != y) _still[a.Id] = (x, y, tick);
                else if (tick - s.Since > 10920) Note(Stuck, $"{Name(a)} {a.Cell} +14 {a.Record[0x14]:X2} +15 {a.Record[0x15]:X2} +22 {a.Record[0x22]},{a.Record[0x23]} +24 {a.Record[0x24]:X2} +25 {a.Record[0x25]:X2}");
            }
            for (int k = 0; k < battle.RoutePool.Bytes.Length / OriginalRoutePool.BlockBytes; k++) if (battle.RoutePool.Bytes[k * OriginalRoutePool.BlockBytes] != 255 && !held.Contains(k)) Note(Routes, $"block {k}");
            void Quad(string who, ResourceQuad q) { if ((int)q.First < 0 || (int)q.Second < 0 || (int)q.Third < 0 || (int)q.Fourth < 0) Note(Stores, $"{who} {q}"); }
            Quad("player", battle.Resources); foreach (int slot in battle.AiSlots) if (battle.AiBlock(slot).Length > 0) Quad($"participant {slot}", battle.AiResources(slot));
            foreach (var (kind, now) in seen) { foreach (string what in now) if (_pending.TryGetValue(kind, out var last) && last.Contains(what) && _told.Add(kind + what)) Findings[kind].Add($"update {tick}: {what}"); }
            _pending.Clear(); foreach (var (kind, now) in seen) _pending[kind] = now;
        }
        public string Line(int tick)
        {
            var s = new StringBuilder($"{(tick + 1) / 18.2 / 60:0.0} min, {_clock.Elapsed.TotalMilliseconds / Math.Max(1, _spent):0.0} ms (worst {_worst:0}):"); _clock.Reset(); _worst = 0; _spent = 0;
            foreach (int slot in battle.AiSlots.Append(battle.Rules.PlayerSlot).Distinct().Order())
            {
                var men = battle.Actors.Where(a => a.Alive && !a.Structure && a.Record[3] == slot).ToList(); int houses = battle.Actors.Count(a => a.Alive && a.Structure && a.Record[3] == slot);
                if (men.Count == 0 && houses == 0) continue;
                var q = slot == battle.Rules.PlayerSlot ? battle.Resources : battle.AiResources(slot);
                s.Append($" [{slot}] men {men.Count(a => !a.Worker)}+{men.Count(a => a.Worker)}w moving {men.Count(a => (a.Record[0x2d] & 15) == 2)} houses {houses} stores {q.First}/{q.Second}/{q.Third}/{q.Fourth} war {battle.Diplomacy.Hostile[slot]:X};");
            }
            return s.ToString();
        }
    }
}
