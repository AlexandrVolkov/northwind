namespace Northwind;

/// <summary>Persistent viewport damage and 640×480 banked screen transfers.</summary>
public sealed class OriginalSpriteRefresh
{
    public byte[] View { get; } = new byte[28*28];
    public byte[] Screen { get; } = new byte[40*30];
    private int bank = -1;

    // 3F79, both before terrain restoration and after drawing objects.
    public void Merge()
    {
        for (int y = 0; y < 28; y++)
            for (int x = 0; x < 28; x++)
                Screen[41+y*40+x] |= View[y*28+x];
    }

    // 390E. One terrain cell covers four damage flags.
    public void Restore(byte[] frame, uint[] map, int stride, int cameraX, int cameraY, byte[] tiles, byte mode)
    {
        if (mode == 9) return;
        for (int y = 0; y < 14; y++)
        for (int x = 0; x < 14; x++)
        {
            int i = y*56+x*2;
            if ((View[i]|View[i+1]|View[i+28]|View[i+29]) == 0) continue;
            View[i] = View[i+1] = View[i+28] = View[i+29] = 0;
            int tile = (int)(map[(cameraY+y)*stride+cameraX+x] & 65535);
            for (int row = 0; row < 32; row++)
                Array.Copy(tiles, tile*1024+row*32, frame, (16+y*32+row)*640+16+x*32, 32);
        }
    }

    // 3DF2 greedily extends the first horizontal run downwards.
    public void Present(byte[] frame, byte[] visible, Action<int,int,int>? transfer = null, Action<int>? select = null)
    {
        void Select(int next)
        {
            if (next == bank) return;
            bank = next;
            select?.Invoke(bank);
        }
        for (int i = 0; i < Screen.Length; i++)
        {
            if (Screen[i] == 0) continue;
            int w = 1, h = 0;
            while (i%40+w < 40 && Screen[i+w] != 0) w++;
            for (int j = i; j < Screen.Length && !Screen.AsSpan(j,w).Contains((byte)0); j += 40)
            {
                Array.Clear(Screen, j, w);
                h++;
            }
            int pos = i/40*16*640+i%40*16;
            transfer?.Invoke(pos, w*16, h*16);
            for (int row = 0; row < h*16; row++, pos += 640)
            {
                Select(pos >> 16);
                Array.Copy(frame, pos, visible, pos, w*16);
                // 3E77 advances the bank even when no tail bytes remain.
                Select((pos+w*16) >> 16);
            }
        }
    }
}
