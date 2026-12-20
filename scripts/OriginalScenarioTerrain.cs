namespace Northwind;

/// <summary>37F5: MAP/SEG loading, using the restored instruction translation.</summary>
public static class OriginalScenarioTerrain
{
    public static OriginalScenarioObjects.Result Load(byte[] ds, IScenarioObjectWorld world)
        => OriginalScenarioObjects.Execute(ds, world, OriginalBlockScenarioAssets.F37F5);
}
