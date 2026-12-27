using Godot;
using System.Buffers.Binary;
namespace Northwind;

public partial class SkirmishMain
{
    /// <summary>The messages to the player and the windows of the diplomacy (<see cref="OriginalMessageWindow"/>): the button «Дипломатия», the popups, the choice of a line. The window reads the mouse itself on
    /// every pass of the timer; what it sends goes to the battle as an order of the journal.
    /// ADAPTERS: [3CDA] is not in the saves of the port, so a battle that starts or is loaded shows only the messages after that moment; [19ED], the counter of the random table that the choice of a wording
    /// raises, is the window's own (the original shares it with the sounds: a click that is no order would change the simulation of a replay); the passes of a frame run before the world steps of the frame,
    /// so F5CE looks after the E08B of the pass, not before it: a new popup prints its first letters one pass later.</summary>
    public OriginalMessageWindow? Messages { get; private set; }
    /// <summary>L3[0] = 31h / 32h: the menu and the screen «Вход» keep the messages back (F5CE) and hide the popups (F781); they come when it closes (F791).</summary>
    public bool MessagesShown => Messages != null && !Hud.MenuOpen && LabDialog == null && !ManuscriptOpen;   // 12857: F781, back by F791 (1290F)
    /// <summary>Tests: the mouse of the original's screen (buttons, x, y) in place of the real one.</summary>
    public (uint Buttons, int X, int Y)? MessageMouse { get; set; }

    /// <summary><paramref name="scan"/>: inside a world step (F5CE), else between the updates of the battle.</summary>
    private OriginalMessageWindow.Clock MessageClock(bool scan) => new(Battle.MessageTime, Battle.StepCounter(scan), Battle.UpdateCounter, _clock[0x19e7], HeldKey, scan || _clock[0x1c4e] != 0);
    private void ResetMessages()
    {
        Messages ??= OriginalMessageWindow.Load();
        Messages.Reset((byte)Battle.Rules.PlayerSlot, (byte)Math.Min(Battle.Diplomacy.Count, OriginalMessageWindow.Slots), Battle.MessageTime);
        Battle.MessageScan -= ScanMessages; Battle.MessageScan += ScanMessages; Battle.ViewRequest = null;
    }
    private void ScanMessages()
    {
        if (!MessagesShown || !Battle.HasPlayer) return;
        Battle.FillMessageWindow(Messages!); Messages!.Scan(MessageClock(true)); PlayMessageSounds();
    }
    /// <summary>The point of the logical screen in the coordinates of the original: the panel at the right edge moves by Shift, the 448 pixels of the map window stand in the middle of a wider one.</summary>
    public Vector2 ToMessageScreen(Vector2 logical) => logical.X >= 464 + Hud.Shift ? logical - new Vector2(Hud.Shift, 0) : new Vector2(Math.Clamp(logical.X - MathF.Floor(Hud.Shift / 2), 0, 463), logical.Y);
    private void MessagePass()
    {
        if (!MessagesShown || !Battle.HasPlayer) return;
        var window = Messages!; bool live = DisplayServer.GetName() != "headless";
        var mouse = live ? ToMessageScreen(ToHud(GetViewport().GetMousePosition())) : new Vector2(639, 479);
        uint buttons = live ? (uint)((Input.IsMouseButtonPressed(MouseButton.Left) ? 1 : 0) | (Input.IsMouseButtonPressed(MouseButton.Right) ? 2 : 0)) : 0;
        if (MessageMouse is { } given) (buttons, mouse) = (given.Buttons, new Vector2(given.X, given.Y));
        Battle.FillMessageWindow(window);
        window.Pass(MessageClock(false), buttons, (ushort)Math.Clamp(mouse.X, 0, 639), (ushort)Math.Clamp(mouse.Y, 0, 479), ViewCorner(), ((uint)Battle.Map.Width, (uint)Battle.Map.Height));
        foreach (var c in window.Clears) Battle.ClearMessage(c.Owner, c.Slot, c.Type);   // ED93 clears before it sends
        foreach (var s in window.Sends) Battle.SendMessage(s.Type, s.Other, s.Owner);
        if (window.View is { } view) FocusWorld(new Vector2(view.X * 32 + 224, view.Y * 32 + 224));   // F862: A320 to the place the message names
        window.Track();
        PlayMessageSounds();
    }
    /// <summary>44C0 moved the view to the dead leader (A320 centres the cell).</summary>
    private void ApplyViewRequest()
    {
        if (Battle.ViewRequest is not { } cell) return;
        Battle.ViewRequest = null; FocusWorld((Vector2)cell * 32 + new Vector2(16, 16));
    }
    /// <summary>How many effects the windows have asked for (tests).</summary>
    public int MessageSounds { get; private set; }
    private AudioStreamPlayer? _messageVoice;
    /// <summary>1416B: the effect 1 of WORK.FX without a place on the map, once.</summary>
    private void PlayMessageSounds()
    {
        if (Messages!.Sounds.Count == 0) return; MessageSounds += Messages.Sounds.Count;
        _soundBank ??= OriginalSoundBank.Load();
        foreach (uint id in Messages.Sounds)
            if (_soundBank.Choose("WORK.FX", (int)id, 0) is { } variant)
            {
                if (_messageVoice == null) AddChild(_messageVoice = new AudioStreamPlayer());
                _messageVoice.Stream = OriginalSoundBank.Stream(variant); _messageVoice.VolumeLinear = Loudness?.Invoke("WORK.FX", (int)id, false) ?? 1; _messageVoice.Play();
            }
        Messages.Sounds.Clear();
    }
    /// <summary>The click belongs to the windows: over a widget, or anywhere on the map while one of the four is open (486D leaves the mouse to L3[0]).</summary>
    public bool MessageTakesClick(Vector2 logical)
    {
        if (!MessagesShown) return false;
        var at = ToMessageScreen(logical);
        return Messages!.Open && Hud.MapRect.HasPoint(logical) || Hud.MapRect.HasPoint(logical) && Messages.Hit((int)at.X, (int)at.Y) || OriginalHud.DiplomacyButton.HasPoint(Hud.ToClassic(logical));
    }
}

public partial class OriginalHud
{
    public sealed class DiplomacyFont { public string Atlas { get; set; } = ""; public int[] Cell { get; set; } = []; public int FirstTable { get; set; } public int Tables { get; set; } public int BandHeight { get; set; } }
    public sealed class DiplomacyPictures { public InterfaceFadedAtlas FadedIcons { get; set; } = new(); public InterfaceFadedAtlas Portraits { get; set; } = new(); public DiplomacyFont FadedFont { get; set; } = new(); }
    private const string DiplomacyRoot = "res://assets/imported/diplomacy/";
    private DiplomacyPictures? _diplomacy;
    private Texture2D _diplomacyFont = null!, _diplomacyIcons = null!, _diplomacyPortraits = null!;
    private Texture2D[] _diplomacyButton = [];
    private Dictionary<string, int[]> _diplomacyGlyphs = [];

    /// <summary>The queue of <see cref="OriginalMessageWindow"/> as E08B draws it: the button (type 0, the frame +17 of WORK.SPR), the portraits and the relation icons (type 5, clipped to the map window), the
    /// lines (type 2) and the popups (type 9) by 6CD6, everything through the table +10 of FADE_COL.TAB.</summary>
    private void DrawMessages()
    {
        if (Game?.Messages is not { } window || !Game.MessagesShown) return;
        if (_diplomacy == null)
        {
            _diplomacy = GameData.Read<DiplomacyPictures>(DiplomacyRoot + "manifest.json");
            _diplomacyFont = GD.Load<Texture2D>(DiplomacyRoot + _diplomacy.FadedFont.Atlas); _diplomacyIcons = GD.Load<Texture2D>(DiplomacyRoot + _diplomacy.FadedIcons.Atlas); _diplomacyPortraits = GD.Load<Texture2D>(DiplomacyRoot + _diplomacy.Portraits.Atlas);
            _diplomacyButton = [GD.Load<Texture2D>("res://assets/imported/work_large/227.png"), GD.Load<Texture2D>("res://assets/imported/work_large/228.png")];
            _diplomacyGlyphs = InterfaceData.Load().Fonts.Single(f => f.File == "FONT_01.FNT").Glyphs;
        }
        float middle = MathF.Floor(Shift / 2);
        foreach (var w in window.Widgets())
        {
            if ((w[0] & 0x40) != 0) continue;
            var at = new Vector2(BinaryPrimitives.ReadInt32LittleEndian(w.AsSpan(4)), BinaryPrimitives.ReadInt32LittleEndian(w.AsSpan(8)));
            at.X += at.X >= 464 ? Shift : middle;
            switch (w[0] & 0x3f)
            {
                case 0:
                    int frame = BinaryPrimitives.ReadUInt16LittleEndian(w.AsSpan(0x17)) - 227;
                    if (frame is 0 or 1 && !PanelHidden) DrawTexture(_diplomacyButton[frame], at);
                    break;
                case 5:
                    if (OriginalGroupPanel.Visible(w) is not { } r) break;
                    int sprite = BinaryPrimitives.ReadUInt16LittleEndian(w.AsSpan(0x15));
                    bool icon = Array.IndexOf(_diplomacy.FadedIcons.Sprites, sprite) >= 0; var atlas = icon ? _diplomacy.FadedIcons : _diplomacy.Portraits; int index = Array.IndexOf(atlas.Sprites, sprite);
                    if (index < 0 || (atlas.Region(index, w[0x10]) ?? atlas.Region(index, 8)) is not { } cell) break;
                    DrawTextureRectRegion(icon ? _diplomacyIcons : _diplomacyPortraits, new Rect2(r.X + middle, r.Y, r.Width, r.Height), new Rect2(cell.Position + new Vector2(r.SourceX, r.SourceY), r.Width, r.Height));
                    break;
                case 2 or 9: DrawMessageText(at, window.TextOf(w), w[0x10]); break;
            }
        }
    }
    private void DrawMessageText(Vector2 at, byte[] text, int table)
    {
        var font = _diplomacy!.FadedFont; int band = Math.Clamp(table - font.FirstTable, 0, font.Tables - 1) * font.BandHeight; float x = at.X, y = at.Y;
        for (int k = 0; k < text.Length; k++)
        {
            if (text[k] == 0x0d) { x = at.X; y += 0x12; continue; }
            if (text[k] == 0x7e) { k++; continue; }   // ~c shifts the colour table by c (6D00); the one text that has it ends there
            int code = text[k] >= 0xb0 ? text[k] - 0x30 : text[k];
            var g = _diplomacyGlyphs.TryGetValue(code.ToString(), out var glyph) ? glyph : [0, 0, 0];
            if (g[0] > 0 && g[2] > 0) DrawTextureRectRegion(_diplomacyFont, new Rect2(x, y + g[1], g[0], g[2]), new Rect2(code % 16 * font.Cell[0], band + code / 16 * font.Cell[1] + g[1], g[0], g[2]));
            x += g[0] + 1;
        }
    }
}
