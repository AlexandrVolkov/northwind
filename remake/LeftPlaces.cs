using Godot;
namespace Northwind.Remake;

/// <summary>The maps the leader has left, on the map of the campaign: who and what was there when he went.</summary>
public sealed class LeftNotes(SkirmishMain game)
{
    public sealed record Note(int X, int Y, int Soldiers, int Workers, int Buildings, uint Metal, uint Wood, uint Gold, uint Free);
    private readonly Dictionary<(int X, int Y), Note> _notes = [];
    public Note? Of((int X, int Y) place) => _notes.GetValueOrDefault(place);
    public void Tick()
    {
        foreach (var gone in _notes.Keys.Where(p => !game.LeftPlaces.Contains(p)).ToList()) _notes.Remove(gone);
        foreach (var place in game.LeftPlaces) if (!_notes.ContainsKey(place) && game.LeftWorldAt(place) is { } world) _notes[place] = Count(place, world);
    }
    public static Note Count((int X, int Y) place, Skirmish b)
    {
        var own = b.Actors.Where(a => a is { Team: 0, Alive: true, Removed: false }).ToList(); var stores = b.Resources;
        return new(place.X, place.Y, own.Count(a => a is { Structure: false, Worker: false }), own.Count(a => a.Worker), own.Count(a => a.Structure && a.Standing && a.Template.Name != "Забор"), stores.First, stores.Second, stores.Third, stores.Fourth);
    }
    public List<Note> Keep() => [.. _notes.Values];
    public void Restore(List<Note> kept) { _notes.Clear(); foreach (var note in kept) _notes[(note.X, note.Y)] = note; }
}

/// <summary>Drawn over the map of the campaign; the mouse goes through to it.</summary>
public partial class LeftBoard(SkirmishMain game, LeftNotes notes) : Control
{
    private readonly Font _font = RemakePanel.LoadFont("800");
    public override void _Ready() { SetAnchorsPreset(LayoutPreset.FullRect); MouseFilter = MouseFilterEnum.Ignore; }
    public override void _Process(double delta) { Visible = game.ReadyToPlay && game.CampaignMapOpen; if (Visible) QueueRedraw(); }
    /// <summary>The square of a place on the screen 640×480 of the original (1A22F).</summary>
    public static Rect2 Square(int x, int y) => new(0x56 + x * 448 / 3f, 0x0c + y * 448 / 3f, 448 / 3f, 448 / 3f);
    public override void _Draw()
    {
        if (game.CampaignMapView is not { } map) return;
        foreach (var (x, y) in game.LeftPlaces)
        {
            var square = Square(x, y); var r = new Rect2(map.Position + square.Position * map.Scale, square.Size * map.Scale); float u = map.Scale.X; DrawRect(r.Grow(-2 * u), new Color("ffd36b", .75f), false, 1.2f * u);
            string[] lines = notes.Of((x, y)) is { } n ? [$"Войско {n.Soldiers}, рабочих {n.Workers}, зданий {n.Buildings}", $"Металл {n.Metal}, дерево {n.Wood}", $"Золото {n.Gold}, свободных {n.Free}"] : ["Вы здесь были"];
            float line = 11.5f * u; var box = new Rect2(r.Position.X + 3 * u, r.End.Y - (lines.Length * line + 6 * u), r.Size.X - 6 * u, lines.Length * line + 3 * u); DrawRect(box, new Color(.05f, .02f, .01f, .8f));
            for (int k = 0; k < lines.Length; k++)
            {
                int size = (int)(9.5f * u); while (size > 6 && _font.GetStringSize(lines[k], HorizontalAlignment.Left, -1, size).X > box.Size.X - 6 * u) size--;
                DrawString(_font, new(box.Position.X + 3 * u, box.Position.Y + (k + .82f) * line), lines[k], HorizontalAlignment.Left, -1, size, new Color(k == 0 ? "ffe2a0" : "e8dcc4"));
            }
        }
    }
}
