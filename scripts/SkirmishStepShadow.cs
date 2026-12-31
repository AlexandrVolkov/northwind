using System.Buffers.Binary;
using Godot;
namespace Northwind;

/// <summary>Shadow run of the ported route step 7FA7 (<see cref="OriginalUnitActions.F7FA7"/>) beside <see cref="SkirmishWalkWorld.NextStep"/>: on every step of a skirmish unit the original function runs on a copy of the record and of the route pool, with the admission 7C63 answered by
/// <see cref="Skirmish.StepAdmission"/>, and its answer (AH: 0 none, 2 wait, 20h go; AL: the heading) is compared with the answer of the adapter. Off by default (it copies the route pool); the tests switch it on.</summary>
public sealed partial class Skirmish
{
    /// <summary>The tests switch the shadow run on for every skirmish they create and read the totals (static: the checks create many battles).</summary>
    public static bool ShadowAll { get; set; }
    public static int RouteEndRebuilds;   // routes rebuilt by the ported 7FA7 itself (a refused step or the end of the route short of the goal: 73F5, 802C)
    public static int OriginalStepTotal;   // steps answered by the ported 7FA7 itself
    public static int ShadowTotal, ShadowDifferencesTotal, ShadowSkippedTotal, ShadowWaitTotal; public static string ShadowFirstDifferenceTotal = "";
    private bool _shadowSteps; public bool ShadowSteps { get => _shadowSteps || ShadowAll; set => _shadowSteps = value; }
    public int ShadowStepCount { get; private set; }
    public int ShadowStepDifferences { get; private set; }
    public int ShadowStepSkipped { get; private set; }
    public string ShadowStepFirstDifference { get; private set; } = "";

    /// <summary>7FA7 itself drives the step of a skirmish unit: the ported function runs on the live record and the live route pool; 7C63 answers with <see cref="StepAdmission"/>, BB26 finds the record in front (the contact blow of 809D is done by the ported code), 8120 releases the route, 43B7
    /// writes the unit into the next cell; the pairs of 43B0 around 7C63 and 73F5 (the unit takes itself off the map and puts itself back) are the reference that the probe ignores. Not driven: the rebuild (FFh; 73F5, 802C).</summary>
    [ImageSkip] private StepShadowWorld? _reusableShadowWorld;   // G196
    [ImageSkip] private ActionRegs? _reusableShadowRegs;   // G196
    private (byte Heading, byte Code) OriginalRouteStep(SkirmishActor actor, Vector2I _)
    {
        OriginalStepTotal++;
        StepShadowWorld world;
        ActionRegs g;
        bool reused = false;
        if (FastTick)   // G196: reuse StepShadowWorld and ActionRegs across route steps
        {
            world = _reusableShadowWorld ?? new StepShadowWorld(this, actor, _routes.Storage) { Live = true };
            _reusableShadowWorld = null;
            world.ResetLive(actor, _routes.Storage);
            g = _reusableShadowRegs ?? new ActionRegs();
            _reusableShadowRegs = null;
            reused = true;
        }
        else
        {
            world = new StepShadowWorld(this, actor, _routes.Storage) { Live = true };
            g = new();
        }
        try
        {
            for (int pass = 0; pass < 8; pass++)
            {
                if (reused) { g.Eax = 0; g.Ebx = 0; g.Ecx = 0; g.Edx = 0; g.Edi = 0; g.Esi = actor.Id; g.Ebp = 0; g.Zf = false; g.Cf = false; g.Sf = false; g.Of = false; }
                else g = new ActionRegs { Esi = actor.Id };
                world.Rebuilt = false;   // 810B: the reference 43B7 writes is ESI minus the pool
                OriginalUnitActions.F7FA7(world, g, actor.Record);
                if (world.Unsupported) throw new InvalidOperationException($"7FA7 left the driven part (call {world.UnsupportedCall:X})");
                if (!world.Rebuilt) break;   // 802C stored a new route: the original continues at the start of 7FA7
            }
            switch (g.Ah)
            {
                case 0x20: { var d = StepDirections[g.Al & 7]; var next = actor.Cell + d; actor.Route.Advance(next); _walkWorld!.Granted?.Invoke(next); return (g.Al, 3); }
                case 2: return (g.Al, 2);
                case 0: return (0, 0);
                default: return (0, 1);
            }
        }
        finally
        {
            if (reused) { _reusableShadowWorld = world; _reusableShadowRegs = g; }
        }
    }

    /// <summary>[1C61], the searches left in this update, and one bare walk step 70B0 of the unit toward its goal (the checks of the step on the occupancy map).</summary>
    internal int StepBudget { get => _rebuildBudget; set => _rebuildBudget = value; }
    internal byte StepWalk(SkirmishActor actor) { BindWalk(actor); return _walkStep!.Step(actor.Record, actor.Parameters, actor.Record[0x22], actor.Record[0x23], 0); }
    /// <summary>9A8E (<see cref="OriginalUnitActions.F9A8E"/>) of a unit in the middle of its step, on the live map: the unit is put at the end of the step, the cell it was leaving is cleared, the route goes back to the pool.</summary>
    internal void EndStep(SkirmishActor actor) => OriginalUnitActions.F9A8E(new StepShadowWorld(this, actor, _routes.Storage) { Live = true, Ending = true }, new ActionRegs { Esi = actor.Id }, actor.Record);

    private (byte Heading, byte Code) ShadowedNextStep(SkirmishActor actor, Func<(byte Heading, byte Code)> core)
    {
        if (!ShadowSteps || actor.Route.Count == 0) return core();
        var record = (byte[])actor.Record.Clone(); var world = new StepShadowWorld(this, actor, _routes.Bytes.ToArray());
        var g = new ActionRegs();
        OriginalUnitActions.F7FA7(world, g, record);
        var result = core();
        ShadowStepCount++; ShadowTotal++;
        if (world.Unsupported) { ShadowStepSkipped++; ShadowSkippedTotal++; return result; }   // the route was refused (FFh): the original rebuilds it (73F5, 802C), not shadowed yet
        byte ah = g.Ah, al = g.Al; byte code = ah switch { 0 => 0, 2 => 2, 0x20 => 3, _ => 1 };
        bool same = code == result.Code && (code == 0 || al == result.Heading);
        if (same && code == 3 && actor.Route.Count > 0) same = BinaryPrimitives.ReadUInt32LittleEndian(record.AsSpan(0x28)) == BinaryPrimitives.ReadUInt32LittleEndian(actor.Record.AsSpan(0x28));
        if (code == 2) ShadowWaitTotal++;
        if (!same)
        {
            ShadowStepDifferences++; ShadowDifferencesTotal++;
            if (ShadowFirstDifferenceTotal.Length == 0) ShadowFirstDifferenceTotal = $"{actor.Source.TemplateName} at {actor.Cell}: 7FA7 AH={ah:X2} AL={al} (7C63 {world.LastCode:X2}) / adapter code {result.Code} heading {result.Heading}";
            if (ShadowStepFirstDifference.Length == 0) ShadowStepFirstDifference = $"{actor.Source.TemplateName} at {actor.Cell}: 7FA7 AH={ah:X2} AL={al} (7C63 {world.LastCode:X2} at {world.LastCell}) / adapter code {result.Code} heading {result.Heading}";
        }
        return result;
    }

    /// <summary>The services 7FA7 calls, over the skirmish: the route pool (a copy), the admission 7C63 of the skirmish, the occupancy services (43B0, 43B7, 8120) as no-ops; the rebuild (73F5, 802C) and the blow of the contact (BB26) are not shadowed.</summary>
    private sealed class StepShadowWorld(Skirmish battle, SkirmishActor actor, byte[] route) : IUnitActionWorld
    {
        public bool Live, Rebuilt, Ending; public uint UnsupportedCall; private List<Vector2I>? _path; private uint _g2730 = 0xffffffff; public bool Unsupported; public byte LastCode = 0xee; public Vector2I LastCell;
        public void ResetLive(SkirmishActor a, byte[] r)   // G196
        {
            actor = a; route = r; Live = true; Rebuilt = false; Ending = false; UnsupportedCall = 0; _path = null; _g2730 = 0xffffffff; Unsupported = false; LastCode = 0xee; LastCell = default;
        }
        public byte[] Route => Live ? battle._routes.Storage : route;   // G193
        public uint PoolBase => 0;
        public byte G525 => actor.Goal is { } g ? (byte)g.X : (byte)0xff; public byte G526 => actor.Goal is { } g ? (byte)g.Y : (byte)0xff;
        public byte G1C61 { get { if (Live) return (byte)battle._rebuildBudget; Unsupported = true; return 0; }   // only the rebuild reads it: the route ended short of the goal (a new order), not shadowed
            set { if (Live) battle._rebuildBudget = value; } } public uint G2730 => Live ? _g2730 : 0xffffffff;
        public void Call(uint address, ActionRegs g)
        {
            switch (address)
            {
                case 0x8120: if (Live) actor.Route.Clear(); break;   // release of the route
                case 0x43b0 when Ending: battle.Occupancy.WriteFootprint(actor.Parameters[3], actor.Parameters[4], actor.Record[0x0d], BinaryPrimitives.ReadUInt32LittleEndian(actor.Record.AsSpan(4)), BinaryPrimitives.ReadUInt32LittleEndian(actor.Record.AsSpan(8)), g.Eax); break;
                case 0x4442: g.Ebx = CellPointer((int)(g.Eax >> 5), (int)(g.Ebx >> 5)); break;   // EAX, EBX = the point: the pointer to the first cell of the footprint there
                case 0x43b7 when Live: WriteAt(g.Ebx, g.Edx); break;
                case 0x43b0: case 0x43b7: break;
                case 0x7c63:
                {
                    int direction = g.Al & 7; var delta = Directions[direction];
                    LastCell = actor.Cell + new Vector2I(delta.X, delta.Y); byte code = battle.StepAdmission(actor, LastCell); LastCode = code;
                    g.Ebx = code; g.Ecx = Live ? CellPointer(LastCell.X, LastCell.Y) : 0; g.Zf = code == 0;   // 7C63 answers in BL (7FA7 swaps EBX into EDX after the next call); ECX = the pointer to the first cell of the footprint in the next cell (7D43, 7F19), where 43B7 writes the unit when the step is free
                    break;
                }
                case 0xbb26: BlowTarget(g); break;
                case 0x73f5 when Live:   // the search for a route from the current cell to the goal of the order
                    _path = null; _g2730 = 0xffffffff;
                    if (actor.Goal is { } goal && goal != actor.Cell)
                    {
                        var path = battle.SearchPath(actor, goal);
                        if (path.Count > 1) { _path = path; _g2730 = 0; }
                    }
                    break;
                case 0x802c when Live:   // the route storage; 7FA7 starts again
                    if (_path != null && actor.Route.Set(_path, battle.LongRoutes)) { Rebuilt = true; RouteEndRebuilds++; }   // a failed storage leaves AH = 1: the walk ends blocked; G194
                    break;
                default: Unsupported = true; UnsupportedCall = address; g.Zf = true; break;
            }
            if (!Live && address == 0x7c63 && (byte)g.Ebx == 0xff) Unsupported = true;
        }
        /// <summary>4442: the byte offset, from the start of the planes, of the first cell of the footprint of the unit when it stands on the cell.</summary>
        private uint CellPointer(int x, int y) => (uint)(((actor.Record[0x0d] & 3) * battle.Occupancy.Width * battle.Occupancy.Height + (y - (actor.Parameters[4] >> 1)) * battle.Occupancy.Width + x - (actor.Parameters[3] >> 1)) * 4);
        /// <summary>43B7: the reference is written over the footprint that starts at the pointer.</summary>
        private void WriteAt(uint pointer, uint reference)
        {
            for (int row = 0; row < actor.Parameters[4]; row++) for (int column = 0; column < actor.Parameters[3]; column++)
                battle.Occupancy.SetCell((int)(pointer / 4) + row * battle.Occupancy.Width + column, reference);
        }
        /// <summary>BB26: the record in the cell one footprint away in direction BL (as in <see cref="Skirmish"/>.Trample): ECX = its pointer, ZF set when there is none.</summary>
        private void BlowTarget(ActionRegs g)
        {
            g.Zf = true; if (!Live) return;
            var d = Directions[g.Bl & 7]; var here = actor.Cell;
            byte column = unchecked((byte)(here.X + (sbyte)(byte)(actor.Parameters[3] * d.X))), row = unchecked((byte)(here.Y + (sbyte)(byte)(actor.Parameters[4] * d.Y)));
            if (row >= battle.Occupancy.Height || column >= battle.Occupancy.Width) return;
            uint reference = battle.Occupancy.Cells[(actor.Record[0x0d] & 3) * battle.Occupancy.Width * battle.Occupancy.Height + (ushort)(row * battle.Occupancy.Width) + column];
            if (reference == 0) return;
            g.Ecx = reference; g.Zf = false;
        }
        private static readonly (int X, int Y)[] Directions = [(0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1)];
        public void Out(ushort port, byte value) { }
        public byte[] ObjectAt(uint pointer) => battle.ResolveMovementRecord(pointer);
        public byte[] Template => actor.Parameters; public byte[] Stats => throw new NotSupportedException();
        public uint G512 { get; set; } public uint G51A => 0; public uint G51E => 0; public byte G1C9F { get; set; } public byte G522 => 0; public uint G50E { get; set; }
        public byte[] PartOf(byte owner) => throw new NotSupportedException();
        public byte[] Ds { get; } = DirectionBytes();
        /// <summary>The unit vectors of the headings at 19C7 (9A8E reads them).</summary>
        private static byte[] DirectionBytes() { var d = new byte[0x10000]; for (int k = 0; k < 8; k++) { d[0x19c7 + 2 * k] = (byte)(sbyte)Directions[k].X; d[0x19c8 + 2 * k] = (byte)(sbyte)Directions[k].Y; } return d; }
        public uint PlanePointer(uint k) => 0; public uint PlaneRead(uint address) => 0; public void PlaneWrite(uint address, uint value) { }
        public uint ArmyTable(byte army) => 0; public byte TableByte(uint address) => 0xff;
        public byte Fs13D { get; set; } public byte Fs10 { get; set; } public uint Fs17F { get; set; } public byte G1C61Dummy => 0;
        public byte[] L3 { get; } = new byte[0x4000];
        public uint TileDescriptor(uint tile) => 0; public uint TileProperty(uint cell, int offset) => 0;
        public void CallHandler(uint mode, ActionRegs g) { }
        public byte Peek(uint address) => 0; public void Poke(uint address, byte value) { }
        public void SetG1CCB(int index, byte value) { }
    }
}
