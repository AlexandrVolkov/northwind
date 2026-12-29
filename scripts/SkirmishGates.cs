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
        public bool Damage(byte[] target, int amount) => battle.ExtendedReceiver?.Invoke(target, amount) == true; // C167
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
        public bool SearchEnemy(byte mode) => OriginalTargetRules.FindEnemy(gate.Id, gate.Record, gate.Parameters, mode != 0, new SearchWorld(battle, gate.Record[3], gate: true)).Target != 0;
        public uint Reference => gate.Id;
    }
    /// <summary>A finished gate steps its WRK script (ARMY__02.WRK D85 = k 15, <see cref="OriginalBuildingScripts.Run"/> AH = 1): the frame by the condition (FS:8D = CA49), the half-damage closing,
    /// the commands 2 (FS:91 = D5B1), 3 (FS:95 = D61D) and 4 (FS:C1 = D689) and the removal of a collapsed gate (FS:15). The construction is the same script (StepConstructionScript): its first update sets 32h and the automatic state.</summary>
    private void TickGate(SkirmishActor gate)
    {
        int kind = ConstructionScriptKind(gate);
        if (kind is not (5 or 15)) return;
        OriginalBuildingScripts.Run(new ScriptWorld(this, gate), gate.Record, 1, 0, kind, null, out _);
        gate.GateMode = (gate.Record[0x14] & 7) switch { 2 => 1, 3 => 0, 4 => 2, _ => gate.GateMode };
        if (gate.ConstructionRemaining > 0 && gate.Alive && (gate.Record[0x14] & 0x87) != 1) { gate.ConstructionRemaining = 0; FinishConstruction(gate); }   // the first update (0xDE5) finishes the gate
    }
}
