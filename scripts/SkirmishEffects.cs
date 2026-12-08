using System;
using System.Collections.Generic;

namespace Northwind;

/// <summary>The effect pool of the skirmish (LE:1 9727 and 96CD over <see cref="OriginalEffectPool"/>): the records of 22h bytes live in <see cref="EffectMemory"/>, the script of a type is the one the effect table of its army
/// names (<see cref="OriginalEffectTypes"/>), run by <c>OriginalArmy0nEffects.Run</c>. ADAPTER: only the scripts that need no service of the world (the frame animations and the fragments, which keep to their own record and the creator's) are
/// run; a request for another type is refused and stays in <see cref="Skirmish.EffectRequests"/> only. The records are not drawn yet.</summary>
public sealed class SkirmishEffects
{
    /// <summary>The effect scripts of every army in the order of <c>OriginalArmy0nEffects.Run</c> (k = 0.. from the first one): ARMY__00 1267.., ARMY__01 10ED.., ARMY__02 16DD...</summary>
    private static readonly uint[][] Scripts =
    [
        [0x1267, 0x129d, 0x12ec, 0x13a3, 0x13f9, 0x143d, 0x1481, 0x14ce],
        [0x10ed, 0x114c, 0x117b, 0x11a2, 0x11ac, 0x11b6, 0x11c0, 0x11ca, 0x120e, 0x1258, 0x12e5],
        [0x16dd, 0x170c, 0x1775, 0x1795, 0x1828, 0x18b8, 0x18fc, 0x1989, 0x1a06, 0x1a65, 0x1a8c, 0x1a96, 0x1aa0, 0x1aaa, 0x1ab4, 0x1abe, 0x1ac8],
    ];
    /// <summary>The scripts that need no service but ObjectAt (the creator they follow): ARMY__01 k = 0..8, ARMY__02 k = 0, 1, 2, 5, 8, 16.</summary>
    private static readonly HashSet<int>[] Pure = [[], [0, 1, 2, 3, 4, 5, 6, 7, 8], [0, 1, 2, 5, 8, 16]];

    /// <summary>The kinds of the army 0 scripts the pool runs: the sparks 6FE (type 4) and 735 (type 5).</summary>
    public const int SparkKind = 100, HardSparkKind = 101;

    private readonly OriginalEffectTypes _types;
    private readonly EffectMemory _memory;
    private readonly IArmy01EffectWorld _world;

    public SkirmishEffects(OriginalEffectTypes types, uint limitX, uint limitY, IArmy01EffectWorld world)
    {
        _types = types; _world = world;
        _memory = new EffectMemory { LimitX = limitX, LimitY = limitY };
        Array.Fill(_memory.Pool, (byte)0xff, 0, 0x7fde + 0x22 * 2);
    }

    /// <summary>The effects alive in the pool.</summary>
    public int Live { get { int n = 0; for (int o = 0; o < 0x7fde + 0x22; o += 0x22) if (_memory.Pool[o] != 0xff) n++; return n; } }

    /// <summary>The kind of script (the k of Run) of an effect of the type, or -1 when the army has no script of it among those the skirmish runs.</summary>
    public int Kind(int army, int type)
    {
        if (army is < 0 or > 2) return -1;
        if (army == 0) return _types.Script(0, type) switch { 0x6fe => SparkKind, 0x735 => HardSparkKind, _ => -1 };   // ARMY__00 types 4 and 5
        uint script = _types.Script(army, type);
        int k = Array.IndexOf(Scripts[army], script);
        return k >= 0 && Pure[army].Contains(k) ? k : -1;
    }

    /// <summary>9727: an effect of the type of the army at the point (x, y), the layer, made by <paramref name="parent"/> (the record of the creator, +25 gives its colour). False when the type is not run here or the pool is full.</summary>
    public bool Create(byte army, byte type, byte layer, uint x, uint y, byte[] parent, uint parentRel)
    {
        if (Kind(army, type) < 0) return false;
        var g = new ActionRegs { Eax = army, Ebx = (uint)(type | layer << 8), Ecx = x, Edx = y };
        OriginalEffectPool.Create(_memory, g, [parentRel, 0, 0], (eax, ebx, ecx, edx, edi, esi) => Run(0, edi, parent, ebx));
        return g.Ah != 0xff;
    }

    /// <summary>9727 for an effect whose script has already run its first step (AH = 0) elsewhere, like the sparks that <c>CellHitEffect</c> and <c>StrikeEffect</c> make with the random byte they took: the pool gets the record with its frame
    /// (+3) and counters (+16, +17) and the updates go on from there. False when the type is not run here, the point is beyond the map or the pool is full.</summary>
    public bool Adopt(byte army, byte type, byte layer, uint x, uint y, byte[] record)
    {
        if (Kind(army, type) < 0) return false;
        var g = new ActionRegs { Eax = army, Ebx = (uint)(type | layer << 8), Ecx = x, Edx = y };
        OriginalEffectPool.Create(_memory, g, [0, 0, 0], (eax, ebx, ecx, edx, edi, esi) =>
        {
            int o = (int)(edi - _memory.Base);
            _memory.Pool[o + 3] = record[3]; _memory.Pool[o + 4] = record[4]; _memory.Pool[o + 0x16] = record[0x16]; _memory.Pool[o + 0x17] = record[0x17];
        });
        return g.Ah != 0xff;
    }

    /// <summary>The live records of the army whose type is among <paramref name="types"/> (copies, for the drawing and the tests).</summary>
    public List<byte[]> Records(byte army, params byte[] types)
    {
        var list = new List<byte[]>();
        for (int o = 0; o < 0x7fde + 0x22; o += 0x22)
            if (_memory.Pool[o] != 0xff && _memory.Pool[o + 1] == army && Array.IndexOf(types, _memory.Pool[o]) >= 0) list.Add(_memory.Pool[o..(o + 0x22)]);
        return list;
    }

    /// <summary>96CD: one update of every live effect.</summary>
    public void Update()
    {
        if (_memory.HighWater == 0) return;
        OriginalEffectPool.Update(_memory, new ActionRegs(), true, (eax, ebx, ecx, edx, edi, esi) => Run(1, esi, [], 0));
    }

    /// <summary>The record of the effect in the pool (for the tests and the drawing).</summary>
    public byte[] Record(int index) => _memory.Pool[(index * 0x22)..(index * 0x22 + 0x22)];

    private void Run(int ah, uint address, byte[] parent, uint parentRel)
    {
        int offset = (int)(address - _memory.Base);
        byte type = _memory.Pool[offset], army = _memory.Pool[offset + 1];
        int k = Kind(army, type);
        if (k < 0) { _memory.Pool[offset] = 0xff; return; }   // the type of a record that is no more run here: gone
        var r = _memory.Pool[offset..(offset + 0x22)];
        switch (army)
        {
            case 0: OriginalObjectScripts.Spark(_world.Random, r, ah, k == HardSparkKind); break;
            case 1: OriginalArmy01Effects.Run(_world, r, ah, k, parent, parentRel); break;
            case 2: OriginalArmy02Effects.Run(_world, r, ah, k, parent, parentRel); break;
        }
        r.CopyTo(_memory.Pool, offset);
    }
}
