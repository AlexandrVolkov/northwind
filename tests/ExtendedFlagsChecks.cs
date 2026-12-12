using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void ExtendedFlagsChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/extended-flags.json");
        foreach (var op in fixture.RootElement.EnumerateObject())
        {
            using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            var s = new X86State();
            uint mask = op.Name switch { "aaa" or "aas" => 0x611u, "daa" or "das" => 0x6d5u, _ => 0xed5u };
            for (uint i = 0; i < 1024; i++)
            {
                s.SetFlags(2 | ((i*73)&0xec4) | ((i>>8)&1) | ((i>>5)&16));
                uint b = op.Name.StartsWith("pop", StringComparison.Ordinal) ? 2 | ((i*29)&0xed5) : i*53;
                s.R[0] = 0x56780000 | i;
                s.R[4] = X86Memory.StackLow + 0x8000;
                switch (op.Name)
                {
                    case "aaa": X86.AdjustAscii(s, false); break;
                    case "aas": X86.AdjustAscii(s, true); break;
                    case "daa": X86.AdjustDecimal(s, false); break;
                    case "das": X86.AdjustDecimal(s, true); break;
                    case "adc": s.S8(0, X86.Add(s, i, b, 8, s.Cf ? 1u : 0u)); break;
                    case "sbb": s.S8(0, X86.Sub(s, i, b, 8, s.Cf ? 1u : 0u)); break;
                    case "inc": s.S8(0, X86.Inc(s, i, 8)); break;
                    case "dec": s.S8(0, X86.Dec(s, i, 8)); break;
                    case "neg": s.S8(0, X86.Neg(s, i, 8)); break;
                    case "pushfd": s.Push(s.Flags); s.R[0] = s.Pop(); break;
                    case "pushf": s.Push16(s.Flags); s.S16(0, s.Pop16()); break;
                    case "popfd": s.Push(b); s.SetFlags(s.Pop()); break;
                    case "popf": s.Push16(b); s.PopFlags16(); break;
                    default: throw new InvalidDataException(op.Name);
                }
                if (s.R[4] != X86Memory.StackLow + 0x8000) throw new InvalidOperationException(op.Name);
                hash.AppendData(BitConverter.GetBytes(s.R[0]));
                hash.AppendData(BitConverter.GetBytes(s.Flags & mask));
            }
            Check(Convert.ToHexStringLower(hash.GetHashAndReset()) == op.Value.GetString(),
                $"{op.Name} matches 1024 x86 flag cases");
        }
        var state = new X86State { Df = true };
        state.R[6] = 101;
        state.R[7] = 201;
        state.R[1] = 2;
        state.M.Seed(100, 2, 0x1234);
        X86.Movs(state, 1, true);
        Check(state.M.Read16(200) == 0x1234 && state.R[6] == 99 && state.R[7] == 199, "DF reverses REP MOVSB");
        BlockPortCheck("K13d31", "res://tests/fixtures/block-k13d31.json", OriginalBlockK13d31.Run, OriginalBlockK13d31.Addresses);
    }
}
