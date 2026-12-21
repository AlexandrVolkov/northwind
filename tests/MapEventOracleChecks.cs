using Northwind;
using System.Security.Cryptography;
using System.Text.Json;

public partial class TestRunner
{
    private sealed class MissionEventWorld : StubObjectScriptWorld, IBuildingScriptWorld
    {
        public readonly List<byte> Log = [];
        public readonly byte[] Child = Enumerable.Repeat((byte)0xa5, 64).ToArray();
        public bool Removed;
        public int Frame, TickBase;
        public bool Outcome;
        public MissionEventWorld() : base("C118 mission event") { }
        public override byte Tick => unchecked((byte)(TickBase + Frame));
        public override void Redraw() => Log.Add((byte)'D');
        public override void Remove(byte[] r) { Log.Add((byte)'M'); Removed = true; }
        public override uint Reference(byte[] r) => 0x800;
        public override uint Claim(uint reference, uint ebx, ushort cx)
        {
            Log.Add((byte)'Q'); Log.AddRange(BitConverter.GetBytes(reference)); Log.AddRange(BitConverter.GetBytes(ebx)); Log.AddRange(BitConverter.GetBytes(cx));
            return !Outcome && Frame < 2 ? 1u : 0;
        }
        public override (bool Created, byte[]? Object) Create(byte army, byte owner, byte template, byte layer, uint x, uint y)
        {
            Log.AddRange([(byte)'C', army, owner, template, layer]); Log.AddRange(BitConverter.GetBytes(x)); Log.AddRange(BitConverter.GetBytes(y));
            return (Outcome, Outcome ? Child : null);
        }
        public void Service(int slot, BuildingRegs g)
        {
            switch (slot)
            {
                case 0x1d: Redraw(); break;
                case 0x15: Log.Add((byte)'M'); Removed = true; break;
                case 0x8d: Log.Add((byte)'V'); break;
                case 0x45: g.Zf = Create((byte)g.Eax, (byte)(g.Eax >> 8), (byte)g.Ebx, (byte)(g.Ebx >> 8), g.Ecx, g.Edx).Created; break;
                default: throw new InvalidOperationException($"Unexpected C118 building service {slot:X}");
            }
        }
        public byte[] Created => Child;
        public uint CreatedRel => No<uint>("CreatedRel");
        public uint Edi75Rel => No<uint>("Edi75Rel");
        public override byte ParticipantCount => No<byte>("ParticipantCount");
        public uint ParentAddress => No<uint>("ParentAddress");
        public uint RecordAddress => No<uint>("RecordAddress");
        public byte[] DispatchTemplate() => No<byte[]>("DispatchTemplate");
        public uint TemplateFlags71() => No<uint>("TemplateFlags71");
        public uint TemplateFlagsA1() => No<uint>("TemplateFlagsA1");
        public (byte[] Participant, byte[] Template, uint Pointer) Participant6D() => No<(byte[], byte[], uint)>("Participant6D");
        public (bool Zf, byte[] Object, uint Flags) Service79() => No<(bool, byte[], uint)>("Service79");
        public byte[] Service1B7(byte al) => No<byte[]>("Service1B7");
        public void ServiceC5(byte[] r) => No<int>("ServiceC5");
        public void BeforeHandler(int state, uint ebx, uint handler, uint ecx) => No<int>("BeforeHandler");
        public bool AfterHandler(bool handlerZf) => No<bool>("AfterHandler");
    }

    private void MapEventOracleChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/map-events-oracle.json");
        var root = fixture.RootElement;
        var records = new List<byte[]>();
        foreach (var source in root.GetProperty("sources").EnumerateArray())
        {
            int map = source.GetProperty("map").GetInt32();
            var scenario = GameData.Read<ScenarioData>(MapAssets.Dir(map) + "/scenario.json");
            var slot = scenario.Slots.Single(s => s.SlotIndex == source.GetProperty("slot").GetInt32());
            var obj = slot.Objects[source.GetProperty("object_index").GetInt32()];
            byte[] raw = Convert.FromHexString(obj.RawRecordHex);
            Check(Convert.ToHexStringLower(SHA256.HashData(raw)) == source.GetProperty("record_sha256").GetString(), $"C118 original mission {map} record hash");
            records.Add([.. raw, .. new byte[80 - raw.Length]]);
        }
        int frames = 0, firstMismatch = -1, count = 0, removed = 0;
        foreach (var row in root.GetProperty("cases").EnumerateArray())
        {
            var c = row.GetProperty("case"); int sourceIndex = c.GetProperty("source").GetInt32();
            string kind = root.GetProperty("sources")[sourceIndex].GetProperty("kind").GetString()!;
            byte[] record = (byte[])records[sourceIndex].Clone();
            var world = new MissionEventWorld { TickBase = c.GetProperty("tick_base").GetInt32(), Outcome = c.GetProperty("outcome").GetInt32() != 0 };
            int tick = 0;
            foreach (var expected in row.GetProperty("frames").EnumerateArray())
            {
                world.Frame = tick; world.Log.Clear(); ushort result = 0;
                if (!world.Removed)
                {
                    if (tick == c.GetProperty("event_at").GetInt32())
                    {
                        if (kind == "orb") result = OriginalObjectScripts.GroundItem(world, record, 8, 0x488);
                        else record[0x19] = 0;
                    }
                    switch (kind)
                    {
                        case "shackled": OriginalObjectScripts.Shackled(world, record, 1); break;
                        case "prison": OriginalBuildingScripts.Run(world, record, 1, 0, 28, null, out _); break;
                        case "orb": OriginalObjectScripts.GroundItem(world, record, 1, 0x488); break;
                    }
                }
                byte[] output = [.. record, .. world.Child, world.Removed ? (byte)1 : (byte)0, .. BitConverter.GetBytes(result), .. world.Log];
                if (Convert.ToHexStringLower(SHA256.HashData(output)) != expected.GetString() && firstMismatch < 0) firstMismatch = frames;
                frames++; tick++;
            }
            Check(world.Removed == row.GetProperty("removed").GetBoolean() && world.Child[0x31] == row.GetProperty("child31").GetByte(),
                $"C118 {kind} mission event {count}: deletion and child payload match");
            removed += world.Removed ? 1 : 0; count++;
        }
        Check(count == 48 && frames == 1536 && removed == 44 && firstMismatch == -1,
            $"C118 three missing mission-object schedules match x86: {frames} snapshots; first mismatch {firstMismatch}");
    }
}
