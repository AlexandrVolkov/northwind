using Godot;
namespace Northwind.Remake;

/// <summary>What happened to the player's people: a line over the small map, a ring on it and a place the key Space goes to.</summary>
public sealed class Alerts(SkirmishMain game)
{
    public sealed record Alert(string Text, Vector2 At, ulong Time, bool Bad);
    private const ulong Shown = 6000, Quiet = 10000, Kept = 90000;   // ms
    private const float HeroDanger = .35f;
    /// <summary>So much ore is ten loads.</summary>
    public const uint OreWarning = 1000;
    private readonly Dictionary<uint, uint> _ore = []; private readonly Dictionary<uint, byte> _grades = []; private int _unrest;
    private readonly List<Alert> _alerts = [];
    private readonly Dictionary<uint, (int Health, bool Building)> _last = [];
    private Skirmish? _battle; private long _seen = -1; private int _jams, _marches; private int _jump; private ulong _jumped; private bool _heroLow, _heroFallen;   // G190
    /// <summary>The leader is near his death.</summary>
    public bool HeroInDanger => game.Battle is { HasPlayer: true, Hero: { Alive: true } hero } && (float)hero.Health / hero.MaxHealth <= HeroDanger;
    /// <summary>The fresh ones, the newest last.</summary>
    public IEnumerable<Alert> Fresh => _battle == game.Battle ? _alerts.Where(a => Time.GetTicksMsec() - a.Time < Shown).TakeLast(3) : [];

    /// <summary>The player's people are struck after half a minute of peace.</summary>
    public bool PeaceBroken { get; private set; }
    private ulong _struck;
    internal void ResetPeaceForTest() => _struck = 0;
    /// <summary>Every new one, for the journal.</summary>
    public Action<string, Vector2>? Heard { get; set; }
    /// <summary>A line of the other helpers of the remake (the demands, the waves).</summary>
    public void Say(string text, Vector2 at, bool bad) => Add(text, at, bad);
    private void Add(string text, Vector2 at, bool bad) { Heard?.Invoke(text, at); _alerts.Add(new(text, at, Time.GetTicksMsec(), bad)); if (_alerts.Count > 40) _alerts.RemoveAt(0); _jump = 0; }
    public void Tick()
    {
        PeaceBroken = false; var b = game.Battle; if (_battle == b && _seen == b.UpdatesRun) return;
        bool first = _battle != b; if (first) { _battle = b; _alerts.Clear(); _last.Clear(); _ore.Clear(); _grades.Clear(); _unrest = b.PlayerDiscontent.Discontent; _heroLow = _heroFallen = false; _struck = 0; }
        var open = b.Actors.Where(a => a is { Team: 0, Surprise: > 0 }).Select(a => a.Id).ToHashSet(); if (!first && !open.IsSubsetOf(_unmasked)) game.InterfaceSound(UnmaskSound); _unmasked = open;
        Forged(b, first); Taught(b, first); _seen = b.UpdatesRun; ulong now = Time.GetTicksMsec(); var view = game.VisibleWorld(); var present = new HashSet<uint>();
        foreach (var a in b.Actors)
        {
            if (a.Team != 0 || a.Source.TemplateName == "Фантом") continue;   // a phantom fades by itself
            if (a.Structure) { if (_grades.TryGetValue(a.Id, out byte grade) && a.Grade > grade) Add($"Улучшено: {a.Title}, уровень {RemakeCommands.Roman(a.Grade)}", a.Position, false); _grades[a.Id] = a.Grade; }
            present.Add(a.Id); bool building = a.Structure && a.ConstructionRemaining > 0;
            if (_last.TryGetValue(a.Id, out var old) && !first)
            {
                if (a.Health < old.Health && !building) { PeaceBroken |= _struck == 0 || now - _struck > 30000; _struck = Math.Max(1, now); }
                if (old.Building && !building && a.Alive) Add($"Построено: {a.Title}", a.Position, false);
                else if (a.Health < old.Health && !building && !view.HasPoint(a.Position) && !_alerts.Any(e => e.Bad && now - e.Time < Quiet && e.At.DistanceTo(a.Position) < 15 * 32))
                    Add(!a.Alive ? $"Потеря: {Name(a)}" : $"Атакуют: {Name(a)}", a.Position, true);
            }
            _last[a.Id] = (a.Health, building);
        }
        foreach (uint gone in _last.Keys.Where(id => !present.Contains(id)).ToList()) _last.Remove(gone);
        bool awaited = b.HeroReturnsIn > 0; if (awaited && !_heroFallen) Add("Предводитель пал, он вернётся в замок", b.Hero.Position, true); else if (!awaited && _heroFallen && b.HasPlayer && b.Hero.Alive) Add("Предводитель вернулся", b.Hero.Position, false); _heroFallen = awaited;
        foreach (var mine in b.Actors.Where(a => a is { Team: 0, Alive: true, ConstructionRemaining: <= 0 } && Skirmish.IsMine(a)))
        {   // the ore is told of before it ends
            uint left = Foreman.Stock(mine), had = _ore.GetValueOrDefault(mine.Id, left); _ore[mine.Id] = left; string ore = Skirmish.OreName(mine.Record[0x23]);
            if (left == 0 && had > 0) Add($"Шахта пуста: {ore}", mine.Position, true); else if (left <= OreWarning && had > OreWarning) Add($"Руда кончается ({ore}): осталось {left}", mine.Position, true);
        }
        var (unrest, _) = b.PlayerDiscontent; if (unrest >= 5000 && _unrest < 5000) Add(unrest > 10000 ? "Люди готовы к мятежу!" : "Люди недовольны", b.PlayerCastle.Position, true); _unrest = unrest;
        bool low = HeroInDanger; if (low && !_heroLow) Add("Предводитель в опасности!", b.Hero.Position, true); _heroLow = low;
        if (b.MillJams != _jams) { if (!first && b.MillJams > _jams) Add(b.MillJamDetoured ? "Очередь у лесопилки: часть рабочих несёт дерево в другую" : "Очередь у лесопилки: рабочие ждут, другой лесопилки нет", b.MillJamAt, true); _jams = b.MillJams; }
        if (b.MarchWarnCount != _marches) { if (!first && b.MarchWarnCount > _marches) foreach (var m in b.MarchNoticesSince(_marches)) Add(b.MarchAlertText(m), m.At, true); _marches = b.MarchWarnCount; }   // G190
    }
    /// <summary>WORK.FX 10, 7 and 9, which the original never plays: a work of the smithy or a lesson is done, the leader withdraws, a turncoat shows himself.</summary>
    public const int DoneSound = 10, WithdrawSound = 7, UnmaskSound = 9;
    private byte[] _taught = []; private HashSet<uint> _unmasked = [];
    /// <summary>A skill has been learned: told at the castle.</summary>
    private void Taught(Skirmish b, bool first)
    {
        if (!b.Rules.Skills) return; var now = b.SkillState(); for (int k = 0; !first && k < now.Length && k < _taught.Length; k++) if (now[k] > _taught[k]) { game.InterfaceSound(DoneSound); Add($"Изучено умение: {Skirmish.SkillName((SkillKind)k)}", b.PlayerCastle.Position, false); } _taught = now;
    }
    private byte[] _forged = [];
    /// <summary>A new level of the smithy: told at the smithy that is nearest to the leader's castle.</summary>
    private void Forged(Skirmish b, bool first)
    {
        if (!b.Rules.Smithy) return; var now = b.SmithyState();
        for (int k = 0; !first && k < now.Length && k < _forged.Length; k++)
            if (now[k] > _forged[k] && b.Actors.Find(a => a.Team == 0 && Skirmish.IsSmithy(a)) is { } smithy) { game.InterfaceSound(DoneSound); Add($"Кузница: {RemakeCommands.LevelName((UpgradeKind)k, now[k])}", smithy.Position, false); }
        _forged = now;
    }
    private string Name(SkirmishActor a) => game.Hud.Leader(a)?.Name ?? a.Title;
    /// <summary>Space: the place of the last event, pressed again within 3 s the one before it.</summary>
    public bool Jump()
    {
        ulong now = Time.GetTicksMsec(); var recent = _battle == game.Battle ? _alerts.Where(a => now - a.Time < Kept).ToList() : []; if (recent.Count == 0) return false;
        _jump = now - _jumped < 3000 ? (_jump + 1) % recent.Count : 0; _jumped = now; game.FocusWorld(recent[^(_jump + 1)].At); return true;
    }
}
