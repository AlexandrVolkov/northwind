using System.Security.Cryptography;
using Northwind;

public partial class TestRunner
{
    private sealed class WorkerTargets(byte[] target, Action? impact = null, byte side = 16) : IMotionWorld
    {
        public byte PlayerOwner => 0;
        public byte MapWidth => side;
        public byte MapHeight => side;
        public byte WalkStep(uint request) => throw new InvalidOperationException();
        public byte MoveStep(uint request) => throw new InvalidOperationException();
        public bool TurnStep(byte heading) => throw new InvalidOperationException();
        public byte BorderEvents() => throw new InvalidOperationException();
        public bool DeathCheck() => throw new InvalidOperationException();
        public void Die() => throw new InvalidOperationException();
        public void Effect(byte army, byte type, byte layer, uint x, uint y, uint self, uint tx, uint ty) => (impact ?? throw new InvalidOperationException())();
        public byte[]? Resolve(uint reference) => reference == 128 ? target : null;
    }

    private void WorkerMotionChecks()
    {
        var constants = GameData.Read<OriginalTerrainData>("res://data/original_terrain.json");
        var properties = new byte[8];
        var cells = new uint[256];
        var vitals = new VitalsProbe((-1, -1));
        var hashes = GameData.Read<string[]>("res://tests/fixtures/worker-motion.json");
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        foreach (bool obj in new[] { false, true })
        {
            for (int i = 0; i < 128; i++)
            {
                var effects = new EffectMemory { Base = 0x60000, HighWater = 0x60000, LimitX = 512, LimitY = 512 };
                effects.WrkBase[0] = 0x40000;
                Array.Fill(effects.Pool, (byte)255, 0, 34);
                byte[] r = new byte[80], target = new byte[80], t = new byte[171];
                r[0] = 2; r[3] = 1; r[0x25] = (byte)i; r[0x2d] = 0x30; r[0x2f] = 23;
                r[25] = r[26] = 25;
                t[0x45] = 25; t[0x58] = 1;
                var random = new OriginalTerrainCatalog(properties, constants) { RandomIndex = (byte)i, SecondaryIndex = (byte)(2*i) };
                r[0x22] = (byte)(obj ? 255 : i); r[0x23] = 7; r[0x1c] = 128;
                BitConverter.TryWriteBytes(r.AsSpan(4), i*4);
                r[8] = 240;
                BitConverter.TryWriteBytes(target.AsSpan(4), 500+i);
                BitConverter.TryWriteBytes(target.AsSpan(8), 300-i);
                target[13] = (byte)(128+i);
                new byte[] { 250, 1, 3, 5, 2, 1, 2 }.CopyTo(t, 0x48);
                for (int j = 0; j < 16; j++) t[0x60+j] = (byte)(246+j);
                t[0x70] = (byte)(132+i%2);
                var world = new OriginalWorkerMotion(new WorkerTargets(target), effects,
                    (army, type) => type == 4 ? 0x6feu : 0x735u,
                    (ax, bx, cx, dx, di, si) =>
                    {
                        if (bx != 0x20000 || cx != BitConverter.ToUInt16(r, 0x28) || dx != BitConverter.ToUInt16(r, 0x2a))
                            throw new InvalidOperationException("Wrong 9727 stack arguments");
                        OriginalEffectSparks.Run(random.NextRandomByte, r, effects.Pool, 0, effects.ScriptAddress == 0x40735);
                    });
                for (int step = 0; step < 8; step++)
                {
                    OriginalWorkerCycle.Update(r, t, (byte)(i%2), cells, properties, random, vitals, world, 0x20000);
                    digest.AppendData(r);
                    digest.AppendData(effects.Pool.AsSpan(0, 34));
                    digest.AppendData(new byte[] { random.RandomIndex, random.SecondaryIndex });
                    digest.AppendData(BitConverter.GetBytes(effects.ScriptAddress));
                    digest.AppendData(BitConverter.GetBytes(effects.HighWater));
                    digest.AppendData(new byte[] { (byte)(r[0x2d]&15) });
                }
            }
            Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == hashes[obj ? 1 : 0],
                $"9210 through 9727 and WRK, object target {obj}");
        }
    }
}
