using System.Buffers.Binary;
using Godot;
namespace Northwind;

/// <summary>A place where a building of the settlement <see cref="Slot"/> was knocked down before it was finished: where, when (<see cref="Skirmish.Elapsed"/>), how many times, and the enemy who stood nearest to it (0: nobody was seen).</summary>
internal sealed class LostSite
{
    public int Slot, Times;
    public Vector2I Cell;
    public double At;
    public uint By;
}

/// <summary>NOT the original, never on in the port (docs/remake.md, asked for by the user, 27.12): a settlement of the strong AI (<see cref="SkirmishRules.AiLevel"/>) whose unfinished building is knocked down does not begin another one on
/// the same ground again and again. It sends men after the one who did it, and builds somewhere else until he is dead or some time has passed.</summary>
public sealed partial class Skirmish
{
    /// <summary>An order of the journal and no rule of the battle, so that a mission begun before it gets it too.</summary>
    [field: ImageDefault] public bool WarySites { get; private set; }
    public void TakeWarySites() { if (WarySites) return; LogOrder("WarySites", null); WarySites = true; }
    [field: ImageDefault(Empty = true)] internal List<LostSite> LostSites { get; } = [];

    /// <summary>Cells round a lost site where nothing is begun, and how far from it the enemy who did it is looked for (a catapult throws some twelve cells).</summary>
    private const int LostGround = 8, CulpritReach = 14;
    /// <summary>Seconds the ground is left alone after the first loss (twice as long after every next one, four times at the most), and the least of them when the enemy has fallen.</summary>
    private const double LostPause = 180, LostLeast = 30;
    private static int Apart(Vector2I a, Vector2I b) => Math.Max(Math.Abs(a.X - b.X), Math.Abs(a.Y - b.Y));
    private IEnumerable<SkirmishActor> ArmedFoes(int slot, Vector2I cell) => Actors.Where(a => a is { Alive: true, Removed: false, Worker: false, Scenery: false } && (!a.Structure || a.Index02 == TowerIndex && a.ConstructionRemaining <= 0) &&
        a.Record[3] < Diplomacy.Count && Diplomacy.AtWar(slot, a.Record[3]) && Apart(a.Cell, cell) <= CulpritReach);

    /// <summary>A building of an AI has been knocked down (not pulled down by its owner).</summary>
    private void SiteFell(SkirmishActor site)
    {
        int slot = site.Record[3];
        if (!WarySites || Level == 0 || slot == Rules.PlayerSlot && !PlayerLed || !site.Structure || site.ConstructionRemaining <= 0 || slot >= _aiBlocks.Length) return;
        LostSites.RemoveAll(l => Elapsed - l.At > 8 * LostPause);
        var lost = LostSites.Find(l => l.Slot == slot && Apart(l.Cell, site.Cell) <= LostGround);
        if (lost == null) LostSites.Add(lost = new LostSite { Slot = slot, Cell = site.Cell, Times = 1 });
        else if (Elapsed - lost.At > 10) lost.Times++;   // the segments of one fence fall together
        lost.At = Elapsed;
        if (ArmedFoes(slot, site.Cell).OrderBy(a => a.Position.DistanceSquaredTo(site.Position)).ThenBy(a => a.Id).FirstOrDefault() is not { } foe) return;
        lost.By = foe.Id;
    }
    /// <summary>How long and how far from the lost site the one who did it is followed, and the cells round him where his friends count.</summary>
    private const double HuntTime = 120; private const int HuntReach = 30, HuntSight = 14;
    /// <summary>The soldiers go after the one who knocks the buildings down, twice as many as stand with him; fewer than he has with him are not sent to die. The planner of the original would only take men who are in no squad, and
    /// with every guard in one it never found any: these are taken out of theirs like the men of a wave (<see cref="SkirmishActor.Detached"/>) and go back to it afterwards.</summary>
    private void Hunt(int slot)
    {
        if (!WarySites || ((_globalTick + slot * 16) & 31) != 0) return;
        var prey = new HashSet<uint>();
        foreach (var l in LostSites)
        {
            if (l.Slot != slot || l.By == 0 || Elapsed - l.At > HuntTime || prey.Contains(l.By) || Find(l.By) is not { Alive: true } foe || foe.Record[3] >= Diplomacy.Count || !Diplomacy.AtWar(slot, foe.Record[3]) || Apart(foe.Cell, l.Cell) > HuntReach || Overlooked((byte)slot, null, foe)) continue;
            int with = Math.Max(1, ArmedFoes(slot, foe.Cell).Where(a => Apart(a.Cell, foe.Cell) <= 8).Sum(a => a.Structure ? 3 : 1));
            var men = Actors.Where(a => a.Hunting == foe.Id && a.Alive && a.Record[3] == slot).ToList(); int wanted = 2 * with + 1 - men.Count;
            if (wanted > 0)
            {
                var free = Actors.Where(a => a is { Alive: true, Structure: false, Worker: false, Detached: false, Scenery: false } && a.Record[3] == slot && Loyal(a) && a.Parameters[3] > 0 && Apart(a.Cell, foe.Cell) <= 2 * HuntReach)
                    .OrderBy(a => a.Position.DistanceSquaredTo(foe.Position)).ThenBy(a => a.Id).Take(wanted).ToList();
                if (men.Count + free.Count > with) foreach (var man in free) { man.Detached = true; man.Hunting = foe.Id; man.Record[0x1b] = 0; men.Add(man); }
            }
            if (men.Count == 0) continue; prey.Add(foe.Id);
            foreach (var man in men)
            {
                if (Find(man.Target) is { Alive: true }) continue;
                if (Apart(man.Cell, foe.Cell) <= HuntSight) { man.Target = foe.Id; man.Goal = null; man.Route.Clear(); man.ReplanTimer = 0; }
                else if (!man.Stepping && (man.Goal == null || man.Route.Count == 0)) { man.Target = 0; OrderMove(man, foe.Cell, 3); }
            }
        }
        foreach (var man in Actors) if (man.Hunting != 0 && man.Record[3] == slot && !prey.Contains(man.Hunting)) { man.Hunting = 0; man.Detached = false; man.Target = 0; man.Goal = null; man.Route.Clear(); }
    }
    private bool LostGroundAt(int slot, Vector2I cell)
    {
        foreach (var l in LostSites)
        {
            if (l.Slot != slot || Apart(l.Cell, cell) > LostGround) continue; double since = Elapsed - l.At;
            if (since >= LostPause * Math.Min(4, 1 << Math.Min(2, l.Times - 1))) continue;
            if (since >= LostLeast && l.By != 0 && Find(l.By) is not { Alive: true } && !ArmedFoes(slot, l.Cell).Any()) continue;
            return true;
        }
        return false;
    }
    /// <summary>What the strong AI asks of a place besides the rules of the original: the doors stay free (<see cref="LeavesDoors"/>) and nobody has just knocked a building down there.</summary>
    private bool GoodGround(byte[] parameters, int slot, Vector2I cell) => (!OpenDoors || LeavesDoors(parameters, slot, cell)) && (LostSites.Count == 0 || !LostGroundAt(slot, cell)) && Roomy(parameters, slot, cell);
}
