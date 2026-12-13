using Northwind;
using System;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text.Json;
using static System.Buffers.Binary.BinaryPrimitives;
using static Northwind.OriginalFogReaders;

public partial class TestRunner
{
    private void FogReadersChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/fog-readers.json");
        var results = new Dictionary<string, List<byte>>();
        foreach (var prop in fixture.RootElement.GetProperty("hashes").EnumerateObject())
            results.Add(prop.Name, []);
        byte[] size = new byte[4];
        for (int i = 0; i < fixture.RootElement.GetProperty("cases").GetInt32(); i++)
        {
            int w = 16+i%13, h = 16+i%9, x = i*7%12, y = i/7%12;
            byte player = (byte)(i%16);
            byte[] fog = new byte[w*h];
            for (int j = 0; j < fog.Length; j++) fog[j] = (byte)(j*37+i*11);
            bool reject = RejectObject(fog, w, x*32+3, y*32+7, player,
                (sbyte)(i%7 == 0 ? -1 : 1), (ushort)(i%5 == 0 ? 128 : 0));
            results["5B1E"].Add((byte)(reject ? 1 : 0));
            uint Plane(int p) => (i/16 & (1 << p)) == 0 ? 0u : (uint)(1+p);
            byte bits = fog[y*w+x];
            results["67EA"].Add((byte)Pick(bits, player, Plane(0), Plane(1), Plane(2)));
            results["AFBD"].Add((byte)(Hidden(bits, player) ? 255 : 0));
            WriteInt32LittleEndian(size, TransferSize((byte)w));
            results["FBAC"].AddRange(size);
            results["FE02"].AddRange(size);
            ApplyMask(fog, player);
            results["121D1"].AddRange(fog);
        }
        foreach (var item in results)
            Check(Convert.ToHexStringLower(SHA256.HashData(item.Value.ToArray())) ==
                fixture.RootElement.GetProperty("hashes").GetProperty(item.Key).GetString(), $"Fog {item.Key}");

        using var mini = GameData.Read<JsonDocument>("res://tests/fixtures/fog-minimap-native.json");
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        byte[] frame = new byte[640*480];
        foreach (var c in mini.RootElement.GetProperty("cases").EnumerateArray())
        {
            int w = c[0].GetInt32(), h = c[1].GetInt32(), salt = c[3].GetInt32(), n = w*h;
            byte[] fog = new byte[n], terrain = new byte[256], owners = new byte[24], colors = new byte[16];
            ushort[] tiles = new ushort[n];
            int[] middle = new int[n], upper = new int[n];
            for (int i = 0; i < n; i++)
            {
                fog[i] = (byte)(i*37+salt*19);
                tiles[i] = (ushort)((i*17+salt*3)%256);
                if (i%5 == salt%5) middle[i] = 1+i*3%23;
                if (i%7 == salt%7) upper[i] = 1+i%23;
            }
            for (int i = 0; i < 256; i++) terrain[i] = (byte)(i*3+29);
            for (int i = 0; i < 24; i++) owners[i] = (byte)(i*5+salt);
            // DS:1C58 and 1C5C hold the minimap origin, overlapping colors 8..15.
            for (int i = 0; i < 8; i++) colors[i] = (byte)(i*11+salt*7);
            Array.Fill(frame, (byte)0xa5);
            DrawMinimap(frame, 0, 0, w, h, 1, 1, c[2].GetByte(), c[4].GetByte(),
                fog, tiles, terrain, middle, upper, owners, colors);
            digest.AppendData(frame);
        }
        Check(Convert.ToHexStringLower(digest.GetHashAndReset()) ==
            mini.RootElement.GetProperty("framebuffer_sha256").GetString(), "A1D1 minimap framebuffers");
    }
}
