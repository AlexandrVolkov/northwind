namespace Northwind;

/// <summary>Map pointer events from 4965 to the selection and tool dispatch boundaries.</summary>
public sealed class OriginalPointerCommands
{
    public byte Mode { get; private set; }
    public byte DragState { get; private set; }
    private int anchorX, anchorY;
    public byte PendingGroup { get; private set; }

    public readonly record struct Selection(uint Individual, byte Group, byte WidgetCount, uint WidgetMember);

    // 4B79..4C45. Member addresses are relative to the pool, in participant chain order.
    public static Selection Finish(int hits, byte group, byte[] settlement,
        IEnumerable<(uint Offset, byte[] Record)> chain, Selection current)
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
        current = current with { Group = group };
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
        int group = OriginalAiSquads.Create(settlement, chain);
        if (group < 0) return null;
        PendingGroup = settlement[group+1];
        int hits = 0;
        for (int row = Math.Min(anchorY,y)>>5; row <= Math.Max(anchorY,y)>>5; row++)
        for (int col = Math.Min(anchorX,x)>>5; col <= Math.Max(anchorX,x)>>5; col++)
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
}
