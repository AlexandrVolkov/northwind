namespace Northwind;

/// <summary>The tribute out of turn (NOT the original's, asked for by the user, 27.12; <see cref="SkirmishRules.ExtraTribute"/>, off in the port): the player takes what the next tax would bring at once, without the wages and without moving the usual term.
/// After it <see cref="TributeEvery"/> usual collections must pass; more of them do not give a second one.</summary>
public sealed partial class Skirmish
{
    public const int TributeEvery = 10;
    /// <summary>The usual collections left until the button works again. It goes with the leader from map to map, like the levels of the smithy.</summary>
    [field: ImageDefault] public int TributeWait { get; private set; }
    /// <summary>What the people of the player pay at a collection: the metal and the wood (as much of each), the gold (21EAC..21EBA). The church of a level adds to the gold (SkirmishGrades.cs). The forecast and the tribute out of turn both read it.</summary>
    public (int Goods, int Gold) TributeNow => ((int)TaxGoods((byte)Rules.PlayerSlot, 2 * FreePeople, Tithe(Rules.PlayerSlot, 8 * FreePeople)), (int)Tithe(Rules.PlayerSlot, 8 * FreePeople));
    /// <summary>NOT the original (docs/remake.md, asked for by the user, 28.12: the tax gave almost only gold): the player gets metal and wood, each, at 30 % of the gold of his tax. An order of the journal, so it works in the maps begun before it.</summary>
    [field: ImageDefault] public bool EvenTax { get; private set; }
    public const int EvenTaxPercent = 30;
    public void TakeEvenTax() { if (EvenTax) return; LogOrder("EvenTax", null); EvenTax = true; }
    internal uint TaxGoods(byte participant, uint goods, uint gold) => EvenTax && participant == Rules.PlayerSlot ? gold * EvenTaxPercent / 100 : goods;
    /// <summary>What the soldiers get at a collection (21EDC).</summary>
    public int WagesNow => Rules.PlayerSlot < _aiBlocks.Length && _aiBlocks[Rules.PlayerSlot] is { } block ? 16 * (int)System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(block.AsSpan(0x19ed)) : 0;
    public bool CanCollectTribute => Rules.ExtraTribute && TributeWait == 0 && FreePeople > 0 && !Paused && Outcome == "";
    public bool CollectTribute()
    {
        LogOrder("Tribute", null); if (!CanCollectTribute) return false; var (goods, gold) = TributeNow; var had = Resources;
        SetWallet(0, new(had.First + (uint)goods, had.Second + (uint)goods, had.Third + (uint)gold, had.Fourth)); TributeWait = TributeEvery;
        Booked?.Invoke(new(LedgerKind.Tax, (byte)Rules.PlayerSlot, goods, goods, gold)); return true;
    }
    /// <summary>The leader comes to another map: the term goes on there.</summary>
    public void TakeTributeWait(int left) { if (!Rules.ExtraTribute || left == TributeWait) return; LogOrder("TributeWait", null, left); TributeWait = left; }
}
