namespace Northwind;

/// <summary>LE:1 short entries and return paths. Return the next instruction offset or the popped return address.</summary>
public static class OriginalEntryFragments
{
    public static uint Run(uint entry, X86State s)
    {
        switch (entry)
        {
            case 0x246f:
                s.R[0] = X86.Logic(s, 0, 32);
                s.R[2] = s.Pop();
                return s.Pop();
            case 0x2480:
                s.Df = false;
                return 0x2481;
            case 0x390e:
                X86.Sub(s, s.M.Read8(2), 9, 8);
                return s.Zf ? 0x3a74u : 0x391bu;
            case 0x68d8:
                s.R[0] = s.M.Read8(0x4d);
                return 0x68df;
            case 0xb394:
                // Coordinates followed by zero-terminated strings. 6C66 leaves ESI on the NUL.
                s.R[2] = X86.Add(s, s.R[2], s.M.Read32(s.R[4]), 32);
                s.Push(s.R[6]);
                s.R[6] = s.R[2];
                while (true)
                {
                    s.R[1] = s.M.Read16(s.R[6]);
                    X86.Sub(s, s.R[1], 0xffff, 32);
                    if (s.Zf) break;
                    s.R[2] = s.M.Read16(s.R[6]+2);
                    s.R[6] = X86.Add(s, s.R[6], 4, 32);
                    s.W.Call(0x6c66, s);
                    s.R[6] = X86.Inc(s, s.R[6], 32);
                }
                s.R[6] = s.Pop();
                return s.Pop();
            case 0xc5d7:
                s.R[0] = 0xf5;
                return 0xc5dc;
            case 0xdeda:
                s.Push(s.R[6]);
                s.S8(0, s.M.Read8(s.R[6]+8));
                s.W.Call(0xdf2a, s);
                s.R[6] = s.Pop();
                return 0xdee4;
            case 0xe65a:
            case 0x11b4d:
                return s.Pop();
            case 0xeffb:
                return 0xef3f;
            case 0x19cd5:
                s.M.Write16(0x1c35, 0);
                return 0x19cde;
            case 0x1c93e:
                s.PushAll();
                return 0x1c93f;
            case 0x1c9eb:
                s.PopAll();
                return s.Pop();
            case 0x1ebea:
                s.R[3] = X86.Inc(s, s.R[3], 32);
                s.S8(0, X86.Logic(s, 0, 8));
                return s.Pop();
            case 0x21c9a:
                s.R[7] = s.Pop();
                s.R[6] = s.Pop();
                s.R[2] = s.Pop();
                s.R[1] = s.Pop();
                s.R[3] = s.Pop();
                return s.Pop();
            default:
                throw new ArgumentOutOfRangeException(nameof(entry));
        }
    }

    // 132E4. First call clears stale input. Later frames retry the comparison at 132ED.
    public static bool WaitForKey(X86State s, bool first)
    {
        if (first) s.M.Write16(0x1c35, 0);
        X86.Sub(s, s.M.Read16(0x1c35), 0, 16);
        if (s.Zf) return false;
        s.M.Write16(0x1c35, 0);
        return true;
    }
}
