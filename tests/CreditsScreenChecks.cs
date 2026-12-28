using System.Text.Json;
using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>The screen «От авторов» pass by pass against the loop 1C4F9..1C534 of the original in Unicorn (tools/verify_credits_play.py).</summary>
    private void CreditsScreenChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/credits-play.json"); int passes = 0, wrong = 0, exits = 0, demos = 0; string first = "";
        foreach (var run in fixture.RootElement.GetProperty("cases").EnumerateArray())
        {
            var screen = new OriginalCreditsScreen(run.GetProperty("film_frames").GetInt32()); byte timer = 0; int opened = 0, closed = 0;
            foreach (var (input, row) in run.GetProperty("input").EnumerateArray().Zip(run.GetProperty("rows").EnumerateArray()))
            {
                var i = input.EnumerateArray().Select(v => v.GetInt32()).ToArray(); var want = row.EnumerateArray().Select(v => v.GetInt64()).ToArray();
                screen.Pass(timer, i[1], i[2], (ushort)i[3], i[4] < 0 ? null : (ushort)i[4]); timer = (byte)i[0]; passes++;
                long held = screen.Widgets.Select((w, k) => w.Held ? 1L << k : 0).Sum();
                long[] got = [.. screen.Widgets.Select(w => (long)w.Sprite), held, screen.Mode, screen.Left ? 1 : 0, screen.Page, screen.Key, screen.Released, screen.Clicks, screen.FilmsOpened - opened, screen.FilmsClosed - closed, want[15], screen.Content];
                opened = screen.FilmsOpened; closed = screen.FilmsClosed;
                if (!got.SequenceEqual(want)) { wrong++; if (first == "") first = $"run {run.GetProperty("seed")}, pass {passes}: {string.Join(' ', got)} for {string.Join(' ', want)}"; }
            }
            if (screen.Left) exits++; if (screen.Demo) demos++;
        }
        Check(passes > 3000 && wrong == 0, $"1C4F9..1C534: every pass of the screen is that of the original ({wrong} of {passes} differ; {first})");
        Check(exits > 40 && demos > 0, $"The runs leave the screen by the key, the button and the demonstration ({exits}, {demos})");
        GD.Print($"Credits screen: {passes} passes, {exits} exits, {demos} demonstrations");
    }

    /// <summary>«От авторов» from the main menu and back: the fades, the film, the rules, the ways out.</summary>
    private async Task CreditsMenuChecks(OriginalMenus menus)
    {
        void Mouse(MouseButton button, bool pressed, Vector2 at) => menus._UnhandledInput(new InputEventMouseButton { ButtonIndex = button, Pressed = pressed, Position = menus.Origin + at * menus.Scale });
        void Press(Key key) { menus._UnhandledInput(new InputEventKey { Keycode = key, PhysicalKeycode = key, Pressed = true }); menus._UnhandledInput(new InputEventKey { Keycode = key, PhysicalKeycode = key, Pressed = false }); }
        void Run(int passes) { for (int i = 0; i < passes; i++) menus.AdvanceTicks(1); }
        void Click(int widget) { var w = menus.Credits!.Widgets[widget]; var at = new Vector2(w.X + w.W / 2, w.Y + w.H / 2); Mouse(MouseButton.Left, true, at); Mouse(MouseButton.Left, false, at); Run(16); }
        async Task Open() { menus.Click(OriginalMenus.SignAuthors.GetCenter()); Check(menus.Current == OriginalMenus.Screen.Main, "193EB: the menu darkens first (194B2)"); menus.AdvanceTicks(menus.FadeInTicks + 1); Check(menus.Current == OriginalMenus.Screen.Credits && menus.Credits is { Mode: 0 }, "then «От авторов» is there"); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        void Out(string how) { Check(menus.Credits!.Left && menus.Current == OriginalMenus.Screen.Credits, $"{how} leaves the screen, which darkens"); menus.AdvanceTicks(menus.FadeInTicks + 1); Check(menus.Current == OriginalMenus.Screen.Main && menus.Credits == null && menus.Music.Playing == 5, "back in the main menu, its music goes on"); }

        bool drawn = DisplayServer.GetName() != "headless"; await Open(); Run(2);
        if (drawn) { await Shot(menus, "menus-credits"); Compare("menus-credits", "original-credits-empty", 4); }
        Click(2); Check(menus.Credits is { Mode: 3, Page: 0, Content: OriginalCreditsScreen.FirstPage }, "1CA3A: the button of the rules opens the first page");
        if (drawn) { await Shot(menus, "menus-credits-rules"); Compare("menus-credits-rules", "original-credits-rules-00", 4); }
        for (int k = 0; k < 9; k++) Click(5); Check(menus.Credits!.Page == 9 && menus.Credits.Widgets[5].Sprite == 292, "1C6F7: nine turns lead to the last page, where the arrow is dead");
        Click(4); Check(menus.Credits!.Page == 8, "1C802: a page back"); Press(Key.Down); Run(12); Check(menus.Credits.Page == 9, "the key Down turns it too");
        Press(Key.Escape); Run(3); Check(menus.Credits is { Mode: 0, Content: 0, Left: false }, "1C56F: Escape closes the rules first");
        Press(Key.F); Run(20); Check(menus.Credits is { Mode: 1, FilmFrame: > 1 } && menus.GetChildren().OfType<VideoStreamPlayer>().Count() == 1, "1C93E: the key F opens the film");
        if (drawn) { for (int i = 0; i < 90; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); await Shot(menus, "menus-credits-film"); }
        Run(5 * OriginalCreditsScreen.FilmFrames); Check(menus.Credits is { Mode: 0, Content: OriginalCreditsScreen.Film, FilmsOpened: 1 } && menus.Credits.Widgets[0].Sprite == 280, "1CAF7: the film ends by itself, its last frame stays");
        Mouse(MouseButton.Right, true, new(400, 400)); Mouse(MouseButton.Right, false, new(400, 400)); Run(3); Out("1C579: the right button");
        await Open(); Click(2); Click(3); Out("1C917: the exit, from an open tab,");
        await Open(); Click(1); Check(menus.Credits!.Demo, "1C9ED: the demonstration is asked for"); Out("The demonstration"); Check(menus.Message == OriginalMenus.NoDemo, "ADAPTER: the main menu says that there is none");
        menus.Show(OriginalMenus.Screen.Main); if (drawn) await Shot(menus, "menus-main-again");
    }
}
