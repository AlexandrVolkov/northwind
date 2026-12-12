using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void OriginalFormatFixedChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/c27-format-fixed.json");
        var values = fixture.RootElement.GetProperty("values").EnumerateArray().Select(v => v.GetUInt32()).ToArray();
        foreach (char spec in "fF")
        {
            using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            for (int i = 0; i < 1936; i++)
            {
                var descriptor = new byte[28];
                descriptor[20] = (byte)(0x10 | (i/11)%8);
                descriptor[21] = (byte)spec;
                descriptor[22] = i >= 968 ? (byte)'*' : (byte)' ';
                BinaryPrimitives.WriteInt32LittleEndian(descriptor.AsSpan(4), i%19);
                BinaryPrimitives.WriteInt32LittleEndian(descriptor.AsSpan(8), (i/88)%11-1);
                var output = OriginalFormatFixed.Format(descriptor, unchecked((int)values[i%11]));
                hash.AppendData(output.Text);
                hash.AppendData(descriptor);
                hash.AppendData(BitConverter.GetBytes(0x4100u+output.ArgumentBytes));
                hash.AppendData(BitConverter.GetBytes(0x2000u+output.ReturnOffset));
            }
            Check(Convert.ToHexStringLower(hash.GetHashAndReset()) ==
                fixture.RootElement.GetProperty("hashes").GetProperty(spec.ToString()).GetString(),
                $"D1E fixed-point {spec} matches 1936 x86 cases");
        }
    }
}
