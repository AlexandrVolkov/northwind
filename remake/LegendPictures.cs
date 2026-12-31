using System.Text.Json;
namespace Northwind.Remake;

// C167: ARMY05's bear frame is only a text label, not usable art. The remake
// shows Leshy in the existing enchanted warrior's guise; mechanics stay native bear.
public static class LegendPictures
{
    private static readonly JsonDocument Data = GameData.Read<JsonDocument>("res://data/remake_legend_pictures.json");
    public static (int Army, int Template)? Portrait(SkirmishActor actor)
    {
        var root = Data.RootElement;
        return actor.Source.TemplateFile == root.GetProperty("file").GetString() && actor.Source.TemplateIndex == root.GetProperty("template").GetInt32()
            ? (int.Parse(root.GetProperty("picture_file").GetString()!.AsSpan(6, 2)), root.GetProperty("picture_template").GetInt32()) : null;
    }
    public static IEnumerable<BattleFrame> Frames(IReadOnlyList<BattleFrame> frames)
    {
        foreach (var frame in HdPictures.HordeFrames(frames)) yield return frame;
        var aliases = new List<BattleFrame>();
        var root = Data.RootElement;
        string file = root.GetProperty("file").GetString()!, source = root.GetProperty("picture_file").GetString()!;
        int template = root.GetProperty("template").GetInt32(), picture = root.GetProperty("picture_template").GetInt32();
        var available = frames.Where(f => f.TemplateFile == source && f.TemplateIndex == picture).ToDictionary(f => f.Frame);
        foreach (var alias in root.GetProperty("frames").EnumerateArray())
        {
            var f = available[alias[1].GetInt32()];
            var made = new BattleFrame { TemplateFile = file, TemplateIndex = template, Frame = alias[0].GetInt32(),
                Page = f.Page, X = f.X, Y = f.Y, Width = f.Width, Height = f.Height, TeamSlot = f.TeamSlot };
            yield return made; aliases.Add(made);
        }
        foreach (var frame in LegendModels.Frames([.. frames, .. aliases])) yield return frame;   // 31.12: the legends' own models
    }
}
