using System;
using System.Collections.Generic;

namespace Northwind;

/// <summary>The pool of the object records of the skirmish as the original keeps it (LE:1 A758, D1BA): a chain of records per owner, each record at least its template size long, the new object is put first-fit by
/// <see cref="OriginalObjectAllocator.FindBlock"/>. The actors of the port are objects of C#, so this is a shadow of the pool: it is filled with the records of the scenario in the order of the files (every slot, not only the
/// two that the skirmish plays) and gives every object that the skirmish creates the address that the original would give it. Debt: the records are not the bytes of the actors (the actors keep their own copy), the objects
/// that die are not marked (D1BA), the state record 0x11 is not written from it.</summary>
public sealed class SkirmishObjectPool
{
    public const int Owners = 9, Span = 0x10000;
    private readonly AllocMemory _m;
    private readonly Dictionary<ObjectRecord, int> _offsets = [];

    public SkirmishObjectPool(byte[][] templateSizes, uint[][]? templateFlags = null, byte[][]? templateHealth = null, ushort[][]? templateFrames = null, uint[][]? templateScripts = null)
    {
        _m = new AllocMemory { Pool = new byte[Owners * Span + 0x100], First = new uint[Owners], End = new uint[Owners], Hint = new uint[Owners], Size = new byte[templateSizes.Length][] };
        for (int a = 0; a < templateSizes.Length; a++) _m.Size[a] = templateSizes[a];
        _m.Flags = new uint[templateSizes.Length][];
        for (int a = 0; a < templateSizes.Length; a++) _m.Flags[a] = templateFlags != null && a < templateFlags.Length ? templateFlags[a] : new uint[templateSizes[a].Length];
        _m.Hp = new byte[templateSizes.Length][]; _m.Frame = new ushort[templateSizes.Length][]; _m.Script = new uint[templateSizes.Length][];
        for (int a = 0; a < templateSizes.Length; a++)   // A758 reads DAT[45] (the health), DAT[48] (the frame) and DAT[3B] (the script) of the template
        {
            _m.Hp[a] = templateHealth != null && a < templateHealth.Length ? templateHealth[a] : new byte[templateSizes[a].Length];
            _m.Frame[a] = templateFrames != null && a < templateFrames.Length ? templateFrames[a] : new ushort[templateSizes[a].Length];
            _m.Script[a] = templateScripts != null && a < templateScripts.Length ? templateScripts[a] : new uint[templateSizes[a].Length];
        }
        for (uint o = 0; o < Owners; o++) { _m.First[o] = _m.PoolBase + o * Span + 1; _m.End[o] = o * Span + 1; _m.Hint[o] = o * Span + 1; }   // the loader puts the file one byte behind the start of the 64 KiB block (docs/original-occupancy.md)
    }

    /// <summary>NOT the original (G193): allows chains to grow into extension blocks past the initial 64 KiB segments.</summary>
    public bool Grow { get => _m.Grow; set => _m.Grow = value; }
    /// <summary>The offset of the first byte behind the chain of the owner (counted from the start of its chain).</summary>
    public uint Length(int owner) => _m.End[owner] - (uint)owner * Span;
    /// <summary>The offset of the first byte behind the chain of the owner (counted from the base of the pool, participant +09h; works across extension blocks, G193).</summary>
    public uint End(int owner) => _m.End[owner];
    /// <summary>The address of the record (an offset from the pool base) the skirmish gave to the actor.</summary>
    public uint Address(uint offset) => _m.PoolBase + offset;
    /// <summary>The hint of the owner (the participant record +0Eh): the offset at which the last A758 put a record, from where C439 starts its walk.</summary>
    public uint Hint(int owner) => _m.Hint[owner];

    /// <summary>A record of the scenario (the load of the original, 2EA0: the file is put one byte behind the start of the block of the owner, every record keeps the length that the file gives it, so the address is
    /// owner * 10000h + 1 + the offset in the file, the reference of the object). <paramref name="length"/> is the length of the record in the file (0 = the size of the template).</summary>
    public uint Append(int owner, byte army, byte template, ObjectRecord? source = null, int length = 0)
    {
        uint size = length > 0 ? (uint)length : _m.Size[army][template], at = _m.End[owner];
        if (at + size - (uint)owner * Span >= Span) throw new InvalidOperationException("The chain of the owner is full");
        _m.Pool[at] = army; _m.Pool[at + 3] = (byte)owner; _m.Pool[at + 0xe] = template; _m.Put(_m.PoolBase + at + 0x10, size);
        _m.End[owner] = at + size;
        if (source != null)
        {   // 2EA0 reads the whole record of the file: what lies behind the size of the template (the free room of a deleted neighbour) stays in the pool
            _offsets[source] = (int)at; uint own = _m.Size[army][template];
            if (size > own && source.RawRecordHex.Length >= 2 * size) Convert.FromHexString(source.RawRecordHex.AsSpan(2 * (int)own, 2 * (int)(size - own))).CopyTo(_m.Pool.AsSpan((int)(at + own)));
        }
        return at;
    }

    /// <summary>A758 without the script of the template: the first-fit block of the chain of the owner, the record cleared and filled. Returns the offset of the record, or -1 when the chain of the owner is full (the
    /// original returns AL = FFh and the object is not made).</summary>
    public int Place(int owner, byte army, byte template, uint x, uint y, byte layer, byte condition, ushort frame)
    {
        var (found, block) = OriginalObjectAllocator.FindBlock(_m, (byte)owner, _m.Size[army][template]);
        if (!found) return -1;
        int o = (int)(block - _m.PoolBase); uint keep = _m.U32(block + 0x10);
        Array.Clear(_m.Pool, o, _m.Size[army][template]);
        _m.Put(block + 0x10, keep);
        OriginalObjectAllocator.Fill(_m.Pool.AsSpan(o), army, (byte)owner, template, layer, x, y, condition, frame);
        return o;
    }

    /// <summary>12546 → A758 for an item on the ground (army 0, <see cref="OriginalObjectScripts.CreateGroundItem"/>): the first-fit block of the chain of the owner, the fields of A758 and the AH = 0 of the item's
    /// script. Returns the offset of the record, or -1 when the chain of the owner is full.</summary>
    public int CreateGroundItem(int owner, byte template, byte layer, uint x, uint y)
    {
        var (created, reference) = OriginalObjectScripts.CreateGroundItem(_m, (byte)owner, template, layer, x, y);
        return created ? (int)reference : -1;
    }
    /// <summary>The health, frame and script A758 takes from the template (DAT[45], DAT[48], DAT[3B]).</summary>
    public (byte Health, ushort Frame, uint Script, byte Size) TemplateRow(byte army, byte template) => (_m.Hp[army][template], _m.Frame[army][template], _m.Script[army][template], _m.Size[army][template]);

    /// <summary>D1BA (<see cref="OriginalObjectAllocator.Transfer"/>): the record at <paramref name="offset"/> is copied into the first-fit block of the chain of the new owner (the copy gets the owner and loses the flags
    /// 80h and 200h of +17), the old record is marked dead (+17 |= 280h, &amp;= FEFFh, health 0). Returns the offset of the copy, or -1 when the chain of the new owner is full (the original answers AL = FFh). The notification
    /// 9A8E that the original makes first for templates without the flags 148008h is made by the caller on the record of the actor (<see cref="Skirmish.HandOver"/>).</summary>
    public int Transfer(int offset, byte newOwner)
    {
        int copy = -1;
        return OriginalObjectAllocator.Transfer(_m, _m.PoolBase + (uint)offset, newOwner, () => { }, at => copy = (int)at) ? copy : -1;
    }

    /// <summary>The offset of the record of a scenario object in the pool (-1: the object is not in the pool).</summary>
    public int OffsetOf(ObjectRecord source) => _offsets.TryGetValue(source, out var at) ? at : -1;

    /// <summary>The bytes of the record of an actor put into its place of the pool: the record is as long as its template (the actor of a scenario may keep a shorter record), the length of the block +10h and the
    /// layout of the chain stay.</summary>
    public void Store(int offset, ReadOnlySpan<byte> record, byte army, byte template)
    {
        uint size = _m.Size[army][template], keep = _m.U32(_m.PoolBase + (uint)offset + 0x10);
        record[..(int)Math.Min(size, (uint)record.Length)].CopyTo(_m.Pool.AsSpan(offset));
        _m.Put(_m.PoolBase + (uint)offset + 0x10, keep);
    }

    /// <summary>The whole pool: <see cref="Owners"/> segments of <see cref="Span"/> bytes (the segment of the owner o starts at o * Span, the pool of the original [6AA]).</summary>
    public ReadOnlySpan<byte> Bytes => _m.Pool.AsSpan(0, Owners * Span);

    /// <summary>The record bytes at the offset (for the checks).</summary>
    /// <summary>98DB (98CC..996E, <see cref="OriginalSpatialRules.DetachRecord"/>): the record leaves the forward chain of its owner (the hint and the end of the chain move, the link of the previous record grows) and the owner's loss counters [19F5]/[19F9] count it.
    /// The footprint is cleared in a scratch grid (the skirmish clears its own occupancy). Returns false when the record is not reachable in the chain (nothing is changed).</summary>
    public bool Detach(int owner, int offset, byte footprintWidth, byte footprintHeight, uint templateFlags, ref OriginalRemovalCounters counters, OriginalOccupancyMap scratch)
    {
        uint basis = _m.First[owner] - _m.PoolBase, end = _m.End[owner], cursor = _m.Hint[owner];
        if (cursor < basis || cursor >= end) return false;
        try
        {
            var result = OriginalSpatialRules.DetachRecord(scratch, _m.Pool, (uint)offset, new OriginalObjectChain(basis, end, cursor), footprintWidth, footprintHeight, templateFlags, counters);
            _m.End[owner] = result.Chain.EndReference; _m.Hint[owner] = result.Chain.CursorReference; counters = result.Counters; return true;
        }
        catch (ArgumentException) { return false; }
    }
    /// <summary>The record of an object that is gone (the actor was removed, or the record of the scenario that the skirmish does not play) has no health: C439 skips it as the original skips a dead object (+19h = 0). Debt: the original frees the record (the death of the object, D1BA); the port keeps it in the chain.</summary>
    public void Bury(int offset) => _m.Pool[offset + 0x19] = 0;
    /// <summary>CD64..CD6A: the dword at the offset is cleared when it is not above zero; false when it stays.</summary>
    public bool ClearIfSpent(int offset)
    {
        if (offset + 4 > _m.Pool.Length || BitConverter.ToInt32(_m.Pool, offset) > 0) return false;
        Array.Clear(_m.Pool, offset, 4); return true;
    }
    /// <summary>The offsets of the records in the chain of the owner, in the order of the chain (the step is +10h of the record).</summary>
    public IEnumerable<int> Chain(int owner)
    {
        int at = (int)_m.Hint[owner], end = (int)_m.End[owner];   // G193
        while (at < end) { yield return at; int step = (int)BitConverter.ToUInt32(_m.Pool, at + 0x10); if (step <= 0) yield break; at += step; }
    }
    public ReadOnlySpan<byte> Record(int offset, int size) => _m.Pool.AsSpan(offset, size);
}
