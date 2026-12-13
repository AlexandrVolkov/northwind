using System.Security.Cryptography;
using System.Text.Json;
using Northwind;
using static System.Buffers.Binary.BinaryPrimitives;

public partial class TestRunner
{
    private void OriginalFormatDispatchChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/format-dispatch.json");
        uint[] args = [0, 0x80000000, 0xffffffff, 0x12345678, 0x10000, 0x8001, 1];
        var m = new byte[0x4200];
        m[0x2100] = 78;
        "AaBbCc\0\0"u8.CopyTo(m.AsSpan(0x2200));
        foreach (var group in fixture.RootElement.GetProperty("hashes").EnumerateObject())
        {
            using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            char spec = group.Name[0];
            for (int i = 0; i < 512; i++)
            {
                var field = m.AsSpan(0x3000, 28);
                field.Clear();
                field[20] = (byte)i;
                field[21] = (byte)spec;
                field[22] = (byte)(i >= 256 ? 42 : 32);
                WriteInt32LittleEndian(field[4..], i%21);
                WriteInt32LittleEndian(field[8..], i%11-1);
                WriteUInt32LittleEndian(field[12..], 0xaabbccdd);
                m.AsSpan(0x2000, 40).Clear();
                bool str = spec is 's' or 'S';
                WriteUInt32LittleEndian(m.AsSpan(0x4000), 0x4100);
                WriteUInt32LittleEndian(m.AsSpan(0x4100), str ? (i%3 == 0 ? 0u : 0x2200u) : args[i%7]);
                WriteUInt32LittleEndian(m.AsSpan(0x4104), str ? 0u : 0xabcdu);
                var result = OriginalFormatDispatch.Format(m, 0x2000, 0x3000, 0x2100, 0x4000);
                hash.AppendData(m, 0x2000, 40);
                hash.AppendData(field);
                hash.AppendData(m, 0x4000, 4);
                hash.AppendData(BitConverter.GetBytes(result.Address));
                hash.AppendData(new byte[] { result.FloatError ? (byte)1 : (byte)0 });
            }
            Check(Convert.ToHexStringLower(hash.GetHashAndReset()) == group.Value.GetString(),
                $"D1E {spec} full dispatch matches 512 native cases");
        }
    }
}
