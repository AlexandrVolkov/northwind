using System.Security.Cryptography;
using Northwind;

public partial class TestRunner
{
    private void EffectSparkChecks()
    {
        var hashes = GameData.Read<Dictionary<string, string>>("res://tests/fixtures/effect-sparks.json");
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        foreach (string entry in new[] { "6fe", "735" })
        {
            for (int seed = 0; seed < 256; seed++)
            {
                byte RandomByte() { digest.AppendData("R"u8); return (byte)seed; }
                byte[] r = new byte[34], other = new byte[34];
                Array.Fill(r, (byte)seed);
                Array.Fill(other, (byte)(255-seed));
                for (int step = 0; step < 18; step++)
                {
                    if (step == 17)
                    {
                        r[3] = r[4] = 255;
                        r[0x16] = (byte)(seed&1);
                        r[0x17] = 0;
                    }
                    int ah = step == 0 ? (seed == 1 ? 0 : seed) : 1;
                    OriginalEffectSparks.Run(RandomByte, step == 0 ? other : r, step == 0 ? r : other, ah, entry == "735");
                    digest.AppendData(r);
                    digest.AppendData(other);
                    if (step <= 16 && (r[0] == 255) != (step == 16))
                        throw new InvalidOperationException($"Spark {entry}, seed {seed}, retirement at {step}");
                }
            }
            Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == hashes[entry],
                $"Spark {entry} matches Unicorn across initialization, 16 updates and counter wrap");
        }
    }
}
