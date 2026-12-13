using Northwind;
using System.Security.Cryptography;
using System.Text.Json;
using static System.Buffers.Binary.BinaryPrimitives;

public partial class TestRunner
{
    private void OriginalVictoryServicesChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/victory-services.json");
        using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        byte[] m = new byte[0xe0000];
        void Compare(string name) => Check(Convert.ToHexStringLower(hash.GetHashAndReset()) ==
            fixture.RootElement.GetProperty("hashes").GetProperty(name).GetString(), $"{name} victory services");

        uint[] targets = [0x80000, 0x20000, 0x20004, 0x20001, 0x1fffc, 0x24000, 0x6b000, 0x6afff];
        for (int i = 0; i < targets.Length; i++)
        {
            WriteUInt32LittleEndian(m.AsSpan(0x68e), 0x20000);
            WriteUInt32LittleEndian(m.AsSpan(0xa06f), targets[i]);
            for (int j = 0; j < 251*3000; j++) m[0x1fff0+j] = (byte)((j*17+i)%251);
            OriginalVictoryServices.SaveBackground(m);
            hash.AppendData(m, 0x1fff0, 251*3000);
        }
        Compare("1CCA6");

        for (int i = 0; i < 64; i++)
        {
            for (int j = 0; j < 64; j++) m[0x1930+j] = (byte)(j*13+i);
            OriginalVictoryServices.ResetCursor(m);
            hash.AppendData(m, 0x1930, 64);
        }
        Compare("18E05");

        int[] sizes = [0, 1, 24, 25, 26, 49, 536, 537, 538, 700];
        for (int i = 0; i < 80; i++)
        {
            int length = sizes[i%10];
            var file = new byte[21+length];
            file[0] = 2;
            file[4] = 1;
            file[8] = 0x11;
            file[12] = 42;
            WriteInt32LittleEndian(file.AsSpan(13), length);
            file[17] = (byte)(i%7 != 0 ? 0x99 : 0x66);
            for (int j = 0; j < length; j++) file[21+j] = (byte)(j*37+i);
            var log = new List<byte>();
            var dos = new SaveDosReplay(log) { File = file };
            m.AsSpan(0x1cc4, 514).Fill(0xa5);
            m.AsSpan(0x3cfc, 24).Clear();
            bool found = OriginalVictoryServices.ReadGrid(m, dos);
            hash.AppendData(log.ToArray());
            hash.AppendData(new byte[] { found ? (byte)1 : (byte)0 });
            hash.AppendData(m, 0x1cc4, 514);
            hash.AppendData(m, 0x3cfc, 24);
            hash.AppendData(dos.File!);
        }
        Compare("1CECD");
    }
}
