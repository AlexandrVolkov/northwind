using System.Text.Json;
using Godot;
namespace Northwind.Remake;

/// <summary>31.12 (Alexandr: «интересно создать именно новых юнитов, уникальных… попробуй сам сделать 3д модели»): the local legends drawn by models of their own,
/// the bear (Полевик), the centaur bogatyr (Святогор) and the Leshy, made and filmed by tests/LegendModelRender.cs and packed by tools/legend_model_sheets.py
/// (assets/remake/legends). Only the pictures change: the frame of a legend is the frame of its base template as before (data/remake_legend_models.json), looked up
/// in the sheet of its model under the file name «LEGENDS.DAT» and the key of the legend. Knights, swordsmen and bears of the map keep theirs.</summary>
public static class LegendModels
{
    public const string File = "LEGENDS.DAT";
    public const string Folder = "res://assets/remake/legends/";
    private static readonly JsonDocument Plan = GameData.Read<JsonDocument>("res://data/remake_legend_models.json");
    private static readonly Dictionary<string, int> Keys = Plan.RootElement.GetProperty("legends").EnumerateArray()
        .Where(l => ResourceLoader.Exists($"{Folder}{File.Replace('.', '_')}_{l.GetProperty("key").GetInt32()}.webp"))
        .ToDictionary(l => l.GetProperty("name").GetString()!, l => l.GetProperty("key").GetInt32());
    /// <summary>For <see cref="SkirmishMain.LookOf"/>: a legend of the map with a model is drawn from its sheet.</summary>
    public static (string File, int Template)? Look(Skirmish battle, SkirmishActor actor)
        => actor.LegendName is { } name && Keys.TryGetValue(name, out int key) && battle.IsLocalLegend(actor) ? (File, key) : null;
    /// <summary>The frames of the models for <see cref="SkirmishMain.ExtraFrames"/>: each a copy of the frame of the base that the legend was drawn with,
    /// so that without its sheet the old picture stays.</summary>
    public static IEnumerable<BattleFrame> Frames(IReadOnlyList<BattleFrame> known)
    {
        var at = new Dictionary<(string, int, int), BattleFrame>(); foreach (var f in known) at.TryAdd((f.TemplateFile, f.TemplateIndex, f.Frame), f);
        foreach (var legend in Plan.RootElement.GetProperty("legends").EnumerateArray())
        {
            string file = legend.GetProperty("file").GetString()!; int template = legend.GetProperty("template").GetInt32(), key = legend.GetProperty("key").GetInt32();
            foreach (var f in legend.GetProperty("frames").EnumerateArray())
                if (at.TryGetValue((file, template, f[0].GetInt32()), out var b))
                    yield return new BattleFrame { TemplateFile = File, TemplateIndex = key, Frame = b.Frame, Page = b.Page, X = b.X, Y = b.Y, Width = b.Width, Height = b.Height, TeamSlot = -1 };
        }
    }
    /// <summary>The portrait of a legend: its model as it stands facing the viewer, cut to the place.</summary>
    public static (Texture2D Sheet, Rect2 Region)? Portrait(SkirmishActor actor)
    {
        if (actor.LegendName is not { } name || !Keys.TryGetValue(name, out int key)) return null;
        var legend = Plan.RootElement.GetProperty("legends").EnumerateArray().First(l => l.GetProperty("key").GetInt32() == key);
        int frame = legend.GetProperty("frames").EnumerateArray().First(f => f[1].GetString() == "walk" && f[2].GetString() == "S")[0].GetInt32();
        return HdPictures.LegendRegion(key, frame);
    }
}
