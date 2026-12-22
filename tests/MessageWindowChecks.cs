using Godot;
using Northwind;
using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text.Json;
using static System.Buffers.Binary.BinaryPrimitives;

public partial class TestRunner
{
    private sealed class MessageRandom(uint seed)
    {
        private uint _x = seed;
        public int Next(int n) { _x = unchecked(_x * 1103515245 + 12345); return (int)((_x >> 16) & 0x7fff) % n; }
    }

    /// <summary>tools/make_message_window_oracle.py: the messages, their windows and the clicks on the relocated machine code (E559, F5CE, E08B), replayed through <see cref="OriginalMessageWindow"/>.</summary>
    private void MessageWindowChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/message-window.json");
        int scenarios = fixture.RootElement.GetProperty("scenarios").GetInt32(), passes = fixture.RootElement.GetProperty("passes").GetInt32();
        var hashes = fixture.RootElement.GetProperty("hashes");
        byte[] types = [0x0e, 0x91, 0x21, 0x22, 0x03, 0x05, 0x00, 0x06, 0x25, 0x35, 0x64, 0x8d, 0x0c, 0x92, 0x5f, 0x1d], offers = [0x05, 0x00, 0x06, 0x0a, 0x0c, 0x10, 0x11, 0x59], silent = [0x33, 0x34, 0x4a, 0x4b, 0x57, 0x58];
        int matched = 0, sends = 0, clears = 0, views = 0, sounds = 0, open = 0;
        string trace = System.Environment.GetEnvironmentVariable("MESSAGE_TRACE") ?? "";
        for (int s = 0; s < scenarios; s++)
        {
            var random = new MessageRandom((uint)(s * 7919 + 1)); int Next(int n) => random.Next(n);
            var window = OriginalMessageWindow.Load();
            byte player = (byte)(s % 3), count = (byte)(8 + s % 2);
            window.Reset(player, count, 0);
            for (int p = 0; p < 16; p++)
            {
                var record = window.Participants[p]; Array.Clear(record);
                for (int k = 0; k < 8; k++) record[0x34 + 14 * k] = 0xff;
                int at = 0xa4; record[at++] = (byte)(0x80 + Next(0x20)); int letters = Next(9); for (int k = 0; k < letters; k++) record[at++] = (byte)(0xa0 + Next(0x10));
                record[at] = 0xff; record[0xb8] = (byte)Next(32);
                for (int q = 0; q < 16; q++) record[0xb9 + q] = Next(4) != 0 ? (byte)(1 + Next(3)) : (byte)0;
                WriteUInt32LittleEndian(window.StatsBlocks.AsSpan(0x1a35 * p + 0x19f1), (uint)(0x7cf + Next(3)));
                window.StatsBlocks[0x1a35 * p + 5] = (byte)Next(2);
            }
            using var sha = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            using var stream = new MemoryStream(); using var writer = new BinaryWriter(stream);
            int px = 0, py = 0, press = 0; uint step = 0;
            uint width = (uint)(40 + Next(60)), height = (uint)(40 + Next(60)); (uint X, uint Y) view = (0, 0);
            for (int p = 0; p < passes; p++)
            {
                if (Next(12) == 0)
                {
                    int owner = Next(3) != 0 ? Next(count) : player, slot = Next(8), other = owner != player ? player : Next(count);
                    byte kind = Next(2) != 0 ? types[Next(types.Length)] : (byte)Next(0x99);
                    if (owner == player && Next(2) != 0) kind = offers[Next(offers.Length)];
                    if (silent.Contains(kind)) kind = 0x0e;
                    if (owner == player || window.Participants[player][0xb9 + owner] != 0)
                    {
                        var m = window.Participants[owner].AsSpan(0x34 + 14 * slot, 14);
                        m[0] = kind; WriteUInt32LittleEndian(m[1..], step); WriteUInt32LittleEndian(m[5..], step + 512); m[9] = (byte)other;
                        int high = Next(8), low = Next(64), mid = Next(64); WriteUInt32LittleEndian(m[10..], (uint)(high << 16 | low | mid << 8));
                    }
                }
                if (Next(40) == 0) { int owner = Next(count); window.Participants[owner][0x34 + 14 * Next(8)] = 0xff; }
                if (Next(30) == 0) { int who = Next(count); WriteUInt32LittleEndian(window.StatsBlocks.AsSpan(0x1a35 * who + 0x19f1), (uint)(0x7cf + Next(3))); }
                if (p % 4 == 0)
                {
                    var widgets = window.Widgets().ToArray();
                    int k = Next(2) != 0 ? Next(widgets.Length) : widgets.Length - 1 - Next(Math.Min(widgets.Length, 4));
                    int x = ReadInt32LittleEndian(widgets[k].AsSpan(4)), y = ReadInt32LittleEndian(widgets[k].AsSpan(8));
                    if ((widgets[k][0] & 0x3f) == 5) { x += 16; y += 16; }
                    if (Next(4) != 0) { px = Math.Clamp(x + 2 + Next(6), 0, 639); py = Math.Clamp(y + 2 + Next(6), 0, 479); } else { px = Next(640); py = Next(480); }
                    press = Next(15) == 0 ? 2 : Next(3) == 0 ? 0 : 1;
                }
                uint buttons = p % 4 is 1 or 2 ? (uint)press : 0;
                ushort key = 0; if (Next(50) == 0) key = Next(2) == 0 ? (ushort)1 : (ushort)0x3a;
                byte flags = (byte)Next(4); bool running = p % 2 == 0;
                var clock = new OriginalMessageWindow.Clock(step, (byte)step, (byte)(step >> 1), flags, key, running);
                stream.SetLength(0);
                window.Pass(clock, buttons, (ushort)px, (ushort)py, view, (width, height));
                foreach (var send in window.Sends) writer.Write(new[] { (byte)'S', send.Type, send.Other, send.Owner });
                foreach (uint sound in window.Sounds) { writer.Write((byte)'A'); writer.Write(sound); }
                int before = window.Sounds.Count;
                window.Scan(clock);
                foreach (uint sound in window.Sounds.Skip(before)) { writer.Write((byte)'A'); writer.Write(sound); }
                window.Track();
                sends += window.Sends.Count; clears += window.Clears.Count; sounds += window.Sounds.Count; if (window.Open) open++;
                if (window.View is { } moved) { view = moved; views++; }
                var l = window.L3; writer.Write(l.AsSpan(0, 2)); writer.Write(l.AsSpan(0xdd3, 3));
                foreach (var w in window.Widgets()) writer.Write(w);
                writer.Write(l.AsSpan(0x3cd1, 13)); writer.Write(window.Cursor); writer.Write(view.X); writer.Write(view.Y); writer.Write(window.Ds[0x19ed]);
                for (int q = 0; q < count; q++) writer.Write(window.Participants[q].AsSpan(0x34, 0x71));
                writer.Flush(); var bytes = stream.ToArray(); sha.AppendData(bytes);
                if (trace == s.ToString()) GD.Print("T ", p, " ", Convert.ToHexStringLower(bytes));
                if (running) step++;
            }
            if (Convert.ToHexStringLower(sha.GetHashAndReset()) == hashes[s].GetString()) matched++;
            else GD.PrintErr($"Message window scenario {s} differs from the machine code");
        }
        Check(matched == scenarios && sends > 0 && clears > 0 && views > 0 && open > 0, $"Message window: {matched}/{scenarios} scenarios like the machine code ({sends} messages sent, {clears} taken out of a queue, {views} moves of the view, {sounds} sounds, {open} passes with a window)");
    }
}
