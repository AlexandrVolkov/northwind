using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void SpriteRendererChecks()
    {
        using var doc = GameData.Read<JsonDocument>("res://tests/fixtures/sprite-renderer.json");
        var root = doc.RootElement;
        var runs = root.GetProperty("sprites").EnumerateArray().Select(e => Convert.FromHexString(e.GetString()!)).ToArray();
        var background = Enumerable.Range(0, 640*480).Select(i => unchecked((byte)i)).ToArray();
        byte[][] colors = [background[..256], background[57..313]];
        int scene = 0, moved = 0, recolored = 0;
        foreach (var test in root.GetProperty("cases").EnumerateArray())
        {
            var units = new List<OriginalSpriteRenderer.Item>();
            var effects = new List<OriginalSpriteRenderer.Item>();
            foreach (var input in test.GetProperty("entries").EnumerateArray())
            {
                int kind = input[0].GetInt32();
                (kind < 0 ? units : effects).Add(new(input[4].GetInt32(), input[5].GetInt32(), input[6].GetByte(),
                    input[3].GetByte(), input[2].GetByte(), 9, 7, runs[input[1].GetInt32()], kind < 0 ? null : (byte)kind));
            }
            var expected = (byte[])background.Clone();
            foreach (var delta in test.GetProperty("changed").EnumerateArray())
                expected[delta[0].GetInt32()] = delta[1].GetByte();
            byte[] Render(byte[][] palette)
            {
                var frame = (byte[])background.Clone();
                OriginalSpriteRenderer.Draw(frame, units.OrderBy(u => u.Owner).ToArray(), effects,
                    palette, 0, test.GetProperty("mode").GetByte());
                return frame;
            }
            var actual = Render(colors);
            for (int i = 0; i < expected.Length; i++)
                if (actual[i] != expected[i])
                    throw new InvalidDataException($"Scene {scene}, pixel ({i%640},{i/640}) expected {expected[i]}, got {actual[i]}");
            if (!expected.AsSpan().SequenceEqual(Render([colors[0], colors[0]]))) recolored++;
            units[0] = units[0] with { X = units[0].X+1 };
            if (!expected.AsSpan().SequenceEqual(Render(colors))) moved++;
            scene++;
        }
        using var source = GameData.Read<JsonDocument>("res://tests/fixtures/builder.json");
        var builder = new OriginalBuilder(Convert.FromHexString(source.RootElement.GetProperty("arctangent_hex").GetString()!));
        foreach (var row in root.GetProperty("preview").EnumerateArray())
        {
            byte[] ds = new byte[0x6000];
            void Write(int offset, uint value) => BitConverter.TryWriteBytes(ds.AsSpan(offset), value);
            Write(0x2849, 0x5000);
            ds[0x5003] = ds[0x5004] = 1;
            ds[0x5077] = row[1].GetByte();
            ds[0x5078] = (byte)(row[2].GetInt32() == 2 ? 1 : 0);
            if (row[2].GetInt32() > 0)
            {
                Write(0x4f0, 160);
                Write(0x4f4, 192);
            }
            Write(0x1932, 0x100a7);
            Write(0x1936, 95);
            Write(0x27ec, 16);
            Write(0x27f0, 16);
            Write(0x190e, 128);
            Write(0x1912, 128);
            int visits = 0;
            bool Visit(byte layer, uint x, uint y)
            {
                var expected = row[3][visits++];
                return expected[0].GetByte() == layer && expected[1].GetUInt32() == x && expected[2].GetUInt32() == y
                    ? true : throw new InvalidDataException($"Unexpected placement {layer} ({x},{y})");
            }
            OriginalSpriteRenderer.Draw(background, [], [], colors, 0, row[0].GetByte(),
                placement: new(ds, builder, Visit));
            Check(visits == row[3].GetArrayLength() && ds[0x27f4] == row[4].GetByte() &&
                  Convert.ToHexStringLower(ds.AsSpan(0x4f8,8)) == row[5].GetString() &&
                  Convert.ToHexStringLower(ds.AsSpan(0x2841,8)) == row[6].GetString(), $"Preview {row}");
        }
        Godot.GD.Print($"Sprite mutations {moved} shifted, {recolored} recolored");
        Check(scene == 24 && moved == 21 && recolored == 15, "Sprite frames and mutation controls");
    }
}
