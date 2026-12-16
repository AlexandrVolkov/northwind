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
        Godot.GD.Print($"Sprite mutations {moved} shifted, {recolored} recolored");
        Check(scene == 24 && moved == 21 && recolored == 15, "Sprite frames and mutation controls");
    }
}
