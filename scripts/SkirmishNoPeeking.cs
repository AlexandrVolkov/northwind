using Godot;
namespace Northwind;

/// <summary>NOT the original (docs/remake.md, «ИИ без подглядывания», asked for by the user, 29.12; off in the port). The original's settlement sends its army against the whole land of the player (+63..+66) as if it
/// knew it. Here it goes against the buildings of the player its own people have seen (its bit of the fog is clear), and it does not plan a war of <see cref="Hostile"/> before it has seen one. Wars it did not plan
/// (of the scenario, of the player) still go against the whole land: the player came to it. An order of the journal, switched in the settings of the remake.</summary>
public sealed partial class Skirmish
{
    [field: ImageDefault] public bool NoPeeking { get; private set; }
    public void SetNoPeeking(bool on) { if (NoPeeking == on) return; LogOrder("NoPeeking", null, on ? 1 : 0); NoPeeking = on; }
    /// <summary>The cell has been seen by the people of <paramref name="slot"/> (its bit of [18DA] is clear).</summary>
    public bool SeenBy(int slot, Vector2I cell)
    {
        if (!Inside(cell) || slot < 0 || slot > 7) return false; int i = cell.Y * Map.Width + cell.X;
        return FogMap.Length == 0 || i >= FogMap.Length || (FogMap[i] & (1 << slot)) == 0;
    }
    private IEnumerable<SkirmishActor> SeenHomes(int me, int enemy) => Actors.Where(a => a.Alive && a.Structure && !a.Removed && a.Record[3] == enemy && SeenBy(me, a.Cell));
    /// <summary>The people has seen a building of the player.</summary>
    public bool KnowsHome(int me) => SeenHomes(me, Rules.PlayerSlot).Any();
    /// <summary>The land a march of <paramref name="me"/> holds against <paramref name="enemy"/>: the cells of the buildings it has seen, or the whole land of the census.</summary>
    internal (byte X0, byte Y0, byte X1, byte Y1) EnemyArea(byte me, byte enemy)
    {
        var block = _aiBlocks[enemy]; var whole = (block[0x63], block[0x64], block[0x65], block[0x66]);
        if (!NoPeeking || enemy != Rules.PlayerSlot) return whole;
        var seen = SeenHomes(me, enemy).Select(a => a.Cell).ToList(); if (seen.Count == 0) return whole;
        return ((byte)seen.Min(c => c.X), (byte)seen.Min(c => c.Y), (byte)seen.Max(c => c.X), (byte)seen.Max(c => c.Y));
    }
}
