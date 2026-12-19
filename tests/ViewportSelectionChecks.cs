using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void ViewportSelectionChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/viewport-selection.json");
        using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        Span<byte> result = stackalloc byte[5];
        var histogram = new Dictionary<int, int>();
        uint[] attributes = [0, 0, 4, 8, 0];
        int[] dx = [-1, 0, 13, 14, 4, 8], dy = [-1, 0, 13, 14];
        for (int i = 0; i < 128; i++)
        {
            var pointer = new OriginalPointerCommands();
            var ai = new byte[0x1a35];
            ai[0] = (byte)(i % 4);
            byte x = (byte)(i*7 % 19), y = (byte)(i*11 % 19);
            int used = i % 8 == 7 ? 255 : i % 7;
            ai.AsSpan(0x7b+256-used, used).Fill(1);
            var grid = new uint[3,32,32];
            var records = new byte[24][];
            for (int j = 0; j < records.Length; j++)
            {
                int col = (x+dx[j%6]+32)%32, row = (y+dy[j/6]+32)%32;
                var obj = records[j] = new byte[64];
                obj[3] = (byte)((ai[0]+((j+i)%5 == 0 ? 1 : 0))%4);
                obj[14] = (byte)j;
                obj[15] = (byte)(i%11 != 0 && (j+i)%7 != 0 ? 1 : 0);
                grid[j%3,col,row] = (uint)(64*(j+1));
            }
            if (i % 3 == 1) grid[1,x,y] = grid[2,x,y] = 64*8;
            int hits = pointer.SelectViewport(x, y, ai, records.Where(r => r[3] == ai[0]),
                (layer,col,row) => grid[layer,col,row], offset => records[offset/64-1],
                (_,kind) => attributes[(kind+i)%5]) ?? -1;
            histogram[hits] = histogram.GetValueOrDefault(hits)+1;
            BinaryPrimitives.WriteInt32LittleEndian(result, hits);
            result[4] = pointer.PendingGroup;
            hash.AppendData(result);
            hash.AppendData(ai);
            hash.AppendData(records.Select(r => r[27]).ToArray());
        }
        foreach (var pair in fixture.RootElement.GetProperty("histogram").EnumerateObject())
            Check(histogram.GetValueOrDefault(int.Parse(pair.Name)) == pair.Value.GetInt32(), $"Enter hits {pair.Name}");
        Check(Convert.ToHexStringLower(hash.GetHashAndReset()) == fixture.RootElement.GetProperty("sha256").GetString(),
            "Enter viewport selection through B616");
    }
}
