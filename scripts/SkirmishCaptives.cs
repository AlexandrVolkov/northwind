using System.Buffers.Binary;
using Godot;
namespace Northwind;

/// <summary>The story objects of the campaign maps (docs/b07-story-packs.md): the shackled warrior (ARMY__01 20, WRK F64, map 2) and the prison (21, WRK FD1, map 6) stand in the slot of a hermit; broken, each frees
/// the bewitched warrior (ARMY__01 19, WRK DEF) of the participant 4 with the item +31 = 8 / 14h. The bewitched one cannot be killed while his participant does not own that item, and goes for the participant who
/// does. The scripts are the ported <see cref="OriginalBuildingScripts.Run"/> (kinds 26..28, tests/fixtures/building-scripts.json), here are their services. The items that lie on the maps from the start
/// (the disease ARMY__00 15 of the map 4, the crystal ball 28 of the map 5, the jug of the phantom 29) become ground items.</summary>
public sealed partial class Skirmish
{
    private const uint BewitchedScript = 0xdef;
    private readonly List<SkirmishActor> _captives = [];
    public IReadOnlyList<SkirmishActor> Captives => _captives;
    /// <summary>The shackled warrior and the prison: broken by blows, removed by their own scripts.</summary>
    public static bool IsCaptive(SkirmishActor actor) => actor.Scenery && actor.Source.TemplateFile == HordeFile && actor.Source.TemplateIndex is 20 or 21;
    public static bool IsBewitched(SkirmishActor actor) => actor.Source.TemplateIndex == 19 && actor.Source.TemplateFile == HordeFile && actor.Record.Length > 0x32;

    private void InitializeStoryObjects(ScenarioData scenario, TemplatesData templates)
    {
        if (!Rules.Fauna) return;
        foreach (var obj in scenario.Slots.Where(s => IsFaunaSlot(s.SlotIndex)).SelectMany(s => s.Objects))
        {
            bool captive = obj.TemplateFile == HordeFile && obj.TemplateIndex is 20 or 21;
            if (!captive && obj.TemplateFile != "ARMY__00.DAT") continue;
            var actor = _scenery.FirstOrDefault(a => ReferenceEquals(a.Source, obj));   // the jug of the phantom is among the decorations already
            if (actor == null)
            {
                var template = templates.Armies[obj.TemplateFile].Templates[obj.TemplateIndex]; var parameters = Convert.FromHexString(template.RawRecordHex);
                if (!captive && !OriginalObjectScripts.IsGroundItemScript(BinaryPrimitives.ReadUInt32LittleEndian(parameters.AsSpan(0x3b)))) continue;
                // the loader 2EA0 runs no script: the record of the scenario already holds what AH = 0 writes (the item +31, the health +19, the frame +1)
                actor = new SkirmishActor { Source = obj, Template = template, Parameters = parameters, Record = Convert.FromHexString(obj.RawRecordHex), Rules = SpecOf(obj.TemplateFile, template, parameters), Team = 4, Scenery = true };
                Actors.Add(actor); _scenery.Add(actor);
            }
            else if (!IsGroundItem(actor)) continue;
            actor.PoolRecord = ObjectPool.OffsetOf(obj);
            if (captive) _captives.Add(actor); else _groundItems.Add(actor);
        }
    }

    private void TickCaptives()
    {
        foreach (var captive in _captives.ToArray())
        {
            var world = new StoryWorld(this, captive);
            OriginalBuildingScripts.Run(world, captive.Record, 1, 0, captive.Source.TemplateIndex == 20 ? 27 : 28, null, out _);
            if (!world.Removed) continue;
            Actors.Remove(captive); _scenery.Remove(captive); _captives.Remove(captive);
        }
    }

    /// <summary>AH = 1 of DEF before the vitals and the unit step (<see cref="UpdateUnit"/>).</summary>
    private void StepBewitched(SkirmishActor actor) => OriginalBuildingScripts.Run(new StoryWorld(this, actor), actor.Record, 1, 0, 26, null, out _);
    /// <summary>The invincible warrior (ARMY__02 27, WRK 154E) of the blue stone.</summary>
    private const int InvincibleIndex = 0x1b;
    public static bool IsInvincible(SkirmishActor actor) => actor.Source.TemplateIndex == InvincibleIndex && actor.Source.TemplateFile == "ARMY__02.DAT";
    /// <summary>AH = 1 of 154E before the vitals: the health is full again every update while it is above zero; a message 5, 0Ah, 0Bh or 10h in the queue of his participant ends him.</summary>
    private void StepInvincible(SkirmishActor actor)
    {
        OriginalBuildingScripts.Run(new StoryWorld(this, actor), actor.Record, 1, 0, 23, null, out _);
        if (actor.Record[0x19] == 0) Kill(actor);   // the vitals FS:DD of the original find him dead in the same update
    }
    /// <summary>E69: struck down while +32 is set, the bewitched one stands up anew near the place, the old body falls. ADAPTER: the blow of the port has already cleared the cells of the old body.</summary>
    private void ReviveBewitched()
    {
        foreach (var fallen in Actors.Where(a => IsBewitched(a) && !a.Alive && a.Record[0x32] != 0).ToArray()) StepBewitched(fallen);
    }

    /// <summary>The services of DEF, F64 and FD1.</summary>
    private sealed class StoryWorld(Skirmish battle, SkirmishActor actor) : IBuildingScriptWorld
    {
        private SkirmishActor? _created; private uint _target;
        public bool Removed;
        private static T No<T>(string what) => throw new InvalidOperationException($"story object: {what} is not driven");
        public void Service(int slot, BuildingRegs g)
        {
            switch (slot)
            {
                case 0x1d: return;   // 81D9: the redraw
                case 0x8d: new ScriptWorld(battle, actor).Service(0x8d, g); return;   // CA49: the frame by the health
                case 0x15:   // 98CC: out of the planes and of the chain of the owner
                    battle.Occupancy.ClearReference(actor.Id); battle.DetachFromPool(actor); Removed = true; return;
                case 0x45:   // A758: AL the army, AH the owner, BL the template, BH the layer, ECX/EDX the point
                {
                    byte owner = (byte)(g.Eax >> 8);
                    _created = battle.CreateWarrior((byte)g.Eax, owner, (byte)g.Ebx, (byte)(g.Ebx >> 8), g.Ecx, g.Edx); g.Zf = _created != null; return;
                }
                case 0x147: g.Zf = !battle.HasItem((byte)g.Edx, (byte)g.Eax); return;   // 124D8: ZF = 0 when the participant DL holds the item AL
                case 0x187:   // 10AD2: a free place near the point for the template AL of the army AH
                {
                    var spot = battle.FreeSpotFor((byte)g.Eax, (byte)(g.Eax >> 8), (byte)g.Ebx, g.Ecx, g.Edx);
                    g.Zf = spot.Found; if (spot.Found) { g.Ecx = spot.X; g.Edx = spot.Y; } return;
                }
                case 0x19: battle.Fx.Create((byte)g.Eax, (byte)g.Ebx, (byte)(g.Ebx >> 8), g.Ecx, g.Edx, actor.Record, 0); return;   // 9727: the smoke 8Bh of 154E
                case 0x19b: return;   // 43E5: CreateWarrior has written the cells
                case 0x75:   // C439: the nearest object of the participant in +3 whose DAT[40] & EBX = EAX
                {
                    var record = _created?.Record ?? actor.Record;   // after E97 the step goes on with the new object
                    var found = battle.NearestOf(record, g.Ebx, g.Eax); _target = found?.Id ?? 0; g.Zf = found == null; return;
                }
                default: No<int>($"FS:{slot:X}"); return;
            }
        }
        public byte[] Created => _created!.Record; public uint CreatedRel => _created!.Id; public uint Edi75Rel => _target;
        public byte Tick => battle._globalTick; public byte ParticipantCount => battle._participantCount;
        public void Vitals() { } public void Actions() { }   // FS:DD and FS:E1 are UpdateUnit's
        /// <summary>FS:6D: the participant of the owner; 154E reads only the kinds of the messages (+34h, eight entries of 0Eh bytes).</summary>
        public (byte[] Participant, byte[] Template, uint Pointer) Participant6D()
        {
            byte owner = actor.Record[3]; var part = (byte[])battle._participants[owner].Clone();
            for (int i = 0; i < 8; i++) part[0x34 + 14 * i] = owner < battle.Diplomacy.Count ? battle.Diplomacy.Queue[owner, i].Type : (byte)0xff;
            return (part, actor.Parameters, 0x97a + 0xf5 * (uint)owner);
        }
        public byte[] DispatchTemplate() => No<byte[]>("dispatch template"); public uint TemplateFlags71() => No<uint>("FS:71");
        public (bool Zf, byte[] Object, uint Flags) Service79() => No<(bool, byte[], uint)>("FS:79"); public byte[] Service1B7(byte al) => No<byte[]>("FS:1B7");
        public byte Random() => No<byte>("FS:109"); public void Appearance(byte army) => No<int>("FS:4D"); public void Voice() => No<int>("FS:D1"); public void Service115() => No<int>("FS:115");
        public uint TemplateFlagsA1() => No<uint>("FS:A1"); public uint ParentAddress => No<uint>("parent"); public void ServiceC5(byte[] r) => No<int>("FS:C5"); public uint RecordAddress => No<uint>("record address");
        public void BeforeHandler(int state, uint ebx, uint handler, uint ecx) => No<int>("handler"); public bool AfterHandler(bool handlerZf) => No<bool>("handler");
    }

    private bool HasItem(byte participant, byte item) => Array.IndexOf(ItemWorld.Inventory(participant), item) >= 0;

    /// <summary>C439 (<see cref="OriginalUnitActions.FC439"/>) over the live objects of the participant in +3 of the record.</summary>
    private SkirmishActor? NearestOf(byte[] record, uint mask, uint value)
    {
        SkirmishActor? found = null; uint best = uint.MaxValue; uint x = BinaryPrimitives.ReadUInt32LittleEndian(record.AsSpan(4)), y = BinaryPrimitives.ReadUInt32LittleEndian(record.AsSpan(8));
        foreach (var o in Actors.Where(a => a.Alive && a.Record[3] == record[3] && !ReferenceEquals(a.Record, record)).OrderBy(PoolOrder))
        {
            if ((BinaryPrimitives.ReadUInt32LittleEndian(o.Parameters.AsSpan(0x40)) & mask) != value || (sbyte)o.Record[0x19] <= (sbyte)o.Parameters[0x46]) continue;
            uint d = (uint)Math.Max(Math.Abs((int)(BinaryPrimitives.ReadUInt32LittleEndian(o.Record.AsSpan(4)) - x)), Math.Abs((int)(BinaryPrimitives.ReadUInt32LittleEndian(o.Record.AsSpan(8)) - y)));
            if (d <= best) { best = d; found = o; }   // C4B4: of equal distances the later wins
        }
        return found;
    }

    /// <summary>A758 for the bewitched and the invincible warrior: the object at the point, then AH = 0 of DEF (+32 = 1, +0F = 7, +2E random) or of 154E (+0F = 7, +2E random).</summary>
    private SkirmishActor? CreateWarrior(byte army, byte owner, byte template, byte layer, uint x, uint y)
    {
        if (army >= _armyFiles.Count || x >= Map.Width * 32 || y >= Map.Height * 32) return null;
        var warrior = NewEconomyActor(template, new Vector2I((int)(x >> 5), (int)(y >> 5)), false, true, TeamOfSlot(owner), _armyFiles[army], owner);
        var r = warrior.Record; r[0x0d] = layer; r[0x14] = 0x80;
        BinaryPrimitives.WriteUInt32LittleEndian(r.AsSpan(4), x); BinaryPrimitives.WriteUInt32LittleEndian(r.AsSpan(8), y);
        warrior.Route.Attach(_routes, r); Actors.Add(warrior);
        Occupancy.WriteFootprint(warrior.Parameters[3], warrior.Parameters[4], layer, x, y, warrior.Id);
        return warrior;
    }

    /// <summary>10AD2 (<see cref="OriginalCreationPlacement.Search"/>): a free place near the point for the template AL of the army AH on the layer BL.</summary>
    private (bool Found, uint X, uint Y) FreeSpotFor(byte al, byte ah, byte bl, uint x, uint y)
    {
        var template = Convert.FromHexString(_templates.Armies[ArmyFileName(ah)].Templates[al].RawRecordHex);
        byte plane = (byte)Math.Min(bl & 3, 2);
        BuilderProbe Probe(uint px, uint py) => OriginalCreationPlacement.Probe((byte)Map.Width, (byte)Map.Height, Map.Cells, _properties,
            Occupancy.Cells, plane, template, px, py, reference => { var o = ResolveMovementObject(reference); return (o.Record, o.Template); }).Status;
        return OriginalCreationPlacement.Search(() => _terrainCatalog.NextRandomByte(), () => _terrainCatalog.NextSecondaryByte(), (uint)Map.Width * 32, (uint)Map.Height * 32, template, x, y, Probe);
    }
}
