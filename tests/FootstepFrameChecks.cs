using System;
using System.IO;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;
using static System.Buffers.Binary.BinaryPrimitives;

public partial class TestRunner
{
    private sealed class StepTerrain(int i, Stream log) : IFootstepWorld
    {
        public void Sound35(uint id) => log.WriteByte((byte)id);
        public (bool Zf, byte Al) Service11(uint eax) => (i%17 != 0, (byte)(i%13 == 0 ? 3 : 4));
    }

    private void FootstepFrameChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/footstep-frames.json");
        var root = fixture.RootElement;
        using var doc = GameData.Read<JsonDocument>("res://data/original_effect_types.json");
        var types = OriginalEffectTypes.Load(doc.RootElement);
        using var log = new MemoryStream();
        using var pixels = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        byte[] frame = new byte[640*480];
        int visible = 0, anchored = 0, anchorMismatches = 0, effectMismatches = 0;
        uint[] xs = [0,1,127,128,143,160,512,575,576,605,1023,1024];
        uint[] ys = [0,99,118,128,155,378,562,575,590,607,1023,1024];
        for (int i = 0; i < root.GetProperty("cases").GetInt32(); i++)
        {
            byte[] r = new byte[64], dat = new byte[171], fx = new byte[34];
            var world = new StepTerrain(i, log);
            r[0] = 2;
            WriteUInt32LittleEndian(r.AsSpan(4), xs[i/3%12]);
            WriteUInt32LittleEndian(r.AsSpan(8), ys[i/11%12]);
            r[37] = (byte)i; r[38] = (byte)(i%7 == 0 ? 0 : 2); r[39] = (byte)(i%5 == 0 ? 3 : 4);
            dat[87] = 1; dat[74] = 5;
            dat[162] = i%19 == 0 ? (byte)255 : new byte[] {0x90,0x81,0x97}[i%3];
            fx[0] = 255;
            OriginalUnitWalk.Stride(r, dat, (army, code, x, y) =>
            {
                if (x >= 1024 || y >= 1024) return;
                fx[0] = (byte)(code&127);
                fx[1] = (code&128) == 0 ? army : (byte)0;
                WriteUInt32LittleEndian(fx.AsSpan(7), x);
                WriteUInt32LittleEndian(fx.AsSpan(12), y);
                OriginalFootsteps.Run(world, fx, r, false);
            });
            log.WriteByte(r[39]);
            log.Write(fx);
            Array.Fill(frame, (byte)165);
            if (OriginalFootsteps.Project(fx, types, 128, 128, 0) is {} f)
            {
                visible++;
                // the map-space anchor of the skirmish view (no camera, no 448 clip) is the projected corner moved back by the camera and the 16 px border, before the clip
                var a = OriginalFootsteps.Anchor(fx, types);
                anchored++;
                if (a is not { } at || at.X != f.X - 16 - f.SourceX + 128 || at.Y != f.Y - 16 - f.SourceY + 128) anchorMismatches++;
                // the anchor the view uses for every effect of the pool (SkirmishMain.OriginalEffectAnchor) is the same 1D3A4 anchor
                var lifted = (byte[])fx.Clone(); lifted[0x11] = (byte)(visible * 7);   // and with a height +11 (0 for the footprints of the original)
                if (a is not { } same || SkirmishMain.OriginalEffectAnchor(fx, same.Width, same.Height) != new Godot.Vector2(same.X, same.Y)
                    || OriginalFootsteps.Anchor(lifted, types) is not { } up || SkirmishMain.OriginalEffectAnchor(lifted, up.Width, up.Height) != new Godot.Vector2(up.X, up.Y)) effectMismatches++;
                for (int y = 0; y < f.Height; y++)
                    for (int x = 0; x < f.Width; x++)
                        frame[(f.Y+y)*640+f.X+x] = (byte)(f.Sprite*11+(f.SourceX+x)*3+(f.SourceY+y)*7);
            }
            pixels.AppendData(frame);
            if (fx[0] == 255) continue;
            WriteUInt32LittleEndian(fx.AsSpan(18), (uint)(1+i%2));
            OriginalFootsteps.Run(world, fx, r, true);
            log.Write(fx);
        }
        Check(Convert.ToHexStringLower(SHA256.HashData(log.ToArray())) == root.GetProperty("records").GetString(),
            "Footstep WRK, sound and expiration");
        Check(visible == root.GetProperty("visible").GetInt32(), "Footstep visible count");
        Check(Convert.ToHexStringLower(pixels.GetHashAndReset()) == root.GetProperty("pixels").GetString(),
            "Footstep anchor and clipping in indexed framebuffer");
        Check(anchored > 0 && effectMismatches == 0, $"The anchor of the pool's effects in the view (SkirmishMain.OriginalEffectAnchor) is the anchor of 1D3A4 on every visible footprint ({anchored} cases, {effectMismatches} mismatches)");
        Check(anchored > 0 && anchorMismatches == 0, $"The map-space anchor of the skirmish view (OriginalFootsteps.Anchor) is the anchor of 1D3A4 on every visible case ({anchored} cases, {anchorMismatches} mismatches)");
    }
}
