using System;

namespace Northwind;

/// <summary>14771 with real filesize, aligned allocation and message helpers; diagnostic drawing disabled.</summary>
public static class OriginalScenarioAmbient
{
    public static OriginalScenarioObjects.Result Load(byte[] ds, IScenarioObjectWorld world)
    {
        if (ds[0x908d] != 0) throw new ArgumentException("Diagnostic drawing is not bound by this loader stage", nameof(ds));
        return OriginalScenarioObjects.Execute(ds, world, OriginalBlockPixel.F14771);
    }
}
