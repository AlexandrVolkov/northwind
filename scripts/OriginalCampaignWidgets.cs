using System;
using System.Buffers.Binary;
namespace Northwind;

/// <summary>The calls over the widget tables of the campaign screens (LE:1 1B588..1B5FC, docs/campaign-map.md). A table is records of 0x1B bytes ended by a record whose first dword is -1: a state byte
/// at +0x10, the handler at +0x11 (called with AL and EDI = the record). The tables are at DS:B1C4 and DS:B3C9; 1B588 (AL = 2) and 1B5D8 (AL = 1) call the handlers of one of them — the second when
/// bit 0 of [B50F] is set — and 1B5AD sets the state 0Eh in both. Verified with tests/fixtures/campaign-widgets.json (tools/verify_campaign_widgets.py); the handlers are recorded stubs.</summary>
public static class OriginalCampaignWidgets
{
    public const uint First = 0xb1c4, Second = 0xb3c9, Record = 0x1b;

    private static uint G(byte[] m, uint at) => BinaryPrimitives.ReadUInt32LittleEndian(m.AsSpan((int)at));

    /// <summary>1B588 (al = 2) and 1B5D8 (al = 1): returns the AL left in EAX (unchanged without a record).</summary>
    public static void Call(byte[] m, byte al, ref uint eax, Action<uint, uint> handler)
    {
        for (uint edi = (m[0xb50f] & 1) != 0 ? Second : First; G(m, edi) != 0xffffffff; edi += Record)
        {
            eax = (eax & ~0xffu) | al;
            handler(G(m, edi + 0x11), edi);
        }
    }

    /// <summary>1B5AD: state 0Eh in both tables.</summary>
    public static void MarkAll(byte[] m)
    {
        foreach (uint table in new[] { First, Second })
            for (uint edi = table; G(m, edi) != 0xffffffff; edi += Record) m[edi + 0x10] = 0x0e;
    }
}
