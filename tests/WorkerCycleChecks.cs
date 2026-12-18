using System.Security.Cryptography;
using Northwind;

public partial class TestRunner
{
    private void WorkerCycleChecks()
    {
        WorkerFrameChecks();
        var hashes = GameData.Read<string[]>("res://tests/fixtures/worker-cycle.json");
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        foreach (byte army in new byte[] { 1, 2 })
        {
            for (int i = 0; i < 4096; i++)
            {
                var log = new List<byte>();
                var world = new UnitScriptReplay(0, [77], log);
                var r = new byte[80];
                r[0] = army; r[14] = army == 1 ? (byte)15 : (byte)10;
                r[20] = 0x93; r[37] = 17;
                r[22] = (byte)i; r[25] = (byte)(i/256%4 != 1 ? 1 : 0);
                r[45] = (byte)(i%16); r[47] = (byte)(i*17);
                r[49] = (byte)((i>>4)&1); r[50] = (byte)(i%48); r[51] = (byte)(i%37);
                r[52] = (byte)(i < 2048 ? i : ((i>>8)&7)*32);
                var t = new byte[171];
                t[0x75] = (byte)(i*7);
                void Clear(byte x, byte y)
                {
                    log.AddRange(BitConverter.GetBytes(0x201));
                    log.AddRange(BitConverter.GetBytes(0x101));
                    log.AddRange([x, y]);
                }
                uint address = 0;
                var result = OriginalWorkerCycle.Harvest(r, t, (byte)(i&64), Clear, world,
                    (a, k) => (0x40000u, a == 1 ? 0xa77u : 0x7f5u, 0x20000u), ref address);
                digest.AppendData(r);
                digest.AppendData(BitConverter.GetBytes(address));
                digest.AppendData(log.ToArray());
                digest.AppendData(new byte[] { result.Bl, (byte)(result.Zf ? 1 : 0) });
            }
            Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == hashes[army-1],
                $"8585 harvest through army {army} WRK matches 4096 records");
        }
    }

    private void WorkerReceiverChecks()
    {
        var hashes = GameData.Read<string[]>("res://tests/fixtures/worker-receivers.json");
        var templates = GameData.Read<TemplatesData>("res://assets/imported/templates.json").Armies["ARMY__02.DAT"].Templates;
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        foreach (byte kind in new byte[] { 2, 4, 6 })
        {
            var own = Convert.FromHexString(templates[11].RawRecordHex);
            var dest = Convert.FromHexString(templates[kind].RawRecordHex);
            for (int i = 0; i < 2048; i++)
            {
                var raw = ApproachRecord((byte)(i&0xf3), new byte[] { 0, 2, 0x22, 0x33 }[(i>>2)&3],
                    (byte)(i&63), [(uint)(144+32*(i%3)), 240, 256, 224, (uint)(i&8)]);
                raw[3] = (byte)((i>>8)&1);
                var target = new byte[37];
                target[0] = 2; target[14] = kind; target[25] = 100;
                target[5] = 1; target[8] = 224;
                BitConverter.TryWriteBytes(own.AsSpan(0x40), new[] { 0x20300, 0x21000, 0x20100, 0x300 }[i>>9]);
                var result = OriginalWorkerCycle.Approach(raw, target, own, dest, 4096, 4096);
                digest.AppendData(raw);
                digest.AppendData(target);
                digest.AppendData(new byte[] { (byte)result.Status, (byte)(result.MoveRequested ? 1 : 0),
                    (byte)(result.StopRequested ? 1 : 0) });
            }
            Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == hashes[kind/2-1], $"8F70 through WRK template {kind}");
        }
    }
}
