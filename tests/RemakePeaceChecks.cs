using System;
using System.Linq;
using Godot;
using Northwind;

/// <summary>The long peace of the remake (docs/remake.md). PEACE_MAP=1 PEACE_LEVEL=1 PEACE_MINUTES=40 PEACE_MEET=2 measures: when the settlements that have met the player go to war with him.</summary>
public partial class TestRunner
{
    private static uint Power(Skirmish b, int slot) => BitConverter.ToUInt32(b.AiBlock(slot)[0x19f1..]);
    private void PeaceMeasure(int map, int level, double minutes, double meet)
    {
        using var b = StrongBattle(map, level); int me = b.Rules.PlayerSlot; bool met = false; var had = new byte[8]; int waves = 0;
        int ticks = (int)(minutes * 60 * 18.2);
        for (int k = 0; k < ticks; k++)
        {
            if (k == 0) b.SetLongPeace(System.Environment.GetEnvironmentVariable("PEACE_LONG") == "1"); b.Advance(1 / 18.2); double now = b.Elapsed / 60;
            if (!met && now >= meet) { met = true; foreach (int s in b.AiSlots) if (s != me) b.MeetForTest(s); }
            foreach (int s in b.AiSlots) if (s != me && s < 8 && b.Diplomacy.Relations[s, me] is var r && r != had[s]) { had[s] = r; GD.Print($"PEACE map {map} level {level} at {now:0.0}: slot {s} relation {r}, strength {Power(b, s)} against {Power(b, me)}"); }
            if (b.WavesLaunched != waves) { waves = b.WavesLaunched; GD.Print($"PEACE map {map} level {level} at {now:0.0}: wave {waves}"); }
        }
        GD.Print($"PEACE map {map} level {level} end: {string.Join(", ", b.AiSlots.Select(s => $"slot {s} strength {Power(b, s)} relation {b.Diplomacy.Relations[s, me]}"))}, player {b.Actors.Count(a => a.Alive && a.Record[3] == me)} objects {b.Outcome}");
    }
    /// <summary>Map 1: a neighbour with the thresholds of a war (+35h, +3Dh and +41h of his character) already passed, as in the late game, who has met the player, with so many soldiers of the player before his castle and so many of his own.</summary>
    private Skirmish PeaceBattle(bool calm, int guests, int guards, out int he)
    {
        var b = StrongBattle(1, 1); b.SetLongPeace(calm); he = b.Rules.EnemySlot; int slot = he, team = b.Actors.First(a => a.Record[3] == slot).Team; Steps(b, 40); b.MeetForTest(slot); foreach (int at in new[] { 0x35, 0x3d, 0x41 }) System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(b.AiBlockForTest(slot).AsSpan(at), 1000);
        Crowd(b, slot, guests, 0); Crowd(b, slot, guards, team); Steps(b, 2); return b;
    }
    private static void Crowd(Skirmish b, int slot, int men, int team)
    {
        var yard = b.Actors.First(a => a.Alive && a.Index02 == 2 && a.Record[3] == slot).Cell; int left = men;
        for (int r = 6; r < 22 && left > 0; r++) for (int y = -r; y <= r && left > 0; y++) for (int x = -r; x <= r && left > 0; x++)
        {
            if (Math.Max(Math.Abs(x), Math.Abs(y)) != r) continue; var cell = yard + new Vector2I(x, y); var probe = b.Hero;
            if (cell.X < 2 || cell.Y < 2 || cell.X >= b.Map.Width - 2 || cell.Y >= b.Map.Height - 2 || !b.CanStand(probe, cell)) continue;
            b.SpawnForTest(0, cell, team); left--;
        }
    }
    private static void Steps(Skirmish b, int updates, Func<bool>? until = null) { for (int k = 0; k < updates && until?.Invoke() != true; k++) b.Advance(1 / b.Rules.TicksPerSecond); }
    private void PeaceRules()
    {
        const int Long = 2200; string Say(Skirmish b, int slot) => $"relation {b.Diplomacy.Relations[slot, b.Rules.PlayerSlot]}, armies {b.Compare((byte)slot)}, strength {Power(b, slot)} at {b.Elapsed:0}";
        bool War(Skirmish b, int slot) => b.Diplomacy.AtWar(slot, b.Rules.PlayerSlot);
        // The original way: troops on his land are enough.
        using (var b = PeaceBattle(false, 14, 0, out int he)) { Steps(b, Long, () => War(b, he)); Check(War(b, he), $"Without the rule he goes to war with an army at his castle ({Say(b, he)})"); }
        // The young peace holds even with a strong army, the old one until he is sure.
        using (var b = PeaceBattle(true, 14, 45, out int he))
        {
            Check(b.PeaceTime == 1800 && b.PeaceSinceForTest(he) > 0, $"Half an hour on the first map ({b.PeaceTime})"); var (own, foe) = b.Compare((byte)he); Check(own > foe * Skirmish.SureVictory, $"He is stronger ({own} against {foe})");
            Steps(b, Long); Check(!War(b, he), $"The young peace holds ({Say(b, he)})"); string twin = ImageTwin(b); Check(twin == "", $"The world of a save goes on in the same way ({twin})");
            b.AgePeaceForTest(he, 1800); Steps(b, Long, () => War(b, he)); Check(War(b, he), $"After it a strong neighbour goes to war ({Say(b, he)})");
            Steps(b, 4); Check(b.PeaceSinceForTest(he) == 0, "The war ends the count of the peace");
        }
        using (var b = PeaceBattle(true, 14, 0, out int he))
        {
            b.AgePeaceForTest(he, 5000); Steps(b, Long); Check(!War(b, he), $"A weak neighbour keeps the peace while the army stands at his castle ({Say(b, he)})");
            var before = b.Compare((byte)he); var tower = b.SpawnForTest(13, b.PlayerCastle.Cell + new Vector2I(12, 0), 0); tower.ConstructionRemaining = 0; var after = b.Compare((byte)he); Check(after.Foe > before.Foe && after.Own == before.Own, $"The towers of the player count ({before} -> {after})");
            tower.Health = 0; b.SetUpgradeForTest(b.Rules.PlayerSlot, UpgradeKind.FootAttack, 3); Check(b.Compare((byte)he).Foe > before.Foe, "and his smithy");
        }
        // The tribute: the neighbour pays (4) and the player is his patron (5).
        foreach (var (calm, guards, refuses) in new[] { (false, 0, true), (true, 0, false), (true, 45, true) })
            using (var b = PeaceBattle(calm, 14, guards, out int he))
            {
                int me = b.Rules.PlayerSlot; b.Diplomacy.Relations[he, me] = 4; b.Diplomacy.Relations[me, he] = 5; b.AgePeaceForTest(he, 5000);
                Steps(b, Long, () => b.Diplomacy.Relations[he, me] != 4); Check(b.Diplomacy.Relations[he, me] != 4 == refuses, $"He {(refuses ? "stops paying" : "pays on")} (rule {calm}, guards {guards}: {Say(b, he)})");
            }
        // The wars of the others (EF3F): the patron of his enemy is left alone by a weak neighbour.
        foreach (bool calm in new[] { false, true })
            using (var b = PeaceBattle(calm, 14, 0, out int he))
            {
                int me = b.Rules.PlayerSlot, third = 4; b.Diplomacy.Relations[third, me] = 4; b.Diplomacy.Relations[me, third] = 5; b.AgePeaceForTest(he, 5000);
                b.WarForTest(he, third); Check(b.Diplomacy.AtWar(he, third) && War(b, he) == !calm, $"The war with a people that pays the player {(calm ? "leaves him out" : "draws him in")} ({Say(b, he)})");
            }
        // The journal repeats it.
        foreach (bool image in new[] { true, false })
            using (var b = StrongBattle(1, 1)) { b.Recording = true; b.SetLongPeace(true); Steps(b, 60); var kept = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "peace", image: image)); Check(kept.LongPeace && kept.UpdatesRun == b.UpdatesRun, $"The save keeps it (image {image}: {kept.LongPeace}, {kept.UpdatesRun} of {b.UpdatesRun})"); kept.Dispose(); }
    }
    private void RemakePeaceChecks()
    {
        string Env(string name, string other) => System.Environment.GetEnvironmentVariable(name) is { Length: > 0 } v ? v : other; int before = MapAssets.Current;
        if (Env("PEACE_MAP", "") == "") { PeaceRules(); return; }
        var c = System.Globalization.CultureInfo.InvariantCulture;
        try { PeaceMeasure(int.Parse(Env("PEACE_MAP", "1")), int.Parse(Env("PEACE_LEVEL", "1")), double.Parse(Env("PEACE_MINUTES", "40"), c), double.Parse(Env("PEACE_MEET", "2"), c)); }
        finally { MapAssets.Current = before; }
    }
}
