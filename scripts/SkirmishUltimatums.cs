namespace Northwind;

/// <summary>NOT the original (docs/remake.md, «Ультиматумы игрока», asked for by the user, 29.12; off in the port): the player asks a neighbour at peace for gold, «плати или война». The neighbour answers in its own turn
/// after <see cref="AnswerTime"/> seconds: it pays when the player's army is far the stronger (<see cref="SureVictory"/>, as it sees the armies, <see cref="Compare"/>), or a little stronger and the gold is a small
/// part of its stores; otherwise it refuses and the player is at war with it. A part of <see cref="Treaties"/>, an order of the journal.</summary>
public sealed partial class Skirmish
{
    /// <summary>Chosen by Claude, they wait for the user: the time to answer, the rest before the next demand to the same people, the share of its gold it gives when the player is only a little stronger.</summary>
    public const double AnswerTime = 15, AskRest = 300;
    public const int SmallShare = 20;
    public static readonly uint[] Asks = [500, 1000, 2000, 5000];
    [ImageDefault] private double[]? _askedUntil;
    [ImageDefault] private uint[]? _askedGold;
    [ImageDefault] private double[]? _askedLast;
    /// <summary>For the alerts and the checks: the answers of each people, paid and refused.</summary>
    [ImageDefault] private int[]? _askPaid;
    [ImageDefault] private int[]? _askRefused;
    public int AskPaid(int slot) => _askPaid is { } a && slot >= 0 && slot < a.Length ? a[slot] : 0;
    public int AskRefused(int slot) => _askRefused is { } a && slot >= 0 && slot < a.Length ? a[slot] : 0;
    /// <summary>The demand of the player waiting for the answer of the people: the gold and the seconds left.</summary>
    public (uint Gold, double Left)? Asked(int slot) => _askedUntil is { } until && slot >= 0 && slot < until.Length && until[slot] > 0 ? (_askedGold![slot], Math.Max(0, until[slot] - Elapsed)) : null;
    /// <summary>Seconds before the player may ask the people again.</summary>
    public double AskWait(int slot) => _askedLast is { } last && slot >= 0 && slot < last.Length && last[slot] > 0 ? Math.Max(0, last[slot] + AskRest - Elapsed) : 0;
    /// <summary>Whether the people would pay now (for the checks and for nothing the player sees).</summary>
    internal bool WouldPay(int slot, uint gold)
    {
        if (slot < 0 || slot >= _aiBlocks.Length || AiResources(slot).Third < gold) return false;
        var (own, foe) = Compare((byte)slot); return foe >= own * SureVictory || foe >= own && gold * 100L <= (long)AiResources(slot).Third * SmallShare;
    }
    public bool Ultimatum(int slot, uint gold)
    {
        LogOrder("Ultimatum", null, slot, (int)gold);
        if (!Treaties || Paused || Outcome != "" || gold == 0 || !KnowsPlayer(slot) || Diplomacy.AtWar(Rules.PlayerSlot, slot) || _participants[slot][0] is not (1 or 2) || Asked(slot) != null || AskWait(slot) > 0) return false;
        _askedUntil ??= new double[32]; _askedGold ??= new uint[32]; _askedLast ??= new double[32];
        _askedUntil[slot] = Elapsed + AnswerTime; _askedGold[slot] = gold; _askedLast[slot] = Math.Max(Elapsed, 0.001); return true;
    }
    /// <summary>In the turn of the people (<see cref="TurnOf"/>): the answer, when its time has come.</summary>
    private void Answer(byte me)
    {
        if (_askedUntil is not { } until || me >= until.Length || until[me] == 0 || Elapsed < until[me]) return;
        uint gold = _askedGold![me]; until[me] = 0; _askedGold[me] = 0; _askPaid ??= new int[32]; _askRefused ??= new int[32];
        if (Diplomacy.AtWar(Rules.PlayerSlot, me)) return;   // the war came meanwhile
        if (WouldPay(me, gold))
        {
            var theirs = AiResources(me); SetAiResources(me, theirs with { Third = theirs.Third - gold }); var had = Resources; SetResources(had with { Third = had.Third + gold });
            Booked?.Invoke(new(LedgerKind.Tribute, Rules.PlayerSlot, 0, 0, gold, null, me)); Booked?.Invoke(new(LedgerKind.Trade, me, 0, 0, -gold, null, Rules.PlayerSlot)); _askPaid[me]++; return;
        }
        _askRefused[me]++; Diplomacy.Time = WorldTime; _diplomacyRules.Send(Diplomacy, 5, me, (byte)Rules.PlayerSlot, me, 0); SyncParticipants();
    }
}
