using Godot;
namespace Northwind.Remake;

/// <summary>The land of the hermits the player has met (№ 66): its border, and a word before the player's people go or build there. Whom each of them drives away is told in docs/hermit-land.md.</summary>
public sealed class HermitLand(SkirmishMain game)
{
    /// <param name="Men">He begins a war over soldiers too.</param>
    /// <param name="Builders">He begins a war over buildings.</param>
    public sealed record Land(SkirmishActor Hermit, Rect2I Cells, bool Men, bool Builders, bool War)
    {
        public string Warning(bool building) => War ? "" : building ? Builders ? $"Это земля отшельника ({Hermit.Title}): стройка здесь начнёт войну" : "" : Men ? $"Это земля отшельника ({Hermit.Title}): он не терпит здесь чужих и начнёт войну" : "";
    }
    public Action<string> Tell { get; set; } = _ => { };
    private Skirmish? _battle; private long _next; private List<Land> _lands = []; private readonly HashSet<uint> _warned = [];

    /// <summary>The lands of the living hermits the player knows; empty before the first census of the original.</summary>
    public IReadOnlyList<Land> Lands()
    {
        var b = game.Battle; if (_battle == b && b.UpdatesRun < _next) return _lands; if (_battle != b) _warned.Clear(); _battle = b; _next = b.UpdatesRun + 9; int me = b.Rules.PlayerSlot; _lands = []; if (!b.HasPlayer) return _lands;
        foreach (var a in b.Actors.Where(a => Skirmish.IsHermit(a) && a.Alive && !a.Removed))
        {
            int owner = a.Record[3]; if (b.Diplomacy.Relations[owner, me] == 0 && b.Diplomacy.Relations[me, owner] == 0 || b.AiBlock(owner) is not { Length: > 0x66 } block || block[0x65] <= block[0x63] || block[0x66] <= block[0x64]) continue;
            int kind = a.Source.TemplateIndex; _lands.Add(new(a, new Rect2I(block[0x63], block[0x64], block[0x65] - block[0x63] + 1, block[0x66] - block[0x64] + 1), kind is 17 or 19, kind is 13 or 14 or 15 or 17 or 19, b.Diplomacy.AtWar(me, owner)));
        }
        return _lands;
    }
    public Land? At(Vector2I cell) => Lands().FirstOrDefault(l => l.Cells.HasPoint(cell));
    /// <summary>What to say to the player who is about to build at the cell.</summary>
    public string Building(Vector2I cell) => RemakeSettings.On("land") ? At(cell)?.Warning(true) ?? "" : "";
    /// <summary>Somebody has been sent into the land: told once for one march.</summary>
    public void Tick()
    {
        if (!RemakeSettings.On("land")) return; var b = game.Battle; var lands = Lands(); if (b.Paused || b.Outcome != "") return;
        foreach (var land in lands.Where(l => l is { Men: true, War: false }))
        {
            var going = b.Actors.Where(a => a is { Team: 0, Alive: true, Structure: false, Goal: { } goal } && land.Cells.HasPoint(goal) && !land.Cells.HasPoint(a.Cell)).ToList();
            if (going.Count == 0) _warned.Remove(land.Hermit.Id); else if (_warned.Add(land.Hermit.Id)) Tell(land.Warning(false));
        }
    }
}
