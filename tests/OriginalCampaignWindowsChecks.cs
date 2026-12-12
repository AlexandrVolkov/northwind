using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;
using static Northwind.OriginalCampaignWindows;

public partial class TestRunner
{
    sealed class CampaignTrace(IncrementalHash hash) : IDisplay
    {
        public readonly List<Call> Calls = new();
        public void Emit(Call call) => Calls.Add(call);
        public int Measure(uint text)
        {
            Emit(new(0x1b31f, 0, 0, 0, 0, text));
            return (int)(text % 97) + 7;
        }
        public int Text(uint text, int x, int y)
        {
            Emit(new(0x1b2c9, x, y, 0, 0, text));
            return (int)(text % 97) + 7;
        }
        public void Flush()
        {
            foreach (var c in Calls)
            {
                foreach (int value in new[] { c.Service, c.X, c.Y, c.Width, c.Height, (int)c.Value })
                    hash.AppendData(BitConverter.GetBytes(value));
            }
            Calls.Clear();
        }
    }

    private void OriginalCampaignWindowsChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/campaign-windows.json");
        var root = fixture.RootElement;
        int[] modes = [0, 1, 1, 2, 2, 1], widths = [16, 19, 24];
        byte[] states = [0, 1, 128, 129, 0x7f, 0xfe];
        foreach (int entry in new[] { 0x1a8d1, 0x1a901, 0x1aa12 })
        {
            using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            var trace = new CampaignTrace(digest);
            for (int i = 0; i < root.GetProperty("count").GetInt32(); i++)
            {
                byte flags = states[i / 6 % 6];
                int x = i * 71 % 640, y = i * 43 % 480, w = widths[i % 3], h = i % 2 == 0 ? 16 : 22;
                var (mx, my) = (i % 7) switch
                {
                    1 => (x - w / 2, y), 2 => (0, 0), 3 => (x + 1, y + 1),
                    4 => (x, y + 9), 5 => (x + 90, y + 70), _ => (x, y)
                };
                var record = new byte[88];
                for (int j = 0; j < record.Length; j++) record[j] = (byte)(i * 37 + j * 17);
                int offset = 0;
                foreach (var field in new[] { x, y, w, h, i % 53, entry, 0x70000 + i, 0x71000 + i })
                {
                    BinaryPrimitives.WriteInt32LittleEndian(record.AsSpan(offset), field);
                    offset += 4;
                }
                record[33] = flags;
                uint selected = (flags & 1) != 0 ? 0x50000u : 0x1234u;
                byte color = 0x42;
                Handle(record, 0x50000, (byte)modes[i % 6], new((uint)mx, (uint)my, i % 5 != 0, i % 11 < 3),
                    ref selected, ref color, trace);
                digest.AppendData(record);
                digest.AppendData(BitConverter.GetBytes(selected));
                digest.AppendData(new[] { color });
                trace.Flush();
            }
            Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == root.GetProperty("hashes").GetProperty(entry.ToString("X")).GetString(),
                $"Campaign handler {entry:X} matches x86 selection, widget state and drawing calls");
        }
    }
}
