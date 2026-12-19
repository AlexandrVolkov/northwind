using Northwind;

public partial class TestRunner
{
    // The native audit exercises 3EEA. Here we isolate the two pixel writers.
    private sealed class ScreenRowsWorld : IX86World
    {
        public int Calls;
        public void Call(uint target, X86State s)
        {
            if (target != 0x3eea) throw new System.InvalidOperationException();
            Calls++;
        }
        public void Int(byte number, X86State s) => throw new System.NotSupportedException();
        public uint In(ushort port, int size, X86State s) => throw new System.NotSupportedException();
        public void Out(ushort port, int size, uint value, X86State s) => throw new System.NotSupportedException();
    }

    private void ScreenRowsChecks()
    {
        const uint frame = 0x20000, bg = 0x90000, source = 0x70000;
        var world = new ScreenRowsWorld();
        var s = new X86State { W = world };
        s.R[4] = X86Memory.StackHigh - 4;
        s.R[0] = 0x777;
        OriginalBlockG14CB5.F14D3C(s);
        s.M.Seed(0x68e, 4, frame);
        s.M.Seed(0xa06f, 4, bg);
        foreach (bool rle in new[] { false, true })
        {
            var expected = new byte[640 * 480];
            System.Array.Fill(expected, (byte)0xa5);
            for (uint i = 0; i < expected.Length; i++) s.M.Seed(frame + i, 1, 0xa5);
            for (uint y = 0; y < 480; y++)
            {
                uint width = 3 + y % 19;
                uint x = (y % 4) switch { 0 => 0u, 1 => 640 - width, 2 => 15u, _ => 320u };
                uint row = s.M.Read32(0x91ae + y * 4);
                Check(row == 640 * y, $"Screen offset {y}");
                uint at = 640 * y + x;
                if (rle)
                {
                    s.M.Seed(source, 1, 1);
                    s.M.Seed(source + 1, 1, 128 + width - 2);
                    for (uint k = 0; k < width - 2; k++)
                        s.M.Seed(source + 2 + k, 1, expected[at + 1 + k] = (byte)(y * 11 + k));
                    s.M.Seed(source + width, 1, 1);
                }
                else
                {
                    for (uint i = at; i < at + width; i++)
                        s.M.Seed(bg + i, 1, expected[i] = (byte)(i * 13 + y * 19));
                }
                s.R[0] = x;
                s.R[1] = width;
                s.R[2] = 1;
                s.R[3] = y;
                s.R[4] = X86Memory.StackHigh - 4;
                s.R[6] = source;
                if (rle) OriginalBlockG19465.F19465(s);
                else OriginalBlockG186F7.F186F7(s);
            }
            uint pos = 0;
            while (pos < expected.Length && s.M.Read8(frame + pos) == expected[pos]) pos++;
            Check(pos == expected.Length, $"Screen rows RLE={rle}, first difference {pos}");
        }
        Check(world.Calls == 960, "One damage call per row");
    }
}
