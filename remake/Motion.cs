using Godot;
namespace Northwind.Remake;

/// <summary>The pictures between two updates of the world: the game counts 18 updates in a second, the screen shows 60 and more. Everything that moves is drawn on its way from the place of the last update
/// to that of the present one, so the picture is one update behind; the rules, the mouse and the saves know nothing about it.</summary>
public sealed class Motion(SkirmishMain game)
{
    /// <summary>A longer step than this is not a walk: the object was set down elsewhere, or the record of an effect was used again.</summary>
    private const float Leap = 72;
    private Dictionary<object, (Vector2 From, Vector2 To)> _steps = new(ReferenceEqualityComparer.Instance);
    private Skirmish? _battle; private long _update = -1; private float _share = 1;

    public void Tick()
    {
        var b = game.Battle; if (!game.TimeStopped) _share = game.StepShare;
        if (b == _battle && b.UpdatesRun == _update) return;
        var steps = new Dictionary<object, (Vector2, Vector2)>(ReferenceEqualityComparer.Instance); bool same = b == _battle;
        void Note(object thing, Vector2 at) { var from = same && _steps.TryGetValue(thing, out var last) && last.To.DistanceSquaredTo(at) < Leap * Leap ? last.To : at; steps[thing] = (from, at); }
        foreach (var a in b.Actors) if (!a.Structure) Note(a, a.Position);
        foreach (var record in b.Stones.Concat(b.Dust).Concat(b.Fragments)) Note(record, SkirmishMain.FlightPoint(record));
        (_battle, _update, _steps) = (b, b.UpdatesRun, steps);
    }
    /// <summary>How far from its present place the thing is drawn.</summary>
    public Vector2 Of(object thing) => RemakeSettings.Smooth && _steps.TryGetValue(thing, out var step) ? (step.From - step.To) * (1 - _share) : Vector2.Zero;
}
