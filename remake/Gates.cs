using Godot;
namespace Northwind.Remake;

/// <summary>All the gates of the player at once: shut or open, and back to what each of them was when the alarm is over.</summary>
public sealed class Gates(SkirmishMain game)
{
    private const int Shut = 0, Open = 1;   // the modes of SetGateMode; 2: the gate opens by itself for its people
    private readonly Dictionary<uint, int> _before = []; private Skirmish? _battle;
    public List<SkirmishActor> All() => [.. game.Battle.Actors.Where(a => a is { Team: 0, Structure: true, Alive: true, ConstructionRemaining: <= 0 } && a.Source.TemplateName == "Ворота")];
    public bool AllShut => All() is { Count: > 0 } gates && gates.TrueForAll(g => g.GateMode == Shut);
    private void Set(int mode) { foreach (var gate in All()) if (gate.GateMode != mode) game.Battle.SetGateMode(gate, mode); }
    public List<RemakeState.Gate> Keep() => _battle == game.Battle ? [.. _before.Select(g => new RemakeState.Gate(g.Key, g.Value))] : [];
    public void Restore(List<RemakeState.Gate> kept) { _battle = game.Battle; _before.Clear(); foreach (var gate in kept) _before[gate.Id] = gate.Mode; }
    /// <summary>The button and the key: shuts them, or opens them when all are shut.</summary>
    public string? Toggle()
    {
        if (game.Battle.Paused || game.Battle.Outcome != "") return null; var gates = All(); if (gates.Count == 0) return "Ворот у вас нет"; bool shut = !AllShut; _before.Clear(); Set(shut ? Shut : Open);
        return shut ? $"Ворота закрываются: {gates.Count}" : $"Ворота открываются: {gates.Count}";
    }
    /// <summary>The right button: every gate opens for the own people by itself.</summary>
    public string? Auto() { if (game.Battle.Paused || All().Count == 0) return null; _before.Clear(); Set(2); return "Ворота открываются сами для своих"; }
    /// <summary>The alarm has been rung or ended.</summary>
    public void Alarm(bool on)
    {
        if (_battle != game.Battle) { _battle = game.Battle; _before.Clear(); }
        if (on) { if (!RemakeSettings.On("gates")) return; foreach (var gate in All()) _before[gate.Id] = gate.GateMode; Set(Shut); return; }
        foreach (var (id, mode) in _before) if (game.Battle.Find(id) is { Alive: true, GateMode: Shut } gate) game.Battle.SetGateMode(gate, mode); _before.Clear();
    }
}
