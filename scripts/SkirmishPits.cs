using System.Buffers.Binary;
using Godot;
namespace Northwind;

/// <summary>The pit traps of the first map (ARMY__03 12 and 31, slot 6; docs/campaign-items.md): the ported automaton <see cref="OriginalPit"/> with the
/// two services it calls: the area step is the ported D2D1 (<see cref="OriginalUnitActions.FD2D1"/>) over the occupancy planes; the search is the ported FS:14B (<see cref="OriginalUnitActions.FS14B"/>) with its callees 21A00, D7B1, 68BD, C344, D157 over the actors. Off by default (<see cref="SkirmishRules.Pits"/>).</summary>
public sealed partial class Skirmish
{
    private readonly List<byte[]> _pits = [];
    public IReadOnlyList<byte[]> Pits => _pits;
    private SkirmishPitWorld? _pitWorld;
    /// <summary>The records of the traps by their offset in the pool (the scenario record of the trap).</summary>
    private readonly Dictionary<int, byte[]> _pitRecords = [];
    private readonly Dictionary<byte[], byte[]> _pitTemplates = new(ReferenceEqualityComparer.Instance);

    private void InitializePits(ScenarioData scenario)
    {
        if (!Rules.Pits) return;
        foreach (var slot in scenario.Slots.Where(s => IsFaunaSlot(s.SlotIndex) || Rules.HordeSlot >= 0 && s.SlotIndex == Rules.HordeSlot))
            foreach (var obj in slot.Objects.Where(o => o.TemplateFile == "ARMY__03.DAT" && o.TemplateIndex is 12 or 31))
            {
                var record = Convert.FromHexString(obj.RawRecordHex);
                OriginalPit.Initialize(record); record[0x15] = 0; if (Rules.OldAiMaps) record[0x14] &= 0x7f;   // the bit of a new object: its first turn opens the fog and clears it
                _pits.Add(record); if (ObjectPool.OffsetOf(obj) is >= 0 and var at) _pitRecords[at] = record;   // FS:14F finds the trap by its place in the chain of the owner
                _pitTemplates[record] = Convert.FromHexString(_templates.Armies[obj.TemplateFile].Templates[obj.TemplateIndex].RawRecordHex);
                int place = ObjectPool.OffsetOf(obj); Script(record, place, ScriptKind.Pit);
            }
        _pitWorld = new SkirmishPitWorld(this);
    }

    /// <summary>The pit on its turn. While it is open its own reference (87E: ESI - fs:[8], the place in the pool) stands on the plane of the walkers, so nobody walks over the hole; the journals before the version 16 have 0 there.</summary>
    private void StepPit(byte[] pit, int place)
    {
        if (pit[0x0e] == 31) MultiPitWrapper(pit);
        OriginalPit.Step(_pitWorld!, pit, (byte)_globalTick, Rules.OldPits || place < 0 ? 0 : (uint)place);
    }

    /// <summary>The wrapper 2B74 of the multi-pit (ARMY__03 31) at AH = 1, as the ported <see cref="OriginalArmy03Effects.Wrapper"/>: +22 (the trap's hostile mask) is the field +12h of the owner's
    /// participant record (FS:6D, the war mask) when the strength +19F1 of the owner's AI record (FS:1B7) is above 7CFh, else 0; then the pit 7F0 steps.</summary>
    private void MultiPitWrapper(byte[] pit)
    {
        byte owner = pit[3];
        uint mask = owner < Diplomacy.Count ? Diplomacy.Hostile[owner] : 0;
        if (AiStrength(owner) <= 0x7cf) mask = 0;
        BinaryPrimitives.WriteUInt32LittleEndian(pit.AsSpan(0x22), mask);
    }

    private sealed class SkirmishPitWorld(Skirmish battle) : IPitWorld
    {
        private static IEnumerable<SkirmishActor> Inside(Skirmish battle, int x0, int y0, int w, int h) =>
            battle.Actors.Where(a => a.Alive && !a.Structure && a.Cell.X >= x0 && a.Cell.X < x0 + w && a.Cell.Y >= y0 && a.Cell.Y < y0 + h);
        /// <summary>FS:14B (11DDE) of the original (<see cref="OriginalUnitActions.FS14B"/>, verified against the x86): the objects of the square around the pit, hostile by the trap's mask.</summary>
        public (uint Found, uint Other) Search(uint corner, uint size, byte[] record)
        {
            var world = new PitActionWorld(battle) { Self = record, SelfTemplate = battle._pitTemplates[record] };
            var g = new ActionRegs { Ecx = corner, Edx = size, Esi = PitActionWorld.SelfPointer };
            BinaryPrimitives.WriteUInt32LittleEndian(world.Ds.AsSpan(0x1c49), PitActionWorld.SelfTemplatePointer);
            world.SetMap();
            OriginalUnitActions.FS14B(world, g, record);
            return (g.Eax, g.Ebx);
        }
        /// <summary>D2D1 of the original (<see cref="OriginalUnitActions.FD2D1"/>, verified against the x86) over the skirmish's occupancy planes: the pit claims or frees its 2×2 square and crushes what stands in it.</summary>
        public uint Area(uint reference, uint replaced, byte crush, byte kind, byte[] record)
        {
            var world = new PitActionWorld(battle); world.SetMap();
            var g = new ActionRegs { Eax = reference, Ebx = replaced, Cl = crush, Ch = kind };
            world.Ds[0x273f] = 2; world.Ds[0x2740] = 2;
            OriginalUnitActions.FD2D1(world, g, record);
            foreach (var a in world.Touched.ToArray()) if (!a.Alive) battle.Kill(a);
            return g.Eax;
        }
        public void Service(byte[] record) { }
    }

    /// <summary>The memory the pit's area step reads: the occupancy planes ([18CE + 4k]), the references (actor ids) and the data segment windows.</summary>
    private sealed class PitActionWorld(Skirmish battle) : IUnitActionWorld
    {
        public bool Damage(byte[] target, int amount) => battle.ExtendedReceiver?.Invoke(target, amount) == true; // C167
        public List<SkirmishActor> Touched { get; } = [];
        public byte[] Ds { get; } = new byte[0x10000];
        private const uint Base = 0x1000;
        public uint PlanePointer(uint k) => Base + k * (uint)(battle.Occupancy.Width * battle.Occupancy.Height) * 4;
        public uint PlaneRead(uint address) => (int)((address - Base) / 4) is var index && index < battle.Occupancy.Cells.Length ? battle.Occupancy.Cells[index] : battle.FogWord(index - battle.Occupancy.Cells.Length);
        public void PlaneWrite(uint address, uint value) => battle.Occupancy.SetCell((int)((address - Base) / 4), value);
        public uint PoolBase => 0;
        public const uint SelfPointer = 0x7ffffff0, SelfTemplatePointer = 0x7fffff00, TemplateBase = 0x80000000;
        public byte[]? Self, SelfTemplate;
        /// <summary>The reference of the searcher on the planes: 11E17 passes it by (the woken dragon stands in his own rectangle, docs/last-map.md). 0 in the journals before the version 36.</summary>
        public uint SelfReference;
        public void SetMap()
        {
            BinaryPrimitives.WriteUInt32LittleEndian(Ds.AsSpan(0x18de), (uint)battle.Map.Width); Ds[0x18e2] = (byte)battle.Map.Height;
            BinaryPrimitives.WriteUInt32LittleEndian(Ds.AsSpan(0x1c49), SelfTemplatePointer);
        }
        public byte[] ObjectAt(uint pointer)
        {
            if (pointer == SelfPointer && Self != null) return Self;
            if (pointer == SelfTemplatePointer && SelfTemplate != null) return SelfTemplate;
            if (pointer >= TemplateBase) return new SearchWorld(battle, 0, all: true).Resolve(pointer - TemplateBase).Template;
            if (battle.Find(pointer) is { } actor) { Touched.Add(actor); return actor.Record; }
            return new SearchWorld(battle, 0, all: true).Resolve(pointer).Record;
        }
        public void Out(ushort port, byte value) { }
        public void Call(uint address, ActionRegs g)
        {
            switch (address)
            {
                case 0x21a00: OriginalUnitActions.F21A00(this, g); break;   // clip the rectangle (CL, CH, DL, DH = left, top, width, height) to the map
                case 0x219c3:   // the rectangle of the size DL, DH centred on the cell CL, CH, clipped to the map (OriginalTargetRules.Clip): CL, CH the corner, DL, DH the inclusive end; AL keeps DH >> 1
                {
                    byte half = (byte)(g.Dh >> 1);
                    var (left, top, right, bottom) = OriginalTargetRules.Clip(g.Cl, g.Ch, g.Dl, g.Dh, (byte)battle.Map.Width, (byte)battle.Map.Height);
                    g.Cl = left; g.Ch = top; g.Dl = right; g.Dh = bottom; g.Al = half; break;
                }
                case 0xd7b1:    // the list of the unique occupants of the rectangle at DS:1F45, ended by 0
                {
                    var list = OriginalTargetRules.Collect(new SearchWorld(battle, 0, all: true), g.Cl, g.Ch, g.Dl, g.Dh);
                    for (int i = 0; i < list.Count; i++) BinaryPrimitives.WriteUInt32LittleEndian(Ds.AsSpan(0x1f45 + 4 * i), SelfReference != 0 && list[i] == SelfReference ? SelfPointer : list[i]);
                    BinaryPrimitives.WriteUInt32LittleEndian(Ds.AsSpan(0x1f45 + 4 * list.Count), 0); break;
                }
                case 0x68bd:    // the template of the object EDI
                    g.Edx = g.Edi == SelfPointer ? SelfTemplatePointer : TemplateBase + g.Edi; break;
                case 0xc344: OriginalUnitActions.FC344(this, g, ObjectAt(g.Esi)); break;   // Chebyshev distance of the positions ESI and EDI
                case 0xd157: OriginalUnitActions.FD157(this, g); break;   // the terrain class under the object EDI
                default: throw new InvalidOperationException($"call {address:X}");
            }
        }
        public byte[] Template => throw new NotSupportedException();
        public byte[] Stats => throw new NotSupportedException();
        public uint G512 { get; set; } public uint G51A => 0; public uint G51E => 0; public byte G1C9F { get; set; } public byte G522 => 0; public uint G50E { get; set; }
        public byte[] PartOf(byte owner) => throw new NotSupportedException();
        public uint ArmyTable(byte army) => 0;
        public byte TableByte(uint address) => 0xff;
        public byte Fs13D { get; set; } public byte Fs10 { get; set; } public byte G525 => 0; public byte G526 => 0; public byte G1C61 { get; set; } public uint G2730 => 0;
        public byte[] Route => throw new NotSupportedException();
        public uint TileDescriptor(uint cell) => cell < battle.Map.Cells.Length ? battle._properties[(int)(battle.Map.Cells[cell] & 0xffff) * 8] : 0u;
        public uint TileProperty(uint cell, int offset) => cell < battle.Map.Cells.Length ? BinaryPrimitives.ReadUInt32LittleEndian(battle._properties.AsSpan((int)(battle.Map.Cells[cell] & 0xffff) * 8 + offset)) : 0;
        public uint Fs17F { get; set; }
        public byte[] L3 { get; } = new byte[0x4000];
        public void CallHandler(uint mode, ActionRegs g) { }
        public byte Peek(uint address) => 0;
        public void Poke(uint address, byte value) { }
        public void SetG1CCB(int index, byte value) { }
    }
}
