namespace Northwind;

/// <summary>1E4F0: allocate participant settlement states at the end of 2D9E.</summary>
public static class OriginalScenarioSettlements
{
    public static OriginalScenarioObjects.Result Load(byte[] ds, IScenarioObjectWorld world)
        => OriginalScenarioObjects.Execute(ds, world, OriginalBlockScenarioSettlements.F1E4F0);
}
