using System.Buffers.Binary;

namespace Northwind;

/// <summary>SCREENS 5, the two widget tables at B1C4 and B3C9. All addresses are DS offsets.</summary>
public sealed class OriginalScreenPlayers(byte[] m, Action<int, int> emit)
{
    const int Active = 0xb50e, Length = 0xb514, Players = 0xb517, Names = 0xb527;
    static int Name(int index) => Names + 20 * index;
    static int Slot(int index) => 0xa0ac + 0x182 * index;
    uint Get(int a) => BinaryPrimitives.ReadUInt32LittleEndian(m.AsSpan(a));
    bool Inside(int w) => Get(0x194d) > Get(w) && Get(0x1951) > Get(w + 4)
        && Get(0x194d) < Get(w) + Get(w + 8) && Get(0x1951) < Get(w + 4) + Get(w + 12);
    bool Pressed => (m[0x194b] & 1) != 0;

    // 19855, timer subtraction wraps after 255.
    void Fade(int w, int target)
    {
        ref byte level = ref m[w + 16];
        if (level == target || (byte)(m[0x19e4] - m[w + 25]) < 3) return;
        level = (byte)(level + Math.Sign(target - level));
        m[w + 25] = m[0x19e4];
    }

    public void Handle(uint handler, int w, byte mode, int key = -1, int textWidth = 0)
    {
        byte i = m[w + 21];
        switch (handler)
        {
            case 0x1b5fe: SaveRow(w, i, mode); break;
            case 0x1b85d: HeroRow(w, i, mode); break;
            case 0x1bbb9: PlayerRow(w, i, mode); break;
            case 0x1bde1: Edit(w, i, mode, key, textWidth); break;
            default: throw new ArgumentException("Unsupported screen widget");
        }
    }

    void SaveRow(int w, byte i, byte mode)
    {
        int slot = Slot(i);
        byte kind = m[slot + 33];
        if (mode == 0) m[w + 16] = 14;
        if (mode == 2)
        {
            m[0x9fea] = (byte)(48 + i);
            emit(0x1c3c0, kind is 2 or 3 ? 0x9fe5 : kind == 4 ? 0x9ff7 : 0x9fec);
        }
        if (mode != 1 || kind == 4) return;
        bool over = Inside(w);
        if (over && Pressed)
        {
            m[0x9fce] = i;
            m[0x1972] = 255;
            m[0x9fcf] = kind;
            if (kind == 1 && m[0xb50f] == 0)
            {
                m[0x910b] = 0;
                Array.Fill(m, (byte)255, 0x9fd0, 20);
            }
            else if (kind == 1 || Get(slot + 1) == uint.MaxValue)
                Array.Fill(m, (byte)255, Names, 60);
            else RestoreOrder(slot);
            Array.Clear(m, 0x1c35, 4);
            emit(0x186f7, 0);
        }
        Fade(w, over || m[0x9fce] == i ? 0 : 14);
    }

    void RestoreOrder(int slot)
    {
        BinaryPrimitives.WriteUInt32LittleEndian(m.AsSpan(0xb510), unchecked((Get(slot + 5) / 0x2800 & 15) - 1));
        var order = m.AsSpan(slot + 9, 16);
        int n = order.IndexOf((byte)255);
        if (n < 0) n = order.Length;
        int first = order[..n].IndexOf(m[slot]);
        if (first < 0 || n == 16) throw new ArgumentException("Invalid saved turn order");
        Array.Fill(m, (byte)255, Players, 16);
        Array.Fill(m, (byte)255, 0x1cb5, 16);
        int count = 0;
        for (int j = 0; j < n; j++)
        {
            byte id = order[(first + j) % n];
            int source = slot + 34 + 22 * id;
            if (j != 0 && m[source] == 255) continue;
            m[Players + count] = m[0x1cb5 + count] = id;
            Array.Copy(m, source, m, Name(count++), 20);
        }
        m[0xb50f] = 1;
    }

    void HeroRow(int w, byte i, byte mode)
    {
        if (m[0x9fce] == 255 || m[0x9fcf] is not (2 or 3)) return;
        int slot = Slot(m[0x9fce]), hero = slot + 34 + 22 * i;
        if (m[hero] == 255) return;
        if (mode == 2 && Get(slot + 1) == uint.MaxValue) emit(0x1c3c0, hero);
        if (mode != 1) return;
        bool over = Inside(w);
        if (over && Pressed)
        {
            m[0x1972] = i;
            Array.Fill(m, (byte)32, 0x2bd, 8);
            for (int j = 0; j < 8 && m[slot + 25 + j] != 46; j++) m[0x2bd + j] = m[slot + 25 + j];
            m[0xa0a7] = 0;
            m[0xa0a9] = 1;
            // 1B923 replaces EDI. Only the final POP restores the widget pointer.
            w = 0x2bd;
            i = m[w + 21];
        }
        int target = over ? 0 : 14;
        if (i == m[0x1972])
        {
            target = (m[w + 26] & 1) == 0 ? 14 : 0;
            if (target == m[w + 16]) m[w + 26] ^= 1;
        }
        Fade(w, target);
    }

    void Clear(int i)
    {
        m[Players + i] = 255;
        Array.Fill(m, (byte)255, Name(i), 20);
    }

    void Focus(byte i)
    {
        m[Active] = i;
        Array.Clear(m, 0x1c35, 4);
        m[Length] = checked((byte)m.AsSpan(Name(i), 20).IndexOf((byte)255));
    }

    bool Validate(byte i)
    {
        m[Players + i] = 255;
        m[Name(i) + m[Length]] = 255;
        if (m[Length] == 0) return true;
        uint id = 0, ptr = (uint)Name(i);
        int slot = Slot(m[0x9fce]);
        if (OriginalNameLookup.Find(m, ref id, ref ptr)) emit(0x1c3f6, 0xdc3a);
        else if (m.AsSpan(Players, 3).Contains((byte)id)) emit(0x1c3f6, 0xdc69);
        else if (m[slot + 33] != 1 && m[slot + 34 + 22 * id] == 255) emit(0x1c3f6, 0xdc81);
        else
        {
            m[Players + i] = (byte)id;
            return true;
        }
        return false;
    }

    void PlayerRow(int w, byte i, byte mode)
    {
        if (mode == 2) emit(0x1c3c0, (int)Get(0xb667 + 4 * i));
        if (mode != 1) return;
        if (!Inside(w) || !Pressed) { emit(0x1c3d8, w); return; }
        byte old = m[Active];
        if (old == i) return;
        if (old != 255 && (!Validate(old) || m[Length] == 0)) Clear(old);
        Focus(i);
        emit(0x186f7, 0);
    }

    // 18659 returns no key (-1), accept (1), cancel (2), erase (255) or a CP866 byte.
    void Edit(int w, byte i, byte mode, int key, int width)
    {
        int name = Name(i);
        if (mode == 2) emit(0x6c66, name);
        if (mode != 1 || m[Active] != i) return;
        emit(0x186f7, w);
        if (key >= 0) Array.Clear(m, 0x1c37, 4);
        if (key is 1 or 2)
        {
            if (key == 2 || !Validate(i)) { Clear(i); m[Length] = 0; return; }
            Focus((byte)((i + 1) % 3));
            if (i == 2 && m.AsSpan(Players, 3).Count((byte)255) <= 1)
            {
                m[Length] = 0;
                m[Active] = 255;
                m[0xb516] = 1;
            }
            return;
        }
        if (key == 255)
        {
            if (m[Length] != 0) m[name + --m[Length]] = 255;
        }
        else if (key >= 0 && width <= 138)
        {
            if (m[Length] < 18) m[name + m[Length]++] = (byte)key;
            else m[Length] = 18;
        }
        if ((byte)(m[0x19e4] - m[w + 25]) >= 15)
        {
            m[w + 25] = m[0x19e4];
            m[0xb751] ^= 1;
        }
        m[name + m[Length]] = m[0xb756 + m[0xb751]];
        m[name + m[Length] + 1] = 255;
    }
}
