using System.Text.Json;
using Godot;
namespace Northwind.Remake;

/// <summary>31.12 (Alexandr: «создай новые 3D-модели местных легенд в стиле существующих юнитов игры»): the local legends drawn by models of their own,
/// the giant bear (Полевик), the centaur bogatyr (Святогор) and the walking tree (Леший), made and filmed by tools/legend_models.py and packed by tools/legend_model_sheets.py
/// (assets/remake/legends). Only the pictures change: the frame of a legend is the frame of its base template as before (data/remake_legend_models.json), looked up
/// in the sheet of its model under the file name «LEGENDS.DAT» and the key of the legend. Knights, swordsmen and bears of the map keep theirs.
/// The Leshy's base has no frames of death: the numbers it runs through then are his fall, a sheet («falls» of the plan) for each direction.</summary>
public static class LegendModels
{
    public const string File = "LEGENDS.DAT";
    public const string Folder = "res://assets/remake/legends/";
    private sealed record Model(int Key, string Kind, string Source, int Template, int[] Frames);
    private static readonly Dictionary<string, Model> Models = [];
    private static readonly Dictionary<(string Name, string Direction), Model> Falls = [];
    static LegendModels()
    {
        using var plan = GameData.Read<JsonDocument>("res://data/remake_legend_models.json");
        foreach (string list in new[] { "legends", "falls" })
            foreach (var l in plan.RootElement.GetProperty(list).EnumerateArray())
            {
                var frames = l.GetProperty("frames").EnumerateArray().Select(f => f[0].GetInt32());
                if (l.TryGetProperty("remains", out var remains)) frames = frames.Concat(remains.EnumerateArray().Select(f => f[0].GetInt32()));
                var model = new Model(l.GetProperty("key").GetInt32(), l.GetProperty("model").GetString()!, l.GetProperty("file").GetString()!, l.GetProperty("template").GetInt32(), [.. frames]);
                if (!ResourceLoader.Exists($"{Folder}{File.Replace('.', '_')}_{model.Key}.webp")) continue;
                string name = l.GetProperty("name").GetString()!;
                if (l.TryGetProperty("direction", out var direction)) Falls[(name, direction.GetString()!)] = model; else Models[name] = model;
            }
    }
    /// <summary>For <see cref="SkirmishMain.LookOf"/>: a legend of the map with a model is drawn from its sheet.</summary>
    public static (string File, int Template)? Look(Skirmish battle, SkirmishActor actor)
    {
        if (actor.LegendName is not { } name || !Models.TryGetValue(name, out var model) || !battle.IsLocalLegend(actor)) return null;
        return actor.Dying && Falls.TryGetValue((name, "NESW"[(actor.Record[0x25] & 7) >> 1].ToString()), out var fall) ? (File, fall.Key) : (File, model.Key);
    }
    /// <summary>For <see cref="SkirmishMain.OverTreesOf"/> (31.12, Alexandr: «Да, показывать»): the Leshy, himself a tree, stands over the trees of his forest; the other legends hide in it as everybody.</summary>
    public static bool OverTrees(Skirmish battle, SkirmishActor actor) => actor.LegendName is { } name && Models.TryGetValue(name, out var model) && model.Kind == "leshy" && battle.IsLocalLegend(actor);
    /// <summary>For <see cref="SkirmishMain.CorpseLookOf"/>: the corpse of a legend keeps its last frame and decays in the frames of its army, here those of its own model.</summary>
    public static (string File, int Template)? CorpseLook(Skirmish battle, byte[] corpse)
    {
        if (!battle.IsLegendNation(corpse[2]) || corpse[0] != OriginalCorpseRules.Corpse) return null;
        string army = battle.ArmyFileName(corpse[1]);
        foreach (var site in battle.LocalLegends) if (site.File == army && Models.TryGetValue(site.Name, out var model)) return (File, model.Key);
        return null;
    }
    /// <summary>The frames of the models for <see cref="SkirmishMain.ExtraFrames"/>, each with the size of the frame of the base that the legend was drawn with (62 × 62),
    /// so that without its sheet the old picture stays.</summary>
    public static IEnumerable<BattleFrame> Frames(IReadOnlyList<BattleFrame> known)
    {
        var at = new Dictionary<(string, int, int), BattleFrame>(); foreach (var f in known) at.TryAdd((f.TemplateFile, f.TemplateIndex, f.Frame), f);
        foreach (var model in Models.Values.Concat(Falls.Values))
        {
            var first = known.FirstOrDefault(f => f.TemplateFile == model.Source && f.TemplateIndex == model.Template); if (first == null) continue;
            foreach (int frame in model.Frames)
            {
                var b = at.GetValueOrDefault((model.Source, model.Template, frame), first);
                yield return new BattleFrame { TemplateFile = File, TemplateIndex = model.Key, Frame = frame, Page = b.Page, X = b.X, Y = b.Y, Width = b.Width, Height = b.Height, TeamSlot = -1 };
            }
        }
    }
    private static readonly Dictionary<string, Texture2D?> Portraits = [];
    /// <summary>The portrait of a legend: its model close by, before a wall of stone as the units have theirs.</summary>
    public static Texture2D? Portrait(SkirmishActor actor)
    {
        if (actor.LegendName is not { } name || !Models.TryGetValue(name, out var model)) return null;
        if (!Portraits.TryGetValue(name, out var picture)) { string path = $"{Folder}{model.Kind}_portrait.webp"; Portraits[name] = picture = ResourceLoader.Exists(path) ? GD.Load<Texture2D>(path) : null; }
        return picture;
    }
}
