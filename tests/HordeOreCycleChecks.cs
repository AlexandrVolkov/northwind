using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private class HordeOreReplay : IUnitActionWorld, IUnitScriptWorld, IOreCarrierWorld
    {
        public readonly byte[] Worker = new byte[80], Mine = new byte[40], Castle = new byte[49];
        public byte Index; public uint Effects, Metal, Gold, MetalStats, GoldStats;
        public readonly Dictionary<(byte Army, byte Index), byte[]> Templates;
        private readonly byte[] _random;
        private readonly uint[] _workerHandlers, _carrierHandlers;
        protected bool _carrierEntry;
        public HordeOreReplay(JsonElement c, Dictionary<(byte, byte), byte[]> templates, byte[] random, uint[] workerHandlers, uint[] carrierHandlers)
        {
            Templates = templates; _random = random; _workerHandlers = workerHandlers; _carrierHandlers = carrierHandlers;
            byte owner = c.GetProperty("owner").GetByte(); Index = c.GetProperty("seed").GetByte();
            foreach (var (r, army, index, x, y, hp) in new[] { (Worker, 1, 15, 80u, 80u, 40), (Mine, 2, 6, 208u, 192u, 100), (Castle, 2, 2, 320u, 272u, 100) })
            {
                r[0] = (byte)army; r[3] = owner; r[0x0d] = 1; r[0x0e] = (byte)index; r[0x19] = (byte)hp;
                Put32(r, 4, x); Put32(r, 8, y); Put32(r, 0x10, 0x100);
            }
            Worker[0x0f] = 0x1f; Worker[0x14] = 4; Worker[0x25] = (byte)((owner << 3) | 6); Put32(Worker, 0x1c, 0x200);
            Mine[0x23] = c.GetProperty("cargo").GetByte(); Put32(Mine, 0x24, 8191);
            Metal = Gold = MetalStats = GoldStats = Index == 255 ? 0xffffffceu : 0;
        }
        private static uint Read(byte[] r, int at) => BitConverter.ToUInt32(r, at);
        private static Exception Unexpected() => new InvalidOperationException("Unexpected service outside C108 controlled approach contract");
        private byte[] Dat(byte[] r) => Templates[(r[0], r[0x0e])];
        public byte[] Template => Dat(Worker);
        public uint ArmyTable(byte army) => army switch { 1 => 0x500002, 2 => 0x508002, _ => throw Unexpected() };
        public byte[] ObjectAt(uint address)
        {
            foreach (var item in Templates) if (ArmyTable(item.Key.Army) + item.Key.Index * 171u == address) return item.Value;
            return address switch { 0x400100 => Worker, 0x400200 => Mine, 0x400300 => Castle, _ => throw Unexpected() };
        }
        public byte Random() { byte result = _random[Index]; Index = unchecked((byte)(Index + 1)); return result; }
        public void Appearance(byte direction) => OriginalUnitActions.FAE3A(this, new ActionRegs { Eax = direction }, Worker);
        public void Vitals() { } // Recorded no-op collaborator in the native oracle.
        public void Actions()
        {
            OriginalUnitActions.F8227(this, new ActionRegs { Esi = 0x400100 }, Worker,
                0x800000u + (_carrierEntry ? 0xc7du : 0xae6u), _carrierEntry ? _carrierHandlers : _workerHandlers);
        }
        public void Effect(byte al, byte bl, byte bh, uint x, uint y) => Effects++;
        public void Voice() => throw Unexpected(); public void Redraw() => throw Unexpected(); public void Service1BB() => throw Unexpected();
        public void Call(uint address, ActionRegs g)
        {
            if (address != _workerHandlers[4] && address != _carrierHandlers[4]) throw Unexpected();
            g.Zf = OriginalOreRules.CarrierStep(Worker, g.Bl == 0x40, this);
        }
        public ReadOnlySpan<byte> Record(uint reference) => reference switch { 0x100 => Worker, 0x200 => Mine, 0x300 => Castle, _ => ReadOnlySpan<byte>.Empty };
        public virtual OreApproach Approach()
        {
            uint target = Read(Worker, 0x1c);
            return (target == 0x200 && Worker[0x31] != 0) || (target == 0x300 && Worker[0x31] == 0) ? OreApproach.Completed : OreApproach.Pending;
        }
        public uint FindReceiver() => OriginalWorkerDelivery.FindReceiver(Read(Worker, 4), Read(Worker, 8),
            new[] { (Worker, 0x100u), (Mine, 0x200u), (Castle, 0x300u) }.Select(p =>
                new DeliveryCandidate(p.Item2, Read(p.Item1, 4), Read(p.Item1, 8), Read(Dat(p.Item1), 0x40), p.Item1[0x19], Dat(p.Item1)[0x46])), 0x508, 0xf08);
        public virtual void StepAside() => throw Unexpected();
        public byte[] Tick(int tick)
        {
            // A CB0 return changes +0E inside C1C. This update still continues in
            // C1C and uses its inline C7D table; A77 is selected only next update.
            _carrierEntry = Worker[0x0e] == 17;
            OriginalUnitScript.Worker(this, Worker, 1, 0, _carrierEntry ? 2 : 0);
            uint target = Read(Worker, 0x1c);
            byte[]? receiver = tick % 16 == 0 && target == 0x200 && Worker[0x31] == 0 ? Mine :
                tick % 16 == 8 && target == 0x300 && Worker[0x31] != 0 ? Castle : null;
            if (receiver != null)
            {
                OriginalWorkerDelivery.RequestHandoff(Worker, receiver);
                byte[] tp = Dat(receiver);
                var grid = new uint[3 * 256];
                uint ex = unchecked(Read(receiver, 4) + (uint)(sbyte)tp[0x53]) >> 5;
                uint ey = unchecked(Read(receiver, 8) + (uint)(sbyte)tp[0x54]) >> 5;
                grid[256 + ey * 16 + ex] = 0x100;
                if (OriginalWorkerDelivery.WaitingWorker(16, 16, grid, 1, Read(receiver, 4), Read(receiver, 8), tp) != 0x100)
                    throw new InvalidOperationException("C108 fixed-entry test input did not resolve visitor");
                if (receiver == Mine)
                    OriginalOreRules.Extract(Mine, tp[0x78], (byte)tick, Worker, (raw, cargo) =>
                    {
                        if ((sbyte)raw[0x19] <= 0 || (Read(Template, 0x40) & 0x20000) == 0 || raw[0x0e] != 15) return false;
                        OriginalUnitScript.Worker(this, Worker, 7, 0, 0, cargo);
                        return Worker[0x31] == cargo && Worker[0x0e] == 17;
                    }, (_, _) => throw new InvalidOperationException("C108 fixture must not cross a terrain-depletion boundary"));
                else
                {
                    var credit = new OreCredit(Metal, Gold, MetalStats, GoldStats);
                    OriginalOreRules.CastleReceive(Castle, (byte)tick, Worker, Template, ref credit);
                    (Metal, Gold, MetalStats, GoldStats) = (credit.Metal, credit.Gold, credit.MetalStatistics, credit.GoldStatistics);
                }
            }
            return [.. Worker, .. Mine, .. Castle, .. BitConverter.GetBytes(Metal), .. BitConverter.GetBytes(7u),
                .. BitConverter.GetBytes(Gold), .. BitConverter.GetBytes(11u), .. BitConverter.GetBytes(GoldStats),
                .. BitConverter.GetBytes(MetalStats), Index, .. BitConverter.GetBytes(G50E), .. BitConverter.GetBytes(Effects)];
        }
        public byte[] Ds { get; } = new byte[0x10000];
        public uint G50E { get => Read(Ds, 0x50e); set => Put32(Ds, 0x50e, value); }
        public uint PoolBase => 0x400000;
        public byte[] Stats => throw Unexpected(); public uint G512 { get => throw Unexpected(); set => throw Unexpected(); }
        public uint G51A => throw Unexpected(); public uint G51E => throw Unexpected(); public byte G1C9F { get => throw Unexpected(); set => throw Unexpected(); }
        public byte G522 => throw Unexpected(); public byte[] PartOf(byte owner) => throw Unexpected();
        public uint PlanePointer(uint k) => throw Unexpected(); public uint PlaneRead(uint address) => throw Unexpected();
        public void PlaneWrite(uint address, uint value) => throw Unexpected(); public byte TableByte(uint address) => throw Unexpected();
        public byte Fs13D { get => throw Unexpected(); set => throw Unexpected(); } public byte Fs10 { get => throw Unexpected(); set => throw Unexpected(); }
        public uint Fs17F { get => throw Unexpected(); set => throw Unexpected(); } public byte G525 => throw Unexpected(); public byte G526 => throw Unexpected();
        public byte G1C61 { get => throw Unexpected(); set => throw Unexpected(); } public uint G2730 => throw Unexpected();
        public byte[] Route => throw Unexpected(); public uint TileDescriptor(uint tile) => throw Unexpected(); public byte[] L3 => throw Unexpected();
        public void CallHandler(uint mode, ActionRegs g) => throw Unexpected(); public byte Peek(uint address) => throw Unexpected();
        public void Poke(uint address, byte value) => throw Unexpected(); public uint TileProperty(uint cell, int offset) => throw Unexpected();
        public void SetG1CCB(int index, byte value) => throw Unexpected(); public void Out(ushort port, byte value) => throw Unexpected();
    }

    private void HordeOreCycleChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/horde-ore-cycle.json");
        var root = fixture.RootElement;
        var all = GameData.Read<TemplatesData>("res://assets/imported/templates.json").Armies;
        var templates = new Dictionary<(byte, byte), byte[]>();
        foreach (var (army, index) in new[] { (1, 15), (1, 17), (2, 6), (2, 2) })
        {
            var tp = Convert.FromHexString(all[$"ARMY__0{army}.DAT"].Templates[index].RawRecordHex);
            Check(Convert.ToHexStringLower(SHA256.HashData(tp)) == root.GetProperty("templates_sha256").GetProperty($"{army}:{index}").GetString(),
                $"C108 template {army}:{index} hash"); templates[((byte)army, (byte)index)] = tp;
        }
        byte[] random = root.GetProperty("random_values").EnumerateArray().Select(v => v.GetByte()).ToArray();
        uint[] Handlers(string name) => root.GetProperty("tables").GetProperty(name).EnumerateArray().Select(v => v.GetUInt32()).ToArray();
        int cycles = 0, frames = 0, firstMismatch = -1;
        foreach (var row in root.GetProperty("cases").EnumerateArray())
        {
            var c = row.GetProperty("case"); var world = new HordeOreReplay(c, templates, random, Handlers("worker"), Handlers("carrier"));
            int tick = 0;
            foreach (var expected in row.GetProperty("frames").EnumerateArray())
            {
                byte[] output = world.Tick(tick++);
                if (Convert.ToHexStringLower(SHA256.HashData(output)) != expected.GetString() && firstMismatch < 0) firstMismatch = frames;
                frames++;
            }
            uint initial = c.GetProperty("seed").GetInt32() == 255 ? 0xffffffceu : 0;
            byte cargo = c.GetProperty("cargo").GetByte();
            Check(tick == 240 && world.Worker[0x0e] == 15 && world.Worker[0x31] == 0 && world.Worker[0x14] == 4 &&
                BitConverter.ToUInt32(world.Mine, 0x24) == 6691 && (cargo == 1 ? world.Gold : world.Metal) == unchecked(initial + 1500) && world.Effects == 0,
                $"C108 cycle {cycles}: 15 deliveries, native horde return, no timber reset or dropped cargo");
            cycles++;
        }
        Check(cycles == 12 && frames == 2880 && firstMismatch == -1,
            $"C108 whole-record horde ore cycles match x86: {cycles} cycles, {frames} ticks, first mismatch {firstMismatch}");
    }
}
