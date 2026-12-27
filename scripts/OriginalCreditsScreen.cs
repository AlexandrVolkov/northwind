namespace Northwind;

/// <summary>The screen «От авторов», LE:1 1C4B5..1CBF6 (docs/credits-layout.md, G169): six widgets, the film FROM.SMK and the ten pages of the rules. One <see cref="Pass"/> is one turn of the loop 1C4F9..1C534;
/// checked pass by pass against the original (tools/verify_credits_play.py, mode credits-screen). What is drawn and heard is left to the caller.</summary>
public sealed class OriginalCreditsScreen(int filmFrames = OriginalCreditsScreen.FilmFrames)
{
    /// <summary>The frames of FROM.SMK.</summary>
    public const int FilmFrames = 795;
    /// <summary>What the frame (224, 90, 320, 180) shows: the background, the film, or a page of the rules (the sprites 297..306).</summary>
    public const int Nothing = 0, Film = 1, FirstPage = 0x129;
    public const ushort EscapeKey = 1, FilmKey = 0x21, RulesKey = 0x22, DemoKey = 0x26, ExitKey = 0x20, UpKey = 0xe048, PageUpKey = 0xe049, DownKey = 0xe050, PageDownKey = 0xe051;

    /// <summary>A record of the group DC9C (49 bytes): the scan code +0E, the pressed flag +12, the time +13, the rectangle +14, the first sprite +24, the sprite +28 and the steps of the states +2C..+2F.</summary>
    public sealed class Widget(int x, int y, int w, int h, ushort key, uint first, byte hover, byte hoverFrames, byte press, byte pressFrames)
    {
        public readonly int X = x, Y = y, W = w, H = h; public readonly ushort Key = key; public readonly uint First = first; public readonly byte Hover = hover, HoverFrames = hoverFrames, Press = press, PressFrames = pressFrames;
        public bool Held; public byte Time; public uint Sprite = first;
        internal void Reset() { Sprite = First; Held = false; }
    }
    /// <summary>The film, the demonstration, the rules, the exit, the page back (its first sprite is that of the other arrow, as in the original) and the page on.</summary>
    public Widget[] Widgets { get; } =
    [
        new(122, 49, 64, 66, FilmKey, 280, 1, 1, 0, 1), new(123, 115, 64, 66, DemoKey, 283, 1, 1, 0, 1), new(125, 182, 64, 66, RulesKey, 286, 1, 1, 0, 1), new(41, 237, 64, 36, ExitKey, 295, 1, 1, 0, 0),
        new(215, 318, 45, 52, 0, 292, 0, 0, 0, 0), new(270, 318, 45, 52, 0, 289, 0, 0, 0, 0),
    ];
    /// <summary>[DDC6]: 0 nothing, 1 the film, 2 the demonstration, 3 the rules.</summary>
    public byte Mode { get; private set; }
    /// <summary>[DDC7]: the screen is left.</summary>
    public bool Left { get; private set; }
    /// <summary>[4168]: the screen was left for the demonstration.</summary>
    public bool Demo { get; private set; }
    /// <summary>[DDC8].</summary>
    public uint Page { get; private set; }
    public int Content { get; private set; }
    /// <summary>[1C35], the key held; [194B], the buttons before their last change.</summary>
    public ushort Key { get; private set; }
    public byte Released { get; private set; }
    /// <summary>MENU.FX 1 (1CC32) asked for by the last pass.</summary>
    public int Clicks { get; private set; }
    public int FilmsOpened { get; private set; }
    public int FilmsClosed { get; private set; }
    /// <summary>The frame of the film shown now.</summary>
    public int FilmFrame { get; private set; }
    private ushort _buttons; private uint _drawnPage; private byte _filmTime; private int _x = 320, _y = 240;

    /// <summary>One turn of the loop: the widgets on the input of the turn before, the poll of the mouse (114E8), the tab (1CA6B), then the key Escape and the right button (1C56F).
    /// <paramref name="timer"/>: the low byte of [19E4]; <paramref name="key"/>: the scan code the keyboard has written since, 0 for a released key, null for no change.</summary>
    public void Pass(byte timer, int x, int y, ushort buttons, ushort? key)
    {
        Clicks = 0;
        for (int k = 0; k < 4; k++) Button(Widgets[k], k, timer);
        Arrow(Widgets[4], timer, 0x121, 0, UpKey, PageUpKey, -1); Arrow(Widgets[5], timer, 0x124, 9, DownKey, PageDownKey, 1);
        Released = buttons != _buttons ? (byte)_buttons : (byte)0; _buttons = buttons; _x = x; _y = y; if (key is { } k1) Key = k1;
        Tab(timer);
        if (Key != EscapeKey && (Released & 2) == 0) return;
        if (Mode != 0) { CloseTab(); Mode = 0; } else Left = true;
        ClearInput();
    }

    private void ClearInput() { Key = 0; _buttons = 0; Released = 0; }
    /// <summary>18699: the pointer strictly inside.</summary>
    private bool Over(Widget w) => _x > w.X && _y > w.Y && _x < w.X + w.W && _y < w.Y + w.H;

    /// <summary>1C5D0 with AL = 1.</summary>
    private void Button(Widget w, int index, byte timer)
    {
        uint hover = w.First + w.Hover;
        if (!w.Held)
        {
            bool over = Over(w);
            if (over && (Released & 1) != 0 || Key == w.Key) { w.Held = true; return; }
            if (over) Forward(w, timer, hover + w.HoverFrames, hover);
            else if (w.Sprite <= hover) Forward(w, timer, hover, w.First);
            else if ((byte)(timer - w.Time) >= 3) { w.Time = timer; if (--w.Sprite <= hover) w.Sprite = hover; }   // 18EF5
            return;
        }
        uint press = hover + w.HoverFrames + w.Press;
        if (!Forward(w, timer, press + w.PressFrames, press)) return;
        switch (index) { case 0: OpenFilm(); break; case 1: StartDemo(w); break; case 2: OpenRules(); break; default: Exit(w); break; }
    }

    /// <summary>18ED4: a step every 3 ticks up to the end, then the sprite of the loop; true on that step.</summary>
    private static bool Forward(Widget w, byte timer, uint end, uint loop)
    {
        if ((byte)(timer - w.Time) < 3) return false;
        w.Time = timer; if (++w.Sprite < end) return false;
        w.Sprite = loop; return true;
    }

    /// <summary>1C802 and 1C6F7 with AL = 1: the arrow is dead without the rules and on the last page of its side; a press turns the page after 5 ticks.</summary>
    private void Arrow(Widget w, byte timer, uint dead, uint last, ushort key, ushort pageKey, int step)
    {
        if (Mode != 3 || Page == last) { w.Sprite = dead; return; }
        if (!w.Held)
        {
            w.Sprite = dead + 1;
            if (Over(w) && (Released & 1) != 0 || Key == key || Key == pageKey) { w.Held = true; w.Time = timer; }
            return;
        }
        if (w.Sprite != dead + 2) { w.Sprite = dead + 2; return; }
        if ((byte)(timer - w.Time) < 5) return;
        Page = (uint)(Page + step); Clicks++; w.Reset();
    }

    /// <summary>1C917: the exit writes the key Escape, which 1C56F reads in the same pass.</summary>
    private void Exit(Widget w) { Key = EscapeKey; w.Reset(); CloseTab(); Mode = 0; Clicks++; }
    /// <summary>1C93E.</summary>
    private void OpenFilm()
    {
        if (Mode == 1) return;
        Clicks++; CloseTab(); FilmsOpened++; FilmFrame = 0; Mode = 1;
    }
    /// <summary>1C9ED: the main loop goes on with DEMO1.DEM (18810).</summary>
    private void StartDemo(Widget w)
    {
        if (Mode != 2) { Clicks++; CloseTab(); Demo = true; Left = true; Mode = 2; ClearInput(); }
        w.Reset();
    }
    /// <summary>1CA3A.</summary>
    private void OpenRules()
    {
        if (Mode == 3) return;
        Clicks++; CloseTab(); Page = 0; _drawnPage = uint.MaxValue; Mode = 3;
    }

    /// <summary>1CA6B: a frame of the film every 5 ticks, a page of the rules when it changes. The last frame stays after the end.</summary>
    private void Tab(byte timer)
    {
        if (Mode == 1)
        {
            if ((byte)(timer - _filmTime) < 5) return;
            _filmTime = timer; Content = Film; if (++FilmFrame < filmFrames) return;
            Widgets[0].Reset(); Mode = 0;
        }
        else if (Mode == 3 && _drawnPage != Page) { _drawnPage = Page; Content = FirstPage + (int)Page; }
    }

    /// <summary>1CB69: the background comes back, the film is closed, the button of the tab is released.</summary>
    private void CloseTab()
    {
        Content = Nothing; if (Mode == 1) FilmsClosed++;
        if (Mode is >= 1 and <= 3) Widgets[Mode - 1].Reset();
    }
}
