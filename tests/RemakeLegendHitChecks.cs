using Godot;
using Northwind;
using System.Buffers.Binary;
using System.Reflection;

public partial class TestRunner
{
    private static void IgnoreLegendLedger(LedgerLine line) { }
    private Skirmish LegendHitBattle(bool observer = false)
    {
        var b = StrongBattle(1, 1); b.AiEnabled = false; b.FrameBudgetMs = b.SearchTimeLimitMs = 0;
        if (observer) b.Booked = IgnoreLegendLedger;
        b.TakeLegends(); return b;
    }
    private static WorkerImpact LegendImpact(SkirmishActor attacker, SkirmishActor target, byte code)
    {
        var from = attacker.Position + (code == 0x80 ? Vector2.Zero : new Vector2(16, 0));
        return new((uint)from.X, (uint)from.Y, (ushort)target.Position.X, (ushort)target.Position.Y, 0, code, target.Record[0x0d]);
    }
    private void RemakeLegendHitChecks()
    {
        int previous = MapAssets.Current;
        try
        {
            using var b = LegendHitBattle(); var site = b.LocalLegends[0]; var victim = site.Actor!;
            Check(!site.WasHit && b.LegendTicksForTest == 0 && b.Booked == null, "Legend hit tracking starts empty with no statistics listener");
            // Synthetic resolver input, deliberately bypasses reach: this checks identity, not attack range.
            var hit = LegendImpact(b.Hero, victim, 0x80) with { X = (uint)victim.Position.X, Y = (uint)victim.Position.Y };
            HealthCall(b, "ResolveImpact", b.Hero, victim, hit);
            Check(site.WasHit && site.LastAttacker == b.Hero.Id && site.LastHitTick == 0 && victim.Health < 300, "Real melee resolver records its actor independently of Booked");
            b.Advance(4 / b.Rules.TicksPerSecond);
            Check(b.LegendTicksForTest == 4 && site.LastHitTick == 0, "The clock counts object passes inside one multi-update frame");
            byte defence = victim.Parameters[0x44]; victim.Parameters[0x44] = 3; // BFC9 odds=5: a guaranteed native miss, unlike defence FF which wraps to odds=1.
            bool missed = !OriginalCombatRules.Hit(victim.Record, victim.Parameters, 0, 0, () => 255, b.ExtendedReceiverForTest);
            victim.Parameters[0x44] = defence;
            Check(missed && site.LastHitTick == 0 && site.LastAttacker == b.Hero.Id, "A native miss never refreshes the hit timer or source");
            victim.Health = 300;
            Check(site.LastHitTick == 0, "Healing is not an incoming hit");

            var archer = b.SpawnForTest(1, victim.Cell + new Vector2I(-3, 0), 0);
            archer.Record[0x16] = 127; // Controlled veteran accuracy: this tests source persistence, not random scatter misses.
            var before = b.Stones.ToArray(); HealthCall(b, "ResolveImpact", archer, victim, LegendImpact(archer, victim, 0x82));
            var arrow = b.Stones.Single(r => !before.Contains(r) && r[0] == Skirmish.ArrowType);
            Check(b.LegendSourceForTest(arrow) == archer.Id, "The actual stored arrow array remembers its archer");
            b.SyncObjectPool();
            using (var loaded = WorldImage.Read(WorldImage.Write(b), GameData.Read<TemplatesData>("res://assets/imported/templates.json"), b.Rules)!)
            {
                Check(WorldImage.Differ(b, loaded) == "", "Source maps and their live record aliases survive a complete image");
                var flight = loaded.Arrows.Single(); var saved = loaded.LocalLegends[0]; var target = saved.Actor!;
                Check(loaded.LegendSourceForTest(flight) == archer.Id && !ReferenceEquals(flight, arrow), "A loaded in-flight arrow owns its source and independent array");
                for (int n = 0; n < 100 && target.Health == 300; n++) HealthCall(loaded, "StepStone", flight);
                Check(target.Health < 300 && saved.LastAttacker == archer.Id && saved.LastHitTick == loaded.LegendTicksForTest, $"A shot landing after load identifies the archer with Booked absent (HP={target.Health}, source={saved.LastAttacker:X}/{archer.Id:X}, tick={saved.LastHitTick}/{loaded.LegendTicksForTest}, type={flight[0]:X}, x={BitConverter.ToUInt32(flight, 7)}, y={BitConverter.ToUInt32(flight, 0xc)}, cell={target.Cell})");
                Check(victim.Health == 300, "The loaded hit never changes the original world");
                loaded.Stones.Remove(flight); loaded.Stones.Add(flight);
                Check(loaded.LegendSourceForTest(flight) == 0, "Re-adding an array outside an emitter scope clears its old source");
            }
            b.Stones.Remove(arrow); HordeSteps(b, 1);
            Check(b.LegendSourceForTest(arrow) == 0, "Departed records are pruned at an object pass");
            LegendUnknownSourceCheck(b, victim, site);
            LegendFireSourceCheck(); LegendSourceObserverChecks(); LegendGrownEffectSourceCheck();
            using var port = StrongBattle(1, 0);
            Check(port.LegendTicksForTest == 0 && port.Stones.Added == null, "An inactive rule installs no source observer");
            GD.Print("C167 saved hit identity, live effect aliases, nested fire and listener independence PASS");
        }
        finally { MapAssets.Current = previous; }
    }
    private void LegendGrownEffectSourceCheck()
    {
        using var b = LegendHitBattle(); b.TakeBigPools();
        var victim = b.LocalLegends[0].Actor!;
        while (b.Stones.Count < b.Stones.Capacity) b.Stones.Add(new byte[0x22]);
        int capacity = b.Stones.Capacity;
        var archer = b.SpawnForTest(1, victim.Cell + new Vector2I(-3, 0), 0);
        archer.Record[0x16] = 127;
        HealthCall(b, "ResolveImpact", archer, victim, LegendImpact(archer, victim, 0x82));
        var arrow = b.Stones.Single(r => r[0] == Skirmish.ArrowType);
        Check(b.Stones.Capacity > capacity && b.LegendSourceForTest(arrow) == archer.Id,
            "C167: the arrow that grows a full effect pool retains its actual archer");
        using var loaded = WorldImage.Read(WorldImage.Write(b), GameData.Read<TemplatesData>("res://assets/imported/templates.json"), b.Rules)!;
        var flight = loaded.Arrows.Single(); var site = loaded.LocalLegends[0];
        Check(WorldImage.Differ(b, loaded) == "" && loaded.LegendSourceForTest(flight) == archer.Id,
            "C167: a grown pool and its projectile source survive WorldImage");
        for (int n = 0; n < 100 && site.Actor!.Health == 300; n++) HealthCall(loaded, "StepStone", flight);
        Check(site.Actor!.Health < 300 && site.LastAttacker == archer.Id,
            "C167: a projectile created by pool growth still attributes its hit after loading");
    }
    private void LegendUnknownSourceCheck(Skirmish b, SkirmishActor victim, LocalLegend site)
    {
        var arrow = new byte[0x22]; arrow[0] = Skirmish.ArrowType; arrow[5] = victim.Record[0x0d];
        BinaryPrimitives.WriteUInt32LittleEndian(arrow.AsSpan(7), (uint)victim.Position.X);
        BinaryPrimitives.WriteUInt32LittleEndian(arrow.AsSpan(0xc), (uint)victim.Position.Y);
        b.Stones.Add(arrow); int before = victim.Health; HealthCall(b, "StepStone", arrow);
        Check(victim.Health < before && site.WasHit && site.LastAttacker == 0 && site.LastHitTick == b.LegendTicksForTest,
            "An untagged old/unknown effect records a hit without inventing an attacker or leaking a prior scope");
    }
    private void LegendFireSourceCheck()
    {
        using var b = LegendHitBattle(); var site = b.LocalLegends[0]; var victim = site.Actor!;
        var type = typeof(Skirmish).GetNestedType("SkirmishSpellWorld", BindingFlags.NonPublic)!;
        var world = (IMageSpellWorld)Activator.CreateInstance(type, BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic, null, [b], null)!;
        type.GetField("Attacker")!.SetValue(world, b.Hero);
        world.Effect(0, OriginalBurnRules.Small, 1, (uint)victim.Position.X, (uint)victim.Position.Y);
        var fire = b.Stones.Single(r => r[0] == OriginalBurnRules.Small);
        Check(b.LegendSourceForTest(fire) == b.Hero.Id, "A real mage-effect service tags the attached fire without a ledger");
        using var loaded = WorldImage.Read(WorldImage.Write(b), GameData.Read<TemplatesData>("res://assets/imported/templates.json"), b.Rules)!;
        var burning = loaded.Stones.Single(r => r[0] == OriginalBurnRules.Small); var saved = loaded.LocalLegends[0];
        for (int n = 0; n < 70 && saved.Actor!.Health == 300; n++) HealthCall(loaded, "StepStone", burning);
        Check(saved.Actor!.Health < 300 && saved.LastAttacker == b.Hero.Id, "A loaded attached burn still identifies its original caster");
        // Deliberate native-state boundary: an active medium flame at its ember-emission count.
        burning[0] = OriginalBurnRules.Medium; burning[0x16] = 1; burning[0x0b] = 0x20; burning[6] = 0x10;
        var before = loaded.Stones.ToArray(); HealthCall(loaded, "StepStone", burning);
        var child = loaded.Stones.Single(r => !before.Contains(r) && r[0] == OriginalBurnRules.Embers);
        Check(loaded.LegendSourceForTest(child) == b.Hero.Id, "Native fire spawning carries caster identity into its new ember array");
        using var twin = WorldImage.Read(WorldImage.Write(loaded), GameData.Read<TemplatesData>("res://assets/imported/templates.json"), loaded.Rules)!;
        Check(WorldImage.Differ(loaded, twin) == "", "Parent/child provenance and last-hit state survive a second image");
    }
    private void LegendSourceObserverChecks()
    {
        using var plain = LegendHitBattle(); using var observed = LegendHitBattle(true);
        foreach (var b in new[] { plain, observed })
        {
            var victim = b.LocalLegends[0].Actor!;
            var hit = LegendImpact(b.Hero, victim, 0x80) with { X = (uint)victim.Position.X, Y = (uint)victim.Position.Y };
            HealthCall(b, "ResolveImpact", b.Hero, victim, hit); HordeSteps(b, 3); b.SyncObjectPool();
        }
        Check(WorldImage.Differ(plain, observed, "Booked") == "", "A statistics listener changes no world state, source identity or hit clock (only the listener field is excluded)");
    }
}
