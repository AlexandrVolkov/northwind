using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>A gate built from the factory list: closed it blocks its cells, open it frees them, automatic it stays open until an enemy is near (D689, docs/gates.md).</summary>
    private void GateChecks()
    {
        var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
        using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
            GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
        battle.GrantPeople(10);
        SkirmishActor? gate = null;
        for (int r = 4; r < 14 && gate == null; r++)
            for (int dy = -r; dy <= r && gate == null; dy++)
                for (int dx = -r; dx <= r && gate == null; dx++)
                {
                    var cell = battle.PlayerCastle.Cell + new Vector2I(dx, dy);
                    if (Math.Max(Math.Abs(dx), Math.Abs(dy)) == r && battle.ProbeIndex(14, cell).Status == ConstructionPlacementStatus.Clear) gate = battle.BuildIndex(14, cell);
                }
        Check(gate != null && gate.Source.TemplateName == "Ворота", "The player builds a gate");
        for (int t = 0; t < (int)(400 * 18.2) && gate!.ConstructionRemaining > 0; t++) battle.Advance(1 / 18.2);
        Check(gate!.ConstructionRemaining <= 0, "The gate is built");
        for (int t = 0; t < 2; t++) battle.Advance(1 / 18.2);
        Check(gate.Record[0x14] == 0 && battle.Fx.Records(gate.Record[0], 7).Count == 0 && gate.Record[0x19] == gate.Template.InitialCondition, "A gate built by the player stays idle after the building (C8C9: 81h → state 0, the flag 80h of 0xDE5 is gone): no dust, no change of the condition");
        gate.Record[0x14] = 0x84; battle.Advance(1 / 18.2);   // a gate of the scenario (or one set to the state of its AH = 0, 0xD8F) shows its first update
        var dust = battle.Fx.Records(gate.Record[0], 7);
        Check(dust.Count == 2 && gate.Record[0x19] == 0x32 && BitConverter.ToUInt32(dust[1], 7) - BitConverter.ToUInt32(dust[0], 7) == 0x42, $"The gate on its first update (WRK 0xDE5) sets its condition to 32h and raises two clouds of dust 42h apart ({dust.Count})");
        // a finished gate starts in the automatic mode (WRK 0xDE5); switch to closed to test the commands
        battle.SetGateMode(gate, 0); for (int t = 0; t < 5; t++) battle.Advance(1 / 18.2);
        Check(!battle.GateIsOpen(gate) && battle.Occupancy.Cells.Contains(gate.Id) && gate.Record[0x22] == 0, "The closed gate is in plane 1, not lifted, and blocks its cells");
        battle.SetGateMode(gate, 1);
        int lifted = 0;
        for (int t = 0; t < 40; t++) { battle.Advance(1 / 18.2); lifted = Math.Max(lifted, (int)battle.GateLift(gate)); }
        Check(lifted > 0, "«Открыть» raises the gate step by step");
        for (int t = 0; t < 32 * 4 + 10; t++) battle.Advance(1 / 18.2);
        Check(battle.GateIsOpen(gate) && gate.Record[0x22] == 0x20 && gate.Record[0x0d] == 2, "The open gate stands at 32 pixels in plane 2");
        battle.SetGateMode(gate, 0);
        for (int t = 0; t < 32 * 4 + 10; t++) battle.Advance(1 / 18.2);
        Check(!battle.GateIsOpen(gate) && gate.Record[0x22] == 0 && gate.Record[0x0d] == 1, "«Закрыть» lowers it back to plane 1");
        battle.SetGateMode(gate, 2);
        for (int t = 0; t < 32 * 5 + 32 * 4; t++) battle.Advance(1 / 18.2);
        Check(battle.GateIsOpen(gate), "The automatic gate (D689) stands open while no enemy is near (D895 finds none)");
        var enemyCell = new Vector2I((int)(gate.Position.X / 32) + 2, (int)(gate.Position.Y / 32) + 2);
        int foe = battle.SlotOfTeam(1), me = battle.Rules.PlayerSlot;   // the war of the player with the opponent (the masks of 21459)
        battle.Diplomacy.Hostile[me] |= 1u << foe; battle.Diplomacy.Hostile[foe] |= 1u << me;
        var enemy = battle.SpawnForTest(11, enemyCell, 1);
        for (int t = 0; t < 32 * 5 && gate.Record[0x23] != 2 && gate.Record[0x0d] == 2; t++) battle.Advance(1 / 18.2);   // the scan sees the enemy while it still stands near (it then walks off)
        for (int t = 0; t < 32 * 4 + 10; t++) battle.Advance(1 / 18.2);   // the lowering goes on to its end (+23 = 2)
        Check(!battle.GateIsOpen(gate) && gate.Record[0x0d] == 1, "and closes (D61D) when an enemy comes near");
    }
}
