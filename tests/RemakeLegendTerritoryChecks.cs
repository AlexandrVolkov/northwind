using Godot;
using Northwind;
using System.Reflection;

public partial class TestRunner
{
    private void RemakeLegendTerritoryChecks()
    {
        int previous = MapAssets.Current;
        try
        {
            LegendFastTickParityChecks();
            foreach (int index in new[] { 0, 1, 2 })
            foreach (int team in new[] { 0, 1, 3, 4 })
            {
                using var b = LegendHitBattle(); var site = b.LocalLegends[index]; var legend = site.Actor!;
                var prey = b.SpawnForTest(team == 4 ? 2 : 0, site.Home + new Vector2I(2, 0), team, team == 4 ? "ARMY__05.DAT" : "ARMY__02.DAT");
                b.ExtendVitalsForTest(prey, 600); prey.Parameters[0x74] = 0; // Synthetic passive damage gauge; native speed/cadence stay intact.
                var diplomacy = (uint[])b.Diplomacy.Hostile.Clone();
                var receiver = b.ExtendedReceiverForTest!; uint source = 0; int damage = 0;
                var sourceField = typeof(Skirmish).GetField("_legendDamageSource", BindingFlags.Instance | BindingFlags.NonPublic)!;
                bool Observe(Span<byte> record, int amount)
                {
                    if (record.Overlaps(prey.Record.AsSpan(), out int offset) && offset == 0)
                    { source = (uint)sourceField.GetValue(b)!; damage = amount; }
                    return receiver(record, amount);
                }
                typeof(Skirmish).GetField("_extendedReceiver", BindingFlags.Instance | BindingFlags.NonPublic)!.SetValue(b, (DamageReceiver)Observe);
                int spent = 0;
                for (; spent < 2000 && source != legend.Id && prey.Alive; spent++) HordeSteps(b, 1);
                GD.Print($"C167 territory {site.Key} team {team}: {spent} updates, hp={prey.Health}, source={source:X}/{legend.Id:X}, damage={damage}, actor={legend.Cell}");
                Check(source == legend.Id && damage == 150 - prey.Parameters[0x44], $"{site.Key} automatically reaches and strikes team {team} with the native 150-point attack");
                Check(site.Square.HasPoint(legend.Cell) && !site.WasHit, "Unprovoked territorial combat stays inside the home square");
                Check(b.Diplomacy.Hostile.SequenceEqual(diplomacy), "Tactical hostility does not invent a national war with owner 5");
            }
            LegendChaseReturnChecks(); LegendCombatJournalChecks(); LegendIdleHourChecks();
        }
        finally { MapAssets.Current = previous; }
    }

    private void LegendFastTickParityChecks()
    {
        using var slow = LegendHitBattle(); using var fast = LegendHitBattle();
        slow.FastTick = false; fast.FastTick = true;
        SkirmishActor Gauge(Skirmish b)
        {
            var prey = b.SpawnForTest(0, b.LocalLegends[0].Home + new Vector2I(2, 0), 0);
            b.ExtendVitalsForTest(prey, 600); prey.Parameters[0x74] = 0;
            return prey;
        }
        var slowPrey = Gauge(slow); var fastPrey = Gauge(fast);
        Check(WorldImage.Differ(slow, fast) == "", "C167: fast and generic legend parity starts from identical worlds");
        for (int n = 0; n < 600; n++)
        {
            HordeSteps(slow, 1); HordeSteps(fast, 1);
            if ((n + 1) % 100 == 0)
            {
                string diff = WorldImage.Differ(slow, fast);
                Check(diff == "", $"C167: fast and generic legend worlds agree after {n + 1} native updates ({diff})");
            }
        }
        Check(fastPrey.Health < 600 && fastPrey.Health == slowPrey.Health,
            "C167: both search paths reach and damage a territorial target");
    }

    private void LegendIdleHourChecks()
    {
        using var b = LegendHitBattle(); int actors = -1;
        int count = (int)Math.Ceiling(3600 * b.Rules.TicksPerSecond);
        // Controlled idle hour: suppress other units' attacks, including later spawns. Movement,
        // scenery, native brain, object pool and terrain are real. This is not a natural war soak.
        for (int n = 0; n < count; n++)
        {
            if (b.Actors.Count != actors)
            {
                foreach (var other in b.Actors.Where(a => a.LegendName == null)) other.Parameters[0x74] = 0;
                actors = b.Actors.Count;
            }
            HordeSteps(b, 1);
            foreach (var site in b.LocalLegends)
                if (!site.Square.HasPoint(site.Actor!.Cell)) throw new InvalidOperationException($"{site.Key} left its square in idle tick {n}");
            if (n % 18000 == 0) GD.Print($"C167 controlled idle: {n}/{count} updates");
        }
        foreach (var site in b.LocalLegends)
        {
            Check(site.Actor is { Health: 300 } && !site.WasHit, $"{site.Key} stayed undisturbed and in its square throughout sixty minutes");
            Check(b.StepAdmission(site.Actor!, site.Square.End) == 0xff, "Native step admission enforces the unprovoked boundary");
        }
        Check(b.LegendTicksForTest == count, "The entire requested hour was actually simulated");
    }

    private void LegendChaseReturnChecks()
    {
        using var b = LegendHitBattle(); var site = b.LocalLegends[0]; var legend = site.Actor!;
        var archer = b.SpawnForTest(1, site.Home + new Vector2I(0, -8), 0);
        b.ExtendVitalsForTest(archer, 600); archer.Parameters[0x74] = 0; archer.Record[0x16] = 127;
        Vector2I start = legend.Cell; int hits = 0;
        // Controlled kiter: actual native arrow flight and native boss movement. Placement bypasses
        // the player's route/order UI; each shot is launched by the real resolver, not NoteLegendHit.
        for (int n = 0; n < 2400 && Math.Abs(legend.Cell.Y - site.Home.Y) <= Skirmish.LegendFarCells + 1; n++)
        {
            if (n % 40 == 0)
            {
                var next = new Vector2I(legend.Cell.X, legend.Cell.Y - 7);
                if (b.CanStand(archer, next)) Teleport(b, archer, (uint)(next.X * 32 + 16), (uint)(next.Y * 32 + 16));
                int before = legend.Health;
                HealthCall(b, "ResolveImpact", archer, legend, LegendImpact(archer, legend, 0x82));
                if (legend.Health < before) hits++;
            }
            int health = legend.Health; HordeSteps(b, 1); if (legend.Health < health) hits++;
            if (n % 200 == 0) GD.Print($"C167 chase trace {n}: {legend.Cell} target={legend.Target:X}, request={legend.Record[0x14]:X}/{legend.Record[0x2d]:X}, goal={legend.Goal}, route={legend.Route.Count}, hit-age={b.LegendTicksForTest - site.LastHitTick}, hp={legend.Health}");
        }
        GD.Print($"C167 chase: {start}->{legend.Cell}, archer={archer.Cell}, health={legend.Health}, hits={hits}, last={site.LastAttacker:X}, tick={b.LegendTicksForTest}/{site.LastHitTick}");
        Check(hits > 0 && site.LastAttacker == archer.Id && !site.Square.HasPoint(legend.Cell) && Math.Abs(legend.Cell.Y - site.Home.Y) > Skirmish.LegendFarCells,
            "Real arrows keep the native legend chasing beyond both its square and the far threshold");
        b.Stones.Clear(); // The kiter stops firing; discard still-airborne shots for an exact stop time.
        b.Recording = true; b.Journal.Clear(); b.SyncObjectPool();
        using var chaseImage = WorldImage.Read(WorldImage.Write(b), GameData.Read<TemplatesData>("res://assets/imported/templates.json"), b.Rules)!;
        Check(WorldImage.Differ(b, chaseImage) == "", "A mid-chase image preserves all fields and actor aliases");
        int returnAt = -1, finishAt = -1;
        Skirmish? returnImage = null; int returnTicks = 0;
        for (int n = 0; n < 5000; n++)
        {
            HordeSteps(b, 1);
            if (site.Returning && returnAt < 0)
            {
                returnAt = n; // A checkpoint must not inject an unjournaled shadow-pool synchronization into the live continuation.
                returnImage = WorldImage.Read(WorldImage.Write(b), GameData.Read<TemplatesData>("res://assets/imported/templates.json"), b.Rules)!;
                Check(WorldImage.Differ(b, returnImage) == "", "A mid-return image preserves the pending restoration of wide health");
            }
            else if (returnImage != null) returnTicks++;
            if (returnAt >= 0 && !site.Returning && site.Square.HasPoint(legend.Cell)) { finishAt = n; break; }
        }
        GD.Print($"C167 return: begin={returnAt}, finish={finishAt}, cell={legend.Cell}, health={legend.Health}, target={legend.Target:X}, goal={legend.Goal}, route={legend.Route.Count}");
        Check(returnAt >= 0 && finishAt > returnAt && site.Square.HasPoint(legend.Cell) && legend.Health == 300,
            "After hits stop the distant legend returns to its square and restores the full wide health");
        using (returnImage)
        {
            Check(returnImage != null, "The return phase was actually saved");
            HordeSteps(returnImage!, returnTicks); returnImage!.SyncObjectPool(); b.SyncObjectPool();
            string diff = WorldImage.Differ(b, returnImage);
            Check(diff == "", $"A mid-return image continues to the whole same world ({diff})");
        }
        HordeSteps(chaseImage, finishAt + 1); chaseImage.SyncObjectPool(); b.SyncObjectPool();
        string chaseDiff = WorldImage.Differ(b, chaseImage);
        Check(chaseDiff == "", $"A mid-chase image continues to the whole same return world ({chaseDiff})");
    }

    private void LegendCombatJournalChecks()
    {
        using var b = StrongBattle(1, 1); b.AiEnabled = false; b.Recording = true; b.FrameBudgetMs = b.SearchTimeLimitMs = 0;
        var place = CampaignEpisode.Load().PlaceOf(1)!.Value; b.CampaignPlace = ((byte)place.X, (byte)place.Y);
        b.TakeLegends(); var site = b.LocalLegends[0]; var legend = site.Actor!;
        Check(b.Attack([b.Hero.Id], legend.Id), "A real recorded player attack accepts a local legend without declaring national war");
        int spent = 0;
        for (; spent < 6000 && !site.WasHit && b.Outcome == ""; spent++) HordeSteps(b, 1);
        GD.Print($"C167 journal journey: {spent} updates, hero={b.Hero.Cell}/{b.Hero.Health}, legend={legend.Cell}/{legend.Health}, hit={site.WasHit}, source={site.LastAttacker:X}");
        Check(site.WasHit && site.LastAttacker == b.Hero.Id, "Recorded commands actually brought the original hero into combat with the legend");
        HordeSteps(b, 100); b.Sounds.Clear();
        b.ViewRequest = null; // The live UI consumes camera jumps; Restore intentionally discards pending jumps (SkirmishReplay).
        b.SyncObjectPool();
        using var restored = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "C167 real combat journal", image: false));
        restored.SyncObjectPool(); string difference = WorldImage.Differ(b, restored, WorldImage.OfReplay);
        Check(!restored.LoadedFromImage && difference == "", $"The supported full journal save reproduces the complete actual combat world ({difference})");
    }
}
