using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private sealed class ExitTrace(BinaryWriter writer) : OriginalRuntimeExit.IServices
    {
        public ushort Handle;
        public ushort OpenForWrite(ReadOnlySpan<byte> name)
        {
            writer.Write((byte)0x3d);
            writer.Write(name);
            return Handle;
        }
        public void Write(ushort handle, ReadOnlySpan<byte> message)
        {
            writer.Write((byte)0x40);
            writer.Write(handle);
            writer.Write((ushort)message.Length);
            writer.Write(message);
        }
        public void FinalizeRange(byte first, byte last) => writer.Write(new byte[] { 255, first, last });
        public void Terminate(byte code) => writer.Write(new byte[] { 0x4c, code });
        public void Break(uint address, ushort selector)
        {
            writer.Write((byte)3);
            writer.Write(address);
            writer.Write((uint)selector);
        }
    }

    private void OriginalRuntimeExitChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/c27-exit.json");
        foreach (int entry in new[] { 0x482, 0x45f, 0x4a1, 0x4a6, 0xd17 })
        {
            using var trace = new MemoryStream();
            using var writer = new BinaryWriter(trace);
            var host = new ExitTrace(writer);
            for (int i = 0; i < 600; i++)
            {
                host.Handle = (ushort)(i+3);
                byte[] message = [.. Enumerable.Repeat((byte)(i%255+1), i%129), .. "\0ignored"u8];
                bool resumed = false;
                switch (entry)
                {
                    case 0x482: OriginalRuntimeExit.Exit(host, (uint)i); break;
                    case 0x45f:
                    case 0x4a1: OriginalRuntimeExit.PrintAndExit(host, message, (uint)i); break;
                    case 0x4a6:
                        resumed = OriginalRuntimeExit.Error(host, i%2 != 0, 0x5000, 0, message, (uint)i);
                        break;
                    case 0xd17: resumed = OriginalRuntimeExit.UnsupportedFloat(host, i%2 != 0, 0); break;
                }
                if (resumed)
                {
                    writer.Write((byte)0xc3);
                    writer.Write(1u);
                }
            }
            Check(Convert.ToHexStringLower(SHA256.HashData(trace.ToArray())) ==
                fixture.RootElement.GetProperty("hashes").GetProperty(entry.ToString("X")).GetString(),
                $"Watcom {entry:X} matches 600 DOS/debugger traces");
        }
    }
}
