using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private sealed class HordeOreDepletionReplay : HordeOreReplay
    {
        public readonly uint[] Cells = new uint[256];
        private readonly OriginalTerrainCatalog _catalog;
        public uint Approaches, Handoffs, Asides;
        private static uint Read(byte[] r, int at) => BitConverter.ToUInt32(r, at);
        public HordeOreDepletionReplay(JsonElement c, Dictionary<(byte, byte), byte[]> templates, byte[] random,
            uint[] workerHandlers, uint[] carrierHandlers, byte[] properties, OriginalTerrainData terrain)
            : base(c, templates, random, workerHandlers, carrierHandlers)
        {
            Put32(Mine, 0x24, c.GetProperty("stock").GetUInt32()); Mine[0x15] = 2;
            foreach (var (x, y) in new[] { (5, 5), (6, 5), (7, 5), (6, 6) }) Cells[y * 16 + x] = (uint)Mine[0x23] << 16;
            _catalog = new(properties, terrain);
        }
        private byte[] Dat(byte[] r) => Templates[(r[0], r[0x0e])];
        public override OreApproach Approach()
        {
            Approaches++;
            byte[] receiver = Read(Worker, 0x1c) switch { 0x200 => Mine, 0x300 => Castle, _ => [] };
            bool accepts = receiver == Mine ? OriginalOreRules.MineAccepts(Template) :
                receiver == Castle && OriginalOreRules.CastleAccepts(Castle, Worker, Template);
            int phase = Worker[0x30] & 15;
            var result = OriginalWorkerApproach.Step(Worker, receiver, Template, receiver.Length == 0 ? [] : Dat(receiver), 512, 512, accepts);
            if (phase == 2 && Worker[0x30] == 0xf3) Handoffs++;
            return result.Status switch
            {
                WorkerApproachStatus.Pending => OreApproach.Pending,
                WorkerApproachStatus.Completed => OreApproach.Completed,
                _ => OreApproach.Failed
            };
        }
        public override void StepAside() => Asides++; // Recorded 8B0F boundary; route execution is external.
        public byte[] DepletionTick(int tick)
        {
            int request = Worker[0x2d] >> 4;
            // Explicit harness completion of motion requests. 8F70 itself is
            // real on both sides; it alone decides arrival and requests handoff.
            if (request == 2)
            {
                Put32(Worker, 4, (uint)(Worker[0x22] * 32 + 16));
                Put32(Worker, 8, (uint)(Worker[0x23] * 32 + 16)); Worker[0x2d] = 0;
            }
            else if (request == 1)
            {
                OriginalMotionPreparation.TurnToward(Worker, (byte)((Worker[0x25] >> 3) & 7), Template);
                Worker[0x2d] = 0;
            }
            _carrierEntry = Worker[0x0e] == 17;
            OriginalUnitScript.Worker(this, Worker, 1, 0, _carrierEntry ? 2 : 0);
            var grid = new uint[768];
            grid[256 + (Read(Worker, 8) >> 5) * 16 + (Read(Worker, 4) >> 5)] = 0x100;
            foreach (var receiver in new[] { Mine, Castle })
            {
                var tp = Dat(receiver);
                uint found = OriginalWorkerDelivery.WaitingWorker(16, 16, grid, 1, Read(receiver, 4), Read(receiver, 8), tp);
                if (receiver == Mine)
                    OriginalOreRules.Extract(Mine, tp[0x78], (byte)tick, found == 0 ? Span<byte>.Empty : Worker,
                        (raw, cargo) =>
                        {
                            if ((sbyte)raw[0x19] <= 0 || (Read(Template, 0x40) & 0x20000) == 0 || raw[0x0e] != 15) return false;
                            OriginalUnitScript.Worker(this, Worker, 7, 0, 0, cargo);
                            return Worker[0x31] == cargo && Worker[0x0e] == 17;
                        }, (cargo, radius) =>
                        {
                            _catalog.RandomIndex = Index;
                            OriginalOreRules.Deplete(Cells, 16, 16, Read(Mine, 4), Read(Mine, 8), cargo, radius, _catalog);
                            Index = _catalog.RandomIndex;
                        });
                else
                {
                    var credit = new OreCredit(Metal, Gold, MetalStats, GoldStats);
                    OriginalOreRules.CastleReceive(Castle, (byte)tick, found == 0 ? Span<byte>.Empty : Worker, Template, ref credit);
                    (Metal, Gold, MetalStats, GoldStats) = (credit.Metal, credit.Gold, credit.MetalStatistics, credit.GoldStatistics);
                }
            }
            byte[] cells = new byte[Cells.Length * 4]; Buffer.BlockCopy(Cells, 0, cells, 0, cells.Length);
            return [.. Worker, .. Mine, .. Castle, .. BitConverter.GetBytes(Metal), .. BitConverter.GetBytes(7u),
                .. BitConverter.GetBytes(Gold), .. BitConverter.GetBytes(11u), .. BitConverter.GetBytes(GoldStats),
                .. BitConverter.GetBytes(MetalStats), Index, .. BitConverter.GetBytes(G50E), .. BitConverter.GetBytes(Effects),
                .. cells, .. BitConverter.GetBytes(Approaches), .. BitConverter.GetBytes(Handoffs), .. BitConverter.GetBytes(Asides)];
        }
    }

    private void HordeOreDepletionChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/horde-ore-depletion.json");
        var root = fixture.RootElement;
        var all = GameData.Read<TemplatesData>("res://assets/imported/templates.json").Armies;
        var templates = new Dictionary<(byte, byte), byte[]>();
        foreach (var (army, index) in new[] { (1, 15), (1, 17), (2, 6), (2, 2) })
        {
            var tp = Convert.FromHexString(all[$"ARMY__0{army}.DAT"].Templates[index].RawRecordHex);
            Check(Convert.ToHexStringLower(SHA256.HashData(tp)) == root.GetProperty("templates_sha256").GetProperty($"{army}:{index}").GetString(), $"C111 template {army}:{index}");
            templates[((byte)army, (byte)index)] = tp;
        }
        var map = GameData.Read<MapData>("res://assets/imported/map.json");
        var properties = Convert.FromHexString(map.SegmentPropertiesHex);
        Check(Convert.ToHexStringLower(SHA256.HashData(properties)) == root.GetProperty("properties_sha256").GetString(), "C111 terrain properties hash");
        var terrain = GameData.Read<OriginalTerrainData>("res://data/original_terrain.json");
        byte[] random = root.GetProperty("random_values").EnumerateArray().Select(v => v.GetByte()).ToArray();
        uint[] Handlers(string name) => root.GetProperty("tables").GetProperty(name).EnumerateArray().Select(v => v.GetUInt32()).ToArray();
        int frames = 0, firstMismatch = -1, count = 0;
        foreach (var row in root.GetProperty("cases").EnumerateArray())
        {
            var world = new HordeOreDepletionReplay(row.GetProperty("case"), templates, random, Handlers("worker"), Handlers("carrier"), properties, terrain);
            int tick = 0;
            foreach (var expected in row.GetProperty("frames").EnumerateArray())
            {
                byte[] output = world.DepletionTick(tick++);
                if (Convert.ToHexStringLower(SHA256.HashData(output)) != expected.GetString() && firstMismatch < 0) firstMismatch = frames;
                frames++;
            }
            var final = row.GetProperty("final");
            Check(ReadFinal(world.Mine, 0x24) == 0 && world.Mine[0x19] == final.GetProperty("health").GetByte() &&
                world.Approaches == final.GetProperty("approaches").GetUInt32() && world.Handoffs == final.GetProperty("handoffs").GetUInt32() && world.Asides == final.GetProperty("asides").GetUInt32() &&
                world.Gold == final.GetProperty("gold").GetUInt32() && world.Metal == final.GetProperty("metal").GetUInt32() &&
                world.Cells.SequenceEqual(final.GetProperty("cells").EnumerateArray().Select(e => e.GetUInt32())),
                $"C111 cycle {count}: exhausted stock, real approach/handoff, landscape and credit match");
            count++;
        }
        Check(count == 6 && frames == 1800 && firstMismatch == -1, $"C111 six depletion cycles match x86: {frames} ticks; first mismatch {firstMismatch}");
        static uint ReadFinal(byte[] r, int at) => BitConverter.ToUInt32(r, at);
    }
}
