using System;
using System.Linq;
using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>The siege engines (catapult 16, ballista 26) of the player's settlement ordered to attack a soldier of the enemy in range fire.</summary>
    private void SiegeChecks()
    {
        foreach (int template in new[] { 16, 26 })
        {
            var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
            using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
                GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
            battle.AiEnabled = false;
            // An enemy soldier is brought 6 cells from the engine near the player's castle, away from the other enemies: the original engine backs away from an enemy that is too close (8B5E code 2).
            var foe = battle.Actors.First(a => a.Team == 1 && a.Alive && !a.Structure && !a.Worker);
            Vector2I? at = null; Vector2I foeAt = default;
            for (int r = 6; r <= 12 && at == null; r++)
                for (int dx = -r; dx <= r && at == null; dx++)
                {
                    var c = battle.PlayerCastle.Cell + new Vector2I(dx, r);
                    if (battle.Inside(c + new Vector2I(9, 0)) && battle.CanStand(foe, c) && battle.CanStand(foe, c + new Vector2I(9, 0))) { at = c; foeAt = c + new Vector2I(9, 0); }
                }
            Check(at != null, $"A place for a siege engine {template} in range of an enemy soldier");
            Teleport(battle, foe, (uint)(foeAt.X * 32 + 16), (uint)(foeAt.Y * 32 + 16)); foe.Goal = null; foe.Route.Clear(); foe.Target = 0;
            // The soldiers of the player would kill the enemy before the engine fires: they are taken far away for the check.
            foreach (var mine in battle.Actors.Where(a => a.Team == 0 && a.Alive && !a.Structure && !a.Worker).ToArray()) { mine.Goal = null; mine.Target = 0; mine.Route.Clear(); Teleport(battle, mine, 10 * 32 + 16, (uint)((10 + 2 * (int)(mine.Id & 7)) * 32 + 16)); }
            var engine = battle.SpawnForTest(template, at!.Value, 0);
            battle.Attack([battle.Hero.Id], foe.Id); battle.Attack([battle.Hero.Id], foe.Id);   // the repeated order declares the war
            bool accepted = battle.Attack([engine.Id], foe.Id);
            Check(accepted, "The order to the engine is accepted");
            int before = foe.Health, maxStones = 0;
            for (int t = 0; t < 40 * 18 && maxStones == 0; t++)
            {
                battle.Advance(1 / 18.2); maxStones = Math.Max(maxStones, battle.Stones.Count);
            }
            Check(engine.Alive && maxStones > 0, $"The siege engine {template} fires at the soldier in range (stones in flight {maxStones}, engine at {engine.Cell}, foe at {foe.Cell}); the shot scatters at random, so a single stone need not hit");
        }
    }
}

public partial class TestRunner
{
    /// <summary>ARMY__02.WRK F86 / 1462 around 8227: FS:115 = 8917 lets the crew of a machine below half of its condition out (it dies at once) and leaves the machine empty (no 8227);
    /// the hit kind 2 at the death throws the debris (FS:19).</summary>
    private void SiegeCrewChecks()
    {
        foreach (int template in new[] { 16, 26 })
        {
            var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
            using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
                GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
            battle.AiEnabled = false;
            Vector2I? at = null;
            for (int r = 5; r <= 12 && at == null; r++)
                for (int dx = -r; dx <= r && at == null; dx++) { var c = battle.PlayerCastle.Cell + new Vector2I(dx, r); if (battle.Inside(c) && battle.CanStand(battle.Hero, c)) at = c; }
            Check(at != null, $"A place for the siege machine {template}");
            var engine = battle.SpawnForTest(template, at!.Value, 0);
            Check(engine.Record[0x31] == 0 && engine.Record[0x32] == engine.Record[0], $"The new machine {template} has its crew: +31 = {engine.Record[0x31]:X} (the militia), +32 = {engine.Record[0x32]} = its army {engine.Record[0]} (AH = 0, FD3)");
            for (int t = 0; t < 4; t++) battle.Advance(1 / 18.2);
            Check(engine.Alive && engine.Record[0x31] == 0 && engine.Record[0x0f] == 7, $"A whole machine keeps its crew and runs 8227 (+31 = {engine.Record[0x31]:X}, +0F = {engine.Record[0x0f]:X})");
            byte full = engine.Parameters[0x45], half = (byte)(full >> 1);
            engine.Record[0x19] = (byte)(half - 1);
            int crewBefore = battle.Actors.Count(a => a.Source.TemplateFile == "ARMY__02.DAT" && a.Source.TemplateIndex == 0);
            battle.Advance(1 / 18.2);
            var crew = battle.Actors.Where(a => a.Source.TemplateFile == "ARMY__02.DAT" && a.Source.TemplateIndex == 0).Skip(crewBefore).ToList();
            Check(engine.Record[0x31] == 0xff && engine.Record[0x19] == half - 1 + half && engine.Record[0x0f] == 0 && crew.Count == 1 && !crew[0].Alive && crew[0].Dying && crew[0].Removed && crew[0].Record[3] == engine.Record[3]
                && (crew[0].Cell - engine.Cell).Length() < 4,
                $"8917: below half ({half - 1} < {half}) the machine gains {half} ({engine.Record[0x19]}), +31 = {engine.Record[0x31]:X}, +0F = {engine.Record[0x0f]}, and its crew gets out beside it and dies at once ({crew.Count} made, alive {crew.FirstOrDefault()?.Alive}, dying {crew.FirstOrDefault()?.Dying}, at {crew.FirstOrDefault()?.Cell} by {engine.Cell})");
            var foe = battle.Actors.First(a => a.Team == 1 && a.Alive && !a.Structure && !a.Worker);
            battle.Attack([battle.Hero.Id], foe.Id); battle.Attack([battle.Hero.Id], foe.Id);   // the repeated order declares the war
            bool ordered = battle.Attack([engine.Id], foe.Id); var cell = engine.Cell;
            for (int t = 0; t < 40; t++) battle.Advance(1 / 18.2);
            Check(ordered && engine.Cell == cell && engine.Record[0x14] == 0 && engine.Target == 0 && engine.Record[0x31] == 0xff,
                $"An empty machine does not act on an order (accepted {ordered}; 8917: +14 = 0 (+1C, which the order wrote, is kept), no 8227; at {engine.Cell} from {cell}, +14 = {engine.Record[0x14]:X}, +1C = {System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(engine.Record.AsSpan(0x1c))}, target {engine.Target})");
            int requests = battle.EffectRequests.Count;
            engine.Record[0x19] = 0; engine.Record[0x17] = (byte)((2 << 3) | 1);
            battle.Advance(1 / 18.2);   // 90EF at the next turn finds the health 0
            var thrown = battle.EffectRequests.Skip(requests).Select(e => e.Type).Where(k => k is >= 0x16 and <= 0x18).ToArray();   // the smoke 8Bh of the buildings comes in the same update
            var expected = template == 16 ? new byte[] { 0x16, 0x17, 0x18 } : [0x16, 0x18];
            int Live(byte type) => battle.Fx.Records(engine.Record[0], type).Count;
            Check(thrown.SequenceEqual(expected) && expected.All(k => Live(k) > 0), $"FD9: the machine {template} killed by the hit kind 2 throws the debris {string.Join(",", thrown.Select(k => k.ToString("X")))} (live in the pool: 16h {Live(0x16)}, 17h {Live(0x17)}, 18h {Live(0x18)})");
        }
    }

    /// <summary>8917's empty machine (897E..89F0): a militiaman of the player ordered at an empty machine of the enemy visits it (839F → 8A7F, its AH = 5 lets a template with DAT[40] bit 1000h in),
    /// waits at it (+17 bit 40h), and the machine takes him (C4CD, CAEE): he is gone, the machine is the player's with his template as the crew and its full condition (D1BA).</summary>
    private void SiegeBoardingChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        battle.AiEnabled = false;
        Vector2I? at = null;
        for (int r = 5; r <= 12 && at == null; r++)
            for (int dx = -r; dx <= r && at == null; dx++) { var c = battle.PlayerCastle.Cell + new Vector2I(dx, r); if (battle.Inside(c) && battle.Inside(c + new Vector2I(3, 0)) && battle.CanStand(battle.Hero, c) && battle.CanStand(battle.Hero, c + new Vector2I(3, 0))) at = c; }
        Check(at != null, "A place for an empty machine and a militiaman");
        var engine = battle.SpawnForTest(16, at!.Value, 1);
        engine.Record[0x19] = (byte)((engine.Parameters[0x45] >> 1) - 1);
        battle.Advance(1 / 18.2);
        var militia = battle.SpawnForTest(0, at.Value + new Vector2I(3, 0), 0);
        Check(engine.Record[0x31] == 0xff && militia.Alive, $"The enemy's machine is empty (+31 = {engine.Record[0x31]:X})");
        // «Захватить» (the militia's slot 3, mode 6 → 52A6 on the machine): [0D] needs bit 10h (DAT[40] 10000h) and (& 3) != 2.
        byte me = (byte)battle.Rules.PlayerSlot, them = engine.Record[3];
        battle.Diplomacy.Hostile[me] &= ~(1u << them);
        byte before = militia.Record[0x14];
        Check(!battle.OrderCapture(militia, engine.Id) && militia.Record[0x14] == before, $"52A6 refuses a peaceful neighbour's machine ([0D] = {battle.PlayerObjectClass(engine):X})");
        Check(!battle.OrderCapture(militia, battle.Hero.Id) && militia.Record[0x14] == before, $"52A6 refuses an object without class bit 10h ([0D] = {battle.PlayerObjectClass(battle.Hero):X})");
        battle.Diplomacy.Hostile[me] |= 1u << them;
        bool ordered = battle.OrderCapture(militia, engine.Id) && System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(militia.Record.AsSpan(0x1c)) == engine.Id && (militia.Record[0x14] & 0xf8) == 0x58;
        Check(ordered, $"52A6 at war: +1C = the machine, +14 = 58h ({militia.Record[0x14]:X})");
        int t = 0;
        for (; t < 30 * 18 && engine.Team != 0 && militia.Alive; t++) battle.Advance(1 / 18.2);
        for (int k = 0; k < 4; k++) battle.Advance(1 / 18.2);
        Check(ordered && engine.Team == 0 && engine.Record[3] == battle.Rules.PlayerSlot && engine.Record[0x31] == 0 && engine.Record[0x32] == militia.Record[0] && engine.Record[0x19] == engine.Parameters[0x45]
            && (militia.Removed || !battle.Actors.Contains(militia)),
            $"The militiaman boards the empty machine (after {t} updates): team {engine.Team}, +3 = {engine.Record[3]}, +31 = {engine.Record[0x31]:X}, +32 = {engine.Record[0x32]}, +19 = {engine.Record[0x19]}/{engine.Parameters[0x45]}; the militiaman alive {militia.Alive}, removed {militia.Removed}, +17 = {militia.Record[0x17]:X}, +30 = {militia.Record[0x30]:X}, state {militia.Record[0x14] & 7}, at {militia.Cell} by {engine.Cell}");
    }

    /// <summary>The bewitched warrior (ARMY__01 19, the table of the horsemen) of the player attacks a soldier of the enemy that is brought near.</summary>
    private void BewitchedChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        battle.AiEnabled = false;
        var foe = battle.Actors.First(a => a.Team == 1 && a.Alive && !a.Structure && !a.Worker);
        Vector2I? at = null;
        for (int r = 6; r <= 12 && at == null; r++)
            for (int dx = -r; dx <= r && at == null; dx++) { var c = battle.PlayerCastle.Cell + new Vector2I(dx, r); if (battle.Inside(c + new Vector2I(4, 0)) && battle.CanStand(foe, c) && battle.CanStand(foe, c + new Vector2I(4, 0))) at = c; }
        Check(at != null, "A place for the bewitched warrior and an enemy soldier 4 cells away");
        var warrior = battle.SpawnForTest(19, at!.Value, 0, "ARMY__01.DAT");
        Teleport(battle, foe, (uint)((at.Value.X + 4) * 32 + 16), (uint)(at.Value.Y * 32 + 16)); foe.Goal = null; foe.Route.Clear(); foe.Target = 0;
        battle.Attack([battle.Hero.Id], foe.Id); battle.Attack([battle.Hero.Id], foe.Id);
        battle.Attack([warrior.Id], foe.Id);
        int before = foe.Health;
        for (int t = 0; t < 30 * 18 && foe.Alive && foe.Health >= before; t++) battle.Advance(1 / 18.2);
        Check(warrior.Alive && (!foe.Alive || foe.Health < before), $"The bewitched warrior hurts the soldier (brain-led {battle.IsBrainLed(warrior)}, health {before} → {foe.Health}, warrior {warrior.Cell}, foe {foe.Cell})");
    }

    /// <summary>The chained warrior (ARMY__01.WRK F64) only turns its frame: it never walks, whatever the order, and its frame stays in 907h..911h.</summary>
    private void ChainedWarriorChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        battle.AiEnabled = false;
        Vector2I? at = null;
        for (int r = 6; r <= 12 && at == null; r++)
            for (int dx = -r; dx <= r && at == null; dx++) { var c = battle.PlayerCastle.Cell + new Vector2I(dx, r); if (battle.Inside(c + new Vector2I(4, 0)) && battle.CanStand(battle.Hero, c) && battle.CanStand(battle.Hero, c + new Vector2I(4, 0))) at = c; }
        Check(at != null, "A place for the chained warrior");
        // The first map holds no chained warrior and the template 20 has no seed for a spawn: a swordsman gets the script offset F64 in its template copy.
        var warrior = battle.SpawnForTest(0, at!.Value, 0, "ARMY__01.DAT");
        warrior.Parameters = (byte[])warrior.Parameters.Clone(); System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(warrior.Parameters.AsSpan(0x3b), 0xf64);
        System.Buffers.Binary.BinaryPrimitives.WriteUInt16LittleEndian(warrior.Record.AsSpan(1), 0x907);
        battle.Move([warrior.Id], at.Value + new Vector2I(4, 0));
        var frames = new HashSet<ushort>(); var start = warrior.Cell;
        for (int t = 0; t < 200; t++) { battle.Advance(1 / 18.2); frames.Add(warrior.Frame); }
        Check(warrior.Cell == start && !warrior.Stepping && frames.Count >= 5 && frames.All(f => f is >= 0x907 and < 0x912), $"The chained warrior does not walk and turns its frame in 907h..911h ({frames.Count} frames, {warrior.Cell})");
    }

    /// <summary>A worker with an order of the walk is led by the original brain (the state 1 = 8273, the route by 7FA7) and arrives at its place.</summary>
    private void WorkerWalkChecks()
    {
        using var battle = CreateFundedSkirmish();
        var worker = Recruit(battle, true) ?? throw new InvalidOperationException("Could not hire a worker");
        var goal = worker.Cell + new Vector2I(-6, 3);
        Check(battle.Move([worker.Id], goal) == 1, "The worker accepts an order of the walk");
        bool led = false; long before = Skirmish.OriginalBrainSteps;
        for (int t = 0; t < 40 * 18 && worker.Goal != null; t++) { battle.Advance(1 / 18.2); led |= battle.IsBrainLed(worker); }
        Check(led && Skirmish.OriginalBrainSteps > before, $"The walking worker is led by the original brain ({Skirmish.OriginalBrainSteps - before} steps)");
        Check(worker.Goal == null && Math.Max(Math.Abs(worker.Cell.X - goal.X), Math.Abs(worker.Cell.Y - goal.Y)) <= 5, $"The worker reaches the place of the order ({worker.Cell} of {goal})");
    }

    /// <summary>Two skirmishes of the same data and the same fixed step give the same world after the same updates (the base of the equivalence of the saves: docs/port-saves.md).</summary>
    private void DeterminismChecks()
    {
        static string Fingerprint(Skirmish battle)
        {
            using var hash = System.Security.Cryptography.IncrementalHash.CreateHash(System.Security.Cryptography.HashAlgorithmName.SHA256);
            foreach (var a in battle.Actors) { hash.AppendData(a.Record); hash.AppendData(BitConverter.GetBytes(a.Health)); hash.AppendData(BitConverter.GetBytes(a.Alive)); }
            hash.AppendData(BitConverter.GetBytes(battle.Wood)); hash.AppendData(BitConverter.GetBytes(battle.Metal)); hash.AppendData(BitConverter.GetBytes(battle.Gold));
            hash.AppendData(BitConverter.GetBytes(battle.Actors.Count)); hash.AppendData(battle.FogMap);
            return Convert.ToHexString(hash.GetHashAndReset());
        }
        string[] prints = new string[2];
        for (int run = 0; run < 2; run++)
        {
            var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.Fauna = true;
            using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
                GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
            for (int t = 0; t < 300; t++) battle.Advance(1 / 18.2);
            prints[run] = Fingerprint(battle);
            // The same orders of the player (the hero walks, a worker is hired and sent to the timber) and 600 more updates.
            battle.GrantPeople(5); battle.QueueWorker();
            battle.Move([battle.Hero.Id], battle.Hero.Cell + new Vector2I(6, 4));
            for (int t = 0; t < 600; t++)
            {
                battle.Advance(1 / 18.2);
                if (t == 200 && battle.Actors.FirstOrDefault(a => a.Team == 0 && a.Worker && a.Alive) is { } worker)
                {
                    Vector2I? tree = null;
                    for (int r = 1; r < 14 && tree == null; r++) for (int dy = -r; dy <= r && tree == null; dy++) for (int dx = -r; dx <= r && tree == null; dx++)
                        if (Math.Max(Math.Abs(dx), Math.Abs(dy)) == r && battle.Harvestable(worker.Cell + new Vector2I(dx, dy))) tree = worker.Cell + new Vector2I(dx, dy);
                    if (tree != null) battle.GatherTimber([worker.Id], tree.Value);
                }
            }
            prints[run] += Fingerprint(battle);
        }
        Check(prints[0] == prints[1], $"Two runs of the same skirmish with the same orders give the same world after 900 updates ({prints[0][..12]} / {prints[1][..12]})");
    }

    private static string WorldFingerprint(Skirmish battle)
    {
        using var hash = System.Security.Cryptography.IncrementalHash.CreateHash(System.Security.Cryptography.HashAlgorithmName.SHA256);
        foreach (var a in battle.Actors) { hash.AppendData(a.Record); hash.AppendData(BitConverter.GetBytes(a.Health)); hash.AppendData(BitConverter.GetBytes(a.Alive)); }
        hash.AppendData(BitConverter.GetBytes(battle.Wood)); hash.AppendData(BitConverter.GetBytes(battle.Metal)); hash.AppendData(BitConverter.GetBytes(battle.Gold));
        hash.AppendData(BitConverter.GetBytes(battle.Actors.Count)); hash.AppendData(battle.FogMap);
        return Convert.ToHexString(hash.GetHashAndReset());
    }

    /// <summary>The save by replay (docs/port-saves.md, variant 3): the journal of a played skirmish, run on a fresh one, gives the same world.</summary>
    private void ReplaySaveChecks()
    {
        Skirmish New()
        {
            var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.Fauna = true;
            return new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
                GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        }
        string played; List<ReplayEvent> journal; List<long> cuts; bool gathered = false, dug = false; int pits; SkirmishSave.Data capture;
        using (var battle = New())
        {
            battle.Recording = true; battle.SearchTimeLimitMs = 0.02;   // the clock cuts the route searches of the played game: the journal keeps where
            for (int t = 0; t < 120; t++) battle.Advance(1 / 18.2);
            battle.GrantPeople(5); battle.QueueWorker();
            battle.Move([battle.Hero.Id], battle.Hero.Cell + new Vector2I(6, 4));
            for (int t = 0; t < 700; t++)
            {
                battle.Advance(t % 7 == 0 ? 0.11 : 1 / 18.2);   // frames of different length
                if (!gathered && t >= 150 && battle.Actors.FirstOrDefault(a => a.Team == 0 && a.Worker && a.Alive) is { } worker)
                {
                    Vector2I? tree = null;
                    for (int r = 1; r < 14 && tree == null; r++) for (int dy = -r; dy <= r && tree == null; dy++) for (int dx = -r; dx <= r && tree == null; dx++)
                        if (Math.Max(Math.Abs(dx), Math.Abs(dy)) == r && battle.Harvestable(worker.Cell + new Vector2I(dx, dy))) tree = worker.Cell + new Vector2I(dx, dy);
                    if (tree != null) { battle.GatherTimber([worker.Id], tree.Value); gathered = true; }
                }
                if (t == 400) { battle.Paused = true; battle.Advance(1); battle.Paused = false; }
                if (t == 500) battle.Stop([battle.Hero.Id]);
                if (t == 520) battle.QueueWorker();
                if (t == 530) battle.CancelRecruitment();
                if (t == 560) battle.BuildMill(battle.PlayerCastle.Cell + new Vector2I(-9, 5));
                if (t == 600) battle.StartRepair(battle.PlayerCastle);
                if (!dug && t >= 520 && battle.Actors.FirstOrDefault(a => a.Team == 0 && a.Alive && battle.CanDig(a)) is { } digger)
                    for (int k = 0; k < 625 && !dug; k++) { var at = digger.Cell + new Vector2I(k % 25 - 12, k / 25 - 12); dug = battle.ProbePlaceable(digger, at).Status == ConstructionPlacementStatus.Clear && battle.OrderDig(digger, at); }
            }
            pits = battle.Actors.Count(Skirmish.IsWorkerPit);
            played = WorldFingerprint(battle); journal = [.. battle.Journal]; cuts = [.. battle.SearchCuts]; capture = SkirmishSave.Capture(battle, "Схватка: проверка сохранения");
        }
        Check(journal.Count(e => e.Op == "Ticks") >= 5 && journal.Any(e => e.Op == "Move") && journal.Any(e => e.Op == "GatherTimber") && journal.Any(e => e.Op == "OrderDig") && pits == 1 && journal.Any(e => e.Op == "Pause") && journal.Any(e => e.Op == "Queue") && journal.Any(e => e.Op == "Cancel") && journal.Any(e => e.Op == "BuildMill"), $"The journal holds the updates and the orders ({journal.Count} events)");
        using var again = New();
        GD.Print($"Replay: the clock cut {cuts.Count} route searches of the played game (kept in the journal)");
        again.Replay(journal, cuts);
        Check(WorldFingerprint(again) == played, "The journal run on a fresh skirmish gives the world of the played one");
        string path = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "northwind_test_save", "game_00.sav");
        SkirmishSave.Write(path, capture, again, default, (3, 2));
        long withState = new System.IO.FileInfo(path).Length;
        Check(withState > SkirmishObjectPool.Owners * SkirmishObjectPool.Span, $"The save file holds the state record 0x11 after the records of the port ({withState} bytes)");
        { var d = new FileSaveDos(path); var ds = new byte[0x7000]; var b = new OriginalSaveContainer(ds, d); b.Find((2u << 24) | (3u << 16) | 0x11); Check(!b.Cf, "The state record 0x11 has the key of the place of the map ((y << 24) | (x << 16) | 11h)"); d.Close(); }
        var read = SkirmishSave.Read(path);
        Check(read.Journal.Count == journal.Count && read.Title == capture.Title && read.Switches.Count == capture.Switches.Count, $"The save file holds the journal ({read.Journal.Count} events, {new System.IO.FileInfo(path).Length} bytes)");
        using var loaded = SkirmishSave.Restore(read, GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"), GameData.Read<TemplatesData>("res://assets/imported/templates.json"));
        var differing = SkirmishSave.VerifyState(path, loaded, (3, 2));
        GD.Print($"State 0x11 check after the load: {(differing == null ? "no record" : string.Join(",", differing))}");
        Check(differing != null && differing.Length == 0, "The state record 0x11 of the file agrees with the loaded world in every region (the replay gives back the saved world)");
        Check(WorldFingerprint(loaded) == played, "The world loaded from the save file is the world of the played game");
        if (System.Environment.GetEnvironmentVariable("KEEP_SAVE") != "1") System.IO.File.Delete(path);
        // Every order that is written can be read: the button «Построить» of a producer, and the orders to an object that is dead by then (the castle has fallen: PlayerCastle is Nobody, or a building Find no longer gives)
        using (var battle = New())
        {
            battle.Recording = true; battle.GrantPeople(5); battle.QueueWorker(); battle.CancelRecruitment(); battle.Advance(1); battle.StartProduction(battle.PlayerCastle); battle.Advance(1);
            var dead = SkirmishActor.Nobody; var cell = battle.Hero.Cell;
            battle.StartProduction(dead); battle.CancelRecruitment(dead); battle.StartRepair(dead); battle.Demolish(dead); battle.SetGateMode(dead, 1); battle.OrderCapture(dead, 0); battle.OrderDig(dead, cell); battle.OrderLeaderBuild(dead, cell);
            if (battle.ResearchRows() is { Count: > 0 } rows) battle.StartResearch(dead, rows[0]);
            battle.Journal.Add(new ReplayEvent("Queue", [dead.Id], [10])); battle.Advance(1); string world = WorldFingerprint(battle), failed = "";
            using var after = New(); try { after.Replay(battle.Journal); } catch (Exception e) { failed = e.GetType().Name + ": " + e.Message; }
            Check(failed == "" && WorldFingerprint(after) == world, $"The journal with «Построить» and with orders to dead objects is read ({battle.Journal.Count(e => e.Op != "Ticks")} orders{failed})");
        }
        // The record is the memory of the pool: a unit that is gone leaves its last bytes there, whenever the world was saved before (the state record 0x11 of the save compares the whole pool)
        using (var battle = New())
        {
            battle.SyncObjectPool(); var gone = battle.Actors.First(a => a.Team == 0 && a.Alive && !a.Structure && !a.Hero && a.PoolRecord >= 0); int at = gone.PoolRecord;
            gone.Record[0x16] ^= 0x5a; battle.DetachFromPool(gone);
            Check(gone.PoolRecord < 0 && battle.ObjectPool.Bytes[at + 0x16] == gone.Record[0x16], "A unit taken out of the chain leaves its last bytes in the pool");
        }
        // A producer that falls loses the order in work only (ARMY__02.WRK 2D1: +22 = FFh); the orders behind it stay in the record and they are not made while the first slot is empty
        using (var battle = New())
        {
            var home = battle.PlayerCastle; for (int k = 0; k < 4; k++) battle.QueueWorker(); home.Record[0x22] = 0xff; home.Record[0x27] = 0xff; string failed = "";
            try { for (int t = 0; t < 8; t++) battle.Advance(1 / 36.4); } catch (Exception e) { failed = e.GetType().Name; }
            Check(failed == "" && battle.RecruitmentCount == 3 && battle.RecruitmentTemplate == null && battle.RecruitmentText != "", $"A queue without its first order makes nothing in eight updates ({battle.RecruitmentCount} behind it) {failed}");
        }
        // 11B4E heals the craters outside the screen: the world depends on the camera, which is no order. The save keeps the craters that were in view, and the replay (whose camera does not move) leaves the same ones
        {
            void Craters(Skirmish b)
            {
                var properties = Convert.FromHexString(b.Map.SegmentPropertiesHex); int crater = Enumerable.Range(0, properties.Length / 8).First(t => (properties[t * 8 + 1] & 0xf) == 3);
                for (int k = 0; k < b.Map.Cells.Length; k++) if ((properties[(b.Map.Cells[k] & 0xffff) * 8] & 7) == 0) b.Map.Cells[k] = b.Map.Cells[k] & 0xffff0000 | (uint)crater;
            }
            string Ground(Skirmish b) => string.Join(',', b.Map.Cells) + b.RandomIndex + "/" + b.SecondaryIndex;
            Skirmish Load(SkirmishSave.Data data) => SkirmishSave.Restore(data, GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"), GameData.Read<TemplatesData>("res://assets/imported/templates.json"), Craters);
            using var battle = New(); Craters(battle); battle.Recording = true;
            for (int t = 0; t < 150; t++) { battle.ViewCorner = new Vector2I(t % 100, 100 - t % 100); battle.Advance(1 / 36.4); }
            var data = SkirmishSave.Unpack(SkirmishSave.Pack(SkirmishSave.Capture(battle, "", 1)));
            using var back = Load(data); using var blind = Load(data with { HealKept = null });
            Check(battle.HealKept.Count > 3 && Ground(back) == Ground(battle) && back.HealKept.SequenceEqual(battle.HealKept) && Ground(blind) != Ground(battle), $"The craters heal the same after the load, wherever the camera was ({battle.HealKept.Count} kept in view)");
        }
        var sources = System.IO.Directory.GetFiles(ProjectSettings.GlobalizePath("res://scripts"), "Skirmish*.cs").Select(System.IO.File.ReadAllText).ToArray();
        var written = sources.SelectMany(t => System.Text.RegularExpressions.Regex.Matches(t, "LogOrder\\(\"(\\w+)\"").Select(m => m.Groups[1].Value)).Distinct().ToArray(); string reader = sources.First(t => t.Contains("public void Replay("));
        var unread = written.Where(op => !System.Text.RegularExpressions.Regex.IsMatch(reader, $"case [^:]*\"{op}\"")).ToArray();
        Check(written.Length > 30 && unread.Length == 0, $"Each of the {written.Length} kinds of orders written to the journal has its repeat ({string.Join(", ", unread)})");
    }

    /// <summary>The files of the maps of the campaign (docs/campaign-plan.md): the first map lies where it lay, the second in assets/imported/maps/02 with its own scenario.</summary>
    private void MapAssetsChecks()
    {
        Check(MapAssets.Dir(1) == "res://assets/imported" && MapAssets.Dir(2) == "res://assets/imported/maps/02" && MapAssets.Current == 1, "The first map keeps its place, the second has its own directory");
        Check(MapAssets.Exists(1) && MapAssets.Exists(2), "The files of the maps 1 and 2 are in the project");
        var map = GameData.Read<MapData>(MapAssets.Dir(2) + "/map.json"); var scenario = GameData.Read<ScenarioData>(MapAssets.Dir(2) + "/scenario.json");
        Check(map.Width == 128 && map.Height == 128 && scenario.Slots.Length == 8, $"The map 2 is 128x128 with 8 participants ({map.Width}x{map.Height}, {scenario.Slots.Length})");
        var counts = scenario.Slots.ToDictionary(sl => sl.SlotIndex, sl => sl.Objects.Length);
        Check(counts[0] == 0 && counts[3] == 152 && counts[5] == 37 && counts[4] == 5, $"The participants of the map 2: the slot 0 is empty (the hero comes from the campaign), 3 → {counts[3]}, 4 → {counts[4]}, 5 → {counts[5]}");
        Check(GD.Load<Texture2D>(MapAssets.Dir(2) + "/terrain.png") != null && GD.Load<Texture2D>(MapAssets.Dir(2) + "/minimap.png") != null, "The tiles and the minimap of the map 2 load");
    }

    /// <summary>The map 2 as an observer: the participants of the scenario run without the player (the slot 0 is empty: the hero and the army come from the campaign).</summary>
    private void Map2ObserverChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.Fauna = true; rules.HordeSlot = 4; rules.EnemySlot = 3; rules.RivalSlot = -1;
        using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(2) + "/map.json"), GameData.Read<ScenarioData>(MapAssets.Dir(2) + "/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        var teams = battle.Actors.GroupBy(a => a.Team).ToDictionary(g => g.Key, g => g.Count());
        Check(!battle.HasPlayer && teams.GetValueOrDefault(1) == 152 && teams.GetValueOrDefault(4) > 0, $"The map 2 loads without the player: Sergey 152 objects, the animals {teams.GetValueOrDefault(4)}");
        for (int t = 0; t < 400; t++) battle.Advance(1 / 18.2);
        Check(battle.Outcome == "" && battle.Actors.Count(a => a.Team == 1 && a.Alive) > 100, $"The map 2 runs for 400 updates without the player and without exceptions ({battle.Actors.Count(a => a.Team == 1 && a.Alive)} of the army of Sergey alive)");
    }

    /// <summary>The hero of the first map goes to the second one through the record (place, 0x22) of a save file (docs/campaign-transition.md): <see cref="Skirmish.SendToMap"/> and <see cref="Skirmish.ReceiveFromMap"/>.</summary>
    private void CampaignCarryChecks()
    {
        string path = System.IO.Path.Combine(System.IO.Path.GetTempPath(), $"nw-carry-{System.Environment.ProcessId}.sav"); if (System.IO.File.Exists(path)) System.IO.File.Delete(path);
        var templates = GameData.Read<TemplatesData>("res://assets/imported/templates.json");
        var rules1 = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        using var first = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(1) + "/map.json"), GameData.Read<ScenarioData>(MapAssets.Dir(1) + "/scenario.json"), templates, rules1);
        var hero = first.Hero; var before = first.Resources;
        var dos = new FileSaveDos(path);
        bool sent = first.SendToMap(hero, 1, 0, 40 * 32, 60 * 32, dos);
        var soldier = first.Actors.First(a => a.Team == 0 && a.Alive && !a.Structure && !a.Worker && !a.Hero && a.Source.TemplateFile == "ARMY__02.DAT");
        bool soldierSent = first.SendToMap(soldier, 1, 0, 41 * 32, 60 * 32, dos); dos.Close();
        Check(soldierSent, $"A soldier ({soldier.Source.TemplateName}) goes with the hero");
        Check(sent && !hero.Alive && System.IO.File.Exists(path), $"The hero leaves the first map through the record of the save file ({(sent ? "sent" : "refused")}, {(System.IO.File.Exists(path) ? new System.IO.FileInfo(path).Length : 0)} bytes)");
        var rules2 = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules2.Fauna = true; rules2.HordeSlot = 4; rules2.EnemySlot = 3; rules2.RivalSlot = -1;
        using var second = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(2) + "/map.json"), GameData.Read<ScenarioData>(MapAssets.Dir(2) + "/scenario.json"), templates, rules2);
        var wrongPlace = second.ReceiveFromMap(2, 0, new FileSaveDos(path));
        Check(wrongPlace.Count == 0 && !second.HasPlayer, "Another place of the campaign gets nobody");
        var baseline = second.Resources; byte randomBefore = second.RandomIndex, secondaryBefore = second.SecondaryIndex; var dos2 = new FileSaveDos(path); var arrived = second.ReceiveFromMap(1, 0, dos2); dos2.Close();
        byte tries = (byte)(second.SecondaryIndex - secondaryBefore);   // 10AD2 draws Y from 9E41 and X from 9E55 for every cell it tries
        Check((byte)(second.RandomIndex - randomBefore) == 2 + tries && tries >= 2 && second.ArrivalsWithoutInit == 0, $"A758 of the arrival runs AH = 0 of the leader (WRK 10F1) and of the soldier (data/original_wrk_init.json): one byte of 9E41 each, over the {tries} cells tried ({(byte)(second.RandomIndex - randomBefore)})");
        arrived = arrived.Where(a => a.Hero).ToList();
        Check(arrived.Count == 1 && arrived[0].Hero && arrived[0].Alive && second.HasPlayer && arrived[0].Team == 0, $"The hero arrives on the second map ({arrived.Count} objects)");
        Check(first.Resources.First == before.First / 2 && first.Resources.Second == before.Second / 2 && first.Resources.Third == before.Third / 2, $"The leader leaves with half of the stores ({before.First}/{before.Second}/{before.Third} -> {first.Resources.First}/{first.Resources.Second}/{first.Resources.Third})");
        Check(second.Resources.First == baseline.First + before.First / 2 && second.Resources.Second == baseline.Second + before.Second / 2 && second.Resources.Third == baseline.Third + before.Third / 2, $"...and brings them to the second map ({second.Resources.First}/{second.Resources.Second}/{second.Resources.Third})");
        if (arrived.Count == 1) Check(Math.Abs(arrived[0].Position.X - 40 * 32) < 200 && Math.Abs(arrived[0].Position.Y - 60 * 32) < 200, $"...near the position of the send ({arrived[0].Position})");
        var again = new FileSaveDos(path); var second2 = second.ReceiveFromMap(1, 0, again); again.Close();
        Check(second2.Count == 0, "The record is used up: the second arrival brings nobody");
        // A troop sent to one point: 43B0 puts each on the plane before 10AD2 looks for the place of the next one (109CB..109D3), so nobody stands in the cell of another. A save of a version before 7 repeats
        // what the port did then (LateFootprints: the footprints after all of them had come), its journal is played on in those places
        foreach (bool late in new[] { false, true })
        {
            var troop = first.Actors.Where(a => a.Team == 0 && a.Alive && !a.Structure && !a.Hero && a.Source.TemplateFile == "ARMY__02.DAT").Take(late ? 3 : 2).ToArray();
            using var third = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(2) + "/map.json"), GameData.Read<ScenarioData>(MapAssets.Dir(2) + "/scenario.json"), templates, rules2) { LateFootprints = late };
            var bytes = troop.Select(a => (a, (byte[])a.Record.Clone())).ToArray();
            dos = new FileSaveDos(path); int gone = 0; for (int k = 0; k < 4; k++) foreach (var (a, was) in bytes) { was.CopyTo(a.Record, 0); if (first.SendToMap(a, 1, 0, 40 * 32, 60 * 32, dos)) gone++; } dos.Close();
            dos = new FileSaveDos(path); var came = third.ReceiveFromMap(1, 0, dos); dos.Close(); System.IO.File.Delete(path);
            foreach (var (a, was) in bytes) was.CopyTo(a.Record, 0);
            int cells = came.Select(a => a.Cell).Distinct().Count(), held = came.Count(a => third.Occupancy.Cells.IndexOf(a.Id) >= 0); bool kept = SkirmishSave.Unpack(SkirmishSave.Pack(SkirmishSave.Capture(third, "", 2))).LateFootprints;
            Check(gone >= 8 && came.Count == gone && kept == late && (late ? cells < gone && held == cells : cells == gone && held == gone), $"A troop of {gone} sent to one point stands in {cells} cells, {held} of it on the plane ({(late ? "a save of a version before 7" : "43B0 after each")})");
        }
        // The pocket (67,1) of the map 6 (the exception the user asked for, docs/campaign-tour.md): a cell among the rocks AC63 takes and nobody can leave. A save of a version before 8 keeps the original's places
        var walker = first.Actors.First(a => a.Team == 0 && a.Alive && !a.Structure && !a.Hero && a.Source.TemplateFile == "ARMY__02.DAT"); var walkerWas = (byte[])walker.Record.Clone();
        foreach (bool old in new[] { true, false })
        {
            using var sixth = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(6) + "/map.json"), GameData.Read<ScenarioData>(MapAssets.Dir(6) + "/scenario.json"), templates, rules2) { PocketArrivals = old };
            dos = new FileSaveDos(path); int gone = 0; foreach (int x in new[] { 65, 66, 67, 67, 67, 67, 68, 69 }) { walkerWas.CopyTo(walker.Record, 0); if (first.SendToMap(walker, 1, 0, (uint)x * 32 + 16, 32 + 16, dos)) gone++; } dos.Close();
            dos = new FileSaveDos(path); var came = sixth.ReceiveFromMap(1, 0, dos); dos.Close(); System.IO.File.Delete(path); walkerWas.CopyTo(walker.Record, 0);
            int caught = came.Count(a => sixth.InPocket(a.Parameters, a.Position.X < 0 ? 0 : (uint)a.Position.X, (uint)a.Position.Y)); bool kept = SkirmishSave.Unpack(SkirmishSave.Pack(SkirmishSave.Capture(sixth, "", 6))).PocketArrivals;
            Check(gone == 8 && came.Count == gone && kept == old && (old ? caught == 1 && came.Any(a => a.Cell == new Vector2I(67, 1)) : caught == 0), $"The arrival at the pocket (67,1) of the map 6 ({(old ? "a save of a version before 8" : "the exception")}): {came.Count} came, {caught} in the pocket ({string.Join(" ", came.Select(a => a.Cell))})");
        }
        // The leader himself, who was the one caught (docs/campaign-tour.md): his template takes the cell too, and he comes out of the search elsewhere
        using (var sixth = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(6) + "/map.json"), GameData.Read<ScenarioData>(MapAssets.Dir(6) + "/scenario.json"), templates, rules2))
        using (var third = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(1) + "/map.json"), GameData.Read<ScenarioData>(MapAssets.Dir(1) + "/scenario.json"), templates, rules1))
        {
            bool pocket = sixth.InPocket(third.Hero.Parameters, 67 * 32 + 16, 32 + 16), open = !sixth.InPocket(third.Hero.Parameters, 70 * 32 + 16, 16);
            dos = new FileSaveDos(path); bool gone = third.SendToMap(third.Hero, 1, 0, 67 * 32 + 16, 32 + 16, dos); dos.Close();
            dos = new FileSaveDos(path); var came = sixth.ReceiveFromMap(1, 0, dos).Where(a => a.Hero).ToList(); dos.Close(); System.IO.File.Delete(path);
            Check(pocket && open && gone && came.Count == 1 && !sixth.InPocket(came[0].Parameters, (uint)came[0].Position.X, (uint)came[0].Position.Y), $"The leader sent to the pocket (67,1) stands outside it ({string.Join(" ", came.Select(a => a.Cell))})");
        }
        // Nothing but the pocket is free around: he stands there after all, nobody is lost
        using (var full = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(6) + "/map.json"), GameData.Read<ScenarioData>(MapAssets.Dir(6) + "/scenario.json"), templates, rules2))
        {
            for (int y = 0; y < 20; y++) for (int x = 47; x < 88; x++) if ((x, y) != (67, 1)) full.Occupancy.SetCell(128 * 128 + y * 128 + x, 0x7fffffff);
            dos = new FileSaveDos(path); first.SendToMap(walker, 1, 0, 67 * 32 + 16, 32 + 16, dos); dos.Close();
            dos = new FileSaveDos(path); var came = full.ReceiveFromMap(1, 0, dos); dos.Close(); walkerWas.CopyTo(walker.Record, 0);
            Check(came.Count == 1 && came[0].Cell == new Vector2I(67, 1), $"With the pocket the only free cell the arriving soldier is not lost ({came.Count}: {string.Join(" ", came.Select(c => c.Cell))})");
        }
        System.IO.File.Delete(path);
    }

    /// <summary>The ways between the maps the hermits close (ARMY__03: the pits 12, the stone faces 4, the living firs 7, the stone walls 5) and open for the participant they have come to terms with: the answer
    /// 39h, 50h or 81h clears his bit in the masks +22 on the map of the hermit, and the switch (ARMY__00 1) sent into the file of the campaign clears it on the neighbour map. Then a soldier stands by the trap unharmed
    /// and the wall sinks before him; without the terms the trap works and the wall stands.</summary>
    private void HermitPassageChecks()
    {
        var templates = GameData.Read<TemplatesData>("res://assets/imported/templates.json"); int previous = MapAssets.Current;
        string path = System.IO.Path.Combine(System.IO.Path.GetTempPath(), $"nw-passage-{System.Environment.ProcessId}.sav");
        Skirmish New(int map)
        {
            MapAssets.Current = map; var scenario = GameData.Read<ScenarioData>(MapAssets.Path("scenario.json"));
            var rules = SkirmishMain.CampaignRules(scenario, 0);   // the rules of the game itself, with the traps on
            return new Skirmish(GameData.Read<MapData>(MapAssets.Path("map.json")), scenario, templates, rules) { CampaignFile = path };
        }
        static List<byte[]> Traps(Skirmish b, int template) => b.Pits.Concat(b.Rockfalls).Where(r => r[0] == 3 && r[0xe] == template).ToList();
        static uint Mask(byte[] r) => BitConverter.ToUInt32(r, 0x22);
        // a soldier beside every trap in turn: what the trap does to him in 300 updates
        (int Worked, int Traps) Walk(Skirmish b, int template)
        {
            int worked = 0, tried = 0;
            foreach (var trap in Traps(b, template))
            {
                for (int t = 0; template == 5 && trap[0x2a] != 0x0a && t < 200; t++) b.Advance(1 / 18.2);   // the previous soldier sank this wall too: a rising wall crushes whoever is put into it (3F8, FS:157 with CL = FFh) before it looks around
                int tx = BitConverter.ToInt32(trap, 4) >> 5, ty = BitConverter.ToInt32(trap, 8) >> 5; var man = b.SpawnForTest(0, new Vector2I(tx, template == 4 ? ty + 2 : ty), 0); tried++;   // the way goes below the face, which is a rock itself
                bool acted = false;
                for (int t = 0; t < 300 && !acted; t++) { if (man.Alive) man.Record[0x19] = 100; else if (template == 5) man = b.SpawnForTest(0, new Vector2I(tx, ty), 0);   // the enemies of the map 3 may kill him before the wall sees him
                    b.Advance(1 / 18.2); acted = template == 5 ? trap[0x2a] == 0 : template == 4 ? b.Rocks.Count > 0 : trap[0x15] != 0; }
                if (acted) worked++;
                if (man.Alive) typeof(Skirmish).GetMethod("Kill", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance)!.Invoke(b, [man]); for (int t = 0; t < 40; t++) b.Advance(1 / 18.2);
            }
            return (worked, tried);
        }
        try
        {
            foreach (var (name, hermit, map, answer, template, own, next, px, py, there) in new[] { ("Rufin", 13, 1, 0x39, 12, 2, 2, 1, 0, 2), ("Miron", 16, 4, 0x50, 4, 2, 5, 1, 1, 2), ("Efil", 20, 8, 0x50, 7, 8, 5, 1, 1, 8), ("Onis", 14, 9, 0x50, 5, 6, 6, 2, 1, 6), ("Magus", 17, 5, 0x81, 5, 0, 3, 2, 0, 4) })
            {
                if (System.IO.File.Exists(path)) System.IO.File.Delete(path);
                using (var home = New(map))
                {
                    var traps = Traps(home, template); int mage = home.SceneryObjects.First(o => o.Source.TemplateFile == "ARMY__03.DAT" && o.Source.TemplateIndex == hermit).Record[3];
                    bool shut = traps.All(r => (Mask(r) & 1) != 0); home.Diplomacy.Relations[mage, 0] = 1; home.Diplomacy.Relations[0, mage] = 1;
                    home.AnswerDialog(new Skirmish.DialogLine(mage, 0, "", [], 0), (byte)answer); for (int t = 0; t < 64; t++) home.Advance(1 / 18.2); string mid = ImageTwin(home, 0); Check(mid == "", $"{name}, the map {map}: the image after the answer ({mid})");
                    Check(traps.Count >= own && shut && traps.Take(own).All(r => (Mask(r) & 1) == 0 && (Mask(r) & 2) != 0) && System.IO.File.Exists(path), $"{name}, the map {map}: the answer {answer:X}h opens the way for the player alone ({own} of {traps.Count}: {string.Join(",", traps.Select(r => Mask(r).ToString("X")))})");
                }
                foreach (bool terms in new[] { false, true })
                {
                    using var beyond = New(next); beyond.Advance(1 / 18.2);
                    if (terms) { var dos = new FileSaveDos(path); beyond.ReceiveFromMap((byte)px, (byte)py, dos); dos.Close(); beyond.Advance(1 / 18.2); }
                    var traps = Traps(beyond, template); bool open = traps.All(r => (Mask(r) & 1) == 0), shut = traps.All(r => (Mask(r) & 1) != 0); var (worked, tried) = Walk(beyond, template); string twin = ImageTwin(beyond, 60); Check(twin == "", $"{name}, the map {next}: the image of the world with the traps goes on as the world ({twin})");
                    // a wall acts (sinks) for the one who may pass, the others act against the one who may not
                    Check(traps.Count == there && (terms ? open : shut) && worked == (terms == (template == 5) ? there : 0), $"{name}, the map {next}: {(terms ? "the switch opens the way" : "the way is shut")} ({worked} of {tried} traps {(template == 5 ? "sink before" : "strike at")} a soldier; masks {string.Join(",", traps.Select(r => Mask(r).ToString("X")))})");
                }
            }
        }
        finally { MapAssets.Current = previous; System.IO.File.Delete(path); }
    }

    /// <summary>The switch of a hermit (ARMY__00 №1, WRK 52): Rufin's answer 39h opens his two traps on this map at once and sends the switch by FS:18F (103EC) to the place (1, 0) of the
    /// campaign; it is written into the record (place, 0x22) of the file of the campaign and opens the two traps of the map 2 for the player when that map is entered (ARMY__03.WRK C11..C3C).</summary>
    private void HermitSwitchChecks()
    {
        string path = System.IO.Path.Combine(System.IO.Path.GetTempPath(), $"nw-switch-{System.Environment.ProcessId}.sav"); if (System.IO.File.Exists(path)) System.IO.File.Delete(path);
        var templates = GameData.Read<TemplatesData>("res://assets/imported/templates.json");
        var rules1 = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules1.Fauna = true; rules1.Pits = true;
        using var first = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(1) + "/map.json"), GameData.Read<ScenarioData>(MapAssets.Dir(1) + "/scenario.json"), templates, rules1) { CampaignFile = path };
        int player = rules1.PlayerSlot; uint bit = 1u << player;
        static List<byte[]> Pits(Skirmish b) => b.Pits.Where(r => r[0xe] == 12).ToList();
        static uint Mask(byte[] r) => BitConverter.ToUInt32(r, 0x22);
        var pits1 = Pits(first); var rufin = first.SceneryObjects.First(Skirmish.IsMage); int mage = rufin.Record[3];
        Check(pits1.Count == 2 && pits1.All(p => (Mask(p) & bit) != 0), $"The map 1 has two traps of Rufin that touch the player ({pits1.Count}: {string.Join(",", pits1.Select(p => Mask(p).ToString("X")))})");
        first.Diplomacy.Relations[mage, player] = 1; first.Diplomacy.Relations[player, mage] = 1;
        first.AnswerDialog(new Skirmish.DialogLine(mage, 0, "", [], 0), 0x39);
        for (int t = 0; t < 64 && pits1.Any(p => (Mask(p) & bit) != 0); t++) first.Advance(1 / 18.2);
        long size = System.IO.File.Exists(path) ? new System.IO.FileInfo(path).Length : 0;
        Check(pits1.All(p => (Mask(p) & bit) == 0) && size > 0, $"The answer 39h opens Rufin's traps on the map 1 and the switch goes into the file of the campaign ({size} bytes)");
        Check(!first.Actors.Any(a => a.Source.TemplateFile == "ARMY__00.DAT" && a.Source.TemplateIndex == 1), "The switch does not stay on the map 1");

        var rules2 = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules2.Fauna = true; rules2.HordeSlot = 4; rules2.EnemySlot = 3; rules2.RivalSlot = -1; rules2.Pits = true;
        using var second = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(2) + "/map.json"), GameData.Read<ScenarioData>(MapAssets.Dir(2) + "/scenario.json"), templates, rules2);
        var pits2 = Pits(second);
        Check(pits2.Count == 2 && pits2.All(p => (Mask(p) & bit) != 0), $"The map 2 has two traps of the army of Rufin that touch the player ({pits2.Count})");
        second.Advance(1 / 18.2);
        Check(pits2.All(p => (Mask(p) & bit) != 0), "...and they stay so before the switch arrives");
        var dos = new FileSaveDos(path); var arrived = second.ReceiveFromMap(1, 0, dos); dos.Close();
        Check(arrived.Count == 0 && pits2.All(p => (Mask(p) & bit) != 0), $"The switch arrives as an object of the pool without an actor ({arrived.Count} actors)");
        second.Advance(1 / 18.2);
        Check(pits2.All(p => (Mask(p) & bit) == 0), $"Its first update opens both traps of the map 2 for the player (WRK 52: {string.Join(",", pits2.Select(p => Mask(p).ToString("X")))})");
        System.IO.File.Delete(path);
    }

    /// <summary>The alert of a camp of the horde (11A9F..11AFC): when its settlement is gone the camp makes four beacons (A758 + AH = 0 of the camp) with its side (edx + 4) &amp; 7 and the alert +27 and
    /// sends them by 103EC to the four neighbour places of the campaign; on the map of such a place the arrived beacon (state 2, 11AFD) gives the alert to the camps of its owner that face the same
    /// side (+15 = +27) and leaves the chain (98DB). The camps of a scenario keep their side and timer from the file (the loader 2EA0 does not run AH = 0).</summary>
    private void HordeBeaconChecks()
    {
        string path = System.IO.Path.Combine(System.IO.Path.GetTempPath(), $"nw-beacon-{System.Environment.ProcessId}.sav"); if (System.IO.File.Exists(path)) System.IO.File.Delete(path);
        var templates = GameData.Read<TemplatesData>("res://assets/imported/templates.json");
        var rules1 = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules1.HordeSlot = 4;
        using var first = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(1) + "/map.json"), GameData.Read<ScenarioData>(MapAssets.Dir(1) + "/scenario.json"), templates, rules1) { CampaignFile = path, CampaignPlace = (0, 0) };
        Check(first.Camps.Count == 4 && first.Camps[0][0x22] == 2 && BitConverter.ToUInt32(first.Camps[0], 0x23) == 0x2da0, $"The camps keep the side and the timer of the scenario (+22 {first.Camps[0][0x22]}, +23 {BitConverter.ToUInt32(first.Camps[0], 0x23):X})");
        var camp = first.Camps[0]; camp[0x15] = 1; BitConverter.GetBytes(0xfffu).CopyTo(camp, 0x23); first.AiBlockRaw(4)[0x5c] = 0;
        for (int t = 0; t < 40 && camp[0x27] != 3; t++) first.Advance(1 / 18.2);
        long size = System.IO.File.Exists(path) ? new System.IO.FileInfo(path).Length : 0;
        Check(camp[0x27] == 3 && camp[0x15] == 0 && size > 0 && first.Camps.Count == 4, $"Without its settlement the camp raises the alert 3 and goes back to waiting; the beacons go into the file of the campaign ({size} bytes)");

        var rules2 = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules2.HordeSlot = 4; rules2.EnemySlot = 3; rules2.RivalSlot = -1;
        using var second = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(2) + "/map.json"), GameData.Read<ScenarioData>(MapAssets.Dir(2) + "/scenario.json"), templates, rules2);
        var west = second.Camps.Where(c => c[0x22] == 6).ToList(); var others = second.Camps.Where(c => c[0x22] != 6).ToList();
        Check(west.Count == 2 && others.Count == 3 && second.Camps.All(c => c[0x15] == 0), $"The map 2 has two camps facing west of its five ({west.Count})");
        var dos = new FileSaveDos(path); var arrived = second.ReceiveFromMap(1, 0, dos); dos.Close();
        Check(arrived.Count == 0 && second.Camps.Count == 6 && second.Camps[^1][0x15] == 2 && second.Camps[^1][0x22] == 6 && second.Camps[^1][0x27] == 3, $"The beacon sent east arrives as a camp in state 2 facing west with the alert 3 ({second.Camps.Count} camps)");
        for (int t = 0; t < 40 && second.Camps.Count == 6; t++) second.Advance(1 / 18.2);
        Check(second.Camps.Count == 5 && west.All(c => c[0x15] == 3) && others.All(c => c[0x15] == 0), $"Its step gives the alert to the camps facing west and it leaves ({string.Join(",", second.Camps.Select(c => $"{c[0x22]}:{c[0x15]}"))})");
        var dos2 = new FileSaveDos(path); var none = second.ReceiveFromMap(2, 0, dos2); dos2.Close();
        Check(none.Count == 0 && second.Camps.Count == 5, "No beacon goes to the place (2, 0): it is not a neighbour of (0, 0)");
        System.IO.File.Delete(path);
    }

    /// <summary>The state of the campaign layer runs with the updates: the growth of the populations every 1024th update (10BD4) and the end of the campaign (110C8, [1EC6] = 3).</summary>
    private void CampaignAdvanceChecks()
    {
        {
            var cs = new CampaignState(); int R = OriginalCampaignRegions.Region, Rec = OriginalCampaignRegions.Record;
            cs.Regions[2 * R] = 1; for (int a = 0; a < 8; a++) cs.Regions[2 * R + 1 + a * Rec] = (byte)a;   // the snapshot numbers every record
            void Army(int a, uint pop, byte strength, byte x, byte y, byte sprite) { int r = 2 * R + 1 + a * Rec; cs.Regions[r] = (byte)a; BitConverter.GetBytes(pop).CopyTo(cs.Regions, r + 0x17); cs.Regions[r + 0x1b] = strength; cs.Regions[r + 0x15] = x; cs.Regions[r + 0x16] = y; cs.Regions[r + 0x22] = sprite; }
            void Relation(int a, int other, byte value) => cs.Regions[2 * R + 1 + a * Rec + 1 + other] = value;
            Army(0, 0x900, 5, 12, 6, 9); Army(1, 0x900, 5, 24, 12, 4); Army(2, 0x7cf, 5, 1, 1, 1); Army(3, 0x900, 0, 30, 30, 2); Army(4, 0x900, 5, 2, 2, 5);
            Relation(0, 1, 2); Relation(0, 2, 2); Relation(0, 3, 2); Relation(0, 4, 0);   // 4: unknown to the player
            cs.Regions[2 * R + 1 + 3 * Rec + 0x20] = 7; cs.Regions[2 * R + 1 + 3 * Rec + 0x21] = 9;   // the leader of the army 3 (no flag: strength 0)
            var all = CampaignMapFlags.Build(cs.Regions, cs.EpisodeArmies, 0).ToArray();   // region 2 is the third square of the first row: scroll 100h, 0 (1A2A0)
            var flags = all.Where(f => f.Kind == CampaignMapFlags.Kind.Flag).ToArray();
            Check(flags.Length == 2 && flags[0].Own && flags[1].Army == 1, $"Flags: only known armies above 7CFh in population with strength ({flags.Length}: {string.Join(";", all.Select(f => $"{f.Kind}/{f.Army}/{f.Sprite}"))})");
            Check(CampaignMapFlags.Select(cs.Regions, 2, cs.EpisodeArmies, 0, 0, 0).First(f => f.Kind == CampaignMapFlags.Kind.Flag) == new CampaignMapFlags.Flag(2, 0, 12 * 0x1c0 / 0x180 + 0x56, 6 * 0x1c0 / 0x180 + 0x0c, 9, true), "The flag position is scaled 1C0h:180h with the shift 56h/0Ch (1A553)");
            Check(Math.Max(Math.Abs(flags[0].X - flags[1].X), Math.Abs(flags[0].Y - flags[1].Y)) >= 16, "The flags of two armies 14 apart are pushed to 16 apart (1A7AC)");
            var links = all.Where(f => f.Kind == CampaignMapFlags.Kind.Link).ToArray();
            Check(links.Length == 1 && links[0].Army == 1 && links[0].Sprite == 0x34 && links[0].X == (((12 + 24) >> 1) + 0x100) * 0x1c0 / 0x180 + 0x56, "A line joins the flag of the player to the flag of an enemy (1A69B)");
            var leaders = all.Where(f => f.Kind == CampaignMapFlags.Kind.Leader && !f.Own).ToArray();
            Check(all[0] == new CampaignMapFlags.Flag(-1, 0, 0x72, 0x26, 0x20, true, CampaignMapFlags.Kind.Leader), $"The summary record of the player comes first at the place of the tables C9CD/C9D9 (1A2A0): {all[0]}");
            Check(CampaignMapFlags.Summary(2) is { X: 0x1f1, Y: 0x156, Sprite: 0x22 } && CampaignMapFlags.Summary(1) is { X: 0x6e, Y: 0x1a5 }, "The tables give Эйрик and Игорь their own places");
            { var moved = (byte[])cs.Regions.Clone(); moved[2 * R + 1 + 0x20] = 60; moved[2 * R + 1 + 0x21] = 90; var m0 = CampaignMapFlags.Build(moved, cs.EpisodeArmies, 0);
              Check(m0[0].Region == 2 && m0[0].X == (60 + 0x100) * 0x1c0 / 0x180 + 0x56 && m0[0].Y == 90 * 0x1c0 / 0x180 + 0x0c && m0.Count(f => f.Own && f.Kind == CampaignMapFlags.Kind.Leader) == 1, $"The player's own leader mark moves the summary record instead of making a new one (1A60A): {m0[0]}"); }
            Check(leaders.Length == 1 && leaders[0].Army == 3 && leaders[0].Sprite == 0x23 && leaders[0].Y == 9 * 0x1c0 / 0x180 + 0x0c, "The leader mark of a known army is drawn without a flag (1A60A)");
            var close = new List<CampaignMapFlags.Flag> { new(2, 0, 100, 100, 1, true), new(2, 1, 105, 103, 2, false) };
            CampaignMapFlags.PushApart(close);
            Check(Math.Max(Math.Abs(close[0].X - close[1].X), Math.Abs(close[0].Y - close[1].Y)) >= 16 && close[1].X == 105, $"Flags closer than 16 are pushed to the corner of the neighbour (1A7AC): {close[0].X},{close[0].Y}");
            var withLeaders = new List<CampaignMapFlags.Flag> { new(2, 1, 200, 200, 2, false), new(2, 2, 205, 203, 0x22, false, CampaignMapFlags.Kind.Leader), new(2, 3, 300, 300, 3, false), new(2, 0, 303, 302, 0x20, true, CampaignMapFlags.Kind.Leader) };
            CampaignMapFlags.PushApart(withLeaders);
            Check(Math.Max(Math.Abs(withLeaders[0].X - withLeaders[1].X), Math.Abs(withLeaders[0].Y - withLeaders[1].Y)) >= 16 && withLeaders[1].X == 205 && Math.Max(Math.Abs(withLeaders[2].X - withLeaders[3].X), Math.Abs(withLeaders[2].Y - withLeaders[3].Y)) >= 16, "Leader marks and the summary record (handler 1A901, first in the list [B1BC]) count in the push-apart");
            foreach (var f in all)
            {   // every mark of the map is the record of the original (OriginalCampaignMarks, Codex C32) and draws itself through the ported handlers in mode 2
                var record = CampaignMapWindow.MarkRecord(cs.Regions, f, 0, open: true);
                var calls = new List<OriginalCampaignWindows.Call>(); uint sel = 0; byte color = 0;
                OriginalCampaignWindows.Handle(record, 0, 2, default, ref sel, ref color, new LayoutDisplay(calls));
                bool sprite = calls.Count > 0 && calls[0].Service == 0x186c6 && calls[0].X == f.X - 8 && calls[0].Y == f.Y - 8 && calls[0].Value == (uint)f.Sprite;
                bool window0 = f.Kind switch
                {
                    CampaignMapFlags.Kind.Flag => calls.Any(c => c.Service == 0x1e098 && c.Value == (f.Own ? 51u : 50u)) && calls.Any(c => c.Service == 0x1b2e5 && c.X == f.X - 5 && c.Y == f.Y + 12),
                    CampaignMapFlags.Kind.Leader => calls.Any(c => c.Service == 0x1ae0c) && color == 0xf9,
                    _ => calls.Count == 1,
                };
                Check(sprite && window0, $"The {f.Kind} mark of the army {f.Army} draws its sprite, label and open window through the ported handler ({string.Join(" ", calls.Select(c => c.Service.ToString("x")))})");
            }
            var window = new CampaignMapWindow { State = cs };
            void Press(float x, float y, Godot.MouseButton button) { foreach (bool down in new[] { true, false }) window._GuiInput(new Godot.InputEventMouseButton { Pressed = down, ButtonIndex = button, Position = new Godot.Vector2(x, y) }); }
            Press(400, 400, Godot.MouseButton.Left); Check(window.Selected == null, "A click away from every flag opens nothing (_GuiInput)");
            Press(flags[0].X, flags[0].Y, Godot.MouseButton.Left); Check(window.Selected is { Own: true }, "A left click on a flag opens its window (_GuiInput -> Click)");
            var inside = window.WindowRect().GetCenter(); Press(inside.X, inside.Y, Godot.MouseButton.Left); Check(window.Selected != null, "A click inside the open window keeps it");
            Press(400, 400, Godot.MouseButton.Left); Check(window.Selected == null, "A click outside the open window closes it");
            Press(flags[0].X, flags[0].Y, Godot.MouseButton.Left); Press(inside.X, inside.Y, Godot.MouseButton.Right); Check(window.Selected == null, "A right click closes the open window even inside it");
            Press(0x72, 0x26, Godot.MouseButton.Left);
            Check(window.Selected is { Kind: CampaignMapFlags.Kind.Leader, Own: true, Region: -1 } && window.WindowRect() == CampaignMapWindow.Place(0x72 - 8, 0x26 - 8, 250, 200), $"A click on the player's summary mark opens its window 250x200 (1A901): {window.WindowRect()}");
            Press(0x72, 0x26, Godot.MouseButton.Right); Check(window.Selected == null, "A right click closes the summary window (1A9D2)");
            {   // the contents of the summary: the sums of the nine squares (OriginalCampaignTotals, C39) in the mark drawn by 1AE0C
                var own = window.Marks()[0]; var mark = CampaignMapWindow.SummaryMark(cs.Regions, own, 0);
                var expect = new byte[0x58]; OriginalCampaignTotals.Populate(expect, cs.Regions, cs.EpisodeArmies, 0);
                var calls = new List<OriginalCampaignWindows.Call>(); OriginalCampaignSummary.Draw(mark, new LayoutDisplay(calls));
                Check(BitConverter.ToUInt32(mark, 0x1c) == 0xc9fd && mark[0x20] == 1 && mark.AsSpan(0x22, 0x22).SequenceEqual(expect.AsSpan(0x22, 0x22)) && BitConverter.ToInt32(mark, 0) == own.X
                    && calls.Count(c => c.Service == 0x19465) == 3 && calls.Any(c => c.Service == 0x1e098 && c.Value == 51 && c.X == CampaignMapWindow.Place(own.X - 8, own.Y - 8, 250, 200).Position.X),
                    $"The summary window of Олег (C9FD, portrait 1) shows the totals of the squares and three resource icons ({calls.Count} calls)");
                var other = window.Marks().First(m => m.Kind == CampaignMapFlags.Kind.Leader && !m.Own); var om = CampaignMapWindow.SummaryMark(cs.Regions, other, 0);
                Check(om.AsSpan(0x20, 0x24).IndexOfAnyExcept((byte)0) < 0 && BitConverter.ToUInt32(om, 0x1c) == 0x80000000u + (uint)(other.Region * R + 1 + other.Army * Rec + 0x23), "Another leader's mark is a new cleared record with the note of its region (1A60A)");
            }
            var lead = window.Marks().First(m => m.Kind == CampaignMapFlags.Kind.Leader && !m.Own);
            Press(lead.X, lead.Y, Godot.MouseButton.Left); Check(window.Selected is { Kind: CampaignMapFlags.Kind.Leader } && window.WindowRect().Size == new Godot.Vector2I(250, 200), "A click on the leader mark of another army opens a window 250x200 (1A9BC)");
            Press(5, 470, Godot.MouseButton.Left); Check(window.Selected == null, "A click outside closes it");
            window.Free();
            cs.Regions[2 * R + 1 + 0 * Rec + 0x17] = 0xcf; cs.Regions[2 * R + 1 + 0 * Rec + 0x18] = 0x07; cs.Regions[2 * R + 1 + 0 * Rec + 0x19] = 0; cs.Regions[2 * R + 1 + 0 * Rec + 0x1a] = 0;
            Check(CampaignMapFlags.Build(cs.Regions, cs.EpisodeArmies, 0).Count == 1, "Without the army of the player above 7CFh no square draws a mark (1A41F): only the summary record stays");
            Check(CampaignMapWindow.Place(100, 100, 250, 150) == new Godot.Rect2I(0, 25, 250, 150) && CampaignMapWindow.Place(600, 470, 250, 200) == new Godot.Rect2I(390, 280, 250, 200) && CampaignMapWindow.Place(300, 200, 250, 150) == new Godot.Rect2I(175, 125, 250, 150), "The window of a settlement is moved onto the screen (1B0D9)");
        }
        var state = new CampaignState();
        for (int r = 0; r < 8; r++) state.Regions[r * OriginalCampaignRegions.Region] |= 1;
        int rec = 1 + 0 * OriginalCampaignRegions.Record; BitConverter.GetBytes(0x800u).CopyTo(state.Regions, rec + 0x17); state.Regions[rec + 0x58] = 1;
        for (int r = 3; r < 8; r++) { }   // the other regions hold no armies: no enemies of the player
        Check(!RegionsStep(state, 1023, 0) && BitConverter.ToUInt32(state.Regions, rec + 0x17) == 0x800 && state.State == 0, "Before the 1024th update the populations do not grow");
        bool won = RegionsStep(state, 1, 0);
        Check(BitConverter.ToUInt32(state.Regions, rec + 0x17) == 0x80a, "The 1024th update grows the population of a settled army by 10");
        Check(won && state.State == 3, $"Seven regions without enemies and the empty third one: the campaign is won (state {state.State})");
        Check(!RegionsStep(state, 2048, 0) && state.State == 3, "A won campaign stays won");
    }
}

sealed class LayoutDisplay(List<OriginalCampaignWindows.Call> calls) : OriginalCampaignWindows.IDisplay
{
    public void Emit(OriginalCampaignWindows.Call call) => calls.Add(call);
    public int Measure(uint text) => 40;
    public int Text(uint text, int x, int y) => 60;
}

public partial class TestRunner
{
    /// <summary>The hermits of the campaign maps (ARMY__03 14..21: Kochet on 2, Miron on 4, Magus and Kevin on 5, Garik on 6, Irvil on 7, Efil on 8, Onis on 9) are loaded and run their ported scripts.</summary>
    private void CampaignHermitChecks()
    {
        foreach (int map in new[] { 2, 4, 5, 6, 7, 8, 9 })
        {
            var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.Fauna = true;
            var scenario = GameData.Read<ScenarioData>(MapAssets.Dir(map) + "/scenario.json");
            using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Dir(map) + "/map.json"), scenario, GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
            var wanted = scenario.Slots.Where(s => s.SlotIndex >= 6).SelectMany(s => s.Objects).Where(o => o.TemplateFile == "ARMY__03.DAT" && o.TemplateIndex is >= 13 and <= 21).ToList();
            var hermits = battle.Actors.Where(Skirmish.IsHermit).ToList();
            Check(wanted.Count > 0 && hermits.Count == wanted.Count && hermits.All(h => wanted.Contains(h.Source) && Skirmish.IsMage(h)),
                $"Map {map}: the hermits of the scenario stand on the map ({string.Join(",", hermits.Select(h => h.Source.TemplateName))} of {wanted.Count})");
            var before = hermits.Select(h => h.Record[0x2e]).ToArray();
            for (int t = 0; t < (int)(30 * 18.2); t++) battle.Advance(1 / 18.2);
            Check(hermits.Zip(before).All(p => p.First.Record[0x2e] != p.Second), $"Map {map}: the hermits' scripts run");
        }
    }
}
