using System;
using System.Buffers.Binary;
namespace Northwind;

/// <summary>The WRK scripts of the buildings (<see cref="OriginalBuildingScripts.Run"/> with AH = 1, the kind k by the file and DAT[3B], <see cref="OriginalBuildingScripts.KindOf"/>) step:
/// every building every update, finished or under construction (the record 81h or 1 at +14 from <see cref="OriginalBuildingLifecycle.MarkConstruction"/>; ARMY__02.WRK 0FE = kind 9 of the port is the castle,
/// ARMY__01.WRK 0FE is kind 0 and differs: the step calls FS:19F too). The new-object bit 80h runs the first services (FS:85 the ground, FS:6D the farm support, FS:59 the ore of the mine), the state 1 handler runs the
/// maintenance kernel C80D (FS:3D, <see cref="OriginalBuildingRules.StepMaintenance"/>) and, when that finishes, the handler of the kind marks the done building (WorkFlags 24h of the producers, +17 bit 100h with the effect FS:19)
/// and the dispatcher completes the action (C8C9, <see cref="OriginalBuildingLifecycle.CompleteCurrentAction"/>). The gates (kinds 5, 15) step in TickGate, the fences and bridges by their own
/// script (<see cref="StepLineScript"/>); the unit-like and effect scripts (20..28) keep the construction adapter of <see cref="StepConstruction"/> (reached in no test mode, probe 19.12).</summary>
public sealed partial class Skirmish
{
    /// <summary>The start of the game gives the scripts of the castles the updates they need before the first order (adapter: the original runs them while the level loads; at most 255 updates, the interval of the maintenance kernel).</summary>
    private void StartBuildingScripts() { _scriptStart = true; try { for (int i = 0; i < 255 && Actors.ToArray().Count(b => StepBuildingScript(b, true)) > 0; i++) { } } finally { _scriptStart = false; } }
    private bool _scriptStart;

    /// <summary>One building at its turn of the pass 42BB: its script, the adapters of the construction and of the production for the buildings no script leads, the gate.</summary>
    private void StepBuilding(SkirmishActor building)
    {
        StepBuildingScript(building, false);
        if (building.Alive && building.ConstructionRemaining > 0) StepConstruction(building);
        if (building.Alive && ConstructionScriptKind(building) is 5 or 15) TickGate(building);
        TickProductionOf(building);
    }
    /// <summary>The script of one building; true when it was in one of the start states (81h, 1).</summary>
    private bool StepBuildingScript(SkirmishActor building, bool starting)
    {
        bool ran = false;
        if (!building.Structure || !building.Alive && !building.Collapsing) return false;   // a collapsing building steps until its tail removes it
        if (building.ConstructionRemaining > 0) { StepConstructionScript(building); return false; }
        if (!CastleScriptLed(building))
        {
            // Every finished building with a known script kind steps its WRK script in every update (AH = 1: the dispatcher by the state +14 & 7, as the castle below), like every object of the
            // original's pool: the idle handlers (Idle, the farm's voice and smoke FS:129/FS:99), the lumbermill (909 / 3C7: the queued loads into the wood, FS:79 the timber of the worker at the entry),
            // the mine (FS:65 = B47F, the ore), the tower (FS:9D = CA7C, the arrows), the laboratory (FS:81 = CCCB), the producers (state 4: FS:49 = A879; the AI factory's state 3: FS:51 = AFDB),
            // the state 5 «Разрушить» (FS:12D = CCC4) and the capture of the building by a soldier at its entry (FS:BD = CB77). The gates step in TickGate.
            // In the start loop (StartBuildingScripts) only a building of the scenario that starts in 81h (or stays in the state 1) steps, until it leaves the state 1.
            byte s = building.Record[0x14]; int k = ConstructionScriptKind(building);
            bool first = (s & 0x80) != 0 || (s & 7) == 1;
            if (k < 0 && LineScript(building)) { if (!starting || first) { StepLineScript(building); ObjectUpdated(building); } ran |= first; return ran; }
            if (k is < 0 or 5 or 15 || starting && !first || k == 29 && building.Record.Length < 0x29) return ran;
            ran |= first;
            bool player = building.Team == 0;
            // The player's stores live in the skirmish's fields (Resources; the payments FS:49 go there through Wallet): the script reads and writes them in the participant record (+18..+24),
            // so the record gets the stores before the run and the stores get the record's change after it.
            var before = Resources;
            if (player) SetAiResources(building.Record[3], before);
            OriginalBuildingScripts.Run(new ScriptWorld(this, building), building.Record, 1, 0, k, null, out _);
            ObjectUpdated(building);
            if (player && AiResources(building.Record[3]) is var after && after != before)
            {
                var now = Resources;
                SetResources(new(now.First + after.First - before.First, now.Second + after.Second - before.Second, now.Third + after.Third - before.Third, now.Fourth + after.Fourth - before.Fourth));
            }
            return ran;
        }
        byte state = building.Record[0x14];
        // Every finished castle steps its script every update (AH = 1: the dispatcher 41 by the state +14 & 7, FS:121 = CC7B takes the cargo of the worker in the entry); only the start states 1 and 80h count for the start loop.
        ran |= (state & 0x80) != 0 || (state & 7) == 1;
        OriginalBuildingScripts.Run(new ScriptWorld(this, building), building.Record, 1, 0, ConstructionScriptKind(building) == 0 ? 0 : 9, null, out _);   // the castle of ARMY__01 has the script of its own WRK: no FS:19F there
        ObjectUpdated(building);
        return ran;
    }

    /// <summary>A finished castle whose WRK script (0FE of ARMY__02, kind 9, or of ARMY__01, kind 0) steps every update (StepBuildingScript): its state 3 builds through FS:51 = AFDB.</summary>
    internal bool CastleScriptLed(SkirmishActor building) => (building.Alive || building.Collapsing) && CastleShape(building);
    private static bool CastleShape(SkirmishActor building) => building.Structure && building.ConstructionRemaining <= 0
        && building.Source.TemplateName == "Замок" && building.Record.Length >= 0x28 && building.Parameters.Length >= 0x58;

    /// <summary>An AI producer led by its WRK script also steps it in the state 3 and on the command 58h of 22F82. The state 3 of the factories (ARMY__01 k 3, ARMY__02 k 16) and of the ARMY__01 k 0
    /// builds the templates of its FS:51 table on the site +29/+2B (ARMY__01.WRK 4B9h/203h, ARMY__02.WRK F47h); that of the other producers is an empty «xor al,al» (ARMY__01 2C3h, 9F6h, D70h —
    /// the horde's tent —, ARMY__02 2D9h, 129Dh), so such a building passes the state 3 (ZF = 1, the action is done) and lays nothing, as in the original.</summary>
    internal bool AiScriptBuilder(SkirmishActor building) => AiScriptProducer(building);

    /// <summary>A building whose script ends in the frame tail C8E0 every update (StepBuildingScript: the construction scripts, the castle, the lines and the finished buildings with a
    /// script kind): its removal is the tail's (the countdown FFh→FAh, Skirmish.Remove).</summary>
    internal bool TailLed(SkirmishActor building)
    {
        if (!building.Structure) return false;
        int k = ConstructionScriptKind(building);
        if (building.ConstructionRemaining > 0) return k < 0 ? LineScript(building) : k is not 5 and not 15;
        if (CastleShape(building)) return true;
        if (k < 0) return LineScript(building);
        return k is not 5 and not 15 && !(k == 29 && building.Record.Length < 0x29);
    }

    /// <summary>The kind of the WRK script that leads the construction of the building, -1 when the construction adapter of <see cref="StepConstruction"/> leads it (the gates 5 and 15, the unit-like scripts 20 and above, no script).</summary>
    internal int ConstructionScriptKind(SkirmishActor building)
    {
        if (building.Parameters.Length < 0x98 || building.Record.Length < 0x1b) return -1;
        int k = OriginalBuildingScripts.KindOf(ArmyFileName(building.Record[0]), BinaryPrimitives.ReadUInt32LittleEndian(building.Parameters.AsSpan(0x3b)));
        if (k is 4 or 6 or 11 or 14 && building.Record.Length < 0x23) return -1;   // FS:BD (CB77) uses +17, +19, +1C..+1F and +22 (the sawmill and the tower have 25h-byte records)
        if (k == 13 && building.Record.Length < 0x28) return -1;   // the mine's ore fields +23, +24..+27
        if (k is 5 or 15 && building.Record.Length < 0x24) return -1;   // the gate script uses +22, +23
        return k is < 0 or (>= 20 and < 29) ? -1 : k;   // 29: the laboratory ACE
    }

    /// <summary>One update of a building under construction by its WRK script; when the state 1 is left the building is done (<see cref="FinishConstruction"/>).</summary>
    private void StepConstructionScript(SkirmishActor building)
    {
        int kind = ConstructionScriptKind(building); bool line = kind < 0 && LineScript(building);
        if (!line && kind is < 0 or 5 or 15) return;   // the gates step in TickGate
        var r = building.Record; double speed = BuildSpeed(r[3]);
        if (speed > 1 && (r[0x14] & 7) == 1 && r[0x0f] == 0 && BuildsFaster(r[3])) r[0x16]++;
        if (line) StepLineScript(building);
        else OriginalBuildingScripts.Run(new ScriptWorld(this, building), r, 1, 0, kind, null, out _);
        ObjectUpdated(building);
        if (!building.Alive) return;
        if ((r[0x14] & 7) == 1)
        {
            building.ConstructionRemaining = ((building.Template.InitialCondition - r[0x19] + 1) * Math.Max(1, (int)building.Parameters[0x57]) - r[0x16]) / Rules.TicksPerSecond / speed;
            if (building.ConstructionRemaining <= 0) building.ConstructionRemaining = 1.0 / Rules.TicksPerSecond;   // still in the state 1: the next update finishes it
            return;
        }
        building.ConstructionRemaining = 0;
        FinishConstruction(building);
    }

    /// <summary>The scripts of the fences and bridges (ARMY__01.WRK 569, 61E; ARMY__02.WRK 454, 6A1, 13D6: <see cref="OriginalObjectScripts.Fence"/>).</summary>
    private static readonly (string File, uint Entry)[] LineScripts = [("ARMY__01", 0x569), ("ARMY__01", 0x61e), ("ARMY__02", 0x454), ("ARMY__02", 0x6a1), ("ARMY__02", 0x13d6)];
    internal bool LineScript(SkirmishActor building) => building.Parameters.Length >= 0x98 && building.Record.Length >= 0x1b
        && LineScripts.Contains((System.IO.Path.GetFileNameWithoutExtension(ArmyFileName(building.Record[0])).ToUpperInvariant(), BinaryPrimitives.ReadUInt32LittleEndian(building.Parameters.AsSpan(0x3b))));
    /// <summary>AH = 1 of a line's script: the redraw FS:1D on the first update (bit 80h of +14), then FS:41 = C88C with the line's table.</summary>
    private void StepLineScript(SkirmishActor line) => OriginalObjectScripts.Fence(new LineWorld(this, line), line.Record, 1, 0, 0);

    /// <summary>The services of a line's script: FS:1D (81D9, the castle's Register) and FS:41 = C88C. The table after the call (ARMY__02.WRK 501, ARMY__01 the same shape) sends the state 1 to FS:3D = C80D
    /// (51E: the construction) and every other state to «xor al,al» (51B: ZF = 1, so C8C9 completes the action); the dispatcher's front C89B..C8B4 and the end C8C9 are those of the buildings.</summary>
    private sealed class LineWorld(Skirmish battle, SkirmishActor line) : StubObjectScriptWorld("line script")
    {
        private readonly ScriptWorld _world = new(battle, line);
        public override void Redraw() => _world.Service(0x1d, new BuildingRegs());
        public override bool BuildingDispatch()
        {
            var g = new BuildingRegs { Eax = 0x100 };
            (g.Eax, g.Ebx) = OriginalBuildingDispatch.Front(line.Record, line.Parameters[0x45], g.Ebx);
            bool zf = true;
            if (g.Eax == 1) { _world.Service(0x3d, g); zf = g.Zf; }
            return _world.AfterHandler(zf);
        }
    }

    /// <summary>How often the building scripts called each service that the skirmish does not drive (test evidence: which services the start of a castle needs).</summary>
    internal static readonly System.Collections.Generic.Dictionary<int, int> ServiceCalls = [];

    private sealed class ScriptWorld(Skirmish battle, SkirmishActor building) : IBuildingScriptWorld
    {
        public void Sawn(byte owner, uint wood) { wood += battle.MoreWood(building, wood); battle.Booked?.Invoke(new(LedgerKind.Mined, owner, 0, wood, 0)); }
        private static System.Collections.Generic.Dictionary<int, int> ServiceCalls => Skirmish.ServiceCalls;
        private T No<T>(string what) => throw new InvalidOperationException($"building script {building.Source.TemplateName}: {what}");
        public void Service(int slot, BuildingRegs g)
        {
            switch (slot)
            {
                case 0x3d: Maintenance(g); return;
                // The services of the castle script (ported pieces of NORWIND.EXE): 1D = 81D9 fog and occupancy, 85 = D0D5 stamp of the tile class 6 under the building,
                // 19F = B319 hand-over of distant objects to another owner, 121 = CC7B the castle takes cargo from the worker in its entry (driven below: CastleReceive), 19 = 9727 effects, 197 = 12588 drop of items.
                case 0x85: StampGround(); ServiceCalls[slot] = ServiceCalls.GetValueOrDefault(slot) + 1; return;   // D0D5
                case 0x121: battle.CastleReceive(building); ServiceCalls[slot] = ServiceCalls.GetValueOrDefault(slot) + 1; return;   // CC7B
                case 0xbd: Conversion(g); return;   // CB77
                case 0x9d: battle.TowerFire(building); return;    // CA7C
                case 0x65: battle.MineExtract(building); return;  // B47F
                case 0x8d: Frame(g); return;        // CA49
                case 0x91: { var gw = new GateWorld(battle, building); g.Ebx = (g.Ebx & 0xffffff00) | OriginalGateMotion.Raise(building.Record, gw); return; }   // D5B1
                case 0x95: { var gw = new GateWorld(battle, building); g.Ebx = (g.Ebx & 0xffffff00) | OriginalGateMotion.Lower(building.Record, gw); return; }   // D61D
                case 0xc1: { var gw = new GateWorld(battle, building); OriginalGateMotion.Step(building.Record, gw, () => gw.SearchEnemy(0)); return; }   // D689
                case 0x15 when IsWorkerPit(building): battle.BuryPit(building); return;   // 98CC: the pit has fallen in
                case 0x15: battle.Kill(building); return;   // the collapsed gate is removed
                case 0x19:   // 9727: the dust of the gate (types 0Ah, 07) and the flag of a finished building (ARMY__01 1Dh → 1258, ARMY__02 1Ch → 18FC; docs/object-scripts.md «C55»), the building passed on the stack
                    battle.RequestEffect((byte)g.Eax, (byte)g.Ebx, g.Ecx, g.Edx, building.Record, EffectParent(building), (byte)(g.Ebx >> 8)); ServiceCalls[slot] = ServiceCalls.GetValueOrDefault(slot) + 1; return;
                case 0x59: OreCount(g); return;     // B3F7
                case 0x81: Research(); return;      // CCCB
                case 0x99: Smoke(g); return;        // BE6F
                case 0x12d:   // CCC4 (the ported FCCC4): the state 5 «Разрушить» (docs/order-buttons.md: slot 5, 25D → FS:12D) leaves the building with the condition 1; the frame tail C8E0 lets a ruin decay to 0 and collapse
                    {
                        var a = new ActionRegs { Eax = g.Eax, Ebx = g.Ebx, Ecx = g.Ecx, Edx = g.Edx, Esi = building.Id, Zf = g.Zf };
                        OriginalUnitActions.FCCC4(a, building.Record); g.Eax = a.Eax; g.Zf = a.Zf;
                        ServiceCalls[slot] = ServiceCalls.GetValueOrDefault(slot) + 1; return;
                    }
                case 0x49 when battle.ScriptLed(building):   // A879: the production step of the state 4 (OriginalProductionStep over the skirmish)
                    g.Zf = battle.ProduceByScript(building, (byte)g.Ebx); ServiceCalls[slot] = ServiceCalls.GetValueOrDefault(slot) + 1; return;
                case 0x51:   // AFDB (any owner, as the original: 19.12 the player's castle no longer has an empty FS:51): the state 3 of the castle (0FE, EDX = 0Dh) builds the template +22 on the site +29/+2B (DAT[40] bit 8 of the castle: B030 → the ported OriginalBuilder.Run of EnemyBuild); the handler then clears +22..+26
                    battle.EnemyBuild(building); ServiceCalls[slot] = ServiceCalls.GetValueOrDefault(slot) + 1; return;
                case 0x49: ServiceCalls[slot] = ServiceCalls.GetValueOrDefault(slot) + 1; return;   // FS:49 of the buildings outside ScriptLed (a player's queue with the legacy militia, left to TickProduction; reached in no test mode, probe 19.12)
                case 0x197:   // 12588 (2C69): the tail of the castle (k 0) and of ARMY__01 k 8/9 after a dispatcher ZF = 1 drops every item of the owner AH on the cell CL, CH (C54, Skirmish.DropItems)
                    battle.DropItems((byte)(g.Eax >> 8), (byte)g.Ecx, (byte)(g.Ecx >> 8)); ServiceCalls[slot] = ServiceCalls.GetValueOrDefault(slot) + 1; return;
                case 0x19f: HandOverDistant(); ServiceCalls[slot] = ServiceCalls.GetValueOrDefault(slot) + 1; return;   // B319 (C56)
                case 0x1d: Register(g); ServiceCalls[slot] = ServiceCalls.GetValueOrDefault(slot) + 1; return;   // 81D9
                case 0x129: battle.ObjectVoice(building, g.Eax, g.Ebx); ServiceCalls[slot] = ServiceCalls.GetValueOrDefault(slot) + 1; return;   // A444: the voice of the idle stable (12DA) and factory (F02), as the animals' (Skirmish.ObjectVoice)
                default: No<int>($"FS:{slot:X}"); return;
            }
        }
        /// <summary>FS:1D = 81D9 for a building (docs/object-scripts.md «FS:1D → 81D9»): the ported <see cref="OriginalBuildingServices.Register"/> opens the fog round the building for its owner +3 (813E,
        /// the sight DAT[47] and the experience +16), writes the reference of the building into the rectangle DAT[3] × DAT[4] of its plane +0D &amp; 3 (43E5, unless DAT[40] has 40000h) and answers the descriptor
        /// of the central tile in EAX. The reference written is the skirmish's id of the actor (the convention of its occupancy grid: the runtime reference for the objects of the scenario).
        /// An old record (D1BA in the turn of another building, before its own first one) writes the cells it shares with its copy: the original puts its own reference there until the copy, later in the same pass, puts its own.</summary>
        private void Register(BuildingRegs g)
        {
            var r = building.Record; var grid = battle.Occupancy; int plane = grid.Width * grid.Height;
            battle.EnsureFog();
            var cells = grid.Cells.ToArray();
            g.Eax = OriginalBuildingServices.Register(r, building.Parameters, building.OldRecord ? building.Successor : building.Id, (byte)grid.Width, (byte)grid.Height, battle.FogMap,
                cells.AsSpan((r[0x0d] & 3) * plane, plane), System.Runtime.InteropServices.MemoryMarshal.AsBytes(battle.Map.Cells.AsSpan()), battle._properties);
            grid.LoadCells(cells);
        }
        /// <summary>FS:19F = B319 (C56, docs/object-scripts.md): the chain of the building's owner +3 in the pool is walked, and each object whose template has DAT[40] &amp; 8, DAT[4E] ≠ FFh,
        /// the signed +19 above DAT[46] and lies more than 25 cells (max(|dx|, |dy|) &gt;&gt; 5, the low byte) from the building is handed by D1BA (<see cref="Skirmish.HandOver"/>) to the last
        /// participant [6C6] − 1. The records are read from the pool after <see cref="Skirmish.SyncObjectPool"/>; a record of the chain without an actor of the skirmish is not handed over
        /// (counted in <see cref="Skirmish.DistantWithoutActor"/>; none is expected: every object of the pool chains has an actor).</summary>
        private void HandOverDistant()
        {
            battle.SyncObjectPool();
            var pool = battle.ObjectPool; int owner = building.Record[3];
            if (owner >= SkirmishObjectPool.Owners) return;
            var byOffset = battle.Actors.Where(a => a.PoolRecord >= 0).GroupBy(a => a.PoolRecord).ToDictionary(g => g.Key, g => g.First());
            var part = new byte[0x20];
            BinaryPrimitives.WriteUInt32LittleEndian(part.AsSpan(14), pool.Hint(owner));   // G193
            BinaryPrimitives.WriteUInt32LittleEndian(part.AsSpan(9), pool.End(owner));   // G193
            OriginalBuildingServices.TransferDistant(building.Record, part, (byte)battle._participantCount,
                p => pool.Record((int)p, 0x20).ToArray(),
                o => battle.ArmyTemplate(o[0], o[0xe]),   // the DAT of the record's army +0 and template +0E
                (p, to) => { if (byOffset.GetValueOrDefault((int)p) is { } actor) { if (battle.HandOver(actor, to)) battle.DistantHandedOver++; } else battle.DistantWithoutActor++; });
        }
        /// <summary>FS:85 = D0D5: the tile class 6 under the building (the rectangle of the template's size round its cell, corner at half the size back, byte arithmetic) through CF77. No tile of the
        /// ten campaign maps has class 6 with byte 1 = 0 and the equal bytes 2 and 3 (tools: the catalogs of the maps 1..10), so the original stamps nothing there.</summary>
        private void StampGround()
        {
            var r = building.Record; var t = building.Parameters; byte w = t[3], h = t[4];
            byte x0 = (byte)((BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(4)) >> 5) - (uint)(w >> 1)), y0 = (byte)((BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(8)) >> 5) - (uint)(h >> 1));
            if (battle._terrainCatalog.StampClass(battle.Map.Cells, (byte)battle.Map.Width, (byte)battle.Map.Height, 6, 0, x0, y0, w, h) > 0) battle.TerrainRevision++;
        }
        /// <summary>FS:3D = C80D: the limit DAT[45], the interval DAT[57] and the costs DAT[8C, 90, 94] of the template, the stores of the owner (debited only while WorkFlags ≠ 0).</summary>
        private void Maintenance(BuildingRegs g)
        {
            var r = building.Record; var t = building.Parameters; var wallet = r[0x0f] != 0 ? battle.Wallet(building.Team) : default;   // C80D reads the stores only while WorkFlags ≠ 0
            var result = OriginalBuildingRules.StepMaintenance(new(r[0x19], r[0x16], r[0x0f], BinaryPrimitives.ReadUInt16LittleEndian(r.AsSpan(0x17))),
                new(building.Template.InitialCondition, t[0x57], t.Length >= 0x98 ? new(BinaryPrimitives.ReadUInt32LittleEndian(t.AsSpan(0x8c)), BinaryPrimitives.ReadUInt32LittleEndian(t.AsSpan(0x90)), BinaryPrimitives.ReadUInt32LittleEndian(t.AsSpan(0x94))) : default),
                new(wallet.First, wallet.Second, wallet.Third), (g.Ebx & 0x40) != 0);
            if (result.Balances != new ResourceTriple(wallet.First, wallet.Second, wallet.Third)) { var left = new ResourceQuad(result.Balances.First, result.Balances.Second, result.Balances.Third, wallet.Fourth); battle.Book(LedgerKind.Repair, r[3], wallet, left); battle.SetWallet(building.Team, left); }
            r[0x19] = result.State.Condition; r[0x16] = result.State.Counter; r[0x0f] = result.State.WorkFlags;
            BinaryPrimitives.WriteUInt16LittleEndian(r.AsSpan(0x17), result.State.ObjectFlags);
            g.Zf = !result.ContinueAction;
            if (g.Zf) g.Ebx = (g.Ebx & 0xffffff00) | result.Signal;
        }
        /// <summary>FS:BD = CB77 (the ported <see cref="OriginalUnitActions.FCB77"/> over the action world of the building): the counter +22 of the conversion of a target.</summary>
        private void Conversion(BuildingRegs g)
        {
            var a = new ActionRegs { Eax = g.Eax, Ebx = g.Ebx, Ecx = g.Ecx, Edx = g.Edx, Esi = building.Id, Zf = g.Zf };
            var world = new SkirmishActionWorld(battle, building, building.Record) { Capture = true };
            try { world.Call(0xcb77, a); }
            catch (ActionNotDriven e) { No<int>($"FS:BD needs {e.Message}"); }
            world.CommitCapture();
            g.Eax = a.Eax; g.Ebx = a.Ebx; g.Ecx = a.Ecx; g.Edx = a.Edx; g.Zf = a.Zf;
        }
        /// <summary>FS:8D = CA49 (the ported <see cref="OriginalUnitActions.FCA49"/>): the frame of the building by its condition against the template [1C49].</summary>
        private void Frame(BuildingRegs g)
        {
            var world = new SkirmishActionWorld(battle, building, building.Record);
            BitConverter.TryWriteBytes(world.Ds.AsSpan(0x1c49), world.ArmyTable(building.Record[0]) + (uint)building.Source.TemplateIndex * 0xab);
            var a = new ActionRegs { Eax = g.Eax, Ebx = g.Ebx, Ecx = g.Ecx, Edx = g.Edx, Esi = building.Id, Zf = g.Zf };
            try { world.Call(0xca49, a); }
            catch (ActionNotDriven e) { No<int>($"FS:8D needs {e.Message}"); }
            g.Eax = a.Eax; g.Ebx = a.Ebx; g.Ecx = a.Ecx; g.Edx = a.Edx; g.Zf = a.Zf;
        }
        /// <summary>FS:81 = CCCB (<see cref="OriginalLabResearch"/>): the laboratory of an AI participant researches a random item and pays from the third store of the participant +20.</summary>
        private void Research()
        {
            if (building.Smithy) return;
            var r = building.Record; byte owner = r[3];
            if (r.Length < 0x29 || owner >= battle._participants.Length || battle._participants[owner] is not { } participant) { No<int>("FS:81 without the participant or the research fields"); return; }
            if (building.Team != 0) { var before = PurseIn(participant); if (OriginalLabResearch.Tick(new SkirmishLabWorld(battle, owner, building), r, participant, battle._aiBlocks[owner] ?? [], battle.ResearchTick(building))) battle.ClearBehindLab(building); battle.Book(LedgerKind.Research, owner, before, PurseIn(participant)); return; }
            if (battle.LabLessons && r[0x15] == 0) return;   // 31.12: the player's laboratory learns lessons (SkirmishLabLessons); one begun before ends as it began
            // The player's stores live in the skirmish (Resources), not in his participant record: CCCB pays from a copy of +20 = gold that is written back.
            var player = new byte[0xf5]; BinaryPrimitives.WriteUInt32LittleEndian(player.AsSpan(0x20), battle.Gold);
            bool busy = r[0x15] != 0; string? text = battle.Researching(building)?.Text;
            // NOT the original (Skirmish.QuickLab): CCCB finishes the research at once when the purse is short of a payment (the subtraction wraps round). Here it pays by the rate the purse can bear, down to nothing, and the last payment takes no more than what is left.
            byte rate = r[0x23]; uint left = busy ? battle.Researching(building)!.Value.Remaining : uint.MaxValue; if (battle.QuickLab && LabPayment(building) > battle.Gold) r[0x23] = (byte)(battle.Gold / (10u * r[0x22]));
            if (OriginalLabResearch.Tick(new SkirmishLabWorld(battle, owner, building), r, player, battle._aiBlocks[owner] ?? [], battle.ResearchTick(building))) battle.ClearBehindLab(building);
            uint gold = BinaryPrimitives.ReadUInt32LittleEndian(player.AsSpan(0x20)); if (battle.QuickLab) { r[0x23] = rate; if (battle.Gold - gold > left) gold = battle.Gold - left; }
            var rest = battle.Resources with { Third = gold }; battle.Book(LedgerKind.Research, owner, battle.Resources, rest); battle.SetResources(rest);
            if (!busy && r[0x15] != 0) battle.Log($"Лаборатория начала исследование: {battle.Researching(building)?.Text}.");
            if (busy && r[0x15] == 0) battle.Log($"Исследование закончено: {text}.");
        }
        /// <summary>FS:99 = BE6F (the ported <see cref="OriginalUnitActions.FBE6F"/>): with the chance 9E41 &amp; BH = 0 and the condition within a quarter of DAT[45] the effect 9727 (BL) at the offset ECX, EDX of the building.
        /// The farm and the laboratory ask for 8Bh, the smoke column 0Bh of the army 0 (ARMY__00.WRK 9D5): the pool makes it with the column's AH = 0 (SkirmishEffects.Place).</summary>
        private void Smoke(BuildingRegs g)
        {
            var world = new SkirmishActionWorld(battle, building, building.Record) { Effect9727 = e => battle.RequestEffect(e.Al, e.Bl, e.Ecx, e.Edx, building.Record, EffectParent(building), e.Bh) };
            BitConverter.TryWriteBytes(world.Ds.AsSpan(0x1c49), world.ArmyTable(building.Record[0]) + (uint)building.Source.TemplateIndex * 0xab);
            var a = new ActionRegs { Eax = g.Eax, Ebx = g.Ebx, Ecx = g.Ecx, Edx = g.Edx, Esi = building.Id, Zf = g.Zf };
            try { world.Call(0xbe6f, a); }
            catch (ActionNotDriven e) { No<int>($"FS:99 needs {e.Message}"); }
            g.Eax = a.Eax; g.Ebx = a.Ebx; g.Ecx = a.Ecx; g.Edx = a.Edx; g.Zf = a.Zf;
        }
        /// <summary>FS:59 = B3F7 with AH = 1: EAX = the count of the cells of the ore kind AL round the point (ECX, EDX) (<see cref="OriginalMineRules.Count"/>).</summary>
        private void OreCount(BuildingRegs g)
        {
            if (((g.Eax >> 8) & 0xff) != 1) No<int>($"FS:59 AH={(g.Eax >> 8) & 0xff:X}");
            g.Eax = (uint)OriginalMineRules.Count(battle.Map.Cells, battle.Map.Width, battle.Map.Height, g.Ecx, g.Edx, (byte)g.Eax) * battle.OreShare;
        }
        /// <summary>FS:6D: the participant record of the owner (+2C the farm support the farm raises by DAT[78]) and the template.</summary>
        public (byte[] Participant, byte[] Template, uint Pointer) Participant6D() => building.Record[3] < battle._participants.Length ? (battle._participants[building.Record[3]], building.Parameters, building.Record[3]) : No<(byte[], byte[], uint)>("FS:6D owner");
        public byte[] DispatchTemplate() => building.Parameters;
        public uint TemplateFlags71() => No<uint>("FS:71");
        /// <summary>FS:79 = C4CD (its fixed-entry branch, <see cref="OriginalWorkerDelivery.WaitingWorker"/>): the object at the entry of the building (DAT[53], DAT[54]); ZF when there is none.</summary>
        public (bool Zf, byte[] Object, uint Flags) Service79()
        {
            uint id = OriginalWorkerDelivery.WaitingWorker(battle.Occupancy.Width, battle.Occupancy.Height, battle.Occupancy.Cells, building.Record[0x0d], (uint)building.Position.X, (uint)building.Position.Y, building.Parameters);
            return battle.Find(id) is { } visitor ? (false, visitor.Record, BinaryPrimitives.ReadUInt32LittleEndian(visitor.Parameters.AsSpan(0x40))) : (true, [], 0);
        }
        /// <summary>FS:1B7: the AI block of the participant AL (its statistics +1A10).</summary>
        public byte[] Service1B7(byte al) => al < battle._aiBlocks.Length && battle._aiBlocks[al] is { } block ? block : No<byte[]>("FS:1B7 block");
        public byte Random() => No<byte>("FS:109");
        public void Appearance(byte army) => No<int>("FS:4D");
        public void Voice() => No<int>("FS:D1"); public void Vitals() => No<int>("FS:DD"); public void Service115() => No<int>("FS:115");
        public uint TemplateFlagsA1() => No<uint>("FS:A1");
        public byte[] Created => No<byte[]>("created"); public uint CreatedRel => No<uint>("created"); public uint Edi75Rel => No<uint>("FS:75");
        public byte Tick => No<byte>("tick"); public byte ParticipantCount => No<byte>("participants"); public uint ParentAddress => No<uint>("parent");
        public void ServiceC5(byte[] r) { if (IsWorkerPit(building)) battle.PitAutomaton(building); else No<int>("FS:C5"); } public void Actions() => No<int>("FS:E1");
        public uint RecordAddress => No<uint>("record address");
        public void BeforeHandler(int state, uint ebx, uint handler, uint ecx) { }
        /// <summary>C8C9..C8DF: a handler that returned ZF = 1 completes the action (<see cref="OriginalBuildingLifecycle.CompleteCurrentAction"/>); both exits of the handler (C8C7 jne and C8C9) then run the frame
        /// and condition tail C8E0 (<see cref="Skirmish.FrameTail"/>), and its ZF (1 when the state is not 1 and the condition +19 ≤ DAT[46], i.e. the building is ruined) is the one the script sees after FS:41:
        /// the tail of the castle (ARMY__02.WRK 197: +22 = +27 = FFh, FS:197 drops the items), of the farm (the support counter) and of the others runs then.</summary>
        public bool AfterHandler(bool handlerZf)
        {
            var r = building.Record;
            if (handlerZf)
            {
                var done = OriginalBuildingLifecycle.CompleteCurrentAction(new(r[0x14], r[0x15], r[0x0f]));
                r[0x14] = done.EncodedState; r[0x15] = done.Auxiliary; r[0x0f] = done.WorkFlags;
            }
            return battle.FrameTail(building);
        }
    }
}
