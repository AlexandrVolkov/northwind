using Godot;
namespace Northwind.Remake;

/// <summary>The autosave of the remake: every five minutes of the game, the last three are kept, so F8 goes back by up to 5, 10 or 15 minutes.
/// Beside them six places the player fills himself. The files are saves of the port in the folder of the remake, each with a picture of the map.</summary>
public sealed class ReturnPoints(SkirmishMain game)
{
    public const int Count = 3, Places = 6; public const double Every = 300;
    /// <summary>A save of the window F8; an empty place of the player has no title.</summary>
    public sealed record Point(string Path, string Title, TimeSpan Age, bool Own, Texture2D? Picture) { public bool Empty => Title == ""; }
    private Skirmish? _battle; private double _last;
    public static string PathOf(int number) => SkirmishMain.SlotFile($"return{number}");
    public static string PlaceOf(int number) => SkirmishMain.SlotFile($"place{number}");
    private static string PictureOf(string path) => path + ".jpg";
    /// <summary>The map as it is on the screen now, small, without the panel; nothing without a screen.</summary>
    public Image? Look()
    {
        if (DisplayServer.GetName() == "headless") return null;
        var shot = game.GetViewport().GetTexture().GetImage(); if (shot == null || shot.IsEmpty()) return null;
        int w = shot.GetWidth(), h = shot.GetHeight(), top = h * 5 / 100, high = h * 66 / 100, wide = Math.Min(w, high * 16 / 9);
        var part = shot.GetRegion(new Rect2I((w - wide) / 2, top, wide, high)); part.Resize(320, 180, Image.Interpolation.Bilinear); return part;
    }
    private static void Keep(string path, Image? look) { if (look != null) look.SaveJpg(PictureOf(path), .85f); else System.IO.File.Delete(PictureOf(path)); }

    /// <summary>A new campaign in the slot starts without the autosaves of the old one, as those of the port. What the player has saved himself is only put aside («old_…»): F9 and the window F8 must not lead into the old campaign, but nothing of his is deleted.</summary>
    public static void Clear()
    {
        foreach (string path in Enumerable.Range(1, Places).Select(PlaceOf).Append(SkirmishMain.SavePath)) Shift(path, System.IO.Path.Combine(System.IO.Path.GetDirectoryName(path)!, "old_" + System.IO.Path.GetFileName(path)));
        for (int k = 0; k <= Count; k++) { System.IO.File.Delete(PathOf(k)); System.IO.File.Delete(PictureOf(PathOf(k))); }
    }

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
        Keep(fresh, Look()); for (int k = Count; k > 1; k--) Shift(PathOf(k - 1), PathOf(k));
        Shift(fresh, PathOf(1));
    }
    private static void Shift(string from, string to)
    {
        if (System.IO.File.Exists(from)) System.IO.File.Move(from, to, true); else return;
        if (System.IO.File.Exists(PictureOf(from))) System.IO.File.Move(PictureOf(from), PictureOf(to), true); else System.IO.File.Delete(PictureOf(to));
    }
    /// <summary>The player's own save into a place 1…6. Written beside the old one first, so a full disk does not take that away.</summary>
    public bool SaveTo(int number, Image? look)
    {
        string path = PlaceOf(number), fresh = PlaceOf(0); if (!game.SaveGame(fresh, "Место")) return false;
        Keep(fresh, look); Shift(fresh, path); return true;
    }
    private static Point? Read(string path, bool own)
    {
        if (!System.IO.File.Exists(path)) return null;
        try
        {
            string title = Named(SkirmishSave.Read(path).Title); Texture2D? picture = null;
            if (System.IO.File.Exists(PictureOf(path))) { var image = new Image(); if (image.LoadJpgFromBuffer(System.IO.File.ReadAllBytes(PictureOf(path))) == Error.Ok) picture = ImageTexture.CreateFromImage(image); }
            return new(path, title, DateTime.UtcNow - System.IO.File.GetLastWriteTimeUtc(path), own, picture);
        }
        catch (Exception e) when (e is System.IO.IOException or System.IO.InvalidDataException or UnauthorizedAccessException) { return new(path, "Файл не читается", default, own, null); }
    }
    /// <summary>The autosaves, the newest first.</summary>
    public List<Point> List() => Enumerable.Range(1, Count).Select(k => Read(PathOf(k), false)).OfType<Point>().ToList();
    /// <summary>The six places of the player, the empty ones too.</summary>
    public List<Point> Own() => Enumerable.Range(1, Places).Select(k => Read(PlaceOf(k), true) ?? new Point(PlaceOf(k), "", default, true, null)).ToList();
    /// <summary>«Олег к.1 18:45 авто» of the port in words.</summary>
    public static string Named(string title) => System.Text.RegularExpressions.Regex.Replace(title, @"^(.*) к\.(\d+) (\S+).*$", "$1, карта $2, $3");
    public bool Load(Point point) => game.LoadGame(point.Path);
}
