using System.Buffers.Binary;

namespace Northwind;

/// <summary>FC63 outputs in the current map's address space. Views alias the live data segment.</summary>
public sealed class OriginalSaveLoad
{
    public readonly record struct Block(string Name, ReadOnlyMemory<byte> Bytes);
    public IReadOnlyList<Block> Blocks { get; }
    public int ExtraCursor { get; }

    public static OriginalSaveLoad? Read(byte[] ds, ISaveDos dos, IStateReadWorld map)
        => new OriginalStateReader(ds, dos, map).Read() ? new(ds) : null;

    /// <summary>Read through the translated FC63 and real map loader, with separate LE:3/FS.</summary>
    public static OriginalSaveLoad? ReadMap(byte[] ds,IScenarioObjectWorld files,uint l3Base,uint fsBase)
        =>OriginalScenarioLoad.ReadState(ds,files,l3Base,fsBase).Carry?null:new(ds);

    private OriginalSaveLoad(byte[] ds)
    {
        int Address(int p) => BinaryPrimitives.ReadInt32LittleEndian(ds.AsSpan(p));
        var blocks = new List<Block>();
        void Add(string name, int p, int length) => blocks.Add(new(name, ds.AsMemory(Address(p), length)));

        // MUL byte [18DE] squares the width even when the height differs.
        int cells = ds[0x18de] * ds[0x18de];
        Add("participants", 0x696, 0xf50);
        Add("fog", 0x18da, cells);
        Add("cells", 0x18ee, cells * 4);
        Add("planes", 0x18ce, cells * 12);
        Add("pool", 0x6aa, ds[0x6c6] << 16);
        Add("routes", 0x6b6, ds[0x6c6] << 13);
        Add("extra", 0x6b2, 0x8000);
        Add("settlements", 0x6ba, ds[0x6c8] * 0x1a35);
        for (int i = 0; i < ds[0x6c7]; i++)
        {
            int p = 0x6ca + i * 0x56;
            Add($"army-{i}", p + 0x51, Address(p) - Address(p + 0x51));
        }
        ExtraCursor = Address(0x19e0);
        Blocks = blocks.AsReadOnly();
    }
}
