using Godot;
namespace Northwind.Remake;

/// <summary>The badge of the survival (docs/remake.md, «Выживание волнами»): the wave, the time to the next one and the men of the waves still alive; the best result is kept in user://remake.cfg.</summary>
public partial class RemakePanel
{
    public Rect2 SurvivalRect => new(Wide - 268, 96, 256, 34);
    public static string SurvivalLine(Skirmish b) => b.Wave == 0 ? $"Первая волна через {WaveClock(b.NextWaveIn)}"
        : b.RaidersAlive > 0 ? $"Волна {b.Wave}: врагов {b.RaidersAlive}, следующая через {WaveClock(b.NextWaveIn)}" : $"Волна {b.Wave} отбита, следующая через {WaveClock(b.NextWaveIn)}";
    private static string WaveClock(double seconds) { int s = (int)Math.Ceiling(seconds); return $"{s / 60}:{s % 60:00}"; }
    private void DrawSurvival()
    {
        var b = game.Battle; if (!overlay.MapActive || !b.Survival) return; var r = SurvivalRect; bool coming = b.Wave > 0 && b.RaidersAlive > 0 || b.NextWaveIn < 20;
        var color = coming ? RemakeSettings.Bad : Bronze; Box(r, new Color("160a05e0"), color, 2); string line = SurvivalLine(b);
        Write(line, r.Position + new Vector2(12, 6), Fit(_bold, line, 18, r.Size.X - 22), Ink, true);
        if (!r.HasPoint(Mouse)) return; string held = $"Отбито волн: {b.WavesHeld}, рекорд: {Survival.Best}", next = $"Следующая волна: {Skirmish.WaveSize(b.Wave + 1)} врагов";
        float width = Math.Max(TextWidth(_font, held, 18), TextWidth(_font, next, 18)) + 28; var hint = new Rect2(Wide - 12 - width, r.End.Y + 6, width, 60);
        Box(hint, new Color("160a05f0"), Bronze, 2); Write(held, hint.Position + new Vector2(14, 6), 18, Ink); Write(next, hint.Position + new Vector2(14, 30), 18, Gold);
    }
}

/// <summary>The best number of waves held, kept between the games.</summary>
public static class Survival
{
    private const string File = "user://remake.cfg", Section = "survival", Key = "best";
    public static int Best { get { var c = new ConfigFile(); return c.Load(File) == Error.Ok ? (int)c.GetValue(Section, Key, 0) : 0; } }
    /// <summary>Keeps the result when it is the best; true when it is a new record.</summary>
    public static bool Keep(int waves)
    {
        if (waves <= Best) return false; var c = new ConfigFile(); c.Load(File); c.SetValue(Section, Key, waves); c.Save(File); return true;
    }
}

public partial class RemakeOverlay
{
    private int _survivalWave; private Skirmish? _survivalBattle; private bool _survivalKept;
    /// <summary>The alerts of the waves and the record at the end.</summary>
    private void TickSurvival()
    {
        var b = game.Battle; if (!b.Survival) return;
        if (!ReferenceEquals(b, _survivalBattle)) { _survivalBattle = b; _survivalWave = b.Wave; _survivalKept = false; b.WaveCame = (wave, at) => Alerts.Say($"Волна {wave}: {Skirmish.WaveSize(wave)} врагов идут на замок", (Vector2)at * 32 + Vector2.One * 16, true); }
        if (b.Wave > _survivalWave) { _survivalWave = b.Wave; if (game.Speed > 1 && RemakeSettings.On("slowdown")) SetSpeed(1); }
        if (b.Outcome != "" && !_survivalKept) { _survivalKept = true; int held = b.WavesHeld; Tell(Survival.Keep(held) ? $"Новый рекорд: {held} волн" : $"Отбито волн: {held}, рекорд: {Survival.Best}"); }
    }
}
