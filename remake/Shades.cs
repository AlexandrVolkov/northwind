using Godot;
namespace Northwind.Remake;

/// <summary>The units one cannot see for a house or the trees (№ 60): their outline over what covers them. The player's own ones, and those of the others the player sees anyway: who hides in the forest stays hidden.</summary>
public partial class Shades(SkirmishMain game, RemakeOverlay overlay) : Node2D
{
    public Shades() : this(null!, null!) { }
    private const string Paint = """
        shader_type canvas_item;
        varying vec4 tone;
        void vertex() { tone = COLOR; }
        void fragment() {
            float a = texture(TEXTURE, UV).a; vec2 d = max(TEXTURE_PIXEL_SIZE, fwidth(UV)) * 1.3;
            float least = min(min(texture(TEXTURE, UV + vec2(d.x, 0)).a, texture(TEXTURE, UV - vec2(d.x, 0)).a), min(texture(TEXTURE, UV + vec2(0, d.y)).a, texture(TEXTURE, UV - vec2(0, d.y)).a));
            COLOR = vec4(tone.rgb, tone.a * a * mix(1.0, 0.38, smoothstep(0.2, 0.8, least)));
        }
        """;
    /// <summary>Points of the body, from its middle: so many of them must be covered.</summary>
    private static readonly Vector2[] Body = [new(0, -9), new(0, -3), new(0, 4), new(-4, -2), new(4, -2)]; private const int Covered = 3;
    private readonly Dictionary<int, (byte[]? Alpha, int Width, int Height)> _alpha = [];   // G195
    private readonly List<SkirmishActor> _hidden = [];   // G195
    private readonly List<(float Y, float Left, float Top, float Right, float Bottom, BattleFrame Frame, Vector2 At)> _walls = [];   // G195

    public override void _Ready() { ShowBehindParent = true; TextureFilter = TextureFilterEnum.Nearest; Material = new ShaderMaterial { Shader = new Shader { Code = Paint } }; }
    public override void _Process(double delta) => QueueRedraw();

    private (byte[]? Alpha, int Width, int Height) AlphaOf(BattleFrame frame)
    {
        if (_alpha.TryGetValue(frame.Page, out var cached)) return cached;
        var sheet = game.SheetOf(frame).GetImage();
        if (sheet == null) { _alpha[frame.Page] = (null, 0, 0); return (null, 0, 0); }
        if (sheet.IsCompressed()) sheet.Decompress();
        int w = sheet.GetWidth(), h = sheet.GetHeight();
        var fmt = sheet.GetFormat();
        var alpha = new byte[w * h];
        if (fmt == Image.Format.Rgba8)
        {
            var raw = sheet.GetData();
            for (int i = 0, p = 3; i < alpha.Length; i++, p += 4) alpha[i] = raw[p];
        }
        else
        {
            for (int y = 0; y < h; y++)
                for (int x = 0; x < w; x++)
                    alpha[y * w + x] = (byte)Math.Clamp((int)MathF.Round(sheet.GetPixel(x, y).A * 255f), 0, 255);
        }
        cached = (alpha, w, h);
        _alpha[frame.Page] = cached;
        return cached;
    }

    /// <summary>The picture of the other object is not empty at the point of the world.</summary>
    private bool Solid(BattleFrame frame, Vector2 at, Vector2 point)
    {
        int px = (int)MathF.Floor(point.X - at.X), py = (int)MathF.Floor(point.Y - at.Y);
        if (px < 0 || py < 0 || px >= frame.Width || py >= frame.Height) return false;
        var (alpha, w, _) = AlphaOf(frame);
        return alpha == null || alpha[(frame.Y + py) * w + (frame.X + px)] > 127;
    }
    /// <summary>Who needs an outline now.</summary>
    public List<SkirmishActor> Hidden()
    {
        _hidden.Clear();
        if (!RemakeSettings.On("shades")) return _hidden;
        var b = game.Battle; int me = b.Rules.PlayerSlot;
        var view = game.VisibleWorld().Grow(64);
        var outer = view.Grow(160);
        var near = game.VisibleDrawn(outer);
        _walls.Clear();
        for (int i = 0; i < near.Count; i++)
        {
            var a = near[i];
            if (!a.Structure && !a.Scenery) continue;
            if (!outer.HasPoint(a.Position) || Skirmish.IsHidden(a)) continue;
            if (game.PictureOf(a) is not { Frame.Height: > 24 } pic) continue;
            _walls.Add((a.Position.Y, pic.At.X, pic.At.Y, pic.At.X + pic.Frame.Width, pic.At.Y + pic.Frame.Height, pic.Frame, pic.At));
        }
        float vMinX = view.Position.X, vMinY = view.Position.Y, vMaxX = view.End.X, vMaxY = view.End.Y;
        int wallCount = _walls.Count;
        for (int i = 0; i < near.Count; i++)
        {
            var a = near[i];
            if (a.Structure || a.Scenery || !a.Alive) continue;
            var pos = a.Position;
            if (pos.X < vMinX || pos.X > vMaxX || pos.Y < vMinY || pos.Y > vMaxY) continue;
            if (game.OverTrees(a) && b.UnderTrees(a)) continue;   // the Leshy is drawn over the trees himself
            bool hidden = b.HiddenFrom(a, me);
            if (a.Team == 0 ? hidden : hidden || !game.Explored(a.Cell)) { if (a.Team == 0) _hidden.Add(a); continue; }
            if (b.UnderTrees(a)) { _hidden.Add(a); continue; }   // a scout tower shows him, the trees still cover him
            if (wallCount == 0) continue;
            var middle = new Vector2(pos.X, pos.Y - a.Record[0x0c]);
            float mx = middle.X, my = middle.Y;
            for (int wi = 0; wi < wallCount; wi++)
            {
                var w = _walls[wi];
                if (w.Y <= pos.Y || mx + 4 < w.Left || mx - 4 >= w.Right || my + 4 < w.Top || my - 9 >= w.Bottom) continue;
                int hits = 0;
                for (int bi = 0; bi < Body.Length; bi++)
                    if (Solid(w.Frame, w.At, middle + Body[bi]) && ++hits >= Covered) break;
                if (hits >= Covered) { _hidden.Add(a); break; }
            }
        }
        return _hidden;
    }
    public double DrawMs;   // G195
    public override void _Draw()
    {
        if (!game.ReadyToPlay || game.CampaignMapOpen) return; var b = game.Battle;
        long t0 = System.Diagnostics.Stopwatch.GetTimestamp();   // G195
        var list = Hidden();
        for (int i = 0; i < list.Count; i++)
        {
            var a = list[i];
            if (game.PictureOf(a) is not { } picture) continue; var tone = a.Team == 0 ? new Color("9dff8a") : b.Diplomacy.AtWar(b.Rules.PlayerSlot, a.Record[3]) ? new Color("ff6a50") : new Color("ffe08a"); var at = picture.At + overlay.Motion.Of(a);
            if (RemakeSettings.ColorBlind) tone = a.Team == 0 ? RemakeSettings.Good : b.Diplomacy.AtWar(b.Rules.PlayerSlot, a.Record[3]) ? RemakeSettings.Bad : RemakeSettings.Warn;
            if ((game.Pictures as HdPictures)?.Look(picture.Frame, at) is { } look) DrawTextureRectRegion(look.Sheet, look.Place, look.Region, tone); else DrawTextureRectRegion(game.SheetOf(picture.Frame), new Rect2(at, new Vector2(picture.Frame.Width, picture.Frame.Height)), new Rect2(picture.Frame.X, picture.Frame.Y, picture.Frame.Width, picture.Frame.Height), tone);
        }
        DrawMs += (System.Diagnostics.Stopwatch.GetTimestamp() - t0) * 1000.0 / System.Diagnostics.Stopwatch.Frequency;   // G195
    }
}
