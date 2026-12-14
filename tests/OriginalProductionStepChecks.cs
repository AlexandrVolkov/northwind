using System.Buffers.Binary;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private sealed class ProductionStepReplay(JsonElement c, List<byte> log) : IProductionWorld
    {
        public readonly byte[] Producer = Convert.FromHexString(c.GetProperty("r").GetString()!);
        public readonly byte[] Obstacle = Convert.FromHexString(c.GetProperty("obst").GetString()!), Created = Convert.FromHexString(c.GetProperty("new").GetString()!);
        public readonly byte[] Part = new byte[0xf5], Block = new byte[0x1a35];
        private readonly Dictionary<(byte, byte), byte[]> _templates = [];
        public void Load()
        {
            Convert.FromHexString(c.GetProperty("part").GetString()!).CopyTo(Part, 0x18); Convert.FromHexString(c.GetProperty("stats").GetString()!).CopyTo(Block, 0x1a10);
            (int At, int N)[] fields = [(3, 2), (0x40, 6), (0x53, 4), (0x70, 1), (0x77, 1), (0x7c, 16)];
            foreach (var wr in c.GetProperty("writes").EnumerateArray())
            {
                var packed = Convert.FromHexString(wr[2].GetString()!); var t = new byte[0xab]; int at = 0;
                foreach (var (a, n) in fields) { Array.Copy(packed, at, t, a, n); at += n; }
                _templates[((byte)wr[0].GetInt32(), (byte)wr[1].GetInt32())] = t;
            }
        }
        public byte[] Participant(byte owner) => Part;
        public byte[] Template(byte army, byte index) => _templates.TryGetValue((army, index), out var t) ? t : new byte[0xab];
        public byte[] Stats(byte owner) => Block;
        public int PlaceCheck(byte template, byte army, byte layer, uint x, uint y, out byte[]? obstacle)
        {
            log.Add((byte)'P'); Put(template | army << 8); Put(layer); Put(x); Put(y);
            int p = c.GetProperty("place").GetInt32(); obstacle = p == 2 ? Obstacle : null; return p;
        }
        public byte[]? Create(byte army, byte owner, byte template, byte layer, uint x, uint y, ushort script)
        {
            log.Add((byte)'C'); Put((uint)(army | owner << 8)); Put((uint)(template | layer << 8)); Put(x); Put(y); Put((uint)script);
            return c.GetProperty("create").GetInt32() != 0 ? Created : null;
        }
        public void Register(byte[] created) { log.Add((byte)'R'); Put(0xa00); }
        public void Event(byte al, byte ah) { log.Add((byte)'E'); log.Add(al); log.Add(ah); }
        private void Put(uint v) { var b = new byte[4]; BinaryPrimitives.WriteUInt32LittleEndian(b, v); log.AddRange(b); }
        private void Put(int v) => Put((uint)v);
    }

    private void OriginalProductionStepChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/production-step.json");
        int passed = 0, total = 0; string first = "";
        foreach (var c in fixture.RootElement.GetProperty("cases").EnumerateArray())
        {
            total++;
            var log = new List<byte>(); var w = new ProductionStepReplay(c, log); w.Load();
            var table = Convert.FromHexString(fixture.RootElement.GetProperty("tables").GetProperty(c.GetProperty("kind").GetString()!).GetString()!);
            bool zf = OriginalProductionStep.Step(w, w.Producer, table, (byte)c.GetProperty("bl").GetInt32());
            var outHex = Convert.ToHexStringLower([.. w.Producer, .. w.Part.AsSpan(0x18, 0x10).ToArray(), .. w.Obstacle, .. w.Created, .. w.Block.AsSpan(0x1a10, 0x20).ToArray(), (byte)(zf ? 1 : 0), .. log]);
            if (outHex == c.GetProperty("out").GetString()) passed++; else if (first == "") first = $"{total - 1}";
        }
        Check(total == 2000 && passed == total, $"The production step A879 answers as the original from the WRK lines of the castle and the barracks on every x86 case ({passed}/{total}; first difference {first})");
    }
}
