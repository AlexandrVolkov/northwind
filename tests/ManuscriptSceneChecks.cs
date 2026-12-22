using Godot;
using Northwind;
using System.Buffers.Binary;

public partial class TestRunner
{
    /// <summary>The scroll of a manuscript in the running game (docs/campaign-items.md, C57): a click on the item in the inventory opens it (124FD, 11EFF), the pages are the bits of the merged code, the pointer
    /// at the edges scrolls it, the right button and Esc close it; the world goes on. With a graphical renderer also build/shot-manuscript-*.png.</summary>
    private async System.Threading.Tasks.Task ManuscriptSceneChecks()
    {
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
        for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        scene.SetProcess(false);
        bool shots = DisplayServer.GetName() != "headless";
        if (shots) { GetTree().Root.Size = new Vector2I(1280, 720); DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build")); }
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
        Check(b.Journal.Count(e => e.Op == "UseItem") == 9, $"Every reading is one event of the journal ({b.Journal.Count(e => e.Op == "UseItem")})");
        GetTree().Quit();
    }
}
