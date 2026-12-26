using Godot;
namespace Northwind.Remake;

/// <summary>The autosave of the remake: every five minutes of the game, the last three are kept, so F8 goes back by up to 5, 10 or 15 minutes. The files are saves of the port in the folder of the remake.</summary>
public sealed class ReturnPoints(SkirmishMain game)
{
    public const int Count = 3; public const double Every = 300;
    public sealed record Point(string Path, string Title, TimeSpan Age);
    private Skirmish? _battle; private double _last;
    public static string PathOf(int number) => SkirmishMain.SlotFile($"return{number}");

    /// <summary>A new campaign in the slot starts without the autosaves of the old one, as those of the port.</summary>
    public static void Clear() { for (int k = 0; k <= Count; k++) System.IO.File.Delete(PathOf(k)); }

    /// <summary>Saves when the time has come; true when it did.</summary>
    public bool Tick()
    {
        var b = game.Battle; if (_battle != b) { _battle = b; _last = b.Elapsed; }
        if (b.Elapsed - _last < Every || b.Outcome != "" || !b.HasPlayer || !b.Hero.Alive) return false;
        Save(); return true;
    }
    public void Save()
    {
        _battle = game.Battle; _last = _battle.Elapsed; string fresh = PathOf(0); game.SaveGame(fresh, "Автосохранение");
        if (!System.IO.File.Exists(fresh)) return;   // the old ones stay when the disk is full
        for (int k = Count; k > 1; k--) if (System.IO.File.Exists(PathOf(k - 1))) System.IO.File.Move(PathOf(k - 1), PathOf(k), true);
        System.IO.File.Move(fresh, PathOf(1), true);
    }
    /// <summary>The kept ones, the newest first.</summary>
    public List<Point> List()
    {
        var found = new List<Point>();
        for (int k = 1; k <= Count; k++)
        {
            string path = PathOf(k); if (!System.IO.File.Exists(path)) continue;
            try { found.Add(new(path, Named(SkirmishSave.Read(path).Title), DateTime.UtcNow - System.IO.File.GetLastWriteTimeUtc(path))); }
            catch (Exception e) when (e is System.IO.IOException or System.IO.InvalidDataException or UnauthorizedAccessException) { }
        }
        return found;
    }
    /// <summary>«Олег к.1 18:45 авто» of the port in words.</summary>
    public static string Named(string title) => System.Text.RegularExpressions.Regex.Replace(title, @"^(.*) к\.(\d+) (\S+).*$", "$1, карта $2, $3");
    public bool Load(Point point) => game.LoadGame(point.Path);
}
