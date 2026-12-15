using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private sealed class FrameWorld : IUnitActionWorld
    {
        public byte[] Ds { get; } = new byte[65536];
        public List<uint> Calls { get; } = [];
        public void Call(uint address, ActionRegs g) => Calls.Add(address);
        public byte Fs10 { get => Ds[16]; set => Ds[16] = value; }
        public byte Fs13D { get => Ds[0x13d]; set => Ds[0x13d] = value; }
        public uint Fs17F { get => BitConverter.ToUInt32(Ds, 0x17f); set => Put(0x17f, value); }
        public void Put(int offset, uint value) => BitConverter.GetBytes(value).CopyTo(Ds, offset);
        public void Out(ushort port, byte value) => throw new NotSupportedException();
        public byte[] ObjectAt(uint pointer) => throw new NotSupportedException();
        public byte[] Template => throw new NotSupportedException();
        public byte[] Stats => throw new NotSupportedException();
        public uint PoolBase => throw new NotSupportedException();
        public uint G512 { get => throw new NotSupportedException(); set => throw new NotSupportedException(); }
        public uint G51A => throw new NotSupportedException();
        public uint G51E => throw new NotSupportedException();
        public byte G1C9F { get => throw new NotSupportedException(); set => throw new NotSupportedException(); }
        public byte G522 => throw new NotSupportedException();
        public uint G50E { get => throw new NotSupportedException(); set => throw new NotSupportedException(); }
        public byte[] PartOf(byte owner) => throw new NotSupportedException();
        public uint PlanePointer(uint k) => throw new NotSupportedException();
        public uint PlaneRead(uint address) => throw new NotSupportedException();
        public void PlaneWrite(uint address, uint value) => throw new NotSupportedException();
        public uint ArmyTable(byte army) => throw new NotSupportedException();
        public byte TableByte(uint address) => throw new NotSupportedException();
        public byte G525 => throw new NotSupportedException();
        public byte G526 => throw new NotSupportedException();
        public byte G1C61 { get => throw new NotSupportedException(); set => throw new NotSupportedException(); }
        public uint G2730 => throw new NotSupportedException();
        public byte[] Route => throw new NotSupportedException();
        public uint TileDescriptor(uint tile) => throw new NotSupportedException();
        public byte[] L3 => throw new NotSupportedException();
        public void CallHandler(uint mode, ActionRegs g) => throw new NotSupportedException();
        public byte Peek(uint address) => throw new NotSupportedException();
        public void Poke(uint address, byte value) => throw new NotSupportedException();
        public uint TileProperty(uint cell, int offset) => throw new NotSupportedException();
        public void SetG1CCB(int index, byte value) => throw new NotSupportedException();
    }

    private void WorldStepChecks()
    {
        using var doc = GameData.Read<JsonDocument>("res://tests/fixtures/world-step.json");
        var states = doc.RootElement.GetProperty("states").EnumerateArray()
            .Select(e => Convert.FromHexString(e.GetString()!)).ToArray();
        var w = new FrameWorld();
        var d = w.Ds;
        byte[][] owners = [new byte[245], new byte[245]];
        var pool = Enumerable.Range(0, 128).Select(i => (byte)i).ToArray();
        for (int k = 0; k < 2; k++)
        {
            owners[k][9] = owners[k][14] = (byte)(64*k);
            owners[k][36] = 2;
            owners[k][40] = 3;
            owners[k][44] = 98;
            owners[k][48] = 40;
        }
        d[0x18de] = d[0x18e2] = 16;
        d[0x908e] = 0xfc;
        d[0x1c4f] = 2;
        d[0x19e9] = 255;
        d[0x19ea] = 254;
        w.Put(0x1ca9, 0xfffffffe);
        w.Put(0x1cad, uint.MaxValue);
        w.Put(0x19e0, 0x70000);
        var step = new OriginalWorldStep(w, owners, pool);
        var effects = new EffectMemory { Base = 0x70000, HighWater = 0x70000, Pool = new byte[34] };
        effects.Pool[0] = 255;
        void UpdateEffects()
        {
            OriginalEffectPool.Update(effects, new ActionRegs(), true,
                (_, _, _, _, _, _) => throw new InvalidDataException());
            w.Put(0x19e0, effects.HighWater);
        }
        var fog = new OriginalFogPass(OriginalFogGraphics.Load());
        var (map, _) = FogInputs(16, 16, 2);
        byte[] frame = new byte[640*480+784];
        (int Address, int Size)[] fields = [(16,1),(0x13d,1),(0x17f,4),(0x19e4,7),(0x1c4d,3),
            (0x1ca9,4),(0x1c61,1),(0x908e,1),(0x19e0,4)];
        int i = 0;
        foreach (var row in doc.RootElement.GetProperty("frames").EnumerateArray())
        {
            w.Calls.Clear();
            d[0x19e4] = unchecked((byte)(2*i));
            w.Put(0x1c35, i switch { 7 => 0x4au, 16 => 0x4eu, _ => 0u });
            step.Step((_, _) => throw new InvalidDataException(), _ => throw new InvalidDataException(),
                (_, _) => throw new InvalidDataException(), UpdateEffects,
                () => throw new InvalidDataException(),
                () => fog.Draw(frame, frame.AsSpan(640*480), map, 16, 16, 0, 0, 0));
            var state = states[row[0].GetInt32()];
            Compare(0x97a, owners[0], state.AsSpan(0,245));
            Compare(0xa6f, owners[1], state.AsSpan(245,245));
            Compare(0x60000, pool, state.AsSpan(490));
            var counters = Convert.FromHexString(row[1].GetString()!);
            int offset = 0;
            foreach (var (address, size) in fields)
            {
                Compare(address, d.AsSpan(address,size), counters.AsSpan(offset,size));
                offset += size;
            }
            Check(Convert.ToHexStringLower(SHA256.HashData(frame)) == row[2].GetString(), $"World fog frame {i}");
            Check(w.Calls.SequenceEqual(row[3].EnumerateArray().Select(e => e.GetUInt32())), $"World calls frame {i}");
            i++;
        }
        Check(i == 256, "World frame count");

        void Compare(int address, ReadOnlySpan<byte> actual, ReadOnlySpan<byte> expected)
        {
            for (int j = 0; j < expected.Length; j++)
                if (actual[j] != expected[j])
                    throw new InvalidDataException($"Frame {i} at {address+j:X} expected {expected[j]:X2} got {actual[j]:X2}");
        }
    }
}
