using Northwind;
using System.Security.Cryptography;
using System.Text.Json;
using static System.Buffers.Binary.BinaryPrimitives;

public partial class TestRunner
{
    private void OriginalCampaignTransitionsChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/campaign-transitions.json");
        foreach (byte state in new byte[] { 4, 5, 255 })
        {
            using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            for (int i = 0; i < 64; i++)
            {
                var m = new byte[0xd000];
                m[0x1ec6] = state;
                m[0xa06e] = 1;
                m[0x1972] = (byte)(i%16);
                m[0x9fce] = (byte)(i%3);
                WriteUInt16LittleEndian(m.AsSpan(0x90c9), (ushort)(0x3030+i));
                WriteInt32LittleEndian(m.AsSpan(0x19ee), 0x30000+i);
                WriteInt32LittleEndian(m.AsSpan(0xa087), 0x50000+i);
                WriteInt32LittleEndian(m.AsSpan(0x9fa1), 0x40000+i);
                int polls = 0;
                foreach (var call in OriginalCampaignTransitions.AfterMission(m))
                {
                    hash.AppendData(BitConverter.GetBytes(call.Address));
                    hash.AppendData(BitConverter.GetBytes(call.Argument));
                    hash.AppendData(m, 0x19ee, 4);
                    if (call.Address != 0x114e8) continue;
                    if (++polls > 5) throw new InvalidOperationException("Map did not close");
                    int key = polls%2 != 0 ? 0x39 : 0;
                    if (polls == 1+i%5)
                    {
                        if (i%4 < 2) key = i%4 == 0 ? 1 : 0x1c;
                        else m[0x9fcd] = (byte)(i%4-1);
                    }
                    WriteUInt16LittleEndian(m.AsSpan(0x1c35), (ushort)key);
                }
                hash.AppendData(m, 0x1ec6, 1);
                hash.AppendData(m, 0x2c2, 2);
                hash.AppendData(m, 0x9fcd, 2);
                hash.AppendData(m, 0xa0a7, 1);
                hash.AppendData(m, 0x9fa1, 4);
            }
            Check(Convert.ToHexStringLower(hash.GetHashAndReset()) ==
                fixture.RootElement.GetProperty("hashes").GetProperty(state.ToString()).GetString(),
                $"Campaign transition {state:X}, services from 3221 through next dispatcher");
        }
    }
}
