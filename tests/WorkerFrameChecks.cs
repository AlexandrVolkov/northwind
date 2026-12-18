using System.Security.Cryptography;
using Northwind;

public partial class TestRunner
{
    private void WorkerFrameChecks()
    {
        var traces = GameData.Read<string[][]>("res://tests/fixtures/worker-cycle-frames.json");
        var armies = GameData.Read<TemplatesData>("res://assets/imported/templates.json").Armies;
        foreach (byte army in new byte[] { 1, 2 })
        {
            var r = new byte[80];
            r[0] = army; r[3] = 1; r[14] = army == 1 ? (byte)15 : (byte)10;
            r[20] = 0x93; r[25] = 25; r[37] = 17;
            r[4] = 208; r[8] = 240;
            r[50] = 7; r[51] = 7; r[52] = 0xdf;
            var t = Convert.FromHexString(armies[$"ARMY__0{army}.DAT"].Templates[r[14]].RawRecordHex);
            new byte[] { 250, 1, 3, 5, 3, 2, 2 }.CopyTo(t, 0x48);
            t[0x75] = 4;
            var events = new List<byte>();
            var motion = new OriginalUnitMotion(new WorkerTargets([], () => events.Add(1)));
            var world = new UnitScriptReplay(0, [77], []);
            uint script = 0;
            int strikes = 0, clears = 0;
            var trace = traces[army-1];
            for (int tick = 0; tick < trace.Length; tick++)
            {
                events.Clear();
                bool idle = r[0x2d] == 0;
                bool finished = idle && (r[52] & 31) == 0;
                if (idle)
                    OriginalWorkerCycle.Harvest(r, t, 0, (x, y) => events.Add(2), world,
                        (a, k) => (0x40000u, a == 1 ? 0xa77u : 0x7f5u, BitConverter.ToUInt32(t, 0x40)), ref script);
                if (!finished) motion.Step(r, t, 0x20000);
                strikes += events.Count(v => v == 1);
                clears += events.Count(v => v == 2);
                if (finished)
                {
                    DeliveryCandidate Building(int index, int kind)
                    {
                        var data = Convert.FromHexString(armies["ARMY__02.DAT"].Templates[kind].RawRecordHex);
                        return new((uint)(0x20100 + 37 * index), (uint)(240 + 96 * index), 240,
                            BitConverter.ToUInt32(data, 0x40), 100, data[0x46]);
                    }
                    uint receiver = OriginalWorkerDelivery.FindReceiver(BitConverter.ToUInt32(r, 4),
                        BitConverter.ToUInt32(r, 8), [Building(0, 2), Building(1, 4)]);
                    Check(receiver == 0x20125, "Lumbermill selected despite the closer castle");
                    events.AddRange(BitConverter.GetBytes(receiver));
                }
                byte[] frame = [.. r, .. events];
                Check(Convert.ToHexStringLower(SHA256.HashData(frame)) == trace[tick],
                    $"Worker {army}, frame {tick}, action {r[20]:X2}/{r[21]:X2}, swing {r[45]:X2}, load {r[49]}");
                Check(finished == (tick == trace.Length-1), $"Worker {army} completion at frame {tick}");
            }
            Check(strikes == 31 && clears == 1 && r[49] == 3, $"Worker {army} timber grant after 31 strikes");
        }
    }
}
