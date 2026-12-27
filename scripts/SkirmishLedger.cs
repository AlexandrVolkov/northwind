using System.Buffers.Binary;
namespace Northwind;

/// <summary>What a line of the ledger is about (<see cref="Skirmish.Booked"/>).</summary>
public enum LedgerKind { Mined, Tax, Wages, Army, Build, Repair, Research, Found, Tribute, Made, Lost, Demolished, Passed, MutinyBegins, MutinyEnds }
/// <summary>A change of the stores of the participant <paramref name="Slot"/> (what goes out is below zero) or what became of <paramref name="Actor"/>: then the goods are its price and <paramref name="Other"/> the participant it goes to.</summary>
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
}
