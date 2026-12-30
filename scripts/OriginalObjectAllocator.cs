using System;
using System.Collections.Generic;

namespace Northwind;

/// <summary>The memory the object allocator works on: the pool of the objects (at the address <see cref="PoolBase"/>), the participants (+5 the first object, +9 the end of the chain, +0Eh the search hint, the last two
/// as offsets into the pool), the template tables of the armies and the globals of the allocator (the script address [19C3], the health [1F44], the frame [1F2F]).</summary>
public sealed class AllocMemory
{
    /// <summary>NOT the original (G193, docs/remake.md): size of each extension block appended to <see cref="Pool"/> when an owner's 64 KiB segment fills up (256 KiB ≈ 5349 ARMY__01 units; grows dynamically as needed).</summary>
    public const uint ExtraBlockSpan = 0x40000;
    private const uint ExtraBlockGap = 0x10;
    public byte[] Pool = new byte[0x20000];
    public uint PoolBase = 0x400000;
    public uint[] First = new uint[2], End = new uint[2], Hint = new uint[2];
    public byte[][] Size = new byte[3][], Hp = new byte[3][];
    public uint[][] Script = new uint[3][], Flags = new uint[3][];
    public ushort[][] Frame = new ushort[3][];
    public uint[] WrkBase = new uint[3];
    public uint ScriptAddress; public byte HpGlobal; public ushort FrameGlobal;
    /// <summary>NOT the original (G193): when true, <see cref="OriginalObjectAllocator.FindBlock"/> appends extension blocks beyond the initial 64 KiB per-owner segments. False in the port and pre-G193 images.</summary>
    [ImageDefault] public bool Grow;
    /// <summary>NOT the original (G193): relative [start, end) ranges of extra blocks owned by each participant past its initial 64 KiB block.</summary>
    [ImageDefault] public List<uint>[]? ExtraStarts;
    [ImageDefault] public List<uint>[]? ExtraEnds;
    /// <summary>NOT the original (G193): next free relative offset in <see cref="Pool"/> for a new extension block (0 = uninitialized).</summary>
    [ImageDefault] public uint NextExtra;
    public uint U32(uint abs) => BitConverter.ToUInt32(Pool, (int)(abs - PoolBase));
    public void Put(uint abs, uint v) => BitConverter.GetBytes(v).CopyTo(Pool, (int)(abs - PoolBase));
    internal uint AddExtraBlock(byte owner, uint minSize)
    {
        ExtraStarts ??= new List<uint>[First.Length];
        ExtraEnds ??= new List<uint>[First.Length];
        ExtraStarts[owner] ??= [];
        ExtraEnds[owner] ??= [];
        if (NextExtra == 0) NextExtra = (uint)First.Length * SkirmishObjectPool.Span + 0x100u;
        uint span = Math.Max(ExtraBlockSpan, minSize);
        uint start = NextExtra, end = start + span;
        NextExtra = end + ExtraBlockGap;
        int need = checked((int)(NextExtra + 0x100u));
        if (Pool.Length < need) Array.Resize(ref Pool, need);
        ExtraStarts[owner].Add(start);
        ExtraEnds[owner].Add(end);
        return start;
    }
}

/// <summary>FS:45 = LE:1 A758..A870: allocates an object record for the owner. The chain of the objects of the owner (from the first object to the end) is searched first-fit from the hint: free space is the
/// gap before the hint, then the slack of every object behind its template size; behind the last object the chain grows (up to 10000h bytes from the first). The record is cleared, filled (army, owner, template,
/// position, layer, state 80h, health, frame, +20 = FFh) and the initialization script of the template runs with AH = 0 and the three stack arguments. Verified against the original x86 by
/// tools/verify_object_alloc.py.</summary>
public static class OriginalObjectAllocator
{
    /// <summary>The fields A758 writes into the cleared record of the new object: army +0, frame +1 (word), owner +3, position +4/+8, layer +0D, template +0E, state +14 = 80h (redraw), condition +19 and +1A, +20 = FFh (visible to every owner, A855).</summary>
    public static void Fill(Span<byte> record, byte army, byte owner, byte template, byte layer, uint x, uint y, byte condition, ushort frame)
    {
        record[0] = army; record[3] = owner; record[0xe] = template; System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(record[4..], x); System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(record[8..], y);
        record[0xd] = layer; record[0x14] = 0x80; record[0x19] = condition; record[0x1a] = condition; System.Buffers.Binary.BinaryPrimitives.WriteUInt16LittleEndian(record[1..], frame); record[0x20] = 0xff;
    }

    public static (bool Ok, uint Record) Allocate(AllocMemory m, byte army, byte owner, byte tmpl, byte layer, uint x, uint y, uint eaxHigh, uint[] args, Action<uint, uint, uint, uint, uint> script)
    {
        uint size = m.Size[army][tmpl];
        m.ScriptAddress = m.WrkBase[army] + m.Script[army][tmpl];
        m.HpGlobal = m.Hp[army][tmpl]; m.FrameGlobal = m.Frame[army][tmpl];
        var (found, edi) = FindBlock(m, owner, size);
        if (!found) return (false, edi - m.PoolBase);
        uint keep = m.U32(edi + 0x10);
        Array.Clear(m.Pool, (int)(edi - m.PoolBase), (int)size);
        m.Put(edi + 0x10, keep);
        int o = (int)(edi - m.PoolBase);
        Fill(m.Pool.AsSpan(o), army, owner, tmpl, layer, x, y, m.HpGlobal, m.FrameGlobal);
        script((eaxHigh & 0xffff0000) | (uint)(m.FrameGlobal & 0xff), args[0], args[1], args[2], edi - m.PoolBase);
        return (true, edi - m.PoolBase);
    }

    /// <summary>The first-fit search shared by A758 and D1BA: the block of at least <paramref name="size"/> bytes in the chain of the owner. Returns the address of the block (on failure the address behind the chain).</summary>
    public static (bool Ok, uint Block) FindBlock(AllocMemory m, byte owner, uint size)
    {
        if (m.Grow || m.ExtraStarts != null && owner < m.ExtraStarts.Length && m.ExtraStarts[owner] is { Count: > 0 })
            return FindBlockExtended(m, owner, size);   // G193
        uint first = m.First[owner], esi = m.PoolBase + m.Hint[owner], ebp = m.PoolBase + m.End[owner], edi = first;
        uint free = esi - first;
        if (free >= size)
        {
            m.Put(edi + 0x10, free); m.Hint[owner] = edi - m.PoolBase;
            return (true, edi);
        }
        while (esi != ebp)
        {
            byte a = m.Pool[esi - m.PoolBase], t = m.Pool[esi - m.PoolBase + 0xe];
            uint tsize = m.Size[a][t], slack = m.U32(esi + 0x10) - tsize;
            edi = tsize + esi;
            if (slack >= size) { m.Put(edi + 0x10, slack); m.Put(esi + 0x10, m.U32(esi + 0x10) - slack); return (true, edi); }
            esi += m.U32(esi + 0x10);
        }
        edi = esi; uint end = esi + size;
        if (end - first >= 0x10000) return (false, edi);
        m.Put(edi + 0x10, size); m.End[owner] = end - m.PoolBase;
        return (true, edi);
    }

    /// <summary>NOT the original (G193): multi-segment first-fit allocator for an owner whose chain may span its initial 64 KiB block plus extra blocks appended past the original 9 segments.
    /// Forward +10h links bridge monotonically across block boundaries so unmodified chain walkers (FC439, F11BE0, B319, 98DB) traverse every record without knowing about block edges.</summary>
    private static (bool Ok, uint Block) FindBlockExtended(AllocMemory m, byte owner, uint size)
    {
        uint firstRel = m.First[owner] - m.PoolBase, firstEnd = firstRel + 0xffffu;
        var extraStarts = m.ExtraStarts != null && owner < m.ExtraStarts.Length ? m.ExtraStarts[owner] : null;
        var extraEnds = m.ExtraEnds != null && owner < m.ExtraEnds.Length ? m.ExtraEnds[owner] : null;
        int segCount = 1 + (extraStarts?.Count ?? 0);
        (uint Start, uint End) Seg(int idx) => idx == 0 ? (firstRel, firstEnd) : (extraStarts![idx - 1], extraEnds![idx - 1]);
        int FindSeg(uint rel)
        {
            for (int i = 0; i < segCount; i++) { var (s, e) = Seg(i); if (rel >= s && rel <= e) return i; }
            return -1;
        }

        uint hintRel = m.Hint[owner], endRel = m.End[owner];
        // 1. Free space before Hint in Segment 0 (or whole Segment 0 if Hint moved into an extension block).
        if (hintRel > firstRel && hintRel < endRel)
        {
            uint headLimit = hintRel < firstEnd ? hintRel : firstEnd;
            if (headLimit - firstRel >= size)
            {
                m.Put(m.PoolBase + firstRel + 0x10, hintRel - firstRel);
                m.Hint[owner] = firstRel;
                return (true, m.PoolBase + firstRel);
            }
        }
        // 2. Walk live chain [hintRel .. endRel), checking slack clamped to each record's own segment plus any empty space in bridged segments.
        uint cur = hintRel, prev = 0;
        int curSeg = cur < endRel ? FindSeg(cur) : 0;
        while (cur != endRel)
        {
            while (curSeg + 1 < segCount && cur >= Seg(curSeg).End) curSeg++;
            byte a = m.Pool[cur], t = m.Pool[cur + 0xe];
            uint tsize = m.Size[a][t], link = m.U32(m.PoolBase + cur + 0x10), next = cur + link;
            uint curSegEnd = Seg(curSeg).End;
            uint availEnd = next < curSegEnd ? next : curSegEnd;
            if (availEnd > cur + tsize && availEnd - (cur + tsize) >= size)
            {
                uint ediRel = cur + tsize;
                m.Put(m.PoolBase + ediRel + 0x10, next - ediRel);
                m.Put(m.PoolBase + cur + 0x10, tsize);
                return (true, m.PoolBase + ediRel);
            }
            if (next > curSegEnd)
            {
                for (int s = curSeg + 1; s < segCount; s++)
                {
                    var (sStart, sEnd) = Seg(s);
                    if (sStart >= next) break;
                    uint sAvail = next < sEnd ? next : sEnd;
                    if (sAvail > sStart && sAvail - sStart >= size)
                    {
                        uint ediRel = sStart;
                        m.Put(m.PoolBase + ediRel + 0x10, next - ediRel);
                        m.Put(m.PoolBase + cur + 0x10, ediRel - cur);
                        return (true, m.PoolBase + ediRel);
                    }
                }
            }
            prev = cur; cur = next;
        }
        // 3. Append at endRel if it fits inside its current segment; otherwise reuse a later segment or append a new extension block.
        int endSeg = FindSeg(endRel);
        if (endSeg >= 0 && endRel + size <= Seg(endSeg).End)
        {
            m.Put(m.PoolBase + endRel + 0x10, size);
            m.End[owner] = endRel + size;
            return (true, m.PoolBase + endRel);
        }
        if (!m.Grow) return (false, m.PoolBase + endRel);
        uint newRel = 0;
        for (int s = Math.Max(0, endSeg + 1); s < segCount; s++)
        {
            var (sStart, sEnd) = Seg(s);
            if (sEnd - sStart >= size) { newRel = sStart; break; }
        }
        if (newRel == 0) newRel = m.AddExtraBlock(owner, size);
        if (prev != 0) m.Put(m.PoolBase + prev + 0x10, newRel - prev);
        else m.Hint[owner] = newRel;
        m.Put(m.PoolBase + newRel + 0x10, size);
        m.End[owner] = newRel + size;
        return (true, m.PoolBase + newRel);
    }

    /// <summary>LE:1 D1BA..D2D1: hands the object <paramref name="source"/> over to the owner <paramref name="owner"/>. A copy of the record is made in the first-fit block of the chain of the new owner (the length of the block stays), the
    /// copy gets the new owner (+3) and loses the flags 80h and 200h of +17; the old record is marked dead (+17 |= 280h, &amp;= FEFFh, health 0). Returns false (AL = FFh) when the chain of the new owner is full. The template flags 148008h
    /// decide whether the notification 9A8E is made first; <paramref name="notify"/> is it, <paramref name="changed"/> is 43B0 of the new record.</summary>
    public static bool Transfer(AllocMemory m, uint source, byte owner, Action notify, Action<uint> changed)
    {
        int s = (int)(source - m.PoolBase); byte army = m.Pool[s], tmpl = m.Pool[s + 0xe];
        if ((m.Flags[army][tmpl] & 0x148008) == 0) notify();
        uint size = m.Size[army][tmpl];
        var (found, dest) = FindBlock(m, owner, size);
        if (!found) return false;
        int d = (int)(dest - m.PoolBase); uint length = m.U32(dest + 0x10);
        for (int k = 0; k < size; k++) m.Pool[d + k] = m.Pool[s + k];   // REP MOVSB: forward, byte by byte
        m.Put(dest + 0x10, length); m.Pool[d + 3] = owner;
        ushort flags = BitConverter.ToUInt16(m.Pool, s + 0x17); flags = (ushort)((flags | 0x280) & 0xfeff); BitConverter.GetBytes(flags).CopyTo(m.Pool, s + 0x17); m.Pool[s + 0x19] = 0;
        ushort copy = BitConverter.ToUInt16(m.Pool, d + 0x17); BitConverter.GetBytes((ushort)(copy & 0xfd7f)).CopyTo(m.Pool, d + 0x17);
        changed(dest - m.PoolBase);
        return true;
    }
}
