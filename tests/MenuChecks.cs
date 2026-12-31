using Godot;
using Northwind;

public partial class TestRunner
{
    private async Task MenuChecks()
    {
        GetTree().Root.Size = new Vector2I(1280, 960);
        GameSession.HistoryShown = false; GameSession.Ending = 0;
        var menus = GD.Load<PackedScene>("res://scenes/menus.tscn").Instantiate<OriginalMenus>(); menus.MissionScene = ""; AddChild(menus);
        for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        Check(menus.Current == OriginalMenus.Screen.History, "The game starts with the scrolling history");
        Check(menus.Music.Playing == 0, "The history plays MENU.FX 0 looped (18780 -> 1CBF7)");
        Check(menus.HeroNames.SequenceEqual(["Олег", "Игорь", "Эйрик"]), "Hero names come from the EXE");
        int before = menus.HistoryOffset(); menus.AdvanceTicks(70);
        Check(menus.HistoryOffset() - before == 10, "History moves one pixel per 7 timer ticks (1B1B7)");
        menus.AdvanceTicks((500 - 278) * 7 - 70);   // first line at y = 278, the moment of docs/reference/original-history.png
        if (DisplayServer.GetName() != "headless") { await Shot(menus, "menus-history"); Compare("menus-history", "original-history", 12); }
        menus.AdvanceTicks(1360 * 7 + 30 * 7 + 7);
        Check(menus.Current == OriginalMenus.Screen.Main, "The history ends after its last line leaves the screen");
        Check(menus.Music.Playing == 5, "The main menu plays MENU.FX 5 looped (1879C -> 1CBF7)");
        if (DisplayServer.GetName() != "headless") { await Shot(menus, "menus-main"); Compare("menus-main", "original-main-menu", 12); }
        await CreditsMenuChecks(menus);
        var (resolution, fullscreen, classic) = (DisplaySettings.Resolution, DisplaySettings.Fullscreen, DisplaySettings.ClassicLayout);
        menus.Click(OriginalMenus.ScreenButton.GetCenter());
        Check(DisplaySettings.WindowOpen, "«Экран» on the main menu opens the screen settings");
        var window = DisplaySettings.Window!;
        if (DisplayServer.GetName() != "headless") { await Shot(menus, "menus-screen-settings"); }
        var item = window.Items().First(i => i.Text == "1920 на 1080");
        window.Click(item.Hit.GetCenter());
        Check(DisplaySettings.Resolution == new Vector2I(1920, 1080) && !DisplaySettings.Fullscreen, "Choosing 1920 на 1080 sets the window size");
        window.Click(window.Items().First(i => i.Text.StartsWith("Рамка")).Hit.GetCenter());
        Check(DisplaySettings.ClassicLayout != classic, "The frame item toggles the classic 4:3 layout");
        window.Click(window.Items().First(i => i.Text.StartsWith("Рамка")).Hit.GetCenter());
        window.Click(window.Items().First(i => i.Text == "Назад").Hit.GetCenter());
        Check(!DisplaySettings.WindowOpen, "«Назад» closes the settings");
        // The AI of the game: the original's by default (the user's decision of 23.12); the item of the window chooses the improved one, and the choice is kept in the file.
        bool original = DisplaySettings.OriginalAi; string kept = DisplaySettings.File; byte[]? file = Godot.FileAccess.FileExists(kept) ? Godot.FileAccess.GetFileAsBytes(kept) : null;
        void Stored(string json) { using (var f = Godot.FileAccess.Open(kept, Godot.FileAccess.ModeFlags.Write)) f.StoreString(json); DisplaySettings.Load(); }
        Stored("{\"Width\":1280,\"Height\":720,\"OriginalAi\":false}");
        Check(DisplaySettings.OriginalAi, "A settings file written before 23.12 (the old default «OriginalAi»: false) starts the original AI");
        window.Click(window.Items().First(i => i.Text == "ИИ: оригинальный").Hit.GetCenter()); bool chosen = !DisplaySettings.OriginalAi; DisplaySettings.Load();
        Check(chosen && !DisplaySettings.OriginalAi, "The AI item chooses the improved AI and the file keeps the choice");
        window.Click(window.Items().First(i => i.Text == "ИИ: улучшенный").Hit.GetCenter()); DisplaySettings.Load();
        Check(DisplaySettings.OriginalAi, "The AI item goes back to the original AI");
        if (file != null) { using (var f = Godot.FileAccess.Open(kept, Godot.FileAccess.ModeFlags.Write)) f.StoreBuffer(file); DisplaySettings.Load(); }
        DisplaySettings.Set(resolution: resolution, fullscreen: fullscreen, classic: classic, originalAi: original);
        menus.Click(OriginalMenus.SignGame.GetCenter());
        Check(menus.Current == OriginalMenus.Screen.Main && menus.OwlFlying, "«Игра» first sends the raven flying (19279: the phase 1)");
        menus.Click(OriginalMenus.SignAuthors.GetCenter());
        Check(menus.Current == OriginalMenus.Screen.Main && menus.OwlFlying, "The signs take no click while it flies (flags 9: phases 0 and 3)");
        { var seen = new SortedSet<int>(); int ticks = 0; int last = -1; bool steady = true;
          while (menus.Current == OriginalMenus.Screen.Main && ticks < 400) { int was = menus.OwlFrame; menus.AdvanceTicks(1); ticks++; if (menus.Current != OriginalMenus.Screen.Main) break; if (menus.OwlFrame != was) { steady &= menus.OwlFrame == was + 1; seen.Add(menus.OwlFrame); last = ticks; } if (ticks == 75 && DisplayServer.GetName() != "headless") { menus.ProcessMode = ProcessModeEnum.Disabled; menus.QueueRedraw(); await Shot(menus, "menus-raven-flight"); menus.ProcessMode = ProcessModeEnum.Inherit; } }
          Check(seen.Count == OriginalMenus.OwlFrames - 1 && seen.Min == 1 && seen.Max == OriginalMenus.OwlFrames - 1 && steady && ticks is >= 150 and <= 153,
              $"The raven flies MENU.SPR 122..172 one frame every 3 ticks, then the chest opens ({seen.Count} frames, {ticks} ticks)"); }
        Check(menus.Current == OriginalMenus.Screen.Slots && !menus.OwlFlying && menus.OwlFrame == 0, "«Игра» opens the save chest after the flight, the raven back on its post");
        Check(menus.Music.Playing == 5, "The chest of saves starts no track: the menu music goes on (1CBF7 not called, [9FC9] kept)");
        { var m = new OriginalMenuMusic(); Check(m.Request(5) && !m.Request(5) && m.Request(0), "1CBF7 restarts only on a new number"); }
        if (DisplayServer.GetName() != "headless") { await Shot(menus, "menus-slots"); Compare("menus-slots", "original-save-slots", 12);
            var titles = (Dictionary<int, string>)typeof(OriginalMenus).GetField("_slotTitles", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance)!.GetValue(menus)!; var had = titles.ToArray();
            titles[0] = "Олег к.1 0:07"; titles[1] = "Игорь к.10 120:00 авто"; titles[2] = "Владимир Мономах к.10 120:00 авто"; await Shot(menus, "menus-slots-saves"); titles.Clear(); foreach (var (k, t) in had) titles[k] = t; }
        {
            var small = OriginalFont.Load(InterfaceData.Load(), "FONT_01.FNT");
            foreach (string title in new[] { "Олег к.1 0:00", "Игорь к.10 120:00 авто", "Владимир Мономах к.10 120:00 авто", "без карты" })
            {
                var (above, below) = OriginalMenus.SlotLines(title, small.Width);
                Check(small.Width(above) <= 160 && small.Width(below) <= 160, $"The two lines of a save fit in the slot: {above} | {below}");
            }
            Check(OriginalMenus.SlotLines("Игорь к.10 120:00 авто", small.Width) == ("Загрузить: Игорь", "к.10 120:00 авто"), "The name stands in the upper line, the map and the time in the lower one");
        }
        menus.Click(OriginalMenus.SlotRow(0).GetCenter());
        foreach (char c in "Алекс") menus.Key(Key.None, c);
        menus.Key(Key.Enter, '\0');
        Check(menus.Current == OriginalMenus.Screen.Slots && menus.Message.StartsWith("Такого персонажа"), "An unknown name is refused like in the original");
        Check(OriginalMenus.AcceptsLetter(new string('a', 17), 138) && !OriginalMenus.AcceptsLetter(new string('a', 18), 100) && !OriginalMenus.AcceptsLetter("abc", 139), "A letter of the name is taken up to 18 letters and 138 pixels of width (1BDE1)");
        { var epi = CampaignEpisode.Load().Raw;
          Check(OriginalMenus.HeroRecord("олЕГ", epi) == 0 && OriginalMenus.HeroRecord("ИГОРЬ", epi) == 1 && OriginalMenus.HeroRecord("эйрик", epi) == 2 && OriginalMenus.RecordName(epi, 2) == "Эйрик",
              "The name is found in the GAME.EPI page letter by letter in either case (195C4, 19799, DS:ACBC)");
          Check(OriginalMenus.HeroRecord("Олег ", epi) < 0 && OriginalMenus.HeroRecord("Оле", epi) < 0 && OriginalMenus.HeroRecord("Олега", epi) < 0, "A space, a shorter or a longer name is another name (nothing is trimmed)"); }
        for (int i = 0; i < 5; i++) menus.Key(Key.Backspace, '\0');
        foreach (char c in "олег") menus.Key(Key.None, c);
        menus.Key(Key.Enter, '\0');
        Check(menus.Current == OriginalMenus.Screen.Campaign && GameSession.HeroName == "Олег", "A hero name opens the campaign map");
        if (DisplayServer.GetName() != "headless") { await Shot(menus, "menus-campaign"); Compare("menus-campaign", "original-campaign-map", 12); }
        menus.Click(OriginalMenus.CampaignStart.GetCenter());
        Check(menus.Current == OriginalMenus.Screen.Loading, "«Старт» shows the loading screen");
        menus.Key(Key.Escape, '\0');
        RemoveChild(menus); menus.Free();
        Check(GameSession.HistoryShown && GameSession.HeroRecord == 0, "The history is marked shown ([A06E]) and the hero record kept ([90CB] = 0, Олег)");
        // A mission lost ([1EC6] = 2): the next menu skips the history and shows the stone of the hero (19C6E) with MENU.FX 3 until a key.
        GameSession.Ending = 2; GameSession.HeroRecord = 2;
        menus = GD.Load<PackedScene>("res://scenes/menus.tscn").Instantiate<OriginalMenus>(); menus.MissionScene = ""; AddChild(menus);
        for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        Check(menus.Current == OriginalMenus.Screen.Defeat && menus.Music.Playing == 3 && OriginalMenus.DefeatScreen(2) == "stone_c" && OriginalMenus.DefeatScreen(0) == "stone_a",
            "After the defeat the menu shows SCREENS 10 + [90CB] with MENU.FX 3 looped, without the history (19D06 [A06E], 19C6E)");
        if (DisplayServer.GetName() != "headless") await Shot(menus, "menus-defeat");
        menus.Key(Key.Space, ' ');
        Check(menus.Current == OriginalMenus.Screen.Main && menus.Music.Playing == 5 && GameSession.Ending == 0, "A key ends the defeat screen: [1EC6] = 0 and the main menu with MENU.FX 5 (19CD5, 1879C)");
        RemoveChild(menus); menus.Free();
        menus = GD.Load<PackedScene>("res://scenes/menus.tscn").Instantiate<OriginalMenus>(); menus.MissionScene = ""; AddChild(menus);
        for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        Check(menus.Current == OriginalMenus.Screen.Main, "A later menu without an ending opens on the main menu");
        RemoveChild(menus); menus.Free();
        // Victory ([1EC6] = 3): 1CE9A shows SCREENS 13 only when the save has the slot record 99h.
        string save = ProjectSettings.GlobalizePath("user://test_victory.sav"); if (System.IO.File.Exists(save)) System.IO.File.Delete(save);
        OriginalMenus.VictorySavePath = save; GameSession.Ending = 3;
        menus = GD.Load<PackedScene>("res://scenes/menus.tscn").Instantiate<OriginalMenus>(); menus.MissionScene = ""; AddChild(menus);
        for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        Check(menus.Current == OriginalMenus.Screen.Main && GameSession.Ending == 0, "Without the slot record 99h the victory screen is skipped (1CED7 jb)");
        RemoveChild(menus); menus.Free();
        { var dos = new FileSaveDos(save); new CampaignState().Write(dos); dos.Close(); }
        var totals = new byte[0x22]; BitConverter.GetBytes(1234).CopyTo(totals, 0); totals[0x14] = 3;
        GameSession.Ending = 3; GameSession.VictoryTotals = totals;
        menus = GD.Load<PackedScene>("res://scenes/menus.tscn").Instantiate<OriginalMenus>(); menus.MissionScene = ""; AddChild(menus);
        for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        Check(menus.VictoryFadeLevel > 40 && menus.Music.Playing != 4 && menus.VictoryOffset() == 0, $"19518: the victory screen fades in first, without music or scroll (level {menus.VictoryFadeLevel})");
        menus.AdvanceTicks(menus.FadeInTicks * 0.5);
        int half = menus.VictoryFadeLevel;
        if (DisplayServer.GetName() != "headless") await Shot(menus, "menus-victory-fadein");
        menus.AdvanceTicks(menus.FadeInTicks);
        Check(half is > 20 and < 40 && menus.VictoryFadeLevel == -1, $"The fade-in lowers [B8BA] once per retrace, 64 steps in all (half way {half})");
        Check(menus.Current == OriginalMenus.Screen.Victory && menus.Music.Playing == 4 && menus.VictoryLines.Count == 22 && menus.VictoryLines[10].Text == "Золота  1234"
            && menus.VictoryLines[21].Text == "Уничтожено наций 3" && menus.VictoryLines[8].Text == "Ваши успехи и неудачи.",
            "The victory screen: MENU.FX 4 and the 22 lines of DDDC with the texts of 1CCCD from the totals");
        int start = menus.VictoryOffset(); menus.AdvanceTicks(50);
        Check(start < 20 && menus.VictoryOffset() - start == 10 && menus.VictoryScrolling, "The lines move up one pixel every 5 ticks (1D094)");
        menus.AdvanceTicks(5 * 380);
        if (DisplayServer.GetName() != "headless") await Shot(menus, "menus-victory");
        menus.AdvanceTicks(5 * 2000);
        Check(!menus.VictoryScrolling && menus.VictoryOffset() == 799 && menus.Current == OriginalMenus.Screen.Victory, "The scroll stops when the line 8 reaches y = 100 ([DF00], 1CFA1) and the screen waits");
        menus.Click(new Vector2(320, 240));
        Check(menus.Current == OriginalMenus.Screen.Victory, "A click does not end the victory screen (1CFB6 waits for [1C35] only)");
        menus.Key(Key.Space, ' ');
        Check(menus.Current == OriginalMenus.Screen.Main && menus.Music.Playing == 5 && GameSession.Ending == 0, "A key ends the victory screen: the main menu with MENU.FX 5");
        RemoveChild(menus); menus.Free(); System.IO.File.Delete(save); OriginalMenus.VictorySavePath = SkirmishMain.CampaignPath;
        GameSession.HistoryShown = false;
        await ToSignal(GetTree().CreateTimer(0.25), SceneTreeTimer.SignalName.Timeout);   // the audio server drops the stopped playbacks on its next mix
        GetTree().Root.Size = new Vector2I(1280, 800);
    }

    private async Task Shot(OriginalMenus menus, string name)
    {
        menus.QueueRedraw();
        for (int i = 0; i < 2; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build"));
        var image = GetViewport().GetTexture().GetImage();
        float scale = Math.Min(image.GetWidth() / 640f, image.GetHeight() / 480f);
        var origin = new Vector2I((int)((image.GetWidth() - 640 * scale) / 2), (int)((image.GetHeight() - 480 * scale) / 2));
        var frame = image.GetRegion(new Rect2I(origin, new Vector2I((int)(640 * scale), (int)(480 * scale))));
        frame.Resize(640, 480, Image.Interpolation.Nearest); frame.SavePng($"res://build/{name}.png");
    }

    /// <summary>Mean colour difference against a DOSBox screenshot of the original, ignoring the cursor corner and animated areas' noise.</summary>
    private void Compare(string port, string original, double limit)
    {
        var a = Image.LoadFromFile(ProjectSettings.GlobalizePath($"res://build/{port}.png"));
        var b = Image.LoadFromFile(ProjectSettings.GlobalizePath($"res://docs/reference/{original}.png"));
        double sum = 0; int n = 0;
        for (int y = 0; y < 480; y += 2)
        for (int x = 0; x < 640; x += 2)
        {
            var p = a.GetPixel(x, y); var q = b.GetPixel(x, y);
            sum += Math.Abs(p.R - q.R) + Math.Abs(p.G - q.G) + Math.Abs(p.B - q.B); n++;
        }
        double mean = sum / n * 255;
        Check(mean < limit, $"{port} matches the original screenshot (mean difference {mean:0.0} of 765)");
    }
}
