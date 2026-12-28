using Godot;
namespace Northwind.Remake;

/// <summary>The outline of a building the player has lost: a click on it orders the same building there again, by the same order and at the same price as from the list. A building he has pulled down himself leaves none.</summary>
public sealed class Rebuild(SkirmishMain game)
{
    public sealed record Lost(int Template, int Tower, bool Smithy, int X, int Y, string Title)
    {
        public Vector2I Cell => new(X, Y);
    }
    /// <summary>The barracks, the sawmill, the mine, the farm, the laboratory, the tower, the gate, the factory, the stable, the windmill, the church; no castle, bridges and fences.</summary>
    public static readonly HashSet<int> Kinds = [3, 4, 6, 9, 12, 13, 14, 15, 22, 23, 24];
    private readonly Dictionary<uint, Lost> _standing = []; private readonly HashSet<uint> _pulled = [];
    private Skirmish? _battle; private int _read; private long _next;
    public List<Lost> Places { get; private set; } = [];

    private void Forget() { if (_battle == game.Battle) return; _battle = game.Battle; _standing.Clear(); _pulled.Clear(); Places = []; _read = 0; _next = 0; }
    public List<Lost> Keep() { Forget(); return [.. Places]; }
    public void Restore(List<Lost> kept) { Forget(); Places = [.. kept]; }
    public void Tick()
    {
        Forget(); var b = game.Battle; for (; _read < b.Journal.Count; _read++) if (b.Journal[_read] is { Op: "Demolish", Ids: { } ids }) _pulled.UnionWith(ids);
        if (b.UpdatesRun < _next) return; _next = b.UpdatesRun + 9; var now = new HashSet<uint>();
        foreach (var a in b.Actors)
        {
            if (a is not { Team: 0, Structure: true, Alive: true } || !Kinds.Contains(a.Source.TemplateIndex) || a.Source.TemplateFile != "ARMY__02.DAT") continue;
            now.Add(a.Id); if (_standing.TryGetValue(a.Id, out var known) && known.Cell == a.Cell) continue;
            _standing[a.Id] = new(a.Source.TemplateIndex, (int)a.TowerKind, a.Smithy, a.Cell.X, a.Cell.Y, a.Title); var room = b.Bounds(a); Places.RemoveAll(p => room.Intersects(Bounds(p)));
        }
        foreach (uint id in _standing.Keys.Where(id => !now.Contains(id)).ToList())
        {
            var place = _standing[id]; _standing.Remove(id); bool taken = b.Find(id) is { Alive: true };   // it has another owner now
            if (!taken && !_pulled.Remove(id) && !Places.Contains(place)) Places.Add(place);
        }
    }
    public Rect2 Bounds(Lost p)
    {
        var size = game.Battle.TemplateOf(p.Template).Construction; int w = size.FootprintWidth, h = size.FootprintHeight; return new Rect2((p.Cell - new Vector2I(w / 2, h / 2)) * 32, new Vector2(w, h) * 32).Grow(-1);
    }
    public ResourceQuad Price(Lost p) => p.Smithy ? Skirmish.SmithyPrice : p.Tower != 0 ? game.Battle.TowerPrice((TowerKind)p.Tower) : Skirmish.Price(game.Battle.TemplateOf(p.Template));
    public Lost? At(Vector2 world) => RemakeSettings.On("rebuild") && _battle == game.Battle ? Places.Find(p => Bounds(p).HasPoint(world)) : null;
    /// <summary>Null: it is being built; otherwise why it cannot be.</summary>
    public string? Order(Lost p)
    {
        var b = game.Battle; if (b.MissingResources(Price(p)) is { Length: > 0 } missing) return missing;
        var done = p.Smithy ? b.BuildSmithy(p.Cell) : p.Tower != 0 ? b.BuildTower((TowerKind)p.Tower, p.Cell) : p.Template switch { 3 => b.BuildBarracks(p.Cell), 4 => b.BuildMill(p.Cell), 6 => b.BuildMine(p.Cell), 9 => b.BuildFarm(p.Cell), _ => b.BuildIndex(p.Template, p.Cell) };
        if (done == null) return !b.PlayerCastle.Alive ? "Без замка строить нельзя" : "Место занято или далеко от замка"; Places.Remove(p); return null;
    }
    public void Drop(Lost p) => Places.Remove(p);
}
