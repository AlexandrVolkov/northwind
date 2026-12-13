using System.Buffers.Binary;

namespace Northwind;

/// <summary>The widget callbacks of the laboratory screen «Вход» (tool 9 = 54B4, block 0B59 of the AH=6 table B51 of ARMY__02.WRK ACE).
/// The laboratory is the object of the pointer FS:135 = DS:1969 (the selected object), the widget is ESI, FS:139 = BF55 (the scroll widget),
/// FS:6D gives the participant of the laboratory, FS:13D is the speed gate byte of FA10B. Verified by tools/verify_lab_screen.py.</summary>
public static class OriginalLabScreen
{
    /// <summary>ARMY__02.WRK BBD: the slider of the rate: +17 = lab +23 + 69Ah, BF55 moves it, lab +23 = +17 - 69Ah.</summary>
    public static void RateSlider(byte[] ds, ActionRegs g, byte[] lab, byte[] widget)
    {
        g.Eax = lab[0x23]; g.Eax += 0x69a; BinaryPrimitives.WriteUInt16LittleEndian(widget.AsSpan(0x17), (ushort)g.Eax);
        OriginalUnitActions.FBF55(ds, g, widget);
        g.Eax = (g.Eax & 0xffff0000) | BinaryPrimitives.ReadUInt16LittleEndian(widget.AsSpan(0x17));
        g.Eax -= 0x69a; lab[0x23] = (byte)g.Eax;
    }

    /// <summary>ARMY__02.WRK BE5: the slider of the staff: +17 = lab +22 + 6A4h, its top +1C = min(lab +22 + participant +24, 0Eh) (only AL is written),
    /// BF55 moves it, lab +22 = +17 - 6A4h, the participant +24 (dword) gives the difference to the laboratory.</summary>
    public static void StaffSlider(byte[] ds, ActionRegs g, byte[] lab, byte[] widget, byte[] participant)
    {
        uint old = lab[0x22]; g.Ebx = old + 0x6a4; BinaryPrimitives.WriteUInt16LittleEndian(widget.AsSpan(0x17), (ushort)g.Ebx);
        uint free = BinaryPrimitives.ReadUInt32LittleEndian(participant.AsSpan(0x24));
        g.Eax = old + free; if (g.Eax > 0xe) g.Al = 0xe; widget[0x1c] = g.Al;
        OriginalUnitActions.FBF55(ds, g, widget);
        g.Eax = BinaryPrimitives.ReadUInt16LittleEndian(widget.AsSpan(0x17)); g.Eax -= 0x6a4; lab[0x22] = (byte)g.Eax;
        g.Ebx = old; g.Eax -= g.Ebx;
        BinaryPrimitives.WriteUInt32LittleEndian(participant.AsSpan(0x24), BinaryPrimitives.ReadUInt32LittleEndian(participant.AsSpan(0x24)) - g.Eax);
    }

    /// <summary>ARMY__02.WRK C2E: the animation: on an odd FS:13D the frame +17 steps, from 6D1h back to 6B3h.</summary>
    public static void Animation(byte fs13d, byte[] widget)
    {
        if ((fs13d & 1) == 0) return;
        ushort frame = (ushort)(BinaryPrimitives.ReadUInt16LittleEndian(widget.AsSpan(0x17)) + 1);
        BinaryPrimitives.WriteUInt16LittleEndian(widget.AsSpan(0x17), frame >= 0x6d1 ? (ushort)0x6b3 : frame);
    }
}
