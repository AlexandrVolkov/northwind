namespace Northwind;

/// <summary>420D: allocate three cell planes and fog, using the original byte multiplication.</summary>
public static class OriginalScenarioPlanes
{
    public static OriginalScenarioObjects.Result Load(byte[] ds, IScenarioObjectWorld world)
        => OriginalScenarioObjects.Execute(ds, world, OriginalBlockG40C4B.F420D);
}
