using Godot;
using System.Buffers.Binary;
namespace Northwind;

public partial class SkirmishMain
{
    /// <summary>The inventory window of the original (<see cref="OriginalInventoryWindow"/>, the tool states 0Bh..0Dh). 5593 opens it: the button «Выбор» (mode 0Bh) of the
    /// leader and the pickup of an item by the player (12491, <see cref="Skirmish.ItemWindowRequested"/>). While a state of it is set, the window reads the mouse itself on
    /// every pass of the timer and the map clicks belong to it (486D calls the handler of the state instead of the play mode 4965).</summary>
    public OriginalInventoryWindow? InventoryWindow { get; private set; }
    public bool InventoryActive => InventoryWindow is { Active: true };
    public bool InventoryShown => InventoryWindow != null && InventoryWindow.Widgets().Count > 0;

    /// <summary>5593 for the player [1972].</summary>
    public void OpenInventory()
    {
        if (Battle == null) return;
        InventoryWindow ??= new OriginalInventoryWindow();
        PendingOrder = 0;
        InventoryWindow.Open((byte)Battle.Rules.PlayerSlot, Battle.Inventory, Battle.ItemRules.Entries);
        Hud.QueueRedraw();
    }

    /// <summary>One pass of the window: the poll with the mouse of the logical screen (the map window moved back by Shift), E559, 486D with the object 67C0 finds
    /// in the occupancy planes of the battle, E08B. A use 124FD asks for goes to <see cref="Skirmish.ApplyItem"/>.</summary>
    private void InventoryPass()
    {
        if (InventoryWindow == null || Battle == null) return;
        if (!InventoryActive && !InventoryShown) return;
        bool live = DisplayServer.GetName() != "headless";
        var mouse = live ? ToHud(GetViewport().GetMousePosition()) - new Vector2(Hud.Shift, 0) : new Vector2(639, 479);
        uint buttons = live ? (uint)((Input.IsMouseButtonPressed(MouseButton.Left) ? 1 : 0) | (Input.IsMouseButtonPressed(MouseButton.Right) ? 2 : 0)) : 0;
        var use = InventoryWindow.Pass((byte)Battle.Rules.PlayerSlot, Battle.Inventory, Battle.ItemRules.Entries, _clock[0x19e7], buttons,
            (ushort)Math.Clamp(mouse.X, 0, 639), (ushort)Math.Clamp(mouse.Y, 0, 479), ViewCorner(),
            ((uint)Battle.Map.Width * 32, (uint)Battle.Map.Height * 32), HeldKey, Battle.InventoryMap);
        if (use is { } request) Battle.ApplyItem(request);
        Hud.QueueRedraw();
    }
}

public partial class Skirmish
{
    /// <summary>5593 from the pickup 12462 (12491): the player took an item into a slot. The scene opens the window.</summary>
    public event Action? ItemWindowRequested;
    internal void RequestItemWindow() => ItemWindowRequested?.Invoke();

    /// <summary>124FD with the request of the window (<see cref="OriginalInventory.Apply"/>): the handler AH = 3 of the item, the sight ball over the fog, the manuscript.
    /// The manuscript window 475B is not ported: its number is only written to the log.</summary>
    public void ApplyItem(OriginalInventory.UseRequest use)
    {
        LogOrder("UseItem", null, use.Code, use.Owner, use.Slot, use.X, use.Y, (int)use.Reference);
        OriginalInventory.Apply(ItemRules, ItemWorld, use, FogMap, (byte)Map.Width, (byte)Map.Height, page => Log($"{ItemName(use.Code)}: окно рукописи {page} ещё не перенесено."));
    }

    private InventoryMapView? _inventoryMap;
    public OriginalInventoryWindow.IMap InventoryMap => _inventoryMap ??= new InventoryMapView(this);

    /// <summary>The memory 67C0 reads in the battle: the pool references are the ids of the port ([6AA] = 0), the template tables have the fake bases of
    /// <see cref="SkirmishActionWorld"/>, the planes are the occupancy map, the fog is <see cref="FogMap"/>, [1CA8] = 1 &lt;&lt; [1972] (1D227).</summary>
    private sealed class InventoryMapView(Skirmish battle) : OriginalInventoryWindow.IMap
    {
        private const uint ArmyTemplateBase = 0x70000000;
        public uint PoolBase => 0;
        public uint ArmyTable(byte army) => ArmyTemplateBase + (uint)army * 0x10000;
        public byte[] ObjectAt(uint pointer) => pointer >= ArmyTemplateBase
            ? battle.ArmyTemplate((byte)((pointer - ArmyTemplateBase) >> 16), (int)(((pointer - ArmyTemplateBase) & 0xffff) / 0xab))
            : battle.ResolveMovementRecord(pointer);
        public uint PlaneRead(int plane, int cell)
        {
            int at = plane * battle.Occupancy.Width * battle.Occupancy.Height + cell;
            return at >= 0 && at < battle.Occupancy.Cells.Length ? battle.Occupancy.Cells[at] : 0;
        }
        public uint TileProperty(uint cell, int offset) => cell < battle.Map.Cells.Length
            ? BinaryPrimitives.ReadUInt32LittleEndian(battle._properties.AsSpan((int)(battle.Map.Cells[cell] & 0xffff) * 8 + offset)) : 0;
        public byte Fog(int cell) => cell >= 0 && cell < battle.FogMap.Length ? battle.FogMap[cell] : (byte)0xff;
        public byte Width => (byte)battle.Map.Width;
        public byte Visible => (byte)(1 << (battle.Rules.PlayerSlot & 7));
        public uint War => battle.Diplomacy.Hostile[battle.Rules.PlayerSlot];
        public byte Last => (byte)(battle._participantCount - 1);
    }
}
