using System;
using System.Buffers.Binary;

namespace Northwind;

/// <summary>Whole 2D9E using one register, stack, DOS-handle and allocation context.
/// LE:3 is stored separately; its queue and handler pointers use canonical segment offsets.</summary>
public static class OriginalScenarioLoad
{
    public static OriginalScenarioObjects.Result Load(byte[] ds,IScenarioObjectWorld world,uint l3Base,uint fsBase)
    {
        _=ds.AsSpan(checked((int)l3Base),0xf189);_=ds.AsSpan(checked((int)fsBase),0x1000);
        if(ds[(int)l3Base+0x908d]!=0||BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan(0x1cad))==uint.MaxValue)
            throw new ArgumentException("Map-loading diagnostic display is not bound",nameof(ds));
        uint Map(uint a)=>a is >=0x3e00 and <0xf189||a<=2||a is >=5 and <=8||a==0x12||a==0x4c||a is >=0x3cda and <=0x3cdd?l3Base+a:a;
        return OriginalScenarioObjects.Execute(ds,world,OriginalBlockRest.F2D9E,Map,l3Base,fsBase);
    }
}
