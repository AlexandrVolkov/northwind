using Godot;
namespace Northwind;

public sealed partial class Skirmish
{
    /// <summary>The units keep together on the way from now on, or go each at his own pace again. Not in the original: the port never calls it.</summary>
    public bool WalkTogether(IEnumerable<uint> ids, bool on)
    {
        var units = ids.Select(Find).OfType<SkirmishActor>().Where(a => a is { Team: 0, Alive: true, Structure: false, Worker: false }).ToList(); if (!Rules.PaceTogether || units.Count == 0 || on && units.Count < 2) return false;
        LogOrder("Together", [.. units.Select(a => a.Id)], on ? 1 : 0); uint first = units.Min(a => a.Id); foreach (var a in units) a.Together = on ? first : 0; return true;
    }
    /// <summary>The speed of a unit on the ground he stands on, in quarters of a pixel (7165).</summary>
    public int SpeedOf(SkirmishActor a) { byte type = TerrainByte(a.Cell), speed = a.Parameters[0x58 + (type & 7)]; return Math.Max(0, ((speed & 0x80) == 0 ? speed - (type >> 4) : speed) & 0x3f) + (a.Record[0x16] >> 5); }
    /// <summary>«Идти» leaves a target standing (docs/march-in-battle.md), so a target alone is no fight: he goes for the enemy when his way ends beside him.</summary>
    private bool Fights(SkirmishActor a) => a.Target != 0 && a.Goal is { } goal && Find(a.Target) is { Alive: true } foe && Math.Max(Math.Abs(foe.Cell.X - goal.X), Math.Abs(foe.Cell.Y - goal.Y)) <= 1 + foe.Parameters[3] / 2;
    /// <summary>The pace of the slowest of the squad that is still on the way; 0: the unit goes at his own. A unit in a fight waits for nobody.</summary>
    private byte PaceOf(SkirmishActor unit)
    {
        if (unit.Together == 0 || unit.Goal == null || Fights(unit)) return 0; int least = 0x3f;
        foreach (var a in Actors) if (a.Together == unit.Together && a is { Alive: true, Goal: not null } && !Fights(a) && SpeedOf(a) is > 0 and var speed && speed < least) least = speed;
        return (byte)least;
    }
}
