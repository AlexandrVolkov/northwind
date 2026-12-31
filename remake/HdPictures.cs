using System;
using System.Collections.Generic;
using System.Text.Json;
using Godot;
using Northwind;

namespace Northwind.Remake;

/// <summary>The enlarged pictures of tools/hd_sprites.py and tools/hd_terrain.py. The sprites: one sheet for each template of assets/remake/hd, read when the template is first drawn.
/// A frame with the owner's colour has a second sheet, white where the cloth is, which is tinted by the owner's brightest colour: the colours of
/// COLOR_NN.TAB are one colour from dark to bright.</summary>
public sealed class HdPictures : SkirmishMain.IPictures
{
    public const string Folder = "res://assets/remake/hd/";
    private sealed record Sheet(Texture2D Body, Texture2D? Cloth, float Scale, Dictionary<int, int[]> Frames);
    private static readonly Dictionary<(string, int), Sheet?> Sheets = [];
    private static readonly Dictionary<int, Color> Cloths = new()
    {
        [1] = Of(56, 117, 182), [2] = Of(255, 44, 28), [3] = Of(4, 215, 142), [4] = Of(60, 108, 16), [5] = Of(180, 124, 180), [6] = Of(215, 219, 48), [9] = Of(190, 116, 0),
    };
    private static Color Of(int r, int g, int b) => new(r / 255f, g / 255f, b / 255f);

    private static Sheet? Load(string file, int template, bool pixels = false) => LoadFrom(pixels ? HordeFolder : Folder, file, template, pixels);
    private static Sheet? LoadFrom(string folder, string file, int template, bool pixels = false)
    {
        string stem = $"{folder}{file.Replace('.', '_')}_{template}"; if (!Godot.FileAccess.FileExists(stem + ".json")) return null;
        using var data = JsonDocument.Parse(Godot.FileAccess.GetFileAsString(stem + ".json")); var frames = new Dictionary<int, int[]>();
        foreach (var f in data.RootElement.GetProperty("frames").EnumerateObject()) frames[int.Parse(f.Name)] = f.Value.Deserialize<int[]>()!;
        if (Picture(stem + ".webp", pixels) is not { } body) return null;
        return new Sheet(body, data.RootElement.GetProperty("team").GetBoolean() ? Picture(stem + "-team.webp", pixels) : null, data.RootElement.GetProperty("scale").GetSingle(), frames);
    }
    /// <summary>The world is drawn pixel by pixel; an enlarged picture asks for smooth reading itself.</summary>
    private static Texture2D? Picture(string path, bool pixels = false)
        => ResourceLoader.Exists(path) && GD.Load<Texture2D>(path) is { } texture ? new CanvasTexture { DiffuseTexture = texture, TextureFilter = pixels ? CanvasItem.TextureFilterEnum.Nearest : CanvasItem.TextureFilterEnum.LinearWithMipmaps } : null;

    private static Texture2D? _tops, _scout;
    /// <summary>The machines and the lookout on the towers (tools/render_tower_tops.py): the same cells, four times larger.</summary>
    public static Texture2D? TowerTops => RemakeSettings.Hd ? _tops ??= Picture(Folder + "tower_tops.webp") : null;
    public static Texture2D? TowerScout => RemakeSettings.Hd ? _scout ??= Picture(Folder + "tower_scout.webp") : null;
    public bool Has(string file, int template) => Find(file, template) != null;
    /// <summary>The workers of the horde have no pictures in the atlas of the port: they are the ordinary workers in white (tools/make_horde_workers.py), here also in the pixels of 1999.</summary>
    private const string HordeFolder = "res://assets/remake/horde/";
    private static readonly (int Worker, int Horde)[] Workers = [(OriginalOreRules.EmptyWorker, OriginalOreRules.HordeEmptyWorker), (OriginalOreRules.OreWorker, OriginalOreRules.HordeOreWorker), (OriginalOreRules.TimberWorker, OriginalOreRules.HordeTimberWorker)];
    private static readonly Dictionary<int, Sheet?> Horde = [];
    /// <summary>Their frames for <see cref="SkirmishMain.ExtraFrames"/>: the numbers are those of the horde's templates, the order is that of the ordinary worker.</summary>
    public static IEnumerable<BattleFrame> HordeFrames(IReadOnlyList<BattleFrame> frames)
    {
        var armies = GameData.Read<TemplatesData>("res://assets/imported/templates.json").Armies; int First(string file, int index) => BitConverter.ToUInt16(Convert.FromHexString(armies[file].Templates[index].RawRecordHex), 0x48);
        return from pair in Workers let move = First("ARMY__01.DAT", pair.Horde) - First("ARMY__02.DAT", pair.Worker)
            from f in frames where f.TemplateFile == "ARMY__02.DAT" && f.TemplateIndex == pair.Worker select new BattleFrame { TemplateFile = "ARMY__01.DAT", TemplateIndex = pair.Horde, Frame = f.Frame + move, X = f.X, Y = f.Y, Width = f.Width, Height = f.Height, TeamSlot = f.TeamSlot, Page = f.Page };
    }
    private static Sheet? Shown(BattleFrame frame)
    {
        if (frame.TemplateFile == LegendModels.File) return Legend(frame.TemplateIndex);   // 31.12: the legends' models, with or without the enlarged pictures
        if (RemakeSettings.Hd) return Find(frame.TemplateFile, frame.TemplateIndex); if (frame.TemplateFile != "ARMY__01.DAT" || !Workers.Any(w => w.Horde == frame.TemplateIndex)) return null;
        if (!Horde.TryGetValue(frame.TemplateIndex, out var sheet)) Horde[frame.TemplateIndex] = sheet = Load(frame.TemplateFile, frame.TemplateIndex, true); return sheet;
    }
    private static readonly Dictionary<int, Sheet?> Legends = [];
    private static Sheet? Legend(int key)
    {
        if (!Legends.TryGetValue(key, out var sheet)) Legends[key] = sheet = LoadFrom(LegendModels.Folder, LegendModels.File, key);
        return sheet;
    }
    /// <summary>A frame of a legend's sheet in the points of the sheet, for its portrait.</summary>
    public static (Texture2D Sheet, Rect2 Region)? LegendRegion(int key, int frame) => Legend(key) is { } sheet && sheet.Frames.TryGetValue(frame, out var f) ? (sheet.Body, new Rect2(f[0] * sheet.Scale, f[1] * sheet.Scale, f[2] * sheet.Scale, f[3] * sheet.Scale)) : null;
    private static Sheet? Find(string file, int template)
    {
        if (!Sheets.TryGetValue((file, template), out var sheet)) Sheets[(file, template)] = sheet = Load(file, template);
        return sheet;
    }

    /// <summary>The enlarged picture of a frame and where it goes; null when there is none.</summary>
    public (Texture2D Sheet, Rect2 Place, Rect2 Region)? Look(BattleFrame frame, Vector2 at)
    {
        if (Shown(frame) is not { } sheet || !sheet.Frames.TryGetValue(frame.Frame, out var f)) return null;
        // one original pixel more on every side: the smooth edge reaches out of the hard one
        var place = new Rect2(at + new Vector2(f[4] - 1, f[5] - 1), new Vector2(f[2] + 2, f[3] + 2)); return (sheet.Body, place, new Rect2((f[0] - 1) * sheet.Scale, (f[1] - 1) * sheet.Scale, place.Size * sheet.Scale));
    }
    public bool Frame(CanvasItem on, BattleFrame frame, Vector2 at, int colours)
    {
        if (!FrameQuads(frame, at, colours, out var body, out var cloth, out var clothColor, out var place, out var region)) return false;
        on.DrawTextureRectRegion(body, place, region);
        if (cloth != null) on.DrawTextureRectRegion(cloth, place, region, clothColor);
        return true;
    }
    private readonly record struct CachedQuad(bool Found, Rid BodyRid, Rid ClothRid, float OffX, float OffY, float W, float H, Rect2 Region);
    private readonly Dictionary<BattleFrame, CachedQuad> _hdCache = new(ReferenceEqualityComparer.Instance);
    private readonly Dictionary<BattleFrame, CachedQuad> _pixelCache = new(ReferenceEqualityComparer.Instance);
    public bool FrameQuadRids(BattleFrame frame, Vector2 at, int colours, out Rid bodyRid, out Rid clothRid, out Color clothColor, out Rect2 place, out Rect2 region)   // G195
    {
        var cache = RemakeSettings.Hd ? _hdCache : _pixelCache;
        if (!cache.TryGetValue(frame, out var c))
        {
            if (Shown(frame) is { } sheet && sheet.Frames.TryGetValue(frame.Frame, out var f))
            {
                float w = f[2] + 2, h = f[3] + 2;
                c = new CachedQuad(true, sheet.Body.GetRid(), sheet.Cloth != null ? sheet.Cloth.GetRid() : default, f[4] - 1, f[5] - 1, w, h,
                    new Rect2((f[0] - 1) * sheet.Scale, (f[1] - 1) * sheet.Scale, w * sheet.Scale, h * sheet.Scale));
            }
            else c = default;
            cache[frame] = c;
        }
        if (!c.Found) { bodyRid = default; clothRid = default; clothColor = Colors.White; place = default; region = default; return false; }
        bodyRid = c.BodyRid;
        clothRid = c.ClothRid;
        clothColor = clothRid.IsValid ? Cloths.GetValueOrDefault(colours, Cloths[2]) : Colors.White;
        place = new Rect2(at.X + c.OffX, at.Y + c.OffY, c.W, c.H);
        region = c.Region;
        return true;
    }
    public bool FrameQuads(BattleFrame frame, Vector2 at, int colours, out Texture2D body, out Texture2D? cloth, out Color clothColor, out Rect2 place, out Rect2 region)   // G195
    {
        if (Shown(frame) is not { } sheet || !sheet.Frames.TryGetValue(frame.Frame, out var f))
        { body = null!; cloth = null; clothColor = Colors.White; place = default; region = default; return false; }
        body = sheet.Body;
        cloth = sheet.Cloth;
        clothColor = cloth != null ? Cloths.GetValueOrDefault(colours, Cloths[2]) : Colors.White;
        place = new Rect2(at + new Vector2(f[4] - 1, f[5] - 1), new Vector2(f[2] + 2, f[3] + 2));
        region = new Rect2((f[0] - 1) * sheet.Scale, (f[1] - 1) * sheet.Scale, place.Size * sheet.Scale);
        return true;
    }
    private static readonly Dictionary<int, Texture2D?> Roofs = [];
    /// <summary>The shingled roof of a building of the ARMY__02 (tools/make_roofs.py) over its picture, in the colour of the level; also over the pixels of 1999.</summary>
    public static void Roof(CanvasItem on, int template, int frame, Vector2 at, Color tint)
    {
        if (!Roofs.TryGetValue(template, out var roof)) Roofs[template] = roof = Picture($"{Folder}ARMY__02_DAT_{template}-roof.webp");
        if (roof == null || Find("ARMY__02.DAT", template) is not { } sheet || !sheet.Frames.TryGetValue(frame, out var f)) return;
        on.DrawTextureRectRegion(roof, new Rect2(at + new Vector2(f[4], f[5]), new Vector2(f[2], f[3])), new Rect2(f[0] * sheet.Scale, f[1] * sheet.Scale, f[2] * sheet.Scale, f[3] * sheet.Scale), tint);
    }
    /// <summary>The ground of a map (tools/hd_terrain.py): 32 cells of 136 pixels in a row, the tile of 128 in the middle of each.</summary>
    private Texture2D? _ground; private int _groundOf;
    public bool Tile(CanvasItem on, int tile, Vector2 at)
    {
        if (!TileQuad(tile, at, out var sheet, out var place, out var region)) return false;
        on.DrawTextureRectRegion(sheet, place, region); return true;
    }
    public bool TileQuad(int tile, Vector2 at, out Texture2D sheet, out Rect2 place, out Rect2 region)   // G195
    {
        if (!RemakeSettings.Hd) { sheet = null!; place = default; region = default; return false; }
        if (_groundOf != MapAssets.Current) { _groundOf = MapAssets.Current; _ground = Picture($"{Folder}terrain_{_groundOf:00}.webp"); }
        if (_ground == null) { sheet = null!; place = default; region = default; return false; }
        sheet = _ground; place = new Rect2(at, new Vector2(32, 32)); region = new Rect2((tile & 31) * 136 + 4, (tile >> 5) * 136 + 4, 128, 128); return true;
    }
}
