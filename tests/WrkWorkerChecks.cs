using System.Security.Cryptography;
using Northwind;

public partial class TestRunner
{
    private void WrkWorkerChecks()
    {
        var hashes = GameData.Read<Dictionary<string, string>>("res://tests/fixtures/wrk-worker.json");
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        foreach (int entry in new[] { 0x524, 0x5b3, 0x756, 0x79d, 0x7f5, 0x986, 0xa75, 0x9ed })
        {
            for (int i = 0; i < 512; i++)
            {
                var log = new List<byte>();
                byte[] r = new byte[80], participant = new byte[48], template = new byte[124];
                for (int j = 0; j < r.Length; j++) r[j] = (byte)(i+j*7);
                r[0x14] = (byte)i; r[0x17] = (byte)(i&1); r[0x2e] = (byte)(i&2);
                r[0x31] = (byte)(entry == 0x7f5 ? i>>8 : (i>>2)&3);
                r[0x19] = new byte[] { 0, 1, 127, 128 }[(i>>4)&3];
                BitConverter.TryWriteBytes(participant.AsSpan(0x2c), i-10);
                template[0x46] = 180; template[0x78] = 46;
                byte bl = (byte)(64+(i>>6)%2);
                var world = new UnitScriptReplay(0, [77], log);
                var g = new BuildingRegs { Ecx = 123, Edx = 456 };
                void Service(int slot, BuildingRegs regs)
                {
                    if (slot == 0x1d) { log.Add((byte)'D'); return; }
                    if (slot != 0x59) throw new InvalidOperationException();
                    foreach (uint value in new[] { regs.Eax, regs.Ecx, regs.Edx })
                        log.AddRange(BitConverter.GetBytes(value));
                    regs.Eax = (byte)regs.Eax == 1 ? new uint[] { 0, 3, 0x100000, 0x200000 }[i&3] : (uint)(i>>2)&3;
                    regs.Ecx = 11; regs.Edx = 22;
                }
                bool? zf = null;
                switch (entry)
                {
                    case 0x524: OriginalWrkWorker.RegisterMine(r, g, Service); break;
                    case 0x5b3: zf = OriginalWrkWorker.NoDeposit(g, Service); break;
                    case 0x756:
                        if ((r[0x14]&128) == 0) break;
                        r[0x14] &= 127;
                        world.Redraw();
                        OriginalWrkWorker.FarmCounter(r, participant, template, false);
                        break;
                    case 0x79d: OriginalWrkWorker.FarmCounter(r, participant, template, true); break;
                    case 0x7f5: OriginalUnitScript.Worker2(world, r, 7, bl, 0, (byte)i); break;
                    case 0x9ed: OriginalUnitScript.Worker2(world, r, i>>6, bl, 2); break;
                    default: zf = OriginalWrkWorker.CarrierStep(world, r, bl, entry == 0xa75); break;
                }
                digest.AppendData(r);
                digest.AppendData(participant.AsSpan(0x2c));
                digest.AppendData(log.ToArray());
                if (zf.HasValue) digest.AppendData(new byte[] { (byte)(zf.Value ? 1 : 0) });
            }
            Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == hashes[$"{entry:x}"],
                $"ARMY__02.WRK {entry:X} matches 512 Unicorn runs");
        }
    }
}
