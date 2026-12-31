using System.Buffers.Binary;
using Godot;
namespace Northwind;

/// <summary>NOT the original (docs/remake.md, «Выживание волнами», asked for by the user, 30.12; an order of the journal, off in the port). Waves of the horde (its army ARMY__01, the participant
/// <see cref="SkirmishRules.HordeSlot"/>, at war with the player from the first wave on) come from a side of the map to the player's castle. Every wave is larger and stronger than the one before; the score is the waves
/// lived through. The numbers are Claude's and wait for the user.</summary>
public sealed partial class Skirmish
{
    /// <summary>Seconds to the first wave and between the waves; men in the first wave, how many times more in each next one, the most in one wave.</summary>
    public const double SurvivalFirstWave = 180, WaveGap = 60;   // the user, 30.12: a wave every minute
    public const int WaveStart = 4, WaveMost = 200;   // the user, 30.12: half again larger each time, at most 200
    public const double WaveGrowth = 1.5;
    /// <summary>The kinds of the horde (ARMY__01) and the wave from which each comes: the swordsman and the archer, then the horseman, the moor and the fire-raiser. No «Закованный воин» (20): a captive of 34 bytes, no soldier. No «Заговоренный» (19): his item +31 is 0, which nobody owns, so E69 raises him again after every death (SkirmishCaptives).</summary>
    public static readonly (int Template, int From)[] WaveKinds = [(0, 1), (1, 1), (7, 3), (5, 5), (12, 5)];
    private const int RaiderLookUpdates = 64;
    [ImageDefault] private int _wave;
    [ImageDefault] private double _nextWave;
    [ImageDefault] private List<uint>? _raiders;
    [ImageDefault] private int _raidersSent;
    [ImageDefault] private long _raiderLook;
    /// <summary>The survival is on (the order «Survival» of the journal, given once at the start of a new game).</summary>
    [field: ImageDefault] public bool Survival { get; private set; }
    public void TakeSurvival() { if (Survival) return; LogOrder("Survival", null); Survival = true; TakeBigPools(); TakeLongRoutes(); }   // G193, G194
    /// <summary>The neighbours are off in the survival (the user, 30.12: «Выключить соседей»): no turn of their AI, no camps of the horde, so no war, no march and no demand of theirs.
    /// Their men and buildings stay where they are; the waves are led by <see cref="LeadRaiders"/>.</summary>
    private bool NeighbourAsleep(int slot) => Survival && slot != Rules.PlayerSlot && !IsFaunaSlot(slot);
    /// <summary>The number of the last wave (0 before the first).</summary>
    public int Wave => _wave;
    /// <summary>Seconds to the next wave.</summary>
    public double NextWaveIn => !Survival ? 0 : Math.Max(0, (_nextWave == 0 ? SurvivalFirstWave : _nextWave) - Elapsed);
    /// <summary>The waves lived through: every wave before the last, and the last too once none of its men is alive.</summary>
    public int WavesHeld => _wave == 0 ? 0 : RaidersAlive == 0 ? _wave : _wave - 1;
    public int RaidersAlive => _raiders?.Count(id => Find(id) is { Alive: true }) ?? 0;
    public int RaidersSlain => _raidersSent - RaidersAlive;
    public static int WaveSize(int wave) => (int)Math.Min(WaveMost, Math.Round(WaveStart * Math.Pow(WaveGrowth, Math.Min(wave - 1, 30)), MidpointRounding.AwayFromZero));
    private int RaiderSlot => Rules.HordeSlot >= 0 ? Rules.HordeSlot : Rules.EnemySlot;

    private void StepSurvival()
    {
        if (!Survival || Outcome != "" || !HasPlayer || RaiderSlot < 0 || RaiderSlot >= Diplomacy.Count) return;
        if (_nextWave == 0) _nextWave = SurvivalFirstWave;
        if (_wave > 0 && !NoDefeat && !Rules.TestMode)
        {
            bool hasCastle = false;
            if (FastTick)   // G196: check only structures instead of scanning thousands of units
            {
                var structs = StaticStructures();
                for (int i = 0; i < structs.Count; i++) { var a = structs[i]; if (a.Team == 0 && a.Alive && a.Source.TemplateName == "Замок") { hasCastle = true; break; } }
            }
            else hasCastle = Actors.Any(a => a.Team == 0 && a.Alive && a.Source.TemplateName == "Замок");
            if (!hasCastle) { Outcome = $"Поражение — замок пал. Отбито волн: {WavesHeld}"; return; }
        }
        if (Elapsed >= _nextWave) { _wave++; _nextWave = Elapsed + WaveGap; SendWave(_wave); }
        if (UpdatesRun / RaiderLookUpdates > _raiderLook) { _raiderLook = UpdatesRun / RaiderLookUpdates; LeadRaiders(); }
    }
    /// <summary>For the checks: the next wave comes now.</summary>
    internal void CallWaveForTest() => _nextWave = Math.Max(Elapsed, 1e-6);
    private static uint Mix(int a, int b) { uint h = unchecked((uint)a * 0x9E3779B9u ^ (uint)b * 0x85EBCA6Bu); h ^= h >> 15; h = unchecked(h * 0xC2B2AE35u); return h ^ h >> 13; }
    /// <summary>Where the wave gathers: a free cell two cells inside a side of the map, the sides in turn, at least a third of the map away from the castle.</summary>
    private Vector2I? WaveGate(int wave, SkirmishActor probe)
    {
        var home = PlayerCastle.Cell; int w = Map.Width, h = Map.Height, far = Math.Min(w, h) / 3;
        for (int turn = 0; turn < 4; turn++)
        {
            int side = (wave + turn) % 4; int length = side % 2 == 0 ? w : h;
            var cells = Enumerable.Range(3, Math.Max(0, length - 6)).Select(k => side switch { 0 => new Vector2I(k, 2), 1 => new Vector2I(w - 3, k), 2 => new Vector2I(k, h - 3), _ => new Vector2I(2, k) })
                .Where(c => Apart(c, home) >= far && CanStand(probe, c)).OrderBy(c => Mix(wave, c.X * 256 + c.Y)).ToList();
            if (cells.Count > 0) return cells[0];
        }
        return null;
    }
    private void SendWave(int wave)
    {
        byte slot = (byte)RaiderSlot, me = (byte)Rules.PlayerSlot;
        if (!Diplomacy.AtWar(slot, me)) { Diplomacy.Time = WorldTime; _diplomacyRules.Send(Diplomacy, 5, slot, me, slot, 0); SyncParticipants(); }
        var kinds = WaveKinds.Where(k => wave >= k.From).Select(k => k.Template).ToArray(); int size = WaveSize(wave); _raiders ??= [];
        var probe = Hero.Alive ? Hero : Actors.FirstOrDefault(a => a.Alive && !a.Structure) ?? PlayerCastle;
        if (WaveGate(wave, probe) is not { } gate) return;
        var free = new List<Vector2I>(); int room = 3 * size;
        // Every other cell (a chessboard): a crowd packed close at the edge of the map could not find a way out of itself.
        for (int ring = 0; ring <= 30 && free.Count < room; ring++)
            for (int dy = -ring; dy <= ring && free.Count < room; dy++)
                for (int dx = -ring; dx <= ring && free.Count < room; dx++)
                    if (Math.Max(Math.Abs(dx), Math.Abs(dy)) == ring && gate + new Vector2I(dx, dy) is var c && Inside(c) && ((c.X + c.Y) & 1) == ((gate.X + gate.Y) & 1) && CanStand(probe, c) && Empty(c)) free.Add(c);
        var taken = new bool[free.Count]; int placed = 0; var reach = LongRoutes ? new Dictionary<int, bool[]>() : null;   // G194
        for (int k = 0; placed < size && k < 2 * size; k++)
        {
            int template = kinds[(int)(Mix(wave, k) % (uint)kinds.Length)]; if (free.Count == 0) break;
            var man = NewEconomyActor(template, free[0], false, true, TeamOfSlot(slot), HordeFile, slot); if (man.PoolRecord < 0) break;   // the 64 KB of objects of the owner are full
            // Each kind on its own ground: a horseman may not stand in a forest or an isolated clearing cut off from the castle (G194).
            bool[]? ok = null; if (reach != null && !reach.TryGetValue(template, out ok)) reach[template] = ok = StaticReachable(man, PlayerCastle.Cell);
            int at = Enumerable.Range(0, free.Count).FirstOrDefault(n => !taken[n] && (ok == null || ok[free[n].Y * Map.Width + free[n].X]) && CanStand(man, free[n]), -1);
            if (at < 0) { DetachFromPool(man); continue; }
            taken[at] = true; placed++; var cell = free[at]; uint x = (uint)(cell.X * 32 + 16), y = (uint)(cell.Y * 32 + 16);
            BinaryPrimitives.WriteUInt32LittleEndian(man.Record.AsSpan(4), x); BinaryPrimitives.WriteUInt32LittleEndian(man.Record.AsSpan(8), y); man.Source.RawX = x; man.Source.RawY = y;
            Face(man, (byte)(Mix(k, wave) & 7)); man.Route.Attach(_routes, man.Record); Actors.Add(man); _chainChanged = true;
            Occupancy.WriteFootprint(man.Parameters[3], man.Parameters[4], man.Record[0x0d], x, y, man.Id);
            _raiders.Add(man.Id); _raidersSent++;
        }
        WaveCame?.Invoke(wave, gate); LeadRaiders();
    }
    /// <summary>For the alerts: a wave has come, where it gathers.</summary>
    [ImageDefault] internal Action<int, Vector2I>? WaveCame;
    /// <summary>How near the castle a man of a wave is sent on foot before he is told to attack it: the attack order of the brain gives up a target far away.</summary>
    private const int RaidReach = 8;
    /// <summary>The men of the waves who stand idle (no order in +14) walk to the castle (order 48h, as «Двигаться»), or the nearest building of the player when it has fallen, and attack it from near (order 50h, as «Атаковать»).
    /// A man busy with an order of his own, a fight on the way included, is left to it.</summary>
    private void LeadRaiders()
    {
        if (_raiders == null) return; _raiders.RemoveAll(id => Find(id) is not { Alive: true });
        if (FastTick)   // G196: zero-LINQ home lookup, per-(aim,template,layer,owner) 81-cell standability cache, and stackalloc top-K selection
        {
            var homesFast = new List<SkirmishActor>();
            var structs = StaticStructures();
            for (int i = 0; i < structs.Count; i++)
            {
                var a = structs[i];
                if (a.Alive && a.Structure && !a.Removed && a.Team == 0 && a.ConstructionRemaining <= 0) homesFast.Add(a);
            }
            if (homesFast.Count == 0) return;
            var homeCastle = PlayerCastle is { Alive: true } c && c.Team == 0 ? c : null;
            bool canCache = _burning == null && _bribes == null;
            Dictionary<(Vector2I Aim, string File, int Template, byte Tuned, int Layer, byte Owner), List<Vector2I>>? cellCache = null;
            List<Vector2I>? scratch = null;
            Span<(uint Key, Vector2I Cell)> top = stackalloc (uint, Vector2I)[5];
            int kf = 0;
            for (int ri = 0; ri < _raiders.Count; ri++)
            {
                uint id = _raiders[ri];
                if (Find(id) is not { } man || (man.Record[0x14] & 0xf8) != 0 || !BrainLed(man)) continue;
                SkirmishActor aim;
                if (homeCastle != null) aim = homeCastle;
                else
                {
                    aim = homesFast[0];
                    int bestD = Apart(aim.Cell, man.Cell);
                    for (int h = 1; h < homesFast.Count; h++)
                    {
                        var cand = homesFast[h];
                        int d = Apart(cand.Cell, man.Cell);
                        if (d < bestD || (d == bestD && cand.Id < aim.Id)) { aim = cand; bestD = d; }
                    }
                }
                int distToAim = Apart(man.Cell, aim.Cell);
                if (distToAim <= RaidReach)
                {
                    man.Goal = null; man.ResumeGoal = null; man.ReplanTimer = 0;
                    BinaryPrimitives.WriteUInt32LittleEndian(man.Record.AsSpan(0x1c), aim.Id); WriteOrder(man, 0x50);
                    continue;
                }
                int want = 1 + (kf++ % 5);
                List<Vector2I> valid;
                int footMax = Math.Max(man.Parameters[3], man.Parameters[4]);
                if (canCache && distToAim > RaidReach + footMax)
                {
                    cellCache ??= [];
                    var key = (aim.Cell, man.Source.TemplateFile, man.Source.TemplateIndex, man.Tuned, man.Record[0x0d] & 3, man.Record[3]);
                    if (!cellCache.TryGetValue(key, out valid!))
                    {
                        valid = new List<Vector2I>(81);
                        for (int n = 0; n < 81; n++)
                        {
                            var cand = new Vector2I(aim.Cell.X + 2 * (n % 9 - 4), aim.Cell.Y + 2 * (n / 9 - 4));
                            if (Inside(cand) && CanStand(man, cand)) valid.Add(cand);
                        }
                        cellCache[key] = valid;
                    }
                }
                else
                {
                    scratch ??= new List<Vector2I>(81);
                    scratch.Clear();
                    for (int n = 0; n < 81; n++)
                    {
                        var cand = new Vector2I(aim.Cell.X + 2 * (n % 9 - 4), aim.Cell.Y + 2 * (n / 9 - 4));
                        if (Inside(cand) && CanStand(man, cand)) scratch.Add(cand);
                    }
                    valid = scratch;
                }
                if (valid.Count == 0) continue;
                int topCount = 0;
                for (int j = 0; j < valid.Count; j++)
                {
                    var cand = valid[j];
                    uint mkey = Mix((int)id, cand.X * 256 + cand.Y);
                    if (topCount < want || mkey < top[topCount - 1].Key)
                    {
                        int pos = topCount < want ? topCount++ : topCount - 1;
                        while (pos > 0 && mkey < top[pos - 1].Key) { top[pos] = top[pos - 1]; pos--; }
                        top[pos] = (mkey, cand);
                    }
                }
                var near = top[topCount - 1].Cell;
                man.Target = 0; man.Goal = near; man.ResumeGoal = null; man.ReplanTimer = 0;
                man.Record[0x22] = (byte)near.X; man.Record[0x23] = (byte)near.Y; WriteOrder(man, 0x48);
            }
            return;
        }
        var homes = Actors.Where(a => a.Alive && a.Structure && !a.Removed && a.Team == 0 && a.ConstructionRemaining <= 0).ToList(); if (homes.Count == 0) return;
        int k = 0;
        foreach (uint id in _raiders)
        {
            if (Find(id) is not { } man || (man.Record[0x14] & 0xf8) != 0 || !BrainLed(man)) continue;
            var aim = PlayerCastle is { Alive: true } castle && castle.Team == 0 ? castle : homes.OrderBy(a => Apart(a.Cell, man.Cell)).ThenBy(a => a.Id).First();
            if (Apart(man.Cell, aim.Cell) <= RaidReach)
            {
                man.Goal = null; man.ResumeGoal = null; man.ReplanTimer = 0;
                BinaryPrimitives.WriteUInt32LittleEndian(man.Record.AsSpan(0x1c), aim.Id); WriteOrder(man, 0x50);
                continue;
            }
            var near = Enumerable.Range(0, 81).Select(n => aim.Cell + new Vector2I(n % 9 - 4, n / 9 - 4) * 1).Select(c => c + (c - aim.Cell)).Where(c => Inside(c) && CanStand(man, c))
                .OrderBy(c => Mix((int)id, c.X * 256 + c.Y)).Take(1 + k++ % 5).LastOrDefault(new Vector2I(-1, -1));
            if (near.X < 0) continue;
            man.Target = 0; man.Goal = near; man.ResumeGoal = null; man.ReplanTimer = 0;
            man.Record[0x22] = (byte)near.X; man.Record[0x23] = (byte)near.Y; WriteOrder(man, 0x48);
        }
    }
}
