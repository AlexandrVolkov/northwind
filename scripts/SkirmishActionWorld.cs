using Godot;
using System.Reflection;
namespace Northwind;

/// <summary>Thrown by <see cref="SkirmishActionWorld"/> when the ported unit step needs a service or a piece of memory that the skirmish does not give yet (the name of it).</summary>
public sealed class ActionNotDriven(string what) : Exception(what);

/// <summary>The world of the ported unit step 8227 (FS:E1) over a unit of the skirmish: calls go to the ported functions of <see cref="OriginalUnitActions"/> by their address (the method F&lt;ADDRESS&gt;); what is not ported or not
/// given by the skirmish throws <see cref="ActionNotDriven"/> with its name, so a run lists exactly what is missing for driving the original brain of the units (tests: mode action-inventory).</summary>
public sealed partial class Skirmish
{
    private delegate void ActionWith(IUnitActionWorld w, ActionRegs g, byte[] r);
    private delegate void ActionWithout(IUnitActionWorld w, ActionRegs g);
    private static Dictionary<uint, Delegate> BuildActionDelegates()
    {
        var table = new Dictionary<uint, Delegate>();
        foreach (var (address, method) in ActionFunctions)
        {
            var p = method.GetParameters();   // only the functions of the form (world, registers[, record]) can be called by address
            if (p.Length >= 2 && p[0].ParameterType == typeof(IUnitActionWorld) && p[1].ParameterType == typeof(ActionRegs) && method.ReturnType == typeof(void))
            {
                if (p.Length == 3 && p[2].ParameterType == typeof(byte[])) table[address] = Delegate.CreateDelegate(typeof(ActionWith), method);
                else if (p.Length == 2) table[address] = Delegate.CreateDelegate(typeof(ActionWithout), method);
            }
        }
        return table;
    }
    private static readonly Dictionary<uint, MethodInfo> ActionFunctions = typeof(OriginalUnitActions).GetMethods(BindingFlags.Public | BindingFlags.Static)
        .Where(m => m.Name.Length > 1 && m.Name[0] == 'F' && uint.TryParse(m.Name.AsSpan(1), System.Globalization.NumberStyles.HexNumber, null, out _))
        .GroupBy(m => uint.Parse(m.Name.AsSpan(1), System.Globalization.NumberStyles.HexNumber)).ToDictionary(g => g.Key, g => g.First());
    private static readonly Dictionary<uint, Delegate> ActionDelegates = BuildActionDelegates();

    /// <summary>The handlers of the table of the standard unit script (ARMY__01/02.WRK offset 4Ch): by +14 and 7 the idle action 82C3, the walk 8273, 839F, 843E and the empty handler (xor al, al; ret).</summary>
    public static readonly uint[] StandardUnitHandlers = [0x82c3, 0x8273, 0x839f, 0x843e, 0xffff0000, 0xffff0000, 0xffff0000, 0xffff0000];
    /// <summary>The same for the scripts of the horsemen (ARMY__01 4F0, ARMY__02 11B4): the state 3 has no handler.</summary>
    public static readonly uint[] CavalryUnitHandlers = [0x82c3, 0x8273, 0x839f, 0xffff0000, 0xffff0000, 0xffff0000, 0xffff0000, 0xffff0000];
    /// <summary>The table of the leader (ARMY__02.WRK 10F1, template 20; after FS:E1 at 1156: [118B = FS:ED 82C3, 1185 = FS:E9 8273, 1191 = FS:F1 839F, 1182 empty, 1197 = FS:51 AFDB with EDX = 6, 1182 empty]):
    /// the state 3 has no handler (the port ran 843E there until 21.12); the state 4 (1197) founds the castle (<see cref="Skirmish.LeaderBuild"/>); FS:13E = 89F1 runs before the step (OriginalBrainUpdate).</summary>
    private const uint LeaderBuildHandler = 0xf0001197;
    public static readonly uint[] LeaderHandlers = [0x82c3, 0x8273, 0x839f, 0xffff0000, LeaderBuildHandler, 0xffff0000, 0xffff0000, 0xffff0000];
    /// <summary>The handler table of the script of the unit (read from ARMY__01/02.WRK after the call of FS:E1: tools in docs/unit-motion.md), null when the unit has another script (the hero, the animals, the mages): it keeps the adapters.</summary>
    /// <summary>The pseudo addresses of the state 0 handlers of the beasts (ARMY__05.WRK 13F and 239 hunt, 2F7 only draws the wound), driven by <see cref="OriginalFauna.Hunt"/>.</summary>
    private const uint HuntHandler = 0xf000013f, WoundOnlyHandler = 0xf00002f7;
    /// <summary>The tables of the mages and the phantoms (ARMY__03.WRK, <see cref="OriginalMageDispatch"/>): 82C3, 8273, 839F, the state 3 = FS:105 = 878D (the mage of the script 0 and the phantom 3 reach it through a few instructions that only keep EAX:
    /// D8, 2AD). Miron, Kevin and Efil (1A08, 1ED3, 2433) have FS:183 = 881B there: a hit one plays the frames, gives his cells back and stands up at a random place near by (10AD2); he is never hidden (+32 stays).</summary>
    public static readonly uint[] MageHandlers = [0x82c3, 0x8273, 0x839f, 0x878d, 0xffff0000, 0xffff0000, 0xffff0000, 0xffff0000];
    public static readonly uint[] LeapingMageHandlers = [0x82c3, 0x8273, 0x839f, 0x881b, 0xffff0000, 0xffff0000, 0xffff0000, 0xffff0000];
    /// <summary>MAGE_BRAIN=0 / ORIGINAL_BRAIN=0 (diagnostics): the mage stands, only the state 3 is run.</summary>
    private static readonly uint[] StillMageHandlers = [0xffff0000, 0xffff0000, 0xffff0000, 0x878d, 0xffff0000, 0xffff0000, 0xffff0000, 0xffff0000];
    /// <summary>The table of the hidden phantom 32 (ARMY__03.WRK 2BFC, relative to it: 21h → 2C1D, 1Bh → 2C17 = FS:E9, 65h → 2C61 = FS:F1, 6Bh → 2C67 = FS:105, 18h → 2C14 empty):
    /// state 0 = 2C1D (<see cref="OriginalObjectScripts.Phantom32Idle"/>, every 8 updates D895 with the war mask of all but its own participant), then 8273, 839F; state 3 = FS:105 = 878D.</summary>
    private const uint Phantom32Handler = 0xf0002c1d;
    public static readonly uint[] Phantom32Handlers = [Phantom32Handler, 0x8273, 0x839f, 0x878d, 0xffff0000, 0xffff0000, 0xffff0000, 0xffff0000];
    public static readonly uint[] WolfHandlers = [HuntHandler, 0x8273, 0x839f, 0x843e, 0xffff0000, 0xffff0000, 0xffff0000, 0xffff0000];
    public static readonly uint[] SecondWolfHandlers = [WoundOnlyHandler, 0x8273, 0x839f, 0x843e, 0xffff0000, 0xffff0000, 0xffff0000, 0xffff0000];
    /// <summary>The table of the worker 7F5 of ARMY__02.WRK (after FS:E1): [82C3, 8273, 839F, state 3 = FS:F9 = 84AA the timber, state 4 = FS:11D = 86B6 the ore, state 5 = FS:101 = 877F].</summary>
    public static readonly uint[] WorkerHandlers = [0x82c3, 0x8273, 0x839f, 0x84aa, OreHandler, 0x877f, 0xffff0000, 0xffff0000];
    /// <summary>The pseudo address of the state 0 code of the timber carrier 8FE (ARMY__02.WRK 986): the return to the worker, the request of the state 4 with the cargo.</summary>
    private const uint CarrierZero = 0xf0000986;
    /// <summary>The table of the carrier 8FE (after FS:E1): [986 own, E9 = 8273, F1 = 839F, empty, FS:FD = 8659 the approach to the receiver, empty].</summary>
    public static readonly uint[] CarrierHandlers = [CarrierZero, 0x8273, 0x839f, 0xffff0000, 0x8659, 0xffff0000, 0xffff0000, 0xffff0000];
    /// <summary>The pseudo address of the state 4 of the workers (FS:11D = 86B6, the ore carrier controller of <see cref="OriginalOreRules.CarrierStep"/>).</summary>
    private const uint OreHandler = 0xf00086b6;
    /// <summary>The table of the ore carrier 9ED (template 8): [a75 own = the state 0 of the carriers, E9 = 8273, empty, empty, FS:11D = 86B6, empty].</summary>
    public static readonly uint[] OreCarrierHandlers = [CarrierZero, 0x8273, 0xffff0000, 0xffff0000, OreHandler, 0xffff0000, 0xffff0000, 0xffff0000];
    /// <summary>The pseudo address of the state 0 code of the horde's carriers (ARMY__01.WRK BD1 timber, C9E ore: only the hit test of +17, no request 60h by the cargo; docs/army01-worker-audit.md, G29).</summary>
    private const uint HordeCarrierZero = 0xf0000bd1;
    /// <summary>The tables of the horde's workers (ARMY__01.WRK after FS:E1; G29): the empty worker A77 has those of 7F5 but an empty state 5 (it does not build), the carriers B4F (timber) and C1C (ore) those of 8FE / 9ED with their own state 0.</summary>
    public static readonly uint[] HordeWorkerHandlers = [0x82c3, 0x8273, 0x839f, 0x84aa, OreHandler, 0xffff0000, 0xffff0000, 0xffff0000];
    public static readonly uint[] HordeCarrierHandlers = [HordeCarrierZero, 0x8273, 0x839f, 0xffff0000, 0x8659, 0xffff0000, 0xffff0000, 0xffff0000];
    public static readonly uint[] HordeOreCarrierHandlers = [HordeCarrierZero, 0x8273, 0xffff0000, 0xffff0000, OreHandler, 0xffff0000, 0xffff0000, 0xffff0000];
    /// <summary>The worker scripts of the two armies: the empty worker (ARMY__02 7F5, ARMY__01 A77), the timber carrier (8FE, B4F), the ore carrier (9ED, C1C).</summary>
    private bool EmptyWorkerScript(SkirmishActor actor) => WorkerScript(actor) is (false, 0x7f5) or (true, 0xa77);
    private bool TimberCarrierScript(SkirmishActor actor) => WorkerScript(actor) is (false, 0x8fe) or (true, 0xb4f);
    internal (bool Horde, uint Offset) WorkerScript(SkirmishActor actor) => ArmyFileName(actor.Record[0]) switch
    {
        "ARMY__02.DAT" => (false, BitConverter.ToUInt32(actor.Parameters, 0x3b)), "ARMY__01.DAT" => (true, BitConverter.ToUInt32(actor.Parameters, 0x3b)), _ => (false, 0),
    };
    /// <summary>The empty worker and the ore carrier of both worker scripts, whose state 4 is 86B6: ARMY__02 7F5 / 9ED, ARMY__01 A77 / C1C (21.12: the horde's empty worker keeps the state 4 that BE9 leaves after a delivery,
    /// +15 of 8659 included; 86B6 then backs off by 8B0F, as 8A7F answers BL = 2 for +1C = 0).</summary>
    private bool OreScript(SkirmishActor actor) => WorkerScript(actor) is (false, 0x7f5 or 0x9ed) or (true, 0xa77 or 0xc1c);
    /// <summary>Every worker, of the player and of the others with either AI: the record leads it, with a load or without one, by the table of its script (7F5, 8FE, 9ED; the horde A77, B4F, C1C). The orders to one worker
    /// (4D50, 50F4, 53D3, 61C7), those of a squad (1ED87, 1F476, 1F653) and those of the AI write 40h, 48h, 58h and 60h into +14 and 8227 takes them (docs/worker-orders.md).</summary>
    public bool IsRecordLed(SkirmishActor actor) => RecordLed(actor);
    internal bool RecordLed(SkirmishActor actor) => OriginalBrain && actor.Worker && actor.Alive
        && actor.Parameters[3] == 1 && actor.Parameters[4] == 1 && WorkerScript(actor) is (false, 0x7f5 or 0x8fe or 0x9ed) or (true, 0xa77 or 0xb4f or 0xc1c);
    /// <summary>The table of the carrier's script for the update in which the carrier without cargo becomes the empty worker: 9B2 / A9B (BE9 / CB0) return into the same script, and its own 8227 ends the update by its own table
    /// (8FE: 95F, the state 0 = 986 takes the request 58h at once). The table of the worker 7F5 serves from the next update on; until 23.12 it was taken here, and 82C3 made the worker step aside first (+17 bit 20h of the sawmill).</summary>
    private uint[]? _returnTable;
    /// <summary>One update of such a worker: ARMY__02.WRK 948..954 / A37..A43, ARMY__01.WRK B93..BA4 / C60..C71 (a carrier without cargo becomes the empty worker), then 8227.</summary>
    private void RecordWorkerStep(SkirmishActor actor)
    {
        if (Rules.OldAiMaps) EmptyCarrier(actor);
        OriginalBrainUpdate(actor);
        actor.JobText = actor.Mending != 0 ? "Чинит машину" : (actor.Record[0x14] & 7, actor.Record[0x31]) switch
        {
            (4, _) when (actor.Record[0x15] & 15) == 3 => "Ждёт и повторит попытку",
            (4, 0) => (actor.Record[0x30] & 15) == 3 ? "Ждёт мешок у входа шахты" : "Идёт в шахту", (4, 3) => "Доставляет древесину", (4, var ore) => $"Несёт {OreName(ore)} в замок",
            (3, _) => (actor.Record[0x34] & 31) != 0 ? "Рубит дерево" : "Идёт к лесу", (5, _) => actor.Record[0x15] == 3 ? "Роет яму" : "Идёт рыть яму", (1, _) => "Идёт на место", _ => "Без задания",
        };
    }
    /// <summary>948..954, A37..A43 (ARMY__01 B93..BA4, C60..C71): a carrier without cargo, or without health, becomes the empty worker before its vitals.</summary>
    private void EmptyCarrier(SkirmishActor actor)
    {
        if ((sbyte)actor.Record[0x19] <= 0 || actor.Record[0x31] == 0)
        {
            var (horde, script) = WorkerScript(actor);
            if (horde && script is (0xb4f or 0xc1c)) new SkirmishActionWorld(this, actor, actor.Record).ReturnToWorker(true);
            else if (script == 0x8fe || script == 0x9ed && actor.Record[0x31] != 0) new SkirmishActionWorld(this, actor, actor.Record).ReturnToWorker(false);
            else if (script == 0x9ed) { _returnTable = BrainHandlers(actor); OriginalOreRules.ReturnEmpty(actor.Record, WorkerVariant(OriginalOreRules.EmptyWorker), _terrainCatalog.NextRandomByte()); ApplyWorkerTemplate(actor); }
        }
    }
    internal void TreeFelled(Vector2I tree) { if (!Harvestable(tree)) ClearedGroves.Add(tree); }
    /// <summary>The table of the bird (ARMY__05.WRK 0, after FS:E1): [state 0 = FS:177 = 12B29 rest, turn from a wall, flight; state 1 = FS:15F = 12AE1 the walk to the point; state 2 = FS:173 = 12BA3; empty].</summary>
    public static readonly uint[] BirdHandlers = [0x12b29, 0x12ae1, 0x12ba3, 0xffff0000, 0xffff0000, 0xffff0000, 0xffff0000, 0xffff0000];
    /// <summary>The birds fly by the original services 12B29/12AE1 (on by default; the pixel flight is the motion state 4 = 12930 over MoveStepOf). BIRD_BRAIN=0: the adapter of TickBirds, a random point every 64 updates.</summary>
    public bool BirdBrain { get; set; } = System.Environment.GetEnvironmentVariable("BIRD_BRAIN") != "0";
    /// <summary>The handler table the brain gives the actor (tests).</summary>
    public uint[]? BrainTable(SkirmishActor actor) => BrainHandlers(actor);
    private uint[]? BrainHandlers(SkirmishActor actor)
    {
        if (BirdBrain && OriginalBrain && IsBird(actor)) return BirdHandlers;
        if (actor.Worker) return WorkerScript(actor) switch
        {
            (true, 0xb4f) => HordeCarrierHandlers, (true, 0xc1c) => HordeOreCarrierHandlers, (true, _) => HordeWorkerHandlers,
            (_, 0x8fe) => CarrierHandlers, (_, 0x9ed) => OreCarrierHandlers, _ => WorkerHandlers,
        };
        string file = ArmyFileName(actor.Record[0]);
        if (file == "ARMY__03.DAT") return !IsMageUnit(actor) ? null : !MageBrain || !OriginalBrain ? StillMageHandlers : BitConverter.ToUInt32(actor.Parameters, 0x3b) switch { 0x2ba7 => Phantom32Handlers, 0x16c8 or 0x1d72 or 0x2111 => LeapingMageHandlers, _ => MageHandlers };
        if (file == FaunaFile) return !FaunaBrain ? null : BitConverter.ToUInt32(actor.Parameters, 0x3b) switch { 0xea or 0x1a8 => WolfHandlers, 0x2a2 => SecondWolfHandlers, _ => null };   // the wolf and the bear hunt, the second wolf only draws the wound; the birds and the generators are not driven
        if (file is not ("ARMY__01.DAT" or "ARMY__02.DAT")) return null;
        uint offset = BitConverter.ToUInt32(actor.Parameters, 0x3b);
        if (file == "ARMY__02.DAT" && offset == 0x10f1) return LeaderHandlers;
        if (offset is 0 or 0x7f) return StandardUnitHandlers;
        // The table of the script (after FS:E1: six offsets to the stubs; state 3 → the empty stub): the horsemen, the catapult (ARMY__02 F86), the ballista (1462) and the invincible one (154E) have [82C3, 8273, 839F] and no state 3 handler.
        // The bewitched one (ARMY__01 DEF): the same table, [82C3, 8273, 839F, empty].
        return (file == "ARMY__01.DAT" && offset is 0x4f0 or 0xdef) || (file == "ARMY__02.DAT" && offset is 0x11b4 or 0xf86 or 0x1462 or 0x154e) ? CavalryUnitHandlers : null;
    }

    /// <summary>Experimental (off by default): the original brain of the units: the unit step 8227 runs on the LIVE record of the unit, its target (+1C) and requests (+2D, +22/+23) are taken over by the skirmish, and the motion machine 9210 does the turn, the walk and
    /// the swing. Replaces the adapters of <c>UpdateUnit</c> (the search every eighth update, the delay of the engagement, <c>AttackStep</c>, <c>PlanAttack</c>) for the units that engage.</summary>
    public bool OriginalBrain { get; set; } = System.Environment.GetEnvironmentVariable("ORIGINAL_BRAIN") != "0";   // the original brain leads the soldiers; ORIGINAL_BRAIN=0 switches it off (the adapters of the skirmish)
    /// <summary>The wolves and the bear are led by the brain too (OriginalFauna.Hunt as the state 0 handler); on by default, FAUNA_BRAIN=0 returns the adapter hunting and wandering of SkirmishFauna.</summary>
    public bool FaunaBrain { get; set; } = System.Environment.GetEnvironmentVariable("FAUNA_BRAIN") != "0";
    /// <summary>The hermits and the phantoms are led by the tables of their scripts; MAGE_BRAIN=0 (diagnostics) leaves only the state 3.</summary>
    public bool MageBrain { get; set; } = System.Environment.GetEnvironmentVariable("MAGE_BRAIN") != "0";
    public static long OriginalBrainSteps;

    /// <summary>The scripts of the siege machines: ARMY__02.WRK F86 (the catapult, template 16) and 1462 (the ballista, 26). Their AH = 1 is <see cref="OriginalObjectScripts.Siege"/>: the debris at the death
    /// (<see cref="SiegeDebris"/>), FS:1D, FS:DD, FS:115 = 8917 (<see cref="SiegeCrew"/>), then +0F = 7 and FS:E1 = 8227 unless the machine has no crew (+31 = FFh).</summary>
    internal bool SiegeScript(SkirmishActor actor) => ArmyFileName(actor.Record[0]) == "ARMY__02.DAT" && BitConverter.ToUInt32(actor.Parameters, 0x3b) is 0xf86 or 0x1462;
    /// <summary>FS:115 = 8917 (the ported <see cref="OriginalUnitActions.F8917"/>) of a siege machine. With a crew and the condition below half of DAT[45] it gains that half, the crew (+31 the template, +32 the army)
    /// gets out beside it (9064 = <see cref="OriginalSpotFinder"/>, A758 creates it) and 8963 sets its +19 = 0 at once: it dies there (the skirmish's <see cref="Kill"/>); the machine is left empty (+31 = FFh).
    /// An empty machine sets +14 = 0, clears a pending request (8C98) and takes a visitor waiting at it (+17 bit 40h: C4CD finds it, DAT[40] bit 1000h, CAEE): the visitor's +19 = 0 (it leaves the world,
    /// <see cref="SkirmishActionWorld.Boarded"/>), the machine's +31/+32/+16 are its template, army and experience, +19 = DAT[45], and D1BA passes the machine to its participant. Returns whether 8227 runs (+0F = 7).</summary>
    private bool SiegeCrew(SkirmishActor actor)
    {
        var world = new SkirmishActionWorld(this, actor, actor.Record) { Siege = true };
        BitConverter.TryWriteBytes(world.Ds.AsSpan(0x1c49), world.ArmyTable(actor.Record[0]) + (uint)actor.Source.TemplateIndex * 0xab);
        try { OriginalUnitActions.F8917(world, new ActionRegs { Esi = actor.Id }, actor.Record); }
        catch (ActionNotDriven e) { throw new InvalidOperationException($"The siege machine's 8917 needs: {e.Message}"); }
        if (world.Created is { Alive: false } crew) Kill(crew);
        if (world.Boarded is { Alive: false, Removed: false } visitor)
        {   // 89BD: the visitor is now the crew (+17 bit 80h from CAEE, its footprint gone with 43E5): no death, it leaves the world
            visitor.Removed = true; Occupancy.ClearReference(visitor.Id); visitor.Route.Clear(); visitor.Stepping = false; visitor.Target = 0; visitor.Goal = visitor.ResumeGoal = null;
            if (!Rules.OldHandOver && visitor.PoolRecord >= 0) { LeaveRecord(visitor, visitor.Record); visitor.PoolRecord = PoolDetached; }   // his record (+19 = 0, the bit 80h) counts itself out and is a loss of his owner (98DB)
        }
        if (_handed != null) { actor.Record[0x0f] = 7; actor.Record[0x2e]++; return false; }   // 89EF pops the old record: 1041 and 8227 (822A, then 8237: no health) go on with it
        if (actor.Record[0x31] == 0xff) { actor.Target = 0; actor.Goal = actor.ResumeGoal = null; return false; }   // 103B: no crew, no step (the orders of the port do not drive it either)
        actor.Record[0x0f] = 7; return true;
    }
    /// <summary>ARMY__02.WRK FD9..101F (F86) / 14B5..14F5 (1462), the start of the machine's AH = 1: at +19 = 0 with the hit kind 2 in +17 (bits 18h = 10h) FS:19 = 9727 makes the debris of the army's types
    /// 16h, 17h, 18h at its point (the ballista's 17h is loaded but not called). The skirmish removes a dead machine in <see cref="Kill"/>, so this runs there, once. The pool runs the type 16h (1775);
    /// 17h (1795) and 18h (1828) are refused like the other types it does not run (docs/continuation.md).</summary>
    private void SiegeDebris(SkirmishActor actor)
    {
        if (!SiegeScript(actor) || actor.Dying || actor.Record[0x19] != 0 || (actor.Record[0x17] & 0x18) != 0x10) return;
        uint x = BitConverter.ToUInt32(actor.Record, 4), y = BitConverter.ToUInt32(actor.Record, 8);
        foreach (byte kind in BitConverter.ToUInt32(actor.Parameters, 0x3b) == 0x1462 ? new byte[] { 0x16, 0x18 } : [0x16, 0x17, 0x18])
            RequestEffect(actor.Record[0], kind, x, y, actor.Record, EffectParent(actor), 1);
    }
    /// <summary>A758 of 8917: the crew of a siege machine (the template <paramref name="template"/> of the army <paramref name="army"/>) for the owner slot <paramref name="owner"/> at the point 9064 found.</summary>
    internal SkirmishActor? CreateCrew(byte army, byte owner, byte template, byte layer, uint x, uint y, byte direction)
    {
        string file = ArmyFileName(army);
        if (x >= Map.Width * 32 || y >= Map.Height * 32 || owner >= SkirmishObjectPool.Owners || !_templates.Armies.TryGetValue(file, out var list) || template >= list.Templates.Count()) return null;
        var crew = NewEconomyActor(template, new Vector2I((int)(x >> 5), (int)(y >> 5)), false, true, TeamOfSlot(owner), file, owner);
        crew.Record[0x0d] = layer;
        BitConverter.TryWriteBytes(crew.Record.AsSpan(4), x); BitConverter.TryWriteBytes(crew.Record.AsSpan(8), y);
        Face(crew, direction);
        crew.Source.RawX = x; crew.Source.RawY = y; crew.Source.RawLayer = layer;
        crew.Route.Attach(_routes, crew.Record); Actors.Add(crew);
        if (Rules.OldPlayerMaps) Occupancy.WriteFootprint(crew.Parameters[3], crew.Parameters[4], layer, x, y, crew.Id);   // 8917 does not call 43E5: until his own turn, where he dies, an arrow flies past him
        return crew;
    }

    /// <summary>FS:13E = 89F1 of a leader without health: his script (ARMY__02.WRK 1144..1150) asks for the place of a castle all the same, and the death has cleared +2E, so 22E46 takes a random byte in the turn of the death.</summary>
    private void FallenLeader(SkirmishActor actor) { if (!Rules.OldPlayerMaps && BrainHandlers(actor) == LeaderHandlers) new SkirmishActionWorld(this, actor, actor.Record).Leader89F1(); }
    [ImageSkip] private SkirmishActionWorld? _reusableActionWorld;   // G196
    [ImageSkip] private ActionRegs? _reusableActionRegs;   // G196
    private void OriginalBrainUpdate(SkirmishActor actor, ushort? precomputedFlags = null)   // G196
    {
        var table = _returnTable; _returnTable = null;
        OriginalBrainSteps++;
        // The motion machine 9210 acts on the state and the request of the previous update, then the script decides (the request 20h of the walk is seen one update, the walk starts on the next).
        // An attack order of the player (Attack sets Target): the target goes into +1C, where the handlers (8EC7, 8E81) look for it.
        // A worker led by its record (the AI's 58h/48h/60h): +1C is the job the AI wrote (a mine), not an attack order; Target only mirrors it.
        if (actor.Worker && RecordLed(actor)) actor.Target = BitConverter.ToUInt32(actor.Record, 0x1c);   // G196
        else if (actor.Target == actor.MirroredTarget) actor.Target = BitConverter.ToUInt32(actor.Record, 0x1c);
        var target = actor.Target != 0 ? Find(actor.Target) : null;   // G196: single Find lookup per tick
        if (target == null) actor.Target = 0;
        if (actor.Target != 0 && BitConverter.ToUInt32(actor.Record, 0x1c) != actor.Target)
        { BitConverter.TryWriteBytes(actor.Record.AsSpan(0x1c), actor.Target); actor.Record[0x14] = (byte)((actor.Record[0x14] & 7) | 0x50); }   // +14 bits 3..5 = the next state 2 (839F: the unit has a target), bit 6 = the flag in BL: the same OriginalFauna.Hunt writes
        EnsureMotion(); if (!FastTick || !MotionSwing) BindWalk(actor);   // G196: SwingStep already calls BindWalk when MotionSwing is true
        var impact = SwingStep(actor, target); MotionSteps++;
        actor.Stepping = (actor.Record[0x2d] & 15) == 2;
        if (impact is { } chop && actor.Worker) ChopHit(actor, chop);   // the axe (effect type 6) strikes what stands at its point: +1C may still hold the sawmill of the last load
        else if (impact is { } hit && (target != null || !Rules.OldLostShot)) ResolveImpact(actor, target, hit);   // 945C..948B: the shot and the blow go to the point +28/+2A of 93AD; nobody asks whether the target still lives
        if (!actor.Alive) { FallenLeader(actor); actor.Record[0x2e]++; return; }   // 822A..8237: 8227 counts the update of the dead too, no handler
        if (actor.Goal is { } reached && reached == actor.Cell && !actor.Stepping) actor.Goal = null;   // arrived: the order is done (the adapters of UpdateUnit did the same)
        if (actor.Withdraws != null) GoOnRetreating(actor);   // G196
        if ((actor.Record[0x14] & 0x80) != 0) actor.Record[0x14] &= 0x7f;   // the script of the unit (AH = 1) starts with TEST [ESI+14], 80h: the first update of a new unit clears the bit (the redraw)
        SkirmishActionWorld world;
        ActionRegs regs;
        bool reused = false;
        if (FastTick)   // G196: reuse SkirmishActionWorld and ActionRegs without per-unit heap allocations
        {
            world = _reusableActionWorld ?? new SkirmishActionWorld(this, actor, actor.Record);
            _reusableActionWorld = null;
            world.Reset(actor, actor.Record);
            regs = _reusableActionRegs ?? new ActionRegs();
            _reusableActionRegs = null;
            regs.Eax = 0; regs.Ebx = 0; regs.Ecx = 0; regs.Edx = 0; regs.Edi = 0; regs.Esi = actor.Id; regs.Ebp = 0;
            regs.Zf = false; regs.Cf = false; regs.Sf = false; regs.Of = false;
            reused = true;
        }
        else
        {
            world = new SkirmishActionWorld(this, actor, actor.Record);
            regs = new ActionRegs { Esi = actor.Id };
        }
        try
        {
            BitConverter.TryWriteBytes(world.Ds.AsSpan(0x1c49), world.ArmyTable(actor.Record[0]) + (uint)actor.Source.TemplateIndex * 0xab);   // [1C49]: the pointer to the template of the acting unit (12CB1 reads its +74 for the layers a target may stand on)
            ushort fastFlags = FastTick ? (precomputedFlags ?? EnsureActorFastCache(actor)) : (ushort)0;   // G196
            var handlers = FastTick ? actor.FastBrainHandlers : BrainHandlers(actor);   // G196
            if (handlers == LeaderHandlers) world.Leader89F1();   // ARMY__02.WRK 1144..1150: FS:DD (the vitals, TickVitals), FS:13E = 89F1, then FS:E1 = 8227
            bool isSiege = FastTick ? (fastFlags & FlagSiege) != 0 : SiegeScript(actor);   // G196
            if (isSiege && !SiegeCrew(actor)) return;   // ARMY__02.WRK 1035..1045 (catapult F86) / 150B..151B (ballista 1462): FS:115 = 8917, an empty machine (+31 = FFh) skips 8227
            try { OriginalUnitActions.F8227(world, regs, actor.Record, 0x6007e8, table ?? handlers ?? StandardUnitHandlers); }
            catch (ActionNotDriven e) { throw new InvalidOperationException($"The original brain needs: {e.Message}"); }
        }
        finally
        {
            if (reused) { _reusableActionWorld = world; _reusableActionRegs = regs; }
        }
        if (actor.Holding) KeepPlace(actor);   // G196
        uint targetId = BitConverter.ToUInt32(actor.Record, 0x1c); actor.MirroredTarget = targetId;
        if (targetId != actor.Target) { actor.Target = targetId; if (targetId != 0 && actor.Goal != null) { actor.ResumeGoal = actor.Goal; actor.Goal = null; } }
        // The walk of an AI worker ended (8273: AH = 1 after a failed 73F5, or arrival): no request, no step, state not 1 -> the goal is gone (the original has no goal of its own; here it mirrors +22/+23).
        if (actor.Worker && actor.Goal != null && RecordLed(actor) && (actor.Record[0x2d] >> 4) != 2 && (actor.Record[0x2d] & 15) != 2 && (actor.Record[0x14] & 7) != 1 && (actor.Record[0x14] & 0x40) == 0)
        { actor.Goal = null; actor.Route.Clear(); }
        // A walk request (+2D high nibble 2, the point +22/+23): the goal of the order; 7FA7 searches the route to it itself.
        if ((actor.Record[0x2d] >> 4) == 2 || (actor.Record[0x2d] & 15) == 2)
        {
            var goal = new Vector2I(actor.Record[0x22], actor.Record[0x23]);
            // A new point does not take the old route away: 8CA1 gives it back (8120) at the unit's next action. ADAPTER: with the path help the port drops it at once.
            if (actor.Goal != goal) { actor.Goal = goal; if (FlowHelps(actor)) actor.Route.Clear(); }
        }
        else if (actor.Team == 0 && (actor.Record[0x14] & 0x47) == 0) actor.Goal = null;   // ADAPTER: Goal is a mirror of the port (the mark on the map, BlocksPassage); idle without a request = no order («Стоять»)
    }

    /// <summary>Runs the unit step 8227 for the actor on a copy of its record; returns what was missing (null = the step ran through).</summary>
    public string? TryUnitStep(SkirmishActor actor, out byte[] record)
    {
        record = (byte[])actor.Record.Clone(); var world = new SkirmishActionWorld(this, actor, record);
        try { OriginalUnitActions.F8227(world, new ActionRegs { Esi = actor.Id }, record, 0x6007e8, StandardUnitHandlers); return null; }
        catch (ActionNotDriven e) { return e.Message; }
    }

    private sealed class SkirmishActionWorld(Skirmish battle, SkirmishActor actor, byte[] record) : IUnitActionWorld
    {
        public bool Damage(byte[] target, int amount) => battle.ExtendedReceiver?.Invoke(target, amount) == true; // C167
        private static readonly bool BrainCallsEnv = System.Environment.GetEnvironmentVariable("BRAIN_CALLS") == "1";   // G196
        private static readonly bool BrainCallsWorkersEnv = System.Environment.GetEnvironmentVariable("BRAIN_CALLS_WORKERS") == "1";   // G196
        internal void Reset(SkirmishActor a, byte[] r)   // G196: reset all per-step state for reuse
        {
            actor = a; record = r;
            _g512 = 0; _g516 = 0; _g51a = 0; _g51e = 0; _g522 = 0;
            G1C9F = 0; G50E = 0; Fs13D = 0; Fs10 = 0; Fs17F = 0; G1C61 = 0; Pushed = 0;
            Created = null; Boarded = null; Handed = null; _stats = null; _start = null; _part = null; _digging = false;
            _orderGlobals.G512 = 0; _orderGlobals.G516 = 0; _orderGlobals.G51A = 0; _orderGlobals.G51E = 0; _orderGlobals.G522 = 0;
        }
        private static T No<T>(string what) => throw new ActionNotDriven(what);
        /// <summary>9727 (an effect at ECX, EDX: BL the type, AL the army, BH the layer) for the callers that make one; without it the call is not driven.</summary>
        public Action<ActionRegs>? Effect9727 { get; init; }
        /// <summary>98DB (the object leaves its chain) and 1416B (the sound EAX of the object) for 12D08; without them the calls are not driven.</summary>
        public Action? Detach { get; init; }
        public Action<uint>? ObjectVoice { get; init; }
        public void Call(uint address, ActionRegs g)
        {
            if (address == 0xffff0000) { g.Al = 0; g.Zf = true; return; }
            if (BrainCallsEnv && (actor.Id == 99 || ((actor.Worker || IsBird(actor)) && BrainCallsWorkersEnv))) System.Console.Error.WriteLine($"C {address:X} al={g.Al:X} ah={g.Ah:X}");   // G196
            switch (address)
            {
                // G196: direct dispatch for the hottest unit brain & order handlers (avoids ActionDelegates dictionary + delegate invoke)
                case 0x8273: OriginalUnitActions.F8273(this, g, record); return;
                case 0x82c3: OriginalUnitActions.F82C3(this, g, record); return;
                case 0x839f: OriginalUnitActions.F839F(this, g, record); return;
                case 0x843e: OriginalUnitActions.F843E(this, g, record); return;
                case 0x8e81: OriginalUnitActions.F8E81(this, g, record); return;
                case 0x8ec7: OriginalUnitActions.F8EC7(this, g, record); return;
                case 0x8f70: OriginalUnitActions.F8F70(this, g, record); return;
                case 0x8ca1: case 0x8cbb: case 0x8d0b: case 0x8d1a: case 0x8d3e: case 0x8d89: OrderCall(address, g); return;
                case 0x8c98: record[0x2d] &= 0x0f; g.Zf = record[0x2d] == 0; return;   // clear a pending request
                case 0x12406:   // the visit of the object EDI: a dead one or one without DAT[40] 20000h answers AL = 0, ZF = 0; else its WRK script with AH = 8 (an item on the ground: ZF = 1 and its code; a jug or a chest: OriginalContainer.Visit)
                {
                    var box = battle.Find(g.Edi);
                    if (box == null || (sbyte)box.Record[0x19] <= 0 || (BitConverter.ToUInt32(box.Parameters, 0x40) & 0x20000) == 0) { g.Eax &= 0xffff0000; g.Ah = 0xff; g.Zf = false; return; }
                    if (IsManuscript(box))   // the manuscripts (ARMY__03.WRK 2710/2780/278D, AH = 8): a taken page leaves AH = 0, ZF = 1 (XOR AH,AH), a refused one AH = FFh, ZF = 0
                    {
                        ushort ax = OriginalObjectScripts.Manuscript(new GroundItemWorld(battle), box.Record, 8, 0, record[3]);
                        g.Al = (byte)ax; g.Ah = (byte)(ax >> 8); g.Zf = (ax >> 8) == 0; return;
                    }
                    if (box.Source.TemplateFile == "ARMY__03.DAT" && box.Source.TemplateIndex == 29)   // the chest with the birds (2A6B): any AH but 0 and 1 is MOV AL,1 / RET after CMP AH,1 — AL = 1, AH = 8, ZF = 0
                    {
                        g.Al = 1; g.Ah = 8; g.Zf = false; return;
                    }
                    if (!IsVisitable(box)) throw new ActionNotDriven($"12406: the script AH = 8 of {box.Source.TemplateFile} {box.Source.TemplateIndex}");
                    var (al, zf) = VisitScript(box);
                    g.Al = al; g.Zf = zf; return;
                }
                case 0x1243a:   // the item AL for the participant AH (the ported 1243A: the handler AH = 2 consumes it or it takes the first free slot +CD)
                {
                    byte item = g.Al;
                    var (al, zf) = item < battle.ItemTable.Count ? battle.PickUp(item, g.Ah) : ((byte)0, true);
                    g.Al = al; g.Zf = zf; return;
                }
                case 0x8c1e:   // the unit at rest faces the object EDI: a pending request (+2D & 0Fh) is cleared (8C98, OR AL,FFh: ZF = 0); else 960B toward the object's point, and a unit not yet facing it asks for the turn (+2D high nibble 1)
                {
                    if ((record[0x2d] & 0x0f) != 0) { record[0x2d] &= 0x0f; g.Eax |= 0xff; g.Zf = false; return; }
                    var o = ObjectAt(g.Edi); uint edi = g.Edi;
                    g.Eax = BitConverter.ToUInt32(o, 4); g.Ebx = BitConverter.ToUInt32(o, 8); Call(0x960b, g); g.Edi = edi;
                    if (!g.Zf) record[0x2d] = (byte)((record[0x2d] & 0x0f) | 0x10);
                    return;
                }
                case 0x8c7c: record[0x22] = 0xff; record[0x2d] = (byte)((record[0x2d] & 0x0f) | 0x30); g.Zf = false; return;   // request 3: the swing
                case 0x9064 when Siege:   // 9064 (8917: the crew AL of the army AH gets out): the ported spot finder with AC63; found: ZF = 0, BL the layer, BH the direction, ECX, EDX the point (90DF..90E8), EAX kept
                {
                    var crew = battle.ArmyTemplate(g.Ah, g.Al);
                    var spot = OriginalSpotFinder.Find(record, crew, actor.Parameters, battle._terrainCatalog.NextRandomByte, (layer, x, y) => battle.ExitPlace(crew, layer, x, y, out _) == 0);
                    if (!spot.Found) { g.Zf = true; return; }
                    g.Ecx = spot.X; g.Edx = spot.Y; g.Bl = spot.Layer; g.Bh = spot.Direction; g.Zf = false; return;
                }
                case 0xa758 when Siege:   // A758 (8917): the object BL of the army AL for the owner AH on the plane BH at (ECX, EDX); ZF = 1 and EDI = it when made
                {
                    var crew = battle.CreateCrew(g.Al, g.Ah, g.Bl, g.Bh, g.Ecx, g.Edx, (byte)Pushed);
                    if (crew == null) { g.Zf = false; return; }
                    Created = crew; g.Edi = crew.Id; g.Zf = true; return;
                }
                case 0xc0f6: DigStep(g); return;   // 877F of the worker: the pit is paid from the stores of the participant
                case 0xd363:   // D363 (C0F6): may the template AL of the army AH stand in the cell (CL, CH) for the participant BL: ZF = yes, CF = an object on the plane (EDI), ECX, EDX the point
                {
                    var template = battle.ArmyTemplate(g.Ah, g.Al); byte index = g.Al, army = g.Ah; var check = new SkirmishBuildCheckWorld(battle, g.Bl);
                    uint x = (uint)(g.Cl << 5) + (uint)((template[3] << 4) & 0x10), y = (uint)(g.Ch << 5) + (uint)((template[4] << 4) & 0x10);
                    int place = battle.ExitPlace(template, (byte)(template[0x77] & 3), x, y, out var obstacle);
                    g.Edi = obstacle is null ? 0 : battle.ActorOfRecord(obstacle)?.Id ?? No<uint>("D363: an obstacle without an actor");
                    g.Ecx = x; g.Edx = y; g.Cf = place == 2; g.Zf = place == 0 && OriginalBuildCheck.InRange(check, template, g.Bl, x, y) && check.Hook(index, army, x, y); return;
                }
                case 0xa758 when _digging:   // A758 (C0F6): the pit; ZF = 1 and EDI = it when made
                {
                    var pit = battle.CreatePit(g.Al, g.Ah, g.Bl, g.Bh, g.Ecx, g.Edx);
                    g.Zf = pit != null; if (pit != null) g.Edi = pit.Id; return;
                }
                case 0x9e41: g.Eax = battle._terrainCatalog.NextRandomByte(); return;   // random stream [19EB]
                case 0x9727 when Effect9727 != null: Effect9727(g); return;
                case 0x98db when Detach != null: Detach(); return;
                case 0x1416b when ObjectVoice != null: ObjectVoice(g.Eax); return;
                case 0x9e55: g.Eax = battle._terrainCatalog.NextSecondaryByte(); return;   // random stream [19EC]
                case 0x68bd: g.Edx = TemplateBase + g.Edi; return;
                case 0xd182: ScriptCall(g); return;
                case 0x12588: battle.DropItems((byte)(g.Eax >> 8), (byte)g.Ecx, (byte)(g.Ecx >> 8)); return;   // 8A54: every item of the owner AH falls on the cell CL, CH (the ported 12546/12588 of the ground items)
                case 0x4473: return;   // 8A54's 4473 returns at once for [1CAD] = -1: the skirmish has no rotation of the participants' turns (the same assumption as its 44C0, Skirmish.Update)
                case 0x8b5e: Reach(g); return;
                case 0x8120: actor.Route.Clear(); return;   // the route is given back: 12BD8 of a flying raven that gets a new point
                case 0x8db0:   // the entry point of a visitor into the object EDI (OriginalWorkerDelivery): ECX, EDX the point in pixels, AL = 1 at the centre, BL = 0 inside the map (else AL = FFh)
                {
                    var other = battle.ResolveMovementObject(g.Edi - PoolBase);
                    var point = OriginalWorkerDelivery.Approach(actor.Parameters, other.Template, BitConverter.ToUInt32(other.Record, 4), BitConverter.ToUInt32(other.Record, 8), (uint)battle.Map.Width * 32, (uint)battle.Map.Height * 32);   // the ported 8DB0
                    g.Al = point.IsCenter ? (byte)1 : (byte)0; g.Ecx = point.X; g.Edx = point.Y;
                    bool inside = point.Valid;
                    if (inside) g.Ebx &= 0xffffff00; else g.Al = 0xff;
                    g.Zf = inside; return;   // ZF = BL is 0: the entry point lies inside the map (8F70 stops otherwise)
                }
                case 0x9b86:   // the gap between the footprints of the unit (ESI) and the object EDI
                {
                    var other = battle.ResolveMovementObject(g.Edi - PoolBase);
                    g.Eax = OriginalWorkerApproach.FootprintGap(record, other.Record, actor.Parameters, other.Template); return;
                }
                case 0x7a36: Probe(g); return;
                case CarrierZero: Carrier(g); return;
                case HordeCarrierZero: Carrier(g, horde: true); return;
                case 0x1eca0: g.Zf = OriginalAiResearch.FirstObject(battle.AiChain(g.Al), g.Ecx, g.Edx) == null; if (!g.Zf) g.Al = 0xff; return;   // 1ECA0 (89F1): a living object of the class ECX/EDX in the chain of AL
                case 0x22e46: battle.Ai22E46(g, at => ArmyTable((byte)(at >> 8)) + (at & 0xff) * 0xab); return;
                case 0xbe2e: OriginalUnitActions.FBE2E(this, g, record); return;
                case LeaderBuildHandler: battle.LeaderBuild(actor); record[0x0f] &= 0xef; g.Al = 0; g.Zf = true; return;   // 1197: FS:51 = AFDB (EDX = 6), then +0F &= EFh and 1182 xor al, al (ZF = 1: the action ends)
                case OreHandler: g.Zf = OriginalOreRules.CarrierStep(record, g.Bl != 0, new MiningWorld(battle, actor, this)); return;   // 86B6 over the skirmish (the services of MiningWorld)
                case 0xc439:   // the ported C439 (OriginalUnitActions.FC439) over the pool of the objects of the owner (SkirmishObjectPool, the chain in the order of the original: pointer = ChainBase + the offset in the pool, the stride is +10h of the record)
                {
                    int owner = record[3]; var pool = battle.ObjectPool;
                    foreach (var o in battle.Actors) if (o.Record[3] == owner)
                    {
                        if (o.PoolRecord == -1) o.PoolRecord = pool.OffsetOf(o.Source);
                        if (o.PoolRecord >= 0 && o.Record.Length >= 0x10) pool.Store(o.PoolRecord, o.Record, o.Record[0], o.Record[0xe]);
                    }
                    var live = battle.Actors.Where(o => o.Record[3] == owner).Select(o => o.PoolRecord).ToHashSet();
                    foreach (int at in pool.Chain(owner)) if (!live.Contains(at)) pool.Bury(at);   // a record without an actor is a dead object
                    _part = new byte[0x20]; BitConverter.GetBytes(ChainBase + pool.End(owner)).CopyTo(_part, 9); BitConverter.GetBytes(ChainBase + pool.Hint(owner)).CopyTo(_part, 0xe);   // G193
                    OriginalUnitActions.FC439(this, g, record);
                    int found = g.Edi >= ChainBase ? (int)(g.Edi - ChainBase) : -1;
                    g.Edi = found < 0 ? 0 : battle.Actors.FirstOrDefault(a => a.PoolRecord == found)?.Id ?? 0; g.Zf = g.Edi == 0; return;
                }
                case 0xc331: OriginalUnitActions.FC331(g); return;
                case 0xd101:   // the class of the cell (CL, CH): the descriptor of its tile & F07h (the timber is 1)
                {
                    int cell = g.Ch * battle.Map.Width + g.Cl;
                    g.Eax = cell < battle.Map.Cells.Length ? OriginalForestryRules.Property(battle._properties, battle.Map.Cells[cell]) & 0xf07 : 0; if (g.Eax == 0x801 && battle.Rules.ClearBushes && actor.Worker) g.Eax = 1; return;
                }
                case 0xc35f:   // the search for a tile of the class AL around the unit: the map of the skirmish stands in the data segment [18DE] width, [18E2] height, [18EE] the table of the cells
                {
                    var ds = Ds; BitConverter.GetBytes((uint)battle.Map.Width).CopyTo(ds, 0x18de); BitConverter.GetBytes((uint)battle.Map.Height).CopyTo(ds, 0x18e2);
                    BitConverter.GetBytes(TerrainBase).CopyTo(ds, 0x18ee); ds[0x273f] = actor.Parameters[3]; ds[0x2740] = actor.Parameters[4];
                    OriginalUnitActions.FC35F(this, g, record); return;
                }
                case 0xcfac:   // AX = 201h, CX = 101h: the timber of the cell (DL, DH) is felled (the forest tile becomes ground); other stamps are not driven
                {
                    if ((g.Eax & 0xffff) != 0x201 || (g.Ecx & 0xffff) != 0x101) throw new ActionNotDriven($"CFAC {g.Eax & 0xffff:X}/{g.Ecx & 0xffff:X}");
                    if (battle.Bush(new Vector2I(g.Dl, g.Dh))) return;   // 123D3 follows and clears it
                    if (battle._terrainCatalog.ClearTimber(battle.Map.Cells, battle.Occupancy.Width, battle.Occupancy.Height, g.Dl, g.Dh) > 0) battle.TerrainRevision++;
                    battle.TreeFelled(new Vector2I(g.Dl, g.Dh)); return;
                }
                case 0x123d3:   // the worker takes the cargo AL: 3 is timber (the script 7F5 of ARMY__02: +0E = 0Bh, the carrier; A77 of ARMY__01: +0E = 10h)
                {
                    if (g.Al != 3) throw new ActionNotDriven($"123D3 cargo {g.Al}");
                    if (battle.ClearBush(actor)) { g.Zf = true; return; }
                    battle.FellOnWorkers(actor, new Vector2I(record[0x32], record[0x33]));   // every load: the falling tree may strike a worker in its cell (the flow adapter, user 22.11)
                    if (battle.WorkerScript(actor).Horde)
                    {
                        // 123D3: a living worker whose template has the flag 20000h gets AH = 7 of its own script (A77: +31 = 3, +0E = 10h, the init of B4F, +14 = (+14 and 7) or 60h); otherwise AL = FFh
                        if ((sbyte)record[0x19] <= 0 || (BitConverter.ToUInt32(actor.Parameters, 0x40) & 0x20000) == 0) throw new ActionNotDriven("harvest callback rejected the worker");
                        OriginalUnitScript.Worker(new WorkerInit(battle, actor), record, 7, 0, 0, 3);
                        g.Zf = true; return;
                    }
                    var loaded = Convert.FromHexString(battle._templates.Armies["ARMY__02.DAT"].Templates[11].RawRecordHex);
                    if (!OriginalWorkerDelivery.GrantTimber(record, actor.Parameters, loaded, battle._terrainCatalog.NextRandomByte())) throw new ActionNotDriven("harvest callback rejected the worker");
                    battle.ApplyWorkerTemplate(actor); g.Zf = true; return;   // +1C stays as it was (the sawmill of the last load) until 8659 finds a receiver
                }
                case HuntHandler: OriginalFauna.Hunt(new FaunaView(this, g), record, true); return;
                case Phantom32Handler: OriginalObjectScripts.Phantom32Idle(new Phantom32View(this, g), record); return;
                case WoundOnlyHandler: OriginalFauna.Hunt(new FaunaView(this, g), record, false); return;
                case 0xd895:   // the enemy search of the unit: AL != 0 takes the radius of a unit that moves; EDI the best target, EAX the count of enemies, EBX of the others, ZF = no target
                {
                    var found = battle.FastTick   // G196
                        ? battle.FindEnemyFast(actor.Id, record, actor.Parameters, g.Al != 0, record[3], actor, out _)
                        : OriginalTargetRules.FindEnemy(actor.Id, record, actor.Parameters, g.Al != 0, new Skirmish.SearchWorld(battle, record[3], actor));
                    g.Eax = found.Enemies; g.Ebx = found.Others; g.Edi = found.Target; g.Zf = found.Target == 0; return;
                }
                case 0x43b0:   // the footprint of the unit at its place: EAX = its reference, 0 = removed
                {
                    uint x = BitConverter.ToUInt32(record, 4), y = BitConverter.ToUInt32(record, 8);
                    battle.Occupancy.WriteFootprint(actor.Parameters[3], actor.Parameters[4], record[0x0d], x, y, g.Eax); g.Edx = g.Eax; return;
                }
                case 0x43e5:   // the footprint of the object ESI (its template's DAT[03] × DAT[04]) at its place: EAX = the reference, 0 = removed (CAEE: a building takes the soldier at its entry)
                {
                    var o = battle.ActorOf(g.Esi) ?? No<SkirmishActor>($"43E5 object {g.Esi:X}");   // the dead too: CB21
                    if (Siege && o != actor) Boarded = o;   // CAEE of 8917: the visitor the machine takes
                    battle.Occupancy.WriteFootprint(o.Parameters[3], o.Parameters[4], o.Record[0x0d], BitConverter.ToUInt32(o.Record, 4), BitConverter.ToUInt32(o.Record, 8), g.Eax);
                    g.Ecx = g.Eax; g.Edx = g.Eax; return;
                }
                case 0xac63:   // AC63 for the template AL of the army AH on the plane BL & 3 at (ECX, EDX): ZF = the place is free (CB21: the building lets the soldier it holds out at his place)
                {
                    int place = battle.ExitPlace(battle.ArmyTemplate(g.Ah, g.Al), g.Bl, g.Ecx, g.Edx, out var obstacle);
                    g.Edi = obstacle is null ? 0 : battle.Actors.FirstOrDefault(a => a.Record == obstacle)?.Id ?? 0; g.Zf = place == 0; g.Cf = place == 2; return;
                }
                case 0x219c3:   // the area DL x DH round the cell (CL, CH) clipped to the map: CL, CH the first cell, DL, DH the last one
                {
                    var area = OriginalTargetRules.Clip(g.Cl, g.Ch, g.Dl, g.Dh, (byte)battle.Map.Width, (byte)battle.Map.Height);
                    g.Cl = area.Left; g.Ch = area.Top; g.Dl = area.Right; g.Dh = area.Bottom; return;
                }
                case 0x10ad2:   // 10AD2 (881B): a free place for the template AL of the army AH on the plane BL near (ECX, EDX): ZF = found, ECX, EDX the point tried last
                {
                    var template = battle.ArmyTemplate(g.Ah, g.Al); byte plane = g.Bl;
                    var (found, x, y) = OriginalCreationPlacement.Search(battle._terrainCatalog.NextRandomByte, battle._terrainCatalog.NextSecondaryByte, (uint)battle.Map.Width * 32, (uint)battle.Map.Height * 32, template, g.Ecx, g.Edx,
                        (px, py) => battle.ExitPlace(template, plane, px, py, out _) switch { 0 => BuilderProbe.Clear, 2 => BuilderProbe.Blocked, _ => BuilderProbe.Rejected });
                    g.Ecx = x; g.Edx = y; g.Zf = found; return;
                }
                case 0xae3a:   // AE3A of the object ESI (CB21 turns the soldier it lets out): the record of that object, not of this world's unit
                {
                    // CB21 does not look at +19: a soldier who bled to death inside the building (912E) is let out all the same, his record is still in the pool after 98DB and his reference takes the cell of the entry for good
                    var o = battle.ActorOf(g.Esi) ?? No<SkirmishActor>($"AE3A object {g.Esi:X}");
                    OriginalUnitActions.FAE3A(this, g, o.Record); return;
                }
                case 0xd1ba when Siege:   // D1BA (8917, 89EA): the machine ESI passes to the participant AL of the crew it took (Skirmish.HandOver); the script goes on with its record (103B: +0F = 7, 8227)
                {
                    if (g.Esi != actor.Id) No<int>($"D1BA object {g.Esi:X}");
                    g.Zf = battle.HandOver(actor, g.Al); return;
                }
                case 0xd1ba when Capture:   // D1BA: the building ESI passes to the participant AL (CC00, the soldier inside has held it 32h updates; Skirmish.HandOver)
                {
                    if (g.Esi != actor.Id) No<int>($"D1BA object {g.Esi:X}");
                    var old = record.ToArray();
                    if (!battle.HandOver(actor, g.Al)) { g.Zf = false; return; }
                    if (battle.HandedCopy is { } copy) { Handed = copy; g.Esi = actor.Id; g.Zf = true; return; }   // the script goes on with the old record to the end of the turn (Skirmish.EndSplitTurn)
                    // the original copies the record into the chain of the new owner and CB77 goes on with the old one (its +3, +22): the actor keeps the copy (Handed) once CB77 is done
                    Handed = record.ToArray(); old.CopyTo(record, 0); g.Esi = actor.Id; g.Zf = true; return;
                }
                case 0x1eaed when Capture:   // 1EAED: the first free record of the list at EDI (20 of 15h; CB77: the military list +1AB of the old owner, mode 9 = the building was taken, EBP = it)
                {
                    var stats = Stats; int at = (int)(g.Edi - BitConverter.ToUInt32(Ds, 0x6ba)); g.Ah = 0;
                    for (; g.Ah < 0x14; g.Ah++, at += 0x15)
                    {
                        if (stats[at] != 0xff) continue;
                        stats[at] = g.Al; stats[at + 1] = g.Bl; stats[at + 3] = g.Bh; stats[at + 4] = g.Cl; stats[at + 5] = g.Ch; stats[at + 6] = g.Dl; stats[at + 7] = g.Dh;
                        BitConverter.TryWriteBytes(stats.AsSpan(at + 8), g.Ebp); g.Bh = 0; stats[at + 2] = 0; stats[at + 0x14] = 0;
                        Array.Clear(stats, at + 0x0c, 8); return;
                    }
                    g.Ah = 0xff; return;
                }
                case 0x9688:   // the direction (0..7, FFh = the same point) from the unit (ESI) to the point (EAX, EBX): AL
                    g.Eax = (g.Eax & 0xffffff00) | OriginalMotionPreparation.DirectionToward(BitConverter.ToUInt32(record, 4), BitConverter.ToUInt32(record, 8), g.Eax, g.Ebx); return;
                case 0x9653: g.Zf = OriginalMotionPreparation.TurnToward(record, g.Ah, actor.Parameters); return;   // the turn step toward the direction AH (ZF = it faces it)
                case 0x960b:   // the heading toward the point (EAX, EBX; 32 pixels per cell) and the turn step 9653 (ZF = faces it)
                {
                    byte heading = OriginalMotionPreparation.DirectionToward(BitConverter.ToUInt32(record, 4), BitConverter.ToUInt32(record, 8), g.Eax, g.Ebx);
                    g.Zf = OriginalMotionPreparation.TurnToward(record, heading, actor.Parameters); return;
                }   // the template of the object EDI: its pointer carries the object (ObjectAt)
            }
            if (!ActionDelegates.TryGetValue(address, out var function)) throw new ActionNotDriven($"call {address:X} (not ported or not mapped)");
            try { if (function is ActionWith with) with(this, g, record); else ((ActionWithout)function)(this, g); }
            catch (ActionNotDriven inner) { throw new ActionNotDriven($"{inner.Message} (in {address:X})"); }
        }
        /// <summary>D182: the script of the template of the object ESI is called with AH as the request (tail jump). The scripts of the standard units (ARMY__01 0, 7F, 4F0; ARMY__02 11B4) answer only AH 0, 1 and 2 (<see cref="OriginalUnitScript"/>) and return at once for the others;
        /// the other scripts (buildings, workers) are not driven yet and are named.</summary>
        private void ScriptCall(ActionRegs g)
        {
            var target = battle.ResolveMovementObject(g.Esi - PoolBase); uint offset = BitConverter.ToUInt32(target.Template, 0x3b);
            string file = battle.ArmyFileName(target.Record[0]);
            bool standardUnit = offset is 0 or 0x7f or 0x4f0 or 0x11b4 or 0xdef or 0x7f5 or 0xa77;   // 7F5 / A77 (the workers): Worker2 / Worker do nothing for AH = 5, like the standard units
            if (standardUnit && g.Ah > 2) return;
            // The building scripts (OriginalBuildingScripts.Run): the kind k by the file and the offset of the script (ARMY__02.WRK 354 = building R, the lumbermill: k 11).
            if (g.Ah == 5 && BuildingKinds.TryGetValue((file, offset), out int kind))
            {
                var visitor = actor.Record;   // D182 is called with EDX = the visiting unit (8A7F)
                var script = new BuildingScriptWorld(actor);
                uint al = OriginalBuildingScripts.Run(script, target.Record, 5, 0, kind, visitor, out bool zf);
                g.Al = (byte)al; g.Zf = zf; return;
            }
            // AH = 5 of every other script of the six WRK files (read from the bytes, 22.12): the chests ARMY__03 29 and 33 answer AL = 1, the rest falls through its «cmp ah» to ret; ZF = 0 of the last comparison, nobody is let in.
            if (g.Ah == 5) { if (file == "ARMY__03.DAT" && offset is (0x2a6b or 0x2c6d)) g.Al = 1; g.Zf = false; return; }
            throw new ActionNotDriven($"script {file}:{offset:X} AH={g.Ah}");
        }
        private static readonly Dictionary<(string, uint), int> BuildingKinds = new() { [("ARMY__01.DAT", 0xfe)] = 0, [("ARMY__02.DAT", 0xfe)] = 9, [("ARMY__01.DAT", 0x6d4)] = 4, [("ARMY__02.DAT", 0xcb9)] = 14, [("ARMY__02.DAT", 0x354)] = 11, [("ARMY__01.DAT", 0x896)] = 6, [("ARMY__02.DAT", 0x524)] = 13, [("ARMY__02.DAT", 0xf86)] = 20, [("ARMY__02.DAT", 0x1462)] = 21, [("ARMY__02.DAT", 0x154e)] = 23 };
        /// <summary>The services a building script uses for the visitor test (AH = 5): the flags of the template of the visitor; the others are named when asked.</summary>
        private sealed class BuildingScriptWorld(SkirmishActor visitor) : IBuildingScriptWorld
        {
            private static T No<T>(string what) => throw new ActionNotDriven($"building script: {what}");
            public void Service(int slot, BuildingRegs g) => No<int>($"FS:{slot:X}");
            public (byte[] Participant, byte[] Template, uint Pointer) Participant6D() => No<(byte[], byte[], uint)>("FS:6D");
            public byte[] DispatchTemplate() => No<byte[]>("dispatch template");
            public uint TemplateFlags71() => BitConverter.ToUInt32(visitor.Parameters, 0x40);
            public (bool Zf, byte[] Object, uint Flags) Service79() => No<(bool, byte[], uint)>("FS:79");
            public byte[] Service1B7(byte al) => No<byte[]>("FS:1B7");
            public byte Random() => No<byte>("FS:109");
            public void Appearance(byte army) => No<int>("FS:4D");
            public void Voice() => No<int>("FS:D1"); public void Vitals() => No<int>("FS:DD"); public void Service115() => No<int>("FS:115");
            public uint TemplateFlagsA1() => No<uint>("FS:A1");
            public byte[] Created => No<byte[]>("created"); public uint CreatedRel => No<uint>("created"); public uint Edi75Rel => No<uint>("FS:75");
            public byte Tick => No<byte>("tick"); public byte ParticipantCount => No<byte>("participants"); public uint ParentAddress => No<uint>("parent");
            public void ServiceC5(byte[] r) => No<int>("FS:C5"); public void Actions() => No<int>("FS:E1");
            public uint RecordAddress => No<uint>("record address");
            public void BeforeHandler(int state, uint ebx, uint handler, uint ecx) => No<int>("handler");
            public bool AfterHandler(bool handlerZf) => No<bool>("handler");
        }
        /// <summary>ARMY__02.WRK 986, the state 0 of the carrier: a hit (+17 bit 0) sends it back to the worker (9B2); with the cargo and +2E = 0 it requests the state 4; ZF = (BL = 40h).
        /// The horde's carriers (ARMY__01.WRK BD1 / C9E) only test the hit and return through BE9 / CB0.</summary>
        private void Carrier(ActionRegs g, bool horde = false)
        {
            if (OriginalCarrierRules.Step(record, (byte)g.Bl, out bool zf, horde)) { ReturnToWorker(horde); g.Al = 0; g.Zf = true; return; }
            g.Zf = zf;
        }
        /// <summary>9B2: +0E = 0Ah (the worker 7F5), its init (+20 = FFh, +0F = 3Fh, +2E random), +14 = 58h, +15 = 0; a cargo still carried is dropped. The horde (BE9 / CB0): +0E = 0Fh, the init of A77 (+0F = 1Fh), +14 and +15 are kept.</summary>
        internal void ReturnToWorker(bool horde)
        {
            var unit = new WorkerInit(battle, actor);
            battle._returnTable = battle.BrainHandlers(actor);
            // 7F5 AH = 0 (verified: unit-scripts.json): +20 = FFh, +0F = 3Fh, the template FS:4D, +2E random; A77 AH = 0 the same with +0F = 1Fh
            void Init(byte bl) { if (horde) OriginalUnitScript.Worker(unit, record, 0, bl, 0); else OriginalUnitScript.Worker2(unit, record, 0, bl, 0); }
            bool ore = battle.WorkerScript(actor).Offset is 0x9ed or 0xc1c;
            OriginalCarrierRules.Return(record, Init, (army, type, x, y) => battle.RequestEffect(army, type, x, y, record, (uint)Math.Max(0, actor.PoolRecord)), ore, horde);   // 9B2 / A9B, BE9 / CB0; the cargo effect FS:19 (1Ah / 26h, 1Bh / 1Ch) goes to the effect pool of the skirmish (Skirmish.Fx)
            // 9B2 / BE9 leave +1C, +17 and +30 as they are: 8659 of the same update reads them and ends the delivery with the request 58h (86AC), so the worker, the horde's too, goes back to its trees. Cleared here (until 23.12),
            // the horde's worker lost its receiver, stood off by 86B6 and waited for the next order of the AI.
        }
        /// <summary>The services of the worker init 7F5 over the skirmish: FS:4D takes the template by +0E (ApplyWorkerTemplate) and its frame of the direction (AE3A), FS:109 the random byte; the rest is not called by the init.</summary>
        private sealed class WorkerInit(Skirmish battle, SkirmishActor actor) : IUnitScriptWorld
        {
            public byte Random() => (byte)battle._terrainCatalog.NextRandomByte();
            public void Appearance(byte direction) { battle.ApplyWorkerTemplate(actor); battle.Face(actor, direction); }   // 9BB: BL = +25, he goes on looking there
            public void Voice() { }
            public void Redraw() { }
            public void Vitals() { }
            public void Actions() { }
            public void Effect(byte al, byte bl, byte bh, uint ecx, uint edx) { }
            public void Service1BB() { }
        }
        /// <summary>8B5E (<see cref="OriginalCombatRules.Reach"/>): BL = 0 in reach, 1 too far, 2 too close, 3 cannot attack this target; ZF when in reach; the target is +1C of the unit.</summary>
        private void Reach(ActionRegs g)
        {
            uint reference = BitConverter.ToUInt32(record, 0x1c);
            if (reference == 0) { g.Ebx = (g.Ebx & 0xffffff00) | 3; g.Al = 0xff; g.Zf = false; return; }
            var target = battle.ResolveMovementObject(reference); var cell = new Vector2I((int)(BitConverter.ToUInt32(target.Record, 4) >> 5), (int)(BitConverter.ToUInt32(target.Record, 8) >> 5));
            byte terrain = (byte)(battle.TerrainByte(cell) & 7); if (terrain == 1 && battle.Scouted(cell, record[3])) terrain = 0;
            byte code = OriginalCombatRules.Reach(record, actor.Parameters, target.Record, target.Template, terrain, battle.RoundShots);
            g.Ebx = (g.Ebx & 0xffffff00) | code; g.Zf = code == 0; if (code != 0) g.Al = 0xff;
        }
        private const uint PlaneBase = 0x60000000;
        private static readonly (int X, int Y)[] Deltas = [(0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1)];
        /// <summary>7A36: is the cell next to the unit in direction AL (its own footprint is removed) free: ZF; when not, AL stays (7C58 pops EAX) and ECX points to the plane cell of the first blocker.</summary>
        private void Probe(ActionRegs g)
        {
            int direction = g.Al & 7;
            Ds[0x273f] = actor.Parameters[3]; Ds[0x2740] = actor.Parameters[4];
            var (free, pointer) = battle.ProbeNeighbour(actor, direction);
            if (free) { g.Zf = true; return; }
            g.Zf = false; g.Ecx = pointer == 0 ? 0 : PlaneBase + pointer;   // 7C58: OR AL,FFh sets the flags, then POP EAX restores AL: the direction stays (A38A steps it)
        }
        /// <summary>The services of 2C1D: FS:6D/17B — the participant's war mask +12 is set for the search D895 (AL = 0) and given back; the tail FS:ED = 82C3.</summary>
        private sealed class Phantom32View(SkirmishActionWorld world, ActionRegs g) : StubObjectScriptWorld("phantom 2C1D")
        {
            public override (bool Found, uint Reference) ScanMasked(byte mode, uint mask)
            {
                byte owner = world.Rec[3]; var hostile = world.Battle.Diplomacy.Hostile;
                if (owner >= hostile.Length) return (false, 0);
                uint saved = hostile[owner]; hostile[owner] = mask;
                try { var found = OriginalTargetRules.FindEnemy(world.Actor.Id, world.Rec, world.Actor.Parameters, mode != 0, new Skirmish.SearchWorld(world.Battle, owner)); if (found.Searched && !world.Battle.Rules.OldBeastState) g.Ebx = found.Others; return (found.Target != 0, found.Target); }
                finally { hostile[owner] = saved; }
            }
            public override void Handler(byte slot) { if (slot != 0xed) No<int>("Handler"); OriginalUnitActions.F82C3(world, g, world.Rec); }
        }
        /// <summary>The services of the beast scripts (OriginalFauna.Hunt) over the skirmish: the participant's war mask is the diplomacy's, the search is D895, the tails jump to the standard handlers.</summary>
        private sealed class FaunaView(SkirmishActionWorld world, ActionRegs g) : IFaunaWorld
        {
            public uint RandomA() => world.Battle._terrainCatalog.NextRandomByte();
            public void Redraw() { }
            /// <summary>EBX goes on into the tail (82C3 keeps BL in [1C9F] and asks its bit 40h at the end: set, the state +14/+15 is moved on). It is no longer the bit of the step 8227: the mask 7FFh of FS:129
            /// (BL = FFh; 100h when the voice sounds, A437: a new order then waits for the next update, docs/ai-maps.md), after the search the others of D895 (DA3B), after FS:71 = 68BD the row of the army 6CAh + 56h · army.</summary>
            private void Leaves(uint ebx) { if (!world.Battle.Rules.OldBeastState) g.Ebx = ebx; }
            public void Wounded(uint effect, uint mask) { bool heard = world.Battle.FaunaVoice(world.Actor, effect, mask); Leaves(heard && !world.Battle.Rules.OldAiMaps ? 0x100 : mask); }   // A444 (FS:129)
            public void Vitals() { }                           // 90E9 runs before the brain in UpdateUnit (TickVitals)
            public void UnitStep() => throw new ActionNotDriven("fauna UnitStep");
            public void Tail(int kind)
            {
                if (kind == 1) OriginalUnitActions.F8273(world, g, world.Rec);
                else if (kind == 2) OriginalUnitActions.F82C3(world, g, world.Rec);
                else OriginalUnitActions.F839F(world, g, world.Rec);
            }
            public byte Tick => (byte)world.Battle._globalTick;
            public uint PoolBase => 0;
            public uint Mask(byte owner) => owner < world.Battle.Diplomacy.Count ? world.Battle.Diplomacy.Hostile[owner] : 0;
            public void SetMask(byte owner, uint value) { if (owner < world.Battle.Diplomacy.Count) world.Battle.Diplomacy.Hostile[owner] = value; }
            public (bool Found, uint Target) Scan(byte al, byte owner)
            {
                var found = OriginalTargetRules.FindEnemy(world.Actor.Id, world.Rec, world.Actor.Parameters, al != 0, new Skirmish.SearchWorld(world.Battle, owner));
                if (found.Searched) Leaves(found.Others);
                return (found.Target != 0, found.Target);
            }
            public uint TemplateFlags(uint target)
            {
                if (world.Battle.Find(target) is not { } t) return 0;
                Leaves(0x6cau + t.Record[0] * 0x56u); return BitConverter.ToUInt32(t.Parameters, 0x40);
            }
            public void Sound(uint eax, uint target) { }       // the bear's death sound (A6AE): the event of the tree stays with Skirmish.AnimalDied
            public (bool None, uint Eax, uint Ebx) Spot(byte al, byte ah) => throw new ActionNotDriven("fauna Spot");
            public uint Create(byte al, byte ah, byte bl, byte bh, uint ecx, uint edx) => throw new ActionNotDriven("fauna Create");
            public void Occupy(uint reference) => throw new ActionNotDriven("fauna Occupy");
            public IReadOnlyList<byte> Children(byte owner) => throw new ActionNotDriven("fauna Children");
            public (bool Zf, uint Flags) Lookup(byte[] r) => throw new ActionNotDriven("fauna Lookup");
        }
        private Skirmish Battle => battle; private SkirmishActor Actor => actor; private byte[] Rec => record;
        private readonly OriginalUnitOrders.Globals _orderGlobals = new();
        private readonly OrderRegs _orderRegs = new();   // G196
        private OrderWorld? _orderWorld;   // G196
        /// <summary>The order helpers 8CA1..8D89 of <see cref="OriginalUnitOrders"/> (their own register and world types): the registers go over, the globals G512..G522 of this world are kept in sync.</summary>
        private bool OrderCall(uint address, ActionRegs g)
        {
            if (address is not (0x8ca1 or 0x8cbb or 0x8d0b or 0x8d1a or 0x8d3e or 0x8d89)) return false;
            var o = _orderRegs;
            o.Eax = g.Eax; o.Ebx = g.Ebx; o.Ecx = g.Ecx; o.Edx = g.Edx; o.Edi = g.Edi; o.Zf = g.Zf;
            _orderGlobals.G512 = _g512; _orderGlobals.G516 = _g516; _orderGlobals.G51A = _g51a; _orderGlobals.G51E = _g51e; _orderGlobals.G522 = _g522;
            var world = _orderWorld ??= new OrderWorld(battle, actor);
            world.Rebind(actor);
            switch (address)
            {
                case 0x8ca1: OriginalUnitOrders.Move(record, o, world); break;
                case 0x8cbb: OriginalUnitOrders.Follow(record, o, world); break;
                case 0x8d0b: OriginalUnitOrders.RequestRange(record, o); break;
                case 0x8d1a: OriginalUnitOrders.Scan(record, o, _orderGlobals, world); break;
                case 0x8d3e: OriginalUnitOrders.Scan2(record, o, _orderGlobals, world); break;
                default: OriginalUnitOrders.Decode(record, o, _orderGlobals); break;
            }
            g.Eax = o.Eax; g.Ebx = o.Ebx; g.Ecx = o.Ecx; g.Edx = o.Edx; g.Edi = o.Edi; g.Zf = o.Zf;
            _g512 = _orderGlobals.G512; _g516 = _orderGlobals.G516; _g51a = _orderGlobals.G51A; _g51e = _orderGlobals.G51E; _g522 = _orderGlobals.G522;
            return true;
        }
        private uint _g512, _g516, _g51a, _g51e; private byte _g522;
        private sealed class OrderWorld(Skirmish battle, SkirmishActor actor) : IOrderWorld
        {
            public void Rebind(SkirmishActor a) { actor = a; _collected = null; }   // G196
            public void ReleaseRoute() => actor.Route.Clear();
            /// <summary>D895 (FS:17B): AL != 0 takes the radius of a unit that moves (DAT[72]); results: EDI the best target, EAX the count of enemies, EBX of the others (ZF = no target).</summary>
            public (bool Found, uint Eax, uint Ebx, uint Edi) SearchEnemy(byte mode)
            {
                var found = battle.FastTick   // G196
                    ? battle.FindEnemyFast(actor.Id, actor.Record, actor.Parameters, mode != 0, actor.Record[3], actor, out _collected)
                    : OriginalTargetRules.FindEnemy(actor.Id, actor.Record, actor.Parameters, mode != 0, new SearchWorld(battle, actor.Record[3], actor), list => _collected = list);
                return (found.Target != 0, found.Enemies, found.Others, found.Target);
            }
            private List<uint>? _collected;
            /// <summary>DA7F over the list [1F45] that D895 (D7B1) has just collected (8D3E calls them in this order): <see cref="Skirmish.NearestLoot"/>.</summary>
            public uint Nearest(byte owner, uint x, uint y) => battle.NearestLoot(owner, x, y, _collected);
            public byte[]? Resolve(uint reference) => battle.ResolveMovementRecord(reference);
        }
        public void Out(ushort port, byte value) => No<int>("out");
        private const uint TemplateBase = 0x80000000;
        public byte[] ObjectAt(uint pointer) => pointer == 0 && Capture ? PoolStart : Handed != null && pointer == actor.Id ? Handed : pointer is >= ChainBase and < ChainBase + 0x1000000 ? ChainRecord(pointer) : pointer is >= PlaneBase and < ArmyTemplateBase ? BitConverter.GetBytes(PlaneRead(pointer)) : pointer is >= OldRecordIds and < OldRecordIds + 0x1000000 ? battle.ResolveMovementRecord(pointer) : pointer is >= ArmyTemplateBase and < TemplateBase ? actor.Tuned != 0 && pointer == ArmyTemplateBase + (uint)actor.Record[0] * 0x10000 + (uint)actor.Record[0xe] * 0xab ? actor.Parameters : battle.ArmyTemplate((byte)((pointer - ArmyTemplateBase) >> 16), (int)(((pointer - ArmyTemplateBase) & 0xffff) / 0xab)) : pointer == 0 ? No<byte[]>("object at 0") : pointer >= TemplateBase ? battle.ResolveMovementObjectTemplate(pointer - TemplateBase) : battle.ResolveMovementRecord(pointer);
        /// <summary>The bytes at the very start of the pool: the building whose +1C the tail of 42BB has cleared (4360..436E: the soldier inside has died) still counts, and CC0C / CBE3 add the pool's base to the 0. The first record stands
        /// one byte behind the base (docs/original-occupancy.md), so +3 there is its byte +2 and +19h its byte +18h.</summary>
        private byte[] PoolStart
        {
            get
            {
                if (_start != null) return _start;
                _start = new byte[0x36];
                if (battle.FirstOfPool() is { } first) first.AsSpan(0, Math.Min(0x35, first.Length)).CopyTo(_start.AsSpan(1));
                return _start;
            }
        }
        private byte[]? _start;
        private byte[] ChainRecord(uint pointer) { int offset = (int)(pointer - ChainBase); return battle.ObjectPool.Record(offset, (int)System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(battle.ObjectPool.Record(offset, 0x14)[0x10..])).ToArray(); }
        public byte[] Template => actor.Parameters;
        public bool OwnForTarget => battle.Rules.OldBeaten;
        /// <summary>CB77 may hand the building over (D1BA), count the capture in the statistics [6BA] and file the request 9 (1EAED): only the world of FS:BD drives these.</summary>
        public bool Capture { get; init; }
        /// <summary>8917 of a siege machine: the world drives its 9064 and A758 (the crew that gets out, <see cref="Created"/>).</summary>
        public bool Siege { get; init; }
        public SkirmishActor? Created { get; private set; }
        public uint Pushed { get; set; }
        /// <summary>The visitor an empty machine took (CAEE; 89BD then sets its +19 = 0).</summary>
        public SkirmishActor? Boarded { get; private set; }
        /// <summary>The record of the building after D1BA (the copy in the new owner's chain), put into the actor by <see cref="CommitCapture"/>.</summary>
        public byte[]? Handed { get; private set; }
        private byte[]? _stats;
        /// <summary>[6BA]: the AI blocks of the participants (1A35h each) side by side; <see cref="CommitCapture"/> writes them back.</summary>
        public byte[] Stats
        {
            get
            {
                if (!Capture) return No<byte[]>("Stats");
                if (_stats != null) return _stats;
                _stats = new byte[SkirmishObjectPool.Owners * 0x1a35];
                for (int k = 0; k < SkirmishObjectPool.Owners && k < battle._aiBlocks.Length; k++) battle._aiBlocks[k]?.AsSpan(0, Math.Min(0x1a35, battle._aiBlocks[k].Length)).CopyTo(_stats.AsSpan(k * 0x1a35));
                return _stats;
            }
        }
        public void CommitCapture()
        {
            if (_stats != null)
                for (int k = 0; k < SkirmishObjectPool.Owners && k < battle._aiBlocks.Length; k++)
                    if (battle._aiBlocks[k] is { } block) _stats.AsSpan(k * 0x1a35, Math.Min(0x1a35, block.Length)).CopyTo(block);
            if (Handed != null && battle.HandedCopy == null) Handed.CopyTo(record, 0);
            if (_start != null && battle.FirstOfPool() is { Length: > 0x18 } first) first[0x18] = _start[0x19];
        }
        public uint PoolBase => 0;
        public uint G512 { get => _g512; set => _g512 = value; }
        public uint G51A => _g51a; public uint G51E => _g51e;
        public byte G1C9F { get; set; } public byte G522 => _g522;
        public uint G50E { get; set; }
        public byte[] PartOf(byte owner) => _part ?? (WarMasks ? battle.WarView(owner) : No<byte[]>("PartOf"));
        /// <summary>DBAE of a pit reads the war mask +12 of the participants, nothing else of them.</summary>
        public bool WarMasks { get; init; }
        /// <summary>[1C49] = the template of this very object, not the one of the catalog: the script 1078 has raised its DAT[48]; [273F], [2740] its size (4330..4333).</summary>
        public void SetOwnTemplate() { var d = Ds; BitConverter.TryWriteBytes(d.AsSpan(0x1c49), TemplateBase + actor.Id); d[0x273f] = actor.Parameters[3]; d[0x2740] = actor.Parameters[4]; }
        private bool _digging;
        /// <summary>C0F6 with the participant's record as LE:1 has it: the stores of the player live in the skirmish (<see cref="Skirmish.ParticipantView"/>), what the pit costs goes back into them.</summary>
        private void DigStep(ActionRegs g)
        {
            var saved = _part; _part = battle.ParticipantView(record[3]); _digging = true;
            try
            {
                OriginalUnitActions.FC0F6(this, g, record);
                uint At(int offset) => BitConverter.ToUInt32(_part, offset);
                var now = new ResourceQuad(At(0x18), At(0x1c), At(0x20), At(0x24));
                if (now != battle.Wallet(actor.Team)) { battle.Book(LedgerKind.Build, record[3], battle.Wallet(actor.Team), now); battle.SetWallet(actor.Team, now); }
            }
            finally { _part = saved; _digging = false; }
        }
        private const uint ChainBase = 0x50000000; private byte[]? _part;
        // one data segment for all worlds (single thread; the scratch cells 273F, 2740 and 19C3 are rewritten before each use); the map's width [18DE] and height [18E2] (C591, C35F) are those of this battle
        private static uint _sharedDataW, _sharedDataH;   // G196
        public byte[] Ds
        {
            get
            {
                var d = SharedData;
                uint w = battle.Occupancy.Width, h = battle.Occupancy.Height;
                if (w != _sharedDataW || h != _sharedDataH)   // G196: avoid TryWriteBytes twice per unit per tick
                {
                    BitConverter.TryWriteBytes(d.AsSpan(0x18de), w);
                    BitConverter.TryWriteBytes(d.AsSpan(0x18e2), h);
                    _sharedDataW = w; _sharedDataH = h;
                }
                return d;
            }
        }
        private static readonly byte[] SharedData = MakeData();
        private static byte[] MakeData() { var d = new byte[0x10000]; for (int i = 0; i < 8; i++) { d[0x19c7 + 2 * i] = (byte)(sbyte)Deltas[i].X; d[0x19c8 + 2 * i] = (byte)(sbyte)Deltas[i].Y; } return d; }
        public uint PlanePointer(uint k) => PlaneBase + k * (uint)(battle.Occupancy.Width * battle.Occupancy.Height) * 4; public uint PlaneRead(uint address) => battle.Occupancy.Cells[(int)((address - PlaneBase) / 4)];
        public void PlaneWrite(uint address, uint value) => battle.Occupancy.SetCell((int)((address - PlaneBase) / 4), value);
        /// <summary>[army entry + 4]: the table of the templates of an army (0ABh bytes each); a fake base per army, ObjectAt reads the template of the catalog.</summary>
        public uint ArmyTable(byte army) => ArmyTemplateBase + (uint)army * 0x10000;
        private const uint ArmyTemplateBase = 0x70000000; public byte TableByte(uint address) => No<byte>("TableByte");
        public byte Fs13D { get; set; } public byte Fs10 { get; set; } public uint Fs17F { get; set; }
        public byte G525 => No<byte>("G525"); public byte G526 => No<byte>("G526");
        public byte G1C61 { get; set; } public uint G2730 => No<uint>("G2730");
        public byte[] Route => No<byte[]>("Route");
        private const uint TerrainBase = 0x68000000;
        public uint TileDescriptor(uint tile) => tile < battle.Map.Cells.Length ? OriginalForestryRules.Property(battle._properties, battle.Map.Cells[tile]) : 0;
        public uint TileProperty(uint cell, int offset) => cell < battle.Map.Cells.Length ? System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(battle._properties.AsSpan((int)(battle.Map.Cells[cell] & 0xffff) * 8 + offset)) : 0;
        public byte[] L3 => No<byte[]>("L3");
        public void CallHandler(uint mode, ActionRegs g) => No<int>("CallHandler");
        public byte Peek(uint address) => No<byte>("Peek"); public void Poke(uint address, byte value) => No<int>("Poke");
        /// <summary>FS:13E = 89F1 with the participant's record as LE:1 has it (<see cref="Skirmish.ParticipantView"/>) in place of PartOf.</summary>
        public void Leader89F1() { var saved = _part; _part = battle.ParticipantView(record[3]); try { OriginalUnitActions.F89F1(this, new ActionRegs { Esi = actor.Id }, record); } finally { _part = saved; } }
        public void SetG1CCB(int index, byte value) { if (value == 0xff) battle.LeaderEntryLost((byte)(index / 0x16)); }   // 8A54: [1CCB + 16h · owner] = FFh, the participant's entry is lost for the campaign
    }
}
