using Godot;
using Northwind;
using System.Buffers.Binary;
using System.Reflection;
using System.Text.Json;

public partial class TestRunner
{
    /// <summary>The mode «player-maps» (docs/player-maps.md): a troop of the player with a leader stands near the castle of an enemy or attacks it, and a big one attacks the settlement, on the maps 2 to 9, and every update goes as in the machine code (tools/verify_player_maps.py): the random bytes, all the records of the pool and the fog. PLAYER_MAP=3 takes one map.</summary>
    private void PlayerMapsChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/player-maps.json"); var root = fixture.RootElement; int every = root.GetProperty("digest_every").GetInt32(), previous = MapAssets.Current;
        string only = System.Environment.GetEnvironmentVariable("PLAYER_MAP") ?? "";
        try
        {
            foreach (var row in root.GetProperty("rows").EnumerateArray())
            {
                int updates = row.GetProperty("updates").GetInt32(); string name = $"map {row.GetProperty("map").GetInt32()}, {row.GetProperty("scene").GetString()}"; if (only != "" && !name.StartsWith("map " + only)) continue;
                var (random, records) = PlayerMap(row, updates, every); GD.Print($"player-maps: {name}: random {random}, records {records} of {updates}");
                if (row.TryGetProperty("peace", out _) && row.GetProperty("half").GetBoolean() && random == updates - 1) random++;   // the original leaves after the first frame of the last update, the port finishes it
                Check(random == updates && records == updates, $"With the troop of the player it goes as the original for {updates} updates: {name}: random {random}, records {records}");
            }
            if (only == "")
            {
                foreach (var (map, scene) in new[] { (2, "attack"), (3, "ore"), (1, "town"), (6, "squads"), (7, "squads"), (2, "leave"), (10, "fall") })
                {
                    var row = root.GetProperty("rows").EnumerateArray().First(r => r.GetProperty("map").GetInt32() == map && r.GetProperty("scene").GetString() == scene);
                    int length = row.GetProperty("updates").GetInt32(); var (random, records) = PlayerMap(row, length, every, true); Check(random < length || records < length, $"By the old rules map {map}, {scene} goes another way: random {random}, records {records}");
                }
            }
        }
        finally { MapAssets.Current = previous; }
    }

    /// <summary>An order of the scene «town» as the game gives it: the numbers of the row are the places of the objects in the pool.</summary>
    private static bool TownOrder(Skirmish battle, JsonElement order)
    {
        battle.SyncObjectPool(); int[] v = [.. order.EnumerateArray().Skip(2).Select(x => x.GetInt32())]; SkirmishActor At(int place) => battle.Actors.First(a => a.PoolRecord == place); string kind = order[1].GetString()!;
        if (kind == "shared-war")
        {
            battle.SendMessage(5, (byte)v[1], (byte)v[0]);
            if (!battle.Diplomacy.AtWar(v[0], v[1]) || !battle.Diplomacy.AtWar(battle.Rules.PlayerSlot, v[1]))
                throw new InvalidDataException($"C145 missing common enemy {v[1]}");
            return true;
        }
        if (kind == "message")
        {
            battle.SendMessage((byte)v[0], (byte)v[1], (byte)battle.Rules.PlayerSlot);
            return true;
        }
        if (kind == "war")
        {
            byte player = (byte)battle.Rules.PlayerSlot;
            battle.SendMessage(5, (byte)v[0], player);
            return battle.Diplomacy.AtWar(player, v[0]);
        }
        if (kind == "box") return battle.SelectBox(new(v[0], v[1]), new(v[2], v[3])).Squad == v[4];
        if (kind is "march" or "wood" or "halt" or "strike" or "seize" or "ore")
        {
            byte squad = (byte)v[0]; if (kind == "halt") { battle.Stop(battle.SquadMembers(squad).Select(a => a.Id)); return true; }
            return kind switch
            {
                "march" => battle.SquadMove(squad, new(v[1], v[2])), "wood" => battle.SquadTimber(squad, new(v[1], v[2])), "ore" => battle.SquadMine(squad, At(v[1]).Id),
                "strike" => battle.SquadAttack(squad, At(v[1]).Id), _ => battle.SquadCapture(squad, At(v[1]).Id),
            };
        }
        if (kind == "build")
        {
            var cell = new Vector2I(v[1], v[2]);
            return (v[0] switch { 3 => battle.BuildBarracks(cell), 4 => battle.BuildMill(cell), 6 => battle.BuildMine(cell), 9 => battle.BuildFarm(cell), _ => battle.BuildIndex(v[0], cell) }) != null;
        }
        var actor = At(v[0]);
        switch (kind)
        {
            case "timber": return battle.GatherTimber([actor.Id], new(v[1], v[2])) == 1;
            case "mine": return battle.WorkMine([actor.Id], At(v[1]).Id);
            case "hire":   // a unit that is not invented yet is not in the list of the panel: its byte goes into the queue as in the stand
                return v.Skip(1).All(t => battle.Available(t) ? battle.OrderUnit(actor, t) : OriginalProductionRules.Enqueue(actor.Record, (byte)t)) && battle.StartProduction(actor);
            case "slay": actor.Record[0x19] = (byte)v[1]; return true;
            case "one" or "out": return battle.Move([actor.Id], new(v[1], v[2])) == 1;
            case "go": return battle.StartProduction(actor);
            case "stop": return battle.StopProduction(actor);
            case "hurt": actor.Record[0x19] = (byte)v[1]; return true;
            case "repair": return battle.StartRepair(actor);
            default: return battle.Demolish(actor);
        }
    }

    private (int Random, int Records) PlayerMap(JsonElement row, int updates, int every, bool old = false, bool sound = false)
    {
        MapAssets.Current = row.GetProperty("map").GetInt32(); byte owner = row.GetProperty("owner").GetByte(); var scenario = GameData.Read<ScenarioData>(MapAssets.Path("scenario.json"));
        using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Path("map.json")), scenario, GameData.Read<TemplatesData>("res://assets/imported/templates.json"), SkirmishMain.CampaignRules(scenario, owner))
            { ImprovedAi = false, FrameBudgetMs = 0, SearchTimeLimitMs = 0, FlowAdapters = false, PlainPaths = true, NoDebris = true, NoSound = !sound, NoDefeat = true, TreeKillPercent = 0 };
        battle.Rules.OldPlayerMaps = battle.Rules.OldPanelOrders = battle.Rules.OldHordeOre = battle.Rules.OldFallenBlows = battle.Rules.OldLeave = battle.Rules.OldDragonFire = old; string scene = row.GetProperty("scene").GetString()!; bool leaves = scene == "leave", road = scene.StartsWith("road"); if (leaves) { battle.CampaignFile = Skirmish.TempFile(); battle.CampaignPlace = ((byte)CampaignEpisode.Load().PlaceOf(MapAssets.Current)!.Value.X, (byte)CampaignEpisode.Load().PlaceOf(MapAssets.Current)!.Value.Y); } SkirmishMain.StartTweaks(battle); (sound ? Skirmish.VoiceWithSound : Skirmish.VoiceWithoutSound).CopyTo(battle.VoicePhase, 0); bool script = row.TryGetProperty("orders", out var orders), town = row.TryGetProperty("rich", out _);
        bool rich = town && row.GetProperty("scene").GetString() != "village"; if (town) { uint[] w = [.. row.GetProperty("rich").EnumerateArray().Select(v => v.GetUInt32())]; if (!rich) Check(battle.Resources == new ResourceQuad(w[0], w[1], w[2], w[3]), $"The stores of the map: {battle.Resources}"); battle.SetWallet(0, new(w[0], w[1], w[2], w[3])); } else if (!row.TryGetProperty("peace", out _)) battle.SendMessage(5, row.GetProperty("enemy").GetByte(), owner); for (int slot = 0; slot < 8; slot++) battle.ClearMessage(owner, slot, 5);   // the stand calls F000 alone: a message of war would end the invincible (154E)
        battle.SyncObjectPool(); var places = battle.Actors.Where(a => a.PoolRecord >= 0).ToDictionary(a => a.PoolRecord);
        foreach (var a in row.GetProperty("actors").EnumerateArray())
        {
            int k = a.GetProperty("k").GetInt32(); byte[] raw = Convert.FromHexString(a.GetProperty("raw").GetString()!);
            var actor = battle.SpawnForTest(k, new(a.GetProperty("x").GetInt32(), a.GetProperty("y").GetInt32()), battle.TeamOfSlot(a.GetProperty("slot").GetInt32()), a.GetProperty("army").GetInt32() == 1 ? "ARMY__01.DAT" : "ARMY__02.DAT"); places[a.GetProperty("place").GetInt32()] = actor;
            Check(actor.Record[3] == a.GetProperty("slot").GetInt32() && actor.Record.AsSpan(4, 8).SequenceEqual(raw.AsSpan(4, 8)) && actor.Record[13] == raw[13], $"The place, the plane of the template {k}, map {MapAssets.Current}");
            actor.Record.AsSpan(0x10, 4).CopyTo(raw.AsSpan(0x10)); if (raw.Length >= 0x2c) actor.Record.AsSpan(0x28, 4).CopyTo(raw.AsSpan(0x28));
            bool ordered = BinaryPrimitives.ReadUInt32LittleEndian(raw.AsSpan(0x1c)) != 0; var goal = places[a.GetProperty("goal").GetInt32()]; BinaryPrimitives.WriteUInt32LittleEndian(raw.AsSpan(0x1c), ordered ? goal.Id : 0); raw.CopyTo(actor.Record, 0); if (ordered) actor.Target = goal.Id;
        }
        var third = typeof(Skirmish).GetField("_aiRandom3", BindingFlags.NonPublic | BindingFlags.Instance)!; var start = row.GetProperty("start"); battle.SeedForTest(start[0].GetByte(), start[1].GetByte()); third.SetValue(battle, start[2].GetByte());
        byte[] rng = Convert.FromHexString(row.GetProperty("rng").GetString()!); int random = 0, records = 0; bool parted = false, apart = false, poor = false;
        int change = 0;
        string? parameterMismatch = null;
        bool talk = row.TryGetProperty("diplomacy", out var changes);
        for (int n = 1; n <= updates; n++)
        {
            if (script) foreach (var o in orders.EnumerateArray().Where(o => o[0].GetInt32() + (o[1].GetString() == "build" ? 1 : 0) == n))   // the castle of the original builds in its next turn (FS:51), the port at the click
                {
                    if (sound && o[1].GetString() == "strike")
                    {
                        battle.SyncObjectPool();
                        var target = battle.Actors.FirstOrDefault(a => a.PoolRecord == o[3].GetInt32());
                        if (target == null) throw new InvalidDataException($"C147 missing target at {n}: {o}");
                        GD.Print($"C147 strike tick={n} owner={target.Record[3]} class={battle.PlayerObjectClass(target):X2} war={battle.Diplomacy.AtWar(owner,target.Record[3])}");
                    }
                    bool done = TownOrder(battle, o);
                    if (sound) GD.Print($"C147 order {n} {o} accepted={done}");
                    Check(done || town && !rich, $"The order of the update {n}: {o}");
                }
            if (sound) battle.Sounds.Clear();
            battle.Advance(1 / battle.Rules.TicksPerSecond);
            if (talk)
            {
                if (change + 1 < changes.GetArrayLength() && changes[change + 1][0].GetInt32() == n) change++;
                CompareTalkWorld(battle.Diplomacy, n, changes[change][1], ref parameterMismatch);
            }
            if (!parted && battle.RandomIndices.AsSpan().SequenceEqual(rng.AsSpan((n - 1) * 3, 3))) random = n; else
            {
                if (!parted && sound) GD.Print($"C147 RNG {n} port={Convert.ToHexString(battle.RandomIndices.AsSpan())} x86={Convert.ToHexString(rng.AsSpan((n-1)*3,3))}");
                parted = true;
            }
            if ((n % every == 0 || sound && n == updates) && town)
            {
                if (row.TryGetProperty("research", out var research))
                    ComparePlayerLab(battle, owner, n, research[(n - 1) / every]);
                uint[] want = [.. row.GetProperty("stores")[(n - 1) / every].EnumerateArray().Select(v => v.GetUInt32())], have = [battle.Metal, battle.Wood, battle.Gold, battle.FreePeople, battle.Population.Used];
                if (!poor && !have.SequenceEqual(want)) { poor = true; GD.Print($"player-maps: the stores of the update {n}: {string.Join(" ", have)}, the original {string.Join(" ", want)}"); apart = true; }
            }
            if (n % every == 0 || (leaves || road || sound) && n == updates) { if (!apart && BuildEventsDigest(battle, true) == row.GetProperty("digests")[(n + every - 1) / every - 1].GetString()) records = n; else apart = true; }
        }
        if (row.TryGetProperty("wallet", out var wallet))
        {
            uint[] want = [.. wallet.EnumerateArray().Select(v => v.GetUInt32())], have = [battle.Metal, battle.Wood, battle.Gold];
            Check(old || battle.LeaderSent != null && battle.LeaderAway && have.SequenceEqual(want), $"The leader has left inside the update with half of the stores: {string.Join(" ", have)}, the original {string.Join(" ", want)}");
        }
        if (road) Check(old || battle.LoopState == 3, $"The exit of the map 10 works at the update {updates}: the state {battle.LoopState}");
        if (leaves) System.IO.File.Delete(battle.CampaignFile!);
        if (parameterMismatch != null) Check(false, $"{parameterMismatch}, through {updates} rng={random} records={records}");
        return (random, records);
    }
}
