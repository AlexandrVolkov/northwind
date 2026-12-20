namespace Northwind;

/// <summary>3B23 with real 36F0/14CD7: read WORK.SPR and optional WORK.FX.</summary>
public static class OriginalScenarioResources
{
    public static OriginalScenarioObjects.Result Load(byte[] ds, IScenarioObjectWorld world)
        => OriginalScenarioObjects.Execute(ds, world, OriginalBlockScenarioAssets.F3B23);
}
