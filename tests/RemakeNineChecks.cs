using System;
using System.Linq;
using Godot;
using Northwind;

/// <summary>The feast, the demands, the gifts and the bought peace, the uneven waves, the AI that does not peek and the packs of wolves (docs/remake.md, asked for by the user, 29.12).</summary>
public partial class TestRunner
{
    private void RemakeNineChecks()
    {
        int before = MapAssets.Current;
        try { FeastChecks(); TreatyChecks(); AskChecks(); WaveChecks(); PeekChecks(); PackChecks(); NineSaveChecks(); }
        finally { MapAssets.Current = before; }
    }

    private void FeastChecks()
    {
        using var b = StrongBattle(1, 1); b.SetResources(new ResourceQuad(1000, 1000, 5000, 100)); b.SetPlayerDiscontentForTest(6000);
        Check(!b.Feast(), "No feast without the order");
        b.TakeFeasts(); uint price = b.FeastPrice; Check(price == Math.Max(Skirmish.FeastLeast, 100 * Skirmish.FeastGoldPerMan), $"Two gold a free man ({price})");
        Check(b.Feast() && b.PlayerDiscontent.Discontent == 3000 && b.Gold == 5000 - price, $"The feast takes a third of the threshold off the discontent ({b.PlayerDiscontent.Discontent}, gold {b.Gold})");
        Check(!b.Feast() && b.FeastWait > 0, $"Not again at once ({b.FeastWait:0} s)");
    }

    private void TreatyChecks()
    {
        const int Long = 2200; bool War(Skirmish b, int slot) => b.Diplomacy.AtWar(slot, b.Rules.PlayerSlot);
        using (var b = PeaceBattle(true, 0, 0, out int he))
        {
            b.TakeHostile(); b.TakeTreaties(); b.SetResources(new ResourceQuad(1000, 1000, 4000, 50)); b.AgePeaceForTest(he, 5000);
            Steps(b, Long, () => b.Demand(he) != null); var demand = b.Demand(he);
            Check(demand is { Gold: >= Skirmish.DemandLeast } && !War(b, he), $"When the peace is over he asks for gold first ({demand})");
            uint theirs = b.AiResources(he).Third, gold = b.Gold;
            Check(b.PayDemand(he) && b.Demand(he) == null && b.Gold == gold - demand!.Value.Gold && b.AiResources(he).Third == theirs + demand.Value.Gold && b.PeaceLeft(he) > b.PeaceTime - 5,
                $"Paid, the peace begins anew (left {b.PeaceLeft(he):0} of {b.PeaceTime:0} s)");
            Steps(b, Long); Check(!War(b, he), "and he keeps it");
        }
        using (var b = PeaceBattle(true, 0, 0, out int he))
        {
            b.TakeHostile(); b.TakeTreaties(); b.AgePeaceForTest(he, 5000); Steps(b, Long, () => b.Demand(he) != null); Check(b.Demand(he) != null, "A demand");
            Steps(b, 4 * Long, () => War(b, he)); Check(War(b, he) && b.Demand(he) == null, $"Not paid, the war comes ({b.Diplomacy.Relations[he, b.Rules.PlayerSlot]})");
            uint price = b.PeacePrice(he); b.SetResources(new ResourceQuad(1000, 1000, price + 100, 50));
            Check(price >= Skirmish.PeaceLeast && b.BuyPeace(he) && !War(b, he) && b.Gold == 100, $"The peace is bought for {price} gold (relation {b.Diplomacy.Relations[he, b.Rules.PlayerSlot]})");
            Steps(b, 40); Check(b.PeaceLeft(he) is > 0, $"and lasts as any other ({b.PeaceLeft(he)})");
        }
        using (var b = PeaceBattle(true, 0, 0, out int he))
        {
            b.TakeTreaties(); b.SetResources(new ResourceQuad(1000, 1000, 4000, 50)); double left = b.PeaceLeft(he) ?? -1;
            Check(b.Present(he, 500) && Math.Abs((b.PeaceLeft(he) ?? 0) - left - Skirmish.PresentPeace(500)) < 1 && b.Gold == 3500, $"A gift makes the peace longer ({left:0} -> {b.PeaceLeft(he):0} s)");
            for (int k = 0; k < 10; k++) b.Present(he, 1000); Check(b.PeaceLeft(he) <= 2 * b.PeaceTime + 1, $"but not past twice its length ({b.PeaceLeft(he):0} s)");
            Check(!b.Present(he, 100000), "Not more than he has");
        }
        using (var b = PeaceBattle(true, 0, 0, out int he)) { b.SetResources(new ResourceQuad(1000, 1000, 4000, 50)); Check(!b.Present(he, 500) && b.Gold == 4000, "No gifts without the order"); }
    }

    private void AskChecks()
    {
        const int Answer = 600; bool War(Skirmish b, int slot) => b.Diplomacy.AtWar(slot, b.Rules.PlayerSlot);
        // A strong player: he pays.
        using (var b = PeaceBattle(true, 0, 0, out int he))
        {
            b.TakeTreaties(); for (int k = 0; k < 30; k++) b.SpawnForTest(0, b.PlayerCastle.Cell + new Vector2I(-6 - k % 6, -3 + k / 6), 0);
            var theirs = b.AiResources(he); b.SetAiResources(he, theirs with { Third = 10000 }); b.SetResources(new ResourceQuad(1000, 1000, 1000, 50)); uint gold = b.Gold;
            Check(b.WouldPay(he, 1000) && b.Ultimatum(he, 1000) && b.Asked(he) is { Gold: 1000 } && !b.Ultimatum(he, 500), "The demand waits for the answer, one at a time");
            Steps(b, Answer, () => b.Asked(he) == null);
            Check(b.AskPaid(he) == 1 && b.Gold >= gold + 900 && b.AiResources(he).Third <= 9000 && !War(b, he), $"Far the weaker, he pays ({b.Gold - gold} gold, their gold {b.AiResources(he).Third})");
            Check(!b.Ultimatum(he, 500) && b.AskWait(he) > 0, $"Not again at once ({b.AskWait(he):0} s)");
        }
        // A strong neighbour: he refuses, and it is war.
        using (var b = PeaceBattle(true, 0, 24, out int he))
        {
            b.TakeTreaties(); Check(!b.WouldPay(he, 2000), "The stronger would not pay");
            Check(b.Ultimatum(he, 2000), "The demand is made"); Steps(b, Answer, () => b.Asked(he) == null);
            Check(b.AskRefused(he) == 1 && War(b, he), $"He refuses, and it is war ({b.Diplomacy.Relations[he, b.Rules.PlayerSlot]})");
        }
        using (var b = PeaceBattle(true, 0, 0, out int he)) Check(!b.Ultimatum(he, 500), "No demands without the order");
    }

    private void WaveChecks()
    {
        using var b = PeaceBattle(true, 0, 24, out int he); b.TakeUnevenWaves(); b.WarForTest(he, b.Rules.PlayerSlot);
        Steps(b, 400, () => b.ArmyStrength(he) >= Skirmish.LeastWave); uint top = b.ArmyStrength(he); Check(b.Diplomacy.AtWar(he, b.Rules.PlayerSlot) && top >= Skirmish.LeastWave, $"An army at war ({top})");
        Steps(b, 40);
        foreach (var a in b.ArmyOf(he).Take(b.ArmyOf(he).Count * 3 / 4).ToList()) b.StrikeForTest(a);
        Steps(b, 800, () => b.WavesLost(he) > 0);
        Check(b.WavesLost(he) == 1 && b.Resting((byte)he, (byte)b.Rules.PlayerSlot) && b.RestLeft(he) > Skirmish.RestTime - 60, $"A lost wave: he rests and gathers ({top} -> {b.ArmyStrength(he)}, rest {b.RestLeft(he):0} s)");
        Check(!b.Resting((byte)he, 6), "only against the player");
        using var o = PeaceBattle(true, 0, 24, out int him); o.WarForTest(him, o.Rules.PlayerSlot); Steps(o, 400); foreach (var a in o.ArmyOf(him).ToList()) o.StrikeForTest(a); Steps(o, 400);
        Check(!o.Resting((byte)him, (byte)o.Rules.PlayerSlot), "Without the order no rest");
    }

    private void PeekChecks()
    {
        using var b = PeaceBattle(true, 0, 0, out int he); b.TakeHostile(); b.AgePeaceForTest(he, 5000); var whole = b.EnemyArea((byte)he, (byte)b.Rules.PlayerSlot);
        b.SetNoPeeking(true); int castle = b.PlayerCastle.Cell.Y * b.Map.Width + b.PlayerCastle.Cell.X;
        foreach (var a in b.Actors.Where(a => a.Structure && a.Record[3] == b.Rules.PlayerSlot)) { int i = a.Cell.Y * b.Map.Width + a.Cell.X; if (i < b.FogMap.Length) b.FogMap[i] |= (byte)(1 << he); }
        Check(!b.KnowsHome(he) && !b.Provoked((byte)he, (byte)b.Rules.PlayerSlot) && b.EnemyArea((byte)he, (byte)b.Rules.PlayerSlot) == whole, "He has seen no building of the player: no war of his own, and a war goes against the whole land");
        b.FogMap[castle] &= (byte)~(1 << he); var c = b.PlayerCastle.Cell;
        Check(b.KnowsHome(he) && b.Provoked((byte)he, (byte)b.Rules.PlayerSlot) && b.EnemyArea((byte)he, (byte)b.Rules.PlayerSlot) == ((byte)c.X, (byte)c.Y, (byte)c.X, (byte)c.Y), $"He has seen the castle: he goes there ({b.EnemyArea((byte)he, (byte)b.Rules.PlayerSlot)}, the whole land {whole})");
        b.SetNoPeeking(false); Check(b.EnemyArea((byte)he, (byte)b.Rules.PlayerSlot) == whole, "Switched off: the whole land again");
    }

    private void PackChecks()
    {
        using var b = StrongBattle(1, 1); b.TakePacks(); var packs = b.WolfPacks();
        GD.Print($"NINE packs: {packs.Count} packs of {string.Join(", ", packs.Select(p => p.Count))}, wolves {b.Animals.Count(a => a.Alive && Skirmish.IsWildWolf(a))}");
        Check(packs.Count > 0 && packs.All(p => p.Count > 1 && p.All(w => w.Record[3] == p[0].Record[3])), "The wolves near each other are packs");
        var pack = packs.OrderByDescending(p => p.Count).First(); var leader = pack[0]; byte owner = leader.Record[3];
        Vector2I? spot = null; for (int r = 2; r <= 6 && spot == null; r++) for (int y = -r; y <= r && spot == null; y++) for (int x = -r; x <= r; x++) { var cell = leader.Cell + new Vector2I(x, y); if (b.Inside(cell) && b.CanStand(b.Hero, cell)) { spot = cell; break; } }
        Check(spot != null, "A place beside the pack"); if (spot == null) return;
        var lone = b.SpawnForTest(0, spot.Value, 0); b.Diplomacy.Hostile[owner] |= 1u << b.Rules.PlayerSlot;
        Steps(b, 3 * Skirmish.PackLookUpdates, () => pack.All(w => !w.Alive || System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(w.Record.AsSpan(0x1c)) == lone.Id));
        Check(pack.All(w => !w.Alive || System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(w.Record.AsSpan(0x1c)) == lone.Id), $"The pack falls on a man alone ({pack.Count} wolves)");
        using var o = StrongBattle(1, 1); Check(!o.Packs, "Without the order no packs");
    }

    private void NineSaveChecks()
    {
        foreach (bool image in new[] { true, false })
            using (var b = StrongBattle(1, 1))
            {
                b.Recording = true; b.TakeHostile(); b.TakeFeasts(); b.TakeTreaties(); b.TakeUnevenWaves(); b.SetNoPeeking(true); b.TakePacks(); b.TakeHordeIncome(); b.SetResources(new ResourceQuad(1000, 1000, 5000, 100)); b.Feast(); Steps(b, 300);
                var kept = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "nine", image: image));
                Check(kept is { Feasts: true, Treaties: true, UnevenWaves: true, NoPeeking: true, Packs: true } && kept.UpdatesRun == b.UpdatesRun && kept.Gold == b.Gold && kept.FeastWait > 0, $"The save keeps them (image {image}: gold {kept.Gold} of {b.Gold})");
                kept.Dispose();
            }
        using var p = StrongBattle(1, 0); Check(p is { Feasts: false, Treaties: false, UnevenWaves: false, NoPeeking: false, Packs: false }, "The port has none of them");
    }
}
