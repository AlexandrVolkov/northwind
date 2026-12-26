using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>Rufin's quest in the skirmish: he asks for the lilac stone, the player brings it and gives it away (docs/diplomacy.md).</summary>
    private void DialogChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.Fauna = true; rules.Pits = true;
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        battle.GrantPeople(10); for (int i = 0; i < 3; i++) battle.QueueWorker();
        var lair = battle.SceneryObjects.First(Skirmish.IsMage).Position;
        for (int t = 0; t < (int)(150 * 18.2); t++) battle.Advance(1 / 18.2);   // three workers to stand in the lightning
        var rufin = battle.SceneryObjects.First(Skirmish.IsMage); int player = rules.PlayerSlot, mage = rufin.Record[3];
        Check(Skirmish.IsHermit(rufin) && mage == 6, "Rufin is a mage of slot 6");
        battle.Diplomacy.Relations[mage, player] = 1; battle.Diplomacy.Relations[player, mage] = 1;   // they have met
        for (int t = 0; t < 200 && battle.CurrentDialog() == null; t++) battle.Advance(1 / 18.2);
        var first = battle.CurrentDialog();
        Check(first != null && first.Type == 33 && first.Text.Contains("сиреневый кристалл"), $"Rufin says where the lilac crystal lies ({first?.Type}: {first?.Text.Replace('\n', ' ')})");
        battle.PickUp(battle.Hero, 6);
        for (int t = 0; t < 200 && battle.CurrentDialog() is not { Type: 34 }; t++) battle.Advance(1 / 18.2);
        var ask = battle.CurrentDialog();
        Check(ask != null && ask.Type == 34 && ask.Answers.Count == 2 && ask.Answers[0].Type == 35, $"Rufin asks for the stone and offers two answers ({ask?.Type}, {ask?.Answers.Count})");
        battle.AnswerDialog(ask!, 35);
        Check(Array.IndexOf(battle.Inventory, (byte)6) < 0 && Array.IndexOf(battle.ItemWorldInventory(mage), (byte)6) >= 0, "The player gives the stone: it passes to Rufin");
        Check(battle.Diplomacy.Relations[mage, player] == 1 && !battle.Diplomacy.AtWar(mage, player), "and the two settle in peace");
    
        // the war: the player attacks Rufin, he and the forest answer
        Teleport(battle, rufin, (uint)lair.X, (uint)lair.Y);   // his garrison may have sent him to the edge of the map, where the leader beside him would walk off it (docs/turn-order.md)
        battle.Attack([battle.Hero.Id], rufin.Id); battle.Attack([battle.Hero.Id], rufin.Id);
        for (int t = 0; t < 40; t++) battle.Advance(1 / 18.2);
        Check(battle.Diplomacy.AtWar(mage, player) && battle.MageFights(rufin), "The attack on Rufin is a war with him");
        var near = rufin.Cell + new Vector2I(2, 0);
        System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(battle.Hero.Record.AsSpan(4), (uint)(near.X * 32 + 16)); System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(battle.Hero.Record.AsSpan(8), (uint)(near.Y * 32 + 16));
        battle.Hero.Health = 120;   // the leader of the original has little health: one discharge hurts a lot, the test needs him alive
        int before = battle.Hero.Health; bool targeted = false;
        for (int t = 0; t < 300 && battle.Hero.Alive && battle.Hero.Health >= before; t++) { battle.Advance(1 / 18.2); targeted |= rufin.Target == battle.Hero.Id; }
        Check(battle.Hero.Health < before || battle.MageFlashes.Any(), $"Rufin strikes back with his discharge (hero health {before} → {battle.Hero.Health})");
        // the blast hits every unit in its square: three workers standing together all lose health (BD0F, attack 14h minus the armour)
        var group = new List<SkirmishActor>(battle.Actors.Where(x => x.Team == 0 && x.Worker && x.Alive).Take(3));
        var home = rufin.Position - new Vector2(640, 0); System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(battle.Hero.Record.AsSpan(4), (uint)home.X); System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(battle.Hero.Record.AsSpan(8), (uint)home.Y);   // the leader is out of his sight, at home
        // the units of another owner stand in the open: the search of the original does not take a unit on forest ground (class 1) farther than 30h away (D895)
        Vector2 spot = rufin.Position + new Vector2(200, 0);
        for (int r = 4; r <= 9; r++)
            for (int dy = -r; dy <= r; dy++)
                for (int dx = -r; dx <= r; dx++)
                {
                    var c = rufin.Cell + new Vector2I(dx, dy);
                    if (Math.Max(Math.Abs(dx), Math.Abs(dy)) != r || !battle.Inside(c + Vector2I.One)) continue;
                    if (new[] { c, c + Vector2I.Right, c + Vector2I.Down }.All(q => !battle.InForestCell(q) && battle.CanStand(group[0], q)) && spot == rufin.Position + new Vector2(200, 0)) spot = new Vector2(c.X * 32 + 16, c.Y * 32 + 16);
                }
        int k = 0;
        foreach (var unit in group) { Teleport(battle, unit, (uint)(spot.X + (k == 1 ? 32 : 0)), (uint)(spot.Y + (k == 2 ? 32 : 0))); k++; unit.Goal = null; unit.Route.Clear(); }
        // the phantom jug (item 35, handler 12316): used at a free cell it stands a phantom of the player up (A758 army 3 template 3)
        {
            int phantomsBefore = battle.Phantoms.Count(p => p.Record[3] == player);
            Array.Clear(battle.Inventory); battle.Inventory[0] = 35;
            var jugCell = battle.Hero.Cell;
            for (int dx = 2; dx < 9 && battle.Phantoms.Count(p => p.Record[3] == player) == phantomsBefore; dx++) { battle.Inventory[0] = 35; battle.ApplyItem(new(35, (byte)battle.Rules.PlayerSlot, 0, (byte)(jugCell.X + dx), (byte)jugCell.Y, 0)); }
            Check(battle.Phantoms.Count(p => p.Record[3] == player) == phantomsBefore + 1, $"The phantom jug stands a phantom up for the player ({phantomsBefore} → {battle.Phantoms.Count(p => p.Record[3] == player)})");
            Array.Clear(battle.Inventory);
        }
        // D1BA (FS:193): a unit handed over to another participant gets a copy in the chain of the new owner, the old record dies in the old chain
        {
            battle.SyncObjectPool();
            var victim = battle.Actors.First(x => x.Team == 0 && x.Alive && x.PoolRecord >= 0 && x.Record[3] == player && x != battle.Hero);
            int old = victim.PoolRecord;
            bool done = battle.HandOver(victim, (byte)mage);
            var oldRecord = battle.ObjectPool.Record(old, 0x30);
            Check(done && victim.Record[3] == mage && victim.PoolRecord != old && victim.PoolRecord / SkirmishObjectPool.Span == mage && oldRecord[0x19] == 0 && (System.Buffers.Binary.BinaryPrimitives.ReadUInt16LittleEndian(oldRecord[0x17..]) & 0x280) == 0x280
                && battle.ObjectPool.Chain(mage).Contains(victim.PoolRecord),
                $"A unit handed over (D1BA) has its copy in the chain of the new owner and a dead record in the old one ({old:X} → {victim.PoolRecord:X})");
        }
        // With exactly two items in his settlement the discharge of the mage is the blast (OriginalMageSpell.Create: one item — fire at one target, none or three — the blast and a phantom one time in eight).
        { var items = battle.SettlementItems(rufin.Record[3]); System.Array.Clear(items); items[0] = 1; items[1] = 2; }
        // He lives through the loop: the phantom of the player strikes him when he comes near.
        var before3 = group.Select(u => u.Health).ToArray();
        for (int t = 0; t < 1500 && group.Count(u => u.Health < before3[group.IndexOf(u)] || !u.Alive) < 2 && battle.Hero.Alive; t++) { rufin.Record[0x19] = 120; battle.Hero.Health = 127; System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(battle.Hero.Record.AsSpan(4), (uint)home.X); System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(battle.Hero.Record.AsSpan(8), (uint)home.Y); battle.Advance(1 / 18.2); }
        Check(group.Count == 3 && group.Count(u => u.Health < before3[group.IndexOf(u)] || !u.Alive) >= 2, $"One discharge hurts the units standing together ({string.Join(", ", group.Select(u => u.Health))} from {string.Join(", ", before3)})");
        // the hurt mage vanishes (ARMY__03.WRK D3D, FS:105) and returns when he has recovered
        var home2 = rufin.Position - new Vector2(640, 0); System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(battle.Hero.Record.AsSpan(4), (uint)home2.X); System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(battle.Hero.Record.AsSpan(8), (uint)home2.Y);
        rufin.Record[0x19] = 40;
        for (int t = 0; t < 120 && !Skirmish.IsHidden(rufin); t++) { rufin.Record[0x19] = 40; battle.Advance(1 / 18.2); }
        Check(Skirmish.IsHidden(rufin) && rufin.Record[0x32] == 0xff, $"A mage hurt below 3Ch vanishes (+32 = {rufin.Record[0x32]:X}, mask {rufin.Record[0x20]:X})");
        Check(battle.At(rufin.Position) != rufin && !battle.Attack([battle.Hero.Id], rufin.Id), "Nobody sees or attacks the vanished mage");
        rufin.Record[0x19] = 95;
        for (int t = 0; t < 400 && Skirmish.IsHidden(rufin); t++) { rufin.Record[0x19] = 95; battle.Advance(1 / 18.2); }

        Check(!Skirmish.IsHidden(rufin) && rufin.Record[0x32] == 0, $"He returns when his health is above 5Ah (+32 = {rufin.Record[0x32]:X}, mask {rufin.Record[0x20]:X})");
    
        // the phantom: summoned beside Rufin, it appears (the vanishing run backwards), fights for his settlement and fades when its life counter is spent
        rufin.Record[0x19] = 100;
        var phantom = battle.SummonPhantom(rufin);
        Check(phantom != null && Skirmish.IsPhantom(phantom) && phantom.Record[3] == mage, "A phantom stands up beside Rufin");
        for (int t = 0; t < 60; t++) battle.Advance(1 / 18.2);   // the state 3 of the appearance is over; then he stands, or the garrison of the hermit (docs/hermit-turn.md) has sent him on a walk
        Check(phantom!.Record[0x32] == 0 && phantom.Record[0x20] != 0 && (phantom.Record[0x14] & 7) is 0 or 1 or 2, $"The phantom has appeared (+32 = {phantom.Record[0x32]:X}, state {phantom.Record[0x14]:X}, mask {phantom.Record[0x20]:X}, alive {phantom.Alive})");
        Check(battle.MageFights(phantom), "and fights the enemies of its settlement");
        phantom.Record[0x31] = 2;
        for (int t = 0; t < 400 && phantom.Alive; t++) battle.Advance(1 / 18.2);
        Check(!phantom.Alive, "A phantom whose life counter ran out dies");
    }
}
