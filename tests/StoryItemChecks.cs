using System.Buffers.Binary;
using Godot;
using Northwind;
using System.Linq;

/// <summary>B11: the items of the story at work in the skirmish: the pink and the blue stone, the staff of Kochet, the lightnings, the disease; the items and their table go with the leader and into the journal.</summary>
public partial class TestRunner
{
    private static uint At(byte[] r, int o) => BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(o));
    private static OriginalInventory.UseRequest UseOn(Skirmish b, byte code, SkirmishActor target) => new(code, (byte)b.Rules.PlayerSlot, 0, (byte)target.Cell.X, (byte)target.Cell.Y, target.Id);
    /// <summary>A unit of the player to carry the item to <see cref="Skirmish.PickUp"/>.</summary>
    private static bool PickUp(Skirmish b, byte item) => b.PickUp(b.Hero, item);

    private async System.Threading.Tasks.Task StoryItemChecks()
    {
        var templates = GameData.Read<TemplatesData>("res://assets/imported/templates.json");
        // the pink stone, the staff and the blue stone on the first map
        using (var b = StoryBattle(1, templates))
        {
            double step = 1.0 / b.Rules.TicksPerSecond; int bit = 1 << b.Rules.PlayerSlot; b.Advance(step);
            foreach (byte item in new byte[] { 12, 8, 20 }) Check(PickUp(b, item) && b.Inventory.Contains(item), $"B11: the item {item} stays with the player after the pickup");
            for (int i = 0; i < 4; i++) b.Advance(step);
            Check(b.ItemRules.Entries[8][0x17] == 1 && b.FogMap.Any(f => (f & bit) != 0), "B11: alone, without the lilac stone and a second staff, the pink stone and the staff do nothing");
            var ten = b.Actors.Where(Skirmish.IsInvincible).ToList();
            Check(ten.Count == 10 && ten.All(a => a.Team == 0 && a.Record[3] == b.Rules.PlayerSlot && a.Record[0x0f] == 7 && a.Alive && b.Occupancy.Cells.Contains(a.Id) && (a.Cell - b.Hero.Cell).Length() < 12),
                $"B11: the blue stone with the staff of Kochet brings ten invincible warriors to the leader ({ten.Count})");
            Check(Enumerable.Range(0, 8).Any(s => b.Diplomacy.Queue[b.Rules.PlayerSlot, s].Type == 0x91), "B11: the message 91h tells the player of them");
            for (int i = 0; i < 40; i++) b.Advance(step); Check(b.Actors.Count(Skirmish.IsInvincible) == 10 && b.ItemRules.Entries[20][0x17] == 0, "B11: they come once");
            var one = ten[0]; one.Record[0x19] = 7; b.Advance(step); Check(one.Record[0x19] == 0x64 && one.Alive, $"B11: the invincible one is whole again in every update ({one.Record[0x19]})");
            PickUp(b, 6); b.Advance(step); Check(b.FogMap.All(f => (f & bit) == 0), "B11: with the lilac stone the pink one opens the whole map");
            // EDC..: a message 5, 0Ah, 0Bh or 10h to their participant ends them
            b.Diplomacy.Queue[b.Rules.PlayerSlot, 7] = new DiplomacyMessage { Type = 0x0b, Other = 3, Deadline = uint.MaxValue }; for (int i = 0; i < 40; i++) b.Advance(step);
            Check(!b.Actors.Any(a => Skirmish.IsInvincible(a) && a.Alive), "B11: a message 0Bh in the queue of their participant ends them (154E)");
        }
        // the staff of Kochet with the staff of Miron: the switch goes to the map 3 and takes the mark +31 from Farikh and Zakir
        string path = System.IO.Path.Combine(System.IO.Path.GetTempPath(), $"nw-kochet-{System.Environment.ProcessId}.sav"); if (System.IO.File.Exists(path)) System.IO.File.Delete(path);
        using (var b = StoryBattle(1, templates))
        {
            b.CampaignFile = path; double step = 1.0 / b.Rules.TicksPerSecond;
            PickUp(b, 8); PickUp(b, 7); for (int i = 0; i < 3; i++) b.Advance(step);
            Check(b.ItemRules.Entries[8][0x17] == 0 && System.IO.File.Exists(path) && new System.IO.FileInfo(path).Length > 0, "B11: the staff of Kochet with the staff of Miron sends its switch into the file of the campaign");
            Check(b.ObjectPool.Record(0, 1).Length == 1 && b.FindChainObject(4, 0, 0x17, 0) == null, "B11: the switch does not stay on this map");
            using var third = StoryBattle(3, templates); var mages = third.Actors.Where(a => a.Source.TemplateFile == "ARMY__03.DAT" && a.Source.TemplateIndex is 22 or 23).ToList();
            var before = mages.Select(m => m.Record[0x31]).ToList();
            var dos = new FileSaveDos(path); var arrived = third.ReceiveFromMap(2, 0, dos); dos.Close();
            Check(arrived.Count == 0 && third.StandingSwitches.Count == 1 && mages.Count == 2, $"B11: the switch stands on the map 3 without an actor ({arrived.Count}, {third.StandingSwitches.Count}, {mages.Count} mages)");
            foreach (var m in mages) m.Record[0x31] = 0x15; for (int i = 0; i < 33; i++) third.Advance(step);
            Check(mages.All(m => m.Record[0x31] == 0) && third.StandingSwitches.Count == 1, $"B11: every 32 updates it takes +31 from Farikh and Zakir (they had {string.Join(",", before)})");
        }
        System.IO.File.Delete(path);
        // the lightnings: only the red one opens the way past the dragon
        foreach (int map in new[] { 10, 21 }) foreach (byte item in new byte[] { 33, 32, 31 })
        {
            using var b = StoryBattle(map, templates); double step = 1.0 / b.Rules.TicksPerSecond;
            var dragon = b.SceneryObjects.First(Skirmish.IsDragon);
            for (int i = 0; i < 4; i++) b.Advance(step);
            dragon.Record[0x15] = 1; dragon.Record[0x17] &= 0x7f;   // somebody has come near: he rises
            int wait = 0; while (dragon.Record[0x15] < 2 && wait++ < 200) b.Advance(step);
            int Cells() => b.Occupancy.Cells.ToArray().Count(c => c == dragon.Id); int cells = Cells(); bool shut = b.Pits.Any(p => p[3] == dragon.Record[3] && p[0xe] == 0x0c && At(p, 0x22) != 0);
            b.Inventory[0] = item; byte health = dragon.Record[0x19]; int effect = item - 1;
            b.ApplyItem(UseOn(b, item, dragon)); var made = b.PoolEffects(0, (byte)effect)!;
            Check(made.Count == 1 && made[0][3] + (made[0][4] << 8) == 0x1c6 + 0x20 * (item - 31) + 12 && At(made[0], 7) == At(dragon.Record, 4), $"B11 map {map}: the item {item} throws the lightning {effect:X}h at the dragon ({made.Count})");
            Check(dragon.Record[0x19] == (item == 31 ? 0x0a : health) && health > 0x0a && b.Inventory[0] == item, $"B11 map {map}: its health is {dragon.Record[0x19]} (before {health}), the lightning stays with its owner");
            int gone = 0; while (dragon.Record[0x15] != 5 && gone < 200) { b.Advance(step); gone++; }   // 292B: he sinks (state 4), then lies hidden (5)
            Check(item == 31 == (dragon.Record[0x15] == 5 && Skirmish.HiddenDragon(dragon)) && b.PoolEffects(0, (byte)effect)!.Count == 0, $"B11 map {map}: the dragon {(item == 31 ? "falls" : "stays")} (after {gone})");
            if (item == 31) Check(cells > 0 && Cells() == 0 && !b.Pits.Any(p => p[3] == dragon.Record[3] && p[0xe] == 0x0c && At(p, 0x22) != 0), $"B11 map {map}: the way is free ({cells} cells, traps before: {shut})");
        }
        // the disease: it follows its victim, spreads to a neighbour and kills after 1388h steps
        using (var b = StoryBattle(1, templates))
        {
            double step = 1.0 / b.Rules.TicksPerSecond; b.Advance(step);
            var victim = b.Actors.First(a => a.Alive && !a.Structure && !a.Hero && a.Team == 0 && !a.Scenery); b.Inventory[3] = 19;
            b.ApplyItem(UseOn(b, 19, victim)); Check(b.Inventory[3] == 0 && b.PoolEffects(0, 0x1a)!.Count == 1 && At(b.PoolEffects(0, 0x1a)![0], 0x12) == victim.Id, "B11: the disease is spent and hangs on its victim");
            b.Advance(step); Check((victim.Record[0x18] & 1) != 0, "B11: the victim is marked (+17, 100h)");
            int most = 1, updates = 1; while (victim.Alive && updates < 0x9d0) { b.Advance(step); updates++; most = Math.Max(most, b.PoolEffects(0, 0x1a)!.Count); }
            Check(!victim.Alive && updates <= 0x9c5, $"B11: the victim dies of it (after {updates} updates; up to {most} sick)");
            Check(most > 1, "B11: the disease has passed to those who stood beside");
            for (int i = 0; i < 60; i++) b.Advance(step); Check(!b.Actors.Contains(victim) || victim.Dying || victim.Removed, $"B11: the dead one leaves the world ({victim.Source.TemplateName}, +14 {victim.Record[0x14]:X}, +19 {victim.Record[0x19]:X}, +0F {victim.Record[0x0f]:X}, occupied {b.Occupancy.Cells.Contains(victim.Id)})");
        }
        await StoryItemTravel();
    }

    /// <summary>The leader takes his items to the next map and back (106A1.., 10802: the 20 slots +CD of the record of the participant), the table of the items is one for all maps, and a save repeats the use of an item.</summary>
    private async System.Threading.Tasks.Task StoryItemTravel()
    {
        int previous = MapAssets.Current; MapAssets.Current = 1; string file = System.IO.Path.Combine(System.IO.Path.GetTempPath(), $"nw-items-{System.Environment.ProcessId}.sav"), save = file + ".save"; System.IO.File.Delete(file);
        GameSession.NewGame = true; GameSession.HeroRecord = 0;
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); scene.CampaignSavePath = file; scene.ProcessMode = ProcessModeEnum.Disabled; AddChild(scene);
        await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        void Play(int n) { double step = 1.0 / scene.Battle.Rules.TicksPerSecond; for (int i = 0; i < n; i++) scene.Battle.Advance(step); }
        void Leave(Vector2I cell) { var hero = scene.Battle.Hero; hero.Record[0x25] = 0; BinaryPrimitives.WriteUInt32LittleEndian(hero.Record.AsSpan(4), (uint)cell.X * 32 + 16); BinaryPrimitives.WriteUInt32LittleEndian(hero.Record.AsSpan(8), (uint)cell.Y * 32 + 16); }
        Play(4); var first = scene.Battle; first.Inventory[2] = 31; first.Inventory[5] = 8; first.ItemRules.Entries[20][0x17] = 0; first.ItemRules.Entries[35][0x0e] = 4;
        bool gone = false; for (int y = 2; y < first.Map.Height - 2 && !gone; y++) { Leave(new(first.Map.Width - 1, y)); gone = scene.CheckBorderCrossing(); }
        Check(gone && MapAssets.Current == 2 && scene.Battle != first, $"B11: the leader has gone to the map {MapAssets.Current}");
        Check(scene.Battle.Inventory.Where(i => i != 0).Order().SequenceEqual(new byte[] { 8, 31 }) && first.Inventory.All(i => i == 0), $"B11: his items are with him ({string.Join(",", scene.Battle.Inventory.Where(i => i != 0))}), nothing stays behind");
        Check(scene.Battle.ItemRules.Entries[20][0x17] == 0 && scene.Battle.ItemRules.Entries[35][0x0e] == 4, "B11: the table of the items goes on: the blue stone is spent, the jug has four uses");
        // the save of the new map: the use of an item is an order of the journal
        Play(4); var target = scene.Battle.Actors.First(a => a.Alive && !a.Structure && !a.Hero && !a.Scenery);
        scene.Battle.ApplyItem(UseOn(scene.Battle, 31, target)); Play(30);
        string now = WorldFingerprint(scene.Battle); var held = scene.Battle.Inventory.ToArray(); int uses = scene.Battle.Journal.Count(e => e.Op == "UseItem");
        scene.SaveGame(save, "game"); Check(uses == 1 && System.IO.File.Exists(save), "B11: the use of the item is in the journal and the game is saved");
        Play(20); Check(scene.LoadGame(save) && WorldFingerprint(scene.Battle) == now && scene.Battle.Inventory.SequenceEqual(held) && scene.Battle.ItemRules.Entries[35][0x0e] == 4 && scene.Battle.ItemRules.Entries[20][0x17] == 0,
            $"B11: the save gives back the world, the items ({string.Join(",", scene.Battle.Inventory.Where(i => i != 0))}) and their table");
        scene.Battle.ItemRules.Entries[8][0x17] = 0; var second = scene.Battle;
        gone = false; for (int y = 2; y < second.Map.Height - 2 && !gone; y++) { Leave(new(0, y)); gone = scene.CheckBorderCrossing(); }
        Check(gone && MapAssets.Current == 1 && scene.Battle.Inventory.Where(i => i != 0).Order().SequenceEqual(new byte[] { 8, 31 }) && scene.Battle.ItemRules.Entries[8][0x17] == 0, $"B11: back on the map {MapAssets.Current} he has them still");
        scene.QueueFree(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); MapAssets.Current = previous; System.IO.File.Delete(file); System.IO.File.Delete(save);
    }

    /// <summary>With a graphical renderer: build/shot-items-N.png: the lightnings over the dragon and the invincible warriors around the leader.</summary>
    private async System.Threading.Tasks.Task StoryItemShot()
    {
        DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build")); int previous = MapAssets.Current; GetTree().Root.Size = new Vector2I(1280, 720);
        foreach (byte item in new byte[] { 31, 32, 33, 20 })
        {
            MapAssets.Current = item == 20 ? 1 : 10; var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); scene.ProcessMode = ProcessModeEnum.Disabled; AddChild(scene);
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            var b = scene.Battle; b.FrameBudgetMs = 0; double step = 1.0 / b.Rules.TicksPerSecond; Vector2 look; b.Advance(step);
            if (item == 20) { b.Inventory[0] = 20; b.Inventory[1] = 8; for (int i = 0; i < 3; i++) b.Advance(step); look = b.Hero.Position; }
            else
            {
                var dragon = b.SceneryObjects.First(Skirmish.IsDragon); dragon.Record[0x15] = 1; dragon.Record[0x17] &= 0x7f; for (int i = 0; i < 200 && dragon.Record[0x15] < 2; i++) b.Advance(step);
                b.Inventory[0] = item; b.ApplyItem(UseOn(b, item, dragon)); look = dragon.Position;
            }
            Array.Fill(b.FogMap, (byte)0); b.Paused = true; scene.ProcessMode = ProcessModeEnum.Inherit; scene.FocusWorld(look - new Vector2(0, 120));
            for (int i = 0; i < 4; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            GetViewport().GetTexture().GetImage().SavePng($"res://build/shot-items-{item}.png"); scene.QueueFree(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        }
        MapAssets.Current = previous; GetTree().Quit();
    }
}
