using System.Buffers.Binary;
using Godot;
namespace Northwind;

/// <summary>The birds of the first map (ARMY__05 0) and their generators (ARMY__05 1, six on the map; docs/world.md). WRK 70 (the generator): every 256th update
/// the settlement of the generator counts its birds and generators and, while there are fewer than four birds per generator, a new bird is made. The birds
/// fly (plane 2) and wander; they belong to a peaceful slot so that nobody attacks them and they attack nobody. Adapter: the WRK services of the bird's
/// actions (FS:15F, 173, 177) are replaced by a random wander; the generator creates the bird beside itself (FS:16B finds the spot in the original).</summary>
public sealed partial class Skirmish
{
    private readonly List<byte[]> _generators = [];
    private readonly List<SkirmishActor> _birds = [];
    public IReadOnlyList<SkirmishActor> Birds => _birds;
    public IReadOnlyList<byte[]> Generators => _generators;
    private const byte BirdOwner = 5;   // an empty, peaceful slot of the first map
    public static bool IsBird(SkirmishActor actor) => actor.Source.TemplateFile == FaunaFile && actor.Source.TemplateIndex == 0;
    /// <summary>Animals that are never drawn (wolves and bears live in the forest); birds are drawn.</summary>
    public static bool IsHiddenAnimal(SkirmishActor actor) => IsAnimal(actor) && !IsBird(actor);

    private void InitializeBirds(ScenarioData scenario, TemplatesData templates)
    {
        if (!Rules.Fauna) return;
        // The peaceful slot: at war with nobody (the scenario's relations of the empty slot are not trusted).
        Diplomacy.Hostile[BirdOwner] = 0; for (int p = 0; p < Diplomacy.Count; p++) Diplomacy.Hostile[p] &= ~(1u << BirdOwner);
        foreach (var obj in scenario.Slots.Where(s => IsFaunaSlot(s.SlotIndex)).SelectMany(s => s.Objects).Where(o => o.TemplateFile == FaunaFile))
        {
            if (obj.TemplateIndex == 1) _generators.Add(Convert.FromHexString(obj.RawRecordHex));
            else if (obj.TemplateIndex == 0) AddBird(obj, Convert.FromHexString(obj.RawRecordHex));
        }
    }

    private SkirmishActor AddBird(ObjectRecord source, byte[] record)
    {
        var template = _templates.Armies[FaunaFile].Templates[0];
        var parameters = Convert.FromHexString(template.RawRecordHex);
        record[3] = BirdOwner;
        if (BirdBrain && OriginalBrain) { record[0x0f] = 7; record[0x2d] = (byte)((record[0x2d] & 0x0f) | 0x60); }   // the script of the bird, AH = 0 (OriginalFauna.Bird): hovers at rest (+F = 7, request 6)
        var bird = new SkirmishActor { Source = source, Template = template, Parameters = parameters, Record = record, Rules = SpecOf(FaunaFile, template, parameters), Team = 4 };
        bird.Route.Attach(_routes, bird.Record);
        Actors.Add(bird); _birds.Add(bird);
        Occupancy.WriteFootprint(parameters[3], parameters[4], record[0x0d], (uint)BinaryPrimitives.ReadUInt32LittleEndian(record.AsSpan(4)), BinaryPrimitives.ReadUInt32LittleEndian(record.AsSpan(8)), bird.Id);
        return bird;
    }

    /// <summary>WRK 70, AH=1: with the low byte of the update counter zero, a generator makes a bird while the settlement has fewer than four birds per generator.</summary>
    private void TickBirds()
    {
        if (_generators.Count == 0 && _birds.Count == 0) return;
        if (_globalTick == 0)
            foreach (var generator in _generators.ToArray())   // WRK 70 AH = 1 of every generator (OriginalFauna.Generator): counter 0, fewer than four birds per generator, 9064 beside the generator, A758
                OriginalFauna.Generator(new BirdGeneratorWorld(this, generator), 1, generator);
        foreach (var bird in _birds)
        {
            if (BrainLed(bird)) continue;   // the bird flies by 12B29 (state 0: rest, turn from a wall, the walk request)
            if (!bird.Alive || bird.Stepping || bird.Goal != null || bird.Route.Count > 0) continue;
            if ((bird.Record[0x2e] & 63) != 0) continue;
            var next = bird.Cell + new Vector2I(_terrainCatalog.NextRandomByte() % 21 - 10, _terrainCatalog.NextRandomByte() % 21 - 10);
            if (Inside(next)) OrderMove(bird, next, 1);
        }
    }

    /// <summary>The services of the bird generator script (ARMY__05.WRK 70): the settlement is all birds and generators of the map (the port gives the birds the peaceful owner <see cref="BirdOwner"/>),
    /// FS:16B is the ported 9064 (<see cref="OriginalSpotFinder"/> with the placement check AC63 of the bird), FS:45 creates the bird at that spot. The services the script does not call are not driven.</summary>
    private sealed class BirdGeneratorWorld(Skirmish battle, byte[] generator) : IFaunaWorld
    {
        private uint _x, _y;
        public uint RandomA() => battle._terrainCatalog.NextRandomByte();
        public byte Tick => battle._globalTick;
        public IReadOnlyList<byte> Children(byte owner) =>
            [.. battle._birds.Where(b => b.Alive).Select(_ => (byte)0), .. battle._generators.Select(_ => (byte)1)];
        public (bool None, uint Eax, uint Ebx) Spot(byte al, byte ah)
        {
            var bird = Convert.FromHexString(battle._templates.Armies[FaunaFile].Templates[0].RawRecordHex);
            var parameters = Convert.FromHexString(battle._templates.Armies[FaunaFile].Templates[1].RawRecordHex);
            var spot = OriginalSpotFinder.Find(generator, bird, parameters, battle._terrainCatalog.NextRandomByte, (layer, x, y) =>
                OriginalCreationPlacement.Probe((byte)battle.Map.Width, (byte)battle.Map.Height, battle.Map.Cells, battle._properties, battle.Occupancy.Cells, Math.Min((byte)(layer & 3), (byte)2), bird, x, y,
                    reference => { var o = battle.ResolveMovementObject(reference); return (o.Record, o.Template); }).Status == BuilderProbe.Clear);
            _x = spot.X; _y = spot.Y;
            return (!spot.Found, (uint)(ah << 8 | al), spot.Layer);
        }
        public uint Create(byte al, byte ah, byte bl, byte bh, uint ecx, uint edx)
        {
            if (_x >= battle.Map.Width * 32 || _y >= battle.Map.Height * 32) return 0;
            return battle.SpawnBirdAt(_x, _y).Id;
        }
        public void Occupy(uint reference) { }   // 43E5: AddBird writes the footprint
        private static T No<T>() => throw new NotSupportedException("a service the bird generator does not call");
        public void Redraw() => No<int>(); public void Wounded(uint effect, uint mask) => No<int>(); public void Vitals() => No<int>(); public void UnitStep() => No<int>(); public void Tail(int kind) => No<int>();
        public uint PoolBase => No<uint>(); public uint Mask(byte owner) => No<uint>(); public void SetMask(byte owner, uint value) => No<int>();
        public (bool Found, uint Target) Scan(byte al, byte owner) => No<(bool, uint)>(); public uint TemplateFlags(uint target) => No<uint>(); public void Sound(uint eax, uint target) => No<int>();
        public (bool Zf, uint Flags) Lookup(byte[] r) => No<(bool, uint)>();
    }

    private void SpawnBird(Vector2I cell) => SpawnBirdAt((uint)(cell.X * 32 + 16), (uint)(cell.Y * 32 + 16));

    private SkirmishActor SpawnBirdAt(uint x, uint y)
    {
        var template = _templates.Armies[FaunaFile].Templates[0];
        var raw = new byte[template.RuntimeRecordBytes];
        raw[0] = (byte)Math.Max(0, _armyFiles.IndexOf(FaunaFile)); raw[3] = BirdOwner; raw[0x0d] = (byte)(Convert.FromHexString(template.RawRecordHex)[0x77] & 3); raw[0x0e] = 0;
        raw[0x14] = 0x80; raw[0x19] = raw[0x1a] = template.InitialCondition; raw[0x20] = 0xff;
        BinaryPrimitives.WriteUInt16LittleEndian(raw.AsSpan(1), template.InitialFrame);
        BinaryPrimitives.WriteUInt32LittleEndian(raw.AsSpan(4), x); BinaryPrimitives.WriteUInt32LittleEndian(raw.AsSpan(8), y);
        BinaryPrimitives.WriteUInt32LittleEndian(raw.AsSpan(0x10), (uint)raw.Length);
        var source = new ObjectRecord { RuntimeReference = _nextEconomyId++, TemplateName = template.Name, TemplateFile = FaunaFile, TemplateIndex = 0, RecordBytes = raw.Length,
            RawX = x, RawY = y, RawLayer = raw[0x0d] };
        return AddBird(source, raw);
    }
}
