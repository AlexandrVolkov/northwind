using static System.Buffers.Binary.BinaryPrimitives;

namespace Northwind;

/// <summary>LE:1 3221 and the post-mission route through 18741. Resume after each host service.
/// Assumes menu assets load, history was shown and the normal (non-demo) mission is selected.</summary>
public static class OriginalCampaignTransitions
{
    public readonly record struct Service(uint Address, uint Argument = 0);

    // The host polls input at 114E8, writes the map widget result to 9FCD and handles
    // the loading screen at 186C6. The last event is the next dispatcher, 30FA or 18C7F.
    public static IEnumerable<Service> AfterMission(byte[] ds)
    {
        byte state = ds[0x1ec6];
        if (state == 5)
        {
            yield return new(0x14201);
            yield return new(0x371b);
            yield return new(0x37a8);
            yield return new(0x3c61);
            yield return new(0x2cda);
            yield return new(0x30fa);
            yield break;
        }
        if (state is not (4 or 0xff)) throw new ArgumentOutOfRangeException(nameof(state));
        yield return new(0x3c61);
        yield return new(state == 4 ? 0x14201u : 0xfec6u);
        yield return new(state == 4 ? 0xfec6u : 0x14201u);
        yield return new(0x371b);
        yield return new(0x37a8);
        yield return new(0x15450);
        if (state == 0xff) yield return new(0x11460);

        yield return new(0x1cc4e);
        yield return new(0x1cc71);
        WriteUInt32LittleEndian(ds.AsSpan(0x9fc9), uint.MaxValue);
        uint font = ReadUInt32LittleEndian(ds.AsSpan(0x19ee));
        WriteUInt32LittleEndian(ds.AsSpan(0x9fc3), font);
        if (state == 4)
        {
            yield return new(0x1cc83, 8);
            yield return new(0x3df2);
        }
        yield return new(0x1894d);
        WriteUInt32LittleEndian(ds.AsSpan(0x19ee), ReadUInt32LittleEndian(ds.AsSpan(0xa087)));
        yield return new(0x14201);
        yield return new(0x1cc4e);
        yield return new(0x1cc71);
        ds[0x9fc7] = 0;
        yield return new(0x1cbf7, 5);
        if (state == 0xff)
        {
            yield return new(0x18c7f);
            yield break;
        }

        yield return new(0x193a9);
        WriteUInt16LittleEndian(ds.AsSpan(0x2c2), ReadUInt16LittleEndian(ds.AsSpan(0x90c9)));
        yield return new(0x1cc83, 8);
        WriteUInt32LittleEndian(ds.AsSpan(0x19ee), font);
        yield return new(0x6c66, 0xb8bb);
        yield return new(0x6c66, (uint)(0xa0ac + 0x182*ds[0x9fce] + 0x22 + 0x16*ds[0x1972]));
        yield return new(0x3df2);
        yield return new(0x19cd5);
        WriteUInt32LittleEndian(ds.AsSpan(0x19ee), ReadUInt32LittleEndian(ds.AsSpan(0xa087)));
        ds[0x9fcd] = 0;
        WriteUInt32LittleEndian(ds.AsSpan(0xc94f), 0);
        uint saved = ReadUInt32LittleEndian(ds.AsSpan(0xa0aa));
        ds[0xa0aa] = 0;
        uint resources = ReadUInt32LittleEndian(ds.AsSpan(0xa09b));
        yield return new(0x19983);
        yield return new(0x1cc83, 6);
        yield return new(0x1cca6);
        yield return new(0x18da5);
        yield return new(0x1a0dd);
        yield return new(0x1a0c2, 0);
        WriteUInt16LittleEndian(ds.AsSpan(0x1c35), 0);
        do
        {
            yield return new(0x3db5);
            yield return new(0x114e8);
            yield return new(0x1a10e);
            yield return new(0x1a0c2, 2);
            yield return new(0x3d67);
            yield return new(0x3df2);
            yield return new(0x3d40);
            yield return new(0x1a0c2, 3);
            yield return new(0x1a0c2, 1);
            ushort key = ReadUInt16LittleEndian(ds.AsSpan(0x1c35));
            if (key == 1) ds[0x9fcd] = 1;
            else if (key != 0 && key != 0x39) ds[0x9fcd] = 2;
        } while (ds[0x9fcd] is not (1 or 2));
        if (ds[0x9fcd] == 1)
        {
            ds[0x1ec6] = 0;
            ds[0xa0a7] = 0xff;
        }
        yield return new(0x1a0f2);
        yield return new(0x199a4);
        WriteUInt32LittleEndian(ds.AsSpan(0xa09b), resources);
        WriteUInt32LittleEndian(ds.AsSpan(0xa0aa), saved);
        yield return new(0x1cc71);
        yield return new(0x1cc4e);
        if (ds[0xa0a7] == 0xff)
        {
            yield return new(0x1cbf7, 5);
            yield return new(0x18c7f);
            yield break;
        }
        yield return new(0x186c6, 0x117);
        yield return new(0x3eea);
        yield return new(0x18b2c);
        yield return new(0x15450);
        yield return new(0x3df2);
        yield return new(0x14bb1);
        WriteUInt32LittleEndian(ds.AsSpan(0x9fa1), 0);
        WriteUInt32LittleEndian(ds.AsSpan(0x19ee), font);
        yield return new(0x30fa);
    }
}
