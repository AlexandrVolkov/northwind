namespace Northwind;

/// <summary>LE:1 1495C and 149C3. Use one instance per map and pass Weights to OriginalStereoMixer.</summary>
public sealed class OriginalAmbientWeights
{
    private readonly MapData _map;
    private readonly byte[] _properties;
    private readonly byte[] _weights = new byte[32];
    public ReadOnlySpan<byte> Weights => _weights;
    public int CameraX { get; private set; } = -1;
    public int CameraY { get; private set; } = -1;

    public OriginalAmbientWeights(MapData map)
    {
        _map = map;
        _properties = Convert.FromHexString(map.SegmentPropertiesHex);
    }

    public void Update(int x, int y, bool enabled, bool active)
    {
        if (!enabled || !active || (x == CameraX && y == CameraY)) return;
        if (x < 0 || y < 0 || x+14 >= _map.Width || y+7 >= _map.Height)
            throw new ArgumentOutOfRangeException(nameof(x), "Listener outside map");
        Count(x, y+7, _weights.AsSpan(0, 16));
        Count(x+14, y+7, _weights.AsSpan(16));
        CameraX = x;
        CameraY = y;
    }

    private void Count(int x, int y, Span<byte> bins)
    {
        bins.Clear();
        int right = Math.Min(x+12, _map.Width), bottom = Math.Min(y+12, _map.Height);
        for (int row = Math.Max(0, y-12); row < bottom; row++)
            for (int col = Math.Max(0, x-12); col < right; col++)
            {
                int tile = (int)(_map.Cells[row*_map.Width+col] & 0xffff);
                int index = _properties[8*tile+1] >> 4;
                if (bins[index] < 128) bins[index]++;
            }
        for (int i = 0; i < bins.Length; i++)
            if (bins[i] < 10) bins[i] = 0;
    }
}
