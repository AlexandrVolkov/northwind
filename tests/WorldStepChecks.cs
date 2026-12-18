using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private sealed class FrameWorld : IUnitActionWorld, IBuildingScriptWorld
    {
        public byte[] Ds { get; } = new byte[65536];
        public List<uint> Calls { get; } = [];
        public byte[] Current = [];
        public byte[] Properties = [];
        public uint[] Cells = [];
        public Action UpdateUnit = () => throw new InvalidDataException();
        public void Call(uint address, ActionRegs g)
        {
            switch (address)
            {
                case 0xc4cd:
                    OriginalUnitActions.FC4CD(this, g, Current);
                    break;
                case 0x90e9:
                    UpdateUnit();
                    break;
                case 0x408bc:
                    OriginalUnitActions.F84AA(this, g, Current);
                    break;
                case 0xd101:
                    uint tile = Cells[g.Ch*Ds[0x18de]+g.Cl] & 0xffff;
                    g.Eax = OriginalForestryRules.TerrainCode(BitConverter.ToUInt32(Properties, (int)tile*8));
                    break;
                case 0x8af4:
                    OriginalUnitActions.F8AF4(this, g, Current);
                    break;
                case 0x8c89:
                    OriginalUnitActions.F8C89(this, g, Current);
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
        public void Service(int slot, BuildingRegs g)
        {
            if (slot != 0x121) throw new InvalidDataException($"Unexpected FS:{slot:X}");
            OriginalUnitActions.FCC7B(this, new ActionRegs(), Current);
        }
        public byte[] DispatchTemplate() => Template;
        public void BeforeHandler(int state, uint ebx, uint handler, uint ecx) => G50E = 0x40000+handler;
        public bool AfterHandler(bool handlerZf) => OriginalWorldStep.FinishBuilding(Current, Template,
            Ds[0x19ea], handlerZf, (_, _, _, _) => throw new InvalidDataException(),
            () => throw new InvalidDataException());
        public (byte[] Participant, byte[] Template, uint Pointer) Participant6D() => throw new NotSupportedException();
        public uint TemplateFlags71() => throw new NotSupportedException();
        public (bool Zf, byte[] Object, uint Flags) Service79() => throw new NotSupportedException();
        public byte[] Service1B7(byte al) => throw new NotSupportedException();
        public byte Random() => throw new NotSupportedException();
        public void Appearance(byte army) => throw new NotSupportedException();
        public void Voice() => throw new NotSupportedException();
        public void Vitals() => throw new NotSupportedException();
        public void Service115() => throw new NotSupportedException();
        public uint TemplateFlagsA1() => throw new NotSupportedException();
        public byte[] Created => throw new NotSupportedException();
        public uint CreatedRel => throw new NotSupportedException();
        public uint Edi75Rel => throw new NotSupportedException();
        public byte Tick => throw new NotSupportedException();
        public byte ParticipantCount => throw new NotSupportedException();
        public uint ParentAddress => throw new NotSupportedException();
        public void ServiceC5(byte[] r) => throw new NotSupportedException();
        public void Actions() => throw new NotSupportedException();
        public uint RecordAddress => throw new NotSupportedException();
        public void Out(ushort port, byte value) => throw new NotSupportedException();
        public byte[] ObjectAt(uint pointer) => throw new NotSupportedException();
        public byte[] Template { get; set; } = [];
        public byte[] Stats => throw new NotSupportedException();
        public uint PoolBase => throw new NotSupportedException();
        public uint G512 { get => throw new NotSupportedException(); set => throw new NotSupportedException(); }
        public uint G51A => throw new NotSupportedException();
        public uint G51E => throw new NotSupportedException();
        public byte G1C9F { get => Ds[0x1c9f]; set => Ds[0x1c9f] = value; }
        public byte G522 => throw new NotSupportedException();
        public uint G50E { get => BitConverter.ToUInt32(Ds, 0x50e); set => Put(0x50e, value); }
        public byte[] PartOf(byte owner) => throw new NotSupportedException();
        public uint PlanePointer(uint k) => k == 0 ? 0x33000u : throw new InvalidDataException();
        public uint PlaneRead(uint address) => address is >= 0x33000 and < 0x34000 ? 0u : throw new InvalidDataException();
        public void PlaneWrite(uint address, uint value) => throw new NotSupportedException();
        public uint ArmyTable(byte army) => army == 2 ? 0x52000u : throw new InvalidDataException();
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
        foreach (string name in new[] { "", "-militia", "-workers", "-castle", "-forest", "-settlement" })
            CheckWorldFrames(name);
    }

    private void CheckWorldFrames(string suffix)
    {
        bool settlement = suffix == "-settlement";
        bool forest = settlement || suffix == "-forest";
        bool castle = forest || suffix == "-castle";
        bool workers = castle || suffix == "-workers";
        bool militia = workers || suffix == "-militia";
        using var doc = GameData.Read<JsonDocument>($"res://tests/fixtures/world-step{suffix}.json");
        using var dat = GameData.Read<JsonDocument>("res://assets/imported/templates.json");
        var templates = dat.RootElement.GetProperty("armies").GetProperty("ARMY__02.DAT").GetProperty("templates");
        byte[] militiaTemplate = Convert.FromHexString(templates[0].GetProperty("raw_record_hex").GetString()!);
        byte[] castleTemplate = Convert.FromHexString(templates[2].GetProperty("raw_record_hex").GetString()!);
        byte[] workerTemplate = Convert.FromHexString(templates[10].GetProperty("raw_record_hex").GetString()!);
        var states = doc.RootElement.GetProperty("states").EnumerateArray()
            .Select(e => Convert.FromHexString(e.GetString()!)).ToArray();
        var w = new FrameWorld();
        var d = w.Ds;
        byte[][] owners = [new byte[245], new byte[245]];
        var pool = Enumerable.Range(0, castle ? 288 : workers ? 240 : 128).Select(i => unchecked((byte)i)).ToArray();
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
            if (forest)
            {
                worker[20] = 3;
                worker[50] = (byte)(7+2*k);
                worker[51] = (byte)(7+k);
                worker[52] = 20;
                BitConverter.TryWriteBytes(worker[4..], 32*worker[50]-16);
                BitConverter.TryWriteBytes(worker[8..], 32*worker[51]+16);
            }
        }
        if (castle)
        {
            BitConverter.GetBytes(271).CopyTo(owners[1],9);
            var building = pool.AsSpan(222,49);
            building.Clear();
            building[0] = building[14] = 2;
            building[3] = 1;
            building[16] = 49;
            building[25] = building[26] = 127;
            building.Slice(34,6).Fill(255);
            building[1] = 0x74;
            building[2] = 3;
            building[4] = building[8] = 224;
        }
        byte size = castle ? (byte)32 : (byte)16;
        d[0x18de] = d[0x18e2] = size;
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
        var (map, _) = FogInputs(size, size, 2);
        byte[] frame = new byte[640*480+784];
        (int Address, int Size)[] fields = [(16,1),(0x13d,1),(0x17f,4),(0x19e4,7),(0x1c4d,3),
            (0x1ca9,4),(0x1c61,1),(0x908e,1),(0x19e0,4)];
        if (militia) fields = [..fields, (0x50e,4), (0x1c9f,1), (0x19eb,2)];
        var terrain = GameData.Read<OriginalTerrainData>("res://data/original_terrain.json");
        var props = w.Properties = new byte[16];
        var cells = w.Cells = new uint[size*size];
        if (forest)
        {
            props[8] = 1;
            cells[7*size+7] = cells[8*size+9] = 1;
        }
        var random = new OriginalTerrainCatalog(props, terrain);
        var vitals = new VitalsProbe((-1,-1));
        var motion = new WorkerTargets([], () => w.Calls.Add(0x9727), side: size);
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
            (2, 2) when castle => castleTemplate,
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
            w.Template = Template(r[0], r[14]);
            switch (update.Template.Script)
            {
                case 0x40000: OriginalWorldStep.Militia(w, w.Current, 0x40000); break;
                case 0x400fe:
                    OriginalBuildingScripts.Run(w, w.Current, 1, 0, 9, null, out _);
                    break;
                case 0x407f5: OriginalWorldStep.Worker(w, w.Current, 0x40000); break;
                default: throw new InvalidDataException();
            }
            w.Current.CopyTo(r);
        }
        var ai = new AiTurnProbe(2);
        var expectedBlock = new byte[OriginalAiRules.BlockSize];
        if (settlement)
        {
            d[0x6c8] = 1;
            ai.Block(1)[0] = 1;
            ai.Block(1)[1] = 224;
            ai.Block(1)[0x6b] = 99;
            owners[1][0xb9] = 4;
            BitConverter.GetBytes(301).CopyTo(owners[1], 24);
            owners[1][28] = 100;
            owners[1][32] = 73;
        }
        IEnumerable<(byte[], byte[])> Chain()
        {
            int end = BitConverter.ToInt32(owners[1], 9);
            for (int pos = BitConverter.ToInt32(owners[1], 14); pos < end;)
            {
                int stride = BitConverter.ToInt32(pool, pos+16);
                if (stride < 32 || stride > end-pos) throw new InvalidDataException();
                yield return (pool[pos..(pos+stride)], Template(pool[pos], pool[pos+14]));
                pos += stride;
            }
        }
        void Settlement()
        {
            if (!settlement) throw new InvalidDataException();
            for (int k = 0; k < 2; k++) owners[k].CopyTo(ai.Participant(k));
            OriginalWorldStep.Settlement(ai, 1, Chain(), map);
            for (int k = 0; k < 2; k++) ai.Participant(k).CopyTo(owners[k]);
        }
        int i = 0;
        foreach (var row in doc.RootElement.GetProperty("frames").EnumerateArray())
        {
            w.Calls.Clear();
            d[0x19e4] = unchecked((byte)(2*i));
            w.Put(0x1c35, i switch { 7 => 0x4au, 16 => 0x4eu, _ => 0u });
            step.Step(Resolve, Dispatch, Template, UpdateEffects, Settlement,
                () => fog.Draw(frame, d.AsSpan(0x33c,784), map, size, size, 0, 0, 0));
            d.AsSpan(0x33c,784).CopyTo(frame.AsSpan(640*480));
            var state = states[row[0].GetInt32()];
            Compare(0x97a, owners[0], state.AsSpan(0,245));
            Compare(0xa6f, owners[1], state.AsSpan(245,245));
            Compare(0x60000, pool, state.AsSpan(490));
            if (settlement)
            {
                foreach (var delta in row[4].EnumerateArray())
                    expectedBlock[delta[0].GetInt32()] = delta[1].GetByte();
                Compare(0x72000, ai.Block(1), expectedBlock);
            }
            var counters = Convert.FromHexString(row[1].GetString()!);
            int offset = 0;
            foreach (var (address, length) in fields)
            {
                Compare(address, d.AsSpan(address,length), counters.AsSpan(offset,length));
                offset += length;
            }
            Check(Convert.ToHexStringLower(SHA256.HashData(frame)) == row[2].GetString(), $"World{suffix} fog frame {i}");
            Check(w.Calls.SequenceEqual(row[3].EnumerateArray().Select(e => e.GetUInt32())), $"World{suffix} calls frame {i}");
            i++;
        }
        Check(i == 256, "World frame count");

        void Compare(int address, ReadOnlySpan<byte> actual, ReadOnlySpan<byte> expected)
        {
            for (int j = 0; j < expected.Length; j++)
                if (actual[j] != expected[j])
                    throw new InvalidDataException($"World{suffix} frame {i} at {address+j:X} expected {expected[j]:X2} got {actual[j]:X2}");
        }
    }
}
