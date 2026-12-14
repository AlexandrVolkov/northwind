using System;
using System.Text.Json;
using static System.Buffers.Binary.BinaryPrimitives;
namespace Northwind;

/// <summary>Window 30h, item tool selection and the pre-transfer step of D1BA.</summary>
public sealed class OriginalInventory
{
    private readonly byte[] _panel, _item;
    /// <summary>The panel LE:3 4677 and the row template 4695 (data/inventory_widgets.json).</summary>
    public byte[] Panel => _panel; public byte[] Item => _item;
    public byte[] Hint { get; }
    private readonly List<OriginalItem> _items;
    public OriginalInventory()
    {
        using var data = GameData.Read<JsonDocument>("res://data/inventory_widgets.json");
        byte[] Row(string name) => Convert.FromHexString(data.RootElement.GetProperty("widgets")
            .GetProperty(name).GetProperty("raw_hex").GetString()!);
        _panel = Row("panel"); _item = Row("item"); Hint = Row("hint");
        _items = GameData.Read<OriginalItemData>("res://data/original_items.json").Items;
    }

    public OriginalItemRules NewRules() => new(code => _items[code].Handler,
        code => Convert.FromHexString(_items[code].StaticHex));

    public byte[] Open(ReadOnlySpan<byte> inventory, Action<byte> sound)
    {
        inventory = inventory[..20];
        int count = 0;
        foreach (byte code in inventory) if (code != 0) count++;
        var rows = new byte[30*(count+1)];
        _panel.CopyTo(rows, 0);
        int y = 224-27*count;
        WriteInt16LittleEndian(rows.AsSpan(26), (short)y);
        rows[28] = (byte)count;
        int p = 30;
        for (int j = 19; j >= 0; j--)
        {
            byte code = inventory[j];
            if (code == 0) continue;
            _item.CopyTo(rows, p);
            rows[p+2] = code;
            rows[p+28] = (byte)j;
            WriteUInt16LittleEndian(rows.AsSpan(p+21), (ushort)_items[code].Icon);
            WriteInt32LittleEndian(rows.AsSpan(p+8), y);
            y += 50;
            p += 30;
        }
        sound(0);
        return rows;
    }

    // 12676, while the inventory remains open (mode 0B).
    public static void Scroll(Span<byte> rows, byte ticks, uint mouseY)
    {
        int count = rows[28], v = (sbyte)rows[29], top = ReadInt16LittleEndian(rows[26..]);
        if (count == 0) return;
        if ((rows[3]&1) == 0) v -= Math.Sign(v);
        else if ((ticks&1) != 0)
        {
            if (top+54*count >= 418 && mouseY >= 410) { if (v > -7) v--; }
            else if (top <= 30 && mouseY <= 70) { if (v < 7) v++; }
            else v -= Math.Sign(v);
        }
        rows[29] = (byte)v;
        if ((ticks&2) == 0 || v == 0) return;
        WriteInt16LittleEndian(rows[26..], (short)(top+v));
        for (int i = 1; i <= count; i++)
        {
            var y = rows[(30*i+8)..];
            WriteInt32LittleEndian(y, ReadInt32LittleEndian(y)+v);
        }
    }

    public readonly record struct UseRequest(byte Code, byte Owner, byte Slot, byte X, byte Y, uint Reference);
    public readonly record struct Result(byte Mode, bool ResetTool, bool Refresh, uint Cursor, uint Hotspot, UseRequest? Use);

    // 12773 after E5AB accepts the click. The two nonzero modes wait for a later event.
    public static Result Select(OriginalItemRules rules, byte code, byte owner, byte[] inventory,
        ushort packedCell, uint pointer, uint poolBase) => rules.Entries[code][13] switch
    {
        1 => new(12, true, false, 0, 0, null),
        2 => new(13, true, false, 0, 0, null),
        _ => new(11, false, false, 0, 0, Request(inventory, code, owner, packedCell, pointer, poolBase))
    };

    private static UseRequest? Request(byte[] inventory, byte code, byte owner, ushort cell, uint pointer, uint poolBase)
    {
        int slot = Array.IndexOf(inventory, code, 0, 20);
        return slot < 0 ? null : new(code, owner, (byte)slot, (byte)cell, (byte)(cell>>8), unchecked(pointer-poolBase));
    }

    // 55E0 / 5679. Object mode does not test ZF after 124D8. The ground mode does.
    public static Result Aim(byte mode, byte code, byte owner, byte[] inventory, byte events, ushort key,
        uint worldX, uint worldY, uint hovered, byte hoverFlags, ushort packedCell, uint pointer,
        uint poolBase, Action<byte> sound)
    {
        if (mode is not (12 or 13)) throw new ArgumentOutOfRangeException(nameof(mode));
        bool over = (events&1) != 0, ground = mode == 12;
        bool valid = over && (ground || (hovered != 0 && (hoverFlags&8) == 0));
        uint cursor = !over ? 0u : ground ? 0x93008au : valid ? 0x77006eu : 0x6d0064u;
        bool use = valid && (events&8) != 0;
        bool exit = use || key == 1 || (events&16) != 0 || (ground && Array.IndexOf(inventory, code, 0, 20) < 0);
        UseRequest? request = null;
        if (use)
        {
            sound(4);
            if (ground) packedCell = (ushort)(((worldX>>5)&255) | ((worldY>>5)<<8));
            request = Request(inventory, code, owner, packedCell, ground ? pointer : hovered, poolBase);
        }
        return new(exit ? (byte)0 : mode, exit, exit, cursor, over ? 0xf000fu : 0, request);
    }

    public static void Apply(OriginalItemRules rules, IItemWorld world, UseRequest use,
        Span<byte> fog, byte width, byte height, Action<byte> manuscript)
    {
        int slot = OriginalItemRules.Find(world, use.Code, use.Owner);
        if (slot < 0) return;
        rules.Use(world, use.Code, use.Owner, use.X, use.Y, use.Reference);
        byte[] entry = rules.Entries[use.Code];
        if (use.Code is 4 or (>= 24 and <= 30)) manuscript(entry[21]);
        if (use.Code != 16) return;
        // 1205C / 219C3 / 8197. The inclusive rectangle is clipped to the map.
        int left = Math.Max(0, use.X-7), top = Math.Max(0, use.Y-7);
        int right = Math.Min(width, use.X+8), bottom = Math.Min(height, use.Y+8);
        if (right > left && bottom > top)
            OriginalVisibilityRules.Clear(fog, width, (byte)left, (byte)top,
                (byte)(right-left), (byte)(bottom-top), use.Owner);
        if (entry[14] == 0) entry[14] = 9;
        if (--entry[14] == 0) world.Inventory(use.Owner)[slot] = 0;
    }

    // D1BA..D1CE, 9A8E. The rest of the ownership transfer belongs to OriginalObjectAllocator.
    public static void PrepareTransfer(Span<byte> r, uint flags, uint offset, Span<byte> routes,
        Action<uint,uint,byte> clear, Action<uint> register)
    {
        if ((flags&0x148008) != 0 || (r[45]&15) != 2) return;
        ReadOnlySpan<sbyte> directions = [0,-1,1,-1,1,0,1,1,0,1,-1,1,-1,0,-1,-1];
        int d = (r[37]>>3 & 7)*2, remaining = r[44];
        uint x = ReadUInt32LittleEndian(r[4..]), y = ReadUInt32LittleEndian(r[8..]);
        WriteUInt32LittleEndian(r[4..], (uint)(x+remaining*directions[d]));
        WriteUInt32LittleEndian(r[8..], (uint)(y+remaining*directions[d+1]));
        if (remaining >= 16)
        {
            clear((uint)(x-(32-remaining)*directions[d]), (uint)(y-(32-remaining)*directions[d+1]), (byte)(r[13]&3));
            register(offset);
        }
        r[36] &= 0xf8;
        uint route = ReadUInt32LittleEndian(r[40..]);
        if (route == uint.MaxValue) return;
        routes[(int)((route>>1)&~63u)] = 255;
        WriteUInt32LittleEndian(r[40..], uint.MaxValue);
    }
}
