using System.Linq;
using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>The shadow of the object pool (SkirmishObjectPool): the chains hold the records of the scenario in the order of the files, an object that the skirmish creates gets the first-fit address behind them
    /// and the next one gets the next address; the fields of the record are those that A758 writes.</summary>
    private void ObjectPoolChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        var scenario = GameData.Read<ScenarioData>("res://assets/imported/scenario.json");
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), scenario, GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        battle.AiEnabled = false;
        var pool = battle.ObjectPool;
        int owner = rules.PlayerSlot; uint before = pool.Length(owner);
        Check(before > 0 && scenario.Slots.Any(s => s.SlotIndex == owner && s.Objects.Length > 0), $"The chain of the owner {owner} holds the records of the scenario ({before} bytes)");
        var at = Enumerable.Range(2, 20).Select(d => battle.PlayerCastle.Cell + new Vector2I(d, 6)).FirstOrDefault(c => battle.Inside(c) && battle.CanStand(battle.Hero, c));
        var first = battle.SpawnForTest(19, at, 0, "ARMY__01.DAT"); var second = battle.SpawnForTest(19, at + new Vector2I(1, 0), 0, "ARMY__01.DAT");
        Check(first.PoolRecord >= 0 && second.PoolRecord >= 0, "Both new objects got a record in the pool");
        Check(first.PoolRecord == owner * SkirmishObjectPool.Span + (int)before, $"The first new object is put behind the chain ({first.PoolRecord})");
        Check(second.PoolRecord - first.PoolRecord == first.Record.Length, $"The second object follows it at the size of the template ({second.PoolRecord - first.PoolRecord} of {first.Record.Length})");
        var record = pool.Record(first.PoolRecord, first.Record.Length);
        Check(record[0] == 1 && record[3] == owner && record[0xe] == 19 && record[0x14] == 0x80 && record[0x20] == 0xff, "The record has the fields that A758 writes (army, owner, template, state 80h, +20 = FFh)");
        Check(pool.Length(owner) == before + (uint)(2 * first.Record.Length), "The chain grew by the two records");
        battle.SyncObjectPool();
        var hero = battle.Hero; Check(hero.PoolRecord >= 0, "The hero of the scenario has its record in the pool");
        var stored = pool.Record(hero.PoolRecord, hero.Record.Length); bool same = true;
        for (int i = 0; i < hero.Record.Length; i++) if (i is < 0x10 or > 0x13 && stored[i] != hero.Record[i]) same = false;
        Check(same, "The record of the hero is in the pool byte for byte (the length of the block +10h aside)");
        Check(battle.Actors.Count(a => a.PoolRecord >= 0) > battle.Actors.Count / 2, $"Most actors are in the pool ({battle.Actors.Count(a => a.PoolRecord >= 0)} of {battle.Actors.Count})");
    }
}
