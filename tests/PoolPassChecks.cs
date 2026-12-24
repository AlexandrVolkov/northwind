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
