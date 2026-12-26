using System.Buffers.Binary;
using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>The help of the flow (docs/flow.md) and the raven of the player: a bird that hovers over a building or over the exit of the barracks is in nobody's way. It is not sent off, and the man who does stand in the way
    /// is moved, not the bird above him. The journals before the version 16 keep the old rule.</summary>
    private void FlowBirdChecks()
    {
        foreach (bool old in new[] { false, true })
        {
            var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json"); rules.OldBirdFlow = old;
            using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"), GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
            battle.AiEnabled = false; string name = old ? "Before the version 16" : "Now"; var castle = battle.PlayerCastle; var entry = battle.WorkerTemplate;
            var exit = battle.RecruitExit(entry); var door = new Vector2I((int)(exit.X >> 5), (int)(exit.Y >> 5));
            var raven = battle.SpawnForTest(8, door, 0, "ARMY__03.DAT"); battle.Occupancy.ClearReference(raven.Id); raven.Record[0x0d] = 2; Check(Skirmish.IsRaven(raven) && Skirmish.IsBird(raven), "The raven is a bird");
            var soldier = battle.Actors.First(a => a.Team == 0 && a.Alive && !a.Structure && !a.Worker && !a.Hero);
            var beside = new[] { new Vector2I(1, 0), new Vector2I(0, 1), new Vector2I(-1, 0), new Vector2I(1, 1), new Vector2I(-1, 1) }.Select(d => door + d).First(c => battle.CanStand(soldier, c));
            Teleport(battle, soldier, (uint)(beside.X * 32 + 16), (uint)(beside.Y * 32 + 16)); soldier.Goal = null; soldier.Target = 0; soldier.Route.Clear();
            battle.ClearExit(castle, entry);
            Check(soldier.Goal != null == !old && raven.Goal != null == old, $"{name}: the exit {door} is cleared of {(old ? "the bird over it, the soldier stays" : "the soldier, not of the bird over it")} (the soldier {soldier.Goal}, the raven {raven.Goal})");
            // The sweep of the rings, once a second: the bird hovers at rest over the ring.
            raven.Goal = null; raven.Route.Clear(); raven.Record[0x14] = raven.Record[0x15] = 0; bool sent = false;
            Check(battle.IsServiceCell(raven.Cell, 0), "The raven hovers over the ring of the castle");
            for (int t = 0; t < 60 && !sent; t++) { battle.Advance(1 / 18.2); sent = (raven.Record[0x14] & 0x47) == 1 || raven.Goal != null; }
            Check(sent == old, $"{name}: the sweep {(old ? "sends the raven off" : "leaves the raven alone")}");
        }
    }
}
