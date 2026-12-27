using Godot;
using Northwind;
using System.Buffers.Binary;
using System.Reflection;
using System.Security.Cryptography;
using System.Text.Json;

public partial class TestRunner
{
    /// <summary>The records of the pool as tools/verify_build_events.py digests them: without the links of the pool, the references and, for the castle, the second corner of the order of building.</summary>
    private static string BuildEventsDigest(Skirmish battle, bool fog = false)
    {
        battle.SyncObjectPool(); var all = new SortedDictionary<int, byte[]>();
        foreach (var a in battle.Actors) if (a.PoolRecord >= 0) all[a.PoolRecord] = a.Record[..a.Parameters[0]];
        foreach (var (record, place) in battle.LooseObjects) all[place] = record[..battle.ArmyTemplate(record[0], record[0xe])[0]];   // the last object of a chain keeps the bytes up to the next chain
        using var bytes = new MemoryStream(); Span<byte> at = stackalloc byte[4];
        foreach (var (place, r) in all)
        {
            foreach (int link in new[] { 0x10, 0x1c, 0x28 }) if (r.Length > link && !(link == 0x28 && r.Length == 41)) r.AsSpan(link, Math.Min(4, r.Length - link)).Clear();
            if ((r[0], r[14]) is (1, 2) or (2, 2)) r.AsSpan(0x2d, 4).Clear();
            if ((r[0], r[14]) is (1, 15) or (1, 17) or (2, 10) or (2, 8)) r.AsSpan(0x32, 4).Clear();
            BinaryPrimitives.WriteInt32LittleEndian(at, place); bytes.Write(at); bytes.Write(r);
        }
        if (fog) bytes.Write(battle.FogMap);
        return Convert.ToHexStringLower(SHA256.HashData(bytes.ToArray()))[..16];
    }

    private static string BuildEventsTree(Skirmish battle, int owner = 3)
    {
        byte[] tree = battle.TreeOf(owner); var state = new List<byte>();
        for (int at = 0; at + 16 <= tree.Length && tree[at + 1] != 0xff; at += 16 + 2 * tree[at + 15]) state.AddRange(tree.AsSpan(at, 3));
        return Convert.ToHexStringLower(state.ToArray());
    }

    /// <summary>The mode «build-events» (docs/build-events.md): the ordinary scene of map 1 goes 1020 updates as the machine code does: the random bytes, all the records of the pool and the development tree of the participant 3; by the rule of the
    /// versions before 27 it leaves the original where the AI lays the laboratory.</summary>
    private async Task BuildEventsChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/build-events.json"); var root = fixture.RootElement;
        int updates = root.GetProperty("updates").GetInt32(), every = root.GetProperty("digest_every").GetInt32(); var goal = new Vector2I(root.GetProperty("goal")[0].GetInt32(), root.GetProperty("goal")[1].GetInt32());
        var third = typeof(Skirmish).GetField("_aiRandom3", BindingFlags.NonPublic | BindingFlags.Instance)!;
        var before = (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current);
        int slot = 9960; while (new[] { "game", "campaign", "auto" }.Any(k => File.Exists(SkirmishMain.SlotFile(k, slot)))) slot++;
        async Task<(int Random, int Records, int Trees)> Run(JsonElement row, bool old)
        {
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.LoadPath) = (slot, "Олег", 0, false, true, null);
            var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); scene.ProcessMode = ProcessModeEnum.Disabled; AddChild(scene);
            try
            {
                await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                var battle = scene.Battle; byte seed = (byte)row.GetProperty("seed").GetInt32(); battle.SeedForTest(seed, seed); battle.FrameBudgetMs = 0; battle.SearchTimeLimitMs = 0; battle.Rules.OldBuildEvents = old;
                Skirmish.VoiceWithoutSound.CopyTo(battle.VoicePhase, 0); battle.FlowAdapters = false; battle.PlainPaths = true;   // the stand has no sound; the exceptions of docs/flow.md are off
                battle.Move([battle.Hero.Id], goal);
                byte[] rng = Convert.FromHexString(row.GetProperty("rng").GetString()!); int random = 0, records = 0, trees = 0; bool parted = false, apart = false, other = false;
                for (int n = 0; ; n++)
                {
                    if (n > 0 && n % every == 0)
                    {
                        if (!apart && BuildEventsDigest(battle) == row.GetProperty("digests")[n / every - 1].GetString()) records = n; else apart = true;
                        if (!other && BuildEventsTree(battle) == row.GetProperty("trees")[n / every - 1].GetString()) trees = n; else other = true;
                    }
                    if (n == updates) break;
                    third.SetValue(battle, n == 0 ? seed : rng[(n - 1) * 3 + 2]);   // 1416B returns at once without a sound card, the port draws its byte always
                    battle.Advance(1 / battle.Rules.TicksPerSecond);
                    if (!parted && battle.RandomIndices[..2].AsSpan().SequenceEqual(rng.AsSpan(n * 3, 2))) random = n + 1; else parted = true;
                }
                return (random, records, trees);
            }
            finally
            {
                RemoveChild(scene); scene.QueueFree(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                foreach (string kind in new[] { "game", "campaign", "auto" }) if (File.Exists(SkirmishMain.SlotFile(kind, slot))) File.Delete(SkirmishMain.SlotFile(kind, slot));
            }
        }
        try
        {
            foreach (var row in root.GetProperty("rows").EnumerateArray())
            {
                int seed = row.GetProperty("seed").GetInt32(); var same = await Run(row, false); GD.Print($"build-events: seed {seed}: {same}");
                Check(same == (updates, updates, updates), $"Map 1 goes as the original for {updates} updates, seed {seed}: random, records, tree {same}");
                if (seed != 0) continue;
                var old = await Run(row, true); GD.Print($"build-events: seed {seed}, the rule before 27: {old}");
                Check(old.Random is >= 300 and < 400 && old.Trees < 120, $"By the old rule the streams part where the participant 3 lays its laboratory: {old}");
            }
        }
        finally { (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current) = before; }
    }
}
