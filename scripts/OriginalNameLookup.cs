using System.Buffers.Binary;
namespace Northwind;

/// <summary>The search of a name in the pages of records (LE:1 19799..19810). [9FA1] is the first page and [9FA5] the number of pages; a page is 0x168 bytes: 8 of header and 8 records of 0x16 bytes
/// (a record that starts with FFh is empty). The names end with FFh; two letters match when they are equal or when the table at DS:ACBC maps the one of the searched name onto the one of the record
/// (the case). Found: CF = 0, EAX = the number of the record in the page, ESI = the page; else CF = 1 (EAX keeps its low byte only when there are pages). The other registers are kept. Verified with
/// tests/fixtures/name-lookup.json (tools/verify_name_lookup.py).</summary>
public static class OriginalNameLookup
{
    public static bool Find(byte[] m, ref uint eax, ref uint esi)
    {
        uint G(uint at) => BinaryPrimitives.ReadUInt32LittleEndian(m.AsSpan((int)at));
        uint pages = G(0x9fa5); if (pages == 0) return true;
        eax &= 0xff;
        uint page = G(0x9fa1);
        for (; pages > 0; pages--, page += 0x168)
        {
            uint edi = page + 8;
            for (uint left = 8; left > 0; left--, edi += 0x16)
            {
                if (m[edi] == 0xff) continue;
                for (uint i = 0; ; i++)
                {
                    byte letter = m[esi + i];
                    if (letter == 0xff)
                    {
                        if (m[edi + i] != 0xff) break;
                        eax = (8 - left) & 0xff; esi = page; return false;
                    }
                    if (letter != m[edi + i] && m[0xacbc + letter] != m[edi + i]) break;
                }
            }
        }
        return true;
    }
}
