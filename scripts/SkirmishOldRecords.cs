using System.Buffers.Binary;
namespace Northwind;

/// <summary>The old record of an object that D1BA has copied into the chain of another participant (docs/handover-pass.md). It stays in the chain of the one who had the object, with the health 0 and 280h in +17 (D298..D2A4), and its
/// script goes on: a building smokes once (C8E0: +19 &lt; +1A), counts +19 down to FAh and is taken off by 98DB; a unit counts by A5A9. Nobody finds it on the map: the planes hold the copy.</summary>
public sealed partial class Skirmish
{
    /// <summary>The ids of the old records: the object keeps its own id, which every reference of the port follows.</summary>
    private const uint OldRecordIds = 0x7e000000;
    private readonly Dictionary<int, SkirmishActor> _oldRecords = [];
    /// <summary>The object whose turn of the pass is running, and what D1BA made of it in that turn (CC19, 89EA): the script goes on with the old record, so the copy waits for the end of the turn.</summary>
    private SkirmishActor? _turn;
    private (byte[] Copy, int Place, byte Owner)? _handed;
    /// <summary>The copy D1BA has made of the object whose turn it is.</summary>
    internal byte[]? HandedCopy => _handed?.Copy;
    /// <summary>For the checks: the old records on the way out, by their places in the pool.</summary>
    internal IReadOnlyDictionary<int, SkirmishActor> OldRecords => _oldRecords;

    /// <summary>D28D..D2B8 after the place of the copy is found.</summary>
    private void SplitRecord(SkirmishActor actor, int copyPlace, byte newOwner)
    {
        var record = actor.Record; var copy = record.ToArray(); int flags = BinaryPrimitives.ReadUInt16LittleEndian(record.AsSpan(0x17));
        copy[3] = newOwner; BinaryPrimitives.WriteUInt16LittleEndian(copy.AsSpan(0x17), (ushort)(flags & 0xfd7f));
        BinaryPrimitives.WriteUInt16LittleEndian(record.AsSpan(0x17), (ushort)((flags | 0x280) & 0xfeff)); record[0x19] = 0;
        if (actor == _turn) _handed = (copy, copyPlace, newOwner);
        else { LeaveRecord(actor, record.ToArray()); TakeCopy(actor, copy, copyPlace, newOwner); }
    }
    /// <summary>The end of the turn in which the object was handed over: 434D..4384 with the old record, then the object is the copy.</summary>
    private void EndSplitTurn(SkirmishActor actor)
    {
        if (_handed is not { } h) return;
        _handed = null; Tail(actor.Record, 0); LeaveRecord(actor, actor.Record.ToArray()); TakeCopy(actor, h.Copy, h.Place, h.Owner);
    }
    private void TakeCopy(SkirmishActor actor, byte[] copy, int place, byte owner)
    {
        copy.CopyTo(actor.Record, 0); actor.PoolRecord = place; actor.Team = TeamOfSlot(owner); actor.Collapsing = false; _chainChanged = true;
        actor.Target = 0; actor.ResumeGoal = null; actor.Route.Clear();
        actor.Goal = copy.Length >= 0x2e && (copy[0x2d] & 15) == 2 ? new Godot.Vector2I(copy[0x22], copy[0x23]) : null;   // the copy still walks (+2D, +22/+23 are copied): 7FA7 searches the way again from the state 0 of 9A8E
    }
    /// <summary>The record <paramref name="old"/> stays at the place of the object in the pool until its script has counted it down.</summary>
    private void LeaveRecord(SkirmishActor of, byte[] old)
    {
        int place = of.PoolRecord; if (place < 0) return;
        var source = new ObjectRecord { RuntimeReference = OldRecordIds + (uint)place, TemplateName = of.Source.TemplateName, TemplateFile = of.Source.TemplateFile, TemplateIndex = of.Source.TemplateIndex, RecordBytes = old.Length };
        var left = new SkirmishActor { Source = source, Template = of.Template, Parameters = of.Parameters, Record = old, Rules = of.Rules, Team = of.Team, PoolRecord = place, Successor = of.Id, Collapsing = of.Structure };
        _oldRecords[place] = left; _loose[old] = place; ObjectPool.Store(place, old, old[0], old[0xe]); Script(old, place, ScriptKind.OldRecord, of: left);
        // Who had the object in +1C keeps the address of the old record: he finds it without health and leaves it with the experience of a victory (8ABF), or his tail finds its 200h (4360).
        if (!Rules.OldPlayerMaps)
            foreach (var other in Actors) if (other != of && other.Record.Length >= 0x20 && BinaryPrimitives.ReadUInt32LittleEndian(other.Record.AsSpan(0x1c)) == of.Id) BinaryPrimitives.WriteUInt32LittleEndian(other.Record.AsSpan(0x1c), source.RuntimeReference);
        // CE3: the fire holds the address too, finds no health there and dies down; the copy does not burn.
        if (!Rules.OldFallenBlows)
            foreach (var fire in Stones) if (fire[0] is OriginalBurnRules.Small or OriginalBurnRules.Medium or OriginalBurnRules.Large && BinaryPrimitives.ReadUInt32LittleEndian(fire.AsSpan(0x18)) == of.Id) BinaryPrimitives.WriteUInt32LittleEndian(fire.AsSpan(0x18), source.RuntimeReference);
    }
    private void StepOldRecord(SkirmishActor old)
    {
        var r = old.Record;
        if (old.Structure)
        {
            int kind = ConstructionScriptKind(old);
            if (kind is 5 or 15) OriginalBuildingScripts.Run(new ScriptWorld(this, old), r, 1, 0, kind, null, out _);
            else if (TailLed(old)) StepBuildingScript(old, false);
            else FrameTail(old);
        }
        else
        {
            DeathHead(old);   // before the vitals. 43E5 of a record that has never had a turn puts it on the planes until the copy has its own; the port names the copy there at once
            OriginalDeathRules.Step(r, old.Parameters, new OldRecordDeath(this, old));   // 90EF → 95D3 → A4DF: the bit 80h leads to A5A9, without a cry, a corpse and 43B0
            DeathTail(old);
        }
        if (_oldRecords.ContainsValue(old)) ObjectPool.Store(old.PoolRecord, r, r[0], r[0xe]);
    }
    /// <summary>98DB of an old record (CA20 and A4DF pass the ruin and 43B0 by, the bit 80h of +17).</summary>
    private void EndOldRecord(SkirmishActor old)
    {
        if (!_oldRecords.Remove(old.PoolRecord)) return;
        ObjectPool.Store(old.PoolRecord, old.Record, old.Record[0], old.Record[0xe]); RemoveLoose(old.Record);
    }
    private sealed class OldRecordDeath(Skirmish battle, SkirmishActor old) : IDeathWorld
    {
        public void ClearOccupancy() => throw new InvalidOperationException("A4FE of an old record");
        public void Corpse(byte army, byte code, uint x, uint y) => throw new InvalidOperationException("A5A1 of an old record");
        public byte TerrainClass() => throw new InvalidOperationException("A575 of an old record");
        public void Remove() => battle.EndOldRecord(old);
    }
}
