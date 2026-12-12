using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void OriginalSoundEnvironmentChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/sound-environment.json");
        for (int group = 0; group < 5; group++)
        {
            using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            for (int i = 0; i < 300; i++)
            {
                byte letter = (byte)(1+i%255);
                byte[] key = [(byte)'v', OriginalSoundEnvironment.OtherCase(letter)];
                byte[] prefix = group switch
                {
                    0 => [.. key, 61],
                    1 => [.. "Q=1\0"u8, .. key, 61],
                    2 => [88, .. key, 61],
                    3 => [.. key, 88, 61],
                    _ => "Q=1\0"u8.ToArray()
                };
                byte[] env = [.. prefix, .. Enumerable.Repeat(letter, i%151), 0, 0];
                byte[] driver = new byte[0x32+137];
                driver.AsSpan().Fill(0xcc);
                bool carry = OriginalSoundEnvironment.Configure(env, [86, letter], 24, 0x5000, driver,
                    i%2 != 0, regs =>
                    {
                        hash.AppendData(regs);
                        return i%2 != 0 ? ushort.MaxValue : (ushort)0;
                    });
                hash.AppendData(driver, 0x32, 137);
                hash.AppendData(new byte[] { carry ? (byte)1 : (byte)0 });
            }
            Check(Convert.ToHexStringLower(hash.GetHashAndReset()) ==
                fixture.RootElement.GetProperty("hashes")[group].GetString(),
                $"13C56 driver environment group {group} matches 300 x86 cases");
        }
    }
}
