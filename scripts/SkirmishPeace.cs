using System.Buffers.Binary;

namespace Northwind;

/// <summary>The careful neighbours of the remake (NOT the original's, asked for by the user, 27.12; off in the port, docs/remake.md, «Мир с соседями»). In the original a settlement goes to war as soon as its wealth is large enough
/// and somebody's troops stand on its land, and stops paying tribute by its wealth alone. Here, before it starts a war with the player or refuses him the tribute, it lives in peace for a while and then compares the armies.
/// The wars of the scenario, the wars of the player's own making and those between the other peoples stay as they were.</summary>
public sealed partial class Skirmish
{
    /// <summary>An order of the journal and not a rule, like <see cref="SlowMood"/>: it also works in the maps begun before it, and their saves repeat what was played.</summary>
    [field: ImageDefault] public bool LongPeace { get; private set; }
    public void SetLongPeace(bool on)
    {
        if (LongPeace == on) return; LogOrder("LongPeace", null, on ? 1 : 0); LongPeace = on; _diplomacyRules.Refuses = on ? StaysOut : null;
        if (!on) _peaceSince = null;
    }
    /// <summary>Since when (<see cref="Elapsed"/>) every people is at peace with the player: from the acquaintance, the peace or the first tribute; 0 while it does not know him or is at war with him.</summary>
    [ImageDefault] private double[]? _peaceSince;
    /// <summary>The shortest peace in seconds: half an hour on the first map of the campaign, 12 minutes on the last ones.</summary>
    public double PeaceTime => 60 * (32 - 2 * Math.Max(1, MapLevel));
    /// <summary>For the checks: the peace with the people has lasted so many seconds more.</summary>
    internal void AgePeaceForTest(int slot, double seconds) { if (_peaceSince != null && _peaceSince[slot] != 0) _peaceSince[slot] -= seconds; }
    internal double PeaceSinceForTest(int slot) => _peaceSince?[slot] ?? 0;
    /// <summary>For the checks: the settlement meets the player as if its scout had seen him.</summary>
    internal void MeetForTest(int slot) { Diplomacy.Time = WorldTime; _diplomacyRules.Send(Diplomacy, 3, (byte)slot, (byte)slot, (byte)Rules.PlayerSlot, (uint)Rules.PlayerSlot << 16); SyncParticipants(); }
    internal void WarForTest(int slot, int other) { Diplomacy.Time = WorldTime; _diplomacyRules.Send(Diplomacy, 5, (byte)other, (byte)slot, (byte)other, 0); SyncParticipants(); }
    /// <summary>How much stronger than the player a people must be to be sure of the victory.</summary>
    public const double SureVictory = 1.3;
    /// <summary>The troops that stand on the land of the people already strike first and count for more.</summary>
    private const double AtTheGates = 1.5;

    private void WatchPeace(byte me)
    {
        if (!LongPeace || me == Rules.PlayerSlot || me >= Diplomacy.Count) return;
        byte relation = _participants[me][0xb9 + Rules.PlayerSlot];
        if (relation is 0 or 2) { if (_peaceSince != null) _peaceSince[me] = 0; ForgetDemand(me); return; }
        _peaceSince ??= new double[32];
        if (_peaceSince[me] == 0) _peaceSince[me] = Math.Max(Elapsed, 0.001);
    }

    /// <summary>The people <paramref name="me"/> may not start a war with <paramref name="them"/> or refuse the tribute now: <paramref name="them"/> is the player, and the peace is young or his army is too strong.</summary>
    internal bool Restrained(byte me, byte them)
    {
        if (!LongPeace || them != Rules.PlayerSlot || me == them || me >= Diplomacy.Count) return false;
        double since = _peaceSince?[me] ?? 0;
        if (since == 0 || Elapsed - since < PeaceTime) return true;
        if (Hostile) return false;
        var (own, foe) = Compare(me); return own < foe * SureVictory;
    }

    /// <summary>NOT the original (docs/remake.md, «Мир с соседями», asked for by the user, 28.12: Илья never came). The settlements and the horde go to war with the player when the peace is over, whether his troops stand on their land or not
    /// and however strong he is. An order of the journal, so it works in the maps begun before it.</summary>
    [field: ImageDefault] public bool Hostile { get; private set; }
    public void TakeHostile() { if (Hostile) return; LogOrder("Hostile", null); Hostile = true; }
    /// <summary>The people <paramref name="me"/> plans a war on <paramref name="them"/> without a reason of the original (2323A: troops on its land, a common border, losses): <paramref name="them"/> is the player, and the peace is over.</summary>
    internal bool Provoked(byte me, byte them)
    {
        if (!Hostile || them != Rules.PlayerSlot || me == them || me >= Diplomacy.Count || _participants[me][0] is not (1 or 2)) return false;
        if (NoPeeking && !KnowsHome(me)) return false;   // NOT the original (NoPeeking): it does not know where to go
        if (LongPeace) { double since = _peaceSince?[me] ?? 0; if (since == 0 || Elapsed - since < PeaceTime) return false; }
        return !Treaties || Defies(me);   // NOT the original (Treaties): first the demand of gold
    }

    /// <summary>A war of others draws nobody against the player who would not start one himself (EF3F).</summary>
    private bool StaysOut(byte me, byte them) => Restrained(me, them) && !Diplomacy.AtWar(me, them);

    /// <summary>The armies as the people <paramref name="me"/> sees them. Its own: the soldiers and, against those who stand on its land, its towers there. The player's: all his soldiers and towers, on its land for one and a half.</summary>
    internal (double Own, double Foe) Compare(byte me)
    {
        double own = 0, foe = 0, home = 0, guests = 0; var ai = _aiBlocks[me];
        foreach (var a in Actors)
        {
            if (!a.Alive || a.Turncoat || a.Record[3] != me && a.Record[3] != Rules.PlayerSlot || a.Structure && a.ConstructionRemaining > 0) continue;
            double might = Might(a); if (might == 0) continue;
            bool here = a.Cell.X >= ai[0x63] && a.Cell.X <= ai[0x65] && a.Cell.Y >= ai[0x64] && a.Cell.Y <= ai[0x66];
            if (a.Record[3] != me) { foe += here ? might * AtTheGates : might; if (here) guests += might * AtTheGates; }
            else if (!a.Structure) own += might;
            else if (here) home += might;
        }
        return (own + Math.Min(home, guests), foe);
    }

    /// <summary>What a soldier or a tower is worth in a battle: its strength of the original (DAT[76]: 20 of a militiaman, 40 of a tower, 60 of a catapult) by its health, with the improvements of the smithy.</summary>
    private double Might(SkirmishActor a)
    {
        double might = a.Parameters[0x76]; if (might == 0 || a.Worker) return 0;
        if (a.Structure) return might * (a.TowerKind == TowerKind.Plain ? 1 : 1.5) * (1 + 0.15 * a.Grade);
        might *= Math.Min(1, a.Health / (double)a.MaxHealth);
        if (BranchOf(a) is not { } branch) return might;
        return might * (1 + AttackStep / 100.0 * UpgradeLevel(a.Record[3], (UpgradeKind)((int)UpgradeKind.ArchersAttack + (int)branch))) * (1 + ArmourStep / 100.0 * UpgradeLevel(a.Record[3], (UpgradeKind)((int)UpgradeKind.ArchersArmour + (int)branch)));
    }
}
