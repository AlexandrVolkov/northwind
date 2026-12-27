using Godot;
using System.Buffers.Binary;
using System.Collections.Generic;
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

    /// <summary>12491..1249B: the player took an item, 5593 and then A4A9 with 13h.</summary>
    private void OpenPickedItem() { OpenInventory(); InterfaceSound(PickupSound); }

    /// <summary>What the window has to do on the next pass is nothing any more: 4938, as after Esc or the right button.</summary>
    public void CloseInventory() => InventoryWindow?.Leave();

    /// <summary>True for a screen point where a foreign panel hides the map (docs/remake.md); null in the port.</summary>
    public Func<Vector2, bool>? MapCovered { get; set; }
    /// <summary>The mouse of the original for a point of the screen. The rows stand at the right edge of the map window, which a wide screen moves by Shift. A tool that aims (0Ch, 0Dh) needs the cell under the
    /// pointer instead: the window may be wider than 448 pixels, zoomed and stand between two cells, so the pointer is put on the first cell of a view that begins with that very cell.</summary>
    private (Vector2 Mouse, (uint X, uint Y) View) InventoryPoint(Vector2 screen)
    {
        if (InventoryWindow is not { State: 0xc or 0xd }) return (ToHud(screen) - new Vector2(Hud.Shift, 0), ViewCorner());
        var cell = (WorldAt(screen) / 32).Floor();
        if (!MapScreenRect.HasPoint(screen) || MapCovered?.Invoke(screen) == true || cell.X < 0 || cell.Y < 0 || cell.X >= Battle.Map.Width || cell.Y >= Battle.Map.Height) return (new Vector2(639, 240), ViewCorner());
        return (new Vector2(32, 32), ((uint)cell.X, (uint)cell.Y));
    }

    /// <summary>One pass of the window: the poll with the mouse (<see cref="InventoryPoint"/>), E559, 486D with the object 67C0 finds
    /// in the occupancy planes of the battle, E08B. A use 124FD asks for goes to <see cref="Skirmish.ApplyItem"/>.</summary>
    private void InventoryPass()
    {
        if (InventoryWindow == null || Battle == null) return;
        if (!InventoryActive && !InventoryShown && !ManuscriptOpen) return;
        bool live = DisplayServer.GetName() != "headless";
        var (mouse, view) = InventoryScreen is { } shown ? InventoryPoint(shown.At) : live ? InventoryPoint(GetViewport().GetMousePosition()) : (new Vector2(639, 240), ViewCorner());
        uint buttons = live ? (uint)((Input.IsMouseButtonPressed(MouseButton.Left) ? 1 : 0) | (Input.IsMouseButtonPressed(MouseButton.Right) ? 2 : 0)) : 0;
        if (InventoryScreen is { } pressed) buttons = pressed.Buttons;
        if (InventoryMouse is { } given) (buttons, mouse) = (given.Buttons, new Vector2(given.X, given.Y));
        var use = InventoryWindow.Pass((byte)Battle.Rules.PlayerSlot, Battle.Inventory, Battle.ItemRules.Entries, _clock[0x19e7], buttons,
            (ushort)Math.Clamp(mouse.X, 0, 639), (ushort)Math.Clamp(mouse.Y, 0, 479), view,
            ((uint)Battle.Map.Width * 32, (uint)Battle.Map.Height * 32), HeldKey, Battle.InventoryMap);
        foreach (uint id in InventoryWindow.Sounds) InterfaceSound((int)id);   // 12723: the window goes; 560B, 56D0: the item is used on the ground or given
        if (use is { } request) Battle.ApplyItem(request);
        ManuscriptPass();
        Hud.QueueRedraw();
    }

    /// <summary>The scroll of a manuscript (11EFF with AH = 3, the controller 475B, the state L3[2] = 9, <see cref="OriginalManuscriptWindow"/>). It lives in the widget queue of the inventory window, so the
    /// inventory goes by itself on the next pass (12676 sees another state than 0Bh). The world goes on behind it: 390E only stops drawing the map.</summary>
    public OriginalManuscriptWindow? Manuscript { get; private set; }
    public bool ManuscriptOpen => Manuscript is { Active: true };
    /// <summary>Tests: the mouse of the original's screen (buttons, x, y) in place of the real one, for the inventory and the manuscript.</summary>
    public (uint Buttons, int X, int Y)? InventoryMouse { get; set; }
    /// <summary>Tests: the buttons and the point of the real screen, which goes the whole way of the live mouse.</summary>
    public (uint Buttons, Vector2 At)? InventoryScreen { get; set; }
    /// <summary>The parts of the scroll in the queue: the widgets of the key 31h and the type 5 (E28F).</summary>
    public IEnumerable<byte[]> ManuscriptTiles()
    {
        if (InventoryWindow is not { } window || !ManuscriptOpen) yield break;
        int end = BinaryPrimitives.ReadInt32LittleEndian(window.Ds.AsSpan(OriginalInventoryWindow.QueueEnd));
        for (int at = OriginalInventoryWindow.Queue; at < end; at += 0x1e)
            if (window.Ds[at + 1] == 0x31 && (window.Ds[at] & 0x7f) == 5) yield return window.Ds.AsSpan(at, 0x1e).ToArray();
    }
    private void OpenManuscript(byte code)
    {
        if (Battle == null) return;
        InventoryWindow ??= new OriginalInventoryWindow();
        Manuscript ??= new OriginalManuscriptWindow(InventoryWindow.Ds, () => Hud.QueueRedraw());
        PendingOrder = 0; Manuscript.Open(code); Hud.QueueRedraw();
    }
    /// <summary>12880 of E559 with the words the poll of this pass left in the segment. It stands after 486D and E08B of <see cref="OriginalInventoryWindow.Pass"/>: with L3[0] = 31h 486D does not read the
    /// mouse and calls 5572 (ret), so only the pass that closes the window differs, and there the click belongs to the window.</summary>
    private void ManuscriptPass()
    {
        if (!ManuscriptOpen) return;
        var ds = InventoryWindow!.Ds;
        Manuscript!.Pass(HeldKey, ds[0x194b], ds[0x19e7], BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan(0x1951)));
    }
}

public partial class OriginalHud
{
    private readonly Dictionary<int, Texture2D> _manuscript = [];
    /// <summary>677F and E28F: the black field of the map window and the parts of the scroll clipped to it (WORK.SPR 388..399, the table +10 = 8 changes no colour). ADAPTER: the 448 pixels of the original
    /// stand in the middle of a wider map window, like the messages.</summary>
    private void DrawManuscript()
    {
        DrawRect(MapRect, Colors.Black);
        float middle = MathF.Floor(Shift / 2);
        foreach (var w in Game.ManuscriptTiles())
        {
            if (OriginalGroupPanel.Visible(w) is not { } r) continue;
            int frame = BinaryPrimitives.ReadUInt16LittleEndian(w.AsSpan(0x15));
            if (!_manuscript.TryGetValue(frame, out var picture)) _manuscript[frame] = picture = GD.Load<Texture2D>($"res://assets/imported/work_large/{frame}.png");
            DrawTextureRectRegion(picture, new Rect2(r.X + middle, r.Y, r.Width, r.Height), new Rect2(r.SourceX, r.SourceY, r.Width, r.Height));
        }
    }
}

public partial class Skirmish
{
    /// <summary>5593 from the pickup 12462 (12491): the player took an item into a slot. The scene opens the window.</summary>
    public event Action? ItemWindowRequested;
    internal void RequestItemWindow() => ItemWindowRequested?.Invoke();

    /// <summary>124FD with the request of the window (<see cref="OriginalInventory.Apply"/>): the handler AH = 3 of the item, the sight ball over the fog, the manuscript.
    /// The manuscript is only a window of the scene (<see cref="ManuscriptRequested"/>).</summary>
    public void ApplyItem(OriginalInventory.UseRequest use)
    {
        LogOrder("UseItem", null, use.Code, use.Owner, use.Slot, use.X, use.Y, (int)use.Reference);
        OriginalInventory.Apply(ItemRules, ItemWorld, use, FogMap, (byte)Map.Width, (byte)Map.Height, _ => ManuscriptRequested?.Invoke(use.Code));
    }
    /// <summary>11EFF with AH = 3: the player reads the manuscript of this code (4, 18h..1Eh).</summary>
    public event Action<byte>? ManuscriptRequested;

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
