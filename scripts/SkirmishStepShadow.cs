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

    /// <summary>7FA7 itself drives the step of a skirmish unit: the ported function runs on the live record and the live route pool; 7C63 answers with <see cref="StepAdmission"/>, BB26 finds the record in front (the contact blow of 809D is done by the ported code), 8120 releases the route, the occupancy
    /// calls 43B0/43B7 are the skirmish's reservations (<see cref="SkirmishWalkWorld.Granted"/>). Not driven: the rebuild (FFh; 73F5, 802C).</summary>
    private (byte Heading, byte Code) OriginalRouteStep(SkirmishActor actor, Vector2I _)
    {
        OriginalStepTotal++; var world = new StepShadowWorld(this, actor, _routes.Storage) { Live = true };
        ActionRegs g = new();
        for (int pass = 0; pass < 8; pass++)
        {
            g = new ActionRegs(); world.Rebuilt = false;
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
        public bool Live, Rebuilt; public uint UnsupportedCall; private List<Vector2I>? _path; private uint _g2730 = 0xffffffff; public bool Unsupported; public byte LastCode = 0xee; public Vector2I LastCell;
        public byte[] Route => route;
        public uint PoolBase => 0;
        public byte G525 => actor.Goal is { } g ? (byte)g.X : (byte)0xff; public byte G526 => actor.Goal is { } g ? (byte)g.Y : (byte)0xff;
        public byte G1C61 { get => Live ? (byte)battle._rebuildBudget : (byte)0; set { if (Live) battle._rebuildBudget = value; } } public uint G2730 => Live ? _g2730 : 0xffffffff;
        public void Call(uint address, ActionRegs g)
        {
            switch (address)
            {
                case 0x8120: if (Live) actor.Route.Clear(); break;   // release of the route
                case 0x43b0: case 0x43b7: break;
                case 0x7c63:
                {
                    int direction = g.Al & 7; var delta = Directions[direction];
                    LastCell = actor.Cell + new Vector2I(delta.X, delta.Y); byte code = battle.StepAdmission(actor, LastCell); LastCode = code;
                    g.Ebx = code; g.Ecx = 0; g.Zf = code == 0;   // 7C63 answers in BL (7FA7 swaps EBX into EDX after the next call); ECX = the occupant
                    break;
                }
                case 0xbb26: BlowTarget(g); break;
                case 0x73f5 when Live:   // the search for a route from the current cell to the goal of the order
                    _path = null; _g2730 = 0xffffffff;
                    if (actor.Goal is { } goal && goal != actor.Cell && !(actor.Worker && actor.ReplanTimer > 0 && battle.AiSlots.Contains(actor.Record[3])))
                    {
                        var path = battle.SearchPath(actor, goal);
                        if (path.Count > 1) { _path = path; _g2730 = 0; }
                        else if (actor.Worker && battle.AiSlots.Contains(actor.Record[3])) actor.ReplanTimer = battle.ReplanDelay;   // ADAPTER (debt, 8.12): an AI worker is led by the jobs of the port, not by the brain; when its goal has no route it waits before the next search, otherwise one worker spends the whole allowance [1C61] of the world every update and the army of the AI starves
                    }
                    break;
                case 0x802c when Live:   // the route storage; 7FA7 starts again
                    if (_path != null && actor.Route.Set(_path)) { Rebuilt = true; RouteEndRebuilds++; }   // a failed storage leaves AH = 1: the walk ends blocked
                    break;
                default: Unsupported = true; UnsupportedCall = address; g.Zf = true; break;
            }
            if (!Live && address == 0x7c63 && (byte)g.Ebx == 0xff) Unsupported = true;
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
        public byte[] Ds { get; } = new byte[0x10000];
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
