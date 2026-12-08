using System.Buffers.Binary;
using Godot;
namespace Northwind;

/// <summary>The rockfall trap of the first map (ARMY__03 2, WRK 189; docs/campaign-items.md): every fourth update (random byte &amp; 3 = 0) it looks for a living unit in
/// the 4×4 cells from two cells left of it (the ported FS:14B with the mask +22 of the trap) and lets a rock fall at a random point of the strip
/// (x ± 48, y + 50 .. 145 px, as WRK 1CF..1F5 computes it) — the trap itself runs the original script <see cref="OriginalObjectScripts.Rockfall"/>. The stone is an adapter for the effect chain (type 18h, WRK ARMY__00 1012, services A5/A9/AD): the rock falls for
/// <see cref="FallTicks"/> updates, strikes the cell with the strength of a catapult hit and leaves a puff of dust (effect 16h, frames 170h..179h).</summary>
public sealed partial class Skirmish
{
    public const int FallTicks = 12, DustTicks = 30;
    private readonly List<byte[]> _rockfalls = [];
    public List<(Vector2 Point, int Left, int Variant)> Rocks { get; } = [];
    public List<(Vector2 Point, int Left)> Dust { get; } = [];
    public IReadOnlyList<byte[]> Rockfalls => _rockfalls;

    private void InitializeRockfalls(ScenarioData scenario)
    {
        if (!Rules.Pits) return;
        foreach (var obj in scenario.Slots.Where(s => s.SlotIndex is 6 or 7).SelectMany(s => s.Objects).Where(o => o.TemplateFile == "ARMY__03.DAT" && o.TemplateIndex is 2 or 36))
        {
            var record = Convert.FromHexString(obj.RawRecordHex); _rockfalls.Add(record);
            _rockfallTemplates[record] = Convert.FromHexString(_templates.Armies[obj.TemplateFile].Templates[obj.TemplateIndex].RawRecordHex);
            OriginalObjectScripts.Rockfall(new RockfallWorld(this, record), record, 0);
        }
    }

    private readonly Dictionary<byte[], byte[]> _rockfallTemplates = new(ReferenceEqualityComparer.Instance);

    private void TickRockfalls()
    {
        for (int i = Rocks.Count - 1; i >= 0; i--)
        {
            var rock = Rocks[i];
            if (rock.Left > 1) { Rocks[i] = rock with { Left = rock.Left - 1 }; continue; }
            Rocks.RemoveAt(i); RockLands(rock.Point);
        }
        for (int i = Dust.Count - 1; i >= 0; i--) { var d = Dust[i]; if (d.Left <= 1) Dust.RemoveAt(i); else Dust[i] = d with { Left = d.Left - 1 }; }
        foreach (var fall in _rockfalls) OriginalObjectScripts.Rockfall(new RockfallWorld(this, fall), fall, 1);   // the original script 189: every 4th draw of FS:10D, FS:14B over 4×4 cells, the stone through FS:19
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
            var world = new PitActionWorld(battle) { Self = record, SelfTemplate = battle._rockfallTemplates[record] };
            var g = new ActionRegs { Ecx = center, Edx = size, Esi = PitActionWorld.SelfPointer };
            BinaryPrimitives.WriteUInt32LittleEndian(world.Ds.AsSpan(0x1c49), PitActionWorld.SelfTemplatePointer);
            world.SetMap();
            OriginalUnitActions.FS14B(world, g, record);
            return (g.Eax, g.Ebx, null);
        }
        public void Effect(byte[] r, byte type, byte layer, uint x, uint y)
        {
            _point = new Vector2(x, y);
            battle.Rocks.Add((_point, FallTicks, (battle._terrainCatalog.NextRandomByte() * 5) >> 8));
        }
        public void Sound(uint id) { if (battle.Sounds.Count < 64) battle.Sounds.Add(new("ARMY__03.FX", (int)id, battle.SoundRandom(), _point)); }
        public byte Tick => (byte)battle._globalTick;
        private static T No<T>() => throw new NotSupportedException("a service the rockfall script does not call");
        public uint Reference(byte[] r) => No<uint>(); public uint Claim(uint eax, uint ebx, ushort cx) => No<uint>(); public byte Distance(uint x, uint y) => No<byte>();
        public void Spawn(ushort eax, byte bl, ushort cx, uint edx) => No<int>(); public void Redraw() => No<int>(); public void Remove(byte[] r) => No<int>();
        public void Vitals() => No<int>(); public void Actions() => No<int>();
        public byte TemplateByte3 => No<byte>(); public ushort TemplateBase => No<ushort>();
        public void EffectAt(byte army, byte type, byte layer, uint x, uint y) => No<int>();
        public byte[]? FindObject(byte owner, byte army, byte template, byte skip) => No<byte[]>();
        public void ClearQuestField(byte[] r) => No<int>();
        public (bool Zf, byte Al, byte[] Object, uint Reference) ServiceA1() => No<(bool, byte, byte[], uint)>();
        public byte ServiceA9(ushort ax) => No<byte>(); public byte[]? ObjectAt(uint reference) => No<byte[]>();
        public (bool Zf, uint Flags) Service119(ushort ax) => No<(bool, uint)>();
        public uint MapWidthPx => No<uint>(); public uint MapHeightPx => No<uint>(); public uint FoundFlags => No<uint>();
        public (bool Found, byte[]? Object) Scan17B(uint eax, uint ebx, uint ecx, uint edx, uint esi) => No<(bool, byte[]?)>();
        public void Say143(byte message, byte participant, byte speakerOwner) => No<int>(); public void Jump131() => No<int>(); public void Voice() => No<int>();
        public void Service115() => No<int>(); public uint TemplateFlagsOf71() => No<uint>(); public void Service13E() => No<int>(); public void Service1AF() => No<int>();
        public void Reshape(ushort ax, uint edx) => No<int>(); public bool BuildingDispatch() => No<bool>();
        public void Service25(uint parent, byte bl) => No<int>(); public void Service29(byte bl) => No<int>(); public void Sound35(uint id) => No<int>();
        public (bool Zf, byte Al) Service11(uint eax) => No<(bool, byte)>(); public bool ServiceA5() => No<bool>(); public void ServiceAD(byte al, byte bl) => No<int>();
        public void LevelExit(byte mode) => No<int>(); public void Appearance(byte army) => No<int>();
        public (bool Found, uint Reference) ScanMasked(byte mode, uint mask) => No<(bool, uint)>(); public uint QuestField(byte[] r) => No<uint>();
        public uint AiStrength(byte owner) => No<uint>(); public byte ParticipantCount => No<byte>(); public uint TemplateSound => No<uint>();
        public void OccupyRef(uint reference) => No<int>(); public void Handler(byte slot) => No<int>(); public bool Service1BF(uint edx) => No<bool>();
        public (bool Found, uint X, uint Y) FreeSpot(byte al, byte ah, byte bl, uint x, uint y) => No<(bool, uint, uint)>();
        public (bool Found, byte Al, byte Ah, byte Bl) Beside(byte al, byte ah) => No<(bool, byte, byte, byte)>();
        public (bool Created, byte[]? Object) Create(byte army, byte owner, byte template, byte layer, uint x, uint y) => No<(bool, byte[]?)>();
        public void Occupy(byte[] r) => No<int>(); public IEnumerable<byte> OwnTemplates(byte[] r) => No<IEnumerable<byte>>();
    }

    private void RockLands(Vector2 point)
    {
        if (point.X < 0 || point.Y < 0 || point.X >= Map.Width * 32 || point.Y >= Map.Height * 32) return;
        byte cx = (byte)((int)point.X >> 5), cy = (byte)((int)point.Y >> 5); int plane = Occupancy.Width * Occupancy.Height;
        var struck = new List<SkirmishActor>();
        OriginalCatapultRules.Hit(OriginalCatapultRules.Attack, 2, 3, cx, cy, 1, 1, (byte)Map.Width, (byte)Map.Height,
            (p, cell) => p * plane + cell < Occupancy.Cells.Length ? Occupancy.Cells[p * plane + cell] : 0,
            r => { if (Find(r) is not { } a || a.Scenery || IsBird(a)) return (new byte[0x40], new byte[171]); struck.Add(a); return (a.Record, a.Parameters); });
        foreach (var victim in struck) if (!victim.Alive) Kill(victim);
        Dust.Add((point, DustTicks));
    }
}
