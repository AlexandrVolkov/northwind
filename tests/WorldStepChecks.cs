using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private sealed class FrameWorld : IUnitActionWorld
    {
        public byte[] Ds { get; } = new byte[65536];
        public List<uint> Calls { get; } = [];
        public byte[] Current = [];
        public Action UpdateUnit = () => throw new InvalidDataException();
        public void Call(uint address, ActionRegs g)
        {
            switch (address)
            {
                case 0x90e9:
                    UpdateUnit();
                    break;
                case 0x4006d:
                case 0x408b0:
                    OriginalUnitActions.F82C3(this, g, Current);
                    break;
                case 0x8d89:
                    var decoded = new OrderRegs { Eax = g.Eax, Ecx = g.Ecx, Edx = g.Edx };
                    var globals = new OriginalUnitOrders.Globals();
                    OriginalUnitOrders.Decode(Current, decoded, globals);
                    Ds[0x522] = globals.G522;
                    g.Eax = decoded.Eax;
                    g.Ecx = decoded.Ecx;
                    g.Edx = decoded.Edx;
                    g.Zf = decoded.Zf;
                    break;
                default:
                    Calls.Add(address);
                    break;
            }
        }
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
        public byte G1C9F { get => Ds[0x1c9f]; set => Ds[0x1c9f] = value; }
        public byte G522 => throw new NotSupportedException();
        public uint G50E { get => BitConverter.ToUInt32(Ds, 0x50e); set => Put(0x50e, value); }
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
        CheckWorldFrames(false);
        CheckWorldFrames(true);
        CheckWorldFrames(true, workers: true);
    }

    private void CheckWorldFrames(bool militia, bool workers = false)
    {
        string suffix = workers ? "-workers" : militia ? "-militia" : "";
        using var doc = GameData.Read<JsonDocument>($"res://tests/fixtures/world-step{suffix}.json");
        using var dat = GameData.Read<JsonDocument>("res://assets/imported/templates.json");
        var templates = dat.RootElement.GetProperty("armies").GetProperty("ARMY__02.DAT").GetProperty("templates");
        byte[] militiaTemplate = Convert.FromHexString(templates[0].GetProperty("raw_record_hex").GetString()!);
        byte[] workerTemplate = Convert.FromHexString(templates[10].GetProperty("raw_record_hex").GetString()!);
        var states = doc.RootElement.GetProperty("states").EnumerateArray()
            .Select(e => Convert.FromHexString(e.GetString()!)).ToArray();
        var w = new FrameWorld();
        var d = w.Ds;
        byte[][] owners = [new byte[245], new byte[245]];
        var pool = Enumerable.Range(0, workers ? 240 : 128).Select(i => (byte)i).ToArray();
        for (int k = 0; k < 2; k++)
        {
            owners[k][9] = owners[k][14] = (byte)(64*k);
            owners[k][36] = 2;
            owners[k][40] = 3;
            owners[k][44] = 98;
            owners[k][48] = 40;
            if (!militia) continue;
            int stride = workers ? 103 : 49;
            int start = 16+stride*k;
            owners[k][14] = (byte)start;
            owners[k][9] = (byte)(start+stride);
            Span<byte> r = pool.AsSpan(start,49);
            r.Clear();
            r[0] = 2;
            r[3] = (byte)k;
            r[16] = 49;
            r[20] = 64;
            r[21] = 2;
            r[23] = (byte)(7+128*k);
            r[25] = 10;
            r[46] = 253;
            r[28] = (byte)(k == 0 ? 16+stride : 16);
            if (!workers) continue;
            var worker = pool.AsSpan(start+49,54);
            worker.Clear();
            worker[0] = 2;
            worker[3] = (byte)k;
            worker[14] = 10;
            worker[16] = 54;
            worker[21] = 2;
            worker[22] = 32;
            worker[25] = 5;
            worker[26] = 7;
            worker[46] = 240;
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
        if (militia) fields = [..fields, (0x50e,4), (0x1c9f,1), (0x19eb,2)];
        var terrain = GameData.Read<OriginalTerrainData>("res://data/original_terrain.json");
        var props = new byte[8];
        var cells = new uint[256];
        var random = new OriginalTerrainCatalog(props, terrain);
        var vitals = new VitalsProbe((-1,-1));
        var motion = new WorkerTargets([]);
        uint currentOffset = 0;
        w.UpdateUnit = () =>
        {
            OriginalWorkerCycle.Update(w.Current, Template(w.Current[0], w.Current[14]), d[0x19ea], cells, props,
                random, vitals, motion, 0x60000u + currentOffset);
            d[0x19eb] = random.RandomIndex;
            d[0x19ec] = random.SecondaryIndex;
        };
        byte[] Template(byte army, byte kind) => (army, kind) switch
        {
            (2, 0) when militia => militiaTemplate,
            (2, 10) when workers => workerTemplate,
            _ => throw new InvalidDataException()
        };
        OriginalObjectCycle.Template Resolve(byte army, byte kind)
        {
            var t = Template(army, kind);
            return new(0x52000u+171u*kind, 0x40000+BitConverter.ToUInt32(t,59), t[3], t[4]);
        }
        void Dispatch(OriginalObjectCycle.Update update)
        {
            if (update.Ah != 1) throw new InvalidDataException();
            currentOffset = update.Offset;
            var r = pool.AsSpan((int)update.Offset, pool[update.Offset+16]);
            w.Current = r.ToArray();
            switch (update.Template.Script)
            {
                case 0x40000: OriginalWorldStep.Militia(w, w.Current, 0x40000); break;
                case 0x407f5: OriginalWorldStep.Worker(w, w.Current, 0x40000); break;
                default: throw new InvalidDataException();
            }
            w.Current.CopyTo(r);
        }
        int i = 0;
        foreach (var row in doc.RootElement.GetProperty("frames").EnumerateArray())
        {
            w.Calls.Clear();
            d[0x19e4] = unchecked((byte)(2*i));
            w.Put(0x1c35, i switch { 7 => 0x4au, 16 => 0x4eu, _ => 0u });
            step.Step(Resolve, Dispatch, Template, UpdateEffects,
                () => throw new InvalidDataException(),
                () => fog.Draw(frame, d.AsSpan(0x33c,784), map, 16, 16, 0, 0, 0));
            d.AsSpan(0x33c,784).CopyTo(frame.AsSpan(640*480));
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
