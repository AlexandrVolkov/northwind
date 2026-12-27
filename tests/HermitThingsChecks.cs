using Godot;
using Northwind;
using System.Buffers.Binary;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

public partial class TestRunner
{
    /// <summary>The mode «hermit-things» (docs/hermit-things.md): a killed hermit drops the items of the scenario, and a hermit who is given what he asks for, or who is spared, opens his rockfall and shows the manuscript;
    /// every world step goes as in the machine code (tools/verify_hermit_things.py). By the rules of the versions before 29 nothing falls and the way stays shut.</summary>
    private void HermitThingsChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/hermit-things.json"); var root = fixture.RootElement; int previous = MapAssets.Current, every = root.GetProperty("digest_every").GetInt32(), deathAt = root.GetProperty("death_at").GetInt32();
        try
        {
            foreach (var row in root.GetProperty("rows").EnumerateArray())
            {
                string scene = row.GetProperty("scene").GetString()!, name = $"map {row.GetProperty("map")}, {scene}"; int steps = row.GetProperty("steps").GetInt32();
                string fallen = row.GetProperty("fallen").GetRawText(), masks = row.GetProperty("masks").GetRawText();
                var now = HermitThings(row, every, deathAt, false); GD.Print($"hermit-things: {name}: {now}");
                Check(now.Loaded, $"{name}: the items of the participants come from the scenario");
                Check(now.Random == steps && now.Records == steps && now.Held == steps, $"{name}: as the original for {steps} steps: random {now.Random}, records {now.Records}, items {now.Held}");
                Check(now.Fallen == fallen, $"{name}: on the ground {now.Fallen}, in the original {fallen}"); Check(now.Masks == masks, $"{name}: the masks of the rockfall and of the manuscript {now.Masks}, in the original {masks}");
                var old = HermitThings(row, every, deathAt, true);
                Check(scene == "death" ? old.Fallen != fallen : old.Masks != masks, $"{name}: by the old rule {(scene == "death" ? $"nothing falls ({old.Fallen})" : $"the way stays shut ({old.Masks})")}");
            }
        }
        finally { MapAssets.Current = previous; }
    }

    private static (bool Loaded, int Random, int Records, int Held, string Fallen, string Masks) HermitThings(JsonElement row, int every, int deathAt, bool old)
    {
        MapAssets.Current = row.GetProperty("map").GetInt32(); byte owner = row.GetProperty("owner").GetByte(), slot = row.GetProperty("slot").GetByte(); int steps = row.GetProperty("steps").GetInt32(); string scene = row.GetProperty("scene").GetString()!;
        var scenario = GameData.Read<ScenarioData>(MapAssets.Path("scenario.json")); var rules = SkirmishMain.CampaignRules(scenario, owner); rules.OldHermitThings = old;
        using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Path("map.json")), scenario, GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules)
            { ImprovedAi = false, FrameBudgetMs = 0, SearchTimeLimitMs = 0, FlowAdapters = false, PlainPaths = true, NoDebris = true };
        SkirmishMain.StartTweaks(battle); Skirmish.VoiceWithoutSound.CopyTo(battle.VoicePhase, 0);
        int count = row.GetProperty("loaded").GetArrayLength(); string Items(int o) => Convert.ToHexStringLower(battle.SettlementItems((byte)o));
        bool loaded = Enumerable.Range(0, count).All(o => Items(o) == row.GetProperty("loaded")[o].GetString());
        battle.SyncObjectPool(); var hermit = battle.Actors.First(a => a.PoolRecord == row.GetProperty("hermit").GetInt32()); Func<string> marks = () => "";
        if (scene != "death")
        {
            byte[] At(string which) => battle.LooseObjects.Where(l => l.Place == row.GetProperty(which).GetInt32()).Select(l => l.Record).Concat(battle.Actors.Where(a => a.PoolRecord == row.GetProperty(which).GetInt32()).Select(a => a.Record)).First();
            byte[] trap = At("trap"), page = At("scroll"); marks = () => Convert.ToHexStringLower(trap.AsSpan(0x22, 4)) + Convert.ToHexStringLower(page.AsSpan(0x28, 4));
        }
        if (scene == "gift")
        {
            battle.Diplomacy.Relations[slot, owner] = battle.Diplomacy.Relations[owner, slot] = 1;
            var own = battle.SettlementItems(slot); Array.Clear(own); byte[] asked = slot == 6 ? MapAssets.Current switch { 1 => [6, 7], 7 => [0x0e, 0x0d], _ => [0x0c, 0x0d] } : []; asked.CopyTo(own, 0);
            var mine = battle.SettlementItems(owner); Array.Clear(mine); mine[0] = 8;
        }
        else if (scene == "mercy") { battle.SendMessage(5, slot, owner); battle.Diplomacy.Queue[owner, 7] = new DiplomacyMessage { Type = 0x26, Other = slot }; }
        var third = typeof(Skirmish).GetField("_aiRandom3", BindingFlags.NonPublic | BindingFlags.Instance)!; var start = row.GetProperty("start");
        battle.SeedForTest(start[0].GetByte(), start[1].GetByte()); third.SetValue(battle, start[2].GetByte());
        byte[] rng = Convert.FromHexString(row.GetProperty("rng").GetString()!); int random = 0, records = 0, held = 0; bool parted = false, apart = false, other = false; var masks = new List<string>(); string mask = "";
        battle.ArrivalSteps(steps, i =>
        {
            if (!parted && battle.RandomIndices.AsSpan(0, 2).SequenceEqual(rng.AsSpan(i * 3, 2))) random = i + 1; else parted = true;
            if (scene != "death" && marks() is var now && now != mask) { mask = now; masks.Add($"[{i}, \"{now}\"]"); }
            if ((i + 1) % every == 0)
            {
                int k = (i + 1) / every - 1;
                if (!apart && BuildEventsDigest(battle) == row.GetProperty("digests")[k].GetString()) records = i + 1; else apart = true;
                string all = string.Concat(Enumerable.Range(0, count).Select(Items));
                if (!other && Convert.ToHexStringLower(SHA256.HashData(Encoding.ASCII.GetBytes(all)))[..16] == row.GetProperty("held")[k].GetString()) held = i + 1; else other = true;
            }
            third.SetValue(battle, rng[i * 3 + 2]);   // the stand has no sound: 1416B takes no byte there
            if (scene == "death" && i + 1 == deathAt) hermit.Record[0x19] = 0;
        });
        battle.SyncObjectPool();
        var fallen = battle.Actors.Where(a => a.PoolRecord >= 0).Select(a => a.Record).Concat(battle.LooseObjects.Select(l => l.Record)).Where(r => r[3] == slot && r[0] == 0)
            .Select(r => (int)r[14] is var t ? (t, BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(4)) >> 5, BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(8)) >> 5) : default).Order();
        return (loaded, random, records, held, "[" + string.Join(",", fallen.Select(f => $"[{f.Item1},{f.Item2},{f.Item3}]")) + "]", "[" + string.Join(",", masks).Replace(", ", ",") + "]");
    }
}
