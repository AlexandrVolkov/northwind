using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void OriginalDiplomacyWindowChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/diplomacy-windows.json");
        var catalog = GameData.Read<DiplomacyCatalog>("res://data/diplomacy_windows.json");
        using var gate = new MemoryStream();
        for (int i = 0; i < 300; i++)
        {
            byte[] relations = new byte[16];
            for (int j = 0; j < relations.Length; j++)
                if ((j+i)%4 == 0 && i%7 != 0) relations[j] = 1;
            bool open = OriginalDiplomacyWindow.OpenRequested(relations,
                id => { gate.WriteByte((byte)id); return id <= i%16 ? 2000u : 1999u; },
                (byte)(i%3), (ushort)(i%5 == 0 ? 0 : 0x3a),
                button => { gate.WriteByte((byte)button); return i%2 != 0; });
            if (open) gate.WriteByte((byte)'Y');
            gate.WriteByte((byte)'.');
        }
        Check(Convert.ToHexStringLower(SHA256.HashData(gate.ToArray())) ==
            fixture.RootElement.GetProperty("hashes").GetProperty("EBD8").GetString(),
            "Diplomacy button, keyboard and contact threshold match 300 x86 traces");
        byte[] kinds = [0, 1, 5, 6, 10, 16, 17, 255];
        byte[] requests = [0, 5, 6, 10, 16, 17];
        uint[] scores = [1999, 2000, 3500, 5000];
        foreach (var key in new[] { "E65B", "E717", "E81A", "E9F0" })
        {
            using var stream = new MemoryStream();
            using var trace = new BinaryWriter(stream);
            for (int i = 0; i < 300; i++)
            {
                int calls = 0;
                int count = key == "E65B" ? 2+i%10 : 2;
                var players = new DiplomacyContact[count];
                for (int j = 0; j < count; j++)
                {
                    var queue = new DiplomacyMessage[8];
                    for (int n = 0; n < 8; n++)
                        queue[n] = new() { Type = kinds[(i+n)%8], Other = (byte)((i/3+n+j)%2) };
                    byte[] relations = new byte[count];
                    relations[0] = (byte)((i+j)%3);
                    players[j] = new((byte)((i+j)%13), relations, scores[(i+j)%4], (byte)((i/2)%2), queue);
                }
                for (int j = 0; j < count; j++)
                    players[0].Relations[j] = (byte)(i%5 != 0 || j == 1 ? 1+(i+j)%2 : 0);
                var window = new OriginalDiplomacyWindow(catalog, players, 0, () => (byte)(i*17+calls++*83),
                    p => p%181+10, p => p%13+8);
                var panel = key switch
                {
                    "E65B" => window.Contacts(),
                    "E717" => window.Incoming(1),
                    "E81A" => window.Outgoing(1),
                    _ => window.Reply(1, requests[i%6])
                };
                trace.Write(panel.Group);
                trace.Write(panel.Closed ? 1 : 0);
                trace.Write(calls);
                trace.Write(panel.Widgets.Count);
                foreach (var w in panel.Widgets)
                {
                    trace.Write(w.Template);
                    var record = new byte[30];
                    record[1] = (byte)w.Group;
                    BinaryPrimitives.WriteInt32LittleEndian(record.AsSpan(4), w.X);
                    BinaryPrimitives.WriteInt32LittleEndian(record.AsSpan(8), w.Y);
                    BinaryPrimitives.WriteInt32LittleEndian(record.AsSpan(12), w.Callback);
                    if (w.Sprite != 0) BinaryPrimitives.WriteUInt16LittleEndian(record.AsSpan(21), (ushort)w.Sprite);
                    else BinaryPrimitives.WriteInt32LittleEndian(record.AsSpan(18), w.Text);
                    record[23] = (byte)w.Sender;
                    record[24] = (byte)w.Recipient;
                    record[26] = (byte)w.Subject;
                    record[27] = (byte)w.Selected;
                    trace.Write(record);
                }
            }
            Check(Convert.ToHexStringLower(SHA256.HashData(stream.ToArray())) ==
                fixture.RootElement.GetProperty("hashes").GetProperty(key).GetString(),
                $"Diplomacy panel {key} matches x86 over 300 layouts");
        }
    }
}
