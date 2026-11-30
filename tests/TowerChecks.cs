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
