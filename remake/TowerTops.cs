using Godot;
namespace Northwind.Remake;

/// <summary>The pictures of the towers of the remake over the map: the machines without wheels, the scout under a raised roof with a nest on it (remake/art/tower_tops.png and tower_scout.png, made by tools/render_tower_tops.py; the scout is the archer of the original).
/// The port asks for them through <see cref="SkirmishMain.TowerLook"/>.</summary>
public static class TowerTops
{
    private const int Open = 1615, Whole = 1616, Worn = 1620, Cell = 64;   // the last picture of the building before the roof; the standing tower and its damaged states
    private static Texture2D? _sheet, _scout;
    public static Texture2D Sheet => _sheet ??= GD.Load<Texture2D>("res://remake/art/tower_tops.png");
    public static Texture2D Scout => _scout ??= GD.Load<Texture2D>("res://remake/art/tower_scout.png");
    public static Rect2 Region(int row, int column) => new(column * Cell, row * Cell, Cell, Cell);
    /// <summary>The first row of a machine.</summary>
    public static int Row(TowerKind kind) => kind == TowerKind.Ballista ? 8 : 0;

    /// <summary>The frame of the tower itself: the deck is open, the roof of the scout is a part of <see cref="Scout"/>.</summary>
    public static int Frame(SkirmishActor tower) => tower.TowerKind != TowerKind.Plain && tower.Frame is >= Whole and <= Worn ? Open : tower.Frame;

    public static void Draw(SkirmishMain game, SkirmishActor tower)
    {
        if (tower.Frame is < Whole or > Worn) return;
        // The drum of a machine stands on the deck; the pivot of a cell is at (32, 44).
        void Put(int row, int column, Vector2 at) => game.DrawTextureRectRegion(Sheet, new Rect2(tower.Position + at - new Vector2(32, 44), new Vector2(Cell, Cell)), Region(row, column));
        if (tower.TowerKind != TowerKind.Scout)
        {
            int loading = tower.Record[0x24], full = 60;   // +24 counts from 0 after a shot
            Put(Row(tower.TowerKind) + tower.TowerFacing, loading >= full ? 0 : loading < 3 ? 1 : loading < 9 ? 2 : 3 + (loading - 9) * 7 / (full - 9), new(-2, -23)); return;
        }
        // The scout stands on the deck; the front walls, the posts and the raised roof with the nest lie over him. The tower's frame is 64x95.
        game.DrawUnitFrame("ARMY__02.DAT", 1, 591 + (int)(game.Battle.Elapsed / 2.5) % 8 * 10, tower.Position + new Vector2(-3, -13), tower.Record[3], new Rect2(0, 0, 62, 56));
        game.DrawTexture(Scout, tower.Position - new Vector2(32, 47 + 21));
    }
}
