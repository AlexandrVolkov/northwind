using Godot;
namespace Northwind;

/// <summary>One march warning emitted by <see cref="Skirmish.WatchMarches"/>: a known AI settlement or horde started gathering troops or marching against the player.</summary>
public sealed class MarchNotice
{
    public int Id, Slot;
    public Vector2 At;
    public bool Going;
}

/// <summary>A live minimap threat mark for a known AI settlement or horde preparing or marching against the player.</summary>
public readonly record struct MarchMark(int Slot, Vector2I Cell, bool Going);

/// <summary>What the player can visibly know about a met neighbour (docs/remake.md, G190): relation, remaining peace term and whether a campaign or march is underway.</summary>
public readonly record struct NeighbourInfo(int Slot, string Name, int RelationKind, string RelationText, double? PeaceLeft, bool Warlike, bool HostileRule, byte MarchState, string Direction, Vector2 At);

/// <summary>NOT the original (docs/remake.md, G190; off in the port): warns the player once per campaign when a known AI settlement or horde gathers troops or marches against them, and exposes visible neighbour status for the panel.
/// Enabled via a journal order so saves and maps begun earlier work the same way.</summary>
public sealed partial class Skirmish
{
    /// <summary>How often <see cref="WatchMarches"/> inspects AI plans and waves in object updates (~0.9 s; выбрано Gemini, ждёт решения пользователя).</summary>
    public const int MarchLookUpdates = 16;
    /// <summary>How long the march marker remains visible on the minimap after the latest active sighting, in seconds (выбрано Gemini, ждёт решения пользователя).</summary>
    public const double MarchMarkSeconds = 45;
    /// <summary>Minimum quiet interval after a campaign or wave ends before the same neighbour can emit a new warning, in seconds (выбрано Gemini, ждёт решения пользователя).</summary>
    public const double MarchRepeatSeconds = 90;
    /// <summary>Maximum number of recent notices retained in <see cref="MarchQueue"/> (выбрано Gemini, ждёт решения пользователя).</summary>
    public const int MarchQueueCap = 16;

    [field: ImageDefault] public bool MarchAlerts { get; private set; }
    public void TakeMarchAlerts() { if (MarchAlerts) return; LogOrder("MarchAlerts", null); MarchAlerts = true; _marchTicks = 0; }

    [ImageDefault] private long _marchTicks;
    [ImageDefault] private byte[]? _marchState;
    [ImageDefault] private byte[]? _marchWave;
    [ImageDefault] private double[]? _marchCooldown;
    [ImageDefault] private double[]? _marchMarkUntil;
    [ImageDefault] private Vector2[]? _marchAt;
    [field: ImageDefault] public int MarchWarnCount { get; private set; }
    [field: ImageDefault(Empty = true)] internal List<MarchNotice> MarchQueue { get; } = [];

    /// <summary>CP866 participant name from the scenario table (same rule as Chronicle.NameOf).</summary>
    public string ParticipantName(int slot)
    {
        if (slot < 0 || slot >= ParticipantCount) return $"Народ {slot}";
        System.Text.Encoding.RegisterProvider(System.Text.CodePagesEncodingProvider.Instance);
        var raw = ParticipantRecord(slot).Slice(0xa4, 20).ToArray();
        int end = Array.IndexOf(raw, (byte)0xff);
        string name = System.Text.Encoding.GetEncoding(866).GetString(raw, 0, end < 0 ? raw.Length : end).Trim('\0', '\u00a0', ' ');
        return name.Length > 0 ? name : $"Народ {slot}";
    }

    /// <summary>True when the player has met <paramref name="slot"/>; excludes the player itself and nameless beasts at slot 7 (never reveals unmet neighbours).</summary>
    public bool KnowsNeighbour(int slot)
    {
        int me = Rules.PlayerSlot;
        if (slot < 0 || slot == me || slot >= ParticipantCount || slot >= Diplomacy.Count) return false;
        if (IsFaunaSlot(slot) && ParticipantName(slot) == $"Народ {slot}") return false;   // the beasts (slot 8 on the map 5)
        return (Diplomacy.Relations[me, slot] | Diplomacy.Relations[slot, me]) != 0;
    }

    /// <summary>True for AI settlements (ARMY__02) and hordes (ARMY__01) that can plan military campaigns against the player.</summary>
    public bool IsWarlikeNeighbour(int slot) => slot >= 0 && slot != Rules.PlayerSlot && slot < ParticipantCount && slot < Diplomacy.Count && _participants[slot][0] is 1 or 2;

    /// <summary>Remaining seconds of <see cref="PeaceTime"/> for a known warlike neighbour not currently at war, or null if not applicable.</summary>
    public double? PeaceRemaining(int slot)
    {
        if (!LongPeace || !KnowsNeighbour(slot) || !IsWarlikeNeighbour(slot)) return null;
        if (Diplomacy.AtWar(Rules.PlayerSlot, slot)) return null;
        double since = _peaceSince != null && slot < _peaceSince.Length ? _peaceSince[slot] : 0;
        return since == 0 ? PeaceTime : Math.Max(0, PeaceTime - (Elapsed - since));
    }

    /// <summary>Relation between the player and <paramref name="slot"/>: 0 war, 1 peace, 2 alliance, 3 player pays tribute, 4 neighbour pays tribute.</summary>
    public (int Kind, string Text) NeighbourRelation(int slot)
    {
        int me = Rules.PlayerSlot;
        if (Diplomacy.AtWar(me, slot)) return (0, "Война");
        return Diplomacy.Relations[me, slot] switch { 3 => (2, "Союз"), 4 => (3, "Вы платите дань"), 5 => (4, "Платит вам дань"), _ => (1, "Мир") };
    }

    private bool HasDetachedWave(int slot)
    {
        int me = Rules.PlayerSlot;
        return Diplomacy.AtWar(slot, me) && Actors.Any(a => a is { Alive: true, Structure: false, Worker: false, Detached: true, Hunting: 0 } && a.Record[3] == slot && Loyal(a));
    }

    /// <summary>Current campaign state of <paramref name="slot"/> against the player: 0 calm, 1 gathering (plan Campaign / request 5), 2 marching (plan March / request 7 / detached war wave).</summary>
    public byte MarchStage(int slot)
    {
        if (!IsWarlikeNeighbour(slot) || slot >= _aiBlocks.Length || _aiBlocks[slot] is not { } ai) return 0;
        byte me = (byte)Rules.PlayerSlot;
        if (HasDetachedWave(slot)) return 2;
        byte state = 0;
        for (int k = 0; k < OriginalAiPlans.Count; k++)
        {
            int at = OriginalAiPlans.Plans + k * OriginalAiPlans.Size;
            if (ai[at] is not (1 or 2 or 3) || ai[at + 4] != me) continue;
            byte phase = ai[at + 2] >= 2 ? (byte)2 : (byte)1;
            if (phase > state) state = phase;
        }
        if (OriginalAiPlans.Find(ai, 7, me)) state = 2;
        else if (state == 0 && OriginalAiPlans.Find(ai, 5, me)) state = 1;
        return state;
    }

    /// <summary>Reference position of the player's base or hero, used to compute the compass direction an enemy approaches from.</summary>
    public Vector2 PlayerHomePosition() =>
        PlayerCastle is { Alive: true } castle ? castle.Position
        : Hero is { Alive: true } hero ? hero.Position
        : new Vector2(Map.Width, Map.Height) * 16;

    /// <summary>Origin position of a neighbour's march: average position of its active wave, else its castle/tent, else its units or AI home cell.</summary>
    public Vector2 MarchOrigin(int slot)
    {
        int me = Rules.PlayerSlot;
        if (Diplomacy.AtWar(slot, me))
        {
            var wave = Actors.Where(a => a is { Alive: true, Structure: false, Worker: false, Detached: true, Hunting: 0 } && a.Record[3] == slot && Loyal(a)).ToList();
            if (wave.Count > 0) return new Vector2(wave.Average(a => a.Position.X), wave.Average(a => a.Position.Y));
        }
        if (Actors.FirstOrDefault(a => a is { Alive: true, Structure: true } && a.Record[3] == slot && (a.Index02 == 2 || a.Source.TemplateFile == "ARMY__01.DAT" && a.Source.TemplateIndex == 0)) is { } baseBuilding)
            return baseBuilding.Position;
        var own = Actors.Where(a => a.Alive && a.Record[3] == slot).ToList();
        if (own.Count > 0) return new Vector2(own.Average(a => a.Position.X), own.Average(a => a.Position.Y));
        if (slot < _aiBlocks.Length && _aiBlocks[slot] is { } ai) return new Vector2(ai[0x61] * 32 + 16, ai[0x62] * 32 + 16);
        return new Vector2(Map.Width, Map.Height) * 16;
    }

    /// <summary>Russian compass phrase describing where <paramref name="from"/> lies relative to <paramref name="to"/> (e.g. «с востока»).</summary>
    public static string CompassFrom(Vector2 from, Vector2 to)
    {
        var d = from - to;
        if (d.LengthSquared() < 1) return "рядом";
        int sector = ((int)MathF.Floor((MathF.Atan2(d.Y, d.X) + Mathf.Pi / 8) / (Mathf.Pi / 4)) % 8 + 8) % 8;
        return sector switch
        {
            0 => "с востока",
            1 => "с юго-востока",
            2 => "с юга",
            3 => "с юго-запада",
            4 => "с запада",
            5 => "с северо-запада",
            6 => "с севера",
            _ => "с северо-востока",
        };
    }

    /// <summary>Human-readable alert line for a <see cref="MarchNotice"/>: leader name, action, and compass direction.</summary>
    public string MarchAlertText(MarchNotice notice) =>
        $"{ParticipantName(notice.Slot)} {(notice.Going ? "идёт в поход" : "собирает войско")} ({CompassFrom(notice.At, PlayerHomePosition())})";

    /// <summary>Notices emitted after <paramref name="seen"/> (by <see cref="MarchNotice.Id"/>).</summary>
    public IReadOnlyList<MarchNotice> MarchNoticesSince(int seen) => MarchAlerts ? [.. MarchQueue.Where(n => n.Id > seen)] : [];

    /// <summary>Active minimap march marks for known neighbours (empty in the pure port).</summary>
    public IReadOnlyList<MarchMark> ActiveMarchMarks()
    {
        if (!MarchAlerts || _marchState == null || _marchMarkUntil == null || _marchAt == null) return [];
        var list = new List<MarchMark>();
        int count = Math.Min(ParticipantCount, Diplomacy.Count);
        for (int slot = 0; slot < count; slot++)
        {
            if (_marchState[slot] == 0 || !KnowsNeighbour(slot) || Elapsed > _marchMarkUntil[slot]) continue;
            var at = _marchAt[slot];
            var cell = new Vector2I(Math.Clamp((int)MathF.Floor(at.X / 32), 0, Map.Width - 1), Math.Clamp((int)MathF.Floor(at.Y / 32), 0, Map.Height - 1));
            list.Add(new(slot, cell, _marchState[slot] >= 2));
        }
        return list;
    }

    /// <summary>Visible summary of all known neighbours for the remake panel (empty in the pure port; never includes unmet neighbours).</summary>
    public List<NeighbourInfo> KnownNeighbours()
    {
        if (!MarchAlerts) return [];
        var list = new List<NeighbourInfo>();
        var home = PlayerHomePosition();
        int count = Math.Min(ParticipantCount, Diplomacy.Count);
        for (int slot = 0; slot < count; slot++)
        {
            if (!KnowsNeighbour(slot)) continue;
            var (kind, text) = NeighbourRelation(slot);
            bool warlike = IsWarlikeNeighbour(slot);
            byte march = warlike ? Math.Max(_marchState != null ? _marchState[slot] : (byte)0, MarchStage(slot)) : (byte)0;
            var at = march > 0 && _marchAt != null && _marchAt[slot] != Vector2.Zero ? _marchAt[slot] : MarchOrigin(slot);
            string dir = march > 0 ? CompassFrom(at, home) : "";
            list.Add(new(slot, ParticipantName(slot), kind, text, PeaceRemaining(slot), warlike, warlike && Hostile, march, dir, at));
        }
        return list;
    }

    private void WatchMarches()
    {
        if (!MarchAlerts || ++_marchTicks % MarchLookUpdates != 0) return;
        _marchState ??= new byte[32];
        _marchWave ??= new byte[32];
        _marchCooldown ??= new double[32];
        _marchMarkUntil ??= new double[32];
        _marchAt ??= new Vector2[32];

        int count = Math.Min(ParticipantCount, Diplomacy.Count);
        for (int slot = 0; slot < count; slot++)
        {
            if (!IsWarlikeNeighbour(slot) || !KnowsNeighbour(slot)) continue;
            byte state = MarchStage(slot);
            byte prev = _marchState[slot];
            bool waveNow = HasDetachedWave(slot);
            byte wavePrev = _marchWave[slot];   // 0: none yet, 1: wave active, 2: previous wave finished

            if (state == 0)
            {
                if (prev > 0) _marchCooldown[slot] = Elapsed + MarchRepeatSeconds;
                _marchState[slot] = 0;
                _marchWave[slot] = 0;
                continue;
            }

            Vector2 origin = MarchOrigin(slot);
            _marchAt[slot] = origin;

            bool emit = false;
            bool going = state >= 2;
            if (prev == 0 && Elapsed >= _marchCooldown[slot])
            {
                emit = true;
            }
            else if (waveNow && wavePrev == 2 && Elapsed >= _marchCooldown[slot])
            {
                // A subsequent wave after an earlier wave ended and the quiet interval passed.
                emit = true;
                going = true;
            }

            if (waveNow) _marchWave[slot] = 1;
            else if (wavePrev == 1) { _marchWave[slot] = 2; _marchCooldown[slot] = Elapsed + MarchRepeatSeconds; }

            if (emit || state != prev || waveNow) _marchMarkUntil[slot] = Elapsed + MarchMarkSeconds;
            _marchState[slot] = state;

            if (!emit) continue;
            MarchWarnCount++;
            MarchQueue.Add(new MarchNotice { Id = MarchWarnCount, Slot = slot, At = origin, Going = going });
            if (MarchQueue.Count > MarchQueueCap) MarchQueue.RemoveAt(0);
        }
    }
}
