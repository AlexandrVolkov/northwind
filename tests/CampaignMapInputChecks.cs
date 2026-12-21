using Northwind;
using System.Security.Cryptography;
using System.Text.Json;

public partial class TestRunner
{
    private static readonly uint[] MapInputHandlers = [0x1a901, 0x1aa12, 0x1aa12, 0x1a8d1];
    private static byte[] MapInputRecords(int center, bool overlap)
    {
        var points = new (int X, int Y)[] { (40, 50), (320, 240), (600, 450), (500, 100) }; var b = new byte[1 + 4 * 88]; b[0] = 4;
        for (int i = 0; i < 4; i++)
        {
            var (x, y) = points[overlap ? center : i]; int at = 1 + i * 88;
            foreach (var (off, value) in new[] { (0, (uint)x), (4, (uint)y), (8, 16u), (12, 16u), (16, (uint)(32 + i)), (20, 0x100000 + MapInputHandlers[i]) }) Put32(b, at + off, value);
            b[at + 33] = i == 2 ? (byte)128 : (byte)0;
        }
        return b;
    }
    private sealed class MapInputWorld(byte[] ds) : IX86World, OriginalCampaignWindows.IDisplay
    {
        public readonly List<byte> Dispatched = [], Log = [];
        public void Call(uint target, X86State s)
        {
            int at = (int)s.R[6]; uint handler = target - 0x100000;
            if (!MapInputHandlers.Contains(handler)) throw new InvalidOperationException($"C122 unexpected handler {target:X}");
            Dispatched.Add((byte)((at - 0x40001) / 88)); uint selected = RevisitU(ds, 0xc94f); byte color = 0;
            Put32(ds, at + 20, handler);
            try { OriginalCampaignWindows.Handle(ds.AsSpan(at, 88), (uint)at, (byte)s.R[0],
                new(RevisitU(ds, 0x194d), RevisitU(ds, 0x1951), (RevisitU(ds, 0x193a) & 1) != 0, (ds[0x194b] & 2) != 0), ref selected, ref color, this); }
            finally { Put32(ds, at + 20, target); }
            Put32(ds, 0xc94f, selected);
        }
        public void Emit(OriginalCampaignWindows.Call c)
        {
            if (c.Service != 0x186f7) throw new InvalidOperationException("C122 input unexpectedly drew content");
            foreach (int v in new[] { c.Service, c.X, c.Y, c.Width, c.Height }) Log.AddRange(BitConverter.GetBytes(v));
        }
        public int Measure(uint text) => throw new NotSupportedException();
        public int Text(uint text, int x, int y) => throw new NotSupportedException();
        public void Int(byte n, X86State s) => throw new NotSupportedException();
        public uint In(ushort p, int n, X86State s) => throw new NotSupportedException();
        public void Out(ushort p, int n, uint v, X86State s) => throw new NotSupportedException();
    }
    private void CampaignMapInputChecks()
    {
        using var f = GameData.Read<JsonDocument>("res://tests/fixtures/campaign-map-input.json"); int frames = 0, first = -1, dispatches = 0;
        foreach (var row in f.RootElement.GetProperty("rows").EnumerateArray())
        {
            var ds = new byte[0x60000]; MapInputRecords(row.GetProperty("index").GetInt32(), row.GetProperty("overlap").GetBoolean()).CopyTo(ds, 0x40000); Put32(ds, 0xb1bc, 0x40000);
            var world = new MapInputWorld(ds); int n = 0;
            foreach (var e in row.GetProperty("events").EnumerateArray())
            {
                Put32(ds, 0x193a, e.GetProperty("press").GetBoolean() ? 1u : 0); ds[0x194b] = e.GetProperty("right").GetBoolean() ? (byte)2 : (byte)0;
                Put32(ds, 0x194d, e.GetProperty("x").GetUInt32()); Put32(ds, 0x1951, e.GetProperty("y").GetUInt32()); world.Log.Clear(); world.Dispatched.Clear();
                var s = new X86State { M = new X86Memory(ds), W = world }; s.R[0] = 1; s.R[4] = X86Memory.StackLow + 0x8000; s.M.Write32(s.R[4], 0x7ffffff0);
                OriginalBlockG1A553.F1A8A4(s);
                byte[] records = ds.AsSpan(0x40000, 1 + 4 * 88).ToArray(); for (int i = 0; i < 4; i++) Put32(records, 1 + i * 88 + 20, MapInputHandlers[i]);
                byte[] output = [.. records, .. ds.AsSpan(0xc94f, 4), .. world.Dispatched, .. world.Log]; var expected = row.GetProperty("frames")[n++];
                if (Convert.ToHexStringLower(SHA256.HashData(output)) != expected.GetProperty("sha256").GetString() && first < 0) first = frames;
                dispatches += world.Dispatched.Count; frames++;
            }
        }
        Check(frames == 96 && dispatches > 100 && first == -1, $"C122 real indirect dispatcher and input handlers: 96 frames / {dispatches} calls, first mismatch {first}");
    }
}
