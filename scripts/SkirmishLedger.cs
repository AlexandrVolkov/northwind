using System.Buffers.Binary;
namespace Northwind;

/// <summary>What a line of the ledger is about (<see cref="Skirmish.Booked"/>).</summary>
public enum LedgerKind { Mined, Tax, Wages, Army, Build, Repair, Research, Found, Tribute, Made, Lost, Demolished, Passed, MutinyBegins, MutinyEnds, Slain, Left, Trade }
/// <summary>A change of the stores of the participant <paramref name="Slot"/> (what goes out is below zero) or what became of <paramref name="Actor"/>: then the goods are its price and <paramref name="Other"/> the participant it goes to. Slain: the participant <paramref name="Slot"/> has killed <paramref name="Actor"/> by the hand of the object whose id is <paramref name="Other"/>. Left: the actor goes to another map.</summary>
public readonly record struct LedgerLine(LedgerKind Kind, int Slot, long Metal, long Wood, long Gold, SkirmishActor? Actor = null, int Other = -1);

public sealed partial class Skirmish
{
    /// <summary>NOT the original's: tells of every income, payment and loss of every participant. Null in the port; a listener (the statistics of the remake) reads and changes nothing in the world.</summary>
    [ImageDefault] internal Action<LedgerLine>? Booked;

    private void Book(LedgerKind kind, int slot, ResourceQuad before, ResourceQuad after)
    { if (Booked != null && before != after) Booked(new(kind, slot, (long)after.First - before.First, (long)after.Second - before.Second, (long)after.Third - before.Third)); }
    private void BookOf(LedgerKind kind, SkirmishActor actor, int other = -1)
    { if (Booked == null) return; var p = PriceOf(actor); Booked(new(kind, actor.Record[3], p.First, p.Second, p.Third, actor, other)); }
    /// <summary>What the object cost when it was made.</summary>
    public ResourceQuad PriceOf(SkirmishActor actor) => actor.Smithy ? SmithyPrice : actor.TowerKind != TowerKind.Plain ? TowerPrice(actor.TowerKind) : Price(actor.Template);
    internal static ResourceQuad PurseIn(ReadOnlySpan<byte> participant) => new(BinaryPrimitives.ReadUInt32LittleEndian(participant[0x18..]), BinaryPrimitives.ReadUInt32LittleEndian(participant[0x1c..]),
        BinaryPrimitives.ReadUInt32LittleEndian(participant[0x20..]), BinaryPrimitives.ReadUInt32LittleEndian(participant[0x24..]));

    // ---- who has killed whom: only while somebody listens; the world does not read it ----
    /// <summary>The object whose blow or shot is landing now; 0: none.</summary>
    [ImageSkip] private uint _striker;
    /// <summary>The shots in the air and the fires they have lit, with the id of the shooter. A shot of a loaded save has none.</summary>
    [ImageSkip] private Dictionary<byte[], uint>? _shots;
    [ImageSkip] private Dictionary<SkirmishActor, uint>? _burntBy;
    /// <summary>The hands that have left a man with a health of 2 or less: he bleeds to death by himself (the vitals of 90EF) unless he is healed.</summary>
    [ImageSkip] private Dictionary<SkirmishActor, uint>? _woundedBy;
    /// <summary>The fallen that lie in their place until their turn: a second arrow does not kill them again.</summary>
    [ImageSkip] private HashSet<SkirmishActor>? _slain;
    private void Shot(byte[] record)
    {
        if (Booked == null || _striker == 0) return; _shots ??= new(ReferenceEqualityComparer.Instance);
        if (_shots.Count >= 128) { var flying = new HashSet<byte[]>(Stones, ReferenceEqualityComparer.Instance); foreach (var gone in _shots.Keys.Where(r => !flying.Contains(r)).ToList()) _shots.Remove(gone); }
        _shots[record] = _striker;
    }
    private uint ShotBy(byte[] record) => _shots?.GetValueOrDefault(record) ?? 0;
    private void Burnt(SkirmishActor actor) { if (Booked != null && _striker != 0 && actor.Alive) (_burntBy ??= [])[actor] = _striker; }
    private uint BurntBy(SkirmishActor actor) => _burntBy?.GetValueOrDefault(actor) ?? 0;
    private void Wounded(SkirmishActor? victim, uint by) { if (Booked != null && by != 0 && victim is { Alive: true, Structure: false, Health: <= 2 }) (_woundedBy ??= [])[victim] = by; }
    private void BledToDeath(SkirmishActor target)
    {
        if (_woundedBy == null || !_woundedBy.Remove(target, out uint by)) return;
        uint now = _striker; _striker = by; BookSlain(target); _striker = now; if (_woundedBy.Count > 64) foreach (var well in _woundedBy.Keys.Where(a => a.Removed || a.Health > 2).ToList()) _woundedBy.Remove(well);
    }
    private void BookSlain(SkirmishActor target)
    {
        if (Booked == null || _striker == 0 || target.Removed || ActorOf(_striker) is not { } by || by.Record[3] == target.Record[3] || !(_slain ??= []).Add(target)) return;
        Booked(new(LedgerKind.Slain, by.Record[3], 0, 0, 0, target, (int)_striker)); if (_slain.Count > 64) _slain.RemoveWhere(a => a.Removed);
    }
}
