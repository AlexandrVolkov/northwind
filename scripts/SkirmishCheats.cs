namespace Northwind;

/// <summary>The cheats of the remake (asked for by the user, 26.12); none in the port.</summary>
[Flags]
public enum SkirmishCheats
{
    None = 0, FastUnits = 1, FastBuildings = 2, FreeUnits = 4, NoMutiny = 8, OpenMap = 16, EndlessStores = 32, OneBlow = 64,
}

public sealed partial class Skirmish
{
    /// <summary>What an endless store is filled up to: metal, wood and gold; the free people.</summary>
    public const uint EndlessGoods = 99_999, EndlessPeople = 999;
    [field: ImageDefault] public SkirmishCheats Cheats { get; private set; }
    private bool Cheat(SkirmishCheats one) => (Cheats & one) != 0;

    /// <summary>The cheats from now on. It is an order of the journal, so a save repeats the battle as it was played.</summary>
    public void SetCheats(SkirmishCheats cheats)
    {
        if (cheats == Cheats) return;
        LogOrder("Cheats", null, (int)cheats); Cheats = cheats;
        if (Cheat(SkirmishCheats.OpenMap)) { EnsureFog(); byte seen = (byte)~(1 << Rules.PlayerSlot); for (int i = 0; i < FogMap.Length; i++) FogMap[i] &= seen; }   // the map stays open afterwards
        FillStores();
    }
    private void FillStores()
    {
        if (Cheat(SkirmishCheats.EndlessStores) && (Metal < EndlessGoods || Wood < EndlessGoods || Gold < EndlessGoods || FreePeople < EndlessPeople))
            SetResources(new(Math.Max(Metal, EndlessGoods), Math.Max(Wood, EndlessGoods), Math.Max(Gold, EndlessGoods), Math.Max(FreePeople, EndlessPeople)));
    }
    /// <summary>Before every walk of the objects: the stores are full, a paid unit and a laid building of the player have one step left.</summary>
    private void CheatStep()
    {
        if (Cheats == SkirmishCheats.None) return;
        FillStores(); if ((Cheats & (SkirmishCheats.FastUnits | SkirmishCheats.FastBuildings)) == 0) return;
        foreach (var b in Actors)
        {
            if (b.Team != 0 || !b.Structure || !b.Alive) continue;
            if (b.ConstructionRemaining > 0)
            { if (Cheat(SkirmishCheats.FastBuildings)) { b.Record[0x19] = (byte)Math.Min(127, (int)b.Template.InitialCondition); b.Record[0x16] = b.Parameters[0x57]; } }
            else if (Cheat(SkirmishCheats.FastUnits) && b.Record.Length >= 0x29 && b.Record[0x15] != 0 && QueuedTemplate(b) is { } unit) { b.Record[0x27] = (byte)unit.InitialCondition; b.Record[0x28] = 0xfe; }
        }
    }
    /// <summary>A blow of the participant has landed on the object: with the cheat it is the last one for an enemy and for everybody it has hurt.</summary>
    private void OneBlow(byte owner, SkirmishActor? victim, int health)
    {
        Wounded(victim, _striker);
        if (!Cheat(SkirmishCheats.OneBlow) || victim is not { Alive: true } || owner != Rules.PlayerSlot || victim.Record[3] == owner) return;
        if (victim.Health < health || Diplomacy.AtWar(owner, victim.Record[3])) victim.Health = 0; // C167: includes the optional full counter.
    }
}
