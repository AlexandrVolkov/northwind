using Godot;
namespace Northwind;

/// <summary>The screen «От авторов» of the main menu (<see cref="OriginalCreditsScreen"/>, docs/credits-layout.md): its pictures (assets/imported/credits), the film FROM.SMK and the fades 194B2 on the way in and out.</summary>
public partial class OriginalMenus
{
    /// <summary>The screen while it is open.</summary>
    public OriginalCreditsScreen? Credits { get; private set; }
    /// <summary>The line under the main menu after the button of the demonstration. ADAPTER: the original goes on with DEMO1.DEM (18810), a record of the mouse over its own screens; the port does not play it.</summary>
    public const string NoDemo = "Демонстрация в порт не перенесена";
    private const string CreditsRoot = "res://assets/imported/credits/";
    private readonly Queue<(int X, int Y, ushort Buttons)> _creditsMouse = []; private readonly Queue<ushort> _creditsKeys = [];
    private (int X, int Y, ushort Buttons) _creditsAt = (320, 240, 0); private ushort _creditsKey;
    private VideoStreamPlayer? _film; private Texture2D? _filmLast; private int _filmsSeen; private double _filmRate;

    /// <summary>194B2: 64 retraces, at each every component of the palette loses one; then the next screen is there at once. The screen that is left takes no input.</summary>
    private Screen? _leaving; private double _leavingTicks;
    private int LeavingLevel => _leaving == null ? -1 : Math.Min(63, (int)(_leavingTicks / _data.IntroText.TimerHz * RetraceHz));
    private void FadeTo(Screen next) { _leaving = next; _leavingTicks = 0; }
    private void StepLeaving(double ticks)
    {
        if (_leaving is not { } next || (_leavingTicks += ticks) < FadeInTicks) return;
        _leaving = null; bool demo = Credits?.Demo == true; if (Current == Screen.Credits) CloseCredits();
        if (next == Screen.Credits) OpenCredits();
        Show(next); if (demo) Message = NoDemo;
    }

    private void OpenCredits()
    {
        Credits = new(); _creditsMouse.Clear(); _creditsKeys.Clear(); _creditsKey = 0; _filmsSeen = 0; _filmLast = null;
        _creditsAt = ((int)Math.Clamp(_mouse.X, 0, 639), (int)Math.Clamp(_mouse.Y, 0, 479), 0);
    }
    private void CloseCredits() { StopFilm(); _filmLast = null; Credits = null; }

    /// <summary>The scan codes of the screen; 0: a key it does not know.</summary>
    private static ushort CreditsScan(Key key) => key switch
    {
        Godot.Key.Escape => OriginalCreditsScreen.EscapeKey, Godot.Key.F => OriginalCreditsScreen.FilmKey, Godot.Key.G => OriginalCreditsScreen.RulesKey, Godot.Key.L => OriginalCreditsScreen.DemoKey, Godot.Key.D => OriginalCreditsScreen.ExitKey,
        Godot.Key.Up => OriginalCreditsScreen.UpKey, Godot.Key.Pageup => OriginalCreditsScreen.PageUpKey, Godot.Key.Down => OriginalCreditsScreen.DownKey, Godot.Key.Pagedown => OriginalCreditsScreen.PageDownKey, _ => 0,
    };

    /// <summary>The mouse and the keyboard as INT 33h and [1C35] give them: every change waits for a pass of its own, so a quick click is not lost.</summary>
    private void CreditsInput(InputEvent e)
    {
        if (e is InputEventMouse mouse)
        {
            var at = (mouse.Position - Origin) / Scale; _creditsAt = ((int)Math.Clamp(at.X, 0, 639), (int)Math.Clamp(at.Y, 0, 479), _creditsAt.Buttons);
            if (e is not InputEventMouseButton { ButtonIndex: MouseButton.Left or MouseButton.Right } b) return;
            int bit = b.ButtonIndex == MouseButton.Left ? 1 : 2; _creditsAt.Buttons = (ushort)(b.Pressed ? _creditsAt.Buttons | bit : _creditsAt.Buttons & ~bit); _creditsMouse.Enqueue(_creditsAt);
        }
        else if (e is InputEventKey key && CreditsScan(key.PhysicalKeycode != Godot.Key.None ? key.PhysicalKeycode : key.Keycode) is > 0 and var scan)
        {
            if (key.Pressed) { _creditsKey = scan; _creditsKeys.Enqueue(scan); } else if (_creditsKey == scan) { _creditsKey = 0; _creditsKeys.Enqueue(0); }
        }
    }

    /// <summary>One turn of the loop 1C4F9 per frame.</summary>
    private void StepCredits()
    {
        if (Current != Screen.Credits || Credits == null || _leaving != null) return;
        var (x, y, buttons) = _creditsMouse.Count > 0 ? _creditsMouse.Dequeue() : _creditsAt;
        Credits.Pass((byte)(long)_ticks, x, y, buttons, _creditsKeys.Count > 0 ? _creditsKeys.Dequeue() : null);
        if (Credits.Clicks > 0) PlayClick();
        StepFilm(); if (Credits.Left) FadeTo(Screen.Main);
    }

    /// <summary>The film follows the frame of the original, one every 5 ticks (a little slower than its own rate): the player waits when it is ahead.</summary>
    private void StepFilm()
    {
        if (Credits!.FilmsOpened != _filmsSeen)
        {
            _filmsSeen = Credits.FilmsOpened; StopFilm(); _filmLast = null;
            var movie = OriginalVideoCatalog.Load().Videos.First(v => v.Role == "authors_video"); _filmRate = movie.Header.Frames / movie.Header.DurationSeconds;
            _film = new VideoStreamPlayer { Visible = false, BufferingMsec = 100, Stream = OriginalVideoCatalog.Stream(movie) }; AddChild(_film); _film.Play();
        }
        if (_film == null) return;
        if (Credits.Mode == 1) { _film.Paused = _film.IsPlaying() && _film.StreamPosition >= Credits.FilmFrame / _filmRate; return; }
        if (Credits.Content == OriginalCreditsScreen.Film && _film.GetVideoTexture()?.GetImage() is { } last && !last.IsEmpty()) _filmLast = ImageTexture.CreateFromImage(last);   // the last frame stays
        StopFilm();
    }
    private void StopFilm() { if (_film == null) return; _film.Stop(); _film.Stream = null; _film.QueueFree(); _film = null; }

    private Texture2D CreditsTexture(string file) => _textures.TryGetValue(CreditsRoot + file, out var t) ? t : _textures[CreditsRoot + file] = GD.Load<Texture2D>(CreditsRoot + file);
    private void DrawCredits()
    {
        DrawTexture(CreditsTexture("background.png"), Vector2.Zero); if (Credits == null) return;
        foreach (var w in Credits.Widgets) DrawTexture(CreditsTexture($"{w.Sprite}.png"), new Vector2(w.X, w.Y));
        var frame = new Rect2(224, 90, 320, 180);
        if (Credits.Content >= OriginalCreditsScreen.FirstPage) DrawTexture(CreditsTexture($"{Credits.Content}.png"), frame.Position);
        else if (Credits.Content == OriginalCreditsScreen.Film && (_filmLast ?? _film?.GetVideoTexture()) is { } film) DrawTextureRect(film, frame, false);
    }
    /// <summary>18E65: the arrow 307..321 of this screen, a frame every 4 ticks (3DB5).</summary>
    private void DrawCreditsCursor() => DrawTextureRectRegion(CreditsTexture("cursor.png"), new Rect2(_mouse, 32, 32), new Rect2(32 * ((int)(_ticks / 4) % 15), 0, 32, 32));
}
