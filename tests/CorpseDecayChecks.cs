using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void CorpseDecayChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/corpse-decay.json");
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        var effects = new EffectMemory { Base = 0xd0000, LimitX = 1024, LimitY = 1024 };
        byte[] unit = new byte[64];
        void Spawn(byte army, byte type, uint x, uint y)
        {
            var g = new ActionRegs { Eax = army, Ebx = type, Ecx = x, Edx = y };
            OriginalEffectPool.Create(effects, g, [0x40000,0,0], (a,b,c,d,address,f) =>
            {
                var record = effects.Pool.AsSpan((int)(address-effects.Base),34);
                if ((type & 127) == 3) OriginalCorpseRules.CreateBlood(record);
                else
                {
                    var blood = OriginalCorpseRules.Create(record,unit,false,0,()=>0x93);
                    if (blood is { } p) Spawn(0,0x83,p.X,p.Y);
                }
            });
        }
        void Update(uint a, uint b, uint c, uint d, uint e, uint address)
        {
            var record = effects.Pool.AsSpan((int)(address-effects.Base),34);
            if (record[0] == 1) OriginalCorpseRules.Step(record);
            else if (record[0] == 3) OriginalCorpseRules.StepBlood(record);
            else throw new InvalidOperationException("Unexpected effect");
        }
        int events = 0;
        for (byte kind = 0; kind < 4; kind++)
        foreach (byte facing in new byte[] { 0,3,7 })
        {
            Array.Clear(effects.Pool);
            for (int at = 0; at < 962*34; at += 34) effects.Pool[at] = 255;
            effects.HighWater = effects.Base;
            Array.Clear(unit);
            unit[3] = 1;
            unit[23] = (byte)(kind << 3);
            unit[37] = facing;
            BinaryPrimitives.WriteUInt16LittleEndian(unit.AsSpan(1),1000);
            Spawn(2,1,80,112);
            for (int tick = 0; tick < 2432; tick++)
            {
                bool active = tick >= 2402 || tick % 101 != 0;
                OriginalEffectPool.Update(effects,new ActionRegs(),active,Update);
                digest.AppendData(effects.Pool,0,68);
                digest.AppendData(BitConverter.GetBytes(effects.HighWater));
                events++;
            }
            Check(effects.Pool[0] == 255 && effects.Pool[34] == 255,"Corpse and blood freed");
        }
        Check(events == fixture.RootElement.GetProperty("events").GetInt32() &&
            Convert.ToHexStringLower(digest.GetHashAndReset()) == fixture.RootElement.GetProperty("sha256").GetString(),
            "Corpse and blood lifecycle through 96CD");
    }
}
