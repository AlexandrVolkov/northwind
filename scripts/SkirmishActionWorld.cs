using System.Reflection;
namespace Northwind;

/// <summary>Thrown by <see cref="SkirmishActionWorld"/> when the ported unit step needs a service or a piece of memory that the skirmish does not give yet (the name of it).</summary>
public sealed class ActionNotDriven(string what) : Exception(what);

/// <summary>The world of the ported unit step 8227 (FS:E1) over a unit of the skirmish: calls go to the ported functions of <see cref="OriginalUnitActions"/> by their address (the method F&lt;ADDRESS&gt;); what is not ported or not
/// given by the skirmish throws <see cref="ActionNotDriven"/> with its name, so a run lists exactly what is missing for driving the original brain of the units (tests: mode action-inventory).</summary>
public sealed partial class Skirmish
{
    private static readonly Dictionary<uint, MethodInfo> ActionFunctions = typeof(OriginalUnitActions).GetMethods(BindingFlags.Public | BindingFlags.Static)
        .Where(m => m.Name.Length > 1 && m.Name[0] == 'F' && uint.TryParse(m.Name.AsSpan(1), System.Globalization.NumberStyles.HexNumber, null, out _))
        .GroupBy(m => uint.Parse(m.Name.AsSpan(1), System.Globalization.NumberStyles.HexNumber)).ToDictionary(g => g.Key, g => g.First());

    /// <summary>The handlers of the table of the standard unit script (ARMY__01/02.WRK offset 4Ch): by +14 and 7 the idle action 82C3, the walk 8273, 839F, 843E and the empty handler (xor al, al; ret).</summary>
    public static readonly uint[] StandardUnitHandlers = [0x82c3, 0x8273, 0x839f, 0x843e, 0xffff0000, 0xffff0000, 0xffff0000, 0xffff0000];

    /// <summary>Runs the unit step 8227 for the actor on a copy of its record; returns what was missing (null = the step ran through).</summary>
    public string? TryUnitStep(SkirmishActor actor, out byte[] record)
    {
        record = (byte[])actor.Record.Clone(); var world = new SkirmishActionWorld(this, actor, record);
        try { OriginalUnitActions.F8227(world, new ActionRegs(), record, 0x6007e8, StandardUnitHandlers); return null; }
        catch (ActionNotDriven e) { return e.Message; }
    }

    private sealed class SkirmishActionWorld(Skirmish battle, SkirmishActor actor, byte[] record) : IUnitActionWorld
    {
        private static T No<T>(string what) => throw new ActionNotDriven(what);
        public void Call(uint address, ActionRegs g)
        {
            if (address == 0xffff0000) { g.Al = 0; g.Zf = true; return; }
            if (OrderCall(address, g)) return;
            if (!ActionFunctions.TryGetValue(address, out var method)) throw new ActionNotDriven($"call {address:X} (not ported or not mapped)");
            var parameters = method.GetParameters();
            try { method.Invoke(null, parameters.Length == 3 ? [this, g, record] : [this, g]); }
            catch (TargetInvocationException e) when (e.InnerException is ActionNotDriven inner) { throw new ActionNotDriven($"{inner.Message} (in {address:X})"); }
        }
        private readonly OriginalUnitOrders.Globals _orderGlobals = new();
        /// <summary>The order helpers 8CA1..8D89 of <see cref="OriginalUnitOrders"/> (their own register and world types): the registers go over, the globals G512..G522 of this world are kept in sync.</summary>
        private bool OrderCall(uint address, ActionRegs g)
        {
            if (address is not (0x8ca1 or 0x8cbb or 0x8d0b or 0x8d1a or 0x8d3e or 0x8d89)) return false;
            var o = new OrderRegs { Eax = g.Eax, Ebx = g.Ebx, Ecx = g.Ecx, Edx = g.Edx, Edi = g.Edi, Zf = g.Zf };
            _orderGlobals.G512 = _g512; _orderGlobals.G516 = _g516; _orderGlobals.G51A = _g51a; _orderGlobals.G51E = _g51e; _orderGlobals.G522 = _g522;
            var world = new OrderWorld(battle, actor);
            switch (address)
            {
                case 0x8ca1: OriginalUnitOrders.Move(record, o, world); break;
                case 0x8cbb: OriginalUnitOrders.Follow(record, o, world); break;
                case 0x8d0b: OriginalUnitOrders.RequestRange(record, o); break;
                case 0x8d1a: OriginalUnitOrders.Scan(record, o, _orderGlobals, world); break;
                case 0x8d3e: OriginalUnitOrders.Scan2(record, o, _orderGlobals, world); break;
                default: OriginalUnitOrders.Decode(record, o, _orderGlobals); break;
            }
            g.Eax = o.Eax; g.Ebx = o.Ebx; g.Ecx = o.Ecx; g.Edx = o.Edx; g.Edi = o.Edi; g.Zf = o.Zf;
            _g512 = _orderGlobals.G512; _g516 = _orderGlobals.G516; _g51a = _orderGlobals.G51A; _g51e = _orderGlobals.G51E; _g522 = _orderGlobals.G522;
            return true;
        }
        private uint _g512, _g516, _g51a, _g51e; private byte _g522;
        private sealed class OrderWorld(Skirmish battle, SkirmishActor actor) : IOrderWorld
        {
            public void ReleaseRoute() => actor.Route.Clear();
            public (bool Found, uint Eax, uint Ebx, uint Edi) SearchEnemy(byte mode) => throw new ActionNotDriven("D895 (search for an enemy)");
            public uint Nearest(byte owner, uint x, uint y) => throw new ActionNotDriven("DA7F (nearest object)");
            public byte[]? Resolve(uint reference) => battle.ResolveMovementRecord(reference);
        }
        public void Out(ushort port, byte value) => No<int>("out");
        public byte[] ObjectAt(uint pointer) => pointer == 0 ? No<byte[]>("object at 0") : battle.ResolveMovementRecord(pointer);
        public byte[] Template => actor.Parameters;
        public byte[] Stats => No<byte[]>("Stats");
        public uint PoolBase => 0;
        public uint G512 { get => _g512; set => _g512 = value; }
        public uint G51A => _g51a; public uint G51E => _g51e;
        public byte G1C9F { get; set; } public byte G522 => _g522;
        public uint G50E { get; set; }
        public byte[] PartOf(byte owner) => No<byte[]>("PartOf");
        public byte[] Ds { get; } = new byte[0x10000];
        public uint PlanePointer(uint k) => No<uint>("PlanePointer"); public uint PlaneRead(uint address) => No<uint>("PlaneRead"); public void PlaneWrite(uint address, uint value) => No<int>("PlaneWrite");
        public uint ArmyTable(byte army) => No<uint>("ArmyTable"); public byte TableByte(uint address) => No<byte>("TableByte");
        public byte Fs13D { get; set; } public byte Fs10 { get; set; } public uint Fs17F { get; set; }
        public byte G525 => No<byte>("G525"); public byte G526 => No<byte>("G526");
        public byte G1C61 { get; set; } public uint G2730 => No<uint>("G2730");
        public byte[] Route => No<byte[]>("Route");
        public uint TileDescriptor(uint tile) => No<uint>("TileDescriptor"); public uint TileProperty(uint cell, int offset) => No<uint>("TileProperty");
        public byte[] L3 => No<byte[]>("L3");
        public void CallHandler(uint mode, ActionRegs g) => No<int>("CallHandler");
        public byte Peek(uint address) => No<byte>("Peek"); public void Poke(uint address, byte value) => No<int>("Poke");
        public void SetG1CCB(int index, byte value) => No<int>("SetG1CCB");
    }
}
