using Godot;
namespace Northwind;

/// <summary>The services of the walk step (<see cref="OriginalUnitWalk"/>, LE:1 70B0) over the skirmish's occupancy plane for ONE unit: the route is the list of cells of the skirmish (an adapter for 7FA7: the original reads
/// packed nibbles from the route pool), the turn is 9653, the occupancy transfer at the middle of a step is 9B0D (as <see cref="OriginalSpatialRules.AdvanceMotion"/> does it); the end of a walk gives the route back (8120). Not driven here: the fog reveal 813E (<see cref="Skirmish"/>.TickFog does it for every unit).</summary>
public sealed class SkirmishWalkWorld(OriginalOccupancyMap grid, uint[] mapCells, byte[] properties) : IWalkWorld
{
    private static readonly (int X, int Y)[] Directions = [(0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1)];
    public byte[] Record = []; public byte[] Template = []; public uint Reference;
    /// <summary>The route of the unit: its length, the next cell and the removal of that cell (the skirmish route lives in the original route pool, the test one in a queue).</summary>
    public Func<int> RouteCount = NoCells; public Func<Vector2I> RoutePeek = NoCell; public Action RouteDequeue = Nothing;
    private static int NoCells() => 0; private static Vector2I NoCell() => default; private static void Nothing() { }
    /// <summary>Called when a step is granted (7FA7 has written the footprint into the cell already, 43B7).</summary>
    public Action<Vector2I>? Granted;
    /// <summary>True when the route step was refused (a blocked cell): the step ends with BL = 80h.</summary>
    public Func<Vector2I, bool>? CanEnter;
    /// <summary>The 7C63 code of the step (0 free, 2 wait, 3 contact, FFh blocked), when the owner supplies it: 2 and 3 are the answer AH = 2 of 7FA7 (turn toward the step and wait), FFh the failed route (adapter: the walk ends blocked).</summary>
    public Func<Vector2I, byte>? Admission;
    /// <summary>The contact answer (code 3): the owner strikes down the record in front.</summary>
    public Action<Vector2I>? Contact;
    /// <summary>The blocked step (FFh): 0 = no allowance left (wait), 1 = a new route is stored (the step is read again), 2 = no route (the walk ends blocked).</summary>
    public Func<byte>? Rebuild;
    /// <summary>The route is allocated and the cursor stands on its terminator (all steps were taken).</summary>
    public Func<bool>? AtTerminator;
    /// <summary>No route is allocated but the unit walks to the point of its order: 7FA7 starts with the search (the cursor stands at FFFFFFFFh).</summary>
    public Func<bool>? RouteWanted;
    /// <summary>The route step of the original (7FA7 over the skirmish, <see cref="Skirmish"/>): answers (heading, code) for the next cell once the admission is not FFh; without it the adapter below decides.</summary>
    public Func<Vector2I, (byte Heading, byte Code)>? OriginalStep;
    public byte MapWidth => grid.Width;

    private static uint U32(byte[] b, int o) => System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(b.AsSpan(o));
    private static void Put(byte[] b, int o, uint v) => System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(b.AsSpan(o), v);

    private int _depth;
    private (byte Heading, byte Code) NextStepAfterRebuild()
    {
        if (++_depth > 12) { _depth = 0; throw new InvalidOperationException("The route step keeps rebuilding the route (the rebuild allowance is not spent)"); }
        try { return NextStepCore(); } finally { _depth = Math.Max(0, _depth - 1); }
    }
    /// <summary>The wrapper of the owner around a step (the shadow run of 7FA7).</summary>
    public Func<Func<(byte Heading, byte Code)>, (byte Heading, byte Code)>? Wrap;
    public (byte Heading, byte Code) NextStep() => Wrap != null ? Wrap(NextStepCore) : NextStepCore();
    private (byte Heading, byte Code) NextStepCore()
    {
        if (RouteCount() == 0)
        {
            // The cursor stands on the terminator: 7FA7 reads it, releases the route (8120) and compares the cell with the goal (G525/G526); short of it the route is rebuilt.
            if (OriginalStep != null && ((AtTerminator != null && AtTerminator()) || (RouteWanted != null && RouteWanted()))) return OriginalStep(default);
            return (0, 0);
        }
        var next = RoutePeek(); int cx = (int)(U32(Record, 4) >> 5), cy = (int)(U32(Record, 8) >> 5);
        if (Math.Max(Math.Abs(next.X - cx), Math.Abs(next.Y - cy)) != 1) return (0, 1);
        if (Admission != null)
        {
            byte code = Admission(next);
            if (OriginalStep != null) return OriginalStep(next);
            if (code == 3) Contact?.Invoke(next);
            if (code != 0 && code != 0xff) return (OriginalMotionPreparation.DirectionToward((uint)cx, (uint)cy, (uint)next.X, (uint)next.Y), 2);
            if (code == 0xff && Rebuild != null)
            {
                switch (Rebuild())
                {
                    case 0: return ((byte)(Record[0x25] & 7), 2);   // 7FF5: Blocked
                    case 1: return RouteCount() == 0 ? ((byte)0, (byte)1) : NextStepAfterRebuild();
                }
            }
            if (code != 0) return (0, 1);
        }
        else if (CanEnter != null && !CanEnter(next)) return (0, 1);
        RouteDequeue(); Granted?.Invoke(next);
        return (OriginalMotionPreparation.DirectionToward((uint)cx, (uint)cy, (uint)next.X, (uint)next.Y), 3);
    }
    public bool Turn(byte target) => OriginalMotionPreparation.TurnToward(Record, target, Template);
    public void Occupancy(uint step)
    {
        // 9B0D: the footprint moves from the old to the new rectangle when the step crosses the middle (called before the coordinates change).
        byte remaining = Record[0x2c];
        var direction = Directions[(Record[0x25] >> 3) & 7]; uint x = U32(Record, 4), y = U32(Record, 8);
        uint oldX = unchecked(x + (uint)(-direction.X * (int)(32 - remaining))), oldY = unchecked(y + (uint)(-direction.Y * (int)(32 - remaining)));
        uint newX = unchecked(x + (uint)(direction.X * (int)remaining)), newY = unchecked(y + (uint)(direction.Y * (int)remaining));
        grid.ValidateFootprint(Template[3], Template[4], Record[0x0d], oldX, oldY); grid.ValidateFootprint(Template[3], Template[4], Record[0x0d], newX, newY);
        grid.WriteFootprint(Template[3], Template[4], Record[0x0d], oldX, oldY, 0); grid.WriteFootprint(Template[3], Template[4], Record[0x0d], newX, newY, Reference);
    }
    /// <summary>9727 with the footprint effect DAT[A2] of the template at the point of the walker (the record is the creator, EBX of the script).</summary>
    public Action<byte, byte, uint, uint, byte[]>? Footstep { get; init; }
    public void Effect(byte army, byte type, uint x, uint y) => Footstep?.Invoke(army, type, x, y, Record);
    public void RevealFog() => Fog?.Invoke(Record);
    /// <summary>813E for the walker at the end of his step.</summary>
    [field: ImageDefault] public Action<byte[]>? Fog { get; init; }
    /// <summary>8120 at the end of a walk (72D3 of 70B0): the block of the route goes back to the pool. Without it the swing (93C6) or the next walk (70EF) writes over the cursor +28 and the block is lost for the whole battle.</summary>
    public Action? Release;
    public void ReleaseRoute() => Release?.Invoke();
    /// <summary>ADAPTER (until the port's planner Skirmish.Plan is gone). 70EF: a walk that starts from the state 0 writes +28 = FFFFFFFFh over the cursor without 8120. The original has no route yet at that moment (only 7FA7 stores one, later in the same walk); the planner of the port
    /// stores one before the walk starts, and when the motion automaton then began the walk itself (a worker, <c>SwingStep</c>) the block was lost for good. The block goes back first; 7FA7 searches the route itself, as in the original.</summary>
    public void GiveBackEarlyRoute() { if ((Record[0x24] & 7) is 0 or > 4) ReleaseRoute(); }
    /// <summary>D895 at the end of a step (72BA, AL = 0): nobody reads the target it finds, but the search announces the peoples it sees for the first time (D98F..D997, message 3).</summary>
    public Action<byte>? Search;
    public void SearchEnemy(byte mode) => Search?.Invoke(mode);
    public uint OccupancyWord(uint cell) => cell < grid.Cells.Length ? grid.Cells[(int)cell] : 0;
    public byte TerrainType(uint cell) { int offset = (int)(mapCells[(int)cell] & 0xffff) * 8; return offset < properties.Length ? properties[offset] : (byte)0; }
    public sbyte Delta(int index) { var d = Directions[(index >> 1) & 7]; return (sbyte)((index & 1) == 0 ? d.X : d.Y); }
}
