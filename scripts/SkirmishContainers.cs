using System.Buffers.Binary;
using Godot;
namespace Northwind;

public sealed class OriginalItemData { public List<OriginalItem> Items { get; set; } = []; }
public sealed class OriginalItem { public string StaticHex { get; set; } = ""; public int Code { get; set; } public int Icon { get; set; } public string Handler { get; set; } = ""; public string Name { get; set; } = ""; public int Class { get; set; } public int Parameter { get; set; } }

/// <summary>Jugs and chests of the first map (ARMY__03 1, 9, 10, 11, 30, 33; docs/campaign-items.md; the jug 33 with the phantom runs its own 2C6D, <see cref="IsPhantomJug"/>): hit by anyone of the player they break open
/// (<see cref="OriginalContainer"/>), then a visiting unit takes the item (LE:1 902F → 12406 → 1243A): gold items (code 34, handler 11EE6) pay 5000 + 32·random into the
/// wallet, the others go into the 20 slots of the participant's inventory (+CD). The visit is the original 902F (OriginalVisit) on a copy of the unit record, the walk to the object is an adapter; the
/// effects of the stones, staffs and manuscripts (handlers 11F5B…122D6) are not ported — the items are only kept; the remains of a broken jug are in the pool, not drawn.</summary>
public sealed partial class Skirmish
{
    public const int InventorySlots = 20, VisitRange = 56;
    private OriginalItemData? _itemData;
    public IReadOnlyList<OriginalItem> ItemTable => (_itemData ??= GameData.Read<OriginalItemData>("res://data/original_items.json")).Items;
    /// <summary>The player's inventory (participant +CD, 20 bytes of item codes; 0 is free).</summary>
    public byte[] Inventory { get; } = new byte[InventorySlots];   // participant +CD
    public string ItemName(int code) => code > 0 && code < ItemTable.Count ? ItemTable[code].Name : "";
    public static bool IsContainer(SkirmishActor actor) => actor.Scenery && actor.Source.TemplateFile == "ARMY__03.DAT" && actor.Source.TemplateIndex is 1 or 9 or 10 or 11 or 30 or 33;
    /// <summary>The services of a jug or chest script. FS:19 with the army 3 type 7 (the remains of a broken jug, ARMY__03.WRK 30A0 <see cref="OriginalObjectScripts.MageFx30a0"/>) puts the effect into the pool
    /// <see cref="Stones"/> and runs its AH = 0; other effects are not made (the chests do not leave any). The remains are drawn by SkirmishMain (frame 11Bh of ARMY__03.EFF, 32×32).</summary>
    private sealed class ContainerServices(Skirmish battle, byte[] container) : IContainerServices
    {
        public bool Removed;
        public void Redraw() { }
        public void Remove() => Removed = true;
        public void Effect(byte army, byte type, byte layer, uint x, uint y)
        {
            if (army != 3 || type != 7 || x >= battle.Map.Width * 32 || y >= battle.Map.Height * 32) return;
            var remains = new byte[0x22]; remains[0] = type; remains[1] = army; remains[5] = layer; remains[0x11] = 0;
            BinaryPrimitives.WriteUInt32LittleEndian(remains.AsSpan(7), x); BinaryPrimitives.WriteUInt32LittleEndian(remains.AsSpan(0xc), y);
            if (!battle.Stones.Add(remains)) return;
            battle._rockParents[remains] = container;
            OriginalObjectScripts.MageFx30a0(new RockfallWorld(battle, container) { Rock = remains }, remains, 0);
            if (remains[0] == 0xff) { battle.Stones.Remove(remains); battle._rockParents.Remove(remains); }
        }
    }
    private static bool IsChest(SkirmishActor actor) => actor.Source.TemplateIndex is 9 or 10 or 11;
    /// <summary>The jug with the phantom (ARMY__03 33, WRK 2C6D, <see cref="OriginalObjectScripts.JugPhantom"/>): it opens for nobody (AH = 8 answers AL = 1, ZF = 0); broken, it releases the hidden phantom 20h of the last participant.</summary>
    public static bool IsPhantomJug(SkirmishActor actor) => actor.Source.TemplateFile == "ARMY__03.DAT" && actor.Source.TemplateIndex == 33;
    /// <summary>The services of 2C6D: 43E5 with EAX = 0 takes the jug's footprint away; FS:187 = 10AD2 (<see cref="OriginalCreationPlacement.Search"/> with AC63 on the plane BL) finds a free place for the template AL
    /// of the army AH; FS:45 = A758 makes the phantom (<see cref="SpawnPhantom"/>: its AH = 0 and its footprint, so the 43E5 after it has nothing left to write); FS:19 the dust 7 and FS:15 the removal as for the other jugs.</summary>
    private sealed class PhantomJugWorld(Skirmish battle, SkirmishActor jug, ContainerServices services) : StubObjectScriptWorld("jug 2C6D")
    {
        public override void Redraw() { }
        public override void OccupyRef(uint reference) { if (reference != 0) No<int>("OccupyRef"); battle.Occupancy.ClearReference(jug.Id); }
        public override byte ParticipantCount => battle._participantCount;
        public override (bool Found, uint X, uint Y) FreeSpot(byte al, byte ah, byte bl, uint x, uint y)
        {
            return battle.FreeSpotFor(al, ah, bl, x, y);
        }
        public override (bool Created, byte[]? Object) Create(byte army, byte owner, byte template, byte layer, uint x, uint y)
        {
            if (army != 3 || template != 0x20) No<int>("Create");
            var phantom = battle.SpawnPhantom(owner, template, layer, x, y);
            return phantom == null ? (false, null) : (true, phantom.Record);
        }
        public override void Occupy(byte[] record) { }
        public override void EffectAt(byte army, byte type, byte layer, uint x, uint y) => services.Effect(army, type, layer, x, y);
        public override void Remove(byte[] record) => services.Remove();
    }

    private void StepContainer(SkirmishActor container)
    {
        var services = new ContainerServices(this, container.Record);
        if (IsPhantomJug(container)) OriginalObjectScripts.JugPhantom(new PhantomJugWorld(this, container, services), container.Record, 1);
        else OriginalContainer.Step(container.Record, BinaryPrimitives.ReadUInt16LittleEndian(container.Parameters.AsSpan(0x48)), IsChest(container), services);
        if (!services.Removed) return;
        Occupancy.ClearReference(container.Id); Actors.Remove(container); _scenery.Remove(container); _chainChanged = true;
        foreach (var unit in Actors.Where(a => a.VisitTarget == container.Id)) unit.VisitTarget = 0;
    }
    /// <summary>ADAPTER: 902F of the units sent to a jug, a chest or an item; in the original it is an action of the unit's own turn, the port runs it after the pass.</summary>
    private void TickVisits()
    {
        foreach (var unit in Actors.Where(a => a.VisitTarget != 0 && a.Alive).ToArray())
        {
            if (Find(unit.VisitTarget) is not { } box || !IsVisitable(box)) { unit.VisitTarget = 0; continue; }
            if (unit.Stepping) continue;
            // 902F on a copy of the unit's record: the original's movement requests (+2D, +22) belong to its own action machine, only the turn (+25) is taken over.
            var visitor = unit.Record.ToArray(); visitor[0x2d] &= 0xf0; visitor[0x2d] = 0;
            var world = new VisitWorld(this, unit, box);
            OriginalVisit.Visit(visitor, unit.Parameters, box.Record, box.Parameters, box.Id, world);
            unit.Record[0x25] = visitor[0x25];
            if (world.Taken) unit.VisitTarget = 0;
            else if (IsContainer(box) && box.Record[0x14] is not (0 or 1 or 2)) unit.VisitTarget = 0;   // spent: nothing to wait for
            else if (IsGroundItem(box) && box.Record[0x31] == 0) unit.VisitTarget = 0;   // taken by another visitor
        }
    }

    private sealed class VisitWorld(Skirmish battle, SkirmishActor unit, SkirmishActor box) : IVisitWorld
    {
        public bool Taken;
        public (byte Al, bool Zf) Service() => IsGroundItem(box) ? (OriginalObjectScripts.TakeGroundItem(box.Record), true) : IsPhantomJug(box) ? ((byte)1, false) : OriginalContainer.Visit(box.Record, IsChest(box));   // 2C6D: AH = 8 is «mov al, 1; ret» after cmp ah, 1   // 12406 → WRK AH = 8 (an item on the ground answers ZF = 1)
        public void Pickup(byte item, byte owner) { if (item != 0) { battle.PickUp(unit, item); Taken = true; } }
    }

    /// <summary>A jug, a chest or an item on the ground: the objects a unit visits for an item.</summary>
    public static bool IsVisitable(SkirmishActor actor) => IsContainer(actor) || IsGroundItem(actor);
    /// <summary>A right click of the player on a jug, a chest or an item on the ground: the selected units walk to it and take its item once it is open.</summary>
    public bool Visit(IEnumerable<uint> ids, uint containerId)
    {
        LogOrder("Visit", ids, (int)containerId);
        if (Paused || Outcome != "" || Find(containerId) is not { } box || !IsVisitable(box)) return false;
        var units = ids.Distinct().Select(Find).OfType<SkirmishActor>().Where(a => a.Team == 0 && !a.Structure && !a.Worker && a.Alive).ToArray();
        if (units.Length == 0) return false;
        foreach (var unit in units) unit.VisitTarget = containerId;
        Move(units.Select(u => u.Id), box.Cell);
        foreach (var unit in units) unit.VisitTarget = containerId;   // Move clears the unit's orders
        return true;
    }

    private OriginalItemRules? _itemRules; private SkirmishItemWorld? _itemWorld;
    public OriginalItemRules ItemRules => _itemRules ??= new OriginalItemRules(code => ItemTable[code].Handler, code => code < ItemTable.Count && ItemTable[code].StaticHex.Length == 26 ? Convert.FromHexString(ItemTable[code].StaticHex) : null);
    internal IQuestWorld QuestWorldForTest => ItemWorld;
    private SkirmishItemWorld ItemWorld => _itemWorld ??= new SkirmishItemWorld(this);
    /// <summary>The inventory of a settlement (20 slots, participant +CD) for the checks of the discharge of the mages.</summary>
    public byte[] SettlementItems(byte owner) => ItemWorld.Inventory(owner);
    private int _itemStep;
    /// <summary>12383 of the world step <paramref name="step"/> (0 or 1; it runs in every world step, gated by [1C4E] only, so twice per object update): the timers of the held items run down twice and [19E9] differs by the step.</summary>
    private void ItemStep(int step)
    {
        if (!Enumerable.Range(0, _participantCount).Any(owner => ItemWorld.Inventory(owner).Any(i => i != 0))) return;
        _itemStep = step; ItemRules.Update(ItemWorld); _itemStep = 0;
    }

    /// <summary>1243A (<see cref="OriginalItemRules.Pickup"/>): the handler of the item takes it (gold, cargo) or the item goes into the first free slot of the participant.</summary>
    public bool PickUp(SkirmishActor unit, byte item)
    {
        if (unit.Team != 0 || item == 0 || item >= ItemTable.Count) return false;
        uint gold = Gold; var before = Inventory.ToArray();
        var (al, _) = ItemRules.Pickup(ItemWorld, item, Rules.PlayerSlot);
        if (Gold > gold) Log($"Найдено золото: {Gold - gold}.");
        else if (al == 0xff) Log("Инвентарь полон.");
        else if (!Inventory.SequenceEqual(before)) Log($"Подобран предмет: {ItemName(item)}.");
        return al != 0xff;
    }

    /// <summary>The participants as the item handlers see them: the player's wallet and inventory, the objects of an owner, the streams of random numbers.</summary>
    private sealed class SkirmishItemWorld(Skirmish battle) : IQuestWorld
    {
        private readonly byte[][] _inventories = Enumerable.Range(0, ParticipantCapacity).Select(_ => new byte[InventorySlots]).ToArray();
        public byte[] Inventory(int owner) => owner == battle.Rules.PlayerSlot ? battle.Inventory : _inventories[owner & (ParticipantCapacity - 1)];
        // Every participant has its purse in its record (+18 metal, +1C wood, +20 gold): the player's is the port's Metal/Gold, the others' are read and written in the record (the original credits any owner).
        private bool Other(int owner) => owner != battle.Rules.PlayerSlot && owner >= 0 && owner < battle._participantCount && battle._participants[owner] is { Length: > 0x24 };
        public uint Gold(int owner) => owner == battle.Rules.PlayerSlot ? battle.Gold : Other(owner) ? battle.AiResources(owner).Third : 0;
        public void SetGold(int owner, uint value) { if (owner == battle.Rules.PlayerSlot) battle.Gold = value; else if (Other(owner)) battle.SetAiResources(owner, battle.AiResources(owner) with { Third = value }); }
        // The item handler 11ECB credits participant +18 and the statistics +1A0C: the metal of the port (Wallet.First), not its wood (+1C).
        public uint Metal(int owner) => owner == battle.Rules.PlayerSlot ? battle.Metal : Other(owner) ? battle.AiResources(owner).First : 0;
        public void SetMetal(int owner, uint value) { if (owner == battle.Rules.PlayerSlot) battle.Metal = value; else if (Other(owner)) battle.SetAiResources(owner, battle.AiResources(owner) with { First = value }); }
        public void AddGoldStatistics(int owner, uint value) => battle.AddStatistics(owner, 0x1a08, value);   // 11EB0: [edx+1A08]
        public void AddMetalStatistics(int owner, uint value) => battle.AddStatistics(owner, 0x1a0c, value);   // 11ECB: [edx+1A0C] (the metal)
        public byte Random1() => battle._terrainCatalog.NextRandomByte(); public byte Random2() => battle._terrainCatalog.NextSecondaryByte(); public byte Random3() => battle.SoundRandom();
        public byte Tick19E9 => battle.Tick19E9(battle._itemStep); public byte Tick19EA => battle._globalTick; public byte Global1EC5 => (byte)MapAssets.Current;   // [19E9] counts every tick (9C08), [19EA] every second one (42C8..42DB, with FS:10); [1EC5] = DS:1E2B[place] = the number of the map played (3321, 3164)
        public int PlayerOwner => battle.Rules.PlayerSlot; public int ParticipantCount => battle._participantCount; /* [6C6] */ public bool ItemsActive => true;
        public IReadOnlyList<ItemObject> Objects(int owner) => battle.Actors.Where(a => a.Alive && !a.Scenery && a.Record[3] == owner).Select(a => new ItemObject(a.Record, a.Structure)).ToList();
        public void FleeRequest(byte[] record) => OriginalCombatRules.Flee(record, (byte)battle.Map.Width, (byte)battle.Map.Height, battle._terrainCatalog);
        public void Message() => battle.RequestItemWindow();   // 12491: 5593 for the player
        public void Sound(byte id) { }
        // the dialog handlers (OriginalQuestRules)
        public DiplomacyState Diplomacy => battle.Diplomacy; public OriginalItemRules Items => battle.ItemRules;
        public bool Stat5(int owner) => battle.Diplomacy.Dead[owner & 7];
        public IReadOnlyList<QuestObject> QuestObjects(int owner) => battle.Actors.Where(a => a.Alive && !a.Scenery && a.Record[3] == owner)
            .Select(a => new QuestObject(a.Record, BitConverter.ToUInt32(a.Parameters, 0x40), a.Parameters[0x46])).ToList();
        public byte PoolOwnerAt(uint reference) => battle.Find(reference) is { } a ? a.Record[3] : (byte)0;
        public void Send(byte type, byte other, byte receiver, byte bh, uint parameter) => battle._diplomacyRules.Send(battle.Diplomacy, type, other, receiver, bh, parameter);
        public void React(byte bl, byte bh, uint table) => battle._diplomacyRules.React(battle.Diplomacy, bl, bh, table);
        public void Give(byte item, byte owner) => battle.ItemRules.Pickup(this, item, owner);
        public void StartTribute(byte vassal) => battle.StartTribute(vassal);
        public void Surrender(byte giver, byte taker) => battle.Surrender(giver, taker);
        /// <summary>FS:71 = 68BD of the object under the cursor; the class [6CA + 56h · army + 8] is the number of the army's file (3531, 1EFC4).</summary>
        public ItemTarget Target(uint reference) => battle.Find(reference) is { } a ? new(a.Record[0], a.Record[0x0e], a.Record[0x0d], BinaryPrimitives.ReadUInt32LittleEndian(a.Record.AsSpan(4)), BinaryPrimitives.ReadUInt32LittleEndian(a.Record.AsSpan(8)),
            (byte)(battle.ArmyFileName(a.Record[0])[7] - '0')) : default;
        private byte[] TemplateBytes(byte army, byte template) => Convert.FromHexString(battle._templates.Armies[$"ARMY__{army:00}.DAT"].Templates[template].RawRecordHex);
        public bool PlacementFree(byte al, byte ah, byte bl, uint x, uint y) => OriginalCreationPlacement.Probe((byte)battle.Map.Width, (byte)battle.Map.Height, battle.Map.Cells, battle._properties, battle.Occupancy.Cells,   // AC63 for the template (army AL, template AH) on the plane BL
            Math.Min((byte)(bl & 3), (byte)2), TemplateBytes(al, ah), x, y, reference => { var o = battle.ResolveMovementObject(reference); return (o.Record, o.Template); }).Status == BuilderProbe.Clear;
        /// <summary>A758 for the phantom jug (army 3, template 3): the phantom of <see cref="Skirmish.SpawnPhantom"/> (its own set-up, AH = 0 of its script, is done there); for army 0 (12546, an item that falls on the
        /// ground) the ported A758 with the item's script (<see cref="Skirmish.SpawnGroundItem"/>). Other objects are not made (ADAPTER).</summary>
        public (bool Created, uint Reference) Create(byte army, byte owner, byte template, byte layer, uint x, uint y)
        {
            if (army == 0 && template == 0x17)   // 12228: the switch of the staff of Kochet, which only leaves for another map
            { _switch = battle.PlaceLoose(owner, army, template, layer, x, y); return (_switch != null, SwitchReference); }
            if (army == 2 && template == InvincibleIndex) { var unit = battle.CreateWarrior(army, owner, template, layer, x, y); return unit == null ? (false, 0) : (true, unit.Id); }
            if (army == 0) { var item = battle.SpawnGroundItem(owner, template, layer, x, y); return item == null ? (false, 0) : (true, item.Id); }
            if (army != 3 || template != 3) return (false, 0); var phantom = battle.SpawnPhantom(owner, template, layer, x, y); return phantom == null ? (false, 0) : (true, phantom.Id);
        }
        public void Setup(uint reference) { }   // 43E5 is part of SpawnPhantom
        /// <summary>9727: the lightnings and the disease; the pushed dword is EBX of the script's AH = 0 (for the disease the pointer of the target: here its id).</summary>
        public void Effect(byte al, byte type, byte layer, uint x, uint y, uint argument) => battle.Fx.Request(al, type, layer, x, y, [], argument, argument, 0, 0);
        private const uint SwitchReference = 0xfffffffe; private byte[]? _switch;
        public void SendToPlace(uint reference, byte placeX, byte placeY, uint x, uint y) { if (_switch != null) battle.SendLoose(_switch, placeX, placeY, x, y); }
        public void RemoveObject(uint reference) { if (_switch != null) battle.RemoveLoose(_switch); _switch = null; }
        public void MaskFog(byte mask) { var fog = battle.FogMap; for (int i = 0; i < fog.Length; i++) fog[i] &= mask; }
        public void SendDiplomacy(byte type, byte other, byte receiver, byte bh, uint parameter) => Send(type, other, receiver, bh, parameter);
        public (bool Found, uint X, uint Y, byte Owner) FirstLiving(byte owner, uint mask, uint value) => OriginalAiResearch.FirstObject(battle.AiChain(owner), mask, value) is { } r
            ? (true, BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(4)), BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(8)), r[3]) : default;
        public (bool Found, uint X, uint Y) FreeSpot(byte al, byte ah, byte bl, uint x, uint y) => battle.FreeSpotFor(al, ah, bl, x, y);
        public byte TemplateLayer(byte army, byte template) => TemplateBytes(army, template)[0x77];   // DAT[77] of the template
    }
}
