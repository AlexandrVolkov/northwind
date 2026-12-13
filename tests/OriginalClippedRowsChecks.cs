using Northwind;
using System.Security.Cryptography;
using System.Text.Json;

public partial class TestRunner
{
    private void OriginalClippedRowsChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/clipped-rows.json");
        byte[] source = new byte[2048], table = new byte[256], screen = new byte[4480];
        for (int n = 0; n < source.Length; n++) source[n] = (byte)(n*13+89);
        for (int n = 0; n < table.Length; n++) table[n] = (byte)(n*91+47);
        foreach (var entry in new[] { "1E048", "1E04A", "1E072" })
        {
            using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            for (int i = 0; i < 256; i++)
            {
                int width = 2+i%254, cut = 1+(i*59)%(width-1);
                Array.Fill(screen, (byte)0xa5);
                var end = OriginalClippedRows.Draw(source, screen, table, i, i, (byte)width, (byte)(1+i%7),
                    (byte)(entry == "1E04A" ? width-cut : 0), (byte)cut, entry == "1E048");
                hash.AppendData(screen);
                hash.AppendData(BitConverter.GetBytes(end.Source));
                hash.AppendData(BitConverter.GetBytes(end.Destination));
            }
            Check(Convert.ToHexStringLower(hash.GetHashAndReset()) ==
                fixture.RootElement.GetProperty("hashes").GetProperty(entry).GetString(), $"{entry} clipped rows");
        }
    }
}
