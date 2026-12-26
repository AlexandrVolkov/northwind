using System.IO.Compression;
using System.Security.Cryptography;
using System.Text.Json;
using Godot;
using Northwind;

public partial class TestRunner
{
    private sealed class WorkerSquadTape : IAiSquadStateWorld, IAiWorkerWorld
    {
        public readonly byte[] Ai;
        private readonly List<(uint Ref, byte[] Record)> _records = [];
        private readonly Dictionary<int, uint> _terrain;
        private readonly Dictionary<(byte, byte), byte[]> _templates;
        private readonly byte[] _random;
        private readonly OriginalAiWorkers _workers;
        public byte Index, Index2;
        public byte MapWidth { get; }
        public byte MapHeight => MapWidth;
        public WorkerSquadTape(JsonElement frame, byte width, Dictionary<(byte, byte), byte[]> templates, byte[] random)
        {
            _templates = templates; _random = random; MapWidth = width;
            _terrain = frame.GetProperty("terrain").EnumerateArray().ToDictionary(v => v[0].GetInt32(), v => v[1].GetUInt32());
            using var source = new MemoryStream(Convert.FromBase64String(frame.GetProperty("input").GetString()!));
            using var zlib = new ZLibStream(source, CompressionMode.Decompress);
            using var input = new BinaryReader(zlib);
            Ai = input.ReadBytes(0x1a35);
            int count = input.ReadInt32();
            for (int i = 0; i < count; i++) { uint at = input.ReadUInt32(); int size = input.ReadUInt16(); _records.Add((at, input.ReadBytes(size))); }
            Index = input.ReadByte(); Index2 = input.ReadByte();
            if (zlib.ReadByte() != -1) throw new InvalidDataException("C128 trailing tape bytes");
            _workers = new(this);
        }
        public IReadOnlyList<(byte[] Record, byte[] Template)> Chain(byte owner) => _records.Where(v => v.Record[3] == owner).Select(v => (v.Record, _templates[(v.Record[0], v.Record[14])])).ToList();
        public (byte[] Record, byte[] Template) Resolve(uint reference)
        {
            var raw = _records.Single(v => v.Ref == reference).Record; return (raw, _templates[(raw[0], raw[14])]);
        }
        public uint Occupant(int plane, int cell) => 0; // isolated alarm: native hostile masks are zero
        public uint HostileMask(byte owner) => 0;
        public (uint X, uint Y) BoundsLimit => ((uint)MapWidth * 32, (uint)MapHeight * 32);
        public bool StepFour(Span<byte> squad, bool started) => throw new InvalidDataException("C128 unexpected formation step");
        public byte Global19E9 => 0xff; // not read by states 9/10
        public byte Random() => _random[Index++];
        public byte Random2() => _random[Index2++];
        public byte Fog(int cell) => 0;
        public uint TileProperty(int cell) => _terrain.GetValueOrDefault(cell);
        public void Message(ReadOnlySpan<byte> squad, uint text) => throw new InvalidDataException("C128 unexpected message");
        public byte Army(byte owner) => 2;
        public void WorkerState(Span<byte> ai, int at) => _workers.Run(ai, at);
        public string Hash()
        {
            using var output = new MemoryStream(); using var writer = new BinaryWriter(output);
            writer.Write(Ai); writer.Write(_records.Count);
            foreach (var (at, raw) in _records) { writer.Write(at); writer.Write((ushort)raw.Length); writer.Write(raw); }
            writer.Write(Index); writer.Write(Index2); writer.Flush();
            return Convert.ToHexStringLower(SHA256.HashData(output.ToArray()));
        }
    }

    private static Dictionary<(byte, byte), byte[]> WorkerSquadTemplates()
    {
        var result = new Dictionary<(byte, byte), byte[]>();
        foreach (var (name, army) in GameData.Read<TemplatesData>("res://assets/imported/templates.json").Armies)
        {
            if (!name.StartsWith("ARMY__")) continue;
            byte a = byte.Parse(name.Substring(6, 2));
            for (int k = 0; k < army.Templates.Length; k++) result[(a, (byte)k)] = Convert.FromHexString(army.Templates[k].RawRecordHex);
        }
        return result;
    }
    private void WorkerSquadWorldChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/worker-squad-world.json");
        var templates = WorkerSquadTemplates();
        var random = GameData.Read<OriginalTerrainData>("res://data/original_terrain.json").RandomValues.ToArray();
        int total = 0;
        foreach (var row in fixture.RootElement.GetProperty("rows").EnumerateArray())
        {
            int first = -1, step = 0;
            foreach (var frame in row.GetProperty("tapes").EnumerateArray())
            {
                var world = new WorkerSquadTape(frame, row.GetProperty("width").GetByte(), templates, random);
                OriginalAiSquadSteps.Tick(world.Ai, world);
                new OriginalAiSquadStates(world, new byte[256], new byte[60]).Run(world.Ai);
                if (world.Hash() != frame.GetProperty("sha256").GetString() && first < 0) first = step;
                step++;
            }
            Check(step == 300 && first < 0, $"C128 AI tape {row.GetProperty("army")} {row.GetProperty("job")} stress={row.GetProperty("stress")}: {step} steps, first mismatch {first}");
            total += step;
        }
        Check(total == 2400, "C128 eight 300-step native AI tapes");
    }
    private void WorkerSquadWorldSceneChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/worker-squad-world.json");
        var rows = new List<object>();
        var allTemplates = GameData.Read<TemplatesData>("res://assets/imported/templates.json");
        var flags = System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance;
        foreach (var row in fixture.RootElement.GetProperty("rows").EnumerateArray())
        {
            int army = row.GetProperty("army").GetInt32(); string job = row.GetProperty("job").GetString()!; bool stress = row.GetProperty("stress").GetBoolean();
            var map = GameData.Read<MapData>("res://assets/imported/map.json");
            uint ground = row.GetProperty("ground").GetUInt32(), forest = row.GetProperty("forest").GetUInt32();
            Array.Fill(map.Cells, ground);
            foreach (var cell in row.GetProperty("forest_cells").EnumerateArray()) map.Cells[cell[1].GetInt32() * map.Width + cell[0].GetInt32()] = forest;
            var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.Pits = true; rules.Fauna = true;
            using var battle = new Skirmish(map, GameData.Read<ScenarioData>("res://assets/imported/scenario.json"), allTemplates, rules) { ImprovedAi = false, LocalVictory = false, FrameBudgetMs = 0, SearchTimeLimitMs = 0 };
            battle.EnsureFog(); Array.Clear(battle.FogMap);
            var initial = row.GetProperty("loaded");
            SkirmishActor Spawn(int a, int k, int x, int y) => battle.SpawnForTest(k, new(x, y), 0, $"ARMY__{a:00}.DAT");
            var receivers = new[] { Spawn(2, 2, 40, 36), Spawn(army, army == 1 ? 13 : 4, 40, 40), Spawn(2, 6, 40, 47) };
            var workers = new List<SkirmishActor>();
            int number = 0;
            foreach (var position in row.GetProperty("positions").EnumerateArray())
            {
                byte[] native = Convert.FromHexString(initial.GetProperty("workers")[number].GetString()!);
                workers.Add(Spawn(army, native[14], position[0].GetInt32(), position[1].GetInt32())); number++;
            }
            var refs = row.GetProperty("references").EnumerateArray().Select(v => v.GetUInt32()).ToArray();
            var actors = workers.Concat(receivers).ToArray();
            var translated = refs.Zip(actors, (native, actor) => (native, actor.Id)).ToDictionary(v => v.native, v => v.Id);
            void Restore(SkirmishActor actor, string hex)
            {
                uint route = actor.Record.Length >= 44 ? BitConverter.ToUInt32(actor.Record, 0x28) : 0;
                var raw = Convert.FromHexString(hex); raw.CopyTo(actor.Record, 0);
                if (!actor.Structure) Put32(actor.Record, 0x28, route);
                uint reference = actor.Record.Length >= 32 ? BitConverter.ToUInt32(actor.Record, 0x1c) : 0;
                if (translated.TryGetValue(reference, out uint mapped)) Put32(actor.Record, 0x1c, mapped);
            }
            for (int i = 0; i < workers.Count; i++) Restore(workers[i], initial.GetProperty("workers")[i].GetString()!);
            for (int i = 0; i < receivers.Length; i++) Restore(receivers[i], initial.GetProperty("receivers")[i].GetString()!);
            var blocks = (byte[][])typeof(Skirmish).GetField("_aiBlocks", flags)!.GetValue(battle)!;
            var block = blocks[rules.PlayerSlot]; block[0x9df] = 1;
            Convert.FromHexString(initial.GetProperty("squad").GetString()!).CopyTo(block, 0x9e0);
            if (job == "ore") Put32(block, 0x9e0 + 0x0f, receivers[2].Id);
            var random = (OriginalTerrainCatalog)typeof(Skirmish).GetField("_terrainCatalog", flags)!.GetValue(battle)!;
            random.RandomIndex = initial.GetProperty("rng")[0].GetByte(); random.SecondaryIndex = initial.GetProperty("rng")[1].GetByte();
            object Snapshot() => new
            {
                squad = Convert.ToHexStringLower(block.AsSpan(0x9e0, 0x52)), squad_count = block[0x9df],
                workers = workers.Select(a => Convert.ToHexStringLower(a.Record.AsSpan(0, 54))).ToArray(),
                receivers = receivers.Select(a => Convert.ToHexStringLower(a.Record)).ToArray(),
                resources = new uint[] { battle.Resources.First, battle.Resources.Second, battle.Resources.Third, battle.Resources.Fourth },
                rng = new int[] { random.RandomIndex, random.SecondaryIndex }, time = battle.MessageTime
            };
            bool initialMatches = true;
            for (int i = 0; i < workers.Count; i++)
            {
                var expected = Convert.FromHexString(initial.GetProperty("workers")[i].GetString()!);
                var actual = workers[i].Record.ToArray();
                expected.AsSpan(0x10, 4).CopyTo(actual.AsSpan(0x10)); expected.AsSpan(0x28, 4).CopyTo(actual.AsSpan(0x28));
                initialMatches &= expected.SequenceEqual(actual);
            }
            Check(initialMatches, "C128 initial 54h worker records match, except local chain/route addresses");
            var resources = initial.GetProperty("resources");
            battle.SetResources(new(resources[0].GetUInt32(), resources[1].GetUInt32(), resources[2].GetUInt32(), resources[3].GetUInt32()));
            var loaded = Snapshot(); var frames = new List<object>();
            // Reuse Claude's read-only dump instrument for a matched-input WRK comparison.
            // Capture after step 1, then 149 complete object-update intervals (steps 3..299).
            string dumpFile = ProjectSettings.GlobalizePath($"res://build/c128-wrk-{army}-{job}.json");
            Directory.CreateDirectory(Path.GetDirectoryName(dumpFile)!);
            SoakDump? dump = !stress && System.Environment.GetEnvironmentVariable("C128_SOAK") == "1" ? new("0:149", dumpFile) : null;
            var incoming = new Dictionary<string, string>(); var preCommands = new List<Dictionary<string, string>>();
            var workerRecords = workers.ToDictionary<SkirmishActor, byte[], uint>(a => a.Record, a => a.Id, ReferenceEqualityComparer.Instance);
            for (int step = 1; step <= 300; step++)
            {
                if (stress && step == 161)
                {
                    foreach (var cell in row.GetProperty("forest_cells").EnumerateArray()) map.Cells[cell[1].GetInt32() * map.Width + cell[0].GetInt32()] = ground;
                    if (job == "ore") Put32(receivers[2].Record, 0x24, 0);
                }
                if (stress && step == 225) foreach (var worker in workers.Skip(2)) worker.Record[25] = 0;
                Array.Clear(battle.Diplomacy.Hostile);
                battle.ArrivalSteps(1); frames.Add(Snapshot());
                if ((step & 1) != 0 && dump != null)
                {
                    dump.After(battle, (step - 1) / 2);
                    if (step == 1)
                    {
                        var visited = battle.VisitedRecord;
                        battle.VisitedRecord = record =>
                        {
                            visited?.Invoke(record);
                            if (workerRecords.TryGetValue(record, out uint id)) incoming[id.ToString()] = Convert.ToHexString(record);
                        };
                    }
                    else { preCommands.Add(new(incoming)); incoming.Clear(); }
                }
            }
            if (dump != null)
            {
                var json = System.Text.Json.Nodes.JsonNode.Parse(File.ReadAllText(dumpFile))!;
                for (int i = 0; i < preCommands.Count; i++) json["frames"]![i]!["pre_commands"] = JsonSerializer.SerializeToNode(preCommands[i]);
                File.WriteAllText(dumpFile, json.ToJsonString());
            }
            Check(frames.Count == 300 && battle.MessageTime == 300 && battle.UpdatesRun == 150,
                $"C128 production diagnostic {army} {job} stress={stress}: 300 steps / 150 updates, no identity claim");
            rows.Add(new { army, job, stress, references = actors.Select(a => a.Id).ToArray(), loaded, frames });
        }
        string path = ProjectSettings.GlobalizePath("res://build/worker-squad-world-scene.json"); Directory.CreateDirectory(Path.GetDirectoryName(path)!);
        File.WriteAllText(path, JsonSerializer.Serialize(new { game_commit = "3e83c6fb", rows }, new JsonSerializerOptions { WriteIndented = true }));
        Check(rows.Count == 8, "C128 all eight production diagnostics written");
    }

}
