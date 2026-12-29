namespace Northwind;

/// <summary>NOT the original (docs/remake.md, «Неравные волны», asked for by the user, 29.12; off in the port). A people at war with the player that has lost half of its army since its strongest moment
/// does not send the next march at once: it rests <see cref="RestTime"/> seconds and gathers its strength again, but no longer than twice that. An order of the journal.</summary>
public sealed partial class Skirmish
{
    [field: ImageDefault] public bool UnevenWaves { get; private set; }
    public void TakeUnevenWaves() { if (UnevenWaves) return; LogOrder("UnevenWaves", null); UnevenWaves = true; }
    /// <summary>Chosen by Claude, they wait for the user: the rest, the share of the army that is a lost wave and the share it waits to have again.</summary>
    public const double RestTime = 300;
    public const int LostShare = 50, RegainShare = 80;
    /// <summary>A smaller army has no waves to count.</summary>
    public const uint LeastWave = 400;
    [ImageDefault] private uint[]? _waveTop;
    [ImageDefault] private uint[]? _restNeed;
    [ImageDefault] private double[]? _restFrom;
    /// <summary>For the checks and the alerts: how many waves each people has lost.</summary>
    [ImageDefault] private int[]? _wavesLost;
    public int WavesLost(int slot) => _wavesLost is { } w && slot >= 0 && slot < w.Length ? w[slot] : 0;
    public uint ArmyStrength(int slot) => slot >= 0 && slot < _aiBlocks.Length ? U32(_aiBlocks[slot], 0x19e9) : 0;

    private void WatchWaves(byte me)
    {
        if (!UnevenWaves || me == Rules.PlayerSlot || me >= 32 || me >= _aiBlocks.Length) return;
        _waveTop ??= new uint[32]; _restNeed ??= new uint[32]; _restFrom ??= new double[32]; _wavesLost ??= new int[32];
        uint army = ArmyStrength(me);
        if (!Diplomacy.AtWar(me, Rules.PlayerSlot)) { _waveTop[me] = army; return; }
        if (army > _waveTop[me]) _waveTop[me] = army;
        if (_waveTop[me] < LeastWave || army * 100L >= (long)_waveTop[me] * LostShare) return;
        _restNeed[me] = (uint)((long)_waveTop[me] * RegainShare / 100); _restFrom[me] = Math.Max(Elapsed, 0.001); _waveTop[me] = army; _wavesLost[me]++;
    }
    /// <summary>The people <paramref name="me"/> sends no march on <paramref name="them"/> now: the player, after a lost wave, while the rest lasts or the army is not gathered (up to twice the rest).</summary>
    internal bool Resting(byte me, byte them)
    {
        if (!UnevenWaves || them != Rules.PlayerSlot || _restFrom is not { } from || me >= from.Length || from[me] == 0) return false;
        double since = Elapsed - from[me];
        if (since < RestTime || since < 2 * RestTime && ArmyStrength(me) < _restNeed![me]) return true;
        from[me] = 0; return false;
    }
    public double RestLeft(int slot) => _restFrom is { } from && slot >= 0 && slot < from.Length && from[slot] > 0 ? Math.Max(0, from[slot] + RestTime - Elapsed) : 0;
}
