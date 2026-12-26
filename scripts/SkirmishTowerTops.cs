using Godot;
namespace Northwind;

/// <summary>The pictures of the towers with a machine or a scout (<see cref="SkirmishRules.TowerKinds"/>, off in the port): the frame of the tower without its straw roof and the frames of the catapult, the ballista or the archer on it.</summary>
public sealed partial class SkirmishMain
{
    private const int TowerOpen = 1615, TowerWhole = 1616, TowerWorn = 1620;   // the last picture of the building before the roof; the standing tower and its damaged states
    private static int TowerFrame(SkirmishActor actor) => actor.TowerKind != TowerKind.Plain && actor.Frame is >= TowerWhole and <= TowerWorn ? TowerOpen : actor.Frame;
    private void DrawTowerTop(SkirmishActor actor)
    {
        if (actor.TowerKind == TowerKind.Plain || actor.Frame is < TowerWhole or > TowerWorn) return;
        int first = actor.TowerKind switch { TowerKind.Catapult => 1746, TowerKind.Ballista => 2868, _ => 591 };
        // The frames of a machine: 8 directions of 10 to go with, then 8 of 9 to shoot with; +24 counts from 0 after a shot. The scout looks around.
        int number = actor.TowerKind == TowerKind.Scout ? first + (int)(Battle.Elapsed / 2.5) % 8 * 10
            : actor.Record[0x24] < 27 && Battle.Elapsed > 2 ? first + 80 + actor.TowerFacing * 9 + actor.Record[0x24] / 3 : first + actor.TowerFacing * 10;
        if (!_frames.TryGetValue(("ARMY__02.DAT", Skirmish.TowerTop(actor.TowerKind), number), out var frame)) return;
        float scale = actor.TowerKind == TowerKind.Scout ? .9f : .72f; var size = new Vector2(frame.Width, frame.Height) * scale;
        var at = new Rect2(actor.Position + new Vector2(-1, actor.TowerKind == TowerKind.Scout ? -36 : -24) - size / 2, size);
        if (frame.TeamSlot >= 0 && _teamSheets.TryGetValue(Battle.ColorTable(actor.Record[3]), out var sheet))
            DrawTextureRectRegion(sheet, at, new Rect2(frame.TeamSlot % 64 * 64, frame.TeamSlot / 64 * 64, frame.Width, frame.Height));
        else DrawTextureRectRegion(_sprites, at, new Rect2(frame.X, frame.Y, frame.Width, frame.Height));
    }
}
