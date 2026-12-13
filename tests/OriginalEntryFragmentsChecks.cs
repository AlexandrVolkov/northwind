using Northwind;
using System.Security.Cryptography;
using System.Text.Json;

public partial class TestRunner
{
    private sealed class FragmentWorld(Action<uint> add) : IX86World
    {
        public void Call(uint target, X86State s)
        {
            add(target);
            add(s.R[0]);
            add(s.R[1]);
            add(s.R[2]);
            add(s.R[6]);
            if (target == 0xdf2a) s.R[6] = 0;
            else if (target == 0x6c66)
            {
                while (s.M.Read8(s.R[6]) != 0) s.R[6]++;
            }
            else throw new ArgumentException();
        }

        public void Int(byte number, X86State s) => throw new NotSupportedException();
        public uint In(ushort port, int size, X86State s) => throw new NotSupportedException();
        public void Out(ushort port, int size, uint value, X86State s) => throw new NotSupportedException();
    }

    private void OriginalEntryFragmentsChecks()
    {
        const uint stop = 0x150000;
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/entry-fragments.json");
        foreach (var group in fixture.RootElement.GetProperty("hashes").EnumerateObject())
        {
            uint entry = Convert.ToUInt32(group.Name, 16);
            using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            void Add(uint value) => hash.AppendData(BitConverter.GetBytes(value));
            for (uint i = 0; i < 32; i++)
            {
                var s = new X86State { W = new FragmentWorld(Add) };
                for (uint j = 0; j < 8; j++) s.R[j] = 0xa5000000+i*256+j;
                s.R[6] = 0x3000;
                s.R[4] = 0x8000;
                s.SetFlags(entry == 0x2480 ? 0x403u : 3u);
                uint pop = entry switch { 0x246f => 1, 0x1c9eb => 8, 0x21c9a => 5, _ => 0 };
                for (uint j = 0; j < pop; j++) s.M.Seed(0x8000+j*4, 4, i*100+j);
                s.M.Seed(0x8000+pop*4, 4, stop);
                s.M.Seed(2, 1, i);
                s.M.Seed(0x4d, 1, 255-i);
                s.M.Seed(0x3008, 1, i);
                s.M.Seed(0x1c35, 4, uint.MaxValue);
                if (entry == 0xb394)
                {
                    uint pos = 0x4000;
                    s.R[2] = unchecked(pos-stop);
                    for (uint j = 0; j < i%8; j++)
                    {
                        s.M.Seed(pos, 2, 30*j);
                        s.M.Seed(pos+2, 2, 70+i);
                        pos += 4;
                        for (uint n = 0; n < j; n++) s.M.Seed(pos++, 1, 65);
                        s.M.Seed(pos++, 1, 0);
                    }
                    s.M.Seed(pos, 2, 0xffff);
                }
                if (entry == 0x132e4)
                {
                    OriginalEntryFragments.WaitForKey(s, true);
                    for (int poll = 1; poll <= 7; poll++)
                    {
                        Add(s.M.Read16(0x1c35));
                        if (poll == 2+i%5) s.M.Seed(0x1c35, 2, 1u << (int)(i%16));
                        if (OriginalEntryFragments.WaitForKey(s, false)) break;
                    }
                    Add(s.Pop());
                }
                else Add(OriginalEntryFragments.Run(entry, s));
                foreach (uint reg in s.R) Add(reg);
                Add(s.Flags & 0xcc5);
                Add(s.M.Read32(0x1c35));
                if (entry == 0x1c93e)
                    for (uint addr = 0x7fe0; addr < 0x8000; addr += 4) Add(s.M.Read32(addr));
            }
            Check(Convert.ToHexStringLower(hash.GetHashAndReset()) == group.Value.GetString(),
                $"LE:1 {entry:X} native register and stack trace");
        }
    }
}
