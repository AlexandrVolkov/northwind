using System.Buffers.Binary;
using System.Reflection;
using System.Security.Cryptography;
using System.Text.Json;
using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>B14: the effects of blows and deaths in the pool (9727, 96CD), docs/death-effects.md.</summary>
    private void DeathEffectChecks()
    {
        DeathEffectOracleChecks(); WallGuardChecks(); HermitMessageChecks(); BeastBlowChecks(); FallingBirdChecks(); HordeCorpseChecks(); SpentArrowChecks();
    }

    private sealed class DeathOracleWorld(byte[] random, byte[] at, List<uint> sounds) : StubObjectScriptWorld("oracle"), IFaunaRemainsWorld
    {
        public Func<byte, byte, byte, uint, uint, uint, byte[]?>? Make;
        public byte Step;
        public override byte Random() => random[at[0]++];
        public override byte Random2() => random[at[1]++];
        public override byte Tick => Step;
        public override uint MapWidthPx => 4096;
        public override uint MapHeightPx => 4096;
        public override void Sound35(uint id) => sounds.Add(id);
        public override void EffectPushed(byte army, byte type, byte layer, uint x, uint y, uint pushed) => Make!(army, type, layer, x, y, pushed);
        public override void EffectAt(byte army, byte type, byte layer, uint x, uint y) { }   // 93h beyond the map
        public override (bool Zf, byte Al, byte[] Object, uint Reference) ServiceA1() => (true, 0, [], 0);
        public (bool Zf, uint Flags) Lookup(byte[] r) => (true, 0);
    }

    private void DeathEffectOracleChecks()
    {
        using var file = GameData.Read<JsonDocument>("res://tests/fixtures/death-effects.json");
        using var table = GameData.Read<JsonDocument>("res://data/original_effect_types.json");
        var types = OriginalEffectTypes.Load(table.RootElement); var random = GameData.Read<OriginalTerrainData>("res://data/original_terrain.json").RandomValues.ToArray();
        int count = 0;
        foreach (var c in file.RootElement.GetProperty("cases").EnumerateArray())
        {
            byte army = c.GetProperty("army").GetByte(), type = c.GetProperty("type").GetByte(), tick = c.GetProperty("tick").GetByte(); var parent = Convert.FromHexString(c.GetProperty("parent").GetString()!);
            var at = c.GetProperty("random").EnumerateArray().Select(v => v.GetByte()).ToArray(); var sounds = new List<uint>(); var store = new EffectRecords();
            var world = new DeathOracleWorld(random, at, sounds) { Step = tick }; SkirmishEffects fx = null!;
            fx = new SkirmishEffects(types, 4096, 4096, new PoolWorld(), store, deaths: new SkirmishEffects.DeathServices
            {
                File = a => a, World = (_, _) => world,
                Corpse = (r, ah, unit) => OriginalCorpseRules.Run(r, ah, unit, _ => (false, 0), world.Random, (a, x, y) => fx.Request(a, 0x83, 0, x, y, r, 0, 0, 0, 0)),
            });
            world.Make = (a, t, layer, x, y, pushed) => fx.Request(a, t, layer, x, y, [], 0, pushed, 0, 0);
            fx.Request(army, type, 0, BitConverter.ToUInt32(parent, 4), BitConverter.ToUInt32(parent, 8), parent, 0, 0, 0, 0);
            using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            void State()
            {
                for (int i = 0; i < 16; i++) if (store[i] is { } r) { hash.AppendData([(byte)i]); hash.AppendData(Fields(r)); }
            }
            int steps = c.GetProperty("steps").GetInt32();
            for (int step = 0; step < steps; step++)
            {
                State(); foreach (uint s in sounds) hash.AppendData(BitConverter.GetBytes(s)); hash.AppendData("."u8); sounds.Clear();
                world.Step = (byte)(tick + step); fx.Update();
            }
            State();
            Check(Convert.ToHexStringLower(hash.GetHashAndReset()) == c.GetProperty("sha256").GetString(), $"The effect {type:X} of ARMY__0{army} steps like 9727 and 96CD of the original (case {count}, {steps} steps)");
            count++;
        }
        Check(count == 35, $"All cases of the death effects ({count})");
        static byte[] Fields(byte[] r) => r[0] switch
        {
            0x14 => [.. r[0..2], .. r[3..6], .. r[7..16], r[0x11], r[0x16], r[0x17]],
            3 when r[1] == 0 => [.. r[0..2], .. r[3..6], .. r[7..16], r[0x11], r[0x16], r[0x17]],
            5 => [.. r[0..2], r[5], .. r[7..16], r[0x11], r[0x16]],
            _ => [.. r[0..6], .. r[7..16], r[0x11], .. r[0x18..0x1c]],
        };
    }

    private static Skirmish DeathBattle(int map, Action<SkirmishRules>? set = null)
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.Fauna = rules.Pits = true; set?.Invoke(rules);
        return new Skirmish(GameData.Read<MapData>(MapAssets.Dir(map) + "/map.json"), GameData.Read<ScenarioData>(MapAssets.Dir(map) + "/scenario.json"), GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules) { AiEnabled = false };
    }
    private static void Slay(Skirmish battle, SkirmishActor actor, byte hit = 0)
    {
        actor.Record[0x19] = 0; actor.Record[0x17] = (byte)(actor.Record[0x17] & ~0x18 | hit);
        typeof(Skirmish).GetMethod("Bury", BindingFlags.NonPublic | BindingFlags.Instance)!.Invoke(battle, [actor]);
    }
    private static void War(Skirmish battle, byte a, byte b) { battle.Diplomacy.Hostile[a] |= 1u << b; battle.Diplomacy.Hostile[b] |= 1u << a; battle.Diplomacy.Relations[a, b] = battle.Diplomacy.Relations[b, a] = 1; }
    private static bool Free(Skirmish battle, Vector2I c) => battle.Inside(c) && battle.CanStand(battle.Actors.First(a => !a.Structure && a.Parameters.Length > 4 && a.Parameters[3] == 1 && (a.Record[0x0d] & 3) == 1), c);
    private static void Pass(Skirmish battle, int updates) { for (int t = 0; t < updates; t++) battle.Advance(1 / 18.2); }

    /// <summary>319C and 31D0 (map 3): when neither Фарих nor Закир is left, the four stone walls of the owner 6 lose their mask +22.</summary>
    private void WallGuardChecks()
    {
        foreach (int first in new[] { 0x16, 0x17 })
        {
            using var battle = DeathBattle(3, r => { r.EnemySlot = 4; r.HordeSlot = 4; });
            var walls = Enumerable.Range(0, 4).Select(k => battle.FindChainObject(6, 3, 5, (byte)k)).ToArray();
            Check(walls.All(w => w != null && BitConverter.ToUInt32(w, 0x22) != 0), "Map 3: the four stone walls of the owner 6 stand and have their mask");
            var pair = new[] { first, first ^ 1 }.Select(t => battle.Actors.FirstOrDefault(a => a.Source.TemplateFile == "ARMY__03.DAT" && a.Source.TemplateIndex == t && a.Alive)).ToArray();
            Check(pair.All(a => a != null), "Map 3: Фарих and Закир are there");
            if (pair.Any(a => a == null) || walls.Any(w => w == null)) return;
            // +22 is the mask of the participants the wall does not see: all but the 6th at first, nobody when the pair is dead.
            var wall = walls.First(w => BitConverter.ToUInt32(w!, 4) == 4000)!; int wx = (int)(BitConverter.ToUInt32(wall, 4) >> 5), wy = (int)(BitConverter.ToUInt32(wall, 8) >> 5);
            var spots = Enumerable.Range(0, 36).Select(d => new Vector2I(wx - 3 + d % 6, wy - 3 + d / 6)).Where(c => Free(battle, c)).ToArray();
            Check(spots.Length > 0, "There is a place beside the wall"); if (spots.Length == 0) continue;
            var man = battle.SpawnForTest(1, spots[0], 0); man.Record[0x19] = 120; Pass(battle, 120);
            Check(wall[0x2a] == 0x0a && wall[0x15] == 0, $"The wall stands before the player's man while the pair lives (+2A {wall[0x2a]})");
            Slay(battle, pair[0]!); Pass(battle, 60);
            Check(!pair[0]!.Dying && walls.All(w => BitConverter.ToUInt32(w!, 0x22) != 0), $"The walls hold while one of the pair lives (the template {first} is dead)");
            Slay(battle, pair[1]!); Pass(battle, 90);   // the death takes two updates a frame (A4DF), the wall sinks after it
            Check(!pair[1]!.Dying && walls.All(w => BitConverter.ToUInt32(w!, 0x22) == 0), $"The walls let everyone pass when both are dead ({string.Join(' ', walls.Select(w => BitConverter.ToUInt32(w!, 0x22)))})");
            Check(wall[0x2a] == 0, $"The wall sinks before the player's man ({spots[0]}, +2A {wall[0x2a]})");
        }
    }

    /// <summary>2F75: dead Руфин sends the message 5Eh to the enemy nearest to him; the storm of Мирон (300B) throws its lightnings 340F.</summary>
    private void HermitMessageChecks()
    {
        using var battle = DeathBattle(1);
        var rufin = battle.Actors.First(a => a.Source.TemplateFile == "ARMY__03.DAT" && a.Source.TemplateIndex == 13); byte owner = rufin.Record[3];
        War(battle, owner, 0);
        // D895 takes a list of one object for the searcher alone (its place is already cleared), so two men stand there.
        var cells = Enumerable.Range(0, 121).Select(k => rufin.Cell + new Vector2I(k % 11 - 5, k / 11 - 5)).Where(c => Free(battle, c) && !battle.InForestCell(c)).Take(2).ToArray();
        foreach (var c in cells) { var guest = battle.SpawnForTest(1, c, 0); guest.Record[0x19] = 120; guest.Record[0x20] |= (byte)(1 << owner); }
        Slay(battle, rufin); bool said = false;
        for (int t = 0; t < 60 && !said; t++) { battle.Advance(1 / 18.2); said = Enumerable.Range(0, 8).Any(s => battle.Diplomacy.Queue[owner, s] is { Type: 0x5e, Other: 0 }); }
        Check(said, "The dead Руфин sends the message 5Eh to the player whose soldier stands near");

        // 3001 (Онис, map 9): D895 looks as far as DAT[47] = 6 (AL = 0), not as far as DAT[72] = 10: men 8 cells away get no message 62h, men 5 cells away do.
        foreach (int far in new[] { 8, 5 })
        {
            using var north = DeathBattle(9);
            var onis = north.Actors.First(a => a.Source.TemplateFile == "ARMY__03.DAT" && a.Source.TemplateIndex == 14); byte speaker = onis.Record[3];
            Check(onis.Parameters[0x47] == 6 && onis.Parameters[0x72] == 10, $"Онис sees 6 cells and looks for enemies in 10 ({onis.Parameters[0x47]}, {onis.Parameters[0x72]})");
            War(north, speaker, 0);
            var places = Enumerable.Range(0, 441).Select(k => onis.Cell + new Vector2I(k % 21 - 10, k / 21 - 10)).Where(c => Math.Max(Math.Abs(c.X - onis.Cell.X), Math.Abs(c.Y - onis.Cell.Y)) == far && Free(north, c)).Take(2).ToArray();
            Check(places.Length == 2, $"There are two places {far} cells from Онис"); if (places.Length < 2) continue;
            foreach (var c in places) { var guest = north.SpawnForTest(1, c, 0); guest.Record[0x19] = 120; guest.Record[0x20] |= (byte)(1 << speaker); }
            north.Stop(north.Actors.Where(a => a.Team == 0).Select(a => a.Id)); Slay(north, onis); bool heard = false;
            for (int t = 0; t < 60 && !heard; t++) { north.Advance(1 / 18.2); heard = Enumerable.Range(0, 8).Any(s => north.Diplomacy.Queue[speaker, s] is { Type: 0x62, Other: 0 }); }
            Check(heard == far < 6, $"The dead Онис sends the message 62h to a man {far} cells away: {heard}");
        }

        using var other = DeathBattle(4);
        var miron = other.Actors.FirstOrDefault(a => a.Source.TemplateFile == "ARMY__03.DAT" && a.Source.TemplateIndex == 16);
        Check(miron != null, "Map 4: Мирон is there"); if (miron == null) return;
        Slay(other, miron); int storm = 0, most = 0, thrown = 0; other.EffectRequests.Clear();
        for (int t = 0; t < 140; t++)
        {
            other.Advance(1 / 18.2); storm += other.Stones.Any(r => r[1] == 3 && r[0] == 5) ? 1 : 0;
            int now = other.Stones.Count(r => r[1] == 3 && r[0] == 0x14); most = Math.Max(most, now); thrown += now;
        }
        Check(storm is >= 36 and <= 44 && most is >= 1 and <= 6 && thrown > 0, $"The storm over Мирон lasts 14h strokes of four steps (updates {storm}) and throws its lightnings (at once {most})");
        Check(!other.Stones.Any(r => r[1] == 3 && r[0] is 5 or 0x14), "The storm is over and its slots are free");
        Check(!other.Stones.Any(r => r[1] == 0 && r[0] == 0x13), "340F asks for the fire 93h beyond the map: none burns");
    }

    /// <summary>1481, 14CE: the blow of a wolf (attack 5, sound 16h) and of a bear (15h) strikes what 982B finds at the point and turns into a spark.</summary>
    private void BeastBlowChecks()
    {
        foreach (var (template, code, sound) in new[] { (2, 0xa1, 0x16), (3, 0xa2, 0x15) })
        {
            using var battle = DeathBattle(2);
            var beast = battle.Animals.FirstOrDefault(a => a.Source.TemplateFile == "ARMY__05.DAT" && a.Source.TemplateIndex == template);
            Check(beast != null && beast.Parameters[0x70] == code, $"The beast {template} strikes with the effect DAT[70] = {code:X}"); if (beast == null) continue;
            var spot = new[] { Vector2I.Right, Vector2I.Left, Vector2I.Up, Vector2I.Down }.Select(d => beast.Cell + d).Where(c => Free(battle, c)).ToArray();
            Check(spot.Length > 0, "There is a place beside the beast"); if (spot.Length == 0) continue;
            var man = battle.SpawnForTest(1, spot[0], 0);
            War(battle, beast.Record[3], 0);
            int health = man.Health; bool struck = false, spark = false, heard = false;
            for (int t = 0; t < 400 && !(struck && spark && heard && man.Health < health); t++)
            {
                battle.Advance(1 / 18.2);
                struck |= battle.EffectRequests.Any(r => r.Type == code); spark |= battle.Stones.Any(r => r[1] == 0 && r[0] is 4 or 5); heard |= battle.Sounds.Any(s => s.Id == sound);
            }
            Check(struck && spark, $"The blow {code:X} asks 9727 and leaves a spark ({struck}, {spark})");
            Check(heard, $"The blow {code:X} sounds {sound:X}");
            Check(man.Health < health, $"The blow {code:X} hurts the man ({health} -> {man.Health})");
        }
    }

    /// <summary>12D08 and 313, 31E7: a dead raven falls for 1Eh updates along its heading and leaves its remains for 4 · 258h steps.</summary>
    private void FallingBirdChecks()
    {
        using var battle = DeathBattle(4);
        var raven = battle.Actors.FirstOrDefault(a => a.Source.TemplateFile == "ARMY__03.DAT" && a.Source.TemplateIndex == 8 && a.Alive);
        Check(raven != null, "Map 4: a raven is there"); if (raven == null) return;
        Slay(battle, raven); int falls = 0; var from = raven.Position; byte[]? remains = null;
        for (int t = 0; t < 40 && raven.Dying; t++) { battle.Advance(1 / 18.2); falls++; }
        Check(falls == 0x1e, $"The raven falls for 1Eh updates ({falls})");
        Check(BitConverter.ToUInt32(raven.Record, 4) != (uint)from.X || BitConverter.ToUInt32(raven.Record, 8) != (uint)from.Y, "It moves while it falls");
        remains = battle.Stones.FirstOrDefault(r => r[1] == 3 && r[0] == 0x0f); byte terrain = (byte)battle.EffectRequests.Count(r => r.Type == 0x0f);
        Check(terrain == 1 == (remains != null), $"The raven leaves its remains 31E7 on the ground (requests {terrain})");
        if (remains == null) return;
        int lived = 0; while (battle.Stones.SlotOf(remains) >= 0 && lived < 1300) { battle.Advance(1 / 18.2); lived++; }
        Check(lived is >= 1198 and <= 1201, $"The remains live 4 · 258h steps, two to an update ({lived})");
    }

    /// <summary>102D: a dead soldier of the horde leaves the corpse of ARMY__01 (221h) and blood; the corpse lives 4 · 258h steps of the pool.</summary>
    private void HordeCorpseChecks()
    {
        using var battle = DeathBattle(1, r => r.Fauna = false);
        var spot = Enumerable.Range(3, 20).Select(d => battle.PlayerCastle.Cell + new Vector2I(d, 6)).First(c => Free(battle, c));
        var man = battle.SpawnForTest(1, spot, 1, "ARMY__01.DAT"); Slay(battle, man); byte[]? corpse = null; bool blood = false; int lived = 0;
        for (int t = 0; t < 1400; t++)
        {
            battle.Advance(1 / 18.2); corpse ??= battle.Corpses.FirstOrDefault(r => r[1] == 1); blood |= battle.Corpses.Any(r => r[1] == 0);
            if (corpse != null) { if (battle.Stones.SlotOf(corpse) < 0) break; lived++; }
            if (lived == 700) Check(BinaryPrimitives.ReadUInt16LittleEndian(corpse.AsSpan(3)) is >= 0x221 and < 0x221 + 25, "The corpse of the horde decays through the frames 221h");
        }
        Check(corpse != null && blood, $"The dead soldier of the horde leaves a corpse and blood ({corpse != null}, {blood})");
        Check(lived is >= 1198 and <= 1201, $"The corpse lives 4 · 258h steps, two to an update ({lived})");
    }

    /// <summary>7FE and AEB: the record of an arrow goes on in its slot when it falls or sticks.</summary>
    private void SpentArrowChecks()
    {
        using var battle = DeathBattle(1, r => r.Fauna = false);
        var castle = battle.PlayerCastle; var spots = Enumerable.Range(3, 25).Select(d => castle.Cell + new Vector2I(d, 7)).Where(c => Free(battle, c)).ToArray();
        for (int k = 0; k < 4; k++) battle.SpawnForTest(1, spots[k], 0);
        var target = battle.SpawnForTest(0, spots[Math.Min(8, spots.Length - 1)], 1); target.Record[0x19] = target.Record[0x1a] = 120; War(battle, target.Record[3], 0); battle.Attack([.. battle.Actors.Where(a => a.Team == 0 && a.Source.TemplateIndex == 1).Select(a => a.Id)], target.Id);
        int arrows = 0, fallen = 0, stuck = 0, sparks = 0;
        for (int t = 0; t < 1200; t++)
        {
            battle.Advance(1 / 18.2);
            foreach (var r in battle.Stones.Where(r => r[1] == 0)) { if (r[0] == 2) arrows++; else if (r[0] == 7) fallen++; else if (r[0] == 0x0f) stuck++; else if (r[0] is 4 or 5) sparks++; }
        }
        GD.Print($"arrows {arrows}, fallen {fallen}, stuck {stuck}, sparks {sparks}");
        Check(arrows > 0 && fallen + stuck > 0 && sparks > 0, $"The spent arrows stay in their slots as 7 or 0Fh or become sparks ({arrows}, {fallen}, {stuck}, {sparks})");
        Check(battle.Stones.Count < 60, $"The spent arrows end ({battle.Stones.Count} records left)");
    }

    /// <summary>The pictures of the effects of the deaths side by side (build/death-effects.png), for the eye.</summary>
    private async System.Threading.Tasks.Task DeathEffectShot()
    {
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
        for (int i = 0; i < 5; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        GetTree().Root.Size = new Vector2I(1280, 720); var battle = scene.Battle; battle.AiEnabled = false; var at = battle.Hero.Position + new Vector2(-160, 120); int missing = 0;
        // army byte, type, the steps after which the picture is taken
        var list = new (byte Army, byte Type, int Steps)[] { (2, 1, 700), (2, 1, 1300), (1, 1, 700), (1, 1, 1300), (3, 0x0f, 10), (3, 0x0f, 700), (4, 0, 10), (4, 0, 700), (3, 1, 10), (0, 3, 40) };
        for (int k = 0; k < list.Length; k++)
        {
            var dead = new byte[0x40]; dead[0] = list[k].Army; dead[3] = (byte)(k % 2 == 0 ? 0 : 3); dead[0x25] = 2; BitConverter.TryWriteBytes(dead.AsSpan(1), (ushort)1);
            uint x = (uint)at.X + (uint)(k % 5 * 80), y = (uint)at.Y + (uint)(k / 5 * 80); dead[0x17] = 0x18; BitConverter.TryWriteBytes(dead.AsSpan(4), x); BitConverter.TryWriteBytes(dead.AsSpan(8), y);
            var r = battle.Fx.Request(list[k].Army, list[k].Type, 0, x, y, dead, 0, 0, 0, 0);
            if (r == null || r[0] == 0xff) { GD.Print($"no record {list[k]}"); missing++; continue; }
            byte ah = 1; for (int t = 0; t < list[k].Steps; t++) typeof(SkirmishEffects).GetMethod("Run", BindingFlags.NonPublic | BindingFlags.Instance)!.Invoke(battle.Fx, [(int)ah, r, Array.Empty<byte>(), 0u, 0u, 0u, 0u]);
            GD.Print($"{list[k]} frame {BitConverter.ToUInt16(r, 3):X} type {r[0]:X}");
        }
        var bolt = battle.Fx.Request(3, 0x14, 1, (uint)at.X + 420, (uint)at.Y, [], 0, 3, 0, 0); if (bolt == null) missing++;
        foreach (byte type in new byte[] { 7, 0x0f })
        {
            var arrow = new byte[0x22]; arrow[0] = 2; arrow[2] = 0xff; arrow[0x25 - 0x20] = 0; BitConverter.TryWriteBytes(arrow.AsSpan(7), (uint)at.X + 420); BitConverter.TryWriteBytes(arrow.AsSpan(0xc), (uint)at.Y + (type == 7 ? 60u : 100u));
            battle.Stones.Add(arrow); battle.Fx.SpendArrow(arrow, type == 0x0f, 3); GD.Print($"arrow {type:X} frame {BitConverter.ToUInt16(arrow, 3):X} type {arrow[0]:X}");
        }
        battle.Paused = true; scene.FocusWorld(at + new Vector2(200, 40));
        for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build")); GetViewport().GetTexture().GetImage().SavePng("res://build/death-effects.png");
        Check(missing == 0, $"Every effect is made ({missing} refused)");
    }
}
