using System.Collections;
using System.Collections.Generic;

namespace Northwind;

/// <summary>The records of the effects of the skirmish that are driven outside <see cref="SkirmishEffects"/> (catapult stones, fire, smoke, ruin dust: <c>Skirmish.Stones</c>) with the order and the size of the effect pool of the
/// original (9727 takes the first free slot of 963, 96CD walks the slots upwards): a new effect goes to the lowest free slot, a freed slot is used again, an effect that finds no free slot is refused.</summary>
public sealed class EffectRecords : IEnumerable<byte[]>
{
    public const int Slots = 0x7fde / 0x22 + 1;
    private readonly byte[]?[] _slot = new byte[]?[Slots];
    private int _count;
    [ImageSkip] internal Action<byte[]>? Added; // C167: optional creation observer on the actual stored array.

    public int Count => _count;

    /// <summary>The record of the slot (null when it is free).</summary>
    public byte[]? this[int slot] => _slot[slot];

    /// <summary>9727: the lowest free slot. False when the pool is full.</summary>
    public bool Add(byte[] record)
    {
        for (int i = 0; i < Slots; i++)
            if (_slot[i] == null) { _slot[i] = record; _count++; Added?.Invoke(record); return true; }
        return false;
    }

    public bool Remove(byte[] record)
    {
        for (int i = 0; i < Slots; i++)
            if (ReferenceEquals(_slot[i], record)) { _slot[i] = null; _count--; return true; }
        return false;
    }

    public void Clear() { System.Array.Clear(_slot); _count = 0; }

    /// <summary>The slot of the record (-1 when it is not in the pool).</summary>
    public int SlotOf(byte[] record) { for (int i = 0; i < Slots; i++) if (ReferenceEquals(_slot[i], record)) return i; return -1; }

    public byte[][] ToArray() { var list = new List<byte[]>(_count); foreach (var r in _slot) if (r != null) list.Add(r); return [.. list]; }

    public IEnumerator<byte[]> GetEnumerator() { foreach (var r in ToArray()) yield return r; }
    IEnumerator IEnumerable.GetEnumerator() => GetEnumerator();
}
