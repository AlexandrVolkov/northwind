using System;
using System.Buffers.Binary;

namespace Northwind;

/// <summary>Whole 2D9E using one register, stack, DOS-handle and allocation context.
/// LE:3 is stored separately; its queue and handler pointers use canonical segment offsets.</summary>
public static class OriginalScenarioLoad
{
    public static OriginalScenarioObjects.Result Load(byte[] ds,IScenarioObjectWorld world,uint l3Base,uint fsBase)
        =>Execute(ds,world,l3Base,fsBase,false);

    /// <summary>FC63 with the real 2D9E. Requires the save filename at 2B8 and a writable file backend.</summary>
    public static OriginalScenarioObjects.Result ReadState(byte[] ds,IScenarioObjectWorld world,uint l3Base,uint fsBase)
        =>Execute(ds,world,l3Base,fsBase,true);

    /// <summary>3396: read the episode and prepare its army modules before map loading.</summary>
    public static OriginalScenarioObjects.Result LoadEpisode(byte[] ds,IScenarioObjectWorld world,uint l3Base)
        =>Execute(ds,world,l3Base,0,false,OriginalBlockLoad.F3396);

    private static OriginalScenarioObjects.Result Execute(byte[] ds,IScenarioObjectWorld world,uint l3Base,uint fsBase,bool readState,Action<X86State>? entry=null)
    {
        _=ds.AsSpan(checked((int)l3Base),0xf189);_=ds.AsSpan(checked((int)fsBase),0x1000);
        if(entry is null&&(ds[(int)l3Base+0x908d]!=0||BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan(0x1cad))==uint.MaxValue))
            throw new ArgumentException("Map-loading diagnostic display is not bound",nameof(ds));
        uint Map(uint a)=>a is >=0x3e00 and <0xf189||a<=2||a is >=5 and <=8||a==0x12||a==0x4c||a is >=0x3cda and <=0x3cdd||readState&&a is >=0x3cfc and <=0x3d13?l3Base+a:a;
        return OriginalScenarioObjects.Execute(ds,world,entry??(readState?OriginalBlockSave.FFC63:OriginalBlockRest.F2D9E),Map,l3Base,fsBase);
    }
}
