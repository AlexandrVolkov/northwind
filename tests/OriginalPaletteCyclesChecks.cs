using Northwind;
using System.Security.Cryptography;
using System.Text.Json;

public partial class TestRunner
{
    private void OriginalPaletteCyclesChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/palette-cycles.json");
        foreach (string name in new[] { "194B2", "19518" })
        {
            using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            void Service(uint address) => hash.AppendData(BitConverter.GetBytes(address));
            for (int seed = 0; seed < 3; seed++)
            {
                byte[] dac = new byte[768], source = new byte[768];
                for (int j = 0; j < dac.Length; j++)
                {
                    dac[j] = (byte)((j*37+seed*17)%64);
                    source[j] = (byte)(j*73+seed*41);
                }
                byte level = 0x55;
                if (name == "194B2") OriginalPaletteCycles.FadeOut(dac, hash.AppendData, Service);
                else OriginalPaletteCycles.FadeIn(source, dac, ref level, hash.AppendData, Service);
                hash.AppendData(new[] { level });
            }
            Check(Convert.ToHexStringLower(hash.GetHashAndReset()) ==
                fixture.RootElement.GetProperty("hashes").GetProperty(name).GetString(), $"{name} DAC sequence");
        }
    }
}
