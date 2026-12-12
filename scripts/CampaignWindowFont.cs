using System;
using System.Text.Json;
using Godot;
namespace Northwind;

/// <summary>The text of the campaign map windows (docs/campaign-window-assets.md, Codex C40, verified in Unicorn): 1B2C9 draws a string and 1B301 a number (AC23, decimal) with MENU2.FNT ([A08B]),
/// 1B31F measures it (156C5: the sum of width + 1 of every glyph; 7Eh skips the colour byte, FFh ends). The glyph of a byte is <c>font.by_code[byte]</c> = x, y, width, height, top of the atlas
/// <c>font_menu2_color1.png</c> (the subtraction of 30h for B0h.. of 6BA9 is in the table).</summary>
public sealed class CampaignWindowFont
{
    private readonly Texture2D _atlas;
    private readonly int[][] _glyphs;
    public Texture2D Resources { get; }

    private CampaignWindowFont(Texture2D atlas, int[][] glyphs, Texture2D resources) { _atlas = atlas; _glyphs = glyphs; Resources = resources; }

    public static CampaignWindowFont Load()
    {
        using var doc = GameData.Read<JsonDocument>(InterfaceData.Root + "campaign_window.json");
        var font = doc.RootElement.GetProperty("font");
        var glyphs = new int[256][]; int i = 0;
        foreach (var g in font.GetProperty("by_code").EnumerateArray()) { var v = new int[5]; int k = 0; foreach (var n in g.EnumerateArray()) v[k++] = n.GetInt32(); glyphs[i++] = v; }
        for (; i < 256; i++) glyphs[i] = new int[5];
        return new CampaignWindowFont(GD.Load<Texture2D>(InterfaceData.Root + font.GetProperty("atlas").GetString()), glyphs,
            GD.Load<Texture2D>(InterfaceData.Root + doc.RootElement.GetProperty("resources").GetProperty("atlas").GetString()));
    }

    /// <summary>156C5: the width of the string (bytes up to FFh).</summary>
    public int Measure(ReadOnlySpan<byte> text)
    {
        int width = 0;
        for (int i = 0; i < text.Length && text[i] != 0xff; i++)
        {
            byte b = text[i];
            if (b == 0x7e) { i += 2; if (i >= text.Length) break; b = text[i]; }
            width += _glyphs[b][2] + 1;
        }
        return width;
    }

    /// <summary>6C66/6C6D: the string at (x, y) in the base colours; 0Dh starts a line 18 lower, 7Eh skips its colour byte (the shift is not drawn: adapter). Returns the width.</summary>
    public int Draw(CanvasItem canvas, ReadOnlySpan<byte> text, int x, int y)
    {
        int at = x;
        for (int i = 0; i < text.Length && text[i] != 0xff; i++)
        {
            byte b = text[i];
            if (b == 0x0d) { at = x; y += 18; continue; }
            if (b == 0x7e) { i++; continue; }
            var g = _glyphs[b];
            if (g[2] > 0 && g[3] > 0) canvas.DrawTextureRectRegion(_atlas, new Rect2(at, y + g[4], g[2], g[3]), new Rect2(g[0], g[1], g[2], g[3]));
            at += g[2] + 1;
        }
        return at - x;
    }

    /// <summary>1B301: the number in decimal (AC23).</summary>
    public int Number(CanvasItem canvas, uint value, int x, int y) => Draw(canvas, System.Text.Encoding.ASCII.GetBytes(value.ToString()), x, y);
}
