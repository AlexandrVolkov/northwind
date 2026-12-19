using Northwind;

public partial class TestRunner
{
    private sealed class SoundTextWorld : IX86World
    {
        public uint DrawPointer;
        public void Call(uint target, X86State s)
        {
            switch (target)
            {
                case 0x13b38:
                    s.R[4] -= 4;
                    OriginalBlockG13B38.F13B38(s);
                    break;
                case 0x13bd8:
                    s.R[4] -= 4;
                    OriginalBlockG13BD8.F13BD8(s);
                    break;
                case 0x155da:
                case 0x6c66:
                    DrawPointer = s.R[6];
                    break;
                case 0x1553e:
                case 0x3df2:
                    break;
                default: throw new System.InvalidOperationException($"Unexpected call {target:X}");
            }
        }
        public void Int(byte number, X86State s) => throw new System.NotSupportedException();
        public uint In(ushort port, int size, X86State s) => throw new System.NotSupportedException();
        public void Out(ushort port, int size, uint value, X86State s) => throw new System.NotSupportedException();
    }

    private void SoundTextChecks()
    {
        var world = new SoundTextWorld();
        var s = new X86State { W = world };
        const uint text = 0x6a86, digits = 0x6b86;
        const string alphabet = "0123456789ABCDEF";
        void Seed(uint address, string value)
        {
            foreach (char c in value) s.M.Seed(address++, 1, c);
            s.M.Seed(address, 1, 255);
        }
        bool Matches(string value)
        {
            if (world.DrawPointer != text || s.R[4] != X86Memory.StackHigh) return false;
            uint address = text;
            foreach (char c in value)
                if (s.M.Read8(address++) != c) return false;
            return s.M.Read8(address) == 255;
        }
        Seed(0x6a76, alphabet);
        for (int width = 1; width <= 3; width++)
        {
            long limit = 1L << ((8 << (width - 1)) - 1);
            foreach (long value in new long[] { 0, 1, 15, 16, limit - 1, -limit, -1 })
            for (int radix = 2; radix <= 16; radix++)
            {
                long remaining = System.Math.Abs(value);
                byte[] scratch = new byte[33];
                string number = "";
                int index = scratch.Length;
                do
                {
                    byte digit = (byte)(remaining % radix);
                    scratch[--index] = digit;
                    number = alphabet[digit] + number;
                    remaining /= radix;
                } while (remaining != 0);
                if (value < 0) number = "-" + number;
                string prefix = new('X', 255 - number.Length);
                Seed(0x40000, prefix);
                for (uint i = 0; i < 290; i++) s.M.Seed(text + i, 1, 0xaa);
                s.R[0] = unchecked((uint)value);
                s.R[3] = (uint)(width * 256 + radix);
                s.R[4] = X86Memory.StackHigh - 4;
                s.R[6] = 0x40000;
                world.DrawPointer = 0;
                OriginalBlockPixel.F13AFA(s);
                bool ok = Matches(prefix + number) && s.M.Read8(digits + 33) == 0xaa;
                for (uint i = 0; i < scratch.Length; i++) ok &= s.M.Read8(digits + i) == scratch[i];
                Check(ok, $"Sound text width {width}, value {value}, base {radix}");
            }
        }
        Seed(0x6a49, "P=");
        Seed(0x6a50, " I=");
        Seed(0x6a5d, " D=");
        s.M.Seed(0x69e5, 4, 0x50000);
        s.M.Seed(0x50003, 4, 0x60000);
        s.M.Seed(0x60016, 2, 0x220);
        s.M.Seed(0x60018, 2, 0xffff);
        s.M.Seed(0x6001a, 2, 0x8000);
        world.DrawPointer = 0;
        s.R[4] = X86Memory.StackHigh - 4;
        OriginalBlockPixel.F13A8B(s);
        Check(Matches("P=220 I=-1 D=-8000"), "Combined audio diagnostics");
    }
}
