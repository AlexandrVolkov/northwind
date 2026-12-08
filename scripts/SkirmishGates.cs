using System;
using System.Buffers.Binary;
using System.Linq;
using Godot;
namespace Northwind;

/// <summary>Gates (ARMY__02 #14, docs/gates.md). The state machine is the original one: WRK 0xD85 (ARMY__02.WRK) reads the command state in +14 (2 open, 3 close, 4 automatic)
/// and calls FS:91 (LE:1 D5B1, opening), FS:95 (D61D, closing) or FS:C1 (D689, automatic); the opening runs 32 steps of 3 updates, each raising the gate (+0C, +22) by one pixel;
/// halfway (+22 = 16) the gate must find its cells free in plane 2 (AC63) and moves there (+0D = 2, passable), closing does the same back to plane 1. A unit in the way holds the
/// gate for 30 updates. The automatic mode scans every 32 updates (D895: an enemy near closes the gate, none opens it) and opens or closes accordingly.
/// The motion and the automaton are the ported OriginalGateMotion (D5B1, D61D, D689; the scan is D895: an enemy near closes the gate); the two clouds of dust at completion are requested from the effect pool (drawn when the pool records are).</summary>
public sealed partial class Skirmish
{

    /// <summary>The sprite's lift in pixels (+22: 0 closed … 32 open).</summary>
    public float GateLift(SkirmishActor actor) => actor.Index02 == 14 && actor.Record.Length > 0x23 ? actor.Record[0x22] : 0;

    /// <summary>The player's buttons «Открыть» / «Закрыть» / «Автомат» set the command state of 0xD85 (+14).</summary>
    public void SetGateMode(SkirmishActor gate, int mode)
    {
        LogOrder("GateMode", [gate.Id], mode);
        if (gate.Index02 != 14 || gate.Team != 0 || !gate.Alive || gate.ConstructionRemaining > 0) return;
        gate.GateMode = mode; gate.Record[0x14] = (byte)(mode == 1 ? 2 : mode == 0 ? 3 : 4); gate.Record[0x15] = 0; gate.Record[0x23] = 0;
        Log(mode == 1 ? "Ворота открываются." : mode == 0 ? "Ворота закрываются." : "Ворота в автоматическом режиме.");
    }

    /// <summary>Finished: the gate stands open (plane 2) or closed (plane 1) and its lift is complete.</summary>
    public bool GateIsOpen(SkirmishActor gate) => gate.Record[0x0d] == 2;

    /// <summary>The services of the gate motion of the original (OriginalGateMotion: D5B1, D61D, D689): AC63 for the place, 43B0 for the footprint, D895 for the enemy near.</summary>
    private sealed class GateWorld(Skirmish battle, SkirmishActor gate) : IGateMotionWorld
    {
        public (bool Free, bool Blocked, byte[] Blocker) Place(byte template, byte army, byte mode, uint x, uint y)
        {
            var probe = OriginalCreationPlacement.Probe((byte)battle.Map.Width, (byte)battle.Map.Height, battle.Map.Cells, battle._properties, battle.Occupancy.Cells, Math.Min(mode, (byte)2),
                gate.Parameters, x, y, reference => { var o = battle.ResolveMovementObject(reference); return (o.Record, o.Template); });
            return probe.Status switch
            {
                BuilderProbe.Clear => (true, false, []),
                BuilderProbe.Blocked => (false, true, battle.ResolveMovementObject(probe.Blocker).Record),
                _ => (false, false, []),
            };
        }
        public void Occupancy(uint reference)
        {
            if (reference == 0) { battle.Occupancy.ClearReference(gate.Id); return; }
            battle.Occupancy.WriteFootprint(gate.Parameters[3], gate.Parameters[4], gate.Record[0x0d], BinaryPrimitives.ReadUInt32LittleEndian(gate.Record.AsSpan(4)), BinaryPrimitives.ReadUInt32LittleEndian(gate.Record.AsSpan(8)), reference);
        }
        public bool SearchEnemy(byte mode) => OriginalTargetRules.FindEnemy(gate.Id, gate.Record, gate.Parameters, mode != 0, new SearchWorld(battle, gate.Record[3])).Target != 0;
        public uint Reference => gate.Id;
    }
    /// <summary>D5B1 (open, true) / D61D (close, false) — one call; returns true when the movement is finished (bl bit 0x40).</summary>
    private bool GateStep(SkirmishActor gate, bool opening)
    {
        var world = new GateWorld(this, gate);
        return ((opening ? OriginalGateMotion.Raise(gate.Record, world) : OriginalGateMotion.Lower(gate.Record, world)) & 0x40) != 0;
    }

    private void TickGate(SkirmishActor gate)
    {
        var r = gate.Record;
        // frame: the stage follows the condition downwards (frame 0 whole … 5 nearly destroyed)
        int full = Math.Max(1, (int)gate.Template.InitialCondition);
        int stage = Math.Clamp((full - Math.Min(full, (int)(sbyte)r[0x19])) * 6 / (full + 1), 0, 5);
        BinaryPrimitives.WriteUInt16LittleEndian(r.AsSpan(1), (ushort)(gate.Template.InitialFrame + stage));
        if (gate.ConstructionRemaining > 0) return;
        if ((r[0x14] & 0x80) != 0)
        {
            // 0xDE5: a finished gate starts automatic, its condition is set to 32h and two clouds of dust (ARMY__02 type 7, layer 1) rise at its sides (FS:19 at x − 23h and x + 1Fh, y + 8)
            r[0x14] = 4; r[0x15] = 0; r[0x23] = 0; r[0x19] = 0x32; gate.GateMode = 2;
            uint x = BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(4)) - 0x23, y = BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(8)) + 8;
            RequestEffect(r[0], 7, x, y, r, (uint)Math.Max(0, gate.PoolRecord));
            RequestEffect(r[0], 7, x + 0x42, y, r, (uint)Math.Max(0, gate.PoolRecord));
        }
        if ((sbyte)r[0x19] <= 0x19 && r[0x14] != 3 && GateIsOpen(gate)) { r[0x14] = 3; r[0x15] = 0; r[0x23] = 0; }   // 0xDB2: a gate damaged to half closes itself
        switch (r[0x14] & 7)
        {
            case 2: r[0x0f] = 0x18; if (GateStep(gate, true)) { r[0x14] = 0; r[0x15] = 0; r[0x23] = 0; } break;
            case 3: if (r[0x0f] != 0) r[0x0f] = 0x14; if (GateStep(gate, false)) { r[0x14] = 0; r[0x15] = 0; r[0x23] = 0; } break;
            case 4: GateAutomatic(gate); break;
        }
    }
    /// <summary>D689: every 32 updates the scan (D895: an enemy near closes the gate, none opens it); then +23 = 1 (opening) or 2 (closing) until the movement is done.</summary>
    private void GateAutomatic(SkirmishActor gate)
    {
        var world = new GateWorld(this, gate);
        OriginalGateMotion.Step(gate.Record, world, () => world.SearchEnemy(0));
    }
}
