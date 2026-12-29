namespace Northwind;

/// <summary>NOT the original (docs/remake.md, «Ультиматумы, дары и покупка мира», asked for by the user, 29.12; off in the port). When the peace of <see cref="Hostile"/> is over, a neighbour first asks for gold
/// («плати или война»): paid, the peace begins anew; not paid in <see cref="DemandTime"/> seconds, the war comes. The player may also send a gift, which makes the peace longer, and buy the end of a war.
/// Orders of the journal, so they work in the maps begun before them and their saves repeat what was played.</summary>
public sealed partial class Skirmish
{
    [field: ImageDefault] public bool Treaties { get; private set; }
    public void TakeTreaties() { if (Treaties) return; LogOrder("Treaties", null); Treaties = true; }
    /// <summary>The numbers chosen by Claude (the user's example: 500 gold); they wait for the user.</summary>
    public const double DemandTime = 120, PresentSeconds = 60;
    public const uint DemandLeast = 500, DemandMost = 5000, PresentStep = 100, PeaceLeast = 500;
    [ImageDefault] private double[]? _demandUntil;
    [ImageDefault] private uint[]? _demandGold;
    /// <summary>The peoples (a bit each) whose demand the player let pass: they go to war.</summary>
    [ImageDefault] private uint _defied;

    /// <summary>The demand of the people now: the gold and the seconds left; null when it asks nothing.</summary>
    public (uint Gold, double Left)? Demand(int slot) => _demandUntil is { } until && slot >= 0 && slot < until.Length && until[slot] > 0 ? (_demandGold![slot], Math.Max(0, until[slot] - Elapsed)) : null;
    public IEnumerable<int> Demanding => Enumerable.Range(0, _demandUntil?.Length ?? 0).Where(s => _demandUntil![s] > 0);
    private static uint Round50(uint value) => (value + 25) / 50 * 50;
    private uint DemandOf() => Math.Clamp(Round50(Gold / 5), DemandLeast, DemandMost);

    /// <summary>Called by <see cref="Provoked"/> when the peace is over: false while the demand waits for the player, true when he let it pass.</summary>
    private bool Defies(byte me)
    {
        if ((_defied & 1u << me) != 0) return true;
        _demandUntil ??= new double[32]; _demandGold ??= new uint[32];
        if (_demandUntil[me] == 0) { _demandUntil[me] = Elapsed + DemandTime; _demandGold[me] = DemandOf(); return false; }
        if (Elapsed < _demandUntil[me]) return false;
        _demandUntil[me] = 0; _demandGold[me] = 0; _defied |= 1u << me; return true;
    }
    /// <summary>From <see cref="WatchPeace"/>: a war or a new peace ends the demand and the refusal.</summary>
    private void ForgetDemand(byte me)
    {
        if (me >= 32) return; _defied &= ~(1u << me);
        if (_demandUntil != null) { _demandUntil[me] = 0; _demandGold![me] = 0; }
    }

    private bool KnowsPlayer(int slot) => slot >= 0 && slot < Diplomacy.Count && slot != Rules.PlayerSlot && (Diplomacy.Relations[Rules.PlayerSlot, slot] | Diplomacy.Relations[slot, Rules.PlayerSlot]) != 0;
    private void PayTo(int slot, uint gold)
    {
        var had = Resources; SetResources(had with { Third = had.Third - gold }); var theirs = AiResources(slot); SetAiResources(slot, theirs with { Third = theirs.Third + gold });
        Booked?.Invoke(new(LedgerKind.Trade, Rules.PlayerSlot, 0, 0, -gold, null, slot)); Booked?.Invoke(new(LedgerKind.Tribute, slot, 0, 0, gold, null, Rules.PlayerSlot));
    }
    /// <summary>The demand is paid: the peace with the people begins anew.</summary>
    public bool PayDemand(int slot)
    {
        LogOrder("PayDemand", null, slot);
        if (!Treaties || Paused || Outcome != "" || Demand(slot) is not { } demand || Gold < demand.Gold) return false;
        PayTo(slot, demand.Gold); ForgetDemand((byte)slot); if (_peaceSince != null && _peaceSince[slot] != 0) _peaceSince[slot] = Math.Max(Elapsed, 0.001); return true;
    }
    /// <summary>What a gift of <paramref name="gold"/> adds to the peace, in seconds.</summary>
    public static double PresentPeace(uint gold) => gold / PresentStep * PresentSeconds;
    /// <summary>Seconds of peace left with the people (null: it does not count them, or it is at war).</summary>
    public double? PeaceLeft(int slot) => !LongPeace || _peaceSince is not { } since || slot < 0 || slot >= since.Length || since[slot] == 0 ? null : Math.Max(0, since[slot] + PeaceTime - Elapsed);
    /// <summary>A gift at peace: the gold goes over, and the peace lasts <see cref="PresentPeace"/> longer, up to twice its usual length ahead. A gift as large as the demand pays it.</summary>
    public bool Present(int slot, uint gold)
    {
        LogOrder("Present", null, slot, (int)gold);
        if (!Treaties || Paused || Outcome != "" || gold == 0 || Gold < gold || !KnowsPlayer(slot) || Diplomacy.AtWar(Rules.PlayerSlot, slot)) return false;
        if (Demand(slot) is { } demand && gold >= demand.Gold) return PayDemand(slot);
        PayTo(slot, gold);
        if (_peaceSince != null && _peaceSince[slot] != 0) _peaceSince[slot] = Math.Min(_peaceSince[slot] + PresentPeace(gold), Elapsed + PeaceTime);
        return true;
    }
    /// <summary>The price of the end of the war: <see cref="PeaceLeast"/> gold, or a tenth of the strength of the people's army if that is more.</summary>
    public uint PeacePrice(int slot) => slot < 0 || slot >= _aiBlocks.Length ? 0 : Math.Max(PeaceLeast, Round50(U32(_aiBlocks[slot], 0x19e9) / 10));
    /// <summary>The war with the people ends for gold (F12B, the peace of the original); then the peace goes as after any other.</summary>
    public bool BuyPeace(int slot)
    {
        LogOrder("BuyPeace", null, slot);
        if (!Treaties || Paused || Outcome != "" || !KnowsPlayer(slot) || !Diplomacy.AtWar(Rules.PlayerSlot, slot) || _participants[slot][0] is not (1 or 2)) return false;
        uint price = PeacePrice(slot); if (Gold < price) return false;
        PayTo(slot, price); OriginalQuestRules.Peace(ItemWorldForQuest, (byte)slot, (byte)Rules.PlayerSlot); SyncParticipants(); ForgetDemand((byte)slot); if (_peaceSince != null) _peaceSince[slot] = Math.Max(Elapsed, 0.001); return true;
    }
}
