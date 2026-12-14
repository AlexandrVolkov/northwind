using System;
using System.Buffers.Binary;
using System.Collections.Generic;
using Godot;

namespace Northwind;

/// <summary>The laboratory screen «Вход» in interface.json (tools/interface_source.py <c>lab_screen</c>): the picture of army__02.pic for the map window,
/// the raw block 0B59 of ARMY__02.WRK and, per widget, the atlas of its raw frames.</summary>
public sealed class LabScreenData
{
    public int Table { get; set; }
    public int Block { get; set; }
    public int BlockSize { get; set; }
    public string BlockHex { get; set; } = "";
    public string Screen { get; set; } = "";
    public int[] Origin { get; set; } = [];
    public int[] Size { get; set; } = [];
    public List<LabScreenWidget> Widgets { get; set; } = [];
}
public sealed class LabScreenWidget
{
    public string Name { get; set; } = "";
    public int Handler { get; set; }
    public int X { get; set; }
    public int Y { get; set; }
    public int Width { get; set; }
    public int Height { get; set; }
    public string Atlas { get; set; } = "";
    public int[] Cell { get; set; } = [];
    public int FirstFrame { get; set; }
    public int LastFrame { get; set; }
    /// <summary>The atlas cell of <paramref name="frame"/> (+17 of the widget), or null outside the exported frames.</summary>
    public Rect2? Region(int frame) => frame < FirstFrame || frame > LastFrame ? null
        : new Rect2((frame - FirstFrame) % 8 * Cell[0], (frame - FirstFrame) / 8 * Cell[1], Cell[0], Cell[1]);
}

/// <summary>The laboratory screen «Вход» as the original runs it (54B4 queues the block 0B59 of ARMY__02.WRK with the army of the object in +16 of every widget):
/// one pass of the mission loop is the mouse poll of 114E8 (<see cref="OriginalDefeatInput.Poll"/>), the widget callbacks of E559 from 44C0 — BBD
/// (<see cref="OriginalLabScreen.RateSlider"/>), BE5 (<see cref="OriginalLabScreen.StaffSlider"/>), C2E (<see cref="OriginalLabScreen.Animation"/>) — and
/// the mouse state +3 that E08B gives every widget for the next pass: ((DS:194B &lt;&lt; 2) | DS:193A) &lt;&lt; 1, bit 0 when the pointer DS:194D/1951 is in
/// [+4, +4 + +12) × [+8, +8 + +14) (the mode L3[0] = 32h that 54B4 sets equals the key +1 of the widgets, so none is hidden). The callbacks change the laboratory
/// (+23 the rate, +22 the staff) and the participant +24 (the free people).</summary>
public sealed class OriginalLabDialog
{
    public const int WidgetSize = 0x1e;
    private readonly byte[] _ds = new byte[0x2000];
    private readonly ActionRegs _regs = new();
    public byte[][] Widgets { get; }
    public uint[] Handlers { get; }

    public OriginalLabDialog(byte[] block, byte army)
    {
        uint size = BinaryPrimitives.ReadUInt32LittleEndian(block);
        var widgets = new List<byte[]>();
        for (int at = 9; at < 9 + size; at += WidgetSize)
        {
            var w = block.AsSpan(at, WidgetSize).ToArray(); w[0x16] = army; widgets.Add(w);   // 54B4: the army +0 of the object goes to +16
        }
        Widgets = [.. widgets];
        Handlers = Array.ConvertAll(Widgets, w => BinaryPrimitives.ReadUInt32LittleEndian(w.AsSpan(0xc)));
    }

    /// <summary>One pass: the poll (<paramref name="buttons"/> = the INT 33h mask, bit 0 the left button), the callbacks, then the mouse state of E08B.</summary>
    public void Pass(byte[] lab, byte[] participant, byte fs13d, uint buttons, ushort x, ushort y)
    {
        OriginalDefeatInput.Poll(_ds, buttons, x, y);
        for (int k = 0; k < Widgets.Length; k++)
        {
            switch (Handlers[k])
            {
                case 0xbbd: OriginalLabScreen.RateSlider(_ds, _regs, lab, Widgets[k]); break;
                case 0xbe5: OriginalLabScreen.StaffSlider(_ds, _regs, lab, Widgets[k], participant); break;
                case 0xc2e: OriginalLabScreen.Animation(fs13d, Widgets[k]); break;
                default: throw new InvalidOperationException($"Laboratory widget handler {Handlers[k]:X} is not ported");
            }
        }
        byte state = (byte)((byte)(((byte)(_ds[0x194b] << 2)) | _ds[0x193a]) << 1);
        uint px = BinaryPrimitives.ReadUInt32LittleEndian(_ds.AsSpan(0x194d)), py = BinaryPrimitives.ReadUInt32LittleEndian(_ds.AsSpan(0x1951));
        foreach (var w in Widgets)
        {
            uint wx = BinaryPrimitives.ReadUInt32LittleEndian(w.AsSpan(4)), wy = BinaryPrimitives.ReadUInt32LittleEndian(w.AsSpan(8));
            w[3] = state;
            if (px >= wx && py >= wy && px < wx + BinaryPrimitives.ReadUInt16LittleEndian(w.AsSpan(0x12)) && py < wy + BinaryPrimitives.ReadUInt16LittleEndian(w.AsSpan(0x14))) w[3] |= 1;
        }
    }

    /// <summary>The frame +17 a widget shows now.</summary>
    public int Frame(int k) => BinaryPrimitives.ReadUInt16LittleEndian(Widgets[k].AsSpan(0x17));
}
