using System.Buffers.Binary;

namespace Northwind;

/// <summary>Map pointer events from 4965 to the selection and tool dispatch boundaries.</summary>
public sealed class OriginalPointerCommands
{
    public byte Mode { get; private set; }
    public byte DragState { get; private set; }
    private int anchorX, anchorY;
    public byte PendingGroup { get; private set; }

    // Mirror the queue shared by 4F1C (remove the old warning) and EDD5.
    public static int AttackOrder(byte[] ds, OriginalDiplomacyRules rules, DiplomacyState state, uint parameter)
    {
        byte player = ds[0x1972];
        int queue = 0x9ae + 245*player;
        for (int slot = 0; slot < 8; slot++)
            state.Queue[player, slot].Encode().CopyTo(ds, queue + 14*slot);
        return AttackOrder(ds, message =>
        {
            if ((byte)message == 0x93)
                for (int slot = 0; slot < 8; slot++)
                    state.Queue[player, slot].Type = ds[queue + 14*slot];
            rules.Send(state, (byte)message, (byte)(message >> 8), player, 0, parameter);
            for (int p = 0; p < state.Count; p++)
                for (int slot = 0; slot < 8; slot++)
                    state.Queue[p, slot].Encode().CopyTo(ds, 0x9ae + 245*p + 14*slot);
        });
    }

    // Mode zero, no drag or hotkey. Process one right-button press or release.
    public static int PollContextOrder(byte[] ds, uint buttons, ushort x, ushort y, Action<ushort> send)
    {
        var hover = Poll(ds, buttons, x, y);
        if (hover.Buttons is not (5 or 17) || ds[2] != 0)
            throw new ArgumentException("Expected a right-button event on the map", nameof(buttons));
        uint Read(int at) => BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan(at));
        if (BinaryPrimitives.ReadUInt16LittleEndian(ds) == 0x28) ds[0] = 0;
        var cursor = Idle(new Cursor(ds[3], Read(0x1946), Read(0x1965), 0), hover.Address, ds[13], hover.Buttons);
        ds[3] = cursor.Delay;
        BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(0x1946), cursor.Frames);
        BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(0x1965), cursor.Hotspot);
        return ContextOrder(ds, send);
    }

    // 4A6E dispatches the right button directly without changing mode +2.
    public static int ContextOrder(byte[] ds, Action<ushort> send)
    {
        uint Read(int at) => BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan(at));
        if (ds[4] is not (5 or 17)) throw new ArgumentOutOfRangeException(nameof(ds));
        Target? target = null;
        uint terrain = 0;
        if (Read(5) != 0)
            target = new Target(Read((int)Read(9) + 64), ds[13]);
        else if (ds[0x199e] != 0 && ds[0x19a2] == 4)
        {
            int cell = (byte)(Read(0x1955) >> 5) + (byte)(Read(0x1959) >> 5) * ds[0x18de];
            ushort tile = BinaryPrimitives.ReadUInt16LittleEndian(ds.AsSpan((int)Read(0x18ee) + 4*cell));
            terrain = Read((int)Read(0x18fe) + 8*tile);
        }
        Tool tool = Choose(ds[4], target, terrain, ds);
        ds[4] = tool.Buttons;
        ds[0x19c0] = tool.Slot;
        return tool.Handler switch
        {
            0x4d50 => MovementOrder(ds, 1),
            0x50f4 => MovementOrder(ds, 4),
            0x52a6 => ObjectOrder(ds, 6),
            0x53d3 => ObjectOrder(ds, 8),
            0x4e40 => AttackOrder(ds, send),
            _ => 0
        };
    }

    // 4E40. The flat DS stores the absolute target at LE:3 +0E.
    public static int AttackOrder(byte[] ds, Action<ushort> send)
    {
        uint Read(int at) => BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan(at));
        bool grouped = ds[0x1c89] != 0;
        int obj = (int)Read(5);
        byte player = ds[0x1972], group = ds[0x1c87], kind = ds[13];
        if ((ds[4] & 1) != 0)
        {
            bool valid = obj != 0 && obj != Read(0x1969) && (kind & 8) == 0 &&
                !(grouped && ds[obj+3] == player && ds[obj+27] == group);
            int icon = !valid ? 0x6d0064 : (kind & 3) == 3 ? 0x77006e : 0x810078;
            BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(0x1946), icon);
            BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(0x1965), 0xf000f);
            if (valid && (ds[4] & 8) != 0)
            {
                if ((kind & 3) == 2 && Read(14) != obj)
                {
                    BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(14), obj);
                    OriginalAiPlans.Consume(ds.AsSpan(0x97a + 245*player, 245), 0x93, player);
                    send((ushort)((player << 8) | 0x93));
                    if (CancelRequested(ds)) FinishMapOrder(ds, grouped);
                    return 4;
                }
                if ((kind & 3) == 2)
                {
                    send((ushort)((ds[obj+3] << 8) | 5));
                    obj = (int)Read(5);
                }
                var tool = new Tool(ds[4], ds[0x19c0], 0x4e40);
                var pos = new Cell((byte)(Read(obj+4) >> 5), (byte)(Read(obj+8) >> 5));
                var target = new Destination((uint)obj - Read(0x6aa), pos);
                if (grouped)
                    TryCommitSquadOrder(tool, ds.AsSpan((int)Read(0xed20), 0x1a35), group, default, target,
                        new Cell(ds[0x18de], ds[0x18e2]));
                else
                    CommitOrder(tool, ds.AsSpan((int)Read(0x1969)), false, default, target, default);
                FinishMapOrder(ds, grouped);
                return 4;
            }
        }
        if (CancelRequested(ds)) FinishMapOrder(ds, grouped);
        return 0;
    }

    private static bool CancelRequested(byte[] ds) =>
        BinaryPrimitives.ReadUInt16LittleEndian(ds.AsSpan(0x1c35)) == 1 || (ds[4] & 16) != 0;

    // 4D50 and 50F4 use the map coordinates, unlike 520B's placement preview.
    public static int MovementOrder(byte[] ds) => MovementOrder(ds, ds[2]);

    private static int MovementOrder(byte[] ds, byte mode)
    {
        uint Read(int at) => BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan(at));
        if (mode is not (1 or 4)) throw new ArgumentOutOfRangeException(nameof(ds));
        bool grouped = ds[0x1c89] != 0;
        if ((ds[4] & 1) != 0)
        {
            int icon = mode == 4 ? 0x9b0094 : ds[0x1c35] == 0x1d ? 0x1d0000 : 0x93008a;
            BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(0x1946), icon);
            BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(0x1965), 0xf000f);
            if ((ds[4] & 8) != 0)
            {
                var tool = new Tool(ds[4], ds[0x19c0], MapHandlers[mode]);
                var cursor = new Cell((byte)(Read(0x1955) >> 5), (byte)(Read(0x1959) >> 5));
                var dimensions = new Cell(ds[0x18de], ds[0x18e2]);
                if (grouped)
                    TryCommitSquadOrder(tool, ds.AsSpan((int)Read(0xed20), 0x1a35), ds[0x1c87], cursor, default, dimensions);
                else
                    CommitOrder(tool, ds.AsSpan((int)Read(0x1969)), false, cursor, default, dimensions);
                FinishMapOrder(ds, grouped);
                return 4;
            }
        }
        if (CancelRequested(ds))
            FinishMapOrder(ds, grouped);
        return 0;
    }

    // 55E0 keeps EDI and 5679 keeps CX across the sound call. The callback
    // receives the item entry offset and AH after 124FD has written the target.
    public static int ItemOrder(byte[] ds, ushort cx, uint edi, Action<int, byte> invoke)
    {
        uint Read(int at) => BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan(at));
        if (ds[2] is not (12 or 13)) throw new ArgumentOutOfRangeException(nameof(ds));
        bool cell = ds[2] == 12;
        byte item = ds[0x4190];
        bool found = ds.AsSpan(0x97a + 245*ds[0x1972] + 0xcd, 20).Contains(item);
        if ((ds[4] & 1) != 0)
        {
            if (!cell) edi = Read(5);
            bool valid = cell || (edi != 0 && (ds[13] & 8) == 0);
            int cursor = cell ? 0x93008a : valid ? 0x77006e : 0x6d0064;
            BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(0x1946), cursor);
            BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(0x1965), 0xf000f);
            if (valid && (ds[4] & 8) != 0)
            {
                if (found)
                {
                    int entry = 0x4191 + 25*item;
                    ds[entry+15] = (byte)(cell ? Read(0x1955) >> 5 : cx);
                    ds[entry+16] = (byte)(cell ? Read(0x1959) >> 5 : (uint)cx >> 8);
                    BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(entry+17), unchecked(edi - Read(0x6aa)));
                    invoke(entry, 3);
                }
                FinishMapOrder(ds, ds[0x1c89] != 0);
                return 4;
            }
        }
        if ((cell && !found) || CancelRequested(ds))
            FinishMapOrder(ds, ds[0x1c89] != 0);
        return 0;
    }
    // 52A6, 53A8 and 53D3 after MapHover. Return the requested sound.
    public static int ObjectOrder(byte[] ds) => ObjectOrder(ds, ds[2]);

    private static int ObjectOrder(byte[] ds, byte mode)
    {
        uint Read(int at) => BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan(at));
        if (mode is < 6 or > 8) throw new ArgumentOutOfRangeException(nameof(ds));
        bool grouped = ds[0x1c89] != 0;
        if (mode != 7 && (ds[4] & 1) != 0)
        {
            uint obj = Read(5);
            bool valid = obj != 0 && (mode == 6
                ? (ds[13] & 16) != 0 && (ds[13] & 3) != 2
                : (ds[(int)Read(9) + 0x41] & 15) == 4);
            BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(0x1946), valid ? 0x2c0023 : 0x36002d);
            BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(0x1965), 0xf000f);
            if (valid && (ds[4] & 8) != 0)
            {
                var tool = new Tool(ds[4], ds[0x19c0], MapHandlers[mode]);
                var target = new Destination(obj - Read(0x6aa), default);
                if (grouped)
                    TryCommitSquadOrder(tool, ds.AsSpan((int)Read(0xed20), 0x1a35), ds[0x1c87], default, target, default);
                else
                    CommitOrder(tool, ds.AsSpan((int)Read(0x1969)), false, default, target, default);
                FinishMapOrder(ds, grouped);
                return 4;
            }
        }
        if (CancelRequested(ds))
            FinishMapOrder(ds, grouped);
        return 0;
    }


    // 5580 returns to 538D only after 500D consumes or cancels the order.
    public static int PointOrder(byte[] ds, Action<int> openWidgets)
    {
        bool reopen = ds[2] == 10;
        int sound = ApplyPointOrder(ds);
        if (reopen && ds[2] != 10) ReturnToToolSeven(ds, openWidgets);
        return sound;
    }

    private static void ReturnToToolSeven(byte[] ds, Action<int> openWidgets)
    {
        ds[2] = 7;
        ds[18] = 0;
        openWidgets(0x1d1);
    }

    // 500D. Return the sound request, zero when no order was issued.
    private static int ApplyPointOrder(byte[] ds)
    {
        int Read(int at) => BinaryPrimitives.ReadInt32LittleEndian(ds.AsSpan(at));
        void Put(int at, int value) => BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(at), value);
        if ((ds[4] & 1) != 0)
        {
            bool valid = ds[0x27f4] != 0;
            bool cellOrder = ds[2] == 5;
            Put(0x1946, valid != cellOrder ? 0x400037 : 0x2c0023);
            Put(0x1965, 0xf000f);
            if (valid && (ds[4] & 8) != 0)
            {
                int obj = Read(0x1969);
                bool ready = true;
                if (cellOrder)
                {
                    // 520B writes just the low byte of each tile index.
                    ds[obj + 0x32] = (byte)((uint)Read(0x4f8) >> 5);
                    ds[obj + 0x33] = (byte)((uint)Read(0x4fc) >> 5);
                }
                else
                {
                    // Only X marks a stored first point, even if Y is nonzero.
                    bool first = Read(0x4f0) == 0;
                    if (first) ds.AsSpan(0x4f8, 8).CopyTo(ds.AsSpan(0x4f0));
                    ready = !first || (ds[Read(0x2849) + 0x40] & 128) == 0;
                    if (ready)
                        for (int i = 0; i < 4; i++)
                            ds.AsSpan(0x4f0 + 4*i, 2).CopyTo(ds.AsSpan(obj + 0x29 + 2*i));
                }
                if (ready)
                {
                    ds[obj + 20] = (byte)((ds[obj + 20] & 7) | ds[0x19c0]);
                    FinishMapOrder(ds, ds[0x1c89] != 0);
                    return cellOrder ? 0 : 6;
                }
            }
        }
        if (CancelRequested(ds))
            FinishMapOrder(ds, ds[0x1c89] != 0);
        return 0;
    }

    public readonly record struct MapEvent(uint X, uint Y, uint CursorX, uint CursorY, byte Buttons, uint Address, Target? Object);

    // 11538 then 486D..4929 in a flat DS image, before dispatch to the selected tool.
    public static MapEvent Poll(byte[] ds, uint buttons, ushort x, ushort y)
    {
        OriginalDefeatInput.Poll(ds, buttons, x, y);
        return MapHover(ds);
    }

    // 486D..4929 reads the stored mouse position, before the indirect tool call.
    public static MapEvent MapHover(byte[] ds)
    {
        uint edi = 0;
        return MapHover(ds, ref edi);
    }

    // 486D through the item dispatch at 4930. 5679 can only issue an
    // order after 48EF has replaced ECX with the target classification.
    public static int HoverItemOrder(byte[] ds, uint edi, Action<int, byte> invoke)
    {
        MapHover(ds, ref edi);
        return ItemOrder(ds, ds[13], edi, invoke);
    }

    private static MapEvent MapHover(byte[] ds, ref uint edi)
    {
        uint Read(int p) => BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan(p));
        uint x = Read(0x194d), y = Read(0x1951);
        ds.AsSpan(4, 5).Clear();
        var result = new MapEvent(Read(0x1955), Read(0x1959), Read(0x195d), Read(0x1961), 0, 0, null);
        if (ds[0] is not (0 or 0x28)) return result;
        ds[4] = (byte)(((ds[0x194b] << 2) | ds[0x193a]) << 1);
        if (x is < 16 or >= 464 || y is < 16 or >= 464) return result with { Buttons = ds[4] };
        ds[4] |= 1;
        result = result with { Buttons = ds[4] };
        int cell = (int)((x-16) >> 5) + (int)Read(0x1906)
            + (byte)(((y-16) >> 5) + Read(0x190a)) * ds[0x18de];
        return PickCell(ds, cell, result, false, ref edi);
    }

    // LE:3 +14h. Index 9 points at a bare RET.
    public static ReadOnlySpan<uint> MapHandlers =>
        [0x4965, 0x4d50, 0x4e40, 0x500d, 0x50f4, 0x520b, 0x52a6,
         0x53a8, 0x53d3, 0x5572, 0x5580, 0x55b5, 0x55e0, 0x5679];

    // 4930 after MapHover. Idle, in-map actions and hotkeys are handled elsewhere.
    // On return to tool 7 the caller runs DEE4 with the supplied widget template.
    public static bool CancelOutsideMap(byte[] ds, Action<int> openWidgets)
    {
        if ((ds[4] & 1) != 0 || ds[2] >= MapHandlers.Length) return false;
        uint handler = MapHandlers[ds[2]];
        if (handler is 0x4965 or 0x5572) return false;
        bool cancel = BinaryPrimitives.ReadUInt16LittleEndian(ds.AsSpan(0x1c35)) == 1 ||
            (ds[4] & 0x10) != 0;
        // Only 55E0 branches on the result of the 20-slot search at 124D8.
        if (handler == 0x55e0 && ds.AsSpan(0x97a + 245*ds[0x1972] + 0xcd, 20).IndexOf(ds[0x4190]) < 0)
            cancel = true;
        if (!cancel) return false;
        FinishMapOrder(ds, ds[0x1c89] != 0);
        if (handler == 0x5580) ReturnToToolSeven(ds, openWidgets);
        return true;
    }

    // 4580 through RET. The disabled branch bypasses both hover and dispatch.
    public static void ProcessMinimap(byte[] ds)
    {
        if (ds[0x1c60] == 0) return;
        UpdateMinimapHover(ds);
        DispatchMinimap(ds);
    }

    // 4580..4658. A miss retains the previous pointers. The enabled path
    // clears only the minimap button byte before testing the active widget.
    public static void UpdateMinimapHover(byte[] ds)
    {
        uint Read(int p) => BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan(p));
        if (ds[0x1c60] == 0) return;
        ds[0x13] = 0;
        if (ds[0] is not (0 or 0x2a)) return;
        ds[0x13] = (byte)(((ds[0x194b] << 2) | ds[0x193a]) << 1);
        uint x = unchecked(Read(0x194d) - Read(0x1c58));
        uint y = unchecked(Read(0x1951) - Read(0x1c5c));
        if (x >= Read(0x18de) || y >= Read(0x18e2)) return;
        ds[0x13] |= 1;
        uint edi = 0;
        PickCell(ds, (int)x + (byte)y * ds[0x18de], default, true, ref edi);
    }

    // 4972 and 49EC..4A27, for the idle tool with no active selection rectangle.
    // The caller supplies panel rendering, command initialization and sound.
    public static bool FocusLeader(byte[] ds, Action showIndividualPanel, Action<byte> playSound)
    {
        uint Read(int p) => BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan(p));
        if (ds[0x1c86] == 2) return false;
        if (BinaryPrimitives.ReadUInt16LittleEndian(ds) == 0x28) ds[0] = ds[1] = 0;
        if (ds[0] != 0 || BinaryPrimitives.ReadUInt16LittleEndian(ds.AsSpan(0x1c35)) != 0x39) return false;
        uint leader = Read(0x1974);
        if (leader == 0 || leader == Read(0x1969)) return false;
        CenterView(ds, Read((int)leader+4) >> 5, Read((int)leader+8) >> 5);
        BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(0x1969), leader);
        ds.AsSpan(0x1978, 72).Clear();
        ds[0x1c89] = 0;
        ds[0x1a1b] = 1;
        showIndividualPanel();
        playSound(4);
        return true;
    }

    internal static void CenterView(byte[] ds, uint x, uint y)
    {
        uint Read(int p) => BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan(p));
        void Put(int p, uint value) => BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(p), value);
        // A320. Invalidate the 14x14 view only when its origin changes.
        uint left = Math.Min(x < 7 ? 0u : x-7, unchecked(Read(0x18de)-14));
        uint top = Math.Min(y < 7 ? 0u : y-7, unchecked(Read(0x18e2)-14));
        if (Read(0x1906) == left && Read(0x190a) == top) return;
        Put(0x1906, left);
        Put(0x190a, top);
        Put(0x190e, left << 5);
        Put(0x1912, top << 5);
        ds.AsSpan(0x33c, 196*4).Fill(255);
    }

    // 4658. Returns false for modes outside 0..2.
    public static bool DispatchMinimap(byte[] ds)
    {
        uint Read(int p) => BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan(p));
        void Put(int p, uint value) => BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(p), value);
        if (ds[18] > 2) return false;
        if (ds[18] == 2)
        {
            MinimapTarget(ds);
            return true;
        }
        if ((ds[19] & 1) == 0) return true;
        uint x = unchecked(Read(0x194d) - Read(0x1c58));
        uint y = unchecked(Read(0x1951) - Read(0x1c5c));
        Put(0x1965, 0xf000f);
        if (ds[18] == 0)
        {
            Put(0x1946, 0x400037);
            if (ds[19] is not (0x11 or 5))
            {
                if ((ds[19] & 2) == 0) return true;
                CenterView(ds, x, y);
                return true;
            }
            ds[19] = (byte)(((ds[19] >> 1) & 10) | 1);
            if (ds[0x1986] == 0 || ds[0x198a] != 1) return true;
            ds[0x19c0] = 0x48;
        }
        Put(0x1946, 0x93008a);
        if ((ds[19] & 8) == 0) return true;
        var cursor = new Cell((byte)x, (byte)y);
        var tool = new Tool(ds[19], ds[0x19c0], 0x4d50);
        bool grouped = ds[0x1c89] != 0;
        if (grouped)
            TryCommitSquadOrder(tool, ds.AsSpan((int)Read(0xed20), 0x1a35), ds[0x1c87], cursor, default, default);
        else
            CommitOrder(tool, ds.AsSpan((int)Read(0x1969), 64), false, cursor, default, default);
        FinishMapOrder(ds, grouped);
        return true;
    }

    // 478D. A target click orders one object or all eligible members via B851.
    private static void MinimapTarget(byte[] ds)
    {
        uint Read(int at) => BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan(at));
        void Put(int at, uint value) => BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(at), value);
        if ((ds[19] & 1) == 0) return;
        Put(0x1946, 0x6d0064);
        Put(0x1965, 0xf000f);
        int target = (int)Read(5), selected = (int)Read(0x1969);
        if (target == 0 || (ds[13] & 8) != 0 || target == selected) return;
        bool grouped = ds[0x1c89] != 0;
        byte player = ds[0x1972], group = ds[0x1c87];
        if (grouped && ds[target+3] == player && ds[target+27] == group) return;
        Put(0x1946, (ds[13] & 3) == 3 ? 0x77006eu : 0x810078u);
        if ((ds[19] & 8) == 0) return;
        uint pool = Read(0x6aa);
        AssignOrder(ds, grouped, unchecked((uint)target-pool));
        FinishMapOrder(ds, grouped);
    }

    // 6186..6266. Only the activation and command state of mode-zero buttons.
    public static bool ActivateDirectOrder(byte[] ds, Span<byte> widget)
    {
        int slot = widget[2];
        if (widget[26] != 0 || slot >= 6) return false;
        int command = 0x1978+12*slot;
        if (ds[command+6] != 0) return false;
        if (ds.AsSpan(command+9, 2).SequenceEqual(ds.AsSpan(0x1c35, 2))) widget[3] = 3;
        if (widget[3] != 3) return false;
        ds[0x19c0] = OriginalOrderDispatchRules.Activate(widget, 0).QueuedCommand;
        bool grouped = ds[0x1c89] != 0;
        FinishMapOrder(ds, grouped);
        AssignOrder(ds, grouped, null);
        return true;
    }

    // B851 supplies an object offset. B8A2 preserves the existing parameter.
    private static void AssignOrder(byte[] ds, bool grouped, uint? parameter)
    {
        uint Read(int at) => BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan(at));
        uint pool = Read(0x6aa);
        byte player = ds[0x1972], group = ds[0x1c87];
        byte slot = ds[0x19c0];
        void Assign(int obj)
        {
            if (parameter.HasValue)
                BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(obj+28), parameter.Value);
            ds[obj+20] = (byte)((ds[obj+20] & 7) | slot);
        }
        if (!grouped) Assign((int)Read(0x1969));
        else
        {
            int participant = 245*player;
            uint end = pool+Read(0x983+participant);
            uint member = pool+Read(0x988+participant);
            int mask = 1 << ((slot >> 3) & 7);
            int remaining = ds.Length;
            while (member != end)
            {
                if (--remaining < 0) throw new System.IO.InvalidDataException("Cyclic participant chain");
                int obj = (int)member;
                if (ds[obj+27] == group && (ds[obj+15] & mask) != 0) Assign(obj);
                member = unchecked(member+Read(obj+16));
            }
        }
    }

    private static void FinishMapOrder(byte[] ds, bool grouped)
    {
        // 4938 also consumes a command when its squad no longer exists.
        ds[0x19c2] = 1;
        ds[2] = ds[3] = ds[18] = 0;
        if (grouped) ds[0x1a1b] = 0;
    }

    private static MapEvent PickCell(byte[] ds, int cell, MapEvent result, bool minimap, ref uint edi)
    {
        uint Read(int p) => BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan(p));
        int player = ds[0x1972];
        if ((ds[Read(0x18da)+cell] & (1 << player)) != 0) return result;
        uint offset = 0;
        for (int layer = 2; layer >= 0 && offset == 0; layer--)
            offset = Read((int)Read(0x18ce+4*layer) + cell*4);
        if (offset == 0) return result;
        int obj = (int)(Read(0x6aa)+offset);
        int template = (int)Read(0x6ce+86*ds[obj]) + 171*ds[obj+14];
        // 6885 sets EDI even if the template is subsequently rejected.
        edi = (uint)template;
        uint flags = Read(template+64);
        if ((flags & 0x8000) != 0 || (!minimap && unchecked((sbyte)ds[obj+25]) <= 0)) return result;
        int owner = ds[obj+3];
        int kind = 1 + (int)((flags & 4) | ((flags & 0x18000) >> 12));
        if (owner != player)
        {
            ushort tile = BinaryPrimitives.ReadUInt16LittleEndian(ds.AsSpan((int)Read(0x18ee)+cell*4));
            if ((ds[Read(0x18fe)+8*tile] & 7) == 1 || (ds[obj+32] & ds[0x1ca8]) == 0) return result;
            if (owner != ds[0x1971] && (!minimap || (flags & 0x20020) != 0x20020))
                kind += 1 + ((ds[0x98c+245*player+owner/8] >> (owner%8)) & 1);
        }
        BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(5), obj);
        BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(9), template);
        ds[13] = (byte)kind;
        return result with { Address = (uint)obj, Object = new(flags, (byte)kind) };
    }


    public readonly record struct Selection(uint Individual, byte Group, byte WidgetCount, uint WidgetMember);

    // 4B79..4C45. Member addresses are relative to the pool, in participant chain order.
    public static Selection Finish(int hits, byte group, byte[] settlement,
        IEnumerable<(uint Offset, byte[] Record)> chain, Selection current,
        Func<byte[], byte[]>? template = null)
    {
        if (hits < 2)
        {
            if (hits == 1)
            {
                var member = chain.First(m => m.Record[0x1b] == group);
                member.Record[0x1b] = 0;
                current = current with { Individual = member.Offset };
            }
            OriginalAiSquads.Remove(settlement, group);
            OriginalAiSquads.Release(settlement, group);
            return current;
        }
        // 205FB counts linked members, not grid hits. Some earlier oracles stop
        // before the census and provide no templates.
        if (template != null)
        {
            int at = OriginalAiSquads.Find(settlement, group);
            if (at < 0) throw new InvalidOperationException("Missing selection squad");
            var squad = settlement.AsSpan(at, OriginalAiSquads.Size);
            OriginalAiSquads.Census(squad, chain.Select(m => (m.Record, template(m.Record))));
            squad[2] = squad[4] = squad[5] = 0; // 1F3E9 with BL=0
        }
        current = current with { Group = group, Individual = 0 }; // 6ACD clears 1969
        if (current.WidgetCount >= 15) return current;
        return current with
        {
            WidgetCount = (byte)(current.WidgetCount + 1),
            WidgetMember = chain.First(m => m.Record[0x1b] == group).Offset
        };
    }
    public readonly record struct Target(uint Flags, byte Kind);
    public readonly record struct Tool(byte Buttons, byte Slot, uint Handler);

    public readonly record struct Cursor(byte Delay, uint Frames, uint Hotspot, uint Selected);

    // 4985..49EC and 4AC8..4B02, idle map, no hotkey or right button.
    public static Cursor Idle(Cursor current, uint target, byte kind, byte buttons)
    {
        byte delay = unchecked((byte)(current.Delay - 1));
        bool visible = target != 0 && (kind & 4) == 0;
        if (delay < 128) current = current with { Delay = delay };
        else if (visible)
        {
            uint frames = (kind & 3) switch { 1 => 0x400037u, 2 => 0x54004bu, _ => 0x4a0041u };
            current = current with { Frames = frames, Hotspot = 0xf000f };
        }
        return visible && (buttons & 8) != 0 ? current with { Selected = target } : current;
    }

    // 4C46: the command table contains handlers, not a fixed meaning for each target.
    public static Tool Choose(byte buttons, Target? target, uint terrain, ReadOnlySpan<byte> ds)
    {
        byte next = (byte)(((buttons >> 1) & 10) | 1);
        if (target is not Target obj)
        {
            if (ds[0x199e] != 0 && ds[0x19a2] == 4 && OriginalForestryRules.TerrainCode(terrain) == 1)
                return new(next, 0x58, 0x50f4);
            if (ds[0x1986] != 0 && ds[0x198a] == 1) return new(next, 0x48, 0x4d50);
        }
        else
        {
            if ((obj.Flags & 0xf00) == 0x400 && ds[0x19aa] != 0 && ds[0x19ae] == 8)
                return new(next, 0x60, 0x53d3);
            if ((obj.Kind & 16) != 0 && ds[0x199e] != 0 && ds[0x19a2] == 6)
                return new(next, 0x58, 0x52a6);
            if (ds[0x1992] != 0 && ds[0x1996] == 2) return new(next, 0x50, 0x4e40);
        }
        return new(next, ds[0x19c0], 0);
    }

    /// <summary>4965, 4B03, 4B12. Returns the B616 count before 4B79 handles zero, one or many hits.</summary>
    public int? Drag(int x, int y, byte buttons, byte[] settlement, IEnumerable<byte[]> chain,
        Func<int,int,int,uint> occupant, Func<uint,byte[]> record, Func<byte,byte,uint> flags)
    {
        if (DragState != 2)
        {
            if (Mode == 0x28) Mode = 0;
            if (buttons != 3) { DragState = 0; return null; }
            if (DragState == 0)
            {
                anchorX = x;
                anchorY = y;
                DragState = 1;
                return null;
            }
            if (x == anchorX && y == anchorY) { DragState = 0; return null; }
            Mode = 0x28;
            DragState = 2;
        }
        if ((buttons & 2) != 0) return null;
        DragState = 0;
        return SelectRectangle(Math.Min(anchorX,x)>>5, Math.Min(anchorY,y)>>5,
            Math.Max(anchorX,x)>>5, Math.Max(anchorY,y)>>5, settlement, chain, occupant, record, flags);
    }

    // 4A2C..4A69. Enter uses the inclusive 14x14 view, even without a drag.
    public int? SelectViewport(byte left, byte top, byte[] settlement, IEnumerable<byte[]> chain,
        Func<int,int,int,uint> occupant, Func<uint,byte[]> record, Func<byte,byte,uint> flags) =>
        SelectRectangle(left, top, left+13, top+13, settlement, chain, occupant, record, flags);

    /// <summary>4B2F..4B74: a new squad (200B5) and B616 over the cells of the box; <see cref="PendingGroup"/> is its number.</summary>
    public int? SelectRectangle(int left, int top, int right, int bottom, byte[] settlement,
        IEnumerable<byte[]> chain, Func<int,int,int,uint> occupant, Func<uint,byte[]> record,
        Func<byte,byte,uint> flags)
    {
        int group = OriginalAiSquads.Create(settlement, chain);
        if (group < 0) return null;
        PendingGroup = settlement[group+1];
        int hits = 0;
        for (int row = top; row <= bottom; row++)
        for (int col = left; col <= right; col++)
        for (int layer = 2; layer >= 0; layer--)
        {
            uint offset = occupant(layer,col,row);
            if (offset == 0) continue;
            var r = record(offset);
            if (r[3] != settlement[group] || (flags(r[0],r[14]) & 12) != 0 || r[15] == 0) continue;
            r[27] = settlement[group+1];
            hits++;
        }
        return hits;
    }

    public uint PreviousTarget { get; private set; }
    public void BeginAttack() => PreviousTarget = 0; // 4E27

    // 4E40 after a map click. Offsets are relative to the current pool.
    public bool ConfirmAttack(uint offset, uint selected, byte kind, byte owner, byte player,
        byte memberGroup, byte selectedGroup, Span<byte> participant, out ushort? message)
    {
        message = null;
        if (offset == 0 || offset == selected || (kind & 8) != 0) return false;
        if (selectedGroup != 0 && owner == player && memberGroup == selectedGroup) return false;
        if ((kind & 3) != 2) return true;
        if (PreviousTarget == offset)
        {
            message = (ushort)((owner << 8) | 5);
            return true;
        }
        PreviousTarget = offset;
        OriginalAiPlans.Consume(participant, 0x93, player);
        message = (ushort)((player << 8) | 0x93);
        return false;
    }

    public readonly record struct Cell(byte X, byte Y);
    public readonly record struct Destination(uint Offset, Cell Position);
    // 4761 and 4DE0 share the same lookup and movement writes. The other
    // confirmed group orders also leave through 4938 when 20232 sets ZF.
    public static bool TryCommitSquadOrder(Tool tool, Span<byte> participant, byte group,
        Cell cursor, Destination target, Cell dimensions)
    {
        int at = OriginalAiSquads.Find(participant, group);
        if (at < 0) return false;
        CommitOrder(tool, participant.Slice(at, OriginalAiSquads.Size), true, cursor, target, dimensions);
        return true;
    }


    // After the target checks and confirmation, immediately before 4938.
    // Pass the record returned by 20232 for a group and the selected object otherwise.
    public static void CommitOrder(Tool tool, Span<byte> record, bool grouped, Cell cursor,
        Destination target, Cell dimensions)
    {
        if ((tool.Buttons & 9) != 9 || tool.Handler is not (0x4d50 or 0x50f4 or 0x4e40 or 0x52a6 or 0x53d3))
            throw new ArgumentException("Expected a confirmed map order", nameof(tool));
        if (!grouped)
        {
            if (tool.Handler is 0x4d50 or 0x50f4)
            {
                int p = tool.Handler == 0x4d50 ? 0x22 : 0x32;
                record[p] = cursor.X;
                record[p+1] = cursor.Y;
            }
            else BinaryPrimitives.WriteUInt32LittleEndian(record[0x1c..], target.Offset);
            record[0x14] = (byte)((record[0x14] & 7) | tool.Slot);
            return;
        }

        record[5] = 0;
        switch (tool.Handler)
        {
            case 0x4d50: // 1F464
                record[2] = 1;
                record[4] = 0x80;
                record[13] = cursor.X;
                record[14] = cursor.Y;
                break;
            case 0x50f4: // 1F62B
                record[2] = 9;
                record[5] = 1;
                record.Slice(15, 4).Clear();
                record[0x1f] = 0;
                record[0x4b] = 2;
                Area(record[0x4d..], cursor, dimensions);
                break;
            case 0x4e40: // 1F306
                record[2] = 2;
                record[4] = 0x80;
                Area(record[0x13..], target.Position, dimensions);
                break;
            case 0x52a6: // 1FB9C
            case 0x53d3: // 1F71A
                record[2] = tool.Handler == 0x52a6 ? (byte)5 : (byte)10;
                if (tool.Handler == 0x52a6) record[4] = 0x96;
                BinaryPrimitives.WriteUInt32LittleEndian(record[15..], target.Offset);
                break;
        }
    }

    // 219C3 with DX = 0A0Ah, inclusive end coordinates and byte overflow.
    private static void Area(Span<byte> area, Cell center, Cell dimensions)
    {
        area[0] = (byte)Math.Max(0, center.X - 5);
        area[1] = (byte)Math.Max(0, center.Y - 5);
        area[2] = unchecked((byte)(Math.Min(dimensions.X, (center.X + 5) & 255) - 1));
        area[3] = unchecked((byte)(Math.Min(dimensions.Y, (center.Y + 5) & 255) - 1));
    }
}
