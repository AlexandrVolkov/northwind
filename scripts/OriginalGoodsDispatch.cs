namespace Northwind;

/// <summary>LE:1 123D3 and the inventory branch of 1243A.</summary>
public static class OriginalGoodsDispatch
{
    // The native return is not a boolean. In particular a refused zero cargo can leave AL=0 with ZF clear.
    public static (byte Al, bool Zf) Grant(IUnitScriptWorld world, byte[] recipient, byte cargo,
        Func<byte, byte, (uint WrkBase, uint Script, uint Flags)> template, ref uint scriptAddress)
    {
        if ((sbyte)recipient[25] <= 0) return (255, false);
        byte army = recipient[0];
        var (wrk, script, flags) = template(army, recipient[14]);
        scriptAddress = wrk + script;
        if ((flags & 0x20000) == 0) return (255, false);
        switch (army, script)
        {
            case (1, 0xa77):
            case (2, 0x7f5):
                if (recipient[0x31] != 0 || cargo is < 1 or > 3) return (cargo, false);
                if (army == 1) OriginalUnitScript.Worker(world, recipient, 7, 0, 0, cargo);
                else OriginalUnitScript.Worker2(world, recipient, 7, 0, 0, cargo);
                return (0, true);
            case (3, 0x2a6b or 0x2c6d): return (1, false);
            default: return (cargo, false); // other shipped receivers ignore event 7
        }
    }

    // Called after the AH=2 handler has declined to consume the item.
    public static (byte Al, bool Zf) Store(IItemWorld world, byte item, int owner,
        OriginalInventoryWindow? window, byte[][] entries)
    {
        var inventory = world.Inventory(owner);
        int slot = inventory.AsSpan(0, OriginalItemRules.Slots).IndexOf((byte)0);
        if (slot < 0) return (255, false);
        inventory[slot] = item;
        if (owner == world.PlayerOwner)
        {
            if (window == null) world.Message();
            else window.Open((byte)owner, inventory, entries);
            world.Sound(0x13);
        }
        return (0, true);
    }
}
