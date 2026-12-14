using System.Buffers.Binary;

namespace Northwind;

/// <summary>What the production step A879 needs from the world: the records of the original that it reads and the services it calls.</summary>
public interface IProductionWorld
{
    /// <summary>6877: the participant record of the owner (97Ah + F5h · owner): the stores +18, +1C, +20, +24.</summary>
    byte[] Participant(byte owner);
    /// <summary>68A0 / 6885: the DAT template <paramref name="index"/> of the army (the table [6CAh + 56h · army + 4] + ABh · index).</summary>
    byte[] Template(byte army, byte index);
    /// <summary>The statistics block of the owner ([6BA] + 1A35h · owner; 1EAD8 gives it in EDX): +1A16.. the counts per kind, +1A26 the shift of the production interval.</summary>
    byte[] Stats(byte owner);
    /// <summary>AC63: the place of a new unit (template, army, layer &amp; 3, the point): 0 = free (ZF), 1 = taken for good (no CF), 2 = taken by the object <paramref name="obstacle"/> that is asked to step away (CF).</summary>
    int PlaceCheck(byte template, byte army, byte layer, uint x, uint y, out byte[]? obstacle);
    /// <summary>A758: a new object (army, owner, template, the layer byte BH, the point; the stack argument <c>script</c> becomes EBX of the template script AH = 0); null when the pool refuses it (ZF = 0).</summary>
    byte[]? Create(byte army, byte owner, byte template, byte layer, uint x, uint y, ushort script);   // A758; script: the stack argument A758 hands to the template script AH = 0 as EBX (BL = DAT[70] of the producer, BH = DAT[77] of the unit)
    /// <summary>43E5 with the new object: it joins the lists of the world.</summary>
    void Register(byte[] created);
    /// <summary>A6AE: the event AL of the group AH (8 and 9 of the group 2 when the count of the kinds 8 and 9 is 10).</summary>
    void Event(byte al, byte ah);
}

/// <summary>LE:1 A879..AA64 (FS:49): one step of the production of a building in its state 4. The table of the building (the WRK line after the call: 7 bytes of header, then
/// the entries template, frame u16, interval) gives the interval of the first queued template +22. Verified against the original by tools/verify_production_step.py (tests/fixtures/production-step.json).</summary>
public static class OriginalProductionStep
{
    /// <summary>A879. <paramref name="table"/> holds the WRK bytes from the base (EDX + the return address) on; <paramref name="bl"/> is BL of the dispatcher C88C (+14 &amp; 40h: the action is cancelled).
    /// Returns ZF: true when the production is over (the queue is empty or the order was cancelled; the dispatcher then takes the next action).</summary>
    public static bool Step(IProductionWorld w, byte[] r, ReadOnlySpan<byte> table, byte bl)
    {
        int entry = 3; do entry += 4; while (table[entry] != r[0x22]);
        byte[] unit;
        if (r[0x15] == 0)
        {
            if ((bl & 0x40) != 0) return Finish(r);
            var part = w.Participant(r[3]); unit = w.Template(r[0], r[0x22]);
            if ((U32(unit, 0x40) & 8) != 0) return Shift(r);
            if (U32(unit, 0x7c) > U32(part, 0x18) || U32(unit, 0x80) > U32(part, 0x1c) || U32(unit, 0x84) > U32(part, 0x20) || U32(unit, 0x88) > U32(part, 0x24)) return Wait(r);
            Sub(part, 0x24, U32(unit, 0x88)); Sub(part, 0x20, U32(unit, 0x84)); Sub(part, 0x18, U32(unit, 0x7c)); Sub(part, 0x1c, U32(unit, 0x80));
            r[0x15]++; r[0x28] = 0; r[0x27] = 0; r[0x0f] = 1; return false;
        }
        if ((bl & 0x40) != 0) return Refund(w, r);
        byte interval = table[entry + 3]; int shift = w.Stats(r[3])[0x1a26] & 31; interval = (byte)(interval >> shift);
        r[0x28]++; if (r[0x28] < interval) return Wait(r);
        r[0x28] = 0; unit = w.Template(r[0], r[0x22]);
        if (r[0x27] < unit[0x45]) { r[0x27]++; return Wait(r); }
        byte size = Math.Max(unit[3], unit[4]); var producer = w.Template(r[0], r[0x0e]);
        int exit = (size >> 1) == 0 ? 0x53 : 0x55;
        uint x = (uint)(sbyte)producer[exit] + U32(r, 4), y = (uint)(sbyte)producer[exit + 1] + U32(r, 8);
        byte layer = unit[0x77];
        int place = w.PlaceCheck(r[0x22], r[0], (byte)(layer & 3), x, y, out var obstacle);
        if (place != 0) { if (place == 2 && obstacle != null) Or16(obstacle, 0x17, 0x20); return Wait(r); }
        var created = w.Create(r[0], r[3], r[0x22], layer, x, y, (ushort)(producer[0x70] | layer << 8));
        if (created == null) return Wait(r);
        w.Register(created);
        Or16(created, 0x17, 0x20);
        int kind = w.Template(created[0], created[0x0e])[0x41] & 0xf;
        var stats = w.Stats(r[3]); stats[0x1a16 + kind]++;
        if (stats[0x1a1e] == 0xa) w.Event(8, 2);
        if (stats[0x1a1f] == 0xa) w.Event(9, 2);
        return Shift(r);
    }

    /// <summary>AA36: the queue moves on (+22 = +23..+26, +26 = FFh), the phase +15 is cleared; an empty queue ends the action.</summary>
    private static bool Shift(byte[] r)
    {
        BinaryPrimitives.WriteUInt32LittleEndian(r.AsSpan(0x22), BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(0x23)));
        r[0x26] = 0xff; r[0x15] = 0;
        return r[0x22] == 0xff ? Finish(r) : Wait(r);
    }

    /// <summary>AA48: the end: WorkFlags 24h, the state 0 (the queued next action stays in +14 bits 3..5), +27 = 0.</summary>
    private static bool Finish(byte[] r) { r[0x0f] = 0x24; r[0x14] &= 0xf8; r[0x27] = 0; return true; }

    /// <summary>AA5D: the step goes on next time (WorkFlags 1, ZF = 0).</summary>
    private static bool Wait(byte[] r) { r[0x0f] = 1; return false; }

    /// <summary>AA65: the cancelled paid order gives back the share +27 / DAT[45] of the first three costs (byte MUL/DIV: the high word of the cost stays, its second byte is lost) and the whole fourth.</summary>
    private static bool Refund(IProductionWorld w, byte[] r)
    {
        var part = w.Participant(r[3]); var unit = w.Template(r[0], r[0x22]);
        byte progress = r[0x27], limit = unit[0x45];
        for (int k = 0; k < 3; k++)
        {
            uint cost = U32(unit, 0x7c + 4 * k);
            uint ax = (uint)(byte)cost * progress; uint al = ax / limit;   // MUL BL, DIV BH (AL = quotient), XOR AH, AH
            Add(part, 0x18 + 4 * k, (cost & 0xffff0000) | (al & 0xff));
        }
        Add(part, 0x24, U32(unit, 0x88));
        return Finish(r);
    }

    private static uint U32(byte[] b, int o) => BinaryPrimitives.ReadUInt32LittleEndian(b.AsSpan(o));
    private static void Sub(byte[] b, int o, uint v) => BinaryPrimitives.WriteUInt32LittleEndian(b.AsSpan(o), U32(b, o) - v);
    private static void Add(byte[] b, int o, uint v) => BinaryPrimitives.WriteUInt32LittleEndian(b.AsSpan(o), U32(b, o) + v);
    private static void Or16(byte[] b, int o, ushort v) => BinaryPrimitives.WriteUInt16LittleEndian(b.AsSpan(o), (ushort)(BinaryPrimitives.ReadUInt16LittleEndian(b.AsSpan(o)) | v));
}
