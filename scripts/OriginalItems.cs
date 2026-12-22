using System.Buffers.Binary;
namespace Northwind;

/// <summary>The world the item handlers act in: the participants (owner slots) with their inventory, wallet and statistics, the objects of an owner, the random streams and the
/// update counters. Test and game implement it (tests/OriginalItemChecks.cs, SkirmishContainers.cs).</summary>
public interface IItemWorld
{
    byte[] Inventory(int owner);                 // participant +CD, 20 slots
    uint Gold(int owner); void SetGold(int owner, uint value);   // participant +20
    uint Metal(int owner); void SetMetal(int owner, uint value);   // participant +18
    void AddGoldStatistics(int owner, uint value); void AddMetalStatistics(int owner, uint value);   // 1EAD8 + 1A08 / 1A0C
    byte Random1(); byte Random2(); byte Random3();              // 9E41, 9E55, 9E69
    byte Tick19E9 { get; } byte Tick19EA { get; } byte Global1EC5 { get; }
    int PlayerOwner { get; } int ParticipantCount { get; } bool ItemsActive { get; }   // [1972], [6C6], [1C4E]
    IReadOnlyList<ItemObject> Objects(int owner);                // the owner's object records (participant +0E .. +09)
    void FleeRequest(byte[] record);             // 8E0E
    void Message(); void Sound(byte id);         // 5593, A4A9
    // the world of the use handlers (AH = 3) and of the drop
    ItemTarget Target(uint reference);           // an object of the pool (FS:71 = 68BD: its army table and template)
    bool PlacementFree(byte al, byte ah, byte bl, uint x, uint y);   // 10AD2: ZF
    (bool Created, uint Reference) Create(byte army, byte owner, byte template, byte layer, uint x, uint y);   // A758: ZF = created; Reference = EDI
    void Setup(uint reference);                  // 43E5
    void Effect(byte al, byte type, byte layer, uint x, uint y, uint argument);   // 9727
    byte TemplateLayer(byte army, byte template);   // DAT[77] of a template
    // the world of the handlers of the pink and the blue stone and of the staff of Kochet (AH = 1)
    void MaskFog(byte mask) => throw new NotSupportedException();   // 121C6..121DF: every byte of the fog map [18DA] keeps the bits of the mask
    void SendDiplomacy(byte type, byte other, byte receiver, byte bh, uint parameter) => throw new NotSupportedException();   // EDD5
    (bool Found, uint X, uint Y, byte Owner) FirstLiving(byte owner, uint mask, uint value) => throw new NotSupportedException();   // 1ECA0
    (bool Found, uint X, uint Y) FreeSpot(byte al, byte ah, byte bl, uint x, uint y) => throw new NotSupportedException();   // 10AD2 (ZF = found)
    void SendToPlace(uint reference, byte placeX, byte placeY, uint x, uint y) => throw new NotSupportedException();   // 103EC
    void RemoveObject(uint reference) => throw new NotSupportedException();   // 98CC
}
public readonly record struct ItemTarget(byte Army, byte Template, byte Layer, uint X, uint Y, byte ArmyClass);
public sealed record ItemObject(byte[] Record, bool Structure);

/// <summary>The item machinery of LE:1 (docs/campaign-items.md): the per-update loop 12383, the pickup 1243A, the search 124D8 and the handlers of the item table (LE:3 +4191).
/// Verified by verify_items.py and verify_item_use.py. OriginalInventory handles target selection, manuscripts and the sight ball.</summary>
public sealed class OriginalItemRules
{
    public const int Slots = 20, TableEntries = 36, EntrySize = 0x19, StateOffset = 0x15;
    /// <summary>The runtime part of the item table entries: +15 (dword: the countdown of a curse; stones keep +15 = [1EC5] and +16 = the owner).</summary>
    public byte[][] Entries { get; } = Enumerable.Range(0, TableEntries).Select(_ => new byte[EntrySize]).ToArray();
    private readonly Func<int, string> _handler;
    /// <param name="handlerOfItem">the handler address of an item code (LE:3 +4191 + 19h·code + 4)</param>
    /// <param name="staticFields">the bytes +0C..+14 of the table entry (class = the map object of a dropped item, +0E = the phantom counter), or null</param>
    public OriginalItemRules(Func<int, string> handlerOfItem, Func<int, byte[]?>? staticFields = null)
    {
        _handler = handlerOfItem;
        for (int code = 0; code < TableEntries && staticFields != null; code++) staticFields(code)?.CopyTo(Entries[code], 0x0c);
    }

    /// <summary>12383: every update each held item gets AH = 1.</summary>
    public void Update(IItemWorld world)
    {
        if (!world.ItemsActive) return;
        for (int owner = 0; owner != world.ParticipantCount; owner++)
        {
            var inventory = world.Inventory(owner);
            for (int slot = 0; slot < Slots; slot++) if (inventory[slot] != 0) Handle(world, inventory[slot], 1, owner, slot, 0);
        }
    }

    /// <summary>1243A: the handler of the item (AH = 2) consumes it (returns false, ZF) or lets it be kept in the first free slot. Result: AL and ZF as the original leaves them.</summary>
    public (byte Al, bool Zf) Pickup(IItemWorld world, byte item, int owner)
        => Pickup(world, item, owner, null);

    public (byte Al, bool Zf) Pickup(IItemWorld world, byte item, int owner, OriginalInventoryWindow? window)
    {
        if (item == 0) return (0, true);
        var (_, consumed) = Handle(world, item, 2, owner, 0, item);
        if (consumed) return (0, true);
        return OriginalGoodsDispatch.Store(world, item, owner, window, Entries);
    }

    /// <summary>124FD: use an item of the participant at a cell (and an object): the handler gets AH = 3 with the cell in +0F/+10 and the object in +11.</summary>
    public void Use(IItemWorld world, byte item, int owner, byte cellX, byte cellY, uint targetReference)
    {
        int slot = Array.IndexOf(world.Inventory(owner), item);
        if (slot < 0) return;
        var entry = Entries[item]; entry[0x0f] = cellX; entry[0x10] = cellY; BinaryPrimitives.WriteUInt32LittleEndian(entry.AsSpan(0x11), targetReference);
        Handle(world, item, 3, owner, slot, 0);
    }

    /// <summary>12546: the item falls on the cell as an object of ARMY__00 (the template is the entry's class byte); returns ZF = nothing dropped.</summary>
    public bool DropOne(IItemWorld world, byte item, int owner, byte cellX, byte cellY)
    {
        byte template = Entries[item][0x0c];
        if (template == 0) return true;
        world.Create(0, (byte)owner, template, (byte)(world.TemplateLayer(0, template) & 3), (uint)(cellX << 5) + 0x10, (uint)(cellY << 5) + 0x10);
        return false;
    }

    /// <summary>12588: all items of the participant are dropped on the cell; a slot is emptied for a nonzero class even if A758 fails.</summary>
    public void DropAll(IItemWorld world, int owner, byte cellX, byte cellY)
    {
        var inventory = world.Inventory(owner);
        for (int slot = 0; slot < Slots; slot++)
            if (inventory[slot] != 0 && !DropOne(world, inventory[slot], owner, cellX, cellY)) inventory[slot] = 0;
    }

    /// <summary>124D8: the slot holding the item (or −1).</summary>
    public static int Find(IItemWorld world, byte item, int owner) => Array.IndexOf(world.Inventory(owner), item);

    private (byte Al, bool Zf) Handle(IItemWorld world, byte item, int ah, int owner, int slot, byte incoming)
    {
        var entry = Entries[item];
        switch (_handler(item))
        {
            case "11EB0" when ah == 2: world.SetGold(owner, world.Gold(owner) + 100); world.AddGoldStatistics(owner, 100); return (0, true);
            case "11ECB" when ah == 2: world.SetMetal(owner, world.Metal(owner) + 100); world.AddMetalStatistics(owner, 100); return (0, true);
            case "11EE6" when ah == 2: world.SetGold(owner, world.Gold(owner) + ((uint)world.Random1() << 5) + 0x1388); return (0, true);
            case "11EFF" when ah == 2:   // manuscripts: the numbers of the pages (code − 17h) are merged into one slot
            {
                var inventory = world.Inventory(owner);
                for (int i = 0; i < Slots; i++)
                    if (inventory[i] is >= 0x18 and <= 0x1e)
                    {
                        inventory[i] = (byte)(((byte)(inventory[i] - 0x17) | (byte)(incoming - 0x17)) + 0x17); return (0, true);
                    }
                return (0xff, false);
            }
            case "11F5B" or "1205C" when ah == 2: return (0xff, false);
            case "11F64" or "11FC8" or "12022":
                if (ah == 2) { BinaryPrimitives.WriteUInt32LittleEndian(entry.AsSpan(StateOffset), 10000); return (0xff, false); }
                if (ah != 1) return (0, true);
                uint timer = unchecked(BinaryPrimitives.ReadUInt32LittleEndian(entry.AsSpan(StateOffset)) - 1);
                BinaryPrimitives.WriteUInt32LittleEndian(entry.AsSpan(StateOffset), timer);
                if (timer == 0) { world.Inventory(owner)[slot] = 0; return (0, true); }
                switch (_handler(item))
                {
                    case "11F64":   // the curse of Rufin: every 256 updates each unit of the owner has a one in four chance to run to a random cell
                        if (world.Tick19E9 != 0) break;
                        foreach (var o in world.Objects(owner)) if (!o.Structure && (world.Random3() & 3) == 0) world.FleeRequest(o.Record);
                        break;
                    case "11FC8":   // of Onis: every 256 updates the experience (+16) of the units drops to zero
                        if (world.Tick19EA != 0) break;
                        foreach (var o in world.Objects(owner)) if (!o.Structure) o.Record[0x16] = 0;
                        break;
                    default:        // of Irvil: every 256 updates 100 gold are lost
                        if (world.Tick19EA != 0) break;
                        world.SetGold(owner, world.Gold(owner) < 100 ? 0 : world.Gold(owner) - 100); break;
                }
                return (0, true);
            case "12256" or "12296" or "122D6" when ah == 3:   // the lightnings: only at an object of the army class 3, template 1Bh
            {
                var t = world.Target(BinaryPrimitives.ReadUInt32LittleEndian(entry.AsSpan(0x11)));
                if (t.ArmyClass == 3 && t.Template == 0x1b)
                    world.Effect((byte)(t.Template * 0xab), (byte)(_handler(item) == "12256" ? 0x9e : _handler(item) == "12296" ? 0x9f : 0xa0), (byte)(t.Layer & 3), t.X, t.Y, 3);
                return (0, true);
            }
            case "12256" or "12296" or "122D6" when ah == 2: return (0xff, false);
            case "120AD" when ah == 3:   // the disease: the item is spent, a cloud (effect 9Ah) appears at the object
            {
                world.Inventory(owner)[slot] = 0;
                uint reference = BinaryPrimitives.ReadUInt32LittleEndian(entry.AsSpan(0x11)); var t = world.Target(reference);
                world.Effect((byte)reference, 0x9a, (byte)(t.Layer & 3), t.X, t.Y, reference);
                return (0, true);
            }
            case "120AD" when ah == 2: return (0xff, false);
            case "12316" when ah == 3:   // the phantom jug: a phantom (army 3, template 3) stands up at the cell, ten uses
            {
                uint x = (uint)entry[0x0f] << 5, y = (uint)entry[0x10] << 5;
                if (world.PlacementFree(3, 3, 1, x, y))
                {
                    var (created, reference) = world.Create(3, (byte)owner, 3, 1, x, y);
                    if (created) world.Setup(reference);
                }
                if (entry[0x0e] == 0) entry[0x0e] = 9;
                if (--entry[0x0e] == 0) world.Inventory(owner)[slot] = 0;
                return (0, true);
            }
            case "12316" when ah == 2: return (0xff, false);
            case "12198" or "121FF" or "120E2" when ah == 2: return (0xff, false);
            case "12198" when ah == 1:   // the pink stone: with the lilac one (6) it opens the whole map to the owner, in every step
                entry[0x15] = world.Global1EC5; entry[0x16] = (byte)owner;   // the «test [19EA], 3Fh» of 121AE has no jump after it
                if (Find(world, 6, owner) >= 0) world.MaskFog((byte)(0xfe << owner));   // «shl dl, cl», not a turn: the bits of the lower owners go too
                return (0, true);
            case "121FF" when ah == 1:   // the staff of Kochet: once, with the staff of Miron (7) or of Efil (0Dh), the switch 17h is sent to the place (2, 0)
            {
                if (entry[0x17] == 0 || Find(world, 7, owner) < 0 && Find(world, 0x0d, owner) < 0) return (0, true);
                entry[0x17] = 0;
                var (made, sent) = world.Create(0, 4, 0x17, 0, 0, 0);
                if (made) { world.SendToPlace(sent, 2, 0, 0, 0); world.RemoveObject(sent); }
                return (0, true);
            }
            case "120E2" when ah == 1:   // the blue stone: once, with the staff of Magus (15h) or of Kochet (8), ten invincible warriors come to the leader
            {
                entry[0x15] = world.Global1EC5; entry[0x16] = (byte)owner;
                if (entry[0x17] == 0 || Find(world, 0x15, owner) < 0 && Find(world, 8, owner) < 0) return (0, true);
                entry[0x17] = 0;
                world.SendDiplomacy(0x91, (byte)owner, (byte)owner, 0xff, 0x97a + 0xf5 * (uint)owner);   // BH = FFh and EBP = the participant, as 124D8 leaves them
                var leader = world.FirstLiving((byte)owner, 0xf08, 0xf00);
                for (int n = 0; n < 10 && leader.Found; n++)
                {
                    var spot = world.FreeSpot(0x1b, 2, 1, leader.X, leader.Y); if (!spot.Found) continue;
                    var (made, reference) = world.Create(2, leader.Owner, 0x1b, 1, spot.X, spot.Y);
                    if (made) world.Setup(reference);
                }
                return (0, true);
            }
            case "1217E" or "121E5":   // stones 6 and 14: the table remembers the update counter and the owner
                if (ah == 1) { entry[0x15] = world.Global1EC5; entry[0x16] = (byte)owner; }
                else if (ah == 2) return (0xff, false);
                return (0, true);
        }
        return (0, true);
    }
}
