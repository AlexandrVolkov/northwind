namespace Northwind;

/// <summary>LE:1 8585..85E1. BL and ZF are consumed by the action dispatcher.</summary>
public static class OriginalWorkerCycle
{
    public static (byte Bl, bool Zf) Harvest(byte[] r, byte[] workerTemplate, byte actionFlags,
        Action<byte, byte> clearTimber, IUnitScriptWorld world,
        Func<byte, byte, (uint WrkBase, uint Script, uint Flags)> template, ref uint scriptAddress)
    {
        if ((r[0x34] & 31) != 0)
        {
            OriginalForestryRules.AdvanceWork(r, workerTemplate);
            return (1, (actionFlags & 0x40) != 0); // 84E4
        }
        if (OriginalForestryRules.FinishLoad(r)) clearTimber(r[0x32], r[0x33]);
        // 85D5 also applies on a refused grant.
        OriginalGoodsDispatch.Grant(world, r, 3, template, ref scriptAddress);
        OriginalForestryRules.ApplyLoadModifier(r);
        return (0, true);
    }

    /// <summary>90E9 falls through to 9210 unless the entry health dispatches to 95D3.</summary>
    public static void Update(byte[] record, byte[] template, byte tick, uint[] cells, byte[] properties,
        OriginalTerrainCatalog random, IVitalsWorld vitals, IMotionWorld world, uint address)
    {
        if (OriginalCombatRules.Vitals(record, template, tick, world.MapWidth, world.MapHeight,
            cells, properties, random, vitals) == VitalsResult.Dead)
            world.Die();
        else new OriginalUnitMotion(world).Step(record, template, address);
    }

    /// <summary>8A7F calls the receiver's AH=5 validator only for nonzero references.</summary>
    public static WorkerApproachResult Approach(byte[] visitor, byte[] receiver, byte[] own, byte[] target,
        uint widthPixels, uint heightPixels, Func<byte[], byte[], byte[], bool>? validate = null)
    {
        bool allowed = false;
        if (BitConverter.ToUInt32(visitor, 0x1c) != 0 && receiver.Length != 0)
        {
            allowed = validate != null ? validate(receiver, visitor, own) : (receiver[0], receiver[14]) switch
            {
                (2, 2) => OriginalOreRules.CastleAccepts(receiver, visitor, own),
                (2, 4) => OriginalWorkerApproach.AcceptsVisitor(own),
                (2, 6) => OriginalOreRules.MineAccepts(own),
                _ => throw new ArgumentException("Provide the receiver's WRK AH=5 validator")
            };
        }
        return OriginalWorkerApproach.Step(visitor, receiver, own, target, widthPixels, heightPixels, allowed);
    }
}
