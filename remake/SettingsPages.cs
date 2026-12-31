using Godot;
namespace Northwind.Remake;

/// <summary>The window «Настройки» of the panel: the keys, the look, the cheats.</summary>
public partial class RemakePanel
{
    private static readonly string[] Pages = ["Клавиши", "Вид", "Помощь", "Читы", "Звук"];
    public Rect2 LoudRect(int kind, int step) => new(ReturnBox.Position + new Vector2(24 + step * 100, 108 + kind * 112), new Vector2(92, 38));
    private const int BindRows = 14;   // G191
    public Rect2 PageRect(int page) => new(ReturnBox.Position + new Vector2(24 + page * 132, 12), new Vector2(124, 36));
    /// <summary>The two ready sets of the keys.</summary>
    public Rect2 SetRect(int k) => new(ReturnBox.Position + new Vector2(24 + k * 250, 62), new Vector2(236, 34));
    public Rect2 BindRect(int row) => new(ReturnBox.Position + new Vector2(24 + row / BindRows * 250, 110 + row % BindRows * 31), new Vector2(236, 28));   // G191
    public Rect2 SizeRect(int k) => new(ReturnBox.Position + new Vector2(240 + k * 92, 78), new Vector2(84, 38));
    public Rect2 ColorRect(int k) => new(ReturnBox.Position + new Vector2(240 + k * 226, 142), new Vector2(218, 38));
    public Rect2 SmoothRect(int k) => new(ReturnBox.Position + new Vector2(240 + k * 226, 246), new Vector2(218, 38));
    public Rect2 GraphicsRect(int k) => new(ReturnBox.Position + new Vector2(240 + k * 226, 306), new Vector2(218, 38));
    public Rect2 ReachRect(int k) => new(ReturnBox.Position + new Vector2(240 + k * 226, 366), new Vector2(218, 38));
    public Rect2 CheatRect(int row) => new(ReturnBox.Position + new Vector2(24, 78 + row * 44), new Vector2(440, 38));

    /// <summary>The page «Помощь»: two columns.</summary>
    public Rect2 HelpRect(int row) => new(ReturnBox.Position + new Vector2(24 + row / 11 * 374, 66 + row % 11 * 44), new Vector2(362, 38));
    private static IEnumerable<(string Text, bool On, Action Do)> HelpRows() => RemakeSettings.Helps.Select(h => (h.Text, RemakeSettings.On(h.Id), (Action)(() => RemakeSettings.Turn(h.Id, !RemakeSettings.On(h.Id)))));
    private void PressSettings(Vector2 p, int page)
    {
        overlay.Binding = null;
        for (int k = 0; k < Pages.Length; k++) if (PageRect(k).HasPoint(p)) { overlay.SettingsPage = k; return; }
        if (page == 0)
        {
            for (int k = 0; k < 2; k++) if (SetRect(k).HasPoint(p)) { KeySettings.Use(k == 1); return; }
            for (int k = 0; k < KeySettings.All.Length; k++) if (BindRect(k).HasPoint(p)) { overlay.Binding = KeySettings.All[k].Id; return; }
        }
        else if (page == 1)
        {
            for (int k = 0; k < RemakeSettings.Sizes.Length; k++) if (SizeRect(k).HasPoint(p)) { RemakeSettings.Set(size: RemakeSettings.Sizes[k]); return; }
            for (int k = 0; k < 2; k++) if (ColorRect(k).HasPoint(p)) { RemakeSettings.Set(colorBlind: k == 1); return; } else if (SmoothRect(k).HasPoint(p)) { RemakeSettings.Set(smooth: k == 0); return; } else if (GraphicsRect(k).HasPoint(p)) { RemakeSettings.Set(hd: k == 0); return; } else if (ReachRect(k).HasPoint(p)) { RemakeSettings.Set(reach: k == 0); return; }
        }
        else if (page == 4) { foreach (var (kind, _, _) in Volume.Kinds) for (int k = 0; k < Volume.Steps.Length; k++) if (LoudRect((int)kind, k).HasPoint(p)) { RemakeSettings.SetLoudness(kind, Volume.Steps[k]); if (kind == Volume.Kind.Signals) game.InterfaceSound(SkirmishMain.OrderSound); return; } }
        else { int line = 0; foreach (var (_, _, act) in page == 2 ? HelpRows() : CheatSettings.Rows()) if ((page == 2 ? HelpRect(line++) : CheatRect(line++)).HasPoint(p)) { act(); return; } }
    }
    private void DrawBox()
    {
        var box = S(ReturnBox); DrawTextureRectRegion(Picture("wood"), box, new Rect2(0, 0, 560, 520), new Color(.7f, .7f, .7f)); DrawRect(box, Dark, false, 9 * Unit); DrawRect(box, Bronze, false, 4 * Unit);
    }
    private void Choice(Rect2 r, string text, bool on)
    {
        Box(r, on ? new Color("5a3416") : Well, on || r.HasPoint(Mouse) ? Gold : Edge, on ? 2.5f : 1.5f); float size = Fit(_bold, text, 20, r.Size.X - 12);
        Write(text, new(r.GetCenter().X - TextWidth(_bold, text, size) / 2, r.GetCenter().Y - size * .62f), size, on ? Gold : Ink, true);
    }
    private void DrawSettings()
    {
        if (overlay.SettingsPage is not { } page || !overlay.MapActive) return;
        DrawBox(); for (int k = 0; k < Pages.Length; k++) Choice(PageRect(k), Pages[k], k == page);
        Write(KeySettings.Name("settings"), new(ReturnBox.End.X - 24, ReturnBox.Position.Y + 16), 21, Dim, false, true);
        if (page == 0)
        {
            Choice(SetRect(0), "По названиям", KeySettings.ByNames); Choice(SetRect(1), "Сеткой QWERT", KeySettings.ByGrid);
            for (int k = 0; k < KeySettings.All.Length; k++)
            {
                var r = BindRect(k); var act = KeySettings.All[k]; bool waits = overlay.Binding == act.Id; Box(r, Well, waits || r.HasPoint(Mouse) ? Gold : Edge, waits ? 2.5f : 1.5f);
                string key = waits ? "нажмите" : KeySettings.Name(act.Id); float room = r.Size.X - 24 - TextWidth(_bold, key, 18);
                Write(act.Text, r.Position + new Vector2(8, 4), Fit(_font, act.Text, 18, room), Ink); Write(key, new(r.End.X - 8, r.Position.Y + 4), 18, waits ? new Color("ffc07a") : Gold, true, true);
            }
        }
        else if (page == 1)
        {
            Write("Размер панели", ReturnBox.Position + new Vector2(24, 83), 21, Ink); for (int k = 0; k < RemakeSettings.Sizes.Length; k++) Choice(SizeRect(k), $"{RemakeSettings.Sizes[k]} %", RemakeSettings.Size == RemakeSettings.Sizes[k]);
            Write("Цвета", ReturnBox.Position + new Vector2(24, 147), 21, Ink); Choice(ColorRect(0), "Обычные", !RemakeSettings.ColorBlind); Choice(ColorRect(1), "Для дальтоников", RemakeSettings.ColorBlind);
            Write("Движение", ReturnBox.Position + new Vector2(24, 251), 21, Ink); Choice(SmoothRect(0), "Плавное", RemakeSettings.Smooth); Choice(SmoothRect(1), "По шагам, как в 1999", !RemakeSettings.Smooth);
            Write("Графика", ReturnBox.Position + new Vector2(24, 311), 21, Ink); Choice(GraphicsRect(0), "Высокое разрешение", RemakeSettings.Hd); Choice(GraphicsRect(1), "Как в 1999", !RemakeSettings.Hd);
            Write("Дальность башен", ReturnBox.Position + new Vector2(24, 371), 21, Ink); Choice(ReachRect(0), "Показывать", RemakeSettings.Reach); Choice(ReachRect(1), "Не показывать", !RemakeSettings.Reach);
            float x = ReturnBox.Position.X + 240, y = ReturnBox.Position.Y + 196;
            foreach (var (text, color) in new[] { ("здоров, свой", RemakeSettings.Good), ("ранен", RemakeSettings.Warn), ("при смерти, враг", RemakeSettings.Bad) }) { DrawRect(S(new Rect2(x, y + 5, 16, 16)), color); Write(text, new(x + 24, y), 18, Dim); x += TextWidth(_font, text, 18) + 48; }
        }
        else if (page == 4) foreach (var (kind, title, what) in Volume.Kinds)
            {
                var at = LoudRect((int)kind, 0).Position; Write(title, at - new Vector2(0, 34), 21, Ink, true); Write(what, at + new Vector2(TextWidth(_bold, title, 21) + 14, -32), 18, Dim);
                for (int k = 0; k < Volume.Steps.Length; k++) Choice(LoudRect((int)kind, k), Volume.Steps[k] == 0 ? "Нет" : $"{Volume.Steps[k]} %", RemakeSettings.Loudness(kind) == Volume.Steps[k]);
            }
        else
        {
            int line = 0; foreach (var (text, on, _) in page == 2 ? HelpRows() : CheatSettings.Rows())
            {
                var r = page == 2 ? HelpRect(line++) : CheatRect(line++); Box(r, Well, r.HasPoint(Mouse) ? Gold : Edge); var mark = new Rect2(r.Position + new Vector2(10, 9), new Vector2(20, 20)); Box(mark, Dark, Bronze, 2);
                if (on) DrawPolyline([ToScreen(mark.Position + new Vector2(3, 10)), ToScreen(mark.Position + new Vector2(8, 16)), ToScreen(mark.Position + new Vector2(18, 3))], Gold, 3 * Unit, true);
                Write(text, r.Position + new Vector2(42, 6), Fit(_font, text, 20, r.Size.X - 50), Ink);
            }
        }
    }
    /// <summary>The set for the colour-blind: the units on the small map as dots of its colours.</summary>
    private void DrawDots(Rect2 map, Vector2 world)
    {
        if (!RemakeSettings.ColorBlind) return;
        var b = game.Battle; var actors = b.Actors; int me = b.Rules.PlayerSlot;   // G195
        for (int i = 0; i < actors.Count; i++)
        {
            var a = actors[i];
            if (!(a.Alive || a.Dying || a.Collapsing || b.StruckDown(a)) || Skirmish.IsHiddenAnimal(a) || a.Index02 == 7 || Skirmish.IsWorkerPit(a) || Skirmish.UndrawnTemplate(a) || Skirmish.HiddenDragon(a)) continue;
            if (a.Team != 0 && (Skirmish.IsHidden(a) || !game.Explored(a.Cell) || b.HiddenFrom(a, me))) continue;
            bool enemy = a.Team != 0 && b.Diplomacy.AtWar(me, a.Record[3]); if (a.Team != 0 && !enemy) continue;
            float size = (a.Structure ? 9 : 5) * Unit; var at = map.Position + a.Position / world * map.Size; var dot = new Rect2(at - Vector2.One * size / 2, Vector2.One * size); DrawRect(dot.Grow(Unit), Colors.Black); DrawRect(dot, enemy ? RemakeSettings.Bad : RemakeSettings.Good);
        }
    }
}
