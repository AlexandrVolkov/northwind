namespace Northwind;

// LE:1 1DCE4, 1DD88. Marker origins use ground coordinates even for elevated sprites.
internal static class SpriteMarkers
{
    private static byte Color(OriginalSpriteRenderer.Item item) =>
        item.Health > item.MaximumHealth / 2 ? (byte)0xb0 :
        item.Health > item.MaximumHealth / 4 ? (byte)0x31 : (byte)0xfe;

    // 1D970 calls 3F32 once per contour list using the extrema of accepted segments.
    private struct Bounds()
    {
        private int left = 448, top = 448, right = -1, bottom = -1;

        public void Include(int x, int y)
        {
            left = Math.Min(left, x);
            top = Math.Min(top, y);
            right = Math.Max(right, x);
            bottom = Math.Max(bottom, y);
        }

        public readonly void Mark(byte[]? dirty) => OriginalSpriteRenderer.Mark(dirty, left, top, right, bottom);
    }

    // AE57, 1DB64: signed coordinates from LE:2 27F5 and 281B, scaled by footprint/2.
    public static void PreparePlacement(byte[] ds, int width, int height)
    {
        ReadOnlySpan<short> valid = [27,31, 31,27, 31,-27, 27,-31, -27,-31, -31,-27, -31,27, -27,31, 27,31];
        ReadOnlySpan<short> invalid = [31,31, 31,-31, -31,-31, -31,31, 31,31, 31,-31, -31,31, -31,-31, 31,31];
        Scale(valid, 0x279c);
        Scale(invalid, 0x27c4);
        void Scale(ReadOnlySpan<short> path, int offset)
        {
            for (int i = 0; i < path.Length; i++)
                BitConverter.TryWriteBytes(ds.AsSpan(offset+2*i), (short)((path[i]*((i&1)==0 ? width : height)) >> 1));
            BitConverter.TryWriteBytes(ds.AsSpan(offset+2*path.Length), short.MinValue);
        }
    }

    public static void Placement(byte[] frame, byte[]? dirty, byte[] ds, bool allowed, int x, int y)
    {
        int start = allowed ? 0x279c : 0x27c4;
        byte color = allowed ? (byte)0xfd : (byte)0xfe;
        Bounds bounds = new();
        for (int p = start; BitConverter.ToInt16(ds, p+4) != short.MinValue; p += 4)
            Line(frame, color, ref bounds, x+BitConverter.ToInt16(ds, p), y+BitConverter.ToInt16(ds, p+2),
                x+BitConverter.ToInt16(ds, p+4), y+BitConverter.ToInt16(ds, p+6));
        bounds.Mark(dirty);
    }

    public static void Hidden(byte[] frame, OriginalSpriteRenderer.Item item, byte[]? dirty)
    {
        Bounds bounds = new();
        byte color = Color(item);
        int x = item.X, y = item.Y;
        Line(frame, color, ref bounds, x-5, y-5, x+5, y-5);
        Line(frame, color, ref bounds, x+5, y-5, x, y+5);
        Line(frame, color, ref bounds, x, y+5, x-5, y-5);
        bounds.Mark(dirty);
    }

    public static void Selected(byte[] frame, OriginalSpriteRenderer.Item item, byte viewer, uint allies, byte[]? dirty)
    {
        int divisor = (item.TemplateFlags & 8) != 0 ? 4 : 2;
        int width = item.Width - item.Width / divisor, height = item.Height - item.Height / divisor;
        // 1DB64: signed product shifted right, rounding negative endpoints down.
        int X(int v) => item.X + ((v * width) >> 6);
        int Y(int v) => item.Y + ((v * height) >> 6);
        Bounds bounds = new();
        byte color = Color(item);
        bool ally = item.Owner != viewer && (allies & (1u << item.Owner)) != 0;
        for (int sy = 1; sy >= -1; sy -= 2)
        {
            if (viewer != item.Owner && !ally)
            {
                Line(frame, color, ref bounds, X(-32), Y(25*sy), X(-32), Y(32*sy));
                Line(frame, color, ref bounds, X(-32), Y(32*sy), X(32), Y(32*sy));
                Line(frame, color, ref bounds, X(32), Y(32*sy), X(32), Y(25*sy));
                continue;
            }
            for (int sx = 1; sx >= -1; sx -= 2)
            {
                int cx = X((ally ? 25 : 32)*sx), cy = Y((ally ? 25 : 32)*sy);
                int ex = X((ally ? 32 : 25)*sx), ey = Y((ally ? 32 : 25)*sy);
                Line(frame, color, ref bounds, ex, cy, cx, cy);
                Line(frame, color, ref bounds, cx, cy, cx, ey);
            }
        }
        bounds.Mark(dirty);
    }

    // 1D8D3 clips Y before X. IDIV truncates toward zero.
    private static bool Clip(ref int x, ref int y, int otherX, int otherY)
    {
        int edgeX = Math.Clamp(x, 0, 447), edgeY = Math.Clamp(y, 0, 447);
        bool outsideX = x != edgeX;
        if (y != edgeY)
        {
            if (otherY == y) return false;
            x += (otherX-x)*(edgeY-y)/(otherY-y);
            y = edgeY;
            if (x is >= 0 and < 448) return true;
        }
        if (outsideX)
        {
            if (otherX == x) return false;
            y += (otherY-y)*(edgeX-x)/(otherX-x);
            x = edgeX;
        }
        return true;
    }

    private static void Line(byte[] frame, byte color, ref Bounds bounds, int x, int y, int u, int v)
    {
        if ((uint)x >= 448 && (uint)u >= 448 || (uint)y >= 448 && (uint)v >= 448) return;
        if (!Clip(ref x, ref y, u, v) || !Clip(ref u, ref v, x, y)) return;
        if ((uint)x >= 448 || (uint)y >= 448 || (uint)u >= 448 || (uint)v >= 448) return;
        bounds.Include(x, y);
        bounds.Include(u, v);
        // 1D862 swaps the endpoints before the second clip. 1D7AF then starts at the upper one.
        if (y >= v) (x, y, u, v) = (u, v, x, y);
        int dx = Math.Abs(u-x)+1, dy = v-y+1, step = u < x ? -1 : 1;
        int count = Math.Max(dx, dy), increment = (Math.Min(dx, dy) << 16) / count;
        int offset = (y+16)*640+x+16, error = 0;
        for (int i = 0; i < count; i++)
        {
            frame[offset] = color;
            offset += dx > dy ? step : 640;
            error += increment;
            if (error >= 65536)
            {
                offset += dx > dy ? 640 : step;
                error -= 65536;
            }
        }
    }
}
