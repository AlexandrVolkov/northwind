using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private sealed class ExitDos(BinaryWriter trace) : ISaveDos
    {
        public uint Handle;
        public void Int21(DosRegs r, byte[] ds)
        {
            trace.Write(0x21);
            trace.Write(r.Eax);
            switch (r.Eax)
            {
                case 0x3d02:
                    trace.Write(r.Edx);
                    r.Eax = Handle;
                    break;
                case 0x4000:
                    trace.Write(r.Ebx);
                    trace.Write(r.Edx);
                    trace.Write(r.Ecx);
                    trace.Write(ds, (int)r.Edx, (int)r.Ecx);
                    break;
                case 0x3e00:
                    trace.Write(r.Ebx);
                    break;
                default: throw new InvalidOperationException();
            }
        }
    }

    private void OriginalScreenExitChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/screen-exit.json");
        var hashes = fixture.RootElement.GetProperty("hashes");
        byte[] ds = new byte[65536];
        foreach (bool menu in new[] { false, true })
        {
            using var stream = new MemoryStream();
            using var trace = new BinaryWriter(stream);
            var dos = new ExitDos(trace);
            void Service(int address, byte al)
            {
                trace.Write(address);
                if (address == 0x11460) trace.Write((int)al);
            }
            void Free(uint handle)
            {
                trace.Write(0x31);
                trace.Write(0x502);
                trace.Write(handle);
                trace.Write(ds, 0x6a6, 4);
            }
            for (uint i = 0; i < 300; i++)
            {
                uint handle = (i % 4) switch { 0 => 0u, 1 => i, 2 => i << 16, _ => unchecked(i * 0x9876543u) };
                BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(0x6a6), handle);
                for (int j = 0; j < 63; j++) ds[0x908d+j] = (byte)(i+j);
                dos.Handle = i + 5;
                int result = OriginalScreenExit.Exit(menu, ds, dos, Service, Free);
                trace.Write(ds, 0x6a6, 4);
                trace.Write(result);
            }
            string key = menu ? "32DB" : "32BB";
            Check(Convert.ToHexStringLower(SHA256.HashData(stream.ToArray())) == hashes.GetProperty(key).GetString(),
                $"Exit {key} matches x86 service order, handle and settings over 300 cases");
        }

        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        byte[] dac = new byte[768];
        BinaryPrimitives.WriteInt32LittleEndian(ds.AsSpan(0x686), 0x4000);
        for (int i = 0; i < 300; i++)
        {
            for (int j = 0; j < dac.Length; j++)
            {
                dac[j] = (byte)((j*13+i) & 63);
                ds[0x4000+j] = (byte)(j*17+i);
            }
            OriginalScreenExit.Fade(dac, ds, digest.AppendData, () => digest.AppendData("!"u8));
        }
        Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == hashes.GetProperty("3C61").GetString(),
            "3C61 matches 300 full VGA fades, reset and replacement palettes");
    }
}
