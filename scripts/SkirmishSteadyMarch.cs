using Godot;
namespace Northwind;

public sealed partial class SkirmishActor
{
    /// <summary>01.01.2027 (<see cref="Skirmish.SteadyMarch"/>): the cell the player sent the unit to (y · width + x + 1, 0: none, so that an image without it has none), the nearest it came, the tries without coming nearer and the seconds it stood.</summary>
    [field: ImageDefault] internal int MarchCell { get; set; }
    [field: ImageDefault] internal int MarchBest { get; set; }
    [field: ImageDefault] internal int MarchTries { get; set; }
    [field: ImageDefault] internal double MarchIdle { get; set; }
    /// <summary>How often the unit was sent again (for the checks).</summary>
    [field: ImageDefault] internal int MarchResends { get; set; }
}

/// <summary>NOT the original, never on in the port (docs/remake.md, «Войско доходит», 01.01.2027, Alexandr: «войско если я куда-то отправляю должно туда дойти всё, а не растеряться по пути из-за того что
/// в какой-то момент времени не смогло пройти и решило просто остановиться»). The original's walk (7FA7) gives up when the way is shut for a moment (a crowd in a gate, a worker on the road): the unit
/// stands where it was. A unit the player sent by «Идти» remembers its cell; when it stands idle for <see cref="MarchPatience"/> away from it, it is sent again, to the cell or, when somebody stands
/// there, to the nearest free one. A fight on the way is no end: after it the walk goes on. It forgets the cell on arrival, on any other order of the player for it, and after <see cref="MarchTriesMost"/>
/// tries that brought it no nearer (no way there at all). An order of the journal.</summary>
public sealed partial class Skirmish
{
    public const double MarchPatience = 2;
    public const int MarchTriesMost = 20, MarchNear = 1, MarchRoom = 3;
    private const int SteadyLookUpdates = 18;
    [field: ImageDefault] public bool SteadyMarch { get; private set; }
    [ImageDefault] private int _marchLook;
    public void TakeSteadyMarch() { if (SteadyMarch) return; LogOrder("SteadyMarch", null); SteadyMarch = true; }
    private static int Chebyshev(Vector2I a, Vector2I b) => Math.Max(Math.Abs(a.X - b.X), Math.Abs(a.Y - b.Y));
    private Vector2I MarchGoal(SkirmishActor a) => new((a.MarchCell - 1) % Map.Width, (a.MarchCell - 1) / Map.Width);
    /// <summary>Before any order of the player (<see cref="LogOrder"/>): the units it names forget their walk; «Идти» gives them a new one after.</summary>
    private void EndMarch(string op, IEnumerable<uint>? ids)
    {
        if (ids == null) return;
        foreach (uint id in ids) if (Find(id) is { MarchCell: > 0 } a) a.MarchCell = 0;
    }
    private void BeginMarch(SkirmishActor a, Vector2I goal)
    {
        if (!SteadyMarch) return;
        a.MarchCell = goal.Y * Map.Width + goal.X + 1; a.MarchBest = Chebyshev(a.Cell, goal); a.MarchTries = 0; a.MarchIdle = 0;
    }
    private bool Idle(SkirmishActor a) => !a.Stepping && a.Target == 0 && (a.Record[0x14] & 0x47) == 0;
    private void StepMarches()
    {
        if (!SteadyMarch || ++_marchLook % SteadyLookUpdates != 0) return;
        double seconds = SteadyLookUpdates / Rules.TicksPerSecond;
        for (int i = 0; i < Actors.Count; i++)
        {
            var a = Actors[i]; if (a.MarchCell == 0) continue;
            if (!a.Alive || a.Structure || !Commanded(a)) { a.MarchCell = 0; continue; }
            var goal = MarchGoal(a); int far = Chebyshev(a.Cell, goal);
            if (far <= MarchNear) { a.MarchCell = 0; continue; }
            if (!Idle(a)) { a.MarchIdle = 0; continue; }
            if ((a.MarchIdle += seconds) < MarchPatience) continue;
            a.MarchIdle = 0;
            if (far < a.MarchBest) { a.MarchBest = far; a.MarchTries = 0; }
            if (++a.MarchTries > MarchTriesMost) { a.MarchCell = 0; continue; }
            var cell = CanStand(a, goal) ? goal : FreeNear(a, goal);
            if (cell == null) { if (far <= MarchRoom) a.MarchCell = 0; continue; }
            Resend(a, cell.Value);
        }
    }
    /// <summary>The free cell nearest to the goal, within <see cref="MarchRoom"/>.</summary>
    private Vector2I? FreeNear(SkirmishActor a, Vector2I goal)
    {
        for (int r = 1; r <= MarchRoom; r++)
            for (int y = -r; y <= r; y++)
                for (int x = -r; x <= r; x++)
                    if (Math.Max(Math.Abs(x), Math.Abs(y)) == r && goal + new Vector2I(x, y) is var c && Inside(c) && CanStand(a, c)) return c;
        return null;
    }
    private void Resend(SkirmishActor a, Vector2I cell)
    {
        a.Target = 0; a.Goal = cell; a.ResumeGoal = null; a.ReplanTimer = 0; a.LastJob = null;
        if (TakesOrders(a)) { a.Record[0x22] = (byte)cell.X; a.Record[0x23] = (byte)cell.Y; WriteOrder(a, 0x48); }
        else if (!a.Stepping) Plan(a, cell);
        a.MarchResends++;
    }
}
public sealed partial class Skirmish
{
    /// <summary>Tests: the walk gives up as the original's does when the way is shut.</summary>
    internal void GiveUpForTest(SkirmishActor a) { Halt(a); a.Route.Clear(); a.Goal = null; }
}
