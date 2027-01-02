using Godot;
namespace Northwind;

/// <summary>NOT the original, never on in the port (docs/remake.md, «Забор не чинится», 02.01.2027, Alexandr: «Здание забора не должно автоматически ремонтироваться, да и в принципе его можно отремонтировать
/// только через завод построив поверх сломанного новый»). A fence segment of anybody is never mended: neither by itself, nor by «Ремонт», nor by the AI. The factory's fence line may be laid over the player's own
/// damaged segments: they are pulled down in the same order and the new ones take their cells (paid as new). An order of the journal.</summary>
public sealed partial class Skirmish
{
    [field: ImageDefault] public bool SolidFences { get; private set; }
    public void TakeSolidFences() { if (SolidFences) return; LogOrder("SolidFences", null); SolidFences = true; }
    public static bool IsFence(SkirmishActor a) => a.Structure && a.Index02 == FenceTemplate;
    /// <summary>The rule forbids mending this building.</summary>
    public bool Unmendable(SkirmishActor a) => SolidFences && IsFence(a);
    /// <summary>Before the factory lays a fence line: the player's damaged segments on its cells make room for the new ones.</summary>
    private int ClearBrokenFences(Vector2I from, Vector2I to)
    {
        if (!SolidFences || LineIndex != FenceTemplate) return 0;
        var raw = Convert.FromHexString(LineTemplate.RawRecordHex); var line = new HashSet<Vector2I>();
        foreach (var anchor in BridgeCells(from, to)) for (int y = 0; y < raw[4]; y++) for (int x = 0; x < raw[3]; x++) line.Add(anchor - new Vector2I(raw[3] / 2, raw[4] / 2) + new Vector2I(x, y));
        int cleared = 0;
        foreach (var fence in Actors.Where(a => a is { Team: 0, Alive: true, Removed: false } && IsFence(a) && a.ConstructionRemaining <= 0 && a.Health < a.Template.InitialCondition && line.Contains(a.Cell)).ToArray())
        { fence.Repairing = false; fence.Record[0x19] = 0; Remove(fence, false, ruin: false, now: true, ordered: true); cleared++; }
        return cleared;
    }
}
