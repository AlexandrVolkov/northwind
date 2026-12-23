using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>A player's tower (built from the factory list) shoots the enemy that comes into its sight.</summary>
    private void TowerChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        battle.GrantPeople(10);
        SkirmishActor? tower = null;
        for (int r = 4; r < 14 && tower == null; r++)
            for (int dy = -r; dy <= r && tower == null; dy++)
                for (int dx = -r; dx <= r && tower == null; dx++)
                {
                    var cell = battle.PlayerCastle.Cell + new Vector2I(dx, dy);
                    if (Math.Max(Math.Abs(dx), Math.Abs(dy)) == r && battle.ProbeIndex(13, cell).Status == ConstructionPlacementStatus.Clear) tower = battle.BuildIndex(13, cell);
                }
        Check(tower != null && tower.Structure && tower.Source.TemplateName == "Башня", "The player builds a tower (a structure with an attack)");
        for (int t = 0; t < (int)(400 * 18.2) && tower!.ConstructionRemaining > 0; t++) battle.Advance(1 / 18.2);
        var foe = battle.Actors.First(a => a.Team == 1 && a.Alive && !a.Structure && !a.Worker);
        battle.Attack([battle.Hero.Id], foe.Id); battle.Attack([battle.Hero.Id], foe.Id);   // the repeated order declares the war (the tower only fires at those at war)
        for (int t = 0; t < 3 * 18; t++) battle.Advance(1 / 18.2);
        Check(battle.Diplomacy.AtWar(0, 3), "The player is at war with the red settlement");
        var near = tower!.Cell + new Vector2I(0, 5);
        battle.Occupancy.WriteFootprint(foe.Parameters[3], foe.Parameters[4], foe.Record[0x0d], System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(foe.Record.AsSpan(4)), System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(foe.Record.AsSpan(8)), 0);   // a moved object leaves its old footprint and takes the new one
        System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(foe.Record.AsSpan(4), (uint)(near.X * 32 + 16)); System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(foe.Record.AsSpan(8), (uint)(near.Y * 32 + 16));
        battle.Occupancy.WriteFootprint(foe.Parameters[3], foe.Parameters[4], foe.Record[0x0d], (uint)(near.X * 32 + 16), (uint)(near.Y * 32 + 16), foe.Id);
        int before = foe.Health, arrows = 0;
        for (int t = 0; t < 30 * 18; t++) { battle.Advance(1 / 18.2); arrows = Math.Max(arrows, battle.Arrows.Count); if (!foe.Alive) break; }
        Check(arrows > 0 || foe.Health < before || !foe.Alive, $"The tower shoots an enemy in sight (arrows in flight {arrows}, enemy {before} → {foe.Health})");
    }
}

public partial class TestRunner
{
    /// <summary>Puts an object at a point the way the game moves it: the old footprint is removed and the new one written (a test that only wrote the position left the object without a footprint, which an object led by the original brain never refreshes).</summary>
    private static void Teleport(Skirmish battle, SkirmishActor a, uint x, uint y)
    {
        battle.Occupancy.WriteFootprint(a.Parameters[3], a.Parameters[4], a.Record[0x0d], System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(a.Record.AsSpan(4)), System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(a.Record.AsSpan(8)), 0);
        System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(a.Record.AsSpan(4), x); System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(a.Record.AsSpan(8), y);
        battle.Occupancy.WriteFootprint(a.Parameters[3], a.Parameters[4], a.Record[0x0d], x, y, a.Id);
    }
}

public partial class TestRunner
{
    /// <summary>FS:BD = CB77 (LE:1 CB77..CC7A, the script of a tower or lumbermill): an enemy soldier (DAT[40] bit 1000h) that asks for the building's entry (+17 bit 40h on both) goes inside (CAEE: +17 |= 80h,
    /// +1C = him, his footprint taken off by 43E5); after 32h updates (CC00) D1BA hands the building to his participant, the new owner's statistics +17B + 3·old owner count it and the old owner's
    /// military list +1AB gets the request 9 with the building (1EAED); at 3Ch CB21 lets him out at his place (AC63, AE3A, 43E5).</summary>
    /// <summary>A squad of the AI writes a new target into +1C with the request 50h (1EE02): the port's mirror of the old target (SkirmishActor.Target) must not be written back over it. Until 23.12 it was: the old target and
    /// a fresh 50h every update, the squad wrote its own again, and the soldier stood with +14 = 52h for the rest of the battle (the maps 2 and 8 with the original AI).</summary>
    private void SquadTargetChecks()
    {
        using var battle = CreateFundedSkirmish(); battle.ImprovedAi = false;
        var at = battle.PlayerCastle.Cell + new Vector2I(7, 7);
        var soldier = battle.SpawnForTest(11, at, 1);   // of the enemy: the check does not fail for a soldier of the player with the old code
        var first = battle.SpawnForTest(11, at + new Vector2I(5, 0), 0); var next = battle.SpawnForTest(11, at + new Vector2I(0, 5), 0);
        uint Target() => System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(soldier.Record.AsSpan(0x1c));
        void Order(SkirmishActor who) { System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(soldier.Record.AsSpan(0x1c), who.Id); soldier.Record[0x14] = (byte)((soldier.Record[0x14] & 7) | 0x50); }
        for (int t = 0; t < 4; t++) battle.Advance(1 / 18.2);
        bool own = battle.FlowHelps(first), foe = battle.FlowHelps(soldier); battle.ImprovedAi = true; bool improved = battle.FlowHelps(first) && battle.FlowHelps(soldier); battle.ImprovedAi = false;
        Check(own && !foe && improved, $"The flow adapters lead the player's units with either AI and the AI's units only with the improved one ({own}, {foe}, {improved})");
        Order(first); for (int t = 0; t < 10 && (soldier.Record[0x14] & 0x40) != 0; t++) battle.Advance(1 / 18.2);
        string was = $"{Target():X} of {first.Id:X}, mirror {soldier.Target:X}, +14 {soldier.Record[0x14]:X2}"; bool taken = Target() == first.Id && soldier.Target == first.Id && soldier.Record[0x14] == 2;
        Order(next); int updates = 0;
        for (; updates < 40 && (soldier.Record[0x14] & 0x40) != 0; updates++) battle.Advance(1 / 18.2);
        Check(taken && Target() == next.Id && soldier.Target == next.Id && soldier.Record[0x14] == 2,
            $"The target the squad writes into +1C leads (first {was}, now {Target():X} for {next.Id:X}, mirror {soldier.Target:X}, +14 {soldier.Record[0x14]:X2} after {updates} updates)");
    }
    /// <summary>The place of a phantom (9064 with AC63) is not the cell a walker has begun a step into: the original writes his footprint there at once (7FA7, 8114 → 43B7), the port kept it
    /// in a list of its own until 23.12 and did not ask it here: the phantom stood up in the cell, the walker's footprint covered his own, and nobody could find him on the map (the map 8 with the original AI).</summary>
    private void PhantomPlaceChecks()
    {
        using var battle = CreateFundedSkirmish();
        var mage = battle.SpawnForTest(11, battle.PlayerCastle.Cell + new Vector2I(7, 7), 0); var walker = battle.SpawnForTest(11, mage.Cell + new Vector2I(6, 0), 0);
        void Around(uint reference) { for (int dy = -1; dy <= 1; dy++) for (int dx = -1; dx <= 1; dx++) if (dx != 0 || dy != 0) battle.Occupancy.WriteFootprint(1, 1, mage.Record[0x0d], (uint)(mage.Cell.X + dx) * 32 + 16, (uint)(mage.Cell.Y + dy) * 32 + 16, reference); }
        Around(walker.Id); var none = battle.SummonPhantom(mage); Around(0); var free = battle.SummonPhantom(mage);
        Check(none == null && free != null, $"A phantom does not stand up in a cell a walker has taken for his step (taken: {none?.Cell}, free: {free?.Cell})");
    }
    /// <summary>D1C9 of the hand-over: a unit on its way is put at the end of its step first (9A8E), in both halves of the step; no cell keeps him behind his back, and he walks on to the same point for the new owner.</summary>
    private void HandOverStepChecks()
    {
        foreach (int left in new[] { 24, 6 })
        {
            using var battle = CreateFundedSkirmish(); battle.AiEnabled = false;
            var unit = battle.SpawnForTest(0, battle.PlayerCastle.Cell + new Vector2I(7, 7), 0); battle.Move([unit.Id], unit.Cell + new Vector2I(6, 0));
            for (int t = 0; t < 200 && !((unit.Record[0x24] & 7) == 4 && unit.Record[0x2c] == left); t++) battle.Advance(1 / 18.2);
            Vector2I[] Held() { var cells = battle.Occupancy.Cells; var found = new List<Vector2I>(); for (int k = 0; k < cells.Length; k++) if (cells[k] == unit.Id) found.Add(new(k % battle.Map.Width, k / battle.Map.Width % battle.Map.Height)); return [.. found]; }
            var before = Held(); var end = unit.StepGoal; int rest = unit.Record[0x2c]; bool given = battle.HandOver(unit, (byte)battle.Rules.EnemySlot);
            Check(rest == left && before.Length == (left >= 16 ? 2 : 1) && given && unit.Position == new Vector2(end.X * 32 + 16, end.Y * 32 + 16) && Held().SequenceEqual([end]) && (unit.Record[0x24] & 7) == 0,
                $"A walker handed over with {rest} pixels of his step left stands at its end ({unit.Position} for {end}) and holds only that cell ({string.Join(' ', Held())}; before {string.Join(' ', before)})");
        }
    }
    /// <summary>A step under way is never begun anew nor cut short: a carrier whose walk the motion machine began itself (the mirror Stepping says no), and a mage who begins to vanish in the middle of a step (878D waits for the rest of the machine).</summary>
    private void StepKeptChecks()
    {
        using var battle = CreateFundedSkirmish(); battle.AiEnabled = false; battle.WorkerBrain = false;
        int Cells(SkirmishActor a) => battle.Occupancy.Cells.ToArray().Count(v => v == a.Id);
        bool Between(SkirmishActor a) { for (int t = 0; t < 200 && !((a.Record[0x24] & 7) == 4 && a.Record[0x2c] is > 16 and < 28); t++) battle.Advance(1 / 18.2); return (a.Record[0x24] & 7) == 4 && Cells(a) == 2; }
        var worker = battle.SpawnForTest(10, battle.PlayerCastle.Cell + new Vector2I(7, 7), 0); battle.Move([worker.Id], worker.Cell + new Vector2I(6, 0)); bool walking = Between(worker);
        int left = worker.Record[0x2c]; var end = worker.StepGoal; worker.Stepping = false; battle.Advance(1 / 18.2);
        Check(walking && (worker.Record[0x24] & 7) == 4 && worker.Record[0x2c] < left, $"The step of the worker goes on ({left} → {worker.Record[0x2c]} pixels, phase {worker.Record[0x24] & 7})");
        for (int t = 0; t < 40 && worker.Record[0x2c] != 0; t++) battle.Advance(1 / 18.2);
        Check(worker.Position == new Vector2(end.X * 32 + 16, end.Y * 32 + 16) && Cells(worker) == 1, $"The worker ends his step in the middle of the cell {end} ({worker.Position}) and holds one cell ({Cells(worker)})");
        // The route ends short of the goal (73F5 looks at most 16 cells away, 802C keeps 125 steps): 7FA7 searches on and begins the next step in the same update.
        worker.Goal = worker.Cell + new Vector2I(5, 0); worker.Record[0x22] = (byte)worker.Goal.Value.X; worker.Record[0x23] = (byte)worker.Goal.Value.Y; worker.Route.Set([worker.Cell, worker.Cell + new Vector2I(1, 0)]); worker.ReplanTimer = 100; int broken = 0, furthest = 0;
        for (int t = 0; t < 120; t++) { battle.Advance(1 / 18.2); worker.ReplanTimer = 100; if ((worker.Record[0x2d] & 15) != 2 && worker.Record[0x2c] != 0 || Cells(worker) > ((worker.Record[0x2d] & 15) == 2 ? 2 : 1)) broken++; furthest = Math.Max(furthest, worker.Cell.X); }
        Check(broken == 0 && furthest > end.X + 1 && worker.Record[0x2c] == 0, $"A route that ended short of the goal is searched on without a broken step (broken {broken}, at {worker.Position} from {end})");
        var phantom = battle.SummonPhantom(battle.SpawnForTest(11, battle.PlayerCastle.Cell + new Vector2I(7, 11), 0))!; for (int t = 0; t < 200 && battle.IsVanishing(phantom); t++) battle.Advance(1 / 18.2);
        phantom.Goal = phantom.Cell + new Vector2I(5, 0); phantom.Record[0x22] = (byte)phantom.Goal.Value.X; phantom.Record[0x23] = (byte)phantom.Goal.Value.Y; phantom.Record[0x2d] = 0x22; phantom.Record[0x24] = 0; battle.StepBudget = 5;
        for (int t = 0; t < 40 && !((phantom.Record[0x24] & 7) == 4 && phantom.Record[0x2c] is > 16 and < 28); t++) battle.StepWalk(phantom);
        walking = Cells(phantom) == 2; left = phantom.Record[0x2c]; end = phantom.StepGoal; phantom.Stepping = true; phantom.Record[0x14] = 3; phantom.Record[0x15] = 0; int updates = 0;
        for (; updates < 60 && (phantom.Record[0x2d] & 15) != 5; updates++) { battle.StepWalk(worker); battle.MageStandardStep(phantom); }   // another unit walks in between: the walk must be bound to the phantom again
        Check(walking && updates is > 3 and < 60 && phantom.Position == new Vector2(end.X * 32 + 16, end.Y * 32 + 16) && Cells(phantom) == 1,
            $"The phantom walks the last {left} pixels to {end} before it begins to vanish (after {updates} updates at {phantom.Position}, cells {Cells(phantom)})");
        // The automaton begins a walk itself when a swing ends with the request 2 (9275): it must write the record of its own unit, not of the last one that walked (23.12: a carrier of the map 3 changed his heading in the middle of a step).
        worker.Goal = worker.Cell + new Vector2I(5, 0); battle.Move([worker.Id], worker.Goal.Value); walking = Between(worker);
        var feller = battle.SpawnForTest(10, battle.PlayerCastle.Cell + new Vector2I(7, 14), 0); var to = feller.Cell + new Vector2I(4, 0); battle.StepWalk(worker); var kept = worker.Record.ToArray();
        feller.Goal = to; feller.Record[0x22] = (byte)to.X; feller.Record[0x23] = (byte)to.Y; feller.Record[0x2d] = 0x23; feller.Record[0x24] = (byte)(feller.Parameters[0x4b] - 1); feller.Record[0x26] = 1; battle.SwingStep(feller, null);
        Check(walking && worker.Record.SequenceEqual(kept) && (feller.Record[0x2d] & 15) == 2 && (feller.Record[0x24] & 7) != 0, $"The walk that begins at the end of a swing is written into its own record (the other unit untouched {worker.Record.SequenceEqual(kept)}, +2D = {feller.Record[0x2d]:X2}, +24 = {feller.Record[0x24]:X2})");
        // 7FF0..800F: a unit without a route spends a search of the update ([1C61]) also on the cell of its goal, before 73F5 finds nothing; the walk ends blocked (23.12: two carriers of the map 2 took two of the five searches of every update).
        var guard = battle.SpawnForTest(1, battle.PlayerCastle.Cell + new Vector2I(7, 17), 0); guard.Goal = guard.Cell; guard.Route.Clear();
        guard.Record[0x22] = (byte)guard.Cell.X; guard.Record[0x23] = (byte)guard.Cell.Y; guard.Record[0x2d] = 0x22; guard.Record[0x24] = 0; battle.StepBudget = 5; var stood = guard.Position; battle.StepWalk(guard);
        Check(battle.StepBudget == 4 && guard.Position == stood, $"A unit without a route on the cell of its goal spends one search of the update ({battle.StepBudget} of 5 left)");
    }
    private void CaptureChecks()
    {
        using var battle = CreateFundedSkirmish();
        SkirmishActor? mill = null; Vector2I millCell = default;
        for (int r = 4; r < 14 && mill == null; r++)
            for (int dy = -r; dy <= r && mill == null; dy++)
                for (int dx = -r; dx <= r && mill == null; dx++)
                {
                    var cell = battle.PlayerCastle.Cell + new Vector2I(dx, dy);
                    if (Math.Max(Math.Abs(dx), Math.Abs(dy)) == r && battle.ProbeMill(cell).Status == ConstructionPlacementStatus.Clear) { mill = battle.BuildMill(cell); millCell = cell; }
                }
        Check(mill != null, "The player builds a lumbermill for the capture");
        for (int t = 0; t < (int)(400 * 18.2) && mill!.ConstructionRemaining > 0; t++) battle.Advance(1 / 18.2);
        var foe = battle.Actors.First(a => a.Team != 0 && a.Alive && !a.Structure && !a.Worker && (System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(a.Parameters.AsSpan(0x40)) & 0x1000) != 0);
        byte oldOwner = mill!.Record[3], newOwner = foe.Record[3];
        var entry = battle.MillEntry(millCell);
        Teleport(battle, foe, entry.X, entry.Y);
        int at(byte x, byte y) => y * battle.Occupancy.Width + x;
        var entryCell = new Vector2I((int)(entry.X >> 5), (int)(entry.Y >> 5));
        int captures = battle.AiBlock(newOwner)[0x17b + 3 * oldOwner];
        foe.Record[0x17] |= 0x40; mill.Record[0x17] |= 0x40;
        battle.Advance(1 / 18.2);
        Check((foe.Record[0x17] & 0x80) != 0 && System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(mill.Record.AsSpan(0x1c)) == foe.Id && mill.Record[0x22] == 1 && (mill.Record[0x17] & 0x40) == 0
            && !battle.Occupancy.Cells.Contains(foe.Id),
            $"CB77: the enemy soldier at the entry goes into the lumbermill (+17 {foe.Record[0x17]:X2}, +1C {System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(mill.Record.AsSpan(0x1c)):X}, +22 {mill.Record[0x22]})");
        // One pass 42BB: buildings and units together, by the participant and the place in the pool.
        var turns = new List<SkirmishActor>(); battle.Visited = turns.Add; battle.Advance(1 / 18.2); battle.Visited = null;
        var keys = turns.Select(a => (a.Record[3], a.PoolRecord)).ToList(); int changes = turns.Zip(turns.Skip(1)).Count(p => p.First.Record[3] == p.Second.Record[3] && p.First.Structure != p.Second.Structure);
        Check(keys.Count > 10 && keys.Zip(keys.Skip(1)).All(p => p.First.CompareTo(p.Second) < 0) && changes > 2, $"42F4..4399: {keys.Count} objects in the order of the participants and the pool, {changes} times a building beside a unit");
        // An attacker of the building that changes hands: his +1C stays on the old record, which D1BA marks with 200h, and his tail (4360) takes it off.
        var hunter = battle.Actors.First(a => a.Team == 0 && a.Alive && !a.Structure && !a.Worker && a != battle.Hero && a.Record.Length >= 0x36 && a.Record[0x14] == 0 && System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(a.Record.AsSpan(0x1c)) == 0);
        System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(hunter.Record.AsSpan(0x1c), mill.Id);
        uint aim = 0;
        for (int t = 0; t < 80 && mill.Record[3] == oldOwner; t++) { aim = System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(hunter.Record.AsSpan(0x1c)); battle.Advance(1 / 18.2); }
        var list = battle.AiBlock(oldOwner).ToArray();
        bool request = Enumerable.Range(0, 20).Any(k => list[0x1ab + 0x15 * k] == 9 && System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(list.AsSpan(0x1ab + 0x15 * k + 8, 4)) == mill.Id);
        Check(mill.Record[3] == newOwner && mill.Team == foe.Team && mill.Record[0x22] == 0x33 /* the copy in the chain of a later participant gets its own turn in the same pass (4384) */ && battle.AiBlock(newOwner)[0x17b + 3 * oldOwner] == captures + 1 && request,
            $"CC00 + D1BA: after 32h updates the lumbermill passes to the soldier's participant {newOwner} (owner {mill.Record[3]}, +22 {mill.Record[0x22]:X}, captures {battle.AiBlock(newOwner)[0x17b + 3 * oldOwner]}, request 9 {request})");
        if (hunter.PoolRecord < mill.PoolRecord) battle.Advance(1 / 18.2);
        Check(aim == mill.Id && System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(hunter.Record.AsSpan(0x1c)) == 0, $"4360: the attacker loses the building that was handed over (+1C {aim:X} -> {System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(hunter.Record.AsSpan(0x1c)):X})");
        for (int t = 0; t < 20 && (foe.Record[0x17] & 0x80) != 0; t++) battle.Advance(1 / 18.2);
        Check((foe.Record[0x17] & 0x80) == 0 && mill.Record[0x22] == 0 && battle.Occupancy.Cells.Contains(foe.Id),
            $"CB21: at 3Ch the soldier comes out at his place with his footprint (+17 {foe.Record[0x17]:X2}, +22 {mill.Record[0x22]})");
        // The next soldier of the same participant holds his own lumbermill: D1BA copies the record inside the same chain and clears 280h of +17 all the same (the map 2 with the original AI: a mine kept 200h, and 4360 took it
        // from everybody who was sent to attack it).
        var second = battle.Actors.First(a => a != foe && a.Team == foe.Team && a.Record[3] == newOwner && a.Alive && !a.Structure && !a.Worker && (System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(a.Parameters.AsSpan(0x40)) & 0x1000) != 0);
        foe.Removed = true; battle.Occupancy.ClearReference(foe.Id);
        Teleport(battle, second, entry.X, entry.Y); second.Record[0x17] |= 0x40; mill.Record[0x17] |= 0x40; battle.Advance(1 / 18.2);
        bool inside = (second.Record[0x17] & 0x80) != 0; int own = battle.AiBlock(newOwner)[0x17b + 3 * newOwner], left = 0;
        for (; left < 90 && mill.Record[0x22] != 0; left++) battle.Advance(1 / 18.2);
        Check(inside && left is > 50 and < 70 && mill.Record[3] == newOwner && (mill.Record[0x18] & 2) == 0 && battle.AiBlock(newOwner)[0x17b + 3 * newOwner] == own + 1 && second.Alive && (second.Record[0x17] & 0x80) == 0,
            $"D1BA for the owner himself: inside {inside}, out after {left} updates, owner {mill.Record[3]}, +17 {mill.Record[0x17]:X2} +18 {mill.Record[0x18]:X2}, captures {own} -> {battle.AiBlock(newOwner)[0x17b + 3 * newOwner]}");
        foe = second;
        // A soldier who dies inside (the map 2: a militiaman with two points of health went into a sawmill and bled to death there). His first update as a dead man makes +19 negative (A4DF), so the tail of the building (4368) takes
        // him out of its +1C. It counts on: at 32h CC0C reads the owner from the start of the pool (+3 of the base is the byte +2 of the first record), at 3Ch CB21 finds +1C = 0 and nobody comes out.
        foe.Removed = true; battle.Occupancy.ClearReference(foe.Id);
        var man = battle.Actors.First(a => a.Team == 0 && a.Alive && !a.Structure && !a.Worker && a != battle.Hero && (System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(a.Parameters.AsSpan(0x40)) & 0x1000) != 0);
        Teleport(battle, man, entry.X, entry.Y); man.Record[0x17] |= 0x40; mill.Record[0x17] |= 0x40; battle.Advance(1 / 18.2);
        Check((man.Record[0x17] & 0x80) != 0 && mill.Record[0x22] == 1, $"Another soldier goes in (+17 {man.Record[0x17]:X2}, +22 {mill.Record[0x22]})");
        // 90EF: whoever takes the last health, the man lies down at his own next turn; until then his footprint stays.
        var victim = battle.Actors.First(a => a.Team == 0 && a.Alive && !a.Structure && !a.Worker && a != battle.Hero && a != man && (a.Record[0x17] & 0x80) == 0 && battle.Occupancy.Cells.Contains(a.Id));
        victim.Record[0x19] = 0; typeof(Skirmish).GetMethod("Kill", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance)!.Invoke(battle, [victim]);
        bool stands = !victim.Removed && battle.Occupancy.Cells.Contains(victim.Id); battle.Advance(1 / 18.2);
        Check(stands && victim.Dying && (victim.Record[0x19] & 0xf0) == 0xf0 && !battle.Occupancy.Cells.Contains(victim.Id), $"90EF: a man struck down keeps his cell until his own turn (before {stands}, dying {victim.Dying}, +19 {victim.Record[0x19]:X})");
        int plane = (man.Record[0x0d] & 3) * battle.Occupancy.Width * battle.Occupancy.Height;
        man.Record[0x19] = 0; int held = 0; battle.Advance(1 / 18.2); bool forgotten = System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(mill.Record.AsSpan(0x1c)) == 0; byte heir = battle.FirstOfPool()![2];
        for (; held < 90 && mill.Record[0x22] != 0; held++) battle.Advance(1 / 18.2);
        Check(man.Removed && forgotten && held is > 50 and < 70 && mill.Record[0x22] == 0 && mill.Record[3] == heir && (man.Record[0x17] & 0x80) != 0 && battle.Occupancy.Cells[plane + at((byte)entryCell.X, (byte)entryCell.Y)] == 0,
            $"The tail 4368 forgets the soldier who died inside: the building goes on after {held} updates, nobody comes out (forgotten {forgotten}, owner {mill.Record[3]} of {heir}, +17 {man.Record[0x17]:X2}, +22 {mill.Record[0x22]}, the cell {battle.Occupancy.Cells[plane + at((byte)entryCell.X, (byte)entryCell.Y)]:X})");
        // A4DF turns its frames on the even values of +2E, which 8227 counts for the dead too: DAT[4F] frames of two updates each (the scripts of ARMY__01/02/03 run in NORWIND.EXE: 15 updates for 7 frames).
        var last = battle.Actors.First(a => a.Team == 0 && a.Alive && !a.Structure && !a.Worker && a != battle.Hero && (a.Record[0x17] & 0x80) == 0); last.Record[0x19] = 0; battle.Advance(1 / 18.2);
        int frames = last.Record[0x15], lying = 1; for (; lying < 100 && last.Dying; lying++) battle.Advance(1 / 18.2);
        Check(frames > 0 && lying is var all && all >= 2 * frames + 1 && all <= 2 * frames + 7, $"A4DF: the death lasts two updates a frame ({frames} frames, {lying} updates with the countdown EFh.. of the end)");
        // One whose health ends just before the way out: CB21 (3Ch) clears his 80h while A4DF still counts his six updates (+19 from 0 to FAh), so his next update is the ordinary death of a man on the map and
        // the cell of the entry is free in the end.
        man.Record[0x17] = 0; battle.Occupancy.ClearReference(man.Id);
        var late = battle.Actors.First(a => a.Team == 0 && a.Alive && !a.Structure && !a.Worker && a != battle.Hero && (System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(a.Parameters.AsSpan(0x40)) & 0x1000) != 0);
        Teleport(battle, late, entry.X, entry.Y); late.Record[0x17] |= 0x40; mill.Record[0x17] |= 0x40; battle.Advance(1 / 18.2);
        for (int t = 0; t < 90 && mill.Record[0x22] != 0x3a; t++) battle.Advance(1 / 18.2);
        bool inTime = mill.Record[0x22] == 0x3a && (late.Record[0x17] & 0x80) != 0; late.Record[0x19] = 0;
        for (int t = 0; t < 400 && battle.Occupancy.Cells.Contains(late.Id) | t < 10; t++) battle.Advance(1 / 18.2);
        Check(inTime && mill.Record[0x22] == 0 && !late.Alive && !battle.Occupancy.Cells.Contains(late.Id),
            $"A soldier who dies as he comes out leaves the entry free (in time {inTime}, +22 {mill.Record[0x22]}, alive {late.Alive}, removed {late.Removed}, +17 {late.Record[0x17]:X2}, +19 {late.Record[0x19]:X2}, on the plane {battle.Occupancy.Cells.Contains(late.Id)})");
    }
}

public partial class TestRunner
{
    /// <summary>FS:99 = BE6F from the farm's idle handler (ARMY__02.WRK 756, state 0): with the chance 9E41 &amp; 0Fh = 0 and the condition within a quarter of DAT[45] it asks 9727 for 8Bh (the smoke column 0Bh of the
    /// army 0, ARMY__00.WRK 9D5) on the layer 2 at the offset (3, −1Ch) of the farm; the pool makes it with the column's AH = 0 and steps it until its 14 frames are done.</summary>
    private void SmokeChecks()
    {
        using var battle = CreateFundedSkirmish();
        var farm = battle.Actors.First(a => a.Alive && a.Structure && a.ConstructionRemaining <= 0 && battle.ConstructionScriptKind(a) == 12);
        uint fx = System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(farm.Record.AsSpan(4)), fy = System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(farm.Record.AsSpan(8));
        bool Smoke(byte[] e) => e[0] == OriginalBurnRules.Column && e[1] == 0 && e[5] == 2 && Math.Abs((int)System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(e.AsSpan(7)) - (int)(fx + 3)) <= 64;
        bool seen = false;
        for (int t = 0; t < 400 && !seen; t++) { battle.Advance(1 / 18.2); seen = battle.Stones.Any(Smoke); }
        Check(seen, $"The farm's idle handler smokes: FS:99 = BE6F asks 9727 for the column 8Bh, the pool makes it (farm condition {farm.Record[0x19]}, DAT[45] {farm.Parameters[0x45]})");
    }
    /// <summary>The frame tail C8E0 gives the ZF that the script sees after FS:41 (ScriptWorld.AfterHandler): a healthy idle farm whose handler answers ZF = 1 (+14 bit 40h, Idle) is not ruined,
    /// so the farm's tail (79D, FarmCounter with remove) must not run and the support of the owner (+2C) must not drop; with the handler's ZF passed on (the former adapter) it dropped by DAT[78] every update.</summary>
    private void FrameTailChecks()
    {
        using var battle = CreateFundedSkirmish();
        uint Support(SkirmishActor f) => System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(battle.ParticipantRecord((int)f.Record[3])[0x2c..]);
        bool Healthy(SkirmishActor a) => a.Alive && a.Structure && a.ConstructionRemaining <= 0 && battle.ConstructionScriptKind(a) == 12 && (sbyte)a.Record[0x19] > (sbyte)a.Parameters[0x46];
        SkirmishActor? farm = null;
        for (int t = 0; t < 400 && farm == null; t++) { battle.Advance(1 / 18.2); farm = battle.Actors.FirstOrDefault(a => Healthy(a) && Support(a) > 0); }   // the census D453 fills +2C of the AI owners
        if (farm == null) { Check(false, "A healthy farm whose owner has farm support appears"); return; }
        uint Support0() => Support(farm);
        int drops = 0;
        for (int t = 0; t < 8; t++)
        {
            uint before = Support0();
            farm.Record[0x14] = 0x40;
            battle.Advance(1 / 18.2);
            if (Support0() < before) drops++;
        }
        Check(drops == 0 && farm.Alive && Support0() > 0, $"A healthy idle farm whose handler answers ZF = 1 keeps the farm support: the ZF after FS:41 is the frame tail's (C8E0), not the handler's ({drops} drops of +2C, support {Support0()}, owner {farm.Record[3]})");
    }
    /// <summary>A damaged building explodes: the frame tail C8E0 sees the condition drop below the previous one (+19 &lt; +1A), takes the lower stage frame and asks 9727 for DAT[4F] (the farm: 8Dh, the explosion 0Dh of
    /// the army 0, A6C) on the layer 2 at the building; the pool runs its AH = 0 (<see cref="OriginalObjectScripts.Explosion"/>) and steps it, and its fragments (8DA) fly and vanish. Before, the tail's 9727 was dropped.</summary>
    private void DamageExplosionChecks()
    {
        using var battle = CreateFundedSkirmish();
        var farm = battle.Actors.First(a => a.Alive && a.Structure && a.ConstructionRemaining <= 0 && battle.ConstructionScriptKind(a) == 12 && a.Record[0x19] == a.Parameters[0x45]);
        uint fx = System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(farm.Record.AsSpan(4)), fy = System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(farm.Record.AsSpan(8));
        bool Boom(byte[] e) => e[1] == 0 && e[0] == farm.Parameters[0x4f] - 0x80 && e[5] == 2
            && System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(e.AsSpan(7)) == fx && System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(e.AsSpan(0xc)) == fy;
        Check(!battle.Stones.Any(Boom), "No explosion stands at the farm before it is hit");
        farm.Record[0x19] = (byte)(farm.Record[0x19] - 30);   // a hit takes 30 of the condition
        bool seen = false; ushort frame = 0; int flames = 0;
        for (int t = 0; t < 4 && !seen; t++) { battle.Advance(1 / 18.2); if (battle.Stones.FirstOrDefault(Boom) is { } e) { seen = true; frame = System.Buffers.Binary.BinaryPrimitives.ReadUInt16LittleEndian(e.AsSpan(3)); flames = battle.Fragments.Count; } }
        Check(seen && frame is >= 0x97 and < 0x97 + 0x12,
            $"The frame tail C8E0 of a damaged farm asks 9727 for its DAT[4F] (8Dh): the explosion 0Dh of the army 0 (A6C) at the farm on the layer 2 (frame {frame:X}, condition {farm.Record[0x19]})");
        // A6C with BL = the drop of the condition (30 ≥ 4, pushed by C9EC, 9727's [EBP+8]) throws 3 fragments of the army 0 type 9 (8DA, planks), which fly (FS:AD, FS:A5) and then lie and vanish
        Check(flames is >= 1 and <= 3, $"The explosion of a farm that lost 30 of its condition throws its fragments, the fragments 8DA ({flames})");
        for (int t = 0; t < 60 && battle.Stones.Any(Boom); t++) battle.Advance(1 / 18.2);
        for (int t = 0; t < 400 && battle.Fragments.Count > 0; t++) battle.Advance(1 / 18.2);
        Check(battle.Fragments.Count == 0, $"The fragments land and vanish ({battle.Fragments.Count} left)");
        Check(!battle.Stones.Any(Boom), "The explosion plays its 12h frames of two updates (AD5) and frees its slot");
    }
}
