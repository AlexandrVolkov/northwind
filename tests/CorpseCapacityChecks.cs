using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void CorpseCapacityChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/corpse-capacity.json");
        var root = fixture.RootElement;
        int slots = root.GetProperty("slots").GetInt32();
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        var effects = new EffectMemory { Base = 0xd0000, LimitX = 1024, LimitY = 1024 };
        byte[] unit = new byte[64];
        byte terrain = 0;
        int randomAt = 0;
        void Spawn(byte army, byte type, uint x, uint y)
        {
            var g = new ActionRegs { Eax = army, Ebx = type, Ecx = x, Edx = y };
            OriginalEffectPool.Create(effects,g,[0x40000,0,0],(a,b,c,d,address,f) =>
            {
                var record = effects.Pool.AsSpan((int)(address-effects.Base),34);
                if ((type & 127) == 3) OriginalCorpseRules.CreateBlood(record);
                else
                {
                    var blood = OriginalCorpseRules.Create(record,unit,false,terrain,()=> { randomAt++; return 0x93; });
                    if (blood is { } p) Spawn(0,0x83,p.X,p.Y);
                }
            });
        }
        int cases = 0, corpses = 0, blood = 0;
        foreach (int free in new[] { 0,1,2,slots })
        for (byte kind = 0; kind < 4; kind++)
        foreach (byte tile in new byte[] { 0,2 })
        {
            Array.Clear(effects.Pool);
            for (int at = 0; at < slots; at++) effects.Pool[at*34] = at < slots-free ? (byte)7 : (byte)255;
            effects.HighWater = effects.Base + (free == slots ? 0u : (uint)(slots*34));
            terrain = tile;
            randomAt = 0;
            Array.Clear(unit);
            BinaryPrimitives.WriteUInt16LittleEndian(unit.AsSpan(1),1000);
            unit[3] = 1;
            unit[23] = (byte)(kind << 3);
            unit[37] = 7;
            Spawn(2,1,80,112);
            for (int at = 0; at < slots; at++)
            {
                if (effects.Pool[at*34] == 1) corpses++;
                if (effects.Pool[at*34] == 3) blood++;
            }
            digest.AppendData(effects.Pool,0,slots*34);
            digest.AppendData(BitConverter.GetBytes(effects.HighWater));
            digest.AppendData(new byte[] { (byte)randomAt });
            cases++;
        }
        Check(cases == root.GetProperty("cases").GetInt32() &&
            corpses == root.GetProperty("corpses").GetInt32() && blood == root.GetProperty("blood").GetInt32() &&
            Convert.ToHexStringLower(digest.GetHashAndReset()) == root.GetProperty("sha256").GetString(),
            "Corpse creation at effect pool capacity");
    }
}
