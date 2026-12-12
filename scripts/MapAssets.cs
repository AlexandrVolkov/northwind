namespace Northwind;

/// <summary>The files of the maps of the campaign (docs/campaign-plan.md): the first map lies in <c>assets/imported</c> (as before), the others in <c>assets/imported/maps/NN</c> with their own
/// <c>map.json</c>, <c>scenario.json</c>, <c>terrain.png</c>, <c>terrain_colors.json</c>, <c>minimap.png</c>; the templates, the frames of the units and the interface are the same for all maps.</summary>
public static class MapAssets
{
    /// <summary>The number of the map the skirmish plays on (MAP_n.MAP of the image).</summary>
    public static int Current { get; set; } = 1;
    public static string Dir(int map) => map == 1 ? "res://assets/imported" : $"res://assets/imported/maps/{map:00}";
    public static string Path(string file) => Dir(Current) + "/" + file;
    public static bool Exists(int map) => Godot.FileAccess.FileExists(Dir(map) + "/map.json") && Godot.FileAccess.FileExists(Dir(map) + "/scenario.json");
    /// <summary>The numbers of the maps the files of which are in the project.</summary>
    public static IEnumerable<int> Available() => new[] { 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 21, 22 }.Where(Exists);
}
