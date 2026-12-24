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
                // 2EEC: +0 of a participant is the byte +1 of his SCN record.
                Check(scenario.Slots.All(s => battle.ParticipantRecord(s.SlotIndex)[0] == Convert.FromHexString(s.RawRecordHex)[1]) && battle.ParticipantRecord(scenario.Slots[^1].SlotIndex)[0] == 4, $"Map {map}: the participants have the armies of the scenario");
            }
        }
        finally { MapAssets.Current = previous; }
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
        var flash = new byte[0x22]; flash[0x16] = 2; flash[0x17] = 4; battle.MageFlashes.Add(flash); int lasts = 0; while (battle.MageFlashes.Count > 0 && lasts < 20) { battle.Advance(1 / 18.2); lasts++; }
        Check(lasts == 4, $"The flash of a mage's strike lasts 4 updates ({lasts})");
    }

    /// <summary>ARMY__05.WRK 27..31: a bird calls A444 before its vitals with no sound. A444 draws a byte when the low byte of ESI − [1C49] + [19EA] is 0 (the mask FFh); 90E9 always draws one, and nothing else of a flying bird does.</summary>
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
                bool voice = (byte)(bird.PoolRecord - bird.Source.TemplateIndex * 0xab + battle.GlobalTick) == 0; int drawn = (byte)(next.Index - one.Index);
                birds++; if (voice) voices++; if (drawn != (voice ? 2 : 1)) wrong++;
            }
        }
        Check(birds > 500 && voices > 2 && wrong == 0, $"Map {map}, A444 of the birds: {birds} turns, {voices} with the byte of the voice, {wrong} wrong");
    }
}
