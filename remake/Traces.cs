using Godot;
namespace Northwind.Remake;

/// <summary>The marks of the fights on the ground (docs/remake.md, «Следы боя»): the trodden earth where a man fell and the debris where a building was lost, under everything that walks, fading in <see cref="Seconds"/>.</summary>
public sealed class Traces(SkirmishMain game)
{
    /// <summary>Chosen by Claude: ten minutes of the game.</summary>
    public const double Seconds = 600;
    private const int Most = 400;
    private readonly List<(Vector2 At, double Time, bool House, uint Seed, float Size)> _marks = [];
    private readonly HashSet<uint> _seen = [];
    private Skirmish? _of;
    public int Count => _marks.Count;
    public void Note(LedgerLine line)
    {
        if (!RemakeSettings.On("traces") || line.Actor is not { } a || line.Kind is not (LedgerKind.Slain or LedgerKind.Lost or LedgerKind.Demolished) || !_seen.Add(a.Id)) return;
        if (Skirmish.IsAnimal(a) && a.Source.TemplateIndex is not (2 or 3)) return;   // no mark of a bird
        Check(); float size = a.Structure ? Math.Max(game.Battle.Bounds(a).Size.X, 48) * .5f : 13;
        _marks.Add((a.Position, game.Battle.Elapsed, a.Structure, a.Id, size)); if (_marks.Count > Most) _marks.RemoveAt(0);
    }
    private void Check() { if (_of == game.Battle) return; _of = game.Battle; _marks.Clear(); _seen.Clear(); }
    private static float Lot(uint seed, int k) { uint h = unchecked((seed + (uint)k * 0x9E3779B9u) * 0x85EBCA6Bu); h ^= h >> 13; h = unchecked(h * 0xC2B2AE35u); h ^= h >> 16; return (h & 0xffff) / 65535f; }
    private static Vector2[] Blot(Vector2 at, float rx, float ry, uint seed)
    {
        const int N = 14; var points = new Vector2[N];
        for (int k = 0; k < N; k++) { float t = k * Mathf.Tau / N, r = .75f + .35f * Lot(seed, k); points[k] = at + new Vector2(Mathf.Cos(t) * rx * r, Mathf.Sin(t) * ry * r); }
        return points;
    }
    /// <summary>Under the objects (<see cref="SkirmishMain.GroundDrawn"/>).</summary>
    public void Draw()
    {
        if (!RemakeSettings.On("traces")) return; Check(); var b = game.Battle; double now = b.Elapsed; _marks.RemoveAll(m => now - m.Time > Seconds || now < m.Time);
        var view = game.VisibleWorld().Grow(96);
        foreach (var (at, time, house, seed, size) in _marks)
        {
            if (!view.HasPoint(at) || !game.Explored(new Vector2I((int)at.X >> 5, (int)at.Y >> 5))) continue; float fade = 1 - (float)((now - time) / Seconds);
            if (!house)
            {
                game.DrawColoredPolygon(Blot(at + new Vector2(0, 6), size * 1.4f, size * .7f, seed), new Color(.22f, .15f, .08f, .32f * fade));
                for (int k = 0; k < 4; k++) game.DrawCircle(at + new Vector2((Lot(seed, 20 + k) - .5f) * size * 2, 4 + (Lot(seed, 30 + k) - .5f) * size), 1.5f + Lot(seed, 40 + k) * 1.5f, new Color(.12f, .08f, .05f, .45f * fade));
                continue;
            }
            game.DrawColoredPolygon(Blot(at + new Vector2(0, size * .3f), size * 1.2f, size * .65f, seed), new Color(.1f, .08f, .07f, .38f * fade));
            for (int k = 0; k < 9; k++)
            {
                var c = at + new Vector2((Lot(seed, 50 + k) - .5f) * size * 2.2f, size * .3f + (Lot(seed, 60 + k) - .5f) * size * 1.1f); float s = 2 + Lot(seed, 70 + k) * 4, turn = Lot(seed, 80 + k) * Mathf.Tau;
                game.DrawColoredPolygon([c + Vector2.Right.Rotated(turn) * s, c + Vector2.Right.Rotated(turn + 2.2f) * s * .8f, c + Vector2.Right.Rotated(turn + 4.1f) * s * .9f], new Color(.38f, .33f, .28f, .7f * fade));
            }
        }
    }
}
