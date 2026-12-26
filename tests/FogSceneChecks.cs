using System.Buffers.Binary;
using Godot;
using Northwind;

/// <summary>The fog of war in the running mission (docs/fog-of-war.md, B15): what the pointer finds, where one may build, the small map; with a renderer every pixel of the shader against 9F38 of OriginalFogGraphics.</summary>
public partial class TestRunner
{
    private async System.Threading.Tasks.Task FogSceneChecks()
    {
        bool shots = DisplayServer.GetName() != "headless"; if (shots) { GetTree().Root.Size = new Vector2I(1280, 960); DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build")); }
        // the lookup of the shader: every colour of the palette comes back to an index of the same colour, and its shades are those of FADE_COL but for the two pairs of equal colours
        var graphics = SkirmishMain.FogLayer.Graphics; var table = graphics.IndexOfColour(); int other = 0;
        for (int i = 0; i < 256; i++)
        {
            var c = graphics.Palette.AsSpan(i * 3, 3); int at = (c[0] >> 2) + (c[1] >> 2) * 64 + (c[2] >> 2) * 4096, found = table[at];
            Check(graphics.Palette.AsSpan(found * 3, 3).SequenceEqual(c), $"The colour {i} is found again ({found})");
            for (int w = 0; w < 9; w++) if (!graphics.Palette.AsSpan(graphics.ShadeIndices[w * 256 + found] * 3, 3).SequenceEqual(graphics.Palette.AsSpan(graphics.ShadeIndices[w * 256 + i] * 3, 3))) { other++; Check(i is 183 or 186, $"The shade {w} of {i}"); }
        }
        Check(other == 8, $"Only eight shades of two double colours differ ({other})");

        var before = (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current);
        string root = ProjectSettings.GlobalizePath("user://fog-scene"); System.IO.Directory.CreateDirectory(root);
        int slot = 9940; while (new[] { "game", "campaign", "auto" }.Any(k => System.IO.File.Exists(SkirmishMain.SlotFile(k, slot)))) slot++;
        (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.LoadPath) = (slot, "Олег", 0, false, true, null);
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); scene.ProcessMode = ProcessModeEnum.Disabled; scene.CampaignSavePath = System.IO.Path.Combine(root, "1.sav"); AddChild(scene);
        await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        try
        {
            var b = scene.Battle; byte player = (byte)b.Rules.PlayerSlot;
            void FogCells(string when)
            {
                var layer = scene.Fog; layer.Refresh(); int w = b.Map.Width + 2, h = b.Map.Height + 2, wrong = 0;
                for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) if (layer.Cells[y * w + x] != (x == 0 || y == 0 || x == w - 1 || y == h - 1 || (b.FogMap[(y - 1) * (w - 2) + x - 1] & (1 << player)) != 0 ? 255 : 0)) wrong++;
                Check(wrong == 0 && layer.Material is ShaderMaterial, $"{when}: the shader gets [18DA] with a dark border ({wrong})");
            }
            var far = b.Actors.First(a => a.Alive && a.Team != 0 && !a.Structure && (a.Position - b.Hero.Position).Length() > 1500 && b.At(a.Position) == a);
            Check(b.UpdatesRun == 0 && b.FogMap.Length == b.Map.Width * b.Map.Height && b.FogMap.Count(v => (v & (1 << player)) != 0) > 15000 && scene.Pick(far.Position) == null, "24E6: before the first step nothing is open"); FogCells("Before the first step"); Check(b.FogMap.All(v => (v & (1 << player)) != 0), "the loading opens no cell"); scene._Process(1 / 240.0);
            Check(b.UpdatesRun == 1 && b.FogMap.Count(v => (v & (1 << player)) != 0) is > 15000 and var closed && closed < b.FogMap.Length && scene.Pick(far.Position) == null, "2577: the first frame walks the objects, and 81D9 opens only the cells around the player's own"); FogCells("After the first step");
            scene.SmallMap(); int lit = Enumerable.Range(0, b.Map.Width * b.Map.Height).Count(i => scene.SmallMapImage!.GetPixel(i % b.Map.Width, i / b.Map.Width) is var c && c.R8 + c.G8 + c.B8 != 0), openCells = b.FogMap.Count(v => (v & (1 << player)) == 0); Check(lit <= openCells && lit > 0, $"and the small map shows only them ({lit} of {openCells})");
            for (int i = 0; i < 20; i++) scene._Process(0.05);
            void Key_(Key key) => scene._UnhandledInput(new InputEventKey { PhysicalKeycode = key, Pressed = true });
            bool Dark(Vector2I c) => (b.FogMap[c.Y * b.Map.Width + c.X] & (1 << player)) != 0;
            Check(scene.ShowFog, "The fog is on from the start");
            var hidden = b.Actors.Where(a => a.Alive && a.Team != 0 && Dark(a.Cell) && b.At(a.Position) == a).ToArray(); var foe = hidden.First(a => a.Structure == false && b.Attackable(a));
            Check(hidden.Length > 10 && hidden.All(a => scene.Pick(a.Position) == null), $"67BD: the pointer finds none of the {hidden.Length} objects in the dark");
            Check(scene.Pick(b.Hero.Position) != null && !Dark(b.Hero.Cell), "and finds the leader of the player");
            scene.SelectOne(b.Hero.Id); scene.IssueOrder(foe.Position); var ordered = b.Journal.Last(e => e.Op is "Attack" or "Move" or "SquadAttack" or "SquadMove").Op;
            Check(ordered == "Move", $"An order into the dark is a move, whatever stands there ({ordered})"); b.Stop([b.Hero.Id]);
            Key_(Key.F4); Check(!scene.ShowFog && scene.Pick(foe.Position) == foe, "F4 of the port opens the map"); scene.SelectOne(foe.Id); scene._Process(0); Check(scene.Selection.Contains(foe.Id), "without the fog the foe can be selected");
            {   // 6845: an object with DAT[40] 8000h (an item on the ground) is no object for the pointer, so the click is a walk to its cell (4D50); a jug is struck, whole or open, after the question about the war with its hermit (4E40)
                var stand = b.Hero.Cell + new Vector2I(3, 0); b.DropItems(player, (byte)stand.X, (byte)stand.Y); b.Inventory[0] = 0x0a; b.DropItems(player, (byte)stand.X, (byte)stand.Y); var item = b.GroundItems.Last();
                scene.SelectOne(b.Hero.Id); int mark = b.Journal.Count; Check(b.At(item.Position) == item && scene.Pick(item.Position) == null, "67C0 finds no item on the ground"); scene.IssueOrder(item.Position);
                Check(b.Journal.Skip(mark).Select(e => e.Op).SequenceEqual(["Move"]) && b.Journal[^1].Ints[0] == item.Cell.X && b.Journal[^1].Ints[1] == item.Cell.Y, $"The click on it is a walk to its cell ({string.Join(" ", b.Journal.Skip(mark).Select(e => e.Op))})");
                var (was, kept20) = (foe.Position, foe.Record[0x20]); Put32(foe.Record, 4, (uint)item.Position.X); Put32(foe.Record, 8, (uint)item.Position.Y - 6u); foe.Record[0x20] |= (byte)(1 << player);
                Check(scene.Pick(item.Position) == foe, "A unit standing on the item is found before it (67F5..6819: the upper planes first)"); foe.Record[0x20] = kept20; Put32(foe.Record, 4, (uint)was.X); Put32(foe.Record, 8, (uint)was.Y);
                var jug = b.SceneryObjects.First(a => Skirmish.IsContainer(a) && b.At(a.Position) == a && !b.InForestCell(a.Cell)); jug.Record[0x20] |= (byte)(1 << player); byte state = jug.Record[0x14];
                scene.IssueOrder(jug.Position); Check(!b.Diplomacy.AtWar(player, jug.Record[3]) && (b.Hero.Record[0x14] & 0x78) != 0x50 && Enumerable.Range(0, 8).Any(q => b.Diplomacy.Queue[player, q].Type == 0x93), "The first click on the jug of a peaceful hermit only warns (93h)");
                for (int k = 0; k < 40 && scene.Messages!.Widgets().Count(w => (w[0] & 0x3f) == 9) < 2; k++) scene._Process(0.1);
                var popup = scene.Messages!.Widgets().FirstOrDefault(w => (w[0] & 0x3f) == 9 && w[0x1c] == 0x93); Check(popup != null, "F629 shows it over the map");
                if (popup != null) { for (int k = 0; k < 20; k++) scene._Process(0.1); popup = scene.Messages!.Widgets().First(w => (w[0] & 0x3f) == 9 && w[0x1c] == 0x93); int px = BitConverter.ToInt32(popup, 4), py = BitConverter.ToInt32(popup, 8); Check(scene.Messages.Hit(px + 6, py + 6) && !scene.Messages.Hit(px + 6, py + 200), "a click on it is not a click on the map, one below it is"); }
                foreach (byte s in new byte[] { state, 2 })
                {
                    jug.Record[0x14] = s; mark = b.Journal.Count; scene.IssueOrder(jug.Position);
                    Check(b.Journal.Skip(mark).Select(e => e.Op).SequenceEqual(["Attack"]) && (b.Hero.Record[0x14] & 0xf8) == 0x50 && BinaryPrimitives.ReadUInt32LittleEndian(b.Hero.Record.AsSpan(0x1c)) == jug.Id, $"The click on a jug in the state {s} is 50h with the jug in +1C ({b.Hero.Record[0x14]:X})");
                }
                jug.Record[0x14] = state; b.Stop([b.Hero.Id]); scene.SelectOne(foe.Id);
            }
            Key_(Key.F4); scene._Process(0); Check(scene.ShowFog && scene.Selection.Count == 0, "5B04: an object in the dark loses the selection");
            scene.SelectOne(b.Hero.Id); scene._Process(0); Check(scene.Selection.Contains(b.Hero.Id), "the player's own keeps it");
            // the small map: A24E of the same planes
            void SmallMap(string when)
            {
                scene.SmallMap(); var image = scene.SmallMapImage!; int w = b.Map.Width, h = b.Map.Height, plane = w * h; var cells = b.Occupancy.Cells.ToArray();
                var actors = b.Actors.Where(a => a.Alive).ToArray(); var owners = new byte[actors.Length + 1]; for (int i = 0; i < actors.Length; i++) owners[i + 1] = actors[i].Record[3];
                var number = new Dictionary<uint, int>(); for (int i = 0; i < actors.Length; i++) number[actors[i].Id] = i + 1;
                int[] Plane(int p) { var r = new int[plane]; for (int i = 0; i < plane; i++) r[i] = number.GetValueOrDefault(b.Occupancy.Cells[p * plane + i]); return r; }
                byte[] colors = [0x26, 0x87, 0x95, 0xc0, 0x04, 0x53, 0x42, 0x60, 0xe8, 1, 0, 0, 0x20, 0, 0, 0]; var frame = new byte[640 * 480]; var land = new byte[] { 255 };
                OriginalFogReaders.DrawMinimap(frame, 0, 0, w, h, w, 0, player, (byte)(b.ParticipantCount - 1), b.FogMap, new ushort[plane], land, Plane(1), Plane(2), owners, colors);
                int dark = 0, objects = 0, wrong = 0, ground = 0;
                for (int i = 0; i < plane; i++)
                {
                    var got = image.GetPixel(i % w, i / w); byte want = frame[i / w * 640 + i % w]; if (want == 0) dark++; else if (want == 255) { ground++; var tile = scene.TileColour(i); if ((got.R8, got.G8, got.B8) != (tile[0], tile[1], tile[2])) wrong++; continue; } else objects++;
                    if (got.R8 != graphics.Palette[want * 3] || got.G8 != graphics.Palette[want * 3 + 1] || got.B8 != graphics.Palette[want * 3 + 2]) wrong++;
                }
                Check(wrong == 0 && dark > 1000 && objects > 3 && ground > 20, $"{when}: the small map is that of A24E (dark {dark}, objects {objects}, ground {ground}, wrong {wrong})");
            }
            SmallMap("At the start"); FogCells("At the start"); foreach (var a in b.Actors.Where(a => a.Alive && a.Team != 0 && !Dark(a.Cell) && b.At(a.Position) == a))
            {   // 6859, 685E: somebody else's object among the trees
                bool found = scene.Pick(a.Position) != null, wood = b.InForestCell(new Vector2I((int)a.Position.X >> 5, (int)a.Position.Y >> 5)); Check(found == (!wood && !Skirmish.IsGroundItem(a) && (a.VisibleTo & (1 << player)) != 0), $"{a.Source.TemplateName} at {a.Cell}: {(wood ? "among the trees" : "in the open")}, found {found}");
            } for (int i = 0; i < 60; i++) scene._Process(0.1); SmallMap("Later");
            {   // a cell with objects of two owners: the plane 2 first (A273), then the plane 1 (A27E)
                int spotAt = b.Hero.Cell.Y * b.Map.Width + b.Hero.Cell.X, high = 2 * b.Map.Width * b.Map.Height + spotAt; uint kept = b.Occupancy.Cells[high]; b.Occupancy.SetCell(high, foe.Id);
                Check(b.Occupancy.Cells[high - b.Map.Width * b.Map.Height] == b.Hero.Id && foe.Record[3] != player, "Two objects over one cell"); Key_(Key.F4); Key_(Key.F4); SmallMap("Two planes"); b.Occupancy.SetCell(high, kept);
            }
            // AFA6: the castle does not build where the player has not been
            scene.Selection.Clear(); if (b.PlayerCastle.Alive) scene.Selection.Add(b.PlayerCastle.Id);
            Key_(Key.Escape); for (int k = 0; k < 3; k++) scene._Process(0.1); Check(!scene.InventoryActive, "the inventory of the hero is closed");   // it takes every click on the map (486D)
            int gold = (int)b.Gold, count = b.Actors.Count; scene.BeginFarmPlacement();
            if (scene.PlacingFarm)
            {
                var spot = Enumerable.Range(0, b.Map.Width * b.Map.Height).Select(i => new Vector2I(i % b.Map.Width, i / b.Map.Width)).Where(c => c.X >= 16 && c.Y >= 16 && c.X < b.Map.Width - 16 && c.Y < b.Map.Height - 16 && b.ProbeFarm(c).Status == ConstructionPlacementStatus.Clear).ToArray();
                GD.Print($"farm places {spot.Length}, dark {spot.Count(Dark)}");
                for (int i = 0; i < b.FogMap.Length; i++) b.FogMap[i] |= (byte)(1 << player);
                Click(spot[0]); Check(b.Actors.Count == count && scene.PlacingFarm, "AFA6: no farm in the dark"); OriginalFogReaders.ApplyMask(b.FogMap, player); Click(spot[0]); Check(b.Actors.Count == count + 1, "and it stands there when the cell is open");
            }
            void Click(Vector2I c)
            {
                scene.FocusWorld((Vector2)(c - new Vector2I(0, 2)) * 32 + Vector2.One * 16);   // between the windows of the messages in the middle and the build list below, which take the clicks
                scene.Camera.ForceUpdateScroll();
                scene._UnhandledInput(new InputEventMouseButton { ButtonIndex = MouseButton.Left, Pressed = true, Position = scene.GetViewport().GetCanvasTransform() * ((Vector2)c * 32 + Vector2.One * 16) });
            }
            if (shots) await FogPixels(scene, graphics, table);
        }
        finally
        {
            RemoveChild(scene); scene.QueueFree(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            foreach (var kind in new[] { "game", "campaign", "auto" }) if (System.IO.File.Exists(SkirmishMain.SlotFile(kind, slot))) System.IO.File.Delete(SkirmishMain.SlotFile(kind, slot));
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current) = before; System.IO.Directory.Delete(root, true);
        }
        GetTree().Quit();
    }

    /// <summary>The picture without the fog, shaded by the processor as 9F38 does it, against the picture with the fog.</summary>
    private async System.Threading.Tasks.Task FogPixels(SkirmishMain scene, OriginalFogGraphics graphics, byte[] table)
    {
        var b = scene.Battle; byte player = (byte)b.Rules.PlayerSlot; int width = b.Map.Width, height = b.Map.Height; scene.Hud.Visible = false; scene.Selection.Clear();
        async System.Threading.Tasks.Task<Image> Shot(bool fog)
        {
            do scene._UnhandledInput(new InputEventKey { PhysicalKeycode = Key.F4, Pressed = true }); while (scene.ShowFog != fog);   // every press draws the world anew at the place of the camera
            for (int i = 0; i < 2; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            return GetViewport().GetTexture().GetImage();
        }
        var random = new Random(938); var hero = b.Hero.Position;
        scene.Hud.Visible = true; scene.FocusHero(); scene.Camera.ForceUpdateScroll(); (await Shot(true)).SavePng("res://build/shot-fog-hud.png"); scene.Hud.Visible = false;
        foreach (var (name, place, noise) in new[] { ("hero", hero, 0), ("noise", hero, 1), ("corner", Vector2.Zero, 1), ("far", new Vector2(width, height) * 32, 1), ("wide", hero, 1), ("wheel", hero, 1) })
        {
            if (name == "wide") { GetTree().Root.Size = new Vector2I(1600, 900); for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); scene._Process(0); }
            if (name == "wheel") scene._UnhandledInput(new InputEventMouseButton { ButtonIndex = MouseButton.WheelUp, Pressed = true, Position = new Vector2(300, 300) });
            if (noise == 0) { Array.Fill(b.FogMap, (byte)255); foreach (var a in b.Actors.Where(a => a.Alive && a.Record[3] == player)) OriginalVisibilityRules.Reveal(b.FogMap, (byte)width, (byte)height, player, (uint)a.Position.X, (uint)a.Position.Y, a.Parameters[0x47], 0); }
            else for (int i = 0; i < b.FogMap.Length; i++) b.FogMap[i] = (byte)(random.Next(3) != 0 ? 255 : 0);
            scene.FocusWorld(place); scene.Camera.ForceUpdateScroll();
            var clear = await Shot(false); var dark = await Shot(true); if (name != "noise") dark.SavePng($"res://build/shot-fog-{name}.png");
            var back = scene.GetViewport().GetCanvasTransform().AffineInverse(); var stretch = scene.GetViewport().GetVisibleRect().Size / clear.GetSize(); int wrong = 0, shaded = 0, black = 0, open = 0; var neighbours = new byte[8]; string first = "";
            byte Fog(int x, int y) => x < 0 || y < 0 || x >= width || y >= height ? (byte)255 : b.FogMap[y * width + x];
            // a scale that is not whole (wide, wheel) rounds the edges of the pixels of the world either way: up to 0.5 % may differ
            for (int y = 0; y < clear.GetHeight(); y++)
            for (int x = 0; x < clear.GetWidth(); x++)
            {
                var world = back * (new Vector2(x + .5f, y + .5f) * stretch); int wx = (int)MathF.Floor(world.X), wy = (int)MathF.Floor(world.Y), cx = wx >> 5, cy = wy >> 5; if (cx < 0 || cy < 0 || cx >= width || cy >= height) continue;
                for (int k = 0, dy = -1; dy <= 1; dy++) for (int dx = -1; dx <= 1; dx++) if (dx != 0 || dy != 0) neighbours[k++] = Fog(cx + dx, cy + dy);
                byte corners = OriginalFogGraphics.FogCorners(Fog(cx, cy), neighbours, player); var from = clear.GetPixel(x, y); var got = dark.GetPixel(x, y); (int, int, int) want;
                if (corners == 0) { want = (from.R8, from.G8, from.B8); open++; }
                else if (corners == 15) { want = (graphics.Palette[0], graphics.Palette[1], graphics.Palette[2]); black++; }
                else
                {
                    int tile = 2 * corners - 2 + ((cx + cy) & 1), weight = graphics.Weights[(tile / 8 * 32 + (wy & 31)) * 256 + tile % 8 * 32 + (wx & 31)];
                    int shade = graphics.ShadeIndices[weight * 256 + table[(from.R8 >> 2) + (from.G8 >> 2) * 64 + (from.B8 >> 2) * 4096]]; want = (graphics.Palette[shade * 3], graphics.Palette[shade * 3 + 1], graphics.Palette[shade * 3 + 2]); shaded++;
                }
                if (want != (got.R8, got.G8, got.B8) && wrong++ == 0) first = $"at {x},{y} (world {wx},{wy}, corners {corners}): {got.R8},{got.G8},{got.B8} instead of {want}";
            }
            GD.Print($"fog {name}: {scene.Camera.Zoom.X / stretch.X} pixels each, {clear.GetWidth()}x{clear.GetHeight()}"); Check(wrong <= (name is "wide" or "wheel" ? clear.GetWidth() * clear.GetHeight() / 200 : 0) && open > 1000 && shaded > 1000 && black > 1000, $"{name}: every pixel is that of 9F38 (open {open}, shaded {shaded}, black {black}, wrong {wrong}{(first == "" ? "" : ", " + first)})");
        }
    }
}
