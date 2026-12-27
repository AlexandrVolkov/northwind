using Godot;
using Northwind;
using System.Buffers.Binary;

public partial class TestRunner
{
    /// <summary>The inventory by the mouse of the real screen, in the port and in the remake: the name comes over the drawn row, the sight ball (0Ch) opens the very cell under the pointer at any zoom, the disease (0Dh) finds
    /// the object under it, and the right button leaves the tool. <paramref name="pictures"/> takes the pictures of the three states.</summary>
    private void ThingsByMouse(SkirmishMain game, float zoom, out Func<Func<string, System.Threading.Tasks.Task>, System.Threading.Tasks.Task> pictures)
    {
        Check(game.Hud.Shift > 0, $"The screen of the check is wide ({game.Hud.Width})"); var b = game.Battle; var spot = game.MapScreenRect.GetCenter();
        void Pass(uint buttons, Vector2 at, int n = 4) { game.InventoryScreen = (buttons, at); for (int k = 0; k < n; k++) game._Process(1 / 70.0); }
        Vector2 Row(byte code) { var r = game.Hud.InventoryRows().Single(r => r.Code == code).Rect; return game.HudOrigin + r.GetCenter() * game.HudScale; }
        void Open(params byte[] codes) { Array.Clear(b.Inventory); codes.CopyTo(b.Inventory, 0); game.OpenInventory(); Pass(0, spot, 60); }
        void Take(byte code) { var at = Row(code); Pass(0, at); Check(game.InventoryWindow!.Shown == code, $"The pointer over the picture names the thing ({game.InventoryWindow.Shown}, {code})"); Pass(1, at); Pass(0, at); }
        Vector2 Screen(Vector2I cell) => game.GetViewport().GetCanvasTransform() * ((Vector2)cell * 32 + new Vector2(20, 9));
        var usual = game.Camera.Zoom; game.Camera.Zoom = usual * zoom; game.Camera.ForceUpdateScroll();
        var view = game.VisibleWorld(); var cells = new[] { .15f, .5f, .8f }.Select(k => (Vector2I)((view.Position + view.Size * new Vector2(k, .5f)) / 32).Floor()).ToArray();
        foreach (var cell in cells)
        {
            Open(16, 31); Take(16); Check(game.InventoryWindow!.State == 0xc, $"The ball waits for a place ({game.InventoryWindow.State})");
            Array.Fill(b.FogMap, (byte)0xff); Pass(0, Screen(cell)); Pass(1, Screen(cell)); Pass(0, Screen(cell)); int w = b.Map.Width;
            var open = Enumerable.Range(0, b.FogMap.Length).Where(k => (b.FogMap[k] & 1) == 0).Select(k => new Vector2I(k % w, k / w)).ToList();
            Check(!game.InventoryActive && open.Count > 0 && open.Contains(cell) && open.All(c => Math.Abs(c.X - cell.X) <= 8 && Math.Abs(c.Y - cell.Y) <= 8), $"The ball opens the map around {cell} ({open.Count}: {open.FirstOrDefault()}..{open.LastOrDefault()})");
        }
        Array.Clear(b.FogMap); var foe = b.SpawnForTest(0, cells[1] + new Vector2I(3, 1), 3); game._Process(1 / 70.0);
        Open(19); Take(19); Check(game.InventoryWindow!.State == 0xd, $"The disease waits for a target ({game.InventoryWindow.State})"); Pass(2, spot); Pass(0, spot); Check(!game.InventoryActive && b.Inventory.Contains((byte)19), "The right button leaves the tool and keeps the thing");
        Open(19); Take(19); Pass(0, Screen(foe.Cell)); Pass(1, Screen(foe.Cell)); Pass(0, Screen(foe.Cell)); Check(!game.InventoryActive && !b.Inventory.Contains((byte)19), $"The thing is used on the one under the pointer ({game.InventoryWindow.State}, {foe.Alive})");
        game.Camera.Zoom = usual; game.Camera.ForceUpdateScroll();
        pictures = async shot => { Open(16, 31, 19); await shot("remake-things"); Pass(0, Row(16)); await shot("remake-things-over"); Take(16); await shot("remake-things-aim"); Pass(2, spot); Pass(0, spot); };
    }

    /// <summary>The scroll of a manuscript in the running game (docs/campaign-items.md, C57): a click on the item in the inventory opens it (124FD, 11EFF), the pages are the bits of the merged code, the pointer
    /// at the edges scrolls it, the right button and Esc close it; the world goes on. With a graphical renderer also build/shot-manuscript-*.png.</summary>
    private async System.Threading.Tasks.Task ManuscriptSceneChecks()
    {
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
        for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        scene.SetProcess(false);
        bool shots = DisplayServer.GetName() != "headless";
        GetTree().Root.Size = new Vector2I(1280, 720); for (int i = 0; i < 2; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); scene._Process(0);
        if (shots) { DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build")); }
        var b = scene.Battle; b.AiEnabled = false;
        void Run(int passes) { for (int i = 0; i < passes; i++) { int n = scene.RunClock(1 / SkirmishMain.TimerHz); if (n > 0) b.Advance(n / b.Rules.TicksPerSecond); } }
        void Mouse(uint buttons, int x, int y, int passes) { scene.InventoryMouse = (buttons, x, y); Run(passes); }
        async System.Threading.Tasks.Task Shot(string name)
        {
            if (!shots) return;
            scene._Process(0); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            GetViewport().GetTexture().GetImage().SavePng($"res://build/shot-manuscript-{name}.png");
        }
        int[] Tops() => scene.ManuscriptTiles().Select(w => BinaryPrimitives.ReadInt32LittleEndian(w.AsSpan(8))).ToArray();
        int[] Frames() => scene.ManuscriptTiles().Select(w => (int)BinaryPrimitives.ReadUInt16LittleEndian(w.AsSpan(0x15))).ToArray();
        // «Рукопись» of the code: one row of the inventory; the click is the press and the release over it
        void Read(byte code)
        {
            Array.Clear(b.Inventory); b.Inventory[0] = code;
            scene.OpenInventory(); Mouse(0, 300, 240, 60);
            var row = scene.InventoryWindow!.Widgets().Single(w => (w[0] & 0x7f) == 5 && w[2] == code);
            int x = BinaryPrimitives.ReadInt32LittleEndian(row.AsSpan(4)) + 16 + 8, y = BinaryPrimitives.ReadInt32LittleEndian(row.AsSpan(8)) + 16 + 8;
            Mouse(0, x, y, 4); Mouse(1, x, y, 4); for (int i = 0; i < 4 && !scene.ManuscriptOpen; i++) Mouse(0, x, y, 1);
        }

        scene.FocusWorld(b.Hero.Position + new Vector2(13, 7)); ThingsByMouse(scene, 1, out _); scene.InventoryScreen = null; int used = b.Journal.Count(e => e.Op == "UseItem");

        // 11EFF with AH = 2: the pages 1 and 2 found one after another lie in one slot as the code 1Ah
        Array.Clear(b.Inventory); b.PickUp(b.Hero, 24); b.PickUp(b.Hero, 25);
        Check(b.Inventory.Count(c => c != 0) == 1 && b.Inventory.Contains((byte)26), $"Two pages of the manuscript lie in one slot ({string.Join(",", b.Inventory.Where(c => c != 0))})");

        for (byte code = 24; code <= 30; code++)
        {
            int mask = code - 23; Read(code);
            var expected = Enumerable.Range(0, 3).Where(bit => (mask >> bit & 1) != 0).SelectMany(bit => Enumerable.Range(388 + 4 * bit, 4)).ToArray();
            Check(scene.ManuscriptOpen && Frames().SequenceEqual(expected), $"The manuscript {code} shows its pages ({string.Join(",", Frames())})");
            Check(Tops().Where((_, k) => k % 4 == 0).First() == 0 && b.Inventory[0] == code && b.ItemRules.Entries[code][0x15] == mask, "It opens at its top and stays in the inventory");
            if (code is 24 or 30) await Shot($"{code}-top");
            Mouse(0, 300, 240, 2); Check(!scene.InventoryShown && !scene.InventoryActive && scene.ManuscriptOpen, "The inventory goes when the state is not 0Bh any more (12712)");
            Mouse(2, 300, 240, 3); Mouse(0, 300, 240, 3); Check(!scene.ManuscriptOpen && !scene.ManuscriptTiles().Any(), "The right button closes it");
        }

        // the scroll: 10 pixels every second pass at the edge, down to −480 · (parts − 1) − 10, back to the top
        Read(30); long updates = b.UpdatesRun; var camera = scene.Camera.Position;
        scene.ScrollMap(1); Check(scene.MessagesShown == false && scene.Hud.Click(new Vector2(200, 200), MouseButton.Left) && scene.Hud.Click(new Vector2(200, 200), MouseButton.Right), "The messages are hidden and the map does not get the clicks");
        void Arrow(bool pressed) { Input.ParseInputEvent(new InputEventKey { Keycode = Key.Left, PhysicalKeycode = Key.Left, Pressed = pressed }); Input.FlushBufferedEvents(); }
        scene.Camera.Position = camera + new Vector2(320, 0); scene.Camera.ForceUpdateScroll(); var held = scene.Camera.Position; Arrow(true);
        for (int i = 0; i < 5; i++) scene.ScrollMap(1); Check(scene.Camera.Position == held, "The arrow keys do not move the map behind it (3FA1 with [19C2] = 0)");
        Mouse(0, 300, 409, 40); Check(Tops()[0] == 0, "At 409 it stands still");
        Mouse(0, 300, 410, 40); int part = Tops()[0]; Check(part < 0 && part % 10 == 0, $"At 410 it goes down ({part})");
        await Shot("30-middle");
        Mouse(0, 300, 470, 600); Check(Tops()[0] == -970 && Tops()[4] == 383 - 970 && Tops()[8] == 383 + 421 - 970, $"It ends 10 below −480 · 2 ({string.Join(",", Tops())})");
        await Shot("30-end");
        Mouse(0, 300, 71, 40); Check(Tops()[0] == -970, "At 71 it stands still"); Mouse(0, 300, 70, 600); Check(Tops()[0] == 0, "At 70 it goes back to the top");
        Check(b.UpdatesRun > updates && scene.Camera.Position == held, "The world goes on behind it and the view stands");
        scene._UnhandledInput(new InputEventKey { PhysicalKeycode = Key.Escape, Pressed = true }); Run(1);
        scene._UnhandledInput(new InputEventKey { PhysicalKeycode = Key.Escape, Pressed = false }); Run(1);
        Check(!scene.ManuscriptOpen && scene.MessagesShown && scene.Selection.Count > 0, "Esc closes it, brings the messages back and keeps the selection");
        held = scene.Camera.Position; for (int i = 0; i < 5; i++) scene.ScrollMap(1); Arrow(false); Check(scene.Camera.Position.X < held.X, $"After it the held arrow moves the map again ({held} -> {scene.Camera.Position})");
        Read(24); Check(scene.ManuscriptOpen, "It opens again"); Mouse(2, 300, 240, 3); Mouse(0, 300, 240, 2);

        // a manuscript is not an order of the world: the replay of the battle reads it without a window and gives the same battle
        Check(b.Journal.Count(e => e.Op == "UseItem") - used == 9, $"Every reading is one event of the journal ({b.Journal.Count(e => e.Op == "UseItem") - used})");
        GetTree().Quit();
    }
}
