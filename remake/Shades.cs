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
    private readonly Dictionary<int, Image?> _sheets = [];

    public override void _Ready() { ShowBehindParent = true; TextureFilter = TextureFilterEnum.Nearest; Material = new ShaderMaterial { Shader = new Shader { Code = Paint } }; }
    public override void _Process(double delta) => QueueRedraw();

    /// <summary>The picture of the other object is not empty at the point of the world.</summary>
    private bool Solid(BattleFrame frame, Vector2 at, Vector2 point)
    {
        var p = (Vector2I)(point - at).Floor(); if (p.X < 0 || p.Y < 0 || p.X >= frame.Width || p.Y >= frame.Height) return false;
        if (!_sheets.TryGetValue(frame.Page, out var sheet)) { sheet = game.SheetOf(frame).GetImage(); if (sheet != null && sheet.IsCompressed()) sheet.Decompress(); _sheets[frame.Page] = sheet; }
        return sheet == null || sheet.GetPixel(frame.X + p.X, frame.Y + p.Y).A > .5f;
    }
    /// <summary>Who needs an outline now.</summary>
    public List<SkirmishActor> Hidden()
    {
        var list = new List<SkirmishActor>(); if (!RemakeSettings.On("shades")) return list; var b = game.Battle; int me = b.Rules.PlayerSlot; var view = game.VisibleWorld().Grow(64); var near = game.DrawnObjects.Where(a => view.Grow(160).HasPoint(a.Position)).ToList();
        var walls = near.Where(a => a.Structure || a.Scenery).Select(a => (Actor: a, Picture: game.PictureOf(a))).Where(w => w.Picture is { Frame.Height: > 24 } && !Skirmish.IsHidden(w.Actor)).ToList();
        foreach (var a in near.Where(a => a is { Structure: false, Scenery: false, Alive: true } && view.HasPoint(a.Position)))
        {
            bool hidden = b.HiddenFrom(a, me); if (a.Team == 0 ? hidden : hidden || !game.Explored(a.Cell)) { if (a.Team == 0) list.Add(a); continue; }
            if (b.UnderTrees(a)) { list.Add(a); continue; }   // a scout tower shows him, the trees still cover him
            var middle = a.Position - new Vector2(0, a.Record[0x0c]);
            if (walls.Any(w => w.Actor.Position.Y > a.Position.Y && Body.Count(p => Solid(w.Picture!.Value.Frame, w.Picture.Value.At, middle + p)) >= Covered)) list.Add(a);
        }
        return list;
    }
    public override void _Draw()
    {
        if (!game.ReadyToPlay || game.CampaignMapOpen) return; var b = game.Battle;
        foreach (var a in Hidden())
        {
            if (game.PictureOf(a) is not { } picture) continue; var tone = a.Team == 0 ? new Color("9dff8a") : b.Diplomacy.AtWar(b.Rules.PlayerSlot, a.Record[3]) ? new Color("ff6a50") : new Color("ffe08a"); var at = picture.At + overlay.Motion.Of(a);
            if (RemakeSettings.ColorBlind) tone = a.Team == 0 ? RemakeSettings.Good : b.Diplomacy.AtWar(b.Rules.PlayerSlot, a.Record[3]) ? RemakeSettings.Bad : RemakeSettings.Warn;
            if ((game.Pictures as HdPictures)?.Look(picture.Frame, at) is { } look) DrawTextureRectRegion(look.Sheet, look.Place, look.Region, tone); else DrawTextureRectRegion(game.SheetOf(picture.Frame), new Rect2(at, new Vector2(picture.Frame.Width, picture.Frame.Height)), new Rect2(picture.Frame.X, picture.Frame.Y, picture.Frame.Width, picture.Frame.Height), tone);
        }
    }
}
