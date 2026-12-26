using Godot;
using System.Buffers.Binary;
using Northwind;

public partial class TestRunner
{
    private async Task BuildMenuChecks()
    {
        GetTree().Root.Size = new Vector2I(1280, 800);
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
        for (int i = 0; i < 5; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        {   // the sound of the world (14838, 1495C): six looped MAP_1.FX channels weighted by the bins of their own sound
            var cam = scene.AmbientCamera(); var expect = OriginalAmbientWeights.ForMission(scene.Battle.Map); expect.Update(cam.X, cam.Y, true, true);
            bool same = scene.Ambient != null && SkirmishMain.AmbientSounds.All(n => Mathf.IsEqualApprox(scene.AmbientVolume(n).Left, expect.Weights[n] / 128f) && Mathf.IsEqualApprox(scene.AmbientVolume(n).Right, expect.Weights[16 + n] / 128f));
            Check(same && scene.Ambient!.CameraX == cam.X, $"Six ambient channels follow the weights of the camera cell {cam} ({string.Join(",", SkirmishMain.AmbientSounds.Select(n => $"{n}:{scene.AmbientVolume(n).Left:0.00}/{scene.AmbientVolume(n).Right:0.00}"))})");
            Check(SkirmishMain.AmbientSounds.Any(n => expect.Weights[n] > 0 || expect.Weights[16 + n] > 0), "Some ambient channel is audible on the first map");
        }
        var castle = scene.Battle.PlayerCastle;
        scene.Selection.Clear(); scene.Selection.Add(castle.Id); scene.FocusWorld(castle.Position);
        for (int i = 0; i < 2; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        var commands = scene.Hud.Commands();
        int eye = Array.FindIndex(commands, c => c is { Present: true, Sprite: 874 });
        Check(eye >= 0, $"The castle panel has the «eye» button (WORK sprite 874) at slot {eye}");
        scene.Hud.Click(scene.Hud.FromClassic(OriginalHud.Slot(eye).GetCenter()), MouseButton.Left);
        async Task Slide()   // the rows come in from the right edge (6294)
        {
            for (int i = 0; i < 3000 && scene.BuildPanel is { } p && p.Rows.Any(r => r[0x1b] != 0); i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        }
        await Slide();
        var items = scene.CastleBuildItems(); var tree = scene.Battle.TreeOf(scene.Battle.Rules.PlayerSlot).ToArray();
        byte[] table = [3, 4, 6, 9, 12, 15, 22, 23, 24, 10];
        Check(scene.BuildMenuVisible && items.Select(i => (byte)i.TemplateIndex).SequenceEqual(table.Where(t => OriginalTechRules.Available(tree, t))) && items.Length is > 0 and < 10,
            $"The «eye» opens the lines of the castle's table that the development tree accepts, the others are not shown (A5F4): {string.Join(", ", items.Select(i => i.Template.Name))}");
        Check(Enumerable.Range(0, items.Length).All(k => scene.Hud.BuildItemRect(k) == new Rect2(380 + scene.Hud.Shift, 0xf0 - 27 * items.Length + 50 * k, 80, 50)), $"The list is one column at x = 380, 50 px a row, centred by 1Bh a row ({scene.Hud.BuildItemRect(0)})");
        Check(scene.Hud.BuildItemAt(scene.Hud.BuildItemRect(0).GetCenter()) == 3, "The first list item is the barracks");
        {   // the unit order: 6330 puts the worker into the first free slot, the list stays, the panel shows the queue (64AD)
            int worker = Array.FindIndex(items, i => i.TemplateIndex == 10);
            scene.Hud.Click(scene.Hud.BuildItemRect(worker).GetCenter(), MouseButton.Left); scene.Hud.Click(scene.Hud.BuildItemRect(worker).GetCenter(), MouseButton.Left);
            Check(scene.BuildMenuVisible && scene.Hud.QueueSlots().SequenceEqual(new byte[] { 10, 10, 0xff, 0xff, 0xff }), $"Two clicks on the worker put two orders into the queue of the panel and keep the list ({string.Join(",", scene.Hud.QueueSlots())})");
            for (int k = 0; k < 5; k++) scene.Hud.Click(scene.Hud.BuildItemRect(worker).GetCenter(), MouseButton.Left);
            Check(scene.Hud.QueueSlots().All(t => t == 10), "The queue takes five orders and no more (62FE)");
            Check(OriginalHud.QueueRect(0) == new Rect2(484, 242, 80, 50) && OriginalHud.QueueRect(4).Position.X == 0x220, "64AD: the first picture at (1E4h, F2h), the fifth at x = 220h");
            // the original in DOSBox (26.12): the orders wait unpaid with the list open, the hammer (slot 4) shows; its press closes the list, pays the first order and leaves only «Отмена»; «Отмена» gives it back and keeps the queue
            var stocks = scene.Battle.Resources; scene.Battle.Advance(1);
            bool Shown(int slot) => scene.Hud.Commands() is var c && slot < c.Length && c[slot].Present && (castle.Record[0x0f] >> slot & 1) != 0;
            void Press(int slot) => scene.Hud.Click(scene.Hud.FromClassic(OriginalHud.Slot(slot).GetCenter()), MouseButton.Left);
            Check(scene.BuildMenuVisible && castle.Record[0x15] == 0 && (castle.Record[0x14] & 7) == 0 && scene.Battle.Resources == stocks && Shown(2) && Shown(4) && Shown(5), $"The orders wait for «Построить»: nothing is paid, the list stays (+14 {castle.Record[0x14]:X}, +0F {castle.Record[0x0f]:X})");
            Press(4); bool closed = !scene.BuildMenuVisible; scene.Battle.Advance(1); var paid = scene.Battle.Resources;
            Check(closed && (castle.Record[0x14] & 7) == 4 && castle.Record[0x15] == 1 && castle.Record[0x0f] == 1 && paid.First == stocks.First - 5 && paid.Third == stocks.Third - 40 && scene.Hud.QueueSlots().All(t => t == 10),
                $"«Построить» closes the list and starts the first order; only «Отмена» is left (+14 {castle.Record[0x14]:X}, +15 {castle.Record[0x15]}, +0F {castle.Record[0x0f]:X}, closed {closed}, {stocks} → {paid})");
            Press(0); scene.Battle.Advance(1);
            Check((castle.Record[0x14] & 7) == 0 && castle.Record[0x15] == 0 && scene.Battle.Resources.Fourth == stocks.Fourth && scene.Hud.QueueSlots().All(t => t == 10) && Shown(2) && Shown(4) && !scene.BuildMenuVisible,
                $"«Отмена» stops the work and keeps the queue (+14 {castle.Record[0x14]:X}, +0F {castle.Record[0x0f]:X})");
            scene.Hud.Click(scene.Hud.FromClassic(OriginalHud.QueueRect(0).GetCenter()), MouseButton.Left); Check(scene.Hud.QueueSlots().All(t => t == 0xff), "A click on the first picture empties the waiting queue (6562)");
            scene.BuildMenuOpen = true; await Slide();
        }
        scene._UnhandledInput(new InputEventMouseButton { ButtonIndex = MouseButton.Right, Pressed = true, Position = scene.MapScreenRect.Position + new Vector2(40, 40) });
        Check(!scene.BuildMenuVisible && scene.Selection.Contains(castle.Id), "The right button closes the list and keeps the castle selected (53A8)");
        scene.Hud.Click(scene.Hud.FromClassic(OriginalHud.Slot(eye).GetCenter()), MouseButton.Left); await Slide();
        var price = Skirmish.Price(scene.Battle.BarracksTemplate);
        Check(price is { First: 50, Second: 80, Third: 150, Fourth: 2 }, "Barracks price matches the original hint: metal 50, wood 80, gold 150, people 2");
        int pick = Array.FindIndex(items, i => i.TemplateIndex != 10 && i.TemplateIndex != 6 && scene.Battle.CanAfford(i.Template));
        Check(pick >= 0, $"An affordable building is in the list (free people {scene.Battle.FreePeople})");
        var chosen = items[pick].Template; var cost = Skirmish.Price(chosen);
        var before = scene.Battle.Resources;
        scene.Hud.Click(scene.Hud.BuildItemRect(pick).GetCenter(), MouseButton.Left);
        Check(scene.PlacingTemplate == chosen && !scene.BuildMenuVisible && scene.Hud.BuildItemAt(new Vector2(420 + scene.Hud.Shift, 240)) == null && scene.Hud.QueueSlots()[0] == chosen.TemplateIndex, $"Clicking «{chosen.Name}» starts placement, the list disappears (5C2E, state 0Ah), the panel shows the building");
        scene._UnhandledInput(new InputEventMouseButton { ButtonIndex = MouseButton.Right, Pressed = true, Position = scene.MapScreenRect.Position + new Vector2(40, 40) });
        Check(scene.PlacingTemplate == null && scene.BuildMenuVisible, "The cancelled placing brings the list back (5580 → 538D)");
        await Slide(); scene.Hud.Click(scene.Hud.BuildItemRect(pick).GetCenter(), MouseButton.Left);
        var small = scene.Hud.FromClassic(OriginalHud.Minimap.GetCenter()); scene.Hud.Click(small, MouseButton.Right);
        bool returned = scene.PlacingTemplate == null && scene.BuildMenuVisible; scene.Hud.Click(small, MouseButton.Right);
        Check(returned && !scene.BuildMenuVisible, "The right button on the small map ends the placing with the list back, the next one closes the list");
        scene.BuildMenuOpen = true; await Slide(); scene.Hud.Click(scene.Hud.BuildItemRect(pick).GetCenter(), MouseButton.Left);
        Vector2I? site = null;
        for (int r = 3; r < 12 && site == null; r++)
            for (int dy = -r; dy <= r && site == null; dy++)
                for (int dx = -r; dx <= r && site == null; dx++)
                {
                    var cell = new Vector2I((int)(castle.Position.X / 32) + dx, (int)(castle.Position.Y / 32) + dy);
                    if ((chosen == scene.Battle.MillTemplate ? scene.Battle.ProbeMill(cell) : chosen == scene.Battle.FarmTemplate ? scene.Battle.ProbeFarm(cell) : scene.Battle.ProbeBarracks(cell)).Status == ConstructionPlacementStatus.Clear) site = cell;
                }
        Check(site != null, "A clear site exists near the castle");
        scene.FocusWorld((Vector2)(site!.Value * 32) + Vector2.One * 16);
        for (int i = 0; i < 2; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        var screen = scene.GetViewport().GetCanvasTransform() * ((Vector2)(site.Value * 32) + Vector2.One * 16);
        Input.ParseInputEvent(new InputEventMouseButton { ButtonIndex = MouseButton.Left, Pressed = true, Position = screen });
        Input.ParseInputEvent(new InputEventMouseButton { ButtonIndex = MouseButton.Left, Pressed = false, Position = screen });
        await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        var after = scene.Battle.Resources;
        Check(scene.PlacingTemplate == null && after.First == before.First - cost.First && after.Third == before.Third - cost.Third, "Placing pays the price at once");
        Check(scene.Selection.Contains(castle.Id) && scene.BuildMenuVisible, "After placing, the castle stays selected and its build list comes back (5580 → 538D)");
        Check(scene.Battle.Actors.Count(a => a.Team == 0 && a.Source.TemplateIndex == chosen.TemplateIndex) >= 1, "The construction site exists");
        {   // the factory: its list goes away for the fence line and comes back when the line is built
            Vector2I? spot = null; var home = castle.Cell;
            for (int r = 5; r < 16 && spot == null; r++) for (int dx = -r; dx <= r && spot == null; dx++) foreach (int dy in new[] { -r, r })
            { var c = home + new Vector2I(dx, dy); if (scene.Battle.Inside(c) && scene.Battle.ProbeBarracks(c).Status == ConstructionPlacementStatus.Clear) { spot = c; break; } }
            var factory = scene.Battle.SpawnForTest(15, spot!.Value, 0); scene.Battle.SetWallet(0, new ResourceQuad(1000, 1000, 1000, 9));
            scene.Selection.Clear(); scene.Selection.Add(factory.Id);
            bool closedFirst = !scene.BuildMenuVisible; scene.BuildMenuOpen = true;   // 538D: the list waits for «Выбор» in every producer
            bool opened = closedFirst && scene.BuildMenuVisible; scene.BeginFencePlacement(); bool hidden = scene.PlacingBridge && !scene.BuildMenuVisible && scene.Hud.QueueSlots()[0] == 5;
            Vector2I? free = null;
            for (int r = 2; r < 14 && free == null; r++) for (int dx = -r; dx <= r && free == null; dx++) foreach (int dy in new[] { -r, r })
            { var c = spot.Value + new Vector2I(dx, dy); if (scene.Battle.Inside(c) && scene.Explored(c) && scene.Battle.BridgeCellFree(c)) { free = c; break; } }
            if (free is { } at)
            {
                scene.FocusWorld((Vector2)(at * 32) + Vector2.One * 16); for (int i = 0; i < 2; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                var point = scene.GetViewport().GetCanvasTransform() * ((Vector2)(at * 32) + Vector2.One * 16);
                for (int k = 0; k < 2; k++) scene._UnhandledInput(new InputEventMouseButton { ButtonIndex = MouseButton.Left, Pressed = true, Position = point });
            }
            Check(opened && hidden && free != null && !scene.PlacingBridge && scene.BuildMenuVisible && scene.Selection.Contains(factory.Id), $"The factory's list disappears for the fence and comes back when it is built (open {opened}, hidden {hidden}, cell {free}, placing {scene.PlacingBridge}, back {scene.BuildMenuVisible})");
            scene.Selection.Clear(); scene.Selection.Add(castle.Id); scene.BuildMenuOpen = true; scene.FocusWorld(castle.Position);
        }
        float zoom = scene.Camera.Zoom.X;
        var center = scene.MapScreenRect.GetCenter();
        scene._UnhandledInput(new InputEventMouseButton { ButtonIndex = MouseButton.WheelUp, Pressed = true, Position = center });
        Check(scene.Camera.Zoom.X > zoom, "The mouse wheel zooms in");
        for (int i = 0; i < 30; i++) scene._UnhandledInput(new InputEventMouseButton { ButtonIndex = MouseButton.WheelDown, Pressed = true, Position = center });
        Check(Math.Abs(scene.Camera.Zoom.X - scene.HudScale * SkirmishMain.MinZoom) < 1e-3, "Zoom stops at half the original scale");
        if (DisplayServer.GetName() != "headless")
        {
            scene.Camera.Zoom = Vector2.One * scene.HudScale; scene.FocusWorld(castle.Position + new Vector2(0, -120));
            await Slide();
            Input.WarpMouse(scene.HudOrigin + scene.Hud.BuildItemRect(0).GetCenter() * scene.HudScale);
            for (int i = 0; i < 4; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            Check(scene.CursorFamily == OriginalOrderCursor.Select, "The sickle cursor over the build list");
            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build"));
            GetViewport().GetTexture().GetImage().SavePng("res://build/build-menu.png");
        }
        RemoveChild(scene); scene.Free();
    }

    /// <summary>The rules of the list «Выбор» without the scene (<see cref="OriginalBuildPanel"/>, the callbacks 5C2E and 6294).</summary>
    private void OriginalBuildPanelChecks()
    {
        var rng = new Random(58); int trees = 0, wrong = 0;
        for (int c = 0; c < 500; c++)
        {
            var tree = new List<byte>();
            for (int k = rng.Next(0, 12); k > 0; k--) { var r = new byte[0x10]; r[0] = (byte)(rng.Next(3) == 0 ? 0 : 0x80); r[1] = (byte)rng.Next(8); r[2] = (byte)rng.Next(2); r[0xf] = (byte)rng.Next(3); tree.AddRange(r); tree.AddRange(new byte[2 * r[0xf]]); }
            tree.AddRange([0xff, 0xff]); var bytes = tree.ToArray();
            // the first record of an id decides (A621..A633); A673 looks for the first open one
            int First(byte id) { for (int at = 0; bytes[at + 1] != 0xff; at += 0x10 + 2 * bytes[at + 0xf]) if (bytes[at + 1] == id) return at; return -1; }
            var table = Enumerable.Range(0, 8).Select(i => (byte)i).ToArray(); trees++;
            if (!OriginalBuildPanel.Accepted(table, bytes).SequenceEqual(table.Where(t => First(t) is >= 0 and var at && bytes[at] == 0x80 && bytes[at + 2] == 0))) wrong++;
        }
        Check(wrong == 0, $"A5F4 accepts the open records without unmet conditions ({trees} trees, {wrong} wrong)");
        byte[] Raw(byte t) { var r = new byte[0xab]; if (t < 100) r[0x40] = 8; r[0x7c] = 50; r[0x88] = 2; return r; }   // t ≥ 100: a unit, DAT[40] & 8 = 0
        var building = new byte[0x60]; building.AsSpan(0x22, 5).Fill(0xff);
        var rich = new OriginalBuildPanel.Stocks(50, 0, 0, 2); var poor = new OriginalBuildPanel.Stocks(50, 0, 0, 1);
        var panel = new OriginalBuildPanel([3, 4, 100], 2, Raw);
        for (int t = 0; t < 40; t++) panel.Pass(building, rich, 3, 0, 0, 0);
        var spots = panel.Rows.Select(r => OriginalGroupPanel.Visible(r)!.Value).ToArray();
        Check(spots.Select((r, k) => r.X == 380 && r.Y == 0xf0 - 81 + 50 * k).All(x => x), $"Three rows rest in one column at x = 380 ({string.Join(" ", spots.Select(r => $"{r.X},{r.Y}"))})");
        (OriginalBuildPanel.Choice Kind, int Row) At(OriginalBuildPanel.Stocks s, int k) => panel.Click(building, s, (ushort)(spots[k].X + 9), (ushort)(spots[k].Y + 9));
        Check(At(rich, 1) == (OriginalBuildPanel.Choice.Building, 1) && At(rich, 2) == (OriginalBuildPanel.Choice.Unit, 2), "A click chooses the building of its row or orders the unit");
        for (int t = 0; t < 4; t++) panel.Pass(building, poor, 3, 0, 0, 0);
        Check(panel.Rows[0][0x10] == 0x1a && panel.Rows[2][0x10] == 8 && At(poor, 0).Kind == OriginalBuildPanel.Choice.None && At(poor, 2).Kind == OriginalBuildPanel.Choice.Unit,
            $"Without the people the building is grey (table 1Ah) and is not chosen, a unit is ordered in advance ({panel.Rows[0][0x10]:X}, {panel.Rows[2][0x10]:X})");
        for (int t = 0; t < 30; t++) panel.Pass(building, rich, 3, 0, 0, 0);
        Check(panel.Rows[0][0x10] == 8 && At(rich, 0).Kind == OriginalBuildPanel.Choice.Building, $"With the stocks back the row takes its colours again ({panel.Rows[0][0x10]:X})");
        building[0x26] = 100; Check(At(rich, 2).Kind == OriginalBuildPanel.Choice.None, "A full queue takes no order (62FE)");
        var lab = InterfaceData.Load().Armies.Single(a => a.Army == 2).FadedPortraits; Check(lab.Region(0, 0x1a) is { } grey && grey.Position.Y == 9 * lab.BandHeight, "The grey band 1Ah is in the exported atlas");
        building[0x26] = 0xff; var tall = new OriginalBuildPanel([.. Enumerable.Range(1, 10).Select(i => (byte)i)], 2, Raw);
        int Top() => BinaryPrimitives.ReadInt32LittleEndian(tall.Rows[0].AsSpan(8)); int rest = Top();
        for (int t = 0; t < 300; t++) tall.Pass(building, rich, 3, 0, 420, 20);
        int down = Top(); for (int t = 0; t < 300; t++) tall.Pass(building, rich, 3, 0, 420, 450);
        int up = Top(); Check(rest == 0xe0 - 270 && down > 0 && up < rest, $"A list of ten rows is higher than the window and rolls while the pointer stands at its edge ({rest}, at the top {down}, at the bottom {up})");
    }

    /// <summary>F5 and F9 of the game: the save of the skirmish and its load restore the world of the played game (the journal of the orders).</summary>
    private async Task SaveLoadSceneChecks()
    {
        GetTree().Root.Size = new Vector2I(1280, 800);
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
        for (int i = 0; i < 5; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        var hero = scene.Battle.Hero;
        Check(scene.Battle.Recording, "The skirmish of the game writes the journal of the orders");
        scene.Battle.Move([hero.Id], hero.Cell + new Vector2I(5, 3));
        for (int i = 0; i < 60; i++) scene.Battle.Advance(1 / 18.2);
        scene.SaveGame();
        string before = WorldFingerprint(scene.Battle); var cellBefore = scene.Battle.Hero.Cell; double elapsed = scene.Battle.Elapsed;
        for (int i = 0; i < 90; i++) scene.Battle.Advance(1 / 18.2);
        Check(WorldFingerprint(scene.Battle) != before, "The world goes on after the save");
        scene.LoadGame();
        Check(WorldFingerprint(scene.Battle) == before && scene.Battle.Hero.Cell == cellBefore && Math.Abs(scene.Battle.Elapsed - elapsed) < 1e-9 && scene.Battle.Recording,
            $"F9 returns the world of the save ({scene.Battle.Hero.Cell}, {scene.Battle.Elapsed:0.0} s)");
        scene.QueueFree();
    }

    /// <summary>F2 of the game: the second map is watched without the player (docs/campaign-plan.md, step 2); the frames and the drawing go on without exceptions, F2 returns to the first map.</summary>
    private async Task Map2SceneChecks()
    {
        GetTree().Root.Size = new Vector2I(1280, 800);
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
        for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        scene.NextMap();
        Check(MapAssets.Current == 2 && !scene.Battle.HasPlayer, "F2 switches to the map 2 without the player");
        for (int i = 0; i < 30; i++) { scene.Battle.Advance(1 / 18.2); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        int rival = scene.Battle.Actors.Count(a => a.Team == 2 && a.Alive);
        Check(scene.Battle.Outcome == "" && rival > 20, $"The map 2 runs in the scene with the settlement of Alexander at war ({rival} objects)");
        while (MapAssets.Current != 1) scene.NextMap();
        Check(MapAssets.Current == 1 && scene.Battle.HasPlayer, "F2 returns to the first map (through the others)");
        { var report = new System.Collections.Generic.List<string>(); int total = MapAssets.Available().Count(), loaded = 0;
          bool nine = false, tenOpen = false, beasts5 = false; for (int k = 0; k < total; k++) { scene.NextMap(); if (MapAssets.Current == 5) beasts5 = scene.Battle.Animals.Count > 0;
          if (MapAssets.Current == 5) nine = scene.Battle.Diplomacy.Count == 9 && scene.Battle.Diplomacy.Relations[0, 8] == 1 && scene.Battle.Diplomacy.Relations[8, 8] == 1 && scene.Battle.ParticipantCount == 9 && scene.Battle.Participant(8)[0x16] == 6; if (MapAssets.Current != 5 && scene.Battle.ParticipantCount != 8) nine = false; for (int i = 0; i < 10; i++) { scene.Battle.Advance(1 / 18.2); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); } if (scene.Battle.Actors.Count > 0) loaded++; if (MapAssets.Current == 10) tenOpen = scene.Battle.Outcome == ""; report.Add($"{MapAssets.Current}:{scene.Battle.Actors.Count}"); }
          Check(tenOpen, "Map 10 has no enemy: it is not won on the first updates");
          Check(beasts5, "Map 5: the beasts of the last participant (slot 8) are on the map");
          Check(nine, "Map 5 has nine participants ([6C6] = 9, the record of slot 8 is the beasts, character 6) and everyone knows the last one (2DF8, 26D6)");
          Check(total == 12 && loaded >= 11 && MapAssets.Current == 1, $"All 12 imported maps load and run in the scene ({string.Join(' ', report)})"); }
        scene.QueueFree();
    }

    /// <summary>The leader's «Построить» (ARMY__02 template 20, slot 4, mode 5): the panel shows it with +0F bit 10h (89F1), 61C7 → 51AC previews the castle
    /// of its script, and 520B's click on a valid place gives the order the state 4 (1197) carries out.</summary>
    /// <summary>The militia's slot 3 «Захватить» (mode 6): the button arms the mode and the click on an empty enemy machine goes to 52A6 (<see cref="Skirmish.OrderCapture"/>).</summary>
    private async Task CaptureSceneChecks()
    {
        GetTree().Root.Size = new Vector2I(1280, 800);
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
        for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        var battle = scene.Battle; battle.AiEnabled = false;
        Vector2I? at = null;
        for (int r = 5; r <= 12 && at == null; r++)
            for (int dx = -r; dx <= r && at == null; dx++) { var c = battle.PlayerCastle.Cell + new Vector2I(dx, r); if (battle.Inside(c) && battle.Inside(c + new Vector2I(3, 0)) && battle.CanStand(battle.Hero, c) && battle.CanStand(battle.Hero, c + new Vector2I(3, 0))) at = c; }
        var engine = battle.SpawnForTest(16, at!.Value, 1); engine.Record[0x31] = 0xff;
        var militia = battle.SpawnForTest(0, at.Value + new Vector2I(3, 0), 0);
        battle.Diplomacy.Hostile[battle.Rules.PlayerSlot] |= 1u << engine.Record[3];
        byte health = militia.Record[0x19]; militia.Record[0x19] = 0;   // a blow between his turns
        Check(!militia.Dying && scene.DrawnObjects.Contains(militia), "A unit struck down is drawn until his own turn, where he lies down");
        militia.Record[0x19] = health;
        scene.Selection.Clear(); scene.Selection.Add(militia.Id);
        var slot = scene.Hud.Commands()[3];
        Check(slot is { Mode: 6, Label: "Захватить" }, $"The militia's slot 3 is «Захватить», mode 6 ({slot?.Label}, {slot?.Mode})");
        if (slot == null) { scene.QueueFree(); return; }
        scene.OrderSlot(militia, slot);
        Check(scene.PendingOrder == 6, $"The button arms the mode 6 ({scene.PendingOrder})");
        scene.FocusWorld(engine.Position);
        for (int i = 0; i < 2; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        var screen = scene.GetViewport().GetCanvasTransform() * engine.Position;
        Input.ParseInputEvent(new InputEventMouseButton { ButtonIndex = MouseButton.Left, Pressed = true, Position = screen });
        Input.ParseInputEvent(new InputEventMouseButton { ButtonIndex = MouseButton.Left, Pressed = false, Position = screen });
        await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        Check(scene.PendingOrder == 0 && System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(militia.Record.AsSpan(0x1c)) == engine.Id && (militia.Record[0x14] & 0xf8) == 0x58,
            $"52A6: the click on the machine writes +1C = the machine and +14 = 58h (+1C = {System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(militia.Record.AsSpan(0x1c))}, machine {engine.Id}, +14 = {militia.Record[0x14]:X}, mode {scene.PendingOrder})");
        scene.QueueFree();
    }

    /// <summary>The footprints (ARMY__00 types 1, 10h, 17h) are drawn as sprites only. Their scripts never write +17 (FFh from 9727), and the fallback circle of the catapult's smoke took them too:
    /// a white disc of 231 px for every footprint (the user's photo, 21.12). The picture 100 px away from a new footprint must not change.</summary>
    private async Task FootprintSceneChecks()
    {
        GetTree().Root.Size = new Vector2I(1280, 800);
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
        for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        var battle = scene.Battle; battle.AiEnabled = false; battle.Paused = true;
        var at = battle.Hero.Position; scene.FocusWorld(at);
        async Task<Image?> Shot()
        {
            scene.QueueRedraw();
            for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            if (DisplayServer.GetName() == "headless") return null;
            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            return GetViewport().GetTexture().GetImage();
        }
        foreach (byte type in new byte[] { 1, 0x10, 0x17 })
        {
            var before = await Shot();
            var print = new byte[0x22]; Array.Fill(print, (byte)0xff);
            print[3] = (byte)(type == 1 ? 9 : type == 0x10 ? 1 : 17); print[4] = 0;
            Check(battle.Fx.Adopt(0, type, 0, (uint)at.X, (uint)at.Y, print), $"A footprint of type {type:X}h stands in the pool");
            var record = battle.Stones.First(r => r[0] == type && r[1] == 0);
            Check(record[0x17] == 0xff && SkirmishMain.SmokeCircle(record) == null, $"The footprint {type:X}h (+17 = FFh) has no circle, only its sprite");
            var after = await Shot();
            if (before != null && after != null)
            {
                var centre = scene.GetViewport().GetCanvasTransform() * at; int changed = 0, probes = 0;
                for (int dy = -120; dy <= 120; dy += 8) for (int dx = -120; dx <= 120; dx += 8)
                {
                    if (dx * dx + dy * dy < 80 * 80) continue;
                    var p = (Vector2I)(centre + new Vector2(dx, dy) * scene.Camera.Zoom.X); if (p.X < 0 || p.Y < 0 || p.X >= before.GetWidth() || p.Y >= before.GetHeight()) continue;
                    probes++; if (!before.GetPixelv(p).IsEqualApprox(after.GetPixelv(p))) changed++;
                }
                DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build")); after.SavePng($"res://build/footprint-{type:x}.png");
                Check(probes > 100 && changed == 0, $"The footprint {type:X}h changes nothing 80 px away from it ({changed} of {probes} points)");
            }
            battle.Stones.Remove(record);
        }
        var smoke = new byte[0x22]; smoke[0] = OriginalCatapultRules.Explosion;
        Check(Enumerable.Range(0, 256).All(b => { smoke[0x17] = (byte)b; return SkirmishMain.SmokeCircle(smoke) is { } c && c.Radius is >= 0 and <= 24 && c.Color.A is >= 0 and <= 1; }), "The stand-in circle of the smoke stays within 24 px for every counter");
        scene.QueueFree();
    }

    private async Task LeaderBuildSceneChecks()
    {
        GetTree().Root.Size = new Vector2I(1280, 800);
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
        for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        var hero = scene.Battle.Hero; scene.Selection.Clear(); scene.Selection.Add(hero.Id);
        hero.Record[0x0f] &= 0xef; var hidden = scene.Hud.Commands()[4];
        hero.Record[0x0f] |= 0x10; var shown = scene.Hud.Commands()[4];
        Check(hidden == null && shown is { Mode: 5 }, $"The leader's slot 4 «Построить» (mode 5) shows only with +0F bit 10h: without {hidden?.Label ?? "none"}, with {shown?.Label ?? "none"} mode {shown?.Mode}");
        if (shown == null) { scene.QueueFree(); return; }
        scene.OrderSlot(hero, shown);
        Check(scene.PlacingLeader && scene.PlacingTemplate == scene.Battle.LeaderBuildEntry(hero) && scene.PlacingTemplate?.Name == "Замок", $"51AC previews the castle of the leader's script ({scene.PlacingTemplate?.Name})");
        Vector2I site = default; bool found = false;
        for (int r = 4; r < 14 && !found; r++)
            foreach (var d in new Vector2I[] { new(r, 0), new(-r, 0), new(0, r), new(0, -r), new(r, r), new(-r, -r), new(r, -r), new(-r, r) })
                if (scene.Battle.ProbeLeaderBuild(hero, hero.Cell + d).Status == ConstructionPlacementStatus.Clear) { site = hero.Cell + d; found = true; break; }
        scene.Camera.Zoom = Vector2.One * 2; scene.FocusWorld((Vector2)(site * 32));
        for (int i = 0; i < 2; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        var screen = scene.GetViewport().GetCanvasTransform() * ((Vector2)(site * 32) + Vector2.One * 16);
        if (DisplayServer.GetName() != "headless")
        {
            Input.WarpMouse(screen);
            for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build"));
            GetViewport().GetTexture().GetImage().SavePng("res://build/leader-build.png");
        }
        Input.ParseInputEvent(new InputEventMouseButton { ButtonIndex = MouseButton.Left, Pressed = true, Position = screen });
        Input.ParseInputEvent(new InputEventMouseButton { ButtonIndex = MouseButton.Left, Pressed = false, Position = screen });
        await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        bool ordered = !scene.PlacingLeader && hero.Record[0x32] == site.X && hero.Record[0x33] == site.Y;
        SkirmishActor? castle = null;
        for (int t = 0; t < 8 && castle == null; t++)
        {
            scene.Battle.Advance(1 / 18.2);
            castle = scene.Battle.Actors.FirstOrDefault(a => a.Team == 0 && a.Alive && a.Source.TemplateFile == "ARMY__02.DAT" && a.Source.TemplateIndex == Skirmish.LeaderBuildTemplate && a.Cell == site);
        }
        Check(found && ordered && castle != null, $"520B: the click on the valid place {site} ends the mode, writes +32/+33 ({hero.Record[0x32]},{hero.Record[0x33]}) and the state 4 founds the castle there ({castle?.Cell})");
        scene.QueueFree();
    }

    /// <summary>«Вырыть яму» on the screen (docs/worker-orders.md): the button of the slot 5, the preview of the pit, the click, the pit under the units on the layer of the ground.</summary>
    private async Task WorkerPitSceneChecks()
    {
        GetTree().Root.Size = new Vector2I(1280, 800);
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene); scene.SetProcess(true);
        for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        var battle = scene.Battle; var home = battle.PlayerCastle.Cell; SkirmishActor? worker = null; Vector2I site = default;
        foreach (var c in Enumerable.Range(0, 41 * 41).Select(k => home + new Vector2I(k % 41 - 20, k / 41 - 20)).OrderBy(c => c.DistanceSquaredTo(home)).Where(c => battle.PitGround((uint)c.X << 5, (uint)c.Y << 5) && Enumerable.Range(0, 81).All(k => Free(battle, c + new Vector2I(k % 9 - 4, k / 9 - 4)))))
        {
            worker = battle.SpawnForTest(10, c + new Vector2I(3, 0), 0); worker.Record[0x0f] = 0x3f; battle.Advance(1 / 18.2);   // +0F as AH = 0 of 7F5 leaves it: all six buttons
            if (battle.ProbePlaceable(worker, c).Status == ConstructionPlacementStatus.Clear) { site = c; break; }
            battle.Occupancy.ClearReference(worker.Id); worker.Record[0x19] = 0; worker = null;
        }
        Check(worker != null, "A place for the pit near the castle"); if (worker == null) { scene.QueueFree(); return; }
        battle.SetWallet(0, new ResourceQuad(1000, 1000, 1000, 5));
        scene.Selection.Clear(); scene.Selection.Add(worker.Id); var button = scene.Hud.Commands()[5];
        Check(button is { Mode: 5, Present: true }, $"The worker's slot 5 is «Вырыть яму» (mode {button?.Mode}, {button?.Label})"); if (button == null) { scene.QueueFree(); return; }
        scene.OrderSlot(worker, button);
        Check(scene.PlacingLeader && scene.PlacingTemplate?.RawRecordHex == battle.TemplateOf(Skirmish.PitTemplate).RawRecordHex, $"51AC previews the pit ({scene.PlacingTemplate?.Name})");
        scene.Camera.Zoom = Vector2.One * 2; scene.FocusWorld((Vector2)(site * 32));
        for (int i = 0; i < 2; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        var screen = scene.GetViewport().GetCanvasTransform() * ((Vector2)(site * 32) + Vector2.One * 16);
        async Task Shot(string name)
        {
            if (DisplayServer.GetName() == "headless") return;
            for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build")); GetViewport().GetTexture().GetImage().SavePng($"res://build/{name}.png");
        }
        if (DisplayServer.GetName() != "headless") Input.WarpMouse(screen);
        await Shot("pit-preview");
        Input.ParseInputEvent(new InputEventMouseButton { ButtonIndex = MouseButton.Left, Pressed = true, Position = screen });
        Input.ParseInputEvent(new InputEventMouseButton { ButtonIndex = MouseButton.Left, Pressed = false, Position = screen });
        await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        Check(!scene.PlacingLeader && worker.Record[0x32] == site.X && worker.Record[0x33] == site.Y && (worker.Record[0x14] & 0x68) == 0x68 | (worker.Record[0x14] & 7) == 5, $"520B: the click ends the mode and gives the order ({worker.Record[0x32]},{worker.Record[0x33]}, {worker.Record[0x14]:X})");
        SkirmishActor? pit = null; void Run(Func<bool> until) { for (int t = 0; t < 600 && !until(); t++) battle.Advance(1 / 18.2); }
        Run(() => (pit ??= battle.Actors.FirstOrDefault(Skirmish.IsWorkerPit)) != null && (sbyte)pit.Record[0x19] >= 10); await Shot("pit-digging");
        Run(() => pit?.Record[0x15] == 1); Check(pit?.Record[0x15] == 1 && !scene.DrawnObjects.Contains(pit), "The pit is dug and drawn on the ground, not among the units");
        battle.Move([worker.Id], site + new Vector2I(3, 1)); for (int t = 0; t < 60; t++) battle.Advance(1 / 18.2); await Shot("pit-ready");
        int enemy = battle.Rules.EnemySlot; battle.Diplomacy.Hostile[battle.Rules.PlayerSlot] |= 1u << enemy; battle.Diplomacy.Hostile[enemy] |= 1u << battle.Rules.PlayerSlot;
        battle.SpawnForTest(18, site, 1); Run(() => pit!.Record[0x15] == 3); await Shot("pit-open"); Check(pit!.Record[0x15] == 3, $"A knight has opened it (phase {pit.Record[0x15]}, {battle.Outcome}, paused {battle.Paused})");
        scene.QueueFree();
    }

    /// <summary>The leader at the edge of the first map goes to the second one (docs/campaign-transition.md): the world is the second map, the leader of the player stands on it, the frames go on.</summary>
    private async Task BorderCrossingSceneChecks()
    {
        GetTree().Root.Size = new Vector2I(1280, 800);
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
        scene.CampaignSavePath = System.IO.Path.Combine(System.IO.Path.GetTempPath(), $"nw-border-{System.Environment.ProcessId}.sav"); if (System.IO.File.Exists(scene.CampaignSavePath)) System.IO.File.Delete(scene.CampaignSavePath);
        for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        Check(!scene.CheckBorderCrossing() && MapAssets.Current == 1, "The leader in the middle of the first map stays on it");
        Check(OriginalCampaignExit.Direction(0, 5, 64, 64) == 6 && OriginalCampaignExit.Direction(5, 0, 64, 64) == 0 && OriginalCampaignExit.Direction(0, 0, 64, 64) == 0 && OriginalCampaignExit.Direction(63, 5, 64, 64) == 2 && OriginalCampaignExit.Direction(5, 63, 64, 64) == 4 && OriginalCampaignExit.Direction(5, 5, 64, 64) == -1, "The border cell gives the direction in the order north, west, south, east (9302..932C)");
        { var east = OriginalCampaignExit.Arrival(2, 1, 1, 2000, 600); var west = OriginalCampaignExit.Arrival(6, 1, 1, 30, 600); var south = OriginalCampaignExit.Arrival(4, 1, 1, 700, 4000); var north = OriginalCampaignExit.Arrival(0, 1, 1, 700, 20);
          Check(east == (2, 1, 0x30, 600) && west == (0, 1, 0x30 + 0xfa0, 600) && south == (1, 2, 700, 0x20) && north == (1, 0, 700, 0x30 + 0xfa0), $"The arrival position of 10799 (east {east}, west {west}, south {south}, north {north})"); }
        var hero = scene.Battle.Hero; System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(hero.Record.AsSpan(4), 20); System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(hero.Record.AsSpan(8), 600);
        for (int i = 0; i < 200; i++) scene.Battle.Advance(1 / 18.2);   // the AI takes its census (strength and population) before the leader leaves
        { var ds = new byte[0x1000]; "data\\scena_01.scn\0"u8.CopyTo(ds.AsSpan(0x100)); var rd = new CampaignDos(new FileSaveDos(System.IO.Path.GetTempFileName())); var q = new DosRegs { Eax = 0x3d00, Edx = 0x100 }; rd.Int21(q, ds);
          var f = new DosRegs { Eax = 0x3f00, Ebx = q.Eax, Ecx = 0x400, Edx = 0x200 }; rd.Int21(f, ds);
          Check(!q.Cf && f.Eax == 932 && System.Text.Encoding.ASCII.GetString(ds, 0x200 + 0x16, 12) == "map_1_01.obe", $"The transfer reads the original scenario SCENA_01.SCN (932 bytes, objects file name inside), got {f.Eax}");
          "data\\scena_99.scn\0"u8.CopyTo(ds.AsSpan(0x100)); var none = new DosRegs { Eax = 0x3d00, Edx = 0x100 }; rd.Int21(none, ds);
          Check(none.Cf && (none.Eax & 0xffff) == 2, $"A file that is not there is the error 2 of DOS, not made-up bytes (CF {none.Cf}, AX {none.Eax & 0xffff})"); }
        Check(!scene.CheckBorderCrossing() && MapAssets.Current == 1, "The leader at the west edge of the first place has no neighbour there and stays");
        System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(hero.Record.AsSpan(4), (uint)(scene.Battle.Map.Width * 32 - 20));
        { // D12C: on a cell of terrain class 1 the leader at the edge does not leave
          var m = scene.Battle.Map; int cellX = m.Width - 1, cellY = 18; int at = cellY * m.Width + cellX; uint saved = m.Cells[at]; uint blocked = 0; bool found = false;
          for (int c = 0; c < m.Cells.Length && !found; c++) if ((scene.Battle.TerrainByte(new Vector2I(c % m.Width, c / m.Width)) & 7) == 1) { blocked = m.Cells[c]; found = true; }
          if (found) { m.Cells[at] = blocked; System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(hero.Record.AsSpan(8), (uint)(cellY * 32 + 10)); }
          bool stays = !scene.CheckBorderCrossing() && MapAssets.Current == 1; m.Cells[at] = saved; System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(hero.Record.AsSpan(8), 600);
          Check(found && stays, $"The leader on a border cell of terrain class 1 does not leave (D12C; class-1 cell found {found})"); }
        bool crossed = scene.CheckBorderCrossing();
        Check(crossed && MapAssets.Current == 2 && scene.Battle.HasPlayer && scene.Battle.Hero.Alive && scene.Battle.Hero.Team == 0, $"The leader at the edge goes to the second map (crossed {crossed}, map {MapAssets.Current}, player {scene.Battle.HasPlayer}, hero alive {scene.Battle.Hero.Alive}, team {scene.Battle.Hero.Team}, log {scene.Battle.Events.LastOrDefault()})");
        for (int i = 0; i < 20; i++) { scene.Battle.Advance(1 / 18.2); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        Check(scene.Battle.Outcome == "" && scene.Battle.Hero.Alive, "The second map goes on with the leader of the player");
        { string tmp = System.IO.Path.Combine(System.IO.Path.GetTempPath(), $"nw-cs-{System.Environment.ProcessId}.sav"); if (System.IO.File.Exists(tmp)) System.IO.File.Delete(tmp);
          var cs = new CampaignState { State = 3, PlaceX = 5 }; cs.Regions[11509] = 0; cs.Regions[12000] = 7; cs.Regions[25000] = 9; var d1 = new FileSaveDos(tmp); cs.Write(d1); d1.Close();
          var back = new CampaignState(); var d2 = new FileSaveDos(tmp); bool ok = back.Read(d2); d2.Close(); int df = -1; for (int i = 0; ok && i < cs.Regions.Length; i++) if (back.Regions[i] != cs.Regions[i]) { df = i; break; }
          Check(ok && df < 0 && back.State == 3, $"The state of the campaign alone reads back ({df}, file {new System.IO.FileInfo(tmp).Length})"); System.IO.File.Delete(tmp); }
        var reread = new CampaignState(); var dos = new FileSaveDos(scene.CampaignSavePath); bool read = reread.Read(dos); dos.Close();
        Check(read && reread.State == 1 && reread.PlaceX == 1 && reread.Missions == 1 && (reread.Regions[0] & 1) != 0, $"The campaign state is in the save file: leader gone, place {reread.PlaceX}, {reread.Missions} mission in the region of the first map");
        int placed = 0; for (int a = 0; a < CampaignState.Armies; a++) { int r = 0 * OriginalCampaignRegions.Region + 1 + a * OriginalCampaignRegions.Record; if (reread.Regions[r + 0x15] != 0 || reread.Regions[r + 0x16] != 0) placed++; }
        Check(placed >= 1, $"The region of the first map keeps the cells of the settlements of the armies ({placed} of them, +15/+16 from the AI blocks)");
        var again = new FileSaveDos(scene.CampaignSavePath); var box2 = new CampaignState(); bool ok2 = box2.Read(again); int diff = -1; for (int i = 0; ok2 && i < box2.Regions.Length; i++) if (box2.Regions[i] != scene.Campaign.Regions[i]) { diff = i; break; } Check(ok2 && diff < 0, $"The regions read back as written (first difference {diff}: {(diff >= 0 ? box2.Regions[diff] : 0)} vs {(diff >= 0 ? scene.Campaign.Regions[diff] : 0)}, file {new System.IO.FileInfo(scene.CampaignSavePath).Length})"); again.Close();
        { var vd = new FileSaveDos(scene.CampaignSavePath); Check(!CampaignState.HasVictory(vd), "A campaign in progress has no record 66h"); vd.Close();
          scene.CampaignWon(); vd = new FileSaveDos(scene.CampaignSavePath); bool won = CampaignState.HasVictory(vd); vd.Close();
          var after = new CampaignState(); var rd = new FileSaveDos(scene.CampaignSavePath); bool still = after.Read(rd); rd.Close();
          Check(won && still && after.Missions == scene.Campaign.Missions, "The won campaign writes the record 66h and keeps the state record (32AA, FA79)"); }
        var map = scene.ToggleCampaignMap(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        var flagList = map.Flags();
        Check(scene.CampaignMapOpen && flagList.Length >= 1, $"The campaign map opens and shows the flags of the armies of the first map ({flagList.Length})");
        if (flagList.Length > 0) { var f = flagList[0]; var hit = map.FlagAt(new Vector2(f.X, f.Y)); Check(hit is { } h && h.Army == f.Army && h.Region == f.Region, "A point on a flag finds it (1A840)"); }
        if (flagList.Length > 0)
        {
            var f = flagList[0]; map.Click(new Vector2(f.X, f.Y), false);
            Check(map.Selected is { } sel0 && sel0.Army == f.Army, "A click on a flag opens the window of its settlement (1AA71)");
            var r = map.WindowRect(); Check(r.Size.X == 250 && r.Size.Y == (f.Own ? 200 : 150) && r.Position.X >= 0 && r.End.X <= 640 && r.End.Y <= 480, $"The window is 250x{(f.Own ? 200 : 150)} on the screen ({r})");
            map.Click(new Vector2(r.Position.X + 20, r.Position.Y + 20), false); Check(map.Selected != null, "A click inside the window keeps it");
            map.Click(new Vector2(r.Position.X + 20, r.Position.Y + 20), true); Check(map.Selected == null, "A right click closes the window");
            map.Click(new Vector2(f.X, f.Y), false); Check(map.Selected != null, "The flag opens the window again");
            var outside = r.Position.X > 0 ? new Vector2(r.Position.X - 1, r.Position.Y + 20) : new Vector2(r.End.X + 1, r.End.Y - 20);
            map.Click(outside, false); Check(map.Selected == null, "A click outside the window closes it (1AAC6)");
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        }
        Check(map.FlagAt(new Vector2(-100, -100)) == null, "A point far from the flags finds nothing");
        scene.ToggleCampaignMap(); Check(!scene.CampaignMapOpen, "The second press closes the map");
        { // 44C0: the dead leader erases the entry of his participant in the episode block (FFh at DS:1CCB + 16h * participant), the slot record keeps it
          var lost = new CampaignState(); bool before = lost.IsLost(0); lost.LeaderLost(0); string tmp2 = System.IO.Path.Combine(System.IO.Path.GetTempPath(), $"nw-lost-{System.Environment.ProcessId}.sav"); if (System.IO.File.Exists(tmp2)) System.IO.File.Delete(tmp2);
          var w2 = new FileSaveDos(tmp2); lost.Write(w2); w2.Close(); var back2 = new CampaignState(); var r2 = new FileSaveDos(tmp2); bool okLost = back2.Read(r2); r2.Close(); System.IO.File.Delete(tmp2);
          Check(!before && okLost && back2.IsLost(0) && !back2.IsLost(1) && back2.Episode[6 + 0x16 * 2] == lost.Episode[6 + 0x16 * 2], "The lost leader's entry (FFh) survives the slot record, the other entries stay");
          { byte ai = (byte)Enumerable.Range(0, 8).First(p => p != scene.Battle.Rules.PlayerSlot && !scene.Campaign.IsLost((byte)p)); bool was = scene.Campaign.IsLost(ai); scene.Battle.LeaderEntryLost(ai); scene.ApplyLostLeaders();
            Check(!was && scene.Campaign.IsLost(ai), $"8A54's FFh of another participant's leader (slot {ai}) reaches the episode block of the campaign"); }
          scene.Battle.Hero.Health = 0; for (int i = 0; i < 600 && !scene.Battle.Outcome.StartsWith("Поражение"); i++) scene.Battle.Advance(1 / 18.2);
          Check(scene.Battle.Outcome.StartsWith("Поражение"), "The dead leader of the second map ends the mission after the delay of 44C0");
          scene.CampaignLeaderLost(); var d3 = new FileSaveDos(scene.CampaignSavePath); var fileState = new CampaignState(); bool ok3 = fileState.Read(d3); d3.Close();
          Check(ok3 && fileState.IsLost((byte)scene.Battle.Rules.PlayerSlot), "The file of the campaign holds the erased entry of the lost leader"); }
        MapAssets.Current = 1; scene.QueueFree(); System.IO.File.Delete(scene.CampaignSavePath);
    }
}
