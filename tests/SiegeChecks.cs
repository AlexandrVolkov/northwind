using System;
using System.Linq;
using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>The siege engines (catapult 16, ballista 26) of the player's settlement ordered to attack a soldier of the enemy in range fire.</summary>
    private void SiegeChecks()
    {
        foreach (int template in new[] { 16, 26 })
        {
            var rules = GameData.Read<SkirmishRules>("res://data/skirmish.json");
            using var battle = new Skirmish(GameData.Read<MapData>("res://assets/imported/map.json"), GameData.Read<ScenarioData>("res://assets/imported/scenario.json"),
                GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules);
            battle.AiEnabled = false;
            var foe = battle.Actors.First(a => a.Team == 1 && a.Alive && !a.Structure && !a.Worker);
            var foeCell = foe.Cell;
            Vector2I? at = null;
            for (int r = 5; r <= 7 && at == null; r++)
                for (int dx = -r; dx <= r && at == null; dx++) { var c = foeCell + new Vector2I(dx, r); if (battle.Inside(c) && battle.CanStand(foe, c)) at = c; }
            Check(at != null, $"A place for a siege engine {template} in range of an enemy soldier");
            var engine = battle.SpawnForTest(template, at!.Value, 0);
            battle.Attack([battle.Hero.Id], foe.Id); battle.Attack([battle.Hero.Id], foe.Id);   // the repeated order declares the war
            Check(battle.Attack([engine.Id], foe.Id), "The order to the engine is accepted");
            int before = foe.Health, maxStones = 0;
            for (int t = 0; t < 40 * 18 && foe.Alive && foe.Health >= before && maxStones == 0; t++)
            {
                battle.Advance(1 / 18.2); maxStones = Math.Max(maxStones, battle.Stones.Count);
            }
            Check(engine.Alive && maxStones > 0, $"The siege engine {template} fires at the soldier in range (stones in flight {maxStones}, engine at {engine.Cell}, foe at {foe.Cell}); the shot scatters at random, so a single stone need not hit");
        }
    }
}
