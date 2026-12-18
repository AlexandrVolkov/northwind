using System.Security.Cryptography;
using Northwind;

public partial class TestRunner
{
    private sealed class VolcanoEffectReplay(int seed, IncrementalHash digest) : OriginalVolcanoScript.IWorld
    {
        public int Step;
        private void Log(ushort slot) => digest.AppendData(BitConverter.GetBytes(slot));
        public byte Random() { Log(0x109); return (byte)seed; }
        public void Scatter(byte radius, byte speed) { Log(0xad); digest.AppendData(new byte[] { radius, speed }); }
        public bool Landed() { Log(0xa5); return Step >= 1+seed%23; }
        public byte Strike(ushort ax) { Log(0xa9); Log(ax); return (byte)(seed%4); }
    }

    private void VolcanoScriptChecks()
    {
        var expected = GameData.Read<Dictionary<string, string>>("res://tests/fixtures/volcano-script.json");
        string[] addresses = ["a0", "d3", "10a"];
        for (byte kind = 0; kind < 3; kind++)
        {
            using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            for (int seed = 0; seed < (kind == 2 ? 32 : 3); seed++)
            {
                var w = new VolcanoEffectReplay(seed, hash);
                byte[] r = Enumerable.Range(0, 34).Select(j => (byte)(seed*7+j)).ToArray();
                for (; w.Step < 1000; w.Step++)
                {
                    byte ah = w.Step == 0 ? new byte[] { 0, 2, 255 }[seed%3] : (byte)1;
                    OriginalVolcanoScript.Run(w, r, kind, ah, (byte)(seed+w.Step));
                    hash.AppendData(r);
                    if (r[0] == 255) break;
                }
                Check(w.Step < 1000, $"Volcano {kind} expiry");
            }
            Check(Convert.ToHexStringLower(hash.GetHashAndReset()) == expected[addresses[kind]], $"Volcano {kind} frames");
        }
    }
}
