using Godot;
namespace Northwind;

/// <summary>NOT the original (docs/remake.md, «Поиск по клеткам», 31.12): <see cref="At"/> — what the pointer shows — looked through every object of the world at each call. Now the moving objects
/// are kept by their cell (rebuilt once an update, when <see cref="UpdatesRun"/> or the number of objects changes); a call looks at the buildings and at the men in the cells whose picture can
/// reach the point. The answer is the same object as before: the same filter, the same order (the buildings last, then the distance, then the place in <see cref="Actors"/>).</summary>
public sealed partial class Skirmish
{
    [ImageSkip] private Dictionary<int, List<int>>? _pickCells;   // cell → indices in Actors of the moving objects
    [ImageSkip] private List<int>? _pickStructures;
    [ImageSkip] private long _pickUpdate = -1;
    [ImageSkip] private int _pickCount = -1;
    /// <summary>The widest picture of a template (230) and the highest lift +0C (255): a man stands at most so many cells from a point of his picture.</summary>
    private const int PickLeft = 6, PickAbove = 6, PickBelow = 14;

    private void IndexPick()
    {
        if (_pickCells != null && _pickUpdate == UpdatesRun && _pickCount == Actors.Count) return;
        _pickCells ??= []; _pickStructures ??= []; foreach (var list in _pickCells.Values) list.Clear(); _pickStructures.Clear();
        for (int i = 0; i < Actors.Count; i++)
        {
            var a = Actors[i];
            if (a.Structure) { _pickStructures.Add(i); continue; }
            var cell = a.Cell; int key = cell.Y * 4096 + cell.X;
            if (!_pickCells.TryGetValue(key, out var bucket)) _pickCells[key] = bucket = [];
            bucket.Add(i);
        }
        _pickUpdate = UpdatesRun; _pickCount = Actors.Count;
    }
    // C167: named animal legends share ordinary picking in both indexed and reference paths.
    public SkirmishActor? At(Vector2 point)
    {
        IndexPick();
        SkirmishActor? best = null; int bestIndex = 0; float bestDistance = 0;
        void Consider(int i)
        {
            var a = Actors[i];
            if (!a.Alive || (IsAnimal(a) && !IsLocalLegend(a)) || IsHidden(a) || !HitBounds(a).HasPoint(point)) return;
            float d = (a.Position - new Vector2(0, 16)).DistanceSquaredTo(point);
            if (best == null || (a.Structure ? 1 : 0, d, i).CompareTo((best.Structure ? 1 : 0, bestDistance, bestIndex)) < 0) { best = a; bestDistance = d; bestIndex = i; }
        }
        int cx = Mathf.FloorToInt(point.X / 32), cy = Mathf.FloorToInt(point.Y / 32);
        for (int y = cy - PickAbove; y <= cy + PickBelow; y++)
            for (int x = cx - PickLeft; x <= cx + PickLeft; x++)
                if (_pickCells!.TryGetValue(y * 4096 + x, out var bucket)) foreach (int i in bucket) Consider(i);
        if (best == null || best.Structure) foreach (int i in _pickStructures!) Consider(i);
        return best;
    }
    /// <summary>For the checks: the old walk over every object.</summary>
    internal SkirmishActor? AtEveryObject(Vector2 point) => Actors.Where(a => a.Alive && (!IsAnimal(a) || IsLocalLegend(a)) && !IsHidden(a) && HitBounds(a).HasPoint(point))
        .OrderBy(a => a.Structure).ThenBy(a => (a.Position - new Vector2(0, 16)).DistanceSquaredTo(point)).FirstOrDefault();
}
