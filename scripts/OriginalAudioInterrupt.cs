namespace Northwind;

/// <summary>LE:1 14223. Host owns the stack and vectors. The mix callback receives the DMA count.</summary>
public static class OriginalAudioInterrupt
{
    public static void Run(byte[] memory, Action chain, Func<uint> dma, Action acknowledge, Action<uint> mix)
    {
        chain();
        if (memory[0x7087] == 1)
        {
            acknowledge();
            return;
        }
        memory[0x7087]++;
        try
        {
            uint count = dma();
            acknowledge();
            mix(count);
        }
        finally
        {
            memory[0x7087]--;
        }
    }

    /// <summary>13849. Tick source is the wrapping byte at 19E4.</summary>
    public static IEnumerable<byte> Release(uint block, Func<byte> tick, Action<uint, uint> service)
    {
        if (block == 0) yield break;
        service(0x136d7, 0);
        service(0x14201, 0);
        byte start = tick();
        while (unchecked((byte)(tick() - start)) < 50) yield return start;
        service(0x134e2, block);
        service(0x139b9, block);
        service(0x14aa7, 0);
    }
}
