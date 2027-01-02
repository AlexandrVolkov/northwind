using System;
using System.Collections.Generic;

namespace Northwind;

/// <summary>The effect pool of the skirmish (LE:1 9727 and 96CD over <see cref="OriginalEffectPool"/>): the records of 22h bytes live in <see cref="EffectMemory"/>, the script of a type is the one the effect table of its army
/// names (<see cref="OriginalEffectTypes"/>), run by <c>OriginalArmy0nEffects.Run</c>. The services of the world come from the
/// skirmish. ADAPTER: a request for a type that is not run here (the volcano of ARMY__04, some stones the skirmish makes itself) is refused and stays in <see cref="Skirmish.EffectRequests"/> only.</summary>
/// <summary>A world of the effect scripts that is told which record the pool runs (the services FS:AD, A5, A9 and 35 work on it).</summary>
public interface IEffectCursor
{
    byte[] Current { get; set; }
    /// <summary>After a script: the records that 9727 gave back in EDI and the script brought back to life (a type written over FFh) take their slot again.</summary>
    void Settle() { }
}

public sealed class SkirmishEffects
{
    /// <summary>The effect scripts of every army in the order of <c>OriginalArmy0nEffects.Run</c> (k = 0.. from the first one): ARMY__00 1267.., ARMY__01 10ED.., ARMY__02 16DD...</summary>
    private static readonly uint[][] Scripts =
    [
        [0x1267, 0x129d, 0x12ec, 0x13a3, 0x13f9, 0x143d, 0x1481, 0x14ce],
        [0x10ed, 0x114c, 0x117b, 0x11a2, 0x11ac, 0x11b6, 0x11c0, 0x11ca, 0x120e, 0x1258, 0x12e5],
        [0x16dd, 0x170c, 0x1775, 0x1795, 0x1828, 0x18b8, 0x18fc, 0x1989, 0x1a06, 0x1a65, 0x1a8c, 0x1a96, 0x1aa0, 0x1aaa, 0x1ab4, 0x1abe, 0x1ac8],
        [0x324c, 0x333a, 0x336e, 0x33e0],   // ARMY__03 types 10h..13h: the dragon's fire (324C), its fall (333A), the fragments of the fire (336E), the frame animation 33E0
    ];
    /// <summary>The scripts the pool runs: those that need no service but ObjectAt (the creator they follow): ARMY__01 k = 0..8, ARMY__02 k = 0, 1, 2, 5, 8, 16; the burning debris of a destroyed siege machine (ARMY__02 k = 3, 4: 1795, 1828, types 17h/18h; FS:AD, A5, A9 and 35); and the flags of the finished buildings with their sparks
    /// (ARMY__01 k = 9, 10: 1258, 12E5; ARMY__02 k = 6, 7: 18FC, 1989), the ruins of the collapsed buildings (ARMY__02 k = 9..15: 1A65.., types 21h..28h, the frame and the owner of the
    /// building for 1388h steps), whose services FS:AD, A5, A9, 71, 35 and the wind the skirmish gives (docs/object-scripts.md «C55»).</summary>
    private static readonly HashSet<int>[] Pure = [[], [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10], [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16], [0, 1, 2, 3]];

    /// <summary>The kinds of the army 0 scripts the pool runs: the sparks 6FE (type 4) and 735 (type 5).</summary>
    public const int SparkKind = 100, HardSparkKind = 101;
    /// <summary>The kind of the army 0 effects that the skirmish steps through its own rules (<see cref="Skirmish"/> StepStone): the catapult stone and explosion, the bolt, the fire shot and its trail, the flames, the embers and the column.
    /// They stand in the same slots and are stepped in the same slot-by-slot pass as the sparks (96CD); the drawing stays with the skirmish (<see cref="Drawn"/>).</summary>
    public const int StoneKind = 102;
    private static readonly HashSet<byte> StoneTypes = [2, 8, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x1d];
    /// <summary>The stones whose AH = 0 the pool runs for the requests of 9727 (through the skirmish's <c>stoneCreate</c>): the smoke column 0Bh (BE6F), the explosions 0Ch, 0Dh, 0Eh of a damaged building (C8E0 with DAT[4F]).</summary>
    private static readonly HashSet<byte> MadeStones = [0x0b, 0x0c, 0x0d, 0x0e, 0x13];   // 13h: the small fire CE3 (OriginalBurnRules.Ignite), which the dragon's fire 324C asks for (BL = 93h)
    /// <summary>The effects whose scripts the skirmish runs in the same pass (the rocks of the traps and the remains of the jugs).</summary>
    public Func<byte[], bool>? Own { get; init; }
    private readonly Action<byte[]>? _stoneStep;
    private readonly Action<byte[], byte>? _stoneCreate;
    /// <summary>The kind of the army 0 footprint effects (types 1, 10h and 17h: ARMY__00.WRK 54A, B62 and FD1, <see cref="OriginalObjectScripts.Fx54a"/>): they live while FS:11 (97C6) finds the cell of the record empty and of the terrain class 4.</summary>
    public const int FootKind = 103;
    private readonly Func<byte[], IObjectScriptWorld>? _footWorld;
    /// <summary>The kind of the army 0 fragment (type 9, ARMY__00.WRK 8DA, <see cref="OriginalObjectScripts.Fx8da"/>; its frames 17Ah/183h are flying planks): the explosions A6C/AB4 throw it; it flies by FS:AD/FS:A5, strikes by FS:A9 and stays on the ground for a while.</summary>
    public const int FragmentKind = 104;
    /// <summary>The kind of the disease (type 1Ah, ARMY__00.WRK 1105, <see cref="OriginalObjectScripts.Fx1105"/>): it follows its victim, spreads and has no picture (0×0 in the type table).</summary>
    public const int DiseaseKind = 105;
    /// <summary>The kind of the lightnings (types 1Eh, 1Fh, 20h: 13A3, 13F9, 143D, <see cref="OriginalArmy00Effects"/> k = 3..5); the red one lowers the health of what it strikes to 0Ah.</summary>
    public const int LightningKind = 106;

    /// <summary>The blows whose AH = 0 strikes and turns into a spark or ends: 19h (10B3, the raven and the bird), 1Ch (129D, the bewitched warrior), 21h (1481, the wolves), 22h (14CE, the bear).</summary>
    public const int BlowKind = 107;
    /// <summary>What an arrow becomes (types 7 and 0Fh: 7FE, AEB): it falls at the obstacle or sticks in the object.</summary>
    public const int SpentArrowKind = 108;
    /// <summary>The corpses (type 1 of ARMY__01 and ARMY__02: 102D, 161D) and the blood (type 3 of the army 0: 6C7).</summary>
    public const int CorpseKind = 109;
    /// <summary>The flash at the hand of a mage (ARMY__03 type 0, <see cref="OriginalMageSpell"/>): the skirmish runs its AH = 0 (<see cref="Flash"/>) and draws it.</summary>
    public const int FlashKind = 110;
    /// <summary>The effects of the deaths of ARMY__03 (types 1..6, 9..0Fh, 14h): this plus the type; the remains of a bird (ARMY__05 type 0: 313).</summary>
    public const int MageDeathKind = 200, BirdRemainsKind = 300;
    private static readonly HashSet<int> MageDeaths = [1, 2, 3, 4, 5, 6, 9, 0xa, 0xb, 0xc, 0xd, 0xe, 0xf, 0x14];
    /// <summary>What the skirmish gives to the effects of blows and deaths; without it they are refused.</summary>
    public sealed class DeathServices
    {
        /// <summary>The number of the ARMY__0n files behind an army byte (the scenarios list ARMY__05 as the army 4).</summary>
        public required Func<byte, int> File { get; init; }
        /// <summary>The world of a script for the record and its creator.</summary>
        public required Func<byte[], byte[], IObjectScriptWorld> World { get; init; }
        /// <summary>The corpse or blood record, AH and the dead unit.</summary>
        public required Action<byte[], int, byte[]> Corpse { get; init; }
    }
    private readonly DeathServices? _deaths;
    private int FileOf(int army) => _deaths == null ? army : _deaths.File((byte)army);

    private readonly OriginalEffectTypes _types;
    /// <summary>The 7-byte DAT records of the effect types (width, height, script, mode).</summary>
    public OriginalEffectTypes Types => _types;
    private readonly EffectRecords _store;
    private readonly uint _limitX, _limitY;
    private readonly IArmy01EffectWorld _world;

    /// <summary>The effects of the army scripts live in <paramref name="store"/>, the pool of the skirmish (<c>Skirmish.Stones</c>): they share its 963 slots with the effects the skirmish drives itself.</summary>
    public SkirmishEffects(OriginalEffectTypes types, uint limitX, uint limitY, IArmy01EffectWorld world, EffectRecords? store = null, Action<byte[]>? stoneStep = null, Func<byte[], IObjectScriptWorld>? footWorld = null, Action<byte[], byte>? stoneCreate = null,
        Func<byte[], uint, uint, IObjectScriptWorld>? army3World = null, DeathServices? deaths = null)
    {
        _deaths = deaths; _army3World = army3World; _footWorld = footWorld; _stoneStep = stoneStep; _stoneCreate = stoneCreate; _types = types; _world = world; _limitX = limitX; _limitY = limitY; _store = store ?? new EffectRecords();
    }

    /// <summary>True for a record that the scripts of the armies drive (not the effects of the skirmish itself).</summary>
    public bool Drives(byte[] r) => Driven(r);

    /// <summary>True for a record the pool drives whose picture the pool code draws (the sparks and the army scripts' frames); the stones are drawn by the skirmish.</summary>
    public bool Drawn(byte[] r) => r[0] != 0xff && Kind(r[1], r[0]) is >= 0 and not StoneKind and not FootKind and not FlashKind;

    private bool Driven(byte[] r) => r[0] != 0xff && Kind(r[1], r[0]) >= 0;

    /// <summary>The effects of this dispatcher alive in the pool.</summary>
    public int Live => _store.Count(Driven);

    /// <summary>The kind of script (the k of Run) of an effect of the type, or -1 when the army has no script of it among those the skirmish runs.</summary>
    public int Kind(int army, int type)
    {
        if (_deaths != null && army >= 0)
        {
            int file = FileOf(army);
            if (file == 0 && type is 0x19 or 0x1c or 0x21 or 0x22) return BlowKind;
            if (file == 0 && type is 7 or 0x0f) return SpentArrowKind;
            if (file == 0 && type == OriginalCorpseRules.Blood || file is 1 or 2 && type == OriginalCorpseRules.Corpse) return CorpseKind;
            if (file == 3 && MageDeaths.Contains(type)) return MageDeathKind + type;
            if (file == 3 && type == 0) return FlashKind;
            if (file == 5) return type == 0 ? BirdRemainsKind : -1;
        }
        if (army is < 0 or > 3 || army == 3 && _army3World == null) return -1;
        if (army == 0 && _stoneStep != null && StoneTypes.Contains((byte)type)) return StoneKind;
        if (army == 0 && _footWorld != null && type is 1 or 0x10 or 0x17) return FootKind;
        if (army == 0 && _footWorld != null && type == 9) return FragmentKind;
        if (army == 0 && _footWorld != null && type == 0x1a) return DiseaseKind;
        if (army == 0 && type is 0x1e or 0x1f or 0x20) return LightningKind;
        if (army == 0) return _types.Script(0, type) switch { 0x6fe => SparkKind, 0x735 => HardSparkKind, _ => -1 };   // ARMY__00 types 4 and 5
        uint script = _types.Script(army, type);
        int k = Array.IndexOf(Scripts[army], script);
        return k >= 0 && Pure[army].Contains(k) ? k : -1;
    }

    /// <summary>9727: a record in the lowest free slot with the type, the army, the point and the layer (+11 = 0); the points beyond the limits of the map, the types that are not run here and a full pool are refused.</summary>
    private readonly Func<byte[], uint, uint, IObjectScriptWorld>? _army3World;

    /// <summary>9727 with the three dwords of the caller's stack (EBX, ECX, EDX of the script's AH = 0). Returns the record 9727 leaves in EDI (also when its AH = 0 freed it at once: the type is then FFh and the slot is free
    /// again), or null when 9727 refuses (beyond the map, a type not run here, a full pool): the ZF of the caller.</summary>
    public byte[]? Request(byte army, byte type, byte layer, uint x, uint y, byte[] parent, uint parentRel, uint ebx, uint ecx, uint edx)
        => Place(army, type, layer, x, y, r => Run(0, r, parent, parentRel, ebx, ecx, edx), (byte)ebx);

    /// <summary>For the checks: every call of 9727, also of the types that are not run here.</summary>
    internal Action<byte, byte, uint, uint>? Asked;
    private byte[]? Place(byte army, byte type, byte layer, uint x, uint y, Action<byte[]> script, byte stackBl = 0)
    {
        Asked?.Invoke(army, type, x, y);
        if (x >= _limitX || y >= _limitY) return null;
        if ((type & 0x80) != 0) army = 0;   // 9727: bit 80h of BL clears the army
        type &= 0x7f;
        int kind = Kind(army, type);
        // The stones, arrows and fires are made by the skirmish with their own AH = 0 (the pool only steps them). For the requests of 9727 the pool runs the AH = 0 of the smoke column (type 0Bh of the army 0,
        // ARMY__00.WRK 9D5: the farm's and the laboratory's FS:99 = BE6F with BL = 8Bh) and of the explosions 0Ch, 0Dh, 0Eh (A44, A6C, AB4: the frame tail C8E0 of a damaged building, BL = DAT[4F]) through the skirmish.
        if (kind < 0 || kind == StoneKind && (!MadeStones.Contains(type) || _stoneCreate == null)) return null;
        var r = new byte[0x22]; Array.Fill(r, (byte)0xff);
        r[0] = type; r[1] = army; BitConverter.GetBytes(x).CopyTo(r, 7); BitConverter.GetBytes(y).CopyTo(r, 0xc); r[5] = layer; r[0x11] = 0;
        if (!_store.Add(r)) return null;
        if (kind == StoneKind) _stoneCreate!(r, stackBl);
        else script(r);
        if (r[0] == 0xff) _store.Remove(r);
        return r;
    }

    /// <summary>9727: an effect of the type of the army at the point (x, y), the layer, made by <paramref name="parent"/> (the record of the creator, +25 gives its colour). False when the type is not run here or the pool is full.</summary>
    public bool Create(byte army, byte type, byte layer, uint x, uint y, byte[] parent, uint parentRel)
        => Place(army, type, layer, x, y, r => Run(0, r, parent, parentRel)) != null;

    /// <summary>9727 called with a value on the stack: AH = 0 gets EBX = [EBP+8], the dword the caller pushed (<paramref name="stackBl"/> is its low byte; the frame tail C8E0 pushes the drop of the condition +1A - +19 before
    /// the explosion of a damaged building, whose A6C/AB4 throw their fragments at BL ≥ 4).</summary>
    public bool Create(byte army, byte type, byte layer, uint x, uint y, byte[] parent, uint parentRel, byte stackBl)
        => Place(army, type, layer, x, y, r => Run(0, r, parent, parentRel), stackBl) != null;

    /// <summary>9727 for an effect whose script has already run its first step (AH = 0) elsewhere, like the sparks that <c>CellHitEffect</c> and <c>StrikeEffect</c> make with the random byte they took: the pool gets the record with its frame
    /// (+3) and counters (+16, +17) and the updates go on from there. False when the type is not run here, the point is beyond the map or the pool is full.</summary>
    public bool Adopt(byte army, byte type, byte layer, uint x, uint y, byte[] record)
        => Place(army, type, layer, x, y, r => { r[3] = record[3]; r[4] = record[4]; r[0x16] = record[0x16]; r[0x17] = record[0x17]; }) != null;

    /// <summary>9727 for the discharge of a mage (BL = DAT[70] = 0): the flash takes its slot before its AH = 0 (<paramref name="create"/>) asks for the fire or the blast.</summary>
    public bool Flash(byte army, byte layer, uint x, uint y, Action<byte[]> create) => Place(army, 0, layer, x, y, create) != null;

    /// <summary>The live records of the army whose type is among <paramref name="types"/> (copies, for the drawing and the tests).</summary>
    public List<byte[]> Records(byte army, params byte[] types)
    {
        var list = new List<byte[]>();
        foreach (var r in _store) if (r[0] != 0xff && r[1] == army && Array.IndexOf(types, r[0]) >= 0 && Driven(r)) list.Add((byte[])r.Clone());
        return list;
    }

    [ImageSkip] internal Func<byte[], uint>? EnterSource; // C167: optional, transient script context.
    [ImageSkip] internal Action<uint>? LeaveSource;

    /// <summary>96CD: one update of every live effect of this dispatcher, slot by slot (a finished one frees its slot).</summary>
    public void Update()
    {
        // 96E0..9726 walks the slots themselves: an effect that a script makes in a slot further on gets its first step in the same pass, one in a slot already passed in the next.
        for (int slot = 0; slot < _store.Capacity; slot++)
        {
            if (_store[slot] is not { } r || !Driven(r) && Own?.Invoke(r) != true) continue;
            if (Own?.Invoke(r) == true) _stoneStep!(r); else Run(1, r, [], 0);
            if (r[0] == 0xff) _store.Remove(r);
        }
    }

    /// <summary>NOT the original (the moving of a building, 01.01.2027, Alexandr: «если над ними есть флаг, то он остаётся на старом месте»): the flag of a finished building and its sparks
    /// (ARMY__02 1Ch/1Dh, ARMY__01 1Dh/1Eh; the script keeps the building at +12) go with it. Returns how many.</summary>
    public int MoveMarks(uint parentRel, int dx, int dy)
    {
        int moved = 0;
        foreach (var r in _store)
        {
            if (r[0] == 0xff || BitConverter.ToUInt32(r, 0x12) != parentRel || !(r[1] == 2 && r[0] is 0x1c or 0x1d || r[1] == 1 && r[0] is 0x1d or 0x1e)) continue;
            BitConverter.GetBytes((uint)(BitConverter.ToUInt32(r, 7) + dx)).CopyTo(r, 7); BitConverter.GetBytes((uint)(BitConverter.ToUInt32(r, 0xc) + dy)).CopyTo(r, 0xc); moved++;
        }
        return moved;
    }

    /// <summary>The record in the slot of the pool (for the tests).</summary>
    public byte[] Record(int index) => (byte[])(_store[index] ?? throw new InvalidOperationException("empty slot")).Clone();

    private void Run(int ah, byte[] r, byte[] parent, uint parentRel, uint ebx = 0, uint ecx = 0, uint edx = 0)
    {
        int k = Kind(r[1], r[0]);
        uint previousSource = EnterSource?.Invoke(r) ?? 0; // C167: saved effect provenance, not statistics.
        var cursor = _world as IEffectCursor; byte[]? outer = null;
        if (cursor != null) { outer = cursor.Current; cursor.Current = r; }
        try { RunScript(ah, r, k, parent, parentRel, ebx, ecx, edx); }
        finally { try { if (cursor != null) { cursor.Settle(); if (ah == 0 && outer != null) cursor.Current = outer; } } finally { LeaveSource?.Invoke(previousSource); } }   // a script that 9727 runs inside another one gives back the record of the outer one
    }

    private void RunScript(int ah, byte[] r, int k, byte[] parent, uint parentRel, uint ebx, uint ecx, uint edx)
    {
        if (k >= BlowKind) { RunDeath(ah, r, k, parent, parentRel, ebx); return; }
        switch (r[1])
        {
            case 0 when k == StoneKind: if (ah == 1) _stoneStep!(r); break;
            case 0 when k == FootKind:
                {
                    var world = _footWorld!(r);
                    if (r[0] == 1) OriginalObjectScripts.Fx54a(world, r, ah, parent); else if (r[0] == 0x10) OriginalObjectScripts.Fx54aKind16(world, r, ah, parent); else OriginalObjectScripts.FxKind17(world, r, ah, parent);
                    break;
                }
            case 0 when k == DiseaseKind: OriginalObjectScripts.Fx1105(_footWorld!(r), r, ah, ebx, 0); break;
            case 0 when k == LightningKind: OriginalArmy00Effects.Run(_world, r, ah, r[0] - 0x1b, parent, parentRel, ebx); break;
            case 0 when k == FragmentKind: OriginalObjectScripts.Fx8da(_footWorld!(r), r, ah); break;
            case 0: OriginalObjectScripts.Spark(_world.Random, r, ah, k == HardSparkKind); break;
            case 1: OriginalArmy01Effects.Run(_world, r, ah, k, parent, parentRel); break;
            case 2: OriginalArmy02Effects.Run(_world, r, ah, k, parent, parentRel); break;
            case 3:
                switch (k)
                {
                    case 0: OriginalArmy03Effects.Run(_world, r, ah); break;
                    case 1: OriginalObjectScripts.MageFx333a(_army3World!(r, 0, 0), r, ah); break;
                    case 2: OriginalObjectScripts.MageFx336e(_army3World!(r, ecx, edx), r, ah); break;   // FS:29 = 996F aims at the point the creator pushed (ECX, EDX)
                    case 3: OriginalObjectScripts.MageFx33e0(_army3World!(r, 0, 0), r, ah, (byte)ebx, (byte)(ebx >> 8)); break;
                }
                break;
        }
    }

    private void RunDeath(int ah, byte[] r, int k, byte[] parent, uint parentRel, uint ebx)
    {
        if (k == FlashKind) { if (ah == 1) OriginalMageSpell.Step(r); return; }
        if (k == CorpseKind) { _deaths!.Corpse(r, ah, parent); return; }
        if (k == BlowKind && r[0] != 0x19) { OriginalArmy00Effects.Run(_world, r, ah, r[0] switch { 0x1c => 1, 0x21 => 6, _ => 7 }, parent, parentRel, ebx); return; }
        var w = _deaths!.World(r, parent);
        switch (k)
        {
            case BlowKind: OriginalObjectScripts.FxHit(w, r, parent); break;
            case SpentArrowKind when r[0] == 7: OriginalObjectScripts.Fx7fe(w, r, ah, (byte)ebx); break;
            case SpentArrowKind: OriginalObjectScripts.Fxaeb(w, r, ah, (byte)ebx); break;
            case BirdRemainsKind: OriginalFauna.Remains((IFaunaRemainsWorld)w, ah == 1 ? (byte)0 : w.ServiceA1().Al, (byte)ah, r, parent); break;
            case MageDeathKind + 1: OriginalObjectScripts.MageFx2f4e(w, r, ah, parent); break;
            case MageDeathKind + 2 or MageDeathKind + 3 or MageDeathKind + 4: OriginalObjectScripts.MageBlast(w, r, parent, 0x400000, k - MageDeathKind - 2); break;
            case MageDeathKind + 5: OriginalObjectScripts.MageSpray(w, r, ah, parent, 0); break;
            case MageDeathKind + 6 or MageDeathKind + 9 or MageDeathKind + 0xa or MageDeathKind + 0xb or MageDeathKind + 0xc: OriginalObjectScripts.MageSpray(w, r, ah, parent, 1); break;
            case MageDeathKind + 0xd or MageDeathKind + 0xe: OriginalObjectScripts.MageClear(w, r, parent, k - MageDeathKind - 0xd); break;
            case MageDeathKind + 0xf: OriginalObjectScripts.MageFx31e7(w, r, ah, parent); break;
            case MageDeathKind + 0x14: OriginalObjectScripts.MageFx340f(w, r, ah, (byte)ebx); break;
        }
    }

    /// <summary>The jump of an arrow's step (593) into 7FE or AEB with AH = 0: the record goes on in its slot as the type 7 or 0Fh; false when it ended at once.</summary>
    public bool SpendArrow(byte[] r, bool stuck, byte bl)
    {
        r[0] = stuck ? (byte)0x0f : (byte)7; Run(0, r, [], 0, bl); return r[0] != 0xff;
    }
}
