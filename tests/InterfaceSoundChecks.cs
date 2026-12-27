using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>The sounds of the selection and of the buildings (docs/sound-events.md): 4AF8/4BA1 → 4, 4C3B → 5, 5084 → 6 of WORK.FX, and the voice A444 of a finished building from the bank of its army.</summary>
    private async Task InterfaceSoundChecks()
    {
        async Task Frame() => await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); scene.ProcessMode = ProcessModeEnum.Disabled; AddChild(scene);
        try
        {
            await Frame(); var battle = scene.Battle; battle.Advance(1 / 18.2);
            var heard = new List<int>(); scene.InterfaceSoundStarted = heard.Add;
            void Mouse(MouseButton button, bool pressed, Vector2 at) { var e = new InputEventMouseButton { ButtonIndex = button, Pressed = pressed, Position = at }; if (pressed) scene._UnhandledInput(e); else scene._Input(e); }
            async Task Click(Vector2 point) { scene.FocusWorld(point); await Frame(); var at = scene.GetViewport().GetCanvasTransform() * point; Mouse(MouseButton.Left, true, at); Mouse(MouseButton.Left, false, at); }
            string Take() { string s = string.Join(' ', heard); heard.Clear(); return s; }
            void Quiet() { foreach (var p in scene.GetChildren().OfType<AudioStreamPlayer>().Where(p => p.Bus == "Master")) p.Stop(); }   // the samples of the checks before must not hold back the next one (1414D)
            int random = battle.RandomIndices[2];

            // 49F5..4A27: the leader by the key (F, End) is selected with the sound 4; silent when he is the one selected already
            void Press(Key key) => scene._UnhandledInput(new InputEventKey { Keycode = key, PhysicalKeycode = key, Pressed = true });
            foreach (var key in new[] { Key.F, Key.End })
            {
                Quiet(); scene.Selection.Clear(); Take(); Press(key); Check(scene.Selection.SetEquals([battle.Hero.Id]) && Take() == "4", $"4A0D: {key} selects the leader with the sound 4");
                Quiet(); Press(key); Check(scene.Selection.SetEquals([battle.Hero.Id]) && Take() == "", $"49FB: {key} again is silent, the leader is selected already");
            }
            var hand = battle.SpawnForTest(11, Enumerable.Range(0, 441).Select(k => battle.PlayerCastle.Cell + new Vector2I(k % 21 - 10, k / 21 - 10)).First(c => battle.CanStand(battle.Hero, c) && (c - battle.PlayerCastle.Cell).LengthSquared() > 36), 0);
            // 4D50 and 50F4: an armed button sounds and is over after a click on any place of the map, whatever comes of the walk
            foreach (int order in new[] { 2, 4 })
            {
                var wall = battle.PlayerCastle.Position; Check(!battle.Harvestable(battle.PlayerCastle.Cell), "no forest under the castle");
                Quiet(); scene.Selection.Clear(); scene.Selection.Add(order == 2 ? battle.Hero.Id : hand.Id); Take(); scene.ArmOrder(order); Check(scene.PendingOrder == order, $"the order {order} is armed");
                await Click(wall); Check(scene.PendingOrder == 0 && Take() == "4", $"4DA1, 5128: the order {order} on a place it cannot use sounds with 4 and ends (left {scene.PendingOrder})");
            }
            // F75D: two messages of one step ask for the sound 1 twice, and both are heard
            Quiet(); scene.InterfaceSound(1); scene.InterfaceSound(1); Check(Take() == "1 1" && scene.GetChildren().OfType<AudioStreamPlayer>().Count(p => p.Playing && p.Bus == "Master") == 2, "F75D: two messages at once sound together (1414D lets two through)");
            scene.Selection.Clear(); Quiet(); random = battle.RandomIndices[2];

            await Click(battle.PlayerCastle.Position); Check(scene.Selection.SetEquals([battle.PlayerCastle.Id]) && Take() == "4", "4AF8: a click on a building selects it with the sound 4");
            Quiet(); await Click(battle.Hero.Position); Check(scene.Selection.SetEquals([battle.Hero.Id]) && Take() == "4", "4AF8: a click on a unit selects it with the sound 4");
            Quiet(); await Click(battle.Hero.Position); Check(Take() == "4", "4AE9: the object selected already sounds again");
            Check(scene.GetChildren().OfType<AudioStreamPlayer>().Any(p => p.Playing && p.Bus == "Master"), "The sound has a player of its own that plays");
            Quiet(); var map = new Vector2(battle.Map.Width, battle.Map.Height) * 32;
            scene.SelectBox(Vector2.Zero, map - Vector2.One); Check(scene.SelectedSquad != 0 && Take() == "5", "4C3B: a box over several units makes a squad with the sound 5");
            Quiet(); scene.SelectBox(battle.Hero.Position, battle.Hero.Position); Check(scene.Selection.SetEquals([battle.Hero.Id]) && Take() == "4", "4BA1: a box over one unit sounds as a click");
            var empty = Enumerable.Range(0, battle.Map.Width * battle.Map.Height).Select(i => new Vector2I(i % battle.Map.Width, i / battle.Map.Width)).First(c => battle.At((Vector2)c * 32 + Vector2.One * 16) == null);
            Quiet(); scene.SelectBox((Vector2)empty * 32 + Vector2.One, (Vector2)empty * 32 + Vector2.One); Check(Take() == "", "4B79: an empty box is silent");
            Check(battle.RandomIndices[2] == random, "The sounds of the interface leave the random stream [19ED] of the world alone");

            Quiet(); scene.SelectCastle(); Take(); battle.GrantPeople(8);
            var site = FarmSite(battle); scene.BeginFarmPlacement();
            await Click(battle.PlayerCastle.Position); Check(scene.PlacingFarm && Take() == "", "502E: a refused place is silent");
            int before = battle.Actors.Count; await Click((Vector2)site * 32 + Vector2.One * 16);
            Check(battle.Actors.Count == before + 1 && !scene.PlacingFarm && Take() == "6", "5084: the accepted place of a building sounds with 6");
            var farm = battle.Actors[^1];

            // The list «Выбор» of the castle and the inventory: every pass of the timer runs their callbacks.
            void Run(int passes) { for (int i = 0; i < passes; i++) scene.RunClock(1 / SkirmishMain.TimerHz); }
            void Pointer(uint buttons, int x, int y) { scene.InventoryMouse = (buttons, x, y); Run(4); }
            Quiet(); scene.SelectCastle(); Take(); scene.BuildMenuOpen = false; Run(2); Take(); scene.BuildMenuOpen = true; Run(3); Check(scene.BuildPanel != null && Take() == "", "538D: the list opens without a sound");
            scene.BuildMenuOpen = false; Run(3); Check(scene.BuildPanel == null && Take() == "2", "5CD3: the closed list sounds once with 2");
            scene.BuildMenuOpen = true; Run(3); scene.BeginFarmPlacement(); Run(3); Check(Take() == "2", "5C2E: a chosen building closes the list with the same sound");
            Mouse(MouseButton.Right, true, scene.MapScreenRect.GetCenter()); Quiet(); scene.BuildMenuOpen = false; Run(3); Take();

            Quiet(); System.Array.Clear(battle.Inventory); battle.PickUp(battle.Hero, 24); Check(scene.InventoryActive && Take() == "19", "1249B: an item taken by the player sounds with 13h and opens the window");
            Pointer(0, 300, 240); Pointer(2, 300, 240); Pointer(0, 300, 240); Run(4); Check(!scene.InventoryActive && !scene.InventoryShown && Take() == "2", "12723: the inventory closes with the sound 2");
            Quiet(); scene.OpenInventory(); Run(4); Check(Take() == "", "12670: the opening asks for 0, which is silent"); Pointer(2, 300, 240); Pointer(0, 300, 240); scene.InventoryMouse = null; heard.Clear(); System.Array.Clear(battle.Inventory);

            for (int i = 0; i < 9000 && farm.ConstructionRemaining > 0; i++) battle.Advance(1 / 18.2);
            battle.Sounds.Clear(); int voices = 0; for (int i = 0; i < 60 * 18; i++) { battle.Advance(1 / 18.2); voices += battle.Sounds.Count(s => s.Bank == "ARMY__02.FX" && s.Id == 11 && s.Position == farm.Position); battle.Sounds.Clear(); }
            Check(farm.ConstructionRemaining == 0 && voices > 0, $"ARMY__02.WRK 7CE: a finished farm speaks with the sound 11 ({voices} times a minute)");

            string Heard() => scene.VoicesAt((Vector2I)(farm.Position / 32).Floor()).LastOrDefault() is { Bus: not null } voice ? $"{voice.Bus} {voice.Volume}" : "none";
            async Task<string> At(int dx, int dy) { scene.FocusWorld(((Vector2)(farm.Cell + new Vector2I(dx, dy)) + Vector2.One / 2) * 32); battle.Sounds.Clear(); battle.ObjectVoice(farm, 11, 0); scene.ProcessMode = ProcessModeEnum.Inherit; await Frame(); await Frame(); await Frame(); scene.ProcessMode = ProcessModeEnum.Disabled; return Heard(); }
            for (int left = -16; left <= 16; left++) for (int down = -16; down <= 16; down++) { var (l, r) = OriginalStereoMixer.Gains(left, down); Check(l == 0 || r == 0, "13F93 leaves one side silent"); }
            foreach (var shift in new[] { new Vector2I(3, 0), new Vector2I(6, 2), new Vector2I(20, 0) })
            {
                string got = await At(shift.X, shift.Y); var c = scene.SoundCentre(); var (l, r) = OriginalStereoMixer.Gains((int)farm.Position.X / 32 - c.X, (int)farm.Position.Y / 32 - c.Y); string want = l > 0 ? $"AmbientLeft {l}" : $"AmbientRight {r}";
                Check(got == want, $"13F93: a farm at {farm.Cell} sounds from the view at {c} with {want}: {got}");
            }
            scene.ProcessMode = ProcessModeEnum.Disabled; Quiet(); heard.Clear();
            BuildTestFactory(battle); battle.SetResources(new(60000, 60000, 60000, 60000)); System.Array.Fill(battle.FogMap, (byte)0);
            var factory = battle.Actors.First(x => Skirmish.IsFactory(x) && x.Team == 0); scene.Selection.Clear(); scene.Selection.Add(factory.Id); scene.BeginFencePlacement();
            var near = Enumerable.Range(0, 41 * 41).Select(i => battle.PlayerCastle.Cell + new Vector2I(i % 41 - 20, i / 41 - 20)).Where(c => c.X > 8 && c.Y > 8);
            var from = near.First(c => battle.BridgeCells(c, c + new Vector2I(3, 0)).All(battle.BridgeCellFree)); Vector2 Middle(Vector2I c) => (Vector2)c * 32 + Vector2.One * 16;
            before = battle.Actors.Count; await Click(Middle(from)); Check(scene.PlacingBridge && battle.Actors.Count == before && Take() == "", "5058..5082: the first point of a line is silent");
            await Click(Middle(from + new Vector2I(3, 0))); string line = Take();
            Check(!scene.PlacingBridge && battle.Actors.Count > before && line == "6", $"5084..50C4: the second point lays the line with the sound 6 and ends the tool (placing {scene.PlacingBridge}, laid {battle.Actors.Count - before}, sounds {line})");
            GD.Print($"Interface sounds: farm voices per minute {voices}");
        }
        finally { RemoveChild(scene); scene.QueueFree(); await Frame(); }
    }
}
