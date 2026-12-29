using System.Buffers.Binary;
using Godot;
namespace Northwind;

/// <summary>NOT the original (docs/remake.md, asked for by the user, 28.12; off in the port): the steady income of the horde of Теймур and the beasts that are twice as many and breed. Both are orders of the journal, so they work in the
/// maps begun before them, and the saves repeat what was played.</summary>
public sealed partial class Skirmish
{
    /// <summary>How often the horde is paid: as often as the player gets his tax (21E99, 2000h AI steps).</summary>
    public const int HordePayUpdates = 4096;
    /// <summary>The horde gets so much of its starting stores every <see cref="HordePayUpdates"/> updates (the user: «для начала по 25%»).</summary>
    public const int HordePayPercent = 25;
    /// <summary>How often a kind of beast that is fewer than it may be gets one more.</summary>
    public const int BreedUpdates = 2048;

    [field: ImageDefault] public bool HordeIncome { get; private set; }
    /// <summary>What the horde gets every time: metal, wood, gold (a share of the stores of its participant in the scenario of the map).</summary>
    [ImageDefault] private uint[]? _hordePay;
    /// <summary>The last pay and the last young, as <see cref="UpdatesRun"/> divided by their terms.</summary>
    [ImageDefault] private long _hordePaid, _bred;
    public IReadOnlyList<uint>? HordePay => _hordePay;
    public void TakeHordeIncome()
    {
        if (HordeIncome || !Horde) return;
        LogOrder("HordeIncome", null); HordeIncome = true; _hordePaid = UpdatesRun / HordePayUpdates;
        var scenario = GameData.Read<ScenarioData>(MapAssets.Path("scenario.json"));
        if (scenario.Slots.FirstOrDefault(s => s.SlotIndex == Rules.HordeSlot) is not { } slot) return;
        var start = OriginalResourceRules.ReadScenario(Convert.FromHexString(slot.RawRecordHex));
        _hordePay = [start.First * HordePayPercent / 100, start.Second * HordePayPercent / 100, start.Third * HordePayPercent / 100];
    }

    [field: ImageDefault] public bool WildBeasts { get; private set; }
    /// <summary>How many beasts of a kind a participant may have: twice what the map began with. By slot · 8 + template.</summary>
    [ImageDefault] private int[]? _beastCap;
    private static bool Breeds(SkirmishActor a) => a.Source.TemplateIndex is 2 or 3;   // the wolves and the bears; the tame wolves 4 belong to a hermit
    public int BeastCap(int slot, int template) => _beastCap?[slot * 8 + template] ?? 0;
    /// <summary>Doubles the wolves and the bears of the forests at once: every one who lives gets a mate beside him, up to twice the number the map began with.</summary>
    public void TakeWildBeasts()
    {
        if (WildBeasts || !Rules.Fauna) return;
        LogOrder("WildBeasts", null); WildBeasts = true; _beastCap = new int[32 * 8]; _bred = UpdatesRun / BreedUpdates;
        foreach (var a in _fauna) if (Breeds(a) && a.Record[3] < 32) _beastCap[a.Record[3] * 8 + a.Source.TemplateIndex] += 2;
        foreach (var parent in _fauna.Where(a => a.Alive && Breeds(a)).ToList())
            if (_fauna.Count(a => a.Alive && a.Record[3] == parent.Record[3] && a.Source.TemplateIndex == parent.Source.TemplateIndex) < BeastCap(parent.Record[3], parent.Source.TemplateIndex)) Breed(parent);
    }

    /// <summary>Every update: the pay of the horde and the young of the beasts.</summary>
    private void StepWilds()
    {
        if (HordeIncome && _hordePay != null && UpdatesRun / HordePayUpdates > _hordePaid && Rules.HordeSlot < _participants.Length)
        {
            _hordePaid = UpdatesRun / HordePayUpdates;
            var had = AiResources(Rules.HordeSlot);
            var now = had with { First = had.First + _hordePay[0], Second = had.Second + _hordePay[1], Third = had.Third + _hordePay[2] };
            SetAiResources(Rules.HordeSlot, now); Booked?.Invoke(new(LedgerKind.Tribute, Rules.HordeSlot, _hordePay[0], _hordePay[1], _hordePay[2]));
        }
        if (!WildBeasts || _beastCap == null || UpdatesRun / BreedUpdates <= _bred) return;
        _bred = UpdatesRun / BreedUpdates;
        // One young of each kind in each forest people at a time; somebody must be left to have it.
        foreach (var kind in _fauna.Where(a => a.Alive && Breeds(a)).GroupBy(a => (Slot: a.Record[3], Template: a.Source.TemplateIndex)).OrderBy(g => g.Key).ToList())
        {
            var living = kind.OrderBy(a => a.Id).ToList(); if (living.Count >= BeastCap(kind.Key.Slot, kind.Key.Template)) continue;
            Breed(living[(int)(_bred % living.Count)]);
        }
    }

    private bool Empty(Vector2I cell) { int count = Map.Width * Map.Height, at = cell.Y * Map.Width + cell.X; for (int plane = 0; plane < 3; plane++) if (Occupancy.Cells[plane * count + at] != 0) return false; return true; }
    /// <summary>A beast of the same kind and the same participant on a free cell of the forest beside <paramref name="parent"/>, as the map would have it at the start (the record of a beast of the scenario).</summary>
    private SkirmishActor? Breed(SkirmishActor parent)
    {
        Vector2I? place = null;
        for (int ring = 1; ring <= 3 && place == null; ring++)
            for (int dy = -ring; dy <= ring && place == null; dy++)
                for (int dx = -ring; dx <= ring; dx++)
                {
                    if (Math.Max(Math.Abs(dx), Math.Abs(dy)) != ring) continue;
                    var c = parent.Cell + new Vector2I(dx, dy);
                    if (InForestCell(c) && CanStand(parent, c) && Empty(c)) { place = c; break; }
                }
        if (place is not { } cell) return null;
        int template = parent.Source.TemplateIndex; byte owner = parent.Record[3];
        var child = NewEconomyActor(template, cell, true, false, parent.Team, FaunaFile, owner);
        var r = child.Record;
        if (_fauna.FirstOrDefault(a => a.Source.TemplateIndex == template && !string.IsNullOrEmpty(a.Source.RawRecordHex)) is { } born)
        {
            var seed = Convert.FromHexString(born.Source.RawRecordHex);
            for (int i = 0x14; i < Math.Min(seed.Length, r.Length); i++) r[i] = seed[i];   // the state the script of the map begins with; the head (army, owner, place, template, size) is the new one
            r[0x0f] = seed.Length > 0x0f ? seed[0x0f] : r[0x0f];
        }
        r[0x0d] = parent.Record[0x0d];
        child.Route.Attach(_routes, r); Actors.Add(child); _fauna.Add(child);
        Occupancy.WriteFootprint(child.Parameters[3], child.Parameters[4], r[0x0d], BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(4)), BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(8)), child.Id);
        return child;
    }
}
