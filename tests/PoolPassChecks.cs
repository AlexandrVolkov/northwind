using System;
using System.Buffers.Binary;
using System.Collections.Generic;
using System.Linq;
using Godot;
using Northwind;

/// <summary>The object pass 42BB over the whole pool of a map: every object with a script has one turn at its place, whether the port shows it as an actor or not (traps, generators, camps), and spends the random bytes of the original.
/// The same passes were run by the machine code from the state of the port (tools/compare_soak_with_original.py, docs/campaign-soak.md); here stand the rules it showed.</summary>
public partial class TestRunner
{
    private void PoolPassChecks()
    {
        var templates = GameData.Read<TemplatesData>("res://assets/imported/templates.json"); int previous = MapAssets.Current;
        try
        {
            foreach (int map in new[] { 1, 2, 5, 10 })
            {
                MapAssets.Current = map; var scenario = GameData.Read<ScenarioData>(MapAssets.Path("scenario.json"));
                using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Path("map.json")), scenario, templates, SkirmishMain.CampaignRules(scenario, 0)); battle.ImprovedAi = false;
                EveryObjectOfTheScenario(battle, scenario, templates, map);
                if (map == 10) continue;   // no beasts of the common kind there: only the list of its objects (the dragon, the exit, the firs)
                for (int t = 0; t < 300; t++) battle.Advance(1 / 18.2);   // the first generators have worked: there are birds in the chains
                battle.SyncObjectPool();
                PassInOrder(battle, map); VoiceOfTheBirds(battle, map);
                if (map is 1 or 5) MagesInThePass(battle, map);
                if (map == 1) LootInThePass(scenario, templates);
                // 2EEC: +0 of a participant is the byte +1 of his SCN record.
                Check(scenario.Slots.All(s => battle.ParticipantRecord(s.SlotIndex)[0] == Convert.FromHexString(s.RawRecordHex)[1]) && battle.ParticipantRecord(scenario.Slots[^1].SlotIndex)[0] == 4, $"Map {map}: the participants have the armies of the scenario");
            }
        }
        finally { MapAssets.Current = previous; }
    }

    /// <summary>82C3 → 830A → 902F: loot is taken by the idle unit beside it, in his own turn; a whole jug is struck the same way without an order (12406: AL = 1 → +1C, 8C7C). The gate is DA7F: the strength +19F1 above 7CFh.</summary>
    private void LootInThePass(ScenarioData scenario, TemplatesData templates)
    {
        using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Path("map.json")), scenario, templates, SkirmishMain.CampaignRules(scenario, 0));
        byte player = (byte)battle.Rules.PlayerSlot; var hero = battle.Hero; void Run(int updates) { for (int t = 0; t < updates; t++) battle.Advance(1 / 18.2); }
        void Strength(uint value) => BinaryPrimitives.WriteUInt32LittleEndian(battle.AiBlockForTest(player).AsSpan(0x19f1), value);
        // The jug with the phantom (2C6D: AL = 1, ZF = 0) stands beside a militiaman of the scenario: the machine code strikes it too, as soon as the census has given the strength (docs/campaign-items.md).
        var bewitched = battle.SceneryObjects.Single(Skirmish.IsPhantomJug); var guard = battle.Actors.First(a => a.Team == 0 && !a.Structure && (a.Cell - bewitched.Cell).LengthSquared() <= 2); bool struck = false;
        Check(battle.AiStrength(player) == 0, "Before the first census the player has no strength"); Run(8); Check(bewitched.Record[0x19] == 1 && guard.Record[0x1c] == 0, "and nobody strikes the jug beside him");
        for (int t = 0; t < 40; t++) { Run(1); struck |= BinaryPrimitives.ReadUInt32LittleEndian(guard.Record.AsSpan(0x1c)) == bewitched.Id && (guard.Record[0x2d] & 0xf0) == 0x30; }
        Check(struck && !battle.SceneryObjects.Contains(bewitched) && battle.Inventory.All(i => i == 0), "Then the militiaman beside the jug with the phantom breaks it without an order (902F, 8C7C) and gets nothing");
        Check(battle.AiStrength(player) > 0x7cf, $"The census gives the player his strength ({battle.AiStrength(player)})");
        var cell = new[] { new Vector2I(1, 0), new Vector2I(-1, 0), new Vector2I(0, 1), new Vector2I(0, -1) }.Select(d => hero.Cell + d).First(c => battle.CanStand(hero, c));
        var home = (X: (uint)hero.Position.X, Y: (uint)hero.Position.Y); Array.Clear(battle.Inventory); battle.Inventory[0] = 0x0a; battle.DropItems(player, (byte)cell.X, (byte)cell.Y); var item = battle.GroundItems.Last();
        for (int t = 0; t < 200; t++) { Strength(0x7cf); Run(1); }
        Check(item.Record[0x31] != 0 && battle.Inventory.All(i => i == 0), "DA95: with the strength 7CFh nobody takes the item beside him");
        battle.Stop([hero.Id]); for (int t = 0; t < 20; t++) { Strength(0x7cf); Run(1); } Teleport(battle, hero, home.X, home.Y);   // he may have gone after a beast; a stopped unit first walks his step to its end
        byte[]? last = null, taker = null; byte code = item.Record[0x31]; battle.VisitedRecord = record => { if (taker == null && battle.Inventory.Contains(code)) taker = last; last = record; };
        int wait = 0; for (; wait < 200 && taker == null; wait++)
        {
            if (wait % 40 == 39 && (hero.Cell - cell).LengthSquared() > 2) { battle.Stop([hero.Id]); for (int t = 0; t < 20; t++) { Strength(0x7cf); Run(1); } Teleport(battle, hero, home.X, home.Y); }   // he went after a phantom again
            Strength(0x7d0); Run(1);
        }
        battle.VisitedRecord = null;
        Check(taker != null && battle.Actors.Any(a => ReferenceEquals(a.Record, taker) && a.Team == 0 && (a.Cell - cell).LengthSquared() <= 2), $"With 7D0h the unit beside the item takes it in his own turn (after {wait} updates)");
        // the whole jug: no order, no war
        var jug = battle.SceneryObjects.First(a => Skirmish.IsContainer(a) && !Skirmish.IsPhantomJug(a) && a.Record[0x14] == 0 && a.Record[0x19] >= 100 && battle.CanStand(hero, a.Cell + new Vector2I(0, 1)));
        int owner = jug.Record[3]; byte inside = jug.Record[0x31]; uint gold = battle.Gold; var held = battle.Inventory.ToArray(); battle.Stop([hero.Id]);
        Teleport(battle, hero, (uint)jug.Position.X, (uint)jug.Position.Y + 32); int broken = 0, taken = 0;
        for (; broken < 1200 && jug.Record[0x14] == 0; broken++) Run(1);
        for (; taken < 1200 && inside != 0 && jug.Record[0x31] != 0; taken++) Run(1);
        Check(jug.Record[0x14] != 0 && !battle.Diplomacy.AtWar(player, owner), $"An idle unit breaks the whole jug beside him without an order and without a war ({broken} updates)");
        Check(inside == 0 || jug.Record[0x31] == 0 && (battle.Gold > gold || !battle.Inventory.SequenceEqual(held)), $"and takes what was in it ({inside:X}, {taken} updates)");
        // the manuscript of the scenario: refused while the hermits are strong and have not allowed it (+28), else taken and gone after its six updates (2710)
        var page = battle.SceneryObjects.Single(Skirmish.IsManuscript); byte leaf = page.Record[0x31]; Check(page.Record[0x14] == 0 && leaf == 0x18, $"2759: the manuscript has left the state 81h of the scenario ({page.Record[0x14]:X})");
        var side = new[] { new Vector2I(1, 0), new Vector2I(-1, 0), new Vector2I(0, 1), new Vector2I(0, -1) }.Select(d => page.Cell + d).First(c => battle.CanStand(hero, c));
        void Beside() { battle.Stop([hero.Id]); Teleport(battle, hero, (uint)(side.X * 32 + 16), (uint)(side.Y * 32 + 16)); }
        Beside(); for (int t = 0; t < 60; t++) { hero.Record[0x19] = 100; Run(1); } Check(page.Record[0x31] == leaf && !battle.Inventory.Contains(leaf), "2753: without the leave of the hermits the manuscript stays");
        page.Record[0x28] |= (byte)(1 << player); int read = 0; for (; read < 400 && !battle.Inventory.Contains(leaf); read++) { if (read % 40 == 0) Beside(); hero.Record[0x19] = 100; Run(1); } Run(8);   // the rocks of the trap over the page throw him about
        Check(battle.Inventory.Contains(leaf) && !battle.SceneryObjects.Contains(page) && !battle.Occupancy.Cells.Contains(page.Id), $"2747: with it the page is taken and leaves the map ({read} updates)");
    }

    /// <summary>The first pass against the scenario itself: every object of the SCN has its turn (by its place in the pool), so a kind that nobody put into the pass is noticed.</summary>
    private void EveryObjectOfTheScenario(Skirmish battle, ScenarioData scenario, TemplatesData templates, int map)
    {
        var places = new HashSet<int>();
        battle.VisitedRecord = record =>
        {
            int place = battle.LooseObjects.Where(l => ReferenceEquals(l.Record, record)).Select(l => l.Place).FirstOrDefault(-1);
            places.Add(place >= 0 ? place : battle.Actors.First(a => ReferenceEquals(a.Record, record)).PoolRecord);
        };
        battle.SyncObjectPool(); battle.Advance(1 / 18.2); battle.VisitedRecord = null;
        var all = scenario.Slots.SelectMany(s => s.Objects).Where(o => battle.ObjectPool.OffsetOf(o) >= 0).ToArray();
        var missed = all.Where(o => !places.Contains(battle.ObjectPool.OffsetOf(o))).GroupBy(o => $"{o.TemplateFile}:{o.TemplateIndex}").Select(g => $"{g.Key} x{g.Count()}").ToArray();
        Check(all.Length > 30 && missed.Length == 0, $"Map {map}: all {all.Length} objects of the scenario have their turns in the first pass ({string.Join(", ", missed)})");
    }

    private void PassInOrder(Skirmish battle, int map)
    {
        var turns = new List<(byte Owner, int Place)>(); var loose = new HashSet<byte[]>(ReferenceEqualityComparer.Instance); int doubled = 0, unplaced = 0;
        var seen = new HashSet<byte[]>(ReferenceEqualityComparer.Instance);
        battle.VisitedRecord = record =>
        {
            if (!seen.Add(record)) doubled++;
            int place = battle.LooseObjects.Where(l => ReferenceEquals(l.Record, record)).Select(l => l.Place).FirstOrDefault(-1);
            if (place >= 0) loose.Add(record); else place = battle.Actors.First(a => ReferenceEquals(a.Record, record)).PoolRecord;
            if (place < 0) unplaced++;
            turns.Add((record[3], place));
        };
        var before = battle.LooseObjects.Select(l => l.Record).ToArray(); battle.Advance(1 / 18.2); battle.VisitedRecord = null;
        bool rising = turns.Zip(turns.Skip(1)).All(p => p.First.CompareTo(p.Second) < 0);
        int between = turns.Zip(turns.Skip(1)).Count(p => p.First.Owner == p.Second.Owner);
        Check(turns.Count > 80 && rising && doubled == 0 && unplaced == 0 && between > 50, $"Map {map}, 42BB: {turns.Count} objects have their turns in the order of the participants and the pool ({doubled} twice, {unplaced} without a place)");
        Check(before.Length > 1 && before.All(loose.Contains), $"Map {map}: the {before.Length} objects without a picture (traps, generators, camps) have their turns in the same pass");
        // Everything of the scenario that the port shows is in the pass too: the jugs, the chests and the captives.
        var things = battle.SceneryObjects.Where(a => !a.Removed && (Skirmish.IsContainer(a) || Skirmish.IsGroundItem(a))).ToArray();
        Check(things.All(a => seen.Contains(a.Record)), $"Map {map}: the {things.Length} jugs, chests and things on the ground have their turns");
        // 2C88, 758: the first turn of a jug takes the bit 80h of a new object away. The script works only when it is run.
        Check(things.Where(Skirmish.IsContainer).All(a => (a.Record[0x14] & 0x80) == 0), $"Map {map}: the scripts of the jugs and chests have run");
    }

    /// <summary>The script of a mage is the entry of his turn (ARMY__03.WRK): its start, FS:DD, FS:E1 with its own table, the continuation; nothing of it is left after the pass. The machine code did the same with hit, leaping, killed
    /// and summoned ones on the maps 1..9 (docs/campaign-soak.md).</summary>
    private void MagesInThePass(Skirmish battle, int map)
    {
        int Held(SkirmishActor a) => battle.Occupancy.Cells.ToArray().Count(v => v == a.Id);
        var mage = battle.SceneryObjects.First(Skirmish.IsHermit); mage.Record[0x2e] = 0x10; int wrong = 0;
        for (int t = 0; t < 40; t++)
        {
            byte count = mage.Record[0x2e]; battle.VisitForTest(mage, (byte)(t * 5));
            if (battle.RandomIndex != (byte)(t * 5 + 1) || battle.SecondaryIndex != 0 || mage.Record[0x2e] != (byte)(count + 1)) wrong++;
        }
        Check(!battle.MageFights(mage) && wrong == 0, $"Map {map}: the hermit at peace draws the byte of 90E9 and counts his update once at every turn ({wrong} of 40 turns differ)");
        if (map == 5)
        {   // Kevin, 1ED3: the state 3 is FS:183 = 881B
            var kevin = battle.SceneryObjects.First(a => Skirmish.IsHermit(a) && a.Source.TemplateIndex == 18); var from = kevin.Cell; kevin.Record[0x17] |= 1; bool hidden = false, began = false; int turns = 0;
            for (; turns < 200 && (!began || battle.IsVanishing(kevin)); turns++) { battle.Advance(1 / 18.2); began |= battle.IsVanishing(kevin); hidden |= kevin.Record[0x32] != 0 || Skirmish.IsHidden(kevin); }
            Check(began && turns is > 20 and < 200 && !hidden && kevin.Cell != from && Math.Abs(kevin.Cell.X - from.X) <= 8 && Math.Abs(kevin.Cell.Y - from.Y) <= 8 && Held(kevin) == 1 && battle.Occupancy.Cells[battle.Occupancy.Width * battle.Occupancy.Height * (kevin.Record[0x0d] & 3) + kevin.Cell.Y * battle.Occupancy.Width + kevin.Cell.X] == kevin.Id,
                $"Kevin, hit, leaves {from}, is never hidden and stands up at {kevin.Cell} ({turns} updates, {Held(kevin)} cells)");
            return;
        }
        // 28B writes +19 = 0 in the phantom's own turn, 90EF finds it in the next one.
        var phantom = battle.SummonPhantom(battle.PlayerCastle)!; for (int t = 0; t < 200 && battle.IsVanishing(phantom); t++) battle.Advance(1 / 18.2);
        phantom.Record[0x31] = 0; battle.VisitForTest(phantom, 0); bool waits = !phantom.Alive && !phantom.Removed && !phantom.Dying && battle.Phantoms.Contains(phantom) && Held(phantom) >= 1;
        battle.VisitForTest(phantom, 0);   // A4DF starts +2E at 0, 8227 of the same turn counts it
        Check(waits && phantom.Dying && !battle.Phantoms.Contains(phantom) && Held(phantom) == 0 && phantom.Record[0x2e] == 1, $"The phantom whose life has run out dies on his next turn (waits {waits}, dying {phantom.Dying}, {Held(phantom)} cells, listed {battle.Phantoms.Contains(phantom)}, updates {phantom.Record[0x2e]})");
        // D3D..D5A: the continuation runs for the dead as well: the items fall in the turn of the death (FS:197 = 12588).
        battle.SettlementItems(mage.Record[3])[0] = 9; int Lying() => battle.SceneryObjects.Count(a => Skirmish.IsGroundItem(a) && !a.Removed && a.Cell.DistanceTo(mage.Cell) < 3);
        int before = Lying(); mage.Record[0x19] = 0; int untouched = Lying(); battle.VisitForTest(mage, 0);
        Check(untouched == before && Lying() == before + 1 && mage.Dying && Held(mage) == 0 && battle.SettlementItems(mage.Record[3])[0] == 0, $"The dead Rufin drops his item in the turn of his death ({before} → {Lying()}, dying {mage.Dying}, {Held(mage)} cells)");
        // 96CD runs twice per update of the objects: 4 pictures of 2 steps are 4 updates.
        var flash = new byte[0x22]; flash[1] = 3; flash[0x16] = 2; flash[0x17] = 4; battle.Stones.Add(flash); int lasts = 0; while (battle.MageFlashes.Any() && lasts < 20) { battle.Advance(1 / 18.2); lasts++; }
        Check(lasts == 4, $"The flash of a mage's strike lasts 4 updates ({lasts})");
    }

    /// <summary>ARMY__05.WRK 27..31: a bird calls A444 before its vitals with no sound. A444 draws a byte when the low byte of ESI − [1C49] + [19EA] (with the distance of the two blocks, docs/voice-phase.md) is 0 (the mask FFh); 90E9 always draws one, and nothing else of a flying bird does.</summary>
    private void VoiceOfTheBirds(Skirmish battle, int map)
    {
        var turns = new List<(byte[] Record, byte Index)>(); int birds = 0, voices = 0, wrong = 0;
        for (int t = 0; t < 256; t++)
        {
            turns.Clear(); battle.VisitedRecord = record => turns.Add((record, battle.RandomIndex)); battle.Advance(1 / 18.2); battle.VisitedRecord = null;
            var flying = battle.Actors.Where(a => Skirmish.IsBird(a) && a.Alive && a.Record[0] == battle.Actors.First(Skirmish.IsAnimal).Record[0]).ToDictionary(a => a.Record, a => a, ReferenceEqualityComparer.Instance);
            foreach (var (one, next) in turns.Zip(turns.Skip(1)))
            {
                if (!flying.TryGetValue(one.Record, out var bird) || bird.PoolRecord < 0) continue;
                bool voice = (byte)(bird.PoolRecord - bird.Source.TemplateIndex * 0xab + battle.GlobalTick + battle.VoicePhase[bird.Record[0]]) == 0; int drawn = (byte)(next.Index - one.Index);
                birds++; if (voice) voices++; if (drawn != (voice ? 2 : 1)) wrong++;
            }
        }
        Check(birds > 500 && voices > 2 && wrong == 0, $"Map {map}, A444 of the birds: {birds} turns, {voices} with the byte of the voice, {wrong} wrong");
    }
}
