using System.Threading.Tasks;
using Godot;
using Northwind;

public partial class TestRunner
{
    private const double SquadStep = 1 / 18.2;
    private static Vector2I[] WholeMap(Skirmish b) => [Vector2I.Zero, new(b.Map.Width - 1, b.Map.Height - 1)];
    private static SkirmishActor[] OwnUnits(Skirmish b) => b.Actors.Where(a => a.Team == 0 && a.Alive && !a.Structure && a.Record[0x0f] != 0).ToArray();
    private static string TargetText(Skirmish b, SkirmishActor a) => b.Find(BitConverter.ToUInt32(a.Record, 0x1c)) is { } t ? $"{t.Source.TemplateFile[6..8]}{t.Source.TemplateName}:{t.Record[3]}@{t.Cell.X},{t.Cell.Y}h{t.Health}" : $"-{BitConverter.ToUInt32(a.Record, 0x1c):X}";
    private static string SquadText(Skirmish b, byte id) => $"record [{Convert.ToHexString(b.PlayerSquad(id))}] members {string.Join(' ', b.SquadMembers(id).Select(a => $"{a.Source.TemplateName}@{a.Cell.X},{a.Cell.Y}/{a.Record[0x14]:X2}.{a.Record[0x15]:X}.{a.Health}>{TargetText(b, a)}"))}";

    /// <summary>The squads of the player in the battle: 4B12 (the box), 1ED26/1F078 (the squad on the march), 1F464 and 1F306 (the orders), the journal.</summary>
    private void PlayerSquadBattleChecks()
    {
        using (var battle = DeathBattle(1))
        {
            battle.Advance(SquadStep); var units = OwnUnits(battle); var hero = battle.Hero; var all = WholeMap(battle);
            var empty = Enumerable.Range(0, battle.Map.Width).Select(x => new Vector2I(x, 0)).First(c => units.All(u => u.Cell != c));
            Check(battle.SelectBox(empty, empty) == default && battle.PlayerSquads().Count == 0, "4B79: a box without units selects nothing and leaves no squad behind");
            Check(battle.SelectBox(hero.Cell, hero.Cell) == new Skirmish.Picked(hero.Id, 0) && battle.PlayerSquads().Count == 0 && hero.Record[0x1b] == 0, "4B8E: one unit in the box is selected alone, without a squad");
            Check(battle.SelectBox(battle.PlayerCastle.Cell, battle.PlayerCastle.Cell) == default, "B616: a building is not taken by the box");
            var picked = battle.SelectBox(all[0], all[1]);
            Check(picked == new Skirmish.Picked(0, 0xff) && battle.SquadMembers(0xff).ToHashSet().SetEquals(units) && units.Contains(hero), $"The box over the whole map makes the squad FFh of all {units.Length} units ({picked}; {SquadText(battle, 0xff)})");
            var pair = units.Where(u => u != hero).OrderBy(u => u.Position.DistanceTo(hero.Position)).First();
            Vector2I low = new(Math.Min(hero.Cell.X, pair.Cell.X), Math.Min(hero.Cell.Y, pair.Cell.Y)), high = new(Math.Max(hero.Cell.X, pair.Cell.X), Math.Max(hero.Cell.Y, pair.Cell.Y));
            var second = battle.SelectBox(high, low);   // any two corners
            Check(second.Squad == 0xfe && battle.SquadMembers(0xfe).Contains(hero) && !battle.SquadMembers(0xff).Contains(hero) && battle.PlayerSquads().SequenceEqual([(byte)0xff, (byte)0xfe]),
                $"A second box makes the squad FEh and takes its units from the first one ({second}, squads {string.Join(' ', battle.PlayerSquads())})");
            battle.LeaveSquad([hero.Id]); Check(hero.Record[0x1b] == 0, "608E: a unit let go is in no squad");
        }
        using (var battle = DeathBattle(1))
        {
            battle.Advance(SquadStep); var all = WholeMap(battle); byte id = battle.SelectBox(all[0], all[1]).Squad; var members = battle.SquadMembers(id);
            var start = battle.Hero.Cell; Vector2I goal = default; int best = -1;
            for (int y = 2; y < battle.Map.Height - 2; y++) for (int x = 2; x < battle.Map.Width - 2; x++)
            {
                var c = new Vector2I(x, y); int d = Math.Max(Math.Abs(x - start.X), Math.Abs(y - start.Y));
                if (d is >= 8 and <= 12 && d > best && battle.CanStand(battle.Hero, c)) { best = d; goal = c; }
            }
            Check(battle.SquadMove(id, goal) && battle.PlayerSquad(id)[2] == 1 && battle.PlayerSquad(id)[4] == 0x80, $"1F464: the squad gets the state 1 with the priority 80h ({SquadText(battle, id)})");
            for (int i = 0; i < 1200; i++) battle.Advance(SquadStep);
            int near = members.Count(m => m.Alive && Math.Max(Math.Abs(m.Cell.X - goal.X), Math.Abs(m.Cell.Y - goal.Y)) <= 6);
            Check(near >= members.Count(m => m.Alive) - 1, $"The squad comes to the cell {goal} ({near} of {members.Count})");
        }
        using (var battle = DeathBattle(1))
        {
            battle.Advance(SquadStep); var all = WholeMap(battle); byte id = battle.SelectBox(all[0], all[1]).Squad; var castle = battle.Objective; int full = castle.Health;
            bool first = battle.SquadAttack(id, castle.Id), again = battle.SquadAttack(id, castle.Id);
            Check(!first && again && battle.PlayerSquad(id)[2] == 2, $"4F04: the first order against a peaceful people only asks, the second gives the squad the state 2 ({first} {again} {SquadText(battle, id)})");
            for (int i = 0; i < 9000 && battle.Outcome == "" && castle.Health == full; i++) battle.Advance(SquadStep);
            Check(castle.Health < full, $"1F1DF: the squad marches to the castle {castle.Cell}, fights there and strikes it ({castle.Health} of {full}; {SquadText(battle, id)})");
        }
        using (var battle = DeathBattle(1))
        {
            // The journal: the boxes, the orders of the squads and a unit let go play again to the same world.
            battle.Recording = true; var all = WholeMap(battle); battle.Advance(SquadStep); byte id = battle.SelectBox(all[0], all[1]).Squad; battle.SquadMove(id, battle.Hero.Cell + new Vector2I(-6, -4)); for (int i = 0; i < 120; i++) battle.Advance(SquadStep);
            battle.LeaveSquad([battle.Hero.Id]); battle.SelectBox(battle.Hero.Cell - Vector2I.One * 3, battle.Hero.Cell + Vector2I.One * 3); for (int i = 0; i < 60; i++) battle.Advance(SquadStep);
            battle.LeaveSquad([battle.SquadMembers(battle.PlayerSquads()[0])[0].Id]); for (int i = 0; i < 20; i++) battle.Advance(SquadStep);
            string played = WorldFingerprint(battle); var squads = battle.PlayerSquads();
            using var again = DeathBattle(1); again.Replay([.. battle.Journal], [.. battle.SearchCuts]);
            Check(WorldFingerprint(again) == played && again.PlayerSquads().SequenceEqual(squads) && squads.All(q => again.PlayerSquad(q).SequenceEqual(battle.PlayerSquad(q)) && again.SquadMembers(q).Select(a => a.Id).SequenceEqual(battle.SquadMembers(q).Select(a => a.Id))),
                $"The journal restores the squads ({string.Join(' ', squads)})");
        }
    }

    /// <summary>The workers in a squad: the order of the squad walks them through the orders of the port.</summary>
    private void PlayerSquadWorkerChecks()
    {
        using var battle = CreateFundedSkirmish(); battle.Recording = true; battle.AiEnabled = false; battle.QueueWorker(); battle.QueueWorker();
        for (int i = 0; i < 1500 && battle.Actors.Count(a => a.Team == 0 && a.Worker) < 2; i++) battle.Advance(SquadStep);
        var workers = battle.Actors.Where(a => a.Team == 0 && a.Worker && a.Alive).Take(2).ToArray(); Check(workers.Length == 2, "Two workers for the squad");
        byte id = battle.FormSquad(workers.Select(w => w.Id)).Squad; var from = workers[0].Cell; Vector2I? goal = null;
        for (int r = 7; r < 12 && goal == null; r++) for (int dy = -r; dy <= r && goal == null; dy++) for (int dx = -r; dx <= r && goal == null; dx++)
            if (Math.Max(Math.Abs(dx), Math.Abs(dy)) == r && battle.Inside(from + new Vector2I(dx, dy)) && battle.CanStand(workers[0], from + new Vector2I(dx, dy))) goal = from + new Vector2I(dx, dy);
        Check(id != 0 && battle.SquadMove(id, goal!.Value), "A squad of workers takes the order"); for (int i = 0; i < 900; i++) battle.Advance(SquadStep);
        Check(workers.All(w => Math.Max(Math.Abs(w.Cell.X - goal!.Value.X), Math.Abs(w.Cell.Y - goal.Value.Y)) <= 6), $"The workers come to {goal} from {from} ({SquadText(battle, id)})");
        using var again = CreateFundedSkirmish(); again.AiEnabled = false; again.Replay([.. battle.Journal], [.. battle.SearchCuts]);
        Check(WorldFingerprint(again) == WorldFingerprint(battle) && battle.Journal.All(e => e.Op is not ("Move" or "Stop" or "Attack")), "The commands the squad gives its workers are not orders of the journal, the replay gives them again");
    }
    /// <summary>The squad of four workers: 50F4 → 1F62B (the state 9), 53D3 → 1F71A (the state 10), 52A6 → 1FB9C (the state 5): the orders go into the record of the squad, 1F476 and 1F653 give them to the workers, whose records lead them.</summary>
    private void PlayerSquadJobChecks()
    {
        using var battle = CreateFundedSkirmish(); battle.Recording = true; battle.AiEnabled = false; for (int i = 0; i < 4; i++) battle.QueueWorker();
        for (int i = 0; i < 4000 && battle.Actors.Count(a => a.Team == 0 && a.Worker) < 4; i++) battle.Advance(SquadStep);
        var workers = battle.Actors.Where(a => a.Team == 0 && a.Worker && a.Alive).ToArray(); Check(workers.Length == 4, $"Four workers for the squad ({workers.Length})");
        byte[] States() => workers.Select(w => (byte)(w.Record[0x14] & 0x7f)).ToArray();
        bool Sent(SkirmishActor w, byte order) => (w.Record[0x14] & 0x78) == order || (w.Record[0x14] & 0x47) == (order >> 3 & 7);
        var tree = EconomyTree(battle, workers[0]); var mill = battle.BuildMill(EconomyMillCell(battle, tree)) ?? throw new InvalidOperationException("No sawmill");
        for (int i = 0; i < 3000 && mill.ConstructionRemaining > 0; i++) battle.Advance(SquadStep); Check(mill.ConstructionRemaining == 0, "The sawmill is ready");
        battle.GatherTimber([workers[0].Id], tree); for (int i = 0; i < 4000 && workers[0].Record[0x31] != 3; i++) battle.Advance(SquadStep); Check(workers[0].LastJob != null && workers[0].Record[0x31] == 3, "One of them has a job of its own and carries a load");
        byte id = battle.FormSquad(workers.Select(w => w.Id)).Squad; var rest = States();
        battle.Rules.OldSurrender = true; Check(!battle.SquadTimber(id, battle.PlayerCastle.Cell) && battle.PlayerSquad(id)[2] == 0, "The journals before the version 38: no order without a tree"); battle.Rules.OldSurrender = false;
        Check(!battle.SquadTimber(id, new(-1, 0)) && battle.PlayerSquad(id)[2] == 0, "50F4: no order outside the map");
        Check(battle.SquadTimber(id, battle.PlayerCastle.Cell) && battle.PlayerSquad(id)[2] == 9 && States().SequenceEqual(rest), "1F62B does not ask for a tree: the squad takes any place of the map");
        Check(battle.SquadTimber(id, tree) && States().SequenceEqual(rest), "50F4 for a group writes no member");
        var q = battle.PlayerSquad(id).ToArray(); int w0 = battle.Map.Width, h0 = battle.Map.Height;
        Check(q[2] == 9 && q[5] == 1 && q[0x4b] == 2 && q[0x1f] == 0 && BitConverter.ToUInt32(q, 0x0f) == 0 && q[0x4d] == Math.Max(0, tree.X - 5) && q[0x4e] == Math.Max(0, tree.Y - 5) && q[0x4f] == Math.Min(w0, tree.X + 5) - 1 && q[0x50] == Math.Min(h0, tree.Y + 5) - 1,
            $"1F62B: the state 9, the step 1, the gathering in the cells around the tree {tree} ({Convert.ToHexString(q)})");
        battle.Advance(SquadStep); Check(workers.All(w => w.LastJob == null && battle.IsRecordLed(w)), $"1ED87 calls all to the place: the job to retry is forgotten ({SquadText(battle, id)})"); Check((workers[0].Record[0x14] & 0x78) == 0x48 || (workers[0].Record[0x14] & 7) == 1, $"The one with a load is called too (+14 {workers[0].Record[0x14]:X}, +31 {workers[0].Record[0x31]})");
        uint wood = battle.ProducedWood; var first = new Dictionary<uint, uint>(); bool carried = false; int most = 0, felling = 0, swept = 0;
        var idle = typeof(Skirmish).GetMethod("IdleForFlow", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance)!;
        for (int i = 0; i < 12000 && (first.Count < 4 || battle.ProducedWood < wood + 200); i++)
        {
            battle.Advance(SquadStep); uint step = BitConverter.ToUInt32(battle.PlayerSquad(id)[0x1b..]);
            int now = 0; foreach (var w in workers) { if (!first.ContainsKey(w.Id) && Sent(w, 0x58)) { first[w.Id] = step; now++; } carried |= w.Record[0x31] == 3 && w.Record[0x14] is 4; if ((w.Record[0x14] & 0x47) == 3 && w.Record[0x31] == 0) { felling++; if ((bool)idle.Invoke(battle, [w])!) swept++; } }
            most = Math.Max(most, now);
        }
        Check(first.Count == 4 && most == 1 && first.Values.Distinct().Count() == 4, $"1F476: one idle worker is sent to a tree at a time, at least 32 steps apart (steps {string.Join(' ', first.Values)}, together {most}; {SquadText(battle, id)})");
        Check(felling > 0 && swept == 0, $"The flow adapter does not take a worker who fells for an idle one ({swept} of {felling})");
        Check(carried && battle.ProducedWood > wood, $"The timber is felled and brought to the sawmill ({wood} → {battle.ProducedWood})");
        var given = battle.Journal.SkipWhile(e => e.Op != "SquadTimber").Where(e => e.Op is "Move" or "Stop" or "Attack" or "GatherTimber" or "WorkMine").ToArray(); Check(workers.All(w => battle.IsRecordLed(w) && battle.IsBrainLed(w)) && given.Length == 0, $"The records lead the workers, no order of the port is given for them ({string.Join(' ', workers.Select(w => $"{battle.IsRecordLed(w)}:{w.LastJob}"))}; {string.Join(' ', given.Select(e => e.Op))})");

        var site = (from y in Enumerable.Range(battle.PlayerCastle.Cell.Y - 20, 41) from x in Enumerable.Range(battle.PlayerCastle.Cell.X - 20, 41) let cell = new Vector2I(x, y)
                    where battle.ProbeMine(cell).Status == ConstructionPlacementStatus.Clear orderby battle.MineDepositAt(cell).Count descending select cell).First();
        var mine = battle.BuildMine(site) ?? throw new InvalidOperationException("No mine"); for (int i = 0; i < 3000 && mine.ConstructionRemaining > 0; i++) battle.Advance(SquadStep);
        uint ore = battle.Metal + battle.Gold; Check(!battle.SquadMine(id, mill.Id) && battle.SquadMine(id, mine.Id), "53D3 takes a mine only"); q = battle.PlayerSquad(id).ToArray();
        Check(q[2] == 10 && q[5] == 0 && BitConverter.ToUInt32(q, 0x0f) == mine.Id, $"1F71A: the state 10 with the mine in +0F ({Convert.ToHexString(q)})");
        for (int i = 0; i < 400; i++) battle.Advance(SquadStep); Check(battle.PlayerSquad(id)[2] == 10 && workers.All(w => (w.Record[0x14] & 7) != 4 || w.Record[0x31] == 3), $"206D5: the workers at the trees are not idle and stay with them ({SquadText(battle, id)})");
        battle.Stop(workers.Select(w => w.Id)); Check(workers.All(w => (w.Record[0x14] & 0x78) == 0x40), $"B8A2: «Стоять» is the request of the state 0 ({SquadText(battle, id)})");
        battle.Advance(SquadStep); Check(workers.All(w => (w.Record[0x14] & 7) != 3 || w.Record[0x31] == 3), $"B8A2: nobody fells after it; the flow adapter (TickFlow, docs/flow.md) may move an idle worker aside on this very update ({SquadText(battle, id)})");
        bool dug = false; for (int i = 0; i < 12000 && battle.Metal + battle.Gold < ore + 40; i++) { battle.Advance(SquadStep); dug |= workers.Any(w => w.Record[0x31] is 1 or 2); }
        Check(dug && battle.Metal + battle.Gold > ore, $"1F653: the workers dig the ore and bring it to the castle ({ore} → {battle.Metal + battle.Gold}; {SquadText(battle, id)})");
        battle.LeaveSquad([workers[1].Id]); battle.Move([workers[1].Id], workers[1].Cell + new Vector2I(3, 0)); for (int i = 0; i < 200; i++) battle.Advance(SquadStep);
        string played = WorldFingerprint(battle); using var again = CreateFundedSkirmish(); again.AiEnabled = false; again.Replay([.. battle.Journal], [.. battle.SearchCuts]);
        Check(WorldFingerprint(again) == played && again.PlayerSquad(id).SequenceEqual(battle.PlayerSquad(id)), "The journal gives the orders of the squad again");
        var busy = workers.FirstOrDefault(w => w.Target != 0); for (int i = 0; i < 3000 && busy == null; i++) { battle.Advance(SquadStep); busy = workers.FirstOrDefault(w => w.Target != 0); }
        Array.Clear(busy!.Record, 0x1c, 4); battle.Advance(SquadStep); Check((busy.Record[0x14] & 7) != 2 && (busy.Record[0x14] & 0x78) != 0x50, $"The world may take the mine from +1C (the castle has the load): the worker does not get an attack for it (+14 {busy.Record[0x14]:X})");

        using var war = DeathBattle(1); using var twin = DeathBattle(1); war.Advance(SquadStep); twin.Advance(SquadStep); var all = WholeMap(war); byte me = (byte)war.Rules.PlayerSlot; var home = war.Hero.Cell; Vector2I? at = null;
        for (int r = 9; r <= 14 && at == null; r++) for (int dx = -r; dx <= r && at == null; dx++) { var c = home + new Vector2I(dx, r); if (war.Inside(c) && war.CanStand(war.Hero, c)) at = c; }
        var engine = war.SpawnForTest(16, at!.Value, 1); engine.Record[0x19] = (byte)((engine.Parameters[0x45] >> 1) - 1); twin.SpawnForTest(16, at!.Value, 1).Record[0x19] = engine.Record[0x19]; twin.Diplomacy.Hostile[me] |= 1u << engine.Record[3]; war.Recording = true; byte army = war.SelectBox(all[0], all[1]).Squad;
        war.Diplomacy.Hostile[me] &= ~(1u << engine.Record[3]); Check(!war.SquadCapture(army, engine.Id) && !war.SquadCapture(army, war.Hero.Id) && !war.SquadCapture(army, 1u << 30) && war.PlayerSquad(army)[2] == 0, "52A6 for a group refuses the machine of a peaceful neighbour, a unit and nothing");
        war.Diplomacy.Hostile[me] |= 1u << engine.Record[3]; var before = war.SquadMembers(army).Select(a => a.Record[0x14]).ToArray(); Check(war.SquadCapture(army, engine.Id), "and takes that of an enemy"); q = war.PlayerSquad(army).ToArray();
        Check(q[2] == 5 && q[4] == 0x96 && q[5] == 0 && BitConverter.ToUInt32(q, 0x0f) == engine.Id && war.SquadMembers(army).Select(a => a.Record[0x14]).SequenceEqual(before), $"1FB9C: the state 5 with the priority 96h, no member is written ({Convert.ToHexString(q)})");
        war.Advance(SquadStep); war.Advance(SquadStep); Check(war.PlayerSquad(army)[2] == 5 && war.PlayerSquad(army)[5] == 1 && war.PlayerSquad(army)[0x0d] == at.Value.X && war.PlayerSquad(army)[0x0e] == at.Value.Y, $"1FAD9 leads the squad to the machine at {at} ({SquadText(war, army)})");
        var crew = war.SquadMembers(army).ToArray(); var orders = crew.ToDictionary(a => a, _ => (byte)0); bool fought = false;
        for (int i = 0; i < 1500 && war.PlayerSquad(army)[2] == 5; i++)
        {
            war.Advance(SquadStep); fought |= war.PlayerSquad(army)[5] == 2;
            foreach (var a in crew) if (BitConverter.ToUInt32(a.Record, 0x1c) == engine.Id && orders[a] == 0 && (a.Record[0x14] & 0x78) is 0x50 or 0x58) orders[a] = (byte)(a.Record[0x14] & 0x78);
        }
        Check(fought && crew.All(a => orders[a] == ((BitConverter.ToUInt32(a.Parameters, 0x40) & 0x1000) != 0 && (a.Record[0x0f] & 8) != 0 ? 0x58 : 0x50)) && orders.Values.Distinct().Count() == 2, $"1EE02: at the machine those who can enter it get 58h, the others attack it ({string.Join(' ', crew.Select(a => $"{a.Source.TemplateName}:{orders[a]:X}"))})");
        Check(!engine.Alive && engine.Team == 1, $"The leader breaks the machine before the militia is in it (alive {engine.Alive}, team {engine.Team})");
        Check(war.SquadMembers(army).Count(a => (a.Cell - at.Value).Abs() is var d && Math.Max(d.X, d.Y) <= 8) >= war.SquadMembers(army).Count - 1, "The squad has come to the machine");
        twin.Replay([.. war.Journal], [.. war.SearchCuts]); Check(WorldFingerprint(twin) == WorldFingerprint(war), "The journal gives the capture of a squad again");

        using var peace = DeathBattle(1); peace.Advance(SquadStep); var empty = peace.SpawnForTest(16, at!.Value, 1); empty.Record[0x19] = (byte)((empty.Parameters[0x45] >> 1) - 1); peace.Diplomacy.Hostile[me] |= 1u << empty.Record[3];
        byte guard = peace.FormSquad(peace.Actors.Where(a => a.Team == 0 && a.Alive && a.Source.TemplateName == "Ополченец").Select(a => a.Id)).Squad; int men = peace.SquadMembers(guard).Count; Check(men > 1 && peace.SquadCapture(guard, empty.Id), $"A squad of the militia alone ({men})");
        int taken = 0; for (; taken < 1500 && empty.Team == 1 && empty.Alive; taken++) peace.Advance(SquadStep); for (int i = 0; i < 8; i++) peace.Advance(SquadStep);
        Check(empty.Alive && empty.Team == 0 && empty.Record[0x31] == 0 && peace.SquadMembers(guard).Count == men - 1, $"One of them takes the machine (after {taken} steps, alive {empty.Alive}, team {empty.Team}, +31 {empty.Record[0x31]:X}, the squad {men} → {peace.SquadMembers(guard).Count})");
    }
    /// <summary>The squads with the whole game around them: the settlements play, the squad is sent at every enemy in turn (gathering, the fight, the retreat, the call for help: 1F1DF, 1F72C, the requests of 209B0) for the three heroes.</summary>
    private void PlayerSquadSoak()
    {
        foreach (int hero in new[] { 0, 1, 2 })
        {
            var seen = new SortedSet<string>(); int orders = 0;
            using var battle = DeathBattle(new[] { 1, 7, 9 }[hero], r => { r.PlayerSlot = hero; r.TestMode = true; r.HordeSlot = 4; }); battle.AiEnabled = true; battle.Recording = true; var all = WholeMap(battle);
            for (int i = 0; i < 9000 && battle.Outcome == ""; i++)
            {
                if (i % 1500 == 1)
                {
                    byte id = battle.SelectBox(all[0], all[1]).Squad; if (id == 0) break;
                    var foes = battle.Actors.Where(a => a.Alive && a.Record[3] != hero && battle.Attackable(a)).OrderBy(a => a.Position.DistanceTo(battle.Hero.Position)).ToArray();
                    if (foes.Length > 0) { var foe = foes[i / 1500 * 7 % foes.Length]; if (battle.SquadAttack(id, foe.Id) || battle.SquadAttack(id, foe.Id)) orders++; }
                }
                foreach (var unit in OwnUnits(battle)) unit.Health = unit.MaxHealth;   // the long life lets the squad see every state
                battle.Advance(SquadStep);
                foreach (byte id in battle.PlayerSquads()) { var q = battle.PlayerSquad(id); seen.Add($"{q[2]}.{Math.Min(q[5], (byte)5)}"); }
            }
            GD.Print($"Soak {battle.Rules.PlayerSlot}: orders {orders}, states {string.Join(' ', seen)}, alive {OwnUnits(battle).Length}, {battle.Elapsed:0} s, {battle.Outcome}");
            Check(orders > 0 && seen.Count > 3, $"The squads of the participant {hero} go through their states in a live game ({string.Join(' ', seen)})");
        }
    }

    /// <summary>The squads on the screen for each of the three heroes (the participants 0, 1 and 2): the picture and the name of the leader, the box dragged over a scrolled map, the flag, the click on it, the loss of the bearer, a load.</summary>
    private async Task PlayerSquadSceneChecks()
    {
        string root = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "northwind-squads-" + Guid.NewGuid().ToString("N")); System.IO.Directory.CreateDirectory(root);
        var before = (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current);
        int slot = 9950; while (new[] { "game", "campaign", "auto" }.Any(k => System.IO.File.Exists(SkirmishMain.SlotFile(k, slot)))) slot++;
        try
        {
            var sprites = new HashSet<int>();
            for (int hero = 0; hero < 3; hero++)
            {
                string name = new[] { "Олег", "Игорь", "Эйрик" }[hero];
                GameSession.Slot = slot; GameSession.HeroName = name; GameSession.HeroRecord = hero; GameSession.TestMode = false; GameSession.NewGame = true; GameSession.LoadPath = null; GameSession.StartMap = 1; MapAssets.Current = 1;
                var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); scene.ProcessMode = ProcessModeEnum.Disabled; scene.CampaignSavePath = System.IO.Path.Combine(root, $"{hero}.sav"); AddChild(scene);
                try { await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); await SquadScene(scene, name, hero, sprites); }
                finally { RemoveChild(scene); scene.QueueFree(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
            }
            Check(sprites.Count == 3, "The three heroes have three different pictures");
        }
        finally
        {
            foreach (var kind in new[] { "game", "campaign", "auto" }) if (System.IO.File.Exists(SkirmishMain.SlotFile(kind, slot))) System.IO.File.Delete(SkirmishMain.SlotFile(kind, slot));
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current) = before; System.IO.Directory.Delete(root, true);
        }
    }
    private async Task SquadScene(SkirmishMain scene, string name, int player, HashSet<int> sprites)
    {
        async Task Frame() => await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        var battle = scene.Battle; battle.Advance(SquadStep); int sprite = new[] { 196, 195, 197 }[player]; string who = $"{name} (map {MapAssets.Current})";
        var leader = scene.Hud.Leader(battle.Hero); Check(battle.Rules.PlayerSlot == player && leader == (name, sprite), $"5744..576F: {who} is shown with his own name and picture {sprite} ({leader})"); if (leader is { } l) sprites.Add(l.Sprite);
        Check(battle.PlayerCastle.Alive == false || scene.Hud.Leader(battle.PlayerCastle) == null, "Only a leader has a picture of its own");

        // The box from the upper left corner of the map to the lower right one, with the view moved between the press and the release.
        void Mouse(MouseButton button, bool pressed, Vector2 at) { var e = new InputEventMouseButton { ButtonIndex = button, Pressed = pressed, Position = at }; if (pressed) scene._UnhandledInput(e); else scene._Input(e); }   // the release is taken in _Input: also over the panel
        var window = scene.MapScreenRect; var map = new Vector2(battle.Map.Width, battle.Map.Height) * 32;
        bool back = player == 1;   // Игорь: from the lower right corner to the upper left one
        async Task Corner(bool pressed, bool low) { scene.FocusWorld(low ? map : Vector2.Zero); await Frame(); Mouse(MouseButton.Left, pressed, low ? window.End - Vector2.One : window.Position + Vector2.One); }
        await Corner(true, back); await Corner(false, !back); await Frame();
        var units = OwnUnits(battle); byte squad = scene.SelectedSquad;
        Check(units.Length >= 2 && squad == 0xff && scene.Selection.SetEquals(units.Select(u => u.Id)) && scene.SquadFlags.Count == 1, $"{who}: the box dragged over the scrolled map selects all {units.Length} units as one squad with a flag (squad {squad}, selected {scene.Selection.Count}, flags {scene.SquadFlags.Count})");
        if (scene.SquadFlags.Count == 0) return;
        var flag = scene.SquadFlags[0]; var bearer = battle.Find(BitConverter.ToUInt32(flag, 0x18))!; ushort Phase() => BitConverter.ToUInt16(flag, 0x15);
        Check(bearer == battle.SquadMembers(squad)[0] && SkirmishMain.FlagRect(flag) == new Rect2(bearer.Position - new Vector2(0x17, 0x3c), 0x31, 0x31), $"BA2E, 65E8: the first unit of the chain ({bearer.Source.TemplateName}) bears the flag, 17h left of him and 3Ch above");
        var phases = new HashSet<ushort>(); for (int i = 0; i < 80; i++) { scene.RunClock(1 / SkirmishMain.TimerHz); phases.Add(Phase()); }
        int wind = 0xe7 + 5 * ((battle.Wind.Direction + 8) & 14); Check(phases.Count >= 10 && phases.All(p => p is >= 0xe7 and <= 0x136) && phases.Contains((ushort)wind), $"6622: the flag flutters through ten frames in the direction of the wind {battle.Wind.Direction} ({string.Join(' ', phases)})");

        if (player == 0)
        {
            // The game itself runs: the button is held in the upper left corner, the arrow keys scroll the map to the other end, the button is let go there. Every frame goes through _Process.
            scene.SelectOne(battle.Hero.Id); scene.FocusWorld(Vector2.Zero); scene.ProcessMode = ProcessModeEnum.Inherit; await Frame();
            void Send(InputEvent e) { if (e is InputEventKey) Input.ParseInputEvent(e); else GetTree().Root.PushInput(e, true); /* the coordinates of the view: the headless window is 64 x 64 */ } void Keys(bool down) { foreach (var key in new[] { Key.Right, Key.Down }) Send(new InputEventKey { Keycode = key, PhysicalKeycode = key, Pressed = down }); }
            Send(new InputEventMouseButton { ButtonIndex = MouseButton.Left, Pressed = true, Position = window.Position + Vector2.One * 2 }); await Frame(); Keys(true);
            ulong began = Time.GetTicksMsec(); while (scene.VisibleWorld().End.DistanceTo(map) > 40 && Time.GetTicksMsec() - began < 30000) await Frame();
            var end = scene.VisibleWorld().End; Keys(false);
            Send(new InputEventMouseMotion { Position = window.End - Vector2.One * 2 }); Send(new InputEventMouseButton { ButtonIndex = MouseButton.Left, Pressed = false, Position = window.End - Vector2.One * 2 });
            await Frame(); await Frame(); scene.ProcessMode = ProcessModeEnum.Disabled; var alive = OwnUnits(battle); squad = scene.SelectedSquad;
            Check(end.DistanceTo(map) <= 40 && squad == 0xfe && scene.Selection.SetEquals(alive.Select(u => u.Id)), $"In the running game the box is drawn while the map scrolls to {end} and takes all {alive.Length} units (squad {squad}, selected {scene.Selection.Count})");
            units = alive; flag = scene.SquadFlags.First(f => f[2] == squad); bearer = battle.Find(BitConverter.ToUInt32(flag, 0x18))!; scene.RunClock(2 / SkirmishMain.TimerHz);
        }

        // Something else is selected, then a click on the flag brings the whole squad back.
        scene.FocusWorld(bearer.Position); await Frame(); Vector2 Screen(Vector2 p) => scene.GetViewport().GetCanvasTransform() * p;
        scene.Selection.Clear(); if (battle.PlayerCastle.Alive) scene.Selection.Add(battle.PlayerCastle.Id);
        Check(scene.SelectedSquad == 0 && scene.SquadFlags.Count == 1, "The flag stays when something else is selected");
        var at = Screen(SkirmishMain.FlagRect(flag).GetCenter()); Mouse(MouseButton.Left, true, at); Mouse(MouseButton.Left, false, at);
        Check(scene.SelectedSquad == squad && scene.Selection.SetEquals(units.Select(u => u.Id)), $"{who}: a click on the flag selects the whole squad (66E0, 6ACD)");
        var vacant = scene.VisibleWorld().Position + new Vector2(2, 2); if (battle.At(vacant) == null && !scene.SquadFlags.Any(f => SkirmishMain.FlagRect(f).HasPoint(vacant)))
        { Mouse(MouseButton.Left, true, Screen(vacant)); Mouse(MouseButton.Left, false, Screen(vacant)); Check(scene.SelectedSquad == squad, "A click on an empty place keeps the squad selected"); }

        // The order goes to the squad.
        scene.IssueOrder(bearer.Position + new Vector2(96, 0)); Check(battle.PlayerSquad(squad)[2] == 1, $"{who}: an order moves the squad itself (state {battle.PlayerSquad(squad)[2]})");

        var starts = units.Select(u => (u.Id, u.Cell)).ToHashSet(); for (int i = 0; i < 500; i++) battle.Advance(SquadStep);
        Check(battle.SquadMembers(squad).Count >= 2 && units.Any(u => u.Alive && !starts.Contains((u.Id, u.Cell))), $"{who}: the squad walks for half a minute, every kind of its units by its own script ({string.Join(' ', units.Select(u => u.Source.TemplateName).Distinct())})");
        if (scene.SquadFlags.Count == 0) scene.SelectBox(Vector2.Zero, map - Vector2.One);
        squad = scene.SelectedSquad; units = OwnUnits(battle);

        // The save and the load.
        string saved = WorldFingerprint(battle); scene.SaveGame(); battle.Advance(1); scene.LoadGame(); await Frame(); battle = scene.Battle;
        Check(WorldFingerprint(battle) == saved && scene.SquadFlags.Count == 1 && scene.SquadFlags[0][2] == squad && scene.ClickFlag(SkirmishMain.FlagRect(scene.SquadFlags[0]).GetCenter()) && scene.Selection.SetEquals(battle.SquadMembers(squad).Select(a => a.Id)),
            $"{who}: the squad and its flag are there after a load (flags {scene.SquadFlags.Count})");

        // The bearer falls: the nearest one takes the flag; with one unit left the flag goes.
        flag = scene.SquadFlags[0]; bearer = battle.Find(BitConverter.ToUInt32(flag, 0x18))!; var others = battle.SquadMembers(squad).Where(a => a != bearer).ToList(); Vector2 place = bearer.Position; scene.SelectSquad(squad);
        bearer.Health = 0; scene.RunClock(2 / SkirmishMain.TimerHz); var last = others[0]; bool heroOfTest = who.StartsWith("Игорь");
        if (others.Count > 1)
        {
            var next = battle.Find(BitConverter.ToUInt32(flag, 0x18))!; float Far(SkirmishActor a) => Math.Max(Math.Abs(a.Position.X - place.X), Math.Abs(a.Position.Y - place.Y));
            Check(scene.SquadFlags.Contains(flag) && others.Contains(next) && Far(next) <= others.Min(Far) + 0x40 && !scene.Selection.Contains(bearer.Id) && scene.SelectedSquad == squad, $"BA60: the flag goes to the nearest one ({next.Source.TemplateName}), the fallen one leaves the selection");
            if (heroOfTest)
            {   // Everyone but the new bearer falls: 65DF looks for others only when the bearer is dead or out of the squad (65E8..65F8), so the flag stays over the last one, who is selected as a single unit; it goes with him.
                foreach (var unit in others.Where(o => o != next)) unit.Health = 0; scene.RunClock(2 / SkirmishMain.TimerHz);
                Check(scene.SquadFlags.Contains(flag) && scene.SelectedSquad == 0 && scene.Selection.SetEquals([next.Id]), $"65DF: the flag stays over the bearer who has outlived the squad (flags {scene.SquadFlags.Count}, selected {scene.Selection.Count})");
                next.Health = 0; scene.RunClock(2 / SkirmishMain.TimerHz); Check(scene.SquadFlags.Count == 0, "and goes when he falls"); return;
            }
            // The new bearer falls too: BA60 finds one unit left, and the flag goes.
            last = others.First(o => o != next); foreach (var unit in others.Where(o => o != last)) unit.Health = 0; scene.RunClock(2 / SkirmishMain.TimerHz);
        }
        Check(scene.SquadFlags.Count == 0 && scene.SelectedSquad == 0 && scene.Selection.SetEquals([last.Id]), $"{who}: the last one is selected alone and has no flag (flags {scene.SquadFlags.Count}, selected {scene.Selection.Count})");
        last.Health = 10;
    }
    /// <summary>For the eye (a graphical renderer): the leader of each hero alone and the squad with its flag, build/squad-N-leader.png and build/squad-N.png.</summary>
    private async Task PlayerSquadShots()
    {
        GetTree().Root.Size = new Vector2I(1280, 960); DirAccess.MakeDirRecursiveAbsolute(ProjectSettings.GlobalizePath("res://build"));
        var before = (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.NewGame, GameSession.StartMap, MapAssets.Current); string root = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "northwind-squad-shot-" + Guid.NewGuid().ToString("N")); System.IO.Directory.CreateDirectory(root);
        for (int hero = 0; hero < 3; hero++)
        {
            GameSession.Slot = 9990; GameSession.HeroName = new[] { "Олег", "Игорь", "Эйрик" }[hero]; GameSession.HeroRecord = hero; GameSession.NewGame = true; GameSession.StartMap = 1; MapAssets.Current = 1;
            var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); scene.CampaignSavePath = System.IO.Path.Combine(root, $"{hero}.sav"); AddChild(scene);
            for (int i = 0; i < 20; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            var map = new Vector2(scene.Battle.Map.Width, scene.Battle.Map.Height) * 32;
            async Task Shot(string file) { for (int i = 0; i < 40; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw); GetViewport().GetTexture().GetImage().SavePng($"res://build/{file}.png"); }
            scene.FocusHero(); scene.Selection.Clear(); scene.Selection.Add(scene.Battle.Hero.Id); await Shot($"squad-{hero}-leader");
            scene.SelectBox(Vector2.Zero, map - Vector2.One); scene.FocusWorld(scene.SquadFlags.Count > 0 ? SkirmishMain.FlagRect(scene.SquadFlags[0]).GetCenter() : Vector2.Zero); await Shot($"squad-{hero}");
            if (hero == 0)
            {
                // E5AB / E571 with the real mouse: +10 goes from 8 to 2 under the pointer and to 0Ch when the button is held, and back.
                var flag = scene.SquadFlags[0]; byte rest = flag[0x10]; Vector2 Center() => scene.GetViewport().GetCanvasTransform() * SkirmishMain.FlagRect(flag).GetCenter();
                scene.EdgeScrolling = false;
                async Task Follow(string file) { for (int i = 0; i < 40; i++) { GetViewport().WarpMouse(Center()); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); } await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw); GetViewport().GetTexture().GetImage().SavePng($"res://build/{file}.png"); }   // the bearer walks
                await Follow("squad-hover"); byte hover = flag[0x10];
                Input.ParseInputEvent(new InputEventMouseButton { ButtonIndex = MouseButton.Left, Pressed = true, Position = Center() }); await Follow("squad-press"); byte press = flag[0x10];
                Input.ParseInputEvent(new InputEventMouseButton { ButtonIndex = MouseButton.Left, Pressed = false, Position = Center() }); GetViewport().WarpMouse(scene.MapScreenRect.Position + Vector2.One * 5); await Shot("squad-rest");
                Check((rest, hover, press, flag[0x10]) == (8, 2, 12, 8), $"E5AB: the flag fades under the pointer and when pressed ({rest}, {hover}, {press}, {flag[0x10]})");
            }
            RemoveChild(scene); scene.QueueFree(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        }
        (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.NewGame, GameSession.StartMap, MapAssets.Current) = before; System.IO.Directory.Delete(root, true);
        Check(true, "Shots of the squads");
    }
    /// <summary>The orders of a squad by the mouse: the right button and the buttons 4, 8 and 6 of the panel; a mixed squad gives the work to its workers only.</summary>
    private void SquadWorkMouse()
    {
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); scene.ProcessMode = ProcessModeEnum.Disabled; AddChild(scene);
        try
        {
            var b = scene.Battle; var spots = new List<Vector2I>(); for (int r = 2; r < 9; r++) for (int d = -r; d <= r; d++) { var c = b.PlayerCastle.Cell + new Vector2I(d, 5 + r); if (b.Inside(c) && spots.Count < 3 && spots.All(q => q != c) && b.CanStand(b.Hero, c) && b.At(c * 32 + Vector2I.One * 16) == null) spots.Add(c); }
            var workers = spots.Select(c => b.SpawnForTest(OriginalOreRules.EmptyWorker, c, 0)).ToArray(); b.Advance(SquadStep); var tree = EconomyTree(b, workers[0]); Array.Fill(b.FogMap, (byte)0);
            Vector2 At(Vector2I c) => c * 32 + Vector2.One * 16; byte State() => b.PlayerSquad(scene.SelectedSquad)[2]; string Ops(int from) => string.Join(' ', b.Journal.Skip(from).Select(e => e.Op).Distinct());
            byte id = b.FormSquad(workers.Select(w => w.Id)).Squad; scene.SelectSquad(id); b.Recording = true; int mark = b.Journal.Count;
            scene.IssueOrder(At(tree)); Check(State() == 9 && Ops(mark) == "SquadTimber", $"The right button over a tree: the state 9 of the squad ({State()}, {Ops(mark)})");
            var site = (from y in Enumerable.Range(b.PlayerCastle.Cell.Y - 20, 41) from x in Enumerable.Range(b.PlayerCastle.Cell.X - 20, 41) let c = new Vector2I(x, y) where b.ProbeMine(c).Status == ConstructionPlacementStatus.Clear orderby b.MineDepositAt(c).Count descending select c).First();
            b.GrantPeople(5); var mine = b.BuildMine(site)!; Check(scene.Pick(mine.Position) == mine, "The mine is under the pointer"); mark = b.Journal.Count;
            scene.IssueOrder(mine.Position); Check(State() == 10 && Ops(mark) == "Stop SquadMine", $"The right button over a mine: «Стоять», then the state 10 ({State()}, {Ops(mark)})");
            void Button(byte mode, byte group, Vector2 at) { scene.OrderSlot(workers[0], new InterfaceSlot { Mode = mode, RawGroup = group, Label = "" }); Check(scene.PendingOrder == mode, $"The button {mode} is armed"); scene._UnhandledInput(new InputEventMouseButton { ButtonIndex = MouseButton.Left, Pressed = true, Position = scene.GetViewport().GetCanvasTransform() * at }); }
            scene.FocusWorld(At(tree)); scene.Camera.ForceUpdateScroll(); mark = b.Journal.Count; Button(4, 4, At(tree)); Check(State() == 9 && Ops(mark) == "SquadTimber" && scene.PendingOrder == 0, $"50F4 ({State()}, {Ops(mark)})");
            scene.FocusWorld(mine.Position); scene.Camera.ForceUpdateScroll(); mark = b.Journal.Count; Button(8, 7, mine.Position); Check(State() == 10 && Ops(mark) == "SquadMine", $"53D3 ({State()}, {Ops(mark)})");
            Vector2I? place = null; for (int r = 8; r < 14 && place == null; r++) for (int d = -r; d <= r && place == null; d++) { var c = b.PlayerCastle.Cell + new Vector2I(d, r); if (b.Inside(c) && b.CanStand(b.Hero, c) && b.Actors.All(a => (a.Position - At(c)).Length() > 120)) place = c; }
            var engine = b.SpawnForTest(16, place!.Value, 1); b.Diplomacy.Hostile[b.Rules.PlayerSlot] |= 1u << engine.Record[3];
            scene.FocusWorld(engine.Position); scene.Camera.ForceUpdateScroll(); mark = b.Journal.Count; Button(6, 6, engine.Position); Check(State() == 5 && Ops(mark) == "SquadCapture", $"52A6 ({State()}, {Ops(mark)}; class {b.PlayerObjectClass(engine):X}, owner {engine.Record[3]}, picked {scene.Pick(engine.Position)?.Source.TemplateName} at {scene.Pick(engine.Position)?.Cell}, engine {engine.Cell} {engine.Alive})");
            byte mixed = b.FormSquad(workers.Select(w => w.Id).Append(b.Hero.Id)).Squad; scene.SelectSquad(mixed); mark = b.Journal.Count; scene.IssueOrder(At(tree));
            Check(State() == 0 && Ops(mark) == "SquadIdle GatherTimber" && workers.All(w => b.HasTimberOrder(w) && Skirmish.TreeOf(w) == tree), $"A squad with the leader: only the workers go to the trees ({State()}, {Ops(mark)})");
        }
        finally { RemoveChild(scene); scene.QueueFree(); }
    }
    private void SquadFlagLimit()
    {
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); scene.ProcessMode = ProcessModeEnum.Disabled; AddChild(scene);
        try
        {
            var size = new Vector2(scene.Battle.Map.Width, scene.Battle.Map.Height) * 32;
            for (int k = 0; k < 16; k++) scene.SelectBox(Vector2.Zero, size - Vector2.One);
            Check(scene.SquadFlags.Count == SkirmishMain.FlagLimit && scene.SelectedSquad == 0xf0 && scene.Battle.PlayerSquads().Count == 16, $"4BF4: the sixteenth squad is made without a flag ({scene.SquadFlags.Count}, squad {scene.SelectedSquad})");
            for (int k = 0; k < 4; k++) scene.RunClock(1 / SkirmishMain.TimerHz);
            Check(scene.SquadFlags.Count == 0, $"65DF: the flags of the squads whose units have gone over to another one are taken away ({scene.SquadFlags.Count})");
            scene.SelectBox(Vector2.Zero, size - Vector2.One); Check(scene.SquadFlags.Count == 1 && scene.SelectedSquad != 0, "The next squad has a flag again");
            // A member dies between two passes of the widgets: the frame drops him from the selection, and the rest is still the squad, not a heap of units.
            byte squad = scene.SelectedSquad; int count = scene.Selection.Count; scene.Battle.Find(scene.Selection.Last(id => id != scene.Battle.Hero.Id))!.Health = 0; scene._Process(0.0001);
            Check(count > 2 && scene.SelectedSquad == squad && scene.Selection.Count == count - 1, $"The squad stays selected when one of its units is gone (squad {scene.SelectedSquad} of {squad}, selected {scene.Selection.Count} of {count})");
        }
        finally { RemoveChild(scene); scene.QueueFree(); }
    }
}
