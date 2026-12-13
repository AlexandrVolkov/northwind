using Northwind;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using static System.Buffers.Binary.BinaryPrimitives;

public partial class TestRunner
{
    private void PlayerScreenDataChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/player-screen.json");
        using var data = GameData.Read<JsonDocument>("res://data/original_player_screen.json");
        using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        Check(data.RootElement.GetProperty("source_sha256").GetString() ==
            fixture.RootElement.GetProperty("source_sha256").GetString(), "Player screen source");
        foreach (var key in new[] { "already_selected", "hero_dead" })
        {
            var message = data.RootElement.GetProperty("messages").GetProperty(key);
            hash.AppendData(BitConverter.GetBytes(message.GetProperty("address").GetInt32()));
            hash.AppendData(Encoding.UTF8.GetBytes(message.GetProperty("text").GetString()!));
        }
        Check(Convert.ToHexStringLower(hash.GetHashAndReset()) ==
            fixture.RootElement.GetProperty("messages_sha256").GetString(), "Player messages DC69 and DC81");

        var initial = new byte[0x10000];
        foreach (var table in data.RootElement.GetProperty("tables").EnumerateArray())
        {
            int pos = table.GetProperty("address").GetInt32();
            foreach (var widget in table.GetProperty("widgets").EnumerateArray())
            {
                var row = initial.AsSpan(pos, 27);
                WriteUInt32LittleEndian(row, widget.GetProperty("x").GetUInt32());
                WriteUInt32LittleEndian(row[4..], widget.GetProperty("y").GetUInt32());
                WriteUInt32LittleEndian(row[8..], widget.GetProperty("width").GetUInt32());
                WriteUInt32LittleEndian(row[12..], widget.GetProperty("height").GetUInt32());
                row[16] = widget.GetProperty("state").GetByte();
                WriteUInt32LittleEndian(row[17..], widget.GetProperty("handler").GetUInt32());
                WriteUInt32LittleEndian(row[21..], widget.GetProperty("parameter").GetUInt32());
                row[25] = widget.GetProperty("tick").GetByte();
                row[26] = widget.GetProperty("flags").GetByte();
                pos += 27;
            }
            WriteUInt32LittleEndian(initial.AsSpan(pos), uint.MaxValue);
        }

        var m = new byte[initial.Length];
        foreach (var name in new[] { "1B588", "1B5AD", "1B5D8" })
        {
            for (int flag = 0; flag < 256; flag++)
            {
                initial.AsSpan(0xb1c4, 0xb50e-0xb1c4).CopyTo(m.AsSpan(0xb1c4));
                m[0xb50f] = (byte)flag;
                uint eax = 0;
                if (name == "1B5AD") OriginalCampaignWidgets.MarkAll(m);
                else OriginalCampaignWidgets.Call(m, (byte)(name == "1B588" ? 2 : 1), ref eax, (target, address) =>
                {
                    hash.AppendData(BitConverter.GetBytes(target));
                    hash.AppendData(BitConverter.GetBytes(address));
                    hash.AppendData(new byte[] { (byte)eax });
                });
                hash.AppendData(m, 0xb1c4, 19*27+4);
                hash.AppendData(m, 0xb3c9, 11*27+4);
            }
            Check(Convert.ToHexStringLower(hash.GetHashAndReset()) ==
                fixture.RootElement.GetProperty("hashes").GetProperty(name).GetString(), $"{name} player tables");
        }
    }
}
