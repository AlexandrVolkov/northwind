using Godot;
using Northwind;

public partial class TestRunner
{
    // C167: keep the engine integration checks when main changes legend bases, vitals or artwork.
    private void RemakeLegendEngineCompatChecks()
    {
        int previous = MapAssets.Current;
        try
        {
            using var slow = LegendHitBattle(); using var fast = LegendHitBattle();
            slow.FastTick = false; fast.FastTick = true;
            SkirmishActor Gauge(Skirmish b)
            {
                var prey = b.SpawnForTest(0, b.LocalLegends[0].Home + new Vector2I(2, 0), 0);
                b.ExtendVitalsForTest(prey, checked(b.LegendAttack * 4)); prey.Parameters[0x74] = 0;
                return prey;
            }
            var slowPrey = Gauge(slow); var fastPrey = Gauge(fast); int initial = fastPrey.Health;
            Check(WorldImage.Differ(slow, fast) == "", "C167 engine parity starts with identical worlds");
            for (int n = 0; n < 600; n++)
            {
                HordeSteps(slow, 1); HordeSteps(fast, 1);
                if ((n + 1) % 100 == 0)
                {
                    string diff = WorldImage.Differ(slow, fast);
                    Check(diff == "", $"C167 engine parity after {n + 1} native updates ({diff})");
                }
            }
            Check(fastPrey.Health < initial && fastPrey.Health == slowPrey.Health, "Both engine paths deliver real legend damage");
            using var b = LegendHitBattle(); b.TakeBigPools();
            var victim = b.LocalLegends[0].Actor!; int health = victim.Health;
            while (b.Stones.Count < b.Stones.Capacity) b.Stones.Add(new byte[0x22]);
            int capacity = b.Stones.Capacity;
            var archer = b.SpawnForTest(1, victim.Cell + new Vector2I(-3, 0), 0); archer.Record[0x16] = 127;
            HealthCall(b, "ResolveImpact", archer, victim, LegendImpact(archer, victim, 0x82));
            var arrow = b.Stones.Single(r => r[0] == Skirmish.ArrowType);
            Check(b.Stones.Capacity > capacity && b.LegendSourceForTest(arrow) == archer.Id, "Growing the effect pool retains the actual archer");
            using var loaded = WorldImage.Read(WorldImage.Write(b), GameData.Read<TemplatesData>("res://assets/imported/templates.json"), b.Rules)!;
            var flight = loaded.Arrows.Single(); var site = loaded.LocalLegends[0];
            Check(WorldImage.Differ(b, loaded) == "" && loaded.LegendSourceForTest(flight) == archer.Id, "A grown pool and its arrow source survive WorldImage");
            for (int n = 0; n < 100 && site.Actor!.Health == health; n++) HealthCall(loaded, "StepStone", flight);
            Check(site.Actor!.Health < health && site.LastAttacker == archer.Id, "A loaded growth-created arrow attributes its actual hit");
            foreach (var legend in b.LocalLegends)
            {
                var actor = legend.Actor!; actor.Record[0x20] = 255;
                var scout = b.SpawnForTest(13, legend.Home + new Vector2I(0, 4), 0); scout.TowerKind = TowerKind.Scout;
                Check(b.At(actor.Position) == actor && b.AtEveryObject(actor.Position) == actor, $"{legend.Key}: indexed and reference picking agree");
            }
        }
        finally { MapAssets.Current = previous; }
    }
}
