using System.Buffers.Binary;
using Godot;
namespace Northwind;

/// <summary>The rockfall trap of the first map (ARMY__03 2, WRK 189; docs/campaign-items.md): every fourth update (random byte &amp; 3 = 0) it looks for a living unit in
/// the 4×4 cells from two cells left of it (the ported FS:14B with the mask +22 of the trap) and lets a rock fall at a random point of the strip
/// (x ± 48, y + 50 .. 145 px, as WRK 1CF..1F5 computes it) — the trap itself runs the original script <see cref="OriginalObjectScripts.Rockfall"/>. The stone is the effect 18h of the pool (script 1012, <see cref="OriginalObjectScripts.Fx1012"/>): it flies at the scattered target, strikes what stands there (D740) and bounces three times.</summary>
public sealed partial class Skirmish
{
    private readonly List<byte[]> _rockfalls = [];
    public const byte RockType = 0x18;
    /// <summary>The rocks in the air: the records of type 18h of the effect pool <see cref="Stones"/> (they share its 963 slots).</summary>
    public List<byte[]> Rocks => Stones.Where(r => r[0] == RockType && r[1] == 0).ToList();
    private readonly Dictionary<byte[], byte[]> _rockParents = new(ReferenceEqualityComparer.Instance);
    public IReadOnlyList<byte[]> Rockfalls => _rockfalls;

    private void InitializeRockfalls(ScenarioData scenario)
    {
        if (!Rules.Pits) return;
        foreach (var obj in scenario.Slots.Where(s => IsFaunaSlot(s.SlotIndex)).SelectMany(s => s.Objects).Where(o => o.TemplateFile == "ARMY__03.DAT" && o.TemplateIndex is 2 or 36 or 4 or 5 or 7 or 27 or 29 or 34))
        {
            // the stone face (4, WRK 2B9) is a visible decoration: its record is the one of its actor (SkirmishScenery), which draws the frame +1 the script sets
            var shown = _scenery.FirstOrDefault(a => a.Source == obj); var record = shown?.Record ?? Convert.FromHexString(obj.RawRecordHex); AddTrap(record, obj, shown != null);
            _rockfallTemplates[record] = Convert.FromHexString(_templates.Armies[obj.TemplateFile].Templates[obj.TemplateIndex].RawRecordHex);
            if (obj.TemplateIndex is 4 or 5 or 7 or 27 or 29 or 34) _trapKinds[record] = obj.TemplateIndex;
            // The loader 2EA0 runs no script: the record of the scenario already holds what AH = 0 writes (the dragon: +22 = FFFFFFFFh, the frame 2E5h; a second AH = 0 would move it by 16 px). A stone wall would draw a byte 9E41 besides.
            if (Rules.OldLoad && obj.TemplateIndex != 27) RunRockfall(new RockfallWorld(this, record), record, 0);
        }
        // The exit (ARMY__00 24, WRK 3A9, map 10): the loader 2EA0 runs no script, the scenario record already holds the mask +22 = 7 that AH = 0 writes
        foreach (var obj in scenario.Slots.Where(s => IsFaunaSlot(s.SlotIndex)).SelectMany(s => s.Objects).Where(o => o.TemplateFile == "ARMY__00.DAT" && o.TemplateIndex == ExitTemplate))
        {
            var record = Convert.FromHexString(obj.RawRecordHex); AddTrap(record, obj, false);
            _rockfallTemplates[record] = Convert.FromHexString(_templates.Armies[obj.TemplateFile].Templates[obj.TemplateIndex].RawRecordHex);
            _trapKinds[record] = ExitKind;
        }
    }

    private void AddTrap(byte[] record, ObjectRecord source, bool shown)
    {
        int place = ObjectPool.OffsetOf(source); _rockfalls.Add(record); Script(record, place, ScriptKind.Rockfall, shown);
        if (!shown && place >= 0 && !Rules.OldHermitThings) _pitRecords[place] = record;   // FS:14F finds the trap by its place in the chain of the owner: the hermit opens his way through it
    }

    private readonly Dictionary<byte[], byte[]> _rockfallTemplates = new(ReferenceEqualityComparer.Instance);
    private readonly Dictionary<byte[], int> _trapKinds = new(ReferenceEqualityComparer.Instance);
    /// <summary>The exit object ARMY__00 24 (WRK 3A9, <see cref="OriginalObjectScripts.Exit"/>): its kind among the traps (the other kinds are ARMY__03 templates).</summary>
    public const int ExitTemplate = 24, ExitKind = 0x100 + ExitTemplate;
    /// <summary>[1EC6], the state of the campaign loop (docs/campaign-loop.md) as FS:1A3 = 11D2E sets it from AL: the exit's script writes 3 (the campaign won).</summary>
    public byte LoopState { get; private set; }
    public IEnumerable<byte[]> Exits => _rockfalls.Where(r => _trapKinds.GetValueOrDefault(r) == ExitKind);
    /// <summary>The script of the trap: the stone face (ARMY__03 4, WRK 2B9, <see cref="OriginalObjectScripts.Face"/>), the stone wall (5, WRK 3F8, <see cref="OriginalObjectScripts.Wall"/>), the living fir (7, WRK 624, <see cref="OriginalObjectScripts.Tree"/>),
    /// the chest with the birds (29, WRK 2A6B, <see cref="OriginalObjectScripts.Chest"/>), the talking object (34, WRK 2D08, <see cref="OriginalObjectScripts.Talking"/>)
    /// or the rockfall (2 and 36, WRK 189).</summary>
    private void RunRockfall(RockfallWorld world, byte[] record, int ah)
    {
        switch (_trapKinds.GetValueOrDefault(record))
        {
            case 4: OriginalObjectScripts.Face(world, record, ah); break;
            case 5: OriginalObjectScripts.Wall(world, record, ah); break;
            case 7: OriginalObjectScripts.Tree(world, record, ah); break;
            case 27: OriginalObjectScripts.Dragon(world, record, ah); break;
            case 29: OriginalObjectScripts.Chest(world, record, ah); break;
            case 34: OriginalObjectScripts.Talking(world, record, ah); break;
            case ExitKind: OriginalObjectScripts.Exit(world, record, ah); break;
            default: OriginalObjectScripts.Rockfall(world, record, ah); break;
        }
    }

    /// <summary>The rocks (ARMY__00 type 18h) and the remains of the jugs (ARMY__03 type 7): their scripts run here, in the pass of the pool (<see cref="StepRock"/>).</summary>
    private bool IsOwnScript(byte[] effect) => effect[0] == RockType && effect[1] == 0 || effect[0] == 7 && ArmyFileName(effect[1]) == "ARMY__03.DAT";
    private void StepRock(byte[] effect, int step)
    {
        // The creator is asked for by AH = 0 only, so an effect of a loaded image does without it.
        var world = new RockfallWorld(this, _rockParents.GetValueOrDefault(effect) ?? new byte[0x40]) { Rock = effect, Step = step };
        if (effect[0] == RockType) OriginalObjectScripts.Fx1012(world, effect, 1, 0); else OriginalObjectScripts.MageFx30a0(world, effect, 1);
        if (effect[0] == 0xff) _rockParents.Remove(effect);
    }

    /// <summary>The journals before the version 16: the rocks and the remains of the jugs step apart from the other effects, both steps before the world step; the traps run in the pass (<see cref="WalkPool"/>).</summary>
    private void TickRocks()
    {
        for (int step = 0; step < 2; step++)
            foreach (var effect in Stones.Where(r => r[0] == 7 && r[1] == 3).ToArray().Concat(Rocks))
            {
                StepRock(effect, step); if (effect[0] == 0xff) Stones.Remove(effect);
            }
    }

    /// <summary>The services of the rockfall script (ARMY__03.WRK 189, <see cref="OriginalObjectScripts.Rockfall"/>, verified against the x86): FS:109/FS:10D are the two random streams, FS:14B the ported 11DDE
    /// (<see cref="OriginalUnitActions.FS14B"/>) over the actors with the trap's mask +22, FS:19 puts the stone into <see cref="Rocks"/> (adapter for the effect chain 1012, the variant is the first draw of the script 1012)
    /// and FS:31 the sound. The rest of the services are not called by this script.</summary>
    private sealed class RockfallWorld(Skirmish battle, byte[] record) : IObjectScriptWorld
    {
        private Vector2 _point;
        public byte Random() => battle._terrainCatalog.NextRandomByte();
        public byte Random2() => battle._terrainCatalog.NextSecondaryByte();
        public (uint Count, uint Hostile, byte[]? Object) Area(uint center, uint size)
        {
            var world = new PitActionWorld(battle) { Self = record, SelfTemplate = battle._rockfallTemplates[record], SelfReference = battle.Rules.OldDragonFire ? 0 : battle.ActorOfRecord(record)?.Id ?? 0 };
            var g = new ActionRegs { Ecx = center, Edx = size, Esi = PitActionWorld.SelfPointer };
            BinaryPrimitives.WriteUInt32LittleEndian(world.Ds.AsSpan(0x1c49), PitActionWorld.SelfTemplatePointer);
            world.SetMap();
            OriginalUnitActions.FS14B(world, g, record);
            return (g.Eax, g.Ebx, null);
        }
        /// <summary>The rock being run (null for the trap's own script).</summary>
        public byte[]? Rock { get; init; }
        private uint _targetX, _targetY, _aimX, _aimY;
        private uint WidthPx => (uint)(battle.Map.Width * 32);
        private uint HeightPx => (uint)(battle.Map.Height * 32);
        private static uint U32(byte[] r, int o) => BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(o));
        private static void Put(byte[] r, int o, uint v) => BinaryPrimitives.WriteUInt32LittleEndian(r.AsSpan(o), v);

        /// <summary>FS:19 = 9727 with BL 98h (army 0, type 18h) and BH 1: the record appears at (x, the y in EDX) — the script passes the target (x, y) on the stack —, then the script 1012 AH = 0 runs (kind frame,
        /// FS:25 aim, FS:29 velocity 8). The point beyond the map refuses the effect.</summary>
        public void Effect(byte[] r, byte type, byte layer, uint x, uint y) => EffectFrom(r, type, layer, x, y, U32(record, 8));
        /// <summary>The same with EDX: the stone face (WRK 335) throws from 20h above its point, which the journals before the version 37 did not know.</summary>
        public void EffectFrom(byte[] r, byte type, byte layer, uint x, uint y, uint startY)
        {
            _point = new Vector2(x, y);
            if (battle.Rules.OldRetreat) startY = U32(record, 8);
            if (x >= WidthPx || startY >= HeightPx) return;
            var rock = new byte[0x22];
            rock[0] = (byte)(type & 0x7f); rock[1] = 0; rock[5] = layer; rock[0x11] = 0; Put(rock, 7, x); Put(rock, 0xc, startY);
            if (!battle.Stones.Add(rock)) return;   // 9727: the lowest free slot of the pool, none free refuses the effect
            battle._rockParents[rock] = record;
            var world = new RockfallWorld(battle, record) { Rock = rock, _targetX = x, _targetY = y, _point = _point };
            OriginalObjectScripts.Fx1012(world, rock, 0, 0);
        }
        /// <summary>FS:25 = 9A1B: the aim of the rock scatters by the distance from the trap (accuracy BL) around the target the script passed.</summary>
        public void Service25(uint parent, byte bl)
        {
            (_aimX, _aimY) = OriginalArrowRules.Scatter(record, _targetX, _targetY, bl, WidthPx, HeightPx, battle._terrainCatalog.NextRandomByte, battle._terrainCatalog.NextSecondaryByte);
        }
        /// <summary>FS:29 = 996F: distance, velocity and arc towards the scattered aim.</summary>
        public void Service29(byte bl) => OriginalArrowRules.Velocity(Rock!, _aimX, _aimY, bl);
        /// <summary>The point FS:29 aims at when no FS:25 scattered it: the one the creator pushed for 9727 (the fragments 336E of the dragon's fire).</summary>
        public RockfallWorld Aim(uint x, uint y) { _aimX = x; _aimY = y; return this; }
        /// <summary>FS:A5 = D6E6: one flight step; true when the rock has landed.</summary>
        public bool ServiceA5() => !OriginalCatapultRules.Fly(Rock!, WidthPx, HeightPx);
        /// <summary>FS:A9 = D740 with the strength AL and the kind AH: the blow on the object 982B finds at the rock; AL is the terrain class under it.</summary>
        public byte ServiceA9(ushort ax) => BlowA9(ax).TerrainClass;
        /// <summary>D779: the fire of the dragon ends on whom it strikes (docs/last-map.md); the journals before the version 36 looked at the ground there.</summary>
        public bool StruckA9(ushort ax) => BlowA9(ax) is var found && (battle.Rules.OldDragonFire ? found.TerrainClass != 0 : found.Reference != 0);
        private StruckObject BlowA9(ushort ax)
        {
            var rock = Rock!; uint x = U32(rock, 7), y = U32(rock, 0xc);
            int plane = battle.Occupancy.Width * battle.Occupancy.Height;
            var found = OriginalCombatRules.FindStruck(x, y, rock[5], (byte)battle.Map.Width, battle.Map.Cells, battle._properties,
                (p, cell) => p * plane + cell < battle.Occupancy.Cells.Length ? battle.Occupancy.Cells[p * plane + cell] : 0, r => battle.FindStanding(r) is { } a ? (a.Record, a.Parameters) : null);
            if (battle.FindStanding(found.Reference) is { } victim && !victim.Scenery && !IsBird(victim))
            {
                OriginalCatapultRules.Blow(victim.Record, victim.Parameters, (byte)ax, (byte)(ax >> 8), battle.ExtendedReceiver); // C167
                if (!victim.Alive) battle.Kill(victim);
            }
            return found;
        }
        /// <summary>FS:AD = D77A: a random point around the rock (AL · 16 px, the two random streams), flight towards it with the speed BL.</summary>
        public void ServiceAD(byte al, byte bl)
        {
            var rock = Rock!; byte limit = (byte)(al << 4);
            uint dx = (uint)(((ushort)(Random() * limit) >> 8) * 2);
            ushort second = (ushort)(Random2() * limit); uint dy = (uint)((second >> 8) * 2);
            if ((second >> 8 & 1) == 0) dx = unchecked(0u - dx);
            if ((second >> 8 & 2) == 0) dy = unchecked(0u - dy);
            OriginalArrowRules.Velocity(rock, unchecked(dx + U32(rock, 7)), unchecked(dy + U32(rock, 0xc)), bl);
        }
        /// <summary>FS:31 = A416: the sound EAX of the object ESI (0 plays nothing) in the bank of its army at its cell (+4/+8 &gt;&gt; 5). The script of a trap runs with ESI = the trap; the scripts of the rocks keep
        /// the point of their stone.</summary>
        public void Sound(uint id)
        {
            if (id == 0) return;
            var at = Rock == null ? new Vector2((U32(record, 4) >> 5) * 32 + 16, (U32(record, 8) >> 5) * 32 + 16) : _point;
            battle.Raise("ARMY__03.FX", (int)id, at);
        }
        /// <summary>The counter [19E9] (fs:[10]): 9BF9 raises it in every world step (11087 runs 96CD and 9BF9 together, docs/continuation.md 5.12), and an object update is two world steps, so the step
        /// of the pool <see cref="Step"/> (0 or 1) sees twice the update counter plus the step.</summary>
        /// <summary>FS:10: the object scripts (the trap itself, Rock = null) read fs:[10] = [19EA], raised in 42BB before each object update (= _globalTick); the scripts of the pool's effects (the rocks, the remains) read the same byte (<see cref="ScriptTick"/>).</summary>
        public byte Tick => Rock == null ? battle._globalTick : battle.ScriptTick(Step);
        public int Step { get; init; }
        private static T No<T>() => throw new NotSupportedException("a service the rockfall script does not call");
        /// <summary>ESI − FS:8: the reference of the object = the id of its actor (the decorations of SkirmishScenery share the record).</summary>
        public uint Reference(byte[] r) => battle._scenery.First(a => ReferenceEquals(a.Record, r)).Id;
        /// <summary>FS:157 = D2D1 (<see cref="OriginalUnitActions.FD2D1"/>, as the pits): the cells of the object's footprint (DAT[3] × DAT[4], [273F]/[2740]) in its plane +0D that hold EBX get EAX;
        /// another object there is counted and, with CL ≠ 0, crushed (health 0, the kind CH in +17).</summary>
        public uint Claim(uint eax, uint ebx, ushort cx)
        {
            var world = new PitActionWorld(battle); world.SetMap();
            var template = battle._rockfallTemplates[record];
            world.Ds[0x273f] = template[3]; world.Ds[0x2740] = template[4];
            var g = new ActionRegs { Eax = eax, Ebx = ebx, Cl = (byte)cx, Ch = (byte)(cx >> 8) };
            OriginalUnitActions.FD2D1(world, g, record);
            foreach (var a in world.Touched.ToArray()) if (!a.Alive) battle.Kill(a);
            return g.Eax;
        }
        public byte Distance(uint x, uint y) => No<byte>();
        /// <summary>FS:69 = BD0F (<see cref="OriginalCatapultRules.Hit"/>): the strike of the living fir — attack AL, kind AH, planes BL, the cell CL/CH, the size DL/DH.</summary>
        public void Spawn(ushort eax, byte bl, ushort cx, uint edx)
        {
            int plane = battle.Occupancy.Width * battle.Occupancy.Height; var struck = new List<SkirmishActor>();
            OriginalCatapultRules.Hit((byte)eax, (byte)(eax >> 8), bl, (byte)cx, (byte)(cx >> 8), (byte)edx, (byte)(edx >> 8), (byte)battle.Map.Width, (byte)battle.Map.Height,
                (p, cell) => p * plane + cell < battle.Occupancy.Cells.Length ? battle.Occupancy.Cells[p * plane + cell] : 0,
                r => battle.StruckRecord(r, struck), battle.ExtendedReceiver); // C167
            foreach (var victim in struck) if (!victim.Alive) battle.Kill(victim);
        }
        /// <summary>FS:1D = 81D9: the fog opens (<see cref="RevealRecord"/>) and the cells of the footprint in the plane +0D get the reference. The port has them there from the start in the object's own plane; the stone wall writes them in the next one as well (ARMY__03.WRK 429..442), where
        /// the units walk, on its first turn. The journals before the version 30 let the units through the wall until it sank and rose.</summary>
        public void Redraw()
        {
            if (Rock != null) return; battle.RevealRecord(record); if (battle.Rules.OldAiMaps || _trap != 5) return; var template = battle._rockfallTemplates[record];
            battle.Occupancy.WriteFootprint(template[3], template[4], record[0x0d], U32(record, 4), U32(record, 8), Reference(record));
        }
        private readonly int _trap = battle._trapKinds.GetValueOrDefault(record);
        /// <summary>FS:15 = 98CC: the object leaves (the chest with the birds after its health ran out): its actor of the decorations goes, as a broken jug's (SkirmishContainers).</summary>
        public void Remove(byte[] r)
        {
            battle._rockfalls.Remove(r); battle.EndScript(r);
            if (battle._scenery.FirstOrDefault(a => ReferenceEquals(a.Record, r)) is not { } actor) return;
            battle.Occupancy.ClearReference(actor.Id); battle.RemoveActor(actor); battle._scenery.Remove(actor);
        }
        public void Vitals() => No<int>(); public void Actions() => No<int>();
        /// <summary>EDI of AH = 1 is the template of the object (6877 = FS:6D leaves it there): DAT[3] and the base frame DAT[48].</summary>
        public byte TemplateByte3 => battle._rockfallTemplates[record][3];
        public ushort TemplateBase => BinaryPrimitives.ReadUInt16LittleEndian(battle._rockfallTemplates[record].AsSpan(0x48));
        /// <summary>FS:19 = 9727 with the registers only (the dragon's fire 10h and fall 11h): the pool runs the effect's script with the object as its creator.</summary>
        public void EffectAt(byte army, byte type, byte layer, uint x, uint y) => battle.Fx.Create(army, type, layer, x, y, record, 0);
        /// <summary>FS:14F = 11BE0 over the chain of the owner (the records the skirmish ticks: the actors', the pits').</summary>
        public byte[]? FindObject(byte owner, byte army, byte template, byte skip) => battle.FindChainObject(owner, army, template, skip);
        /// <summary>[participant of the owner + 12h] = 0 (FS:6D): the war mask, kept in <see cref="DiplomacyState.Hostile"/> (SyncParticipants writes it into the record), which the multi-pits' wrapper 2B74 reads.</summary>
        public void ClearQuestField(byte[] r)
        {
            if (r[3] < battle.Diplomacy.Count) battle.Diplomacy.Hostile[r[3]] = 0;
            if (r[3] < battle._participants.Length) BinaryPrimitives.WriteUInt32LittleEndian(battle._participants[r[3]].AsSpan(0x12), 0);
        }
        /// <summary>FS:A1 = 982B at the point of the effect: the object under it and the terrain class (AL).</summary>
        public (bool Zf, byte Al, byte[] Object, uint Reference) ServiceA1()
        {
            var rock = Rock!; int plane = battle.Occupancy.Width * battle.Occupancy.Height;
            var found = OriginalCombatRules.FindStruck(U32(rock, 7), U32(rock, 0xc), rock[5], (byte)battle.Map.Width, battle.Map.Cells, battle._properties,
                (p, cell) => p * plane + cell < battle.Occupancy.Cells.Length ? battle.Occupancy.Cells[p * plane + cell] : 0, r => battle.FindStanding(r) is { } a ? (a.Record, a.Parameters) : null);
            return (found.Reference == 0, found.TerrainClass, battle.FindStanding(found.Reference)?.Record ?? new byte[0x40], found.Reference);
        }
        /// <summary>The object behind the reference (its id); one that is gone is a dead record, as the freed block of the pool.</summary>
        public byte[]? ObjectAt(uint reference) => battle.Find(reference)?.Record ?? new byte[0x40];
        public void Died(uint reference) { if (battle.Actors.FirstOrDefault(a => a.Id == reference) is { Alive: false, Removed: false } victim) battle.Kill(victim); }   // Find passes the dead over
        public (bool Zf, uint Flags) Service119(ushort ax) => No<(bool, uint)>();
        public uint MapWidthPx => (uint)battle.Map.Width * 32; public uint MapHeightPx => (uint)battle.Map.Height * 32;
        private uint _found11;
        public uint FoundFlags => battle.Find(_found11) is { } a ? BinaryPrimitives.ReadUInt32LittleEndian(a.Parameters.AsSpan(0x40)) : 0x18;   // an object the skirmish has no actor for (a pit) is left alone
        public (byte[] Object, uint Reference) Found11 => (battle.Find(_found11)!.Record, _found11);
        public void EffectWith(byte army, byte type, byte layer, uint x, uint y, uint pushed) => battle.Fx.Request(army, type, layer, x, y, [], pushed, pushed, 0, 0);
        public (bool Found, byte[]? Object) Scan17B(uint eax, uint ebx, uint ecx, uint edx, uint esi) => No<(bool, byte[]?)>();
        public void Say143(byte message, byte participant, byte speakerOwner) => No<int>(); public void Jump131() => No<int>(); public void Voice() => No<int>();
        public void Service115() => No<int>(); public uint TemplateFlagsOf71() => No<uint>(); public void Service13E() => No<int>(); public void Service1AF() => No<int>();
        public void Reshape(ushort ax, uint edx) => No<int>(); public bool BuildingDispatch() => No<bool>();
        /// <summary>FS:35: the sound of the footstep or of the burning flame 8DA: A47E, the bank of the army of the effect (ARMY__00.FX), ids 0Fh/10h/11h/17h, 12h/13h.</summary>
        public void Sound35(uint id) { if (Rock is not { } r || r[0] is not (1 or 9 or 0x10 or 0x17 or 0xff)) No<int>(); else battle.EffectSound(r, (int)id); }
        /// <summary>FS:11 = 97C6 (<see cref="OriginalCombatRules.CellObject"/>) at the point of the footprint: ZF = no object in the cell, AL = the terrain class.</summary>
        public (bool Zf, byte Al) Service11(uint eax)
        {
            var r = Rock ?? No<byte[]>(); int plane = battle.Occupancy.Width * battle.Occupancy.Height;
            var found = OriginalCombatRules.CellObject(U32(r, 7), U32(r, 0xc), r[5], (byte)battle.Map.Width, battle.Map.Cells, battle._properties, (p, cell) => p * plane + cell < battle.Occupancy.Cells.Length ? battle.Occupancy.Cells[p * plane + cell] : 0);
            _found11 = found.Reference; return (found.Reference == 0, found.TerrainClass);
        }
        /// <summary>FS:1A3 = 11D2E: [1EC6] = AL (the exit passes 3: the main loop then writes the record 66h and leaves, docs/campaign-loop.md).</summary>
        public void LevelExit(byte mode) { battle.LoopState = mode; if (mode == 3 && battle.Outcome == "" && !battle.NoDefeat) battle.Outcome = "Победа — выход достигнут"; }
        public void Appearance(byte army) => No<int>();
        public (bool Found, uint Reference) ScanMasked(byte mode, uint mask) => No<(bool, uint)>(); public uint QuestField(byte[] r) => No<uint>();
        public uint AiStrength(byte owner) => No<uint>(); public byte ParticipantCount => No<byte>();
        /// <summary>DAT[A3] of the template of the object (EDI of AH = 1): the sound of the talking object.</summary>
        public uint TemplateSound => BinaryPrimitives.ReadUInt32LittleEndian(battle._rockfallTemplates[record].AsSpan(0xa3));
        public void OccupyRef(uint reference) => No<int>(); public void Handler(byte slot) => No<int>();
        /// <summary>FS:1BF = 11D34 (<see cref="OriginalUnitActions.F11D34"/>): the nearest object round the object in the square EDX (the template's planes +74, the health above the template's +46, the bit of the owner in +20); ZF = none.</summary>
        public bool Service1BF(uint edx)
        {
            var world = new PitActionWorld(battle) { Self = record, SelfTemplate = battle._rockfallTemplates[record], SelfReference = battle.Rules.OldDragonFire ? 0 : battle.ActorOfRecord(record)?.Id ?? 0 }; world.SetMap();
            var g = new ActionRegs { Edx = edx, Esi = PitActionWorld.SelfPointer };
            OriginalUnitActions.F11D34(world, g, record);
            return g.Zf;
        }
        /// <summary>FS:187 = 10AD2 (<see cref="OriginalCreationPlacement.Search"/>): a free place for the template AL of the army AH in the plane BL in growing squares round the point, each checked by AC63.</summary>
        public (bool Found, uint X, uint Y) FreeSpot(byte al, byte ah, byte bl, uint x, uint y)
        {
            var template = Convert.FromHexString(battle._templates.Armies[battle.ArmyFileName(ah)].Templates[al].RawRecordHex);
            byte plane = (byte)Math.Min(bl & 3, 2);
            return OriginalCreationPlacement.Search(Random, Random2, (uint)battle.Map.Width * 32, (uint)battle.Map.Height * 32, template, x, y,
                (px, py) => OriginalCreationPlacement.Probe((byte)battle.Map.Width, (byte)battle.Map.Height, battle.Map.Cells, battle._properties, battle.Occupancy.Cells, plane, template, px, py,
                    reference => { var o = battle.ResolveMovementObject(reference); return (o.Record, o.Template); }).Status);
        }
        public (bool Found, byte Al, byte Ah, byte Bl) Beside(byte al, byte ah) => No<(bool, byte, byte, byte)>();
        /// <summary>FS:45 = A758 for the ravens of the chest (<see cref="SpawnFlyer"/>): the first-fit block of the chain of the owner and the actor of the bird.</summary>
        public (bool Created, byte[]? Object) Create(byte army, byte owner, byte template, byte layer, uint x, uint y)
        {
            var raven = battle.SpawnFlyer(army, owner, template, layer, x, y);
            return (raven != null, raven?.Record);
        }
        public void Occupy(byte[] r) { }   // FS:19B = 43E5: AddBird writes the footprint
        public IEnumerable<byte> OwnTemplates(byte[] r) => No<IEnumerable<byte>>();
    }
}
