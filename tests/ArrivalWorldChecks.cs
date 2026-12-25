using System.Text.Json;
using Godot;
using Northwind;

/// <summary>The mode «arrival-world»: the loading of a map (2D9E) and the five steps of an arrival (11087) against the machine code (tools/make_arrival_world_oracle.py, docs/arrival-random.md): the random indices after the loading and after
/// every step, and the record of every object the port has.</summary>
public partial class TestRunner
{
    /// <summary>The objects of these maps the port has no actor for (G102, docs/continuation.md), by map.</summary>
    private static readonly Dictionary<int, string> NoActor = new() { [2] = "ARMY__00:0 ARMY__03:12 ARMY__03:28 ARMY__03:31 ARMY__04:1", [8] = "ARMY__00:0 ARMY__03:28 ARMY__03:31 ARMY__04:1", [6] = "ARMY__00:0 ARMY__03:2 ARMY__03:28 ARMY__03:31 ARMY__04:1" };
    private void ArrivalWorldChecks()
    {
        var templates = GameData.Read<TemplatesData>("res://assets/imported/templates.json"); int previous = MapAssets.Current;
        Skirmish Battle(int map, int player, bool old = false)
        {
            MapAssets.Current = map; var scenario = GameData.Read<ScenarioData>(MapAssets.Path("scenario.json")); var rules = SkirmishMain.CampaignRules(scenario, player); rules.OldLoad = old;
            var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Path("map.json")), scenario, templates, rules); SkirmishMain.StartTweaks(battle); battle.ImprovedAi = false; return battle;
        }
        static byte[] Bytes(JsonElement e, string name) => e.GetProperty(name).EnumerateArray().Select(v => (byte)v.GetInt32()).ToArray();
        try
        {
            using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/arrival-world.json");
            foreach (var way in fixture.RootElement.GetProperty("ways").EnumerateArray())
            {
                int map = way.GetProperty("map").GetInt32(); using var battle = Battle(map, way.GetProperty("player").GetInt32()); var clock = way.GetProperty("clock"); string name = $"Map {map}{(clock.ValueKind == JsonValueKind.Null ? "" : ", the clock runs")}";
                foreach (var phase in way.GetProperty("voice_phase").EnumerateObject()) battle.VoicePhase[int.Parse(phase.Name)] = (byte)phase.Value.GetInt32();
                if (clock.ValueKind != JsonValueKind.Null)
                {
                    int Of(string key) => clock.GetProperty(key).GetInt32();
                    battle.TakeClock(new WorldClock((uint)Of("time"), (byte)Of("wind"), (byte)Of("running"), (byte)Of("objects"), Of("accelerationX"), Of("accelerationY"), (byte)Of("direction")));
                }
                int[] Wind() => [battle.Wind.X, battle.Wind.Y, battle.Wind.AccelerationX, battle.Wind.AccelerationY, battle.Wind.Direction, battle.Clock.Wind];
                bool Blows(JsonElement e) => Wind().SequenceEqual(e.GetProperty("wind").EnumerateArray().Select(v => v.GetInt32()));
                var loaded = way.GetProperty("loaded"); Check(battle.RandomIndices.SequenceEqual(Bytes(loaded, "indices")) && Blows(loaded), $"{name}: the loading leaves [19EB..19ED] = {string.Join("/", battle.RandomIndices)} and the wind {string.Join("/", Wind())}");
                Check(battle.FogMap.Length > 0 && battle.FogMap.All(v => v == 0xff), $"{name}: the loading opens no cell (24E6)"); Records(loaded.GetProperty("records"), "loaded", 0);
                var steps = way.GetProperty("steps").EnumerateArray().ToArray(); int[] tail = [0, 0]; List<string> found = []; var planes = new List<byte[]>();
                battle.ArrivalSteps(5, i =>
                {
                    foreach (var call in steps[i].GetProperty("bytes").EnumerateObject())
                    {   // DEBT (G87, docs/handover-tail.md): the record a handed-over building leaves behind explodes and draws these bytes; the port has no such record yet
                        if (call.Name is "9E41 D784" or "9E41 WRK") tail[0] += call.Value.GetInt32(); else if (call.Name == "9E55 D790") tail[1] += call.Value.GetInt32();
                    }
                    var expected = Bytes(steps[i], "indices"); expected[0] = (byte)(expected[0] - tail[0]); expected[1] = (byte)(expected[1] - tail[1]); planes.Add([.. battle.FogMap]);
                    if (!battle.RandomIndices.SequenceEqual(expected) || !Blows(steps[i])) found.Add($"step {i + 1}: {string.Join("/", battle.RandomIndices)}, expected {string.Join("/", expected)}, the wind {string.Join("/", Wind())}");
                });
                Check(found.Count == 0, $"{name}: every step of 11087 draws as many random bytes as the original and moves the wind as it does ({string.Join("; ", found)})");
                Check(tail.SequenceEqual(map == 2 ? [0, 0] : [18, 9]), $"{name}: the bytes of the records left by the handing over are {tail[0]}/{tail[1]}");
                if (map == 2)
                {   // 1109C: the sound is off in the steps, so 1416B takes no byte 9E69; in the game it does
                    using var other = Battle(2, 0); other.ArrivalSteps(1, _ => other.Raise("ARMY__02.FX", 1, default)); bool silent = other.Sounds.Count == 0 && other.RandomIndices[2] == 0; other.Raise("ARMY__02.FX", 1, default);
                    Check(silent && other.Sounds.Count == 1 && other.RandomIndices[2] == 1, "A sound of the steps of an arrival is not heard and draws nothing; afterwards it does");
                }
                Check(battle.Sounds.Count == 0, $"{name}: an arrival is silent"); var missing = Records(way.GetProperty("records"), "after the steps", map == 8 ? 25 : map == 6 ? 3 : 0);
                // [18DA] cell by cell: that of the port, with what the objects it has no actor for and the records left by the handing over (G87) open
                using var packed = new System.IO.Compression.ZLibStream(new System.IO.MemoryStream(Convert.FromBase64String(way.GetProperty("fog").GetString()!)), System.IO.Compression.CompressionMode.Decompress); using var open = new System.IO.MemoryStream(); packed.CopyTo(open); var plane = open.ToArray();
                var openers = way.GetProperty("openers"); var differs = planes.Select(port =>
                {
                    foreach (var (at, r) in missing) if (openers.TryGetProperty(at, out var by))
                        OriginalVisibilityRules.Reveal(port, (byte)battle.Map.Width, (byte)battle.Map.Height, (byte)by[0].GetInt32(), BitConverter.ToUInt32(r, 4), BitConverter.ToUInt32(r, 8), Convert.FromHexString(templates.Armies[$"ARMY__{r[0]:00}.DAT"].Templates[r[0xe]].RawRecordHex)[0x47], (byte)by[1].GetInt32());
                    return port.Where((v, k) => v != plane[k]).Count();
                }).ToArray();
                Check(plane.Length == battle.FogMap.Length && differs.All(n => n == 0), $"{name}: 81D9 opens the cells of the original in every step ({string.Join(" ", differs)} differ)");

                List<(string, byte[])> Records(JsonElement records, string when, int handedOver)
                {
                    battle.SyncObjectPool(); var wrong = new List<string>(); int same = 0, left = 0; var absent = new SortedSet<string>(); var without = new List<(string, byte[])>();
                    foreach (var entry in records.EnumerateObject())
                    {
                        int at = Convert.ToInt32(entry.Name, 16); var x86 = Convert.FromHexString(entry.Value.GetString()!); var port = battle.ObjectPool.Bytes.Slice(at, x86.Length).ToArray(); var actor = battle.Actors.FirstOrDefault(a => a.PoolRecord == at);
                        if ((sbyte)x86[0x19] < 0 && (x86[0x18] & 2) != 0) { left++; without.Add((entry.Name, x86)); continue; }   // the record left by D1BA (G87)
                        if (actor == null && Enumerable.Range(0, 0x20).All(k => k is 0 or 3 or 0xe or >= 0x10 and < 0x14 || port[k] == 0)) { absent.Add($"ARMY__{x86[0]:00}:{x86[0xe]}"); without.Add((entry.Name, x86)); continue; }   // the port has only the place of it
                        for (int j = 0; j < x86.Length; j++)
                        {
                            if (x86[j] == port[j] || actor is { Structure: false } && j is >= 0x28 and < 0x2c) continue;   // +28, the block of the route: the port attaches the record to its pool of routes at once
                            wrong.Add($"{entry.Name} ARMY__{x86[0]:00}:{x86[0xe]} +{j:X2} {x86[j]:X2}/{port[j]:X2}"); break;
                        }
                        same++;
                    }
                    GD.Print($"ARRIVAL map {map} {when}: {same - wrong.Count} records of {same} are the same, {left} left by the handing over, absent {string.Join(" ", absent)}");
                    Check(wrong.Count == 0 && same > 200, $"{name}, {when}: the records of the objects are those of the original ({string.Join("; ", wrong.Take(6))})");
                    Check(left == handedOver && string.Join(" ", absent) == NoActor[map], $"{name}, {when}: only the known objects have no actor ({string.Join(" ", absent)}, {left} left by the handing over)"); return without;
                }
            }
            foreach (int map in new[] { 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 21, 22 }) { using var battle = Battle(map, map == 7 ? 1 : map == 9 ? 2 : 0); Check(battle.RandomIndices.SequenceEqual(new byte[] { 1, 1, 0 }), $"Map {map}: only the wind draws at the loading ({string.Join("/", battle.RandomIndices)})"); }
            // A save of a version before 10: its journal needs the old loading.
            using (var now = Battle(9, 2)) using (var before = Battle(9, 2, true))
            {
                Check(before.RandomIndices.SequenceEqual(new byte[] { 6, 0, 0 }), $"The old loading of the map 9 draws six bytes for the walls ({string.Join("/", before.RandomIndices)})");
                int Building(Skirmish b) => b.Actors.Count(a => a.Structure && a.Record[0x14] == 0x81); Check(Building(before) < Building(now), $"The old loading has led the buildings with a script out of the state 81h ({Building(before)}), the new one leaves them all in it ({Building(now)})");
                var bytes = SkirmishSave.Inflate(SkirmishSave.Pack(SkirmishSave.Capture(now, "", 9))); BitConverter.GetBytes(9).CopyTo(bytes, 0); var data = SkirmishSave.Unpack(SkirmishSave.Deflate(bytes));
                using var old = SkirmishSave.Restore(data, GameData.Read<MapData>(MapAssets.Path("map.json")), GameData.Read<ScenarioData>(MapAssets.Path("scenario.json")), templates, SkirmishMain.StartTweaks);
                Check(old.Rules.OldLoad && old.Rules.OldOwners && old.RandomIndices.SequenceEqual(before.RandomIndices), "A save of the version 9 is loaded in the old way"); var again = SkirmishSave.Unpack(SkirmishSave.Pack(SkirmishSave.Capture(old, "", 9)));
                Check(JsonSerializer.Deserialize<SkirmishRules>(again.RulesJson)!.OldLoad, "Saved again, it stays so");
                BitConverter.GetBytes(10).CopyTo(bytes, 0); var ten = JsonSerializer.Deserialize<SkirmishRules>(SkirmishSave.Unpack(SkirmishSave.Deflate(bytes)).RulesJson)!; BitConverter.GetBytes(11).CopyTo(bytes, 0); var eleven = JsonSerializer.Deserialize<SkirmishRules>(SkirmishSave.Unpack(SkirmishSave.Deflate(bytes)).RulesJson)!;
                Check(!ten.OldLoad && ten.OldOwners && !eleven.OldLoad && !eleven.OldOwners && eleven.NorthRecruits, "A save of the version 10 keeps the old rules of the foreign mines and of the recruits, one of the version 11 only the last");
            }
        }
        finally { MapAssets.Current = previous; }
    }
}
