using System.Buffers.Binary;
using Godot;
namespace Northwind;

/// <summary>The items on the ground (docs/campaign-items.md «C54»): 12546 makes an object of ARMY__00 whose template is the class byte +0Ch of the item's table entry. The record is made by the ported A758 in the
/// shadow pool (<see cref="SkirmishObjectPool.CreateGroundItem"/>: the first-fit block of the chain of the dropping owner, the fields of A758 and the AH = 0 of the item's script with BL = B7h). Every object update
/// runs AH = 1 of its script (<see cref="OriginalObjectScripts.GroundItem"/>: the square is claimed through FS:157 = the ported D2D1, the frames turn, after the item is taken +19 runs down to FAh and FS:15 removes the
/// object). A visitor (902F, <see cref="OriginalVisit"/>) gets the item through 12406 → AH = 8 (<see cref="OriginalObjectScripts.TakeGroundItem"/>) and 1243A.</summary>
public sealed partial class Skirmish
{
    private readonly List<SkirmishActor> _groundItems = [];

    /// <summary>DA7F (LE:1 DA7F..DB47, called by 8D3E after D895): with the strength +19F1 of the owner's statistics block (1EAD8) above 7CFh and an object of the owner with DAT[40] &amp; 200000h
    /// (1ECA0), the object of the list [1F45] (the one D895 collected) of another army than the owner's ([97A + F5h · owner]) with DAT[40] bits 20h and 20000h and a non-empty +31 (loot: the ground items of ARMY__00)
    /// nearest to (x, y) by the larger of |dx|, |dy|; of equal distances the later wins. 0 when none.</summary>
    /// <summary>FS:1B7 = 1EAD8 and +19F1: the strength in the statistics block of the owner (0 for an owner without a block).</summary>
    internal uint AiStrength(byte owner) => owner < _aiBlocks.Length && _aiBlocks[owner] is { } stats ? BinaryPrimitives.ReadUInt32LittleEndian(stats.AsSpan(0x19f1)) : 0;

    internal uint NearestLoot(byte owner, uint x, uint y, List<uint>? list)
    {
        if (list == null || owner >= _aiBlocks.Length || _aiBlocks[owner] == null) return 0;
        if (AiStrength(owner) <= 0x7cf || OriginalAiResearch.FirstObject(AiChain(owner), 0x200000, 0x200000) == null) return 0;
        byte army = _participants[owner][0];
        var world = new SearchWorld(this, owner);
        uint best = uint.MaxValue, found = 0;
        foreach (uint reference in list)
        {
            var (o, t) = world.Resolve(reference);
            uint flags = BinaryPrimitives.ReadUInt32LittleEndian(t.AsSpan(0x40));
            if (o[0] == army || (flags & 0x20) == 0 || (flags & 0x20000) == 0 || o.Length <= 0x31 || o[0x31] == 0) continue;
            int dx = unchecked((int)(BinaryPrimitives.ReadUInt32LittleEndian(o.AsSpan(4)) - x)), dy = unchecked((int)(BinaryPrimitives.ReadUInt32LittleEndian(o.AsSpan(8)) - y));
            uint d = Math.Max(unchecked((uint)(dx < 0 ? -dx : dx)), unchecked((uint)(dy < 0 ? -dy : dy)));
            if (d <= best) { best = d; found = reference; }
        }
        return found;
    }

    public IReadOnlyList<SkirmishActor> GroundItems => _groundItems;
    private GroundItemWorld? _groundItemWorld;

    /// <summary>An object of ARMY__00 whose script (DAT+3B) is one of the item holders of ARMY__00.WRK 86..4F3.</summary>
    public static bool IsGroundItem(SkirmishActor actor) => actor.Source.TemplateFile == "ARMY__00.DAT" && actor.Parameters.Length >= 0x3f
        && OriginalObjectScripts.IsGroundItemScript(BinaryPrimitives.ReadUInt32LittleEndian(actor.Parameters.AsSpan(0x3b)));

    /// <summary>12546 → A758 (army 0): the item object at the point (32·cell + 16) of the owner; null when the template holds no item or the chain of the owner is full (the original's AL = FFh).</summary>
    internal SkirmishActor? SpawnGroundItem(byte owner, byte template, byte layer, uint x, uint y)
    {
        const string file = "ARMY__00.DAT";
        if (_armyFiles.IndexOf(file) != 0 || owner >= SkirmishObjectPool.Owners || !_templates.Armies.TryGetValue(file, out var army) || template >= army.Templates.Length) return null;
        var entry = army.Templates[template]; var parameters = Convert.FromHexString(entry.RawRecordHex);
        if (parameters.Length < 0x4a || !OriginalObjectScripts.IsGroundItemScript(BinaryPrimitives.ReadUInt32LittleEndian(parameters.AsSpan(0x3b)))) return null;
        int offset = ObjectPool.CreateGroundItem(owner, template, layer, x, y);
        if (offset < 0) return null;
        var record = ObjectPool.Record(offset, ObjectPool.TemplateRow(0, template).Size).ToArray();
        var actor = new SkirmishActor { Source = new ObjectRecord { RuntimeReference = _nextEconomyId++, TemplateName = entry.Name, TemplateFile = file, TemplateIndex = template, RecordBytes = record.Length,
                RawX = x, RawY = y, RawLayer = layer },
            Template = entry, Parameters = parameters, Record = record, Rules = SpecOf(file, entry, parameters), Team = 4, Scenery = true, PoolRecord = offset };
        Actors.Add(actor); _scenery.Add(actor); _groundItems.Add(actor);
        return actor;
    }

    /// <summary>12588 (FS:197): every item of the participant falls on the cell (<see cref="OriginalItemRules.DropAll"/>).</summary>
    public void DropItems(int owner, byte cellX, byte cellY) => ItemRules.DropAll(ItemWorld, owner, cellX, cellY);

    /// <summary>AH = 1 of the script of an item on the ground.</summary>
    private void StepGroundItem(SkirmishActor item)
    {
        _groundItemWorld ??= new GroundItemWorld(this); _groundItemWorld.Current = item; _groundItemWorld.Removed = false;
        OriginalObjectScripts.GroundItem(_groundItemWorld, item.Record, 1, BinaryPrimitives.ReadUInt32LittleEndian(item.Parameters.AsSpan(0x3b)));
        if (_groundItemWorld.Removed) RemoveGroundItem(item);
    }

    /// <summary>The manuscripts 1 to 3 of the scenarios (ARMY__03 24..26, scripts 2710, 2780, 278D; the maps 1, 7 and 9). They answer AH = 8 with the page only to a participant the hermit of the map has allowed (+28) or when the hermits are beaten.</summary>
    public static bool IsManuscript(SkirmishActor actor) => actor.Source.TemplateFile == "ARMY__03.DAT" && actor.Source.TemplateIndex is 24 or 25 or 26;
    /// <summary>AH = 1 of a manuscript (<see cref="OriginalObjectScripts.Manuscript"/>, 2759): the state 81h of the scenario falls to 0 at the first turn, a page that was taken (+19 = 0) leaves the map after six updates.</summary>
    private void StepManuscript(SkirmishActor page)
    {
        _groundItemWorld ??= new GroundItemWorld(this); _groundItemWorld.Current = page; _groundItemWorld.Removed = false;
        OriginalObjectScripts.Manuscript(_groundItemWorld, page.Record, 1, 0, 0);
        if (_groundItemWorld.Removed) RemoveGroundItem(page);
    }

    /// <summary>FS:15 (98CC): the object leaves the map and the chain of its owner.</summary>
    private void RemoveGroundItem(SkirmishActor item)
    {
        Occupancy.ClearReference(item.Id); DetachFromPool(item);
        RemoveActor(item); _scenery.Remove(item); _groundItems.Remove(item); _chainChanged = true;
    }

    /// <summary>The services of the item scripts (ARMY__00.WRK 86..4F3): FS:8 (the reference), FS:157 = D2D1 (the ported <see cref="OriginalUnitActions.FD2D1"/> over the occupancy planes with the footprint DAT[3]×DAT[4] of
    /// the object in [273F]/[2740]), FS:10 (the update counter [19E9] as the object pass sees it), DAT[48] and FS:15. The scripts call nothing else.</summary>
    private sealed class GroundItemWorld(Skirmish battle) : IObjectScriptWorld
    {
        public SkirmishActor Current = SkirmishActor.Nobody; public bool Removed;
        public uint Reference(byte[] r) => Current.Id;
        public uint Claim(uint eax, uint ebx, ushort cx)
        {
            var world = new PitActionWorld(battle); world.SetMap();
            world.Ds[0x273f] = Current.Parameters[3]; world.Ds[0x2740] = Current.Parameters[4];
            var g = new ActionRegs { Eax = eax, Ebx = ebx, Cl = (byte)cx, Ch = (byte)(cx >> 8) };
            OriginalUnitActions.FD2D1(world, g, Current.Record);
            foreach (var a in world.Touched.ToArray()) if (!a.Alive) battle.Kill(a);
            return g.Eax;
        }
        public byte Tick => battle.ScriptTick(0);
        public ushort TemplateBase => BinaryPrimitives.ReadUInt16LittleEndian(Current.Parameters.AsSpan(0x48));
        public void Remove(byte[] r) => Removed = true;

        private static T No<T>() => throw new NotSupportedException("a service the item scripts do not call");
        public byte Random() => No<byte>(); public byte Random2() => No<byte>();
        public (uint Count, uint Hostile, byte[]? Object) Area(uint center, uint size) => No<(uint, uint, byte[]?)>();
        public byte Distance(uint x, uint y) => No<byte>();
        public void Spawn(ushort eax, byte bl, ushort cx, uint edx) => No<int>(); public void Redraw() { }   // FS:1D of a manuscript: its footprint stands on the plane from the loading
        public void Vitals() => No<int>(); public void Actions() => No<int>();
        public void Effect(byte[] r, byte type, byte layer, uint x, uint y) => No<int>(); public void Sound(uint id) => No<int>();
        public byte TemplateByte3 => No<byte>();
        public void EffectAt(byte army, byte type, byte layer, uint x, uint y) => No<int>();
        public byte[]? FindObject(byte owner, byte army, byte template, byte skip) => No<byte[]>();
        public void ClearQuestField(byte[] r) => No<int>();
        public (bool Zf, byte Al, byte[] Object, uint Reference) ServiceA1() => No<(bool, byte, byte[], uint)>();
        public byte ServiceA9(ushort ax) => No<byte>();
        public byte[]? ObjectAt(uint reference) => No<byte[]>();
        public (bool Zf, uint Flags) Service119(ushort ax) => No<(bool, uint)>();
        public uint MapWidthPx => No<uint>(); public uint MapHeightPx => No<uint>(); public uint FoundFlags => No<uint>();
        public (bool Found, byte[]? Object) Scan17B(uint eax, uint ebx, uint ecx, uint edx, uint esi) => No<(bool, byte[]?)>();
        public void Say143(byte message, byte participant, byte speakerOwner) => No<int>(); public void Jump131() => No<int>(); public void Voice() => No<int>();
        public void Service115() => No<int>(); public uint TemplateFlagsOf71() => No<uint>(); public void Service13E() => No<int>(); public void Service1AF() => No<int>();
        public void Reshape(ushort ax, uint edx) => No<int>(); public bool BuildingDispatch() => No<bool>();
        public void Service25(uint parent, byte bl) => No<int>(); public void Service29(byte bl) => No<int>(); public bool ServiceA5() => No<bool>(); public void ServiceAD(byte al, byte bl) => No<int>();
        public void LevelExit(byte mode) => No<int>(); public void Appearance(byte army) => No<int>();
        public (bool Found, uint Reference) ScanMasked(byte mode, uint mask) => No<(bool, uint)>();
        public uint QuestField(byte[] record) => No<uint>(); public uint AiStrength(byte owner) => battle.AiStrength(owner); public byte ParticipantCount => No<byte>();
        public uint TemplateSound => No<uint>(); public void OccupyRef(uint reference) => No<int>(); public void Handler(byte slot) => No<int>(); public bool Service1BF(uint edx) => No<bool>();
        public (bool Found, uint X, uint Y) FreeSpot(byte al, byte ah, byte bl, uint x, uint y) => No<(bool, uint, uint)>();
        public (bool Found, byte Al, byte Ah, byte Bl) Beside(byte al, byte ah) => No<(bool, byte, byte, byte)>();
        public (bool Created, byte[]? Object) Create(byte army, byte owner, byte template, byte layer, uint x, uint y) => No<(bool, byte[]?)>();
        public void Occupy(byte[] record) => No<int>(); public IEnumerable<byte> OwnTemplates(byte[] record) => No<IEnumerable<byte>>();
        public void Sound35(uint id) => No<int>(); public (bool Zf, byte Al) Service11(uint eax) => No<(bool, byte)>();
    }
}
