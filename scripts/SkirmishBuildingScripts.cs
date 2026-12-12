using System;
using System.Buffers.Binary;
namespace Northwind;

/// <summary>The start of a castle of the scenario (its record holds 81h at +14 and 0 at +0F): the ported WRK script of the castle (ARMY__02.WRK 0FE = kind 9 of the port; ARMY__01.WRK 0FE is kind 0 and differs: the step calls FS:19F too, <see cref="OriginalBuildingScripts.Run"/> with AH = 1)
/// is stepped every update until it leaves the state 1: it clears the new-object bit, then the state 1 handler runs the maintenance kernel C80D (FS:3D, <see cref="OriginalBuildingRules.StepMaintenance"/>)
/// and, when that finishes, sets WorkFlags 24h (the idle castle shows «Выбор» and «Разрушить»). The visual and sound services (FS:1D, 85, 19F, 121, 19, 197) are not ported and do nothing here (adapter).</summary>
public sealed partial class Skirmish
{
    /// <summary>The start of the game gives the scripts of the castles the updates they need before the first order (adapter: the original runs them while the level loads; at most 255 updates, the interval of the maintenance kernel).</summary>
    private void StartBuildingScripts() { for (int i = 0; i < 255 && TickBuildingScripts(); i++) { } }

    private bool TickBuildingScripts()
    {
        bool ran = false;
        foreach (var building in Actors)
        {
            if (!building.Alive || !building.Structure || building.ConstructionRemaining > 0 || building.Source.TemplateName != "Замок" || building.Record.Length < 0x28 || building.Parameters.Length < 0x58) continue;
            byte state = building.Record[0x14];
            // Every finished castle steps its script every update (AH = 1: the dispatcher 41 by the state +14 & 7, FS:121 = CC7B takes the cargo of the worker in the entry); only the start states 1 and 80h count for the start loop.
            ran |= (state & 0x80) != 0 || (state & 7) == 1;
            OriginalBuildingScripts.Run(new CastleScriptWorld(this, building), building.Record, 1, 0, 9, null, out _);
        }
        return ran;
    }

    /// <summary>How often the castle scripts called each service that the skirmish does not drive (test evidence: which services the start of a castle needs).</summary>
    internal static readonly System.Collections.Generic.Dictionary<int, int> ServiceCalls = [];

    private sealed class CastleScriptWorld(Skirmish battle, SkirmishActor building) : IBuildingScriptWorld
    {
        private static System.Collections.Generic.Dictionary<int, int> ServiceCalls => Skirmish.ServiceCalls;
        private static T No<T>(string what) => throw new InvalidOperationException($"castle script: {what}");
        public void Service(int slot, BuildingRegs g)
        {
            switch (slot)
            {
                case 0x3d: Maintenance(g); return;
                // The services of the castle script are ported pieces of NORWIND.EXE that the skirmish does not drive from here yet (adapters elsewhere): 1D = 81D9 fog and occupancy, 85 = D0D5 stamp of the tile class 6 under the building,
                // 19F = B319 hand-over of distant objects to another owner, 121 = CC7B the castle takes cargo from the worker in its entry (driven below: CastleReceive), 19 = 9727 effects, 197 = 12588 drop of items.
                case 0x85: StampGround(); ServiceCalls[slot] = ServiceCalls.GetValueOrDefault(slot) + 1; return;   // D0D5
                case 0x121: battle.CastleReceive(building); ServiceCalls[slot] = ServiceCalls.GetValueOrDefault(slot) + 1; return;   // CC7B
                case 0x49 or 0x51 or 0x12d: ServiceCalls[slot] = ServiceCalls.GetValueOrDefault(slot) + 1; return;   // the states 3, 4 and 5 of the idle castle: effects and sound (FS:51, FS:49, the tail FS:12D), not ported (adapter)
                case 0x1d or 0x19f or 0x19 or 0x197: ServiceCalls[slot] = ServiceCalls.GetValueOrDefault(slot) + 1; return;
                default: No<int>($"FS:{slot:X}"); return;
            }
        }
        /// <summary>FS:85 = D0D5: the tile class 6 under the building (the rectangle of the template's size round its cell, corner at half the size back, byte arithmetic) through CF77. No tile of the
        /// ten campaign maps has class 6 with byte 1 = 0 and the equal bytes 2 and 3 (tools: the catalogs of the maps 1..10), so the original stamps nothing there.</summary>
        private void StampGround()
        {
            var r = building.Record; var t = building.Parameters; byte w = t[3], h = t[4];
            byte x0 = (byte)((BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(4)) >> 5) - (uint)(w >> 1)), y0 = (byte)((BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(8)) >> 5) - (uint)(h >> 1));
            if (battle._terrainCatalog.StampClass(battle.Map.Cells, (byte)battle.Map.Width, (byte)battle.Map.Height, 6, 0, x0, y0, w, h) > 0) battle.TerrainRevision++;
        }
        private void Maintenance(BuildingRegs g)
        {
            var r = building.Record;
            var result = OriginalBuildingRules.StepMaintenance(new(r[0x19], r[0x16], r[0x0f], BinaryPrimitives.ReadUInt16LittleEndian(r.AsSpan(0x17))),
                new(building.Template.InitialCondition, building.Parameters[0x57], default), default, (g.Ebx & 0x40) != 0);
            r[0x19] = result.State.Condition; r[0x16] = result.State.Counter; r[0x0f] = result.State.WorkFlags;
            BinaryPrimitives.WriteUInt16LittleEndian(r.AsSpan(0x17), result.State.ObjectFlags);
            g.Zf = !result.ContinueAction;
            if (g.Zf) g.Ebx = (g.Ebx & 0xffffff00) | result.Signal;
        }
        public (byte[] Participant, byte[] Template, uint Pointer) Participant6D() => No<(byte[], byte[], uint)>("FS:6D");
        public byte[] DispatchTemplate() => building.Parameters;
        public uint TemplateFlags71() => No<uint>("FS:71");
        public (bool Zf, byte[] Object, uint Flags) Service79() => No<(bool, byte[], uint)>("FS:79");
        public byte[] Service1B7(byte al) => No<byte[]>("FS:1B7");
        public byte Random() => No<byte>("FS:109");
        public void Appearance(byte army) => No<int>("FS:4D");
        public void Voice() => No<int>("FS:D1"); public void Vitals() => No<int>("FS:DD"); public void Service115() => No<int>("FS:115");
        public uint TemplateFlagsA1() => No<uint>("FS:A1");
        public byte[] Created => No<byte[]>("created"); public uint CreatedRel => No<uint>("created"); public uint Edi75Rel => No<uint>("FS:75");
        public byte Tick => No<byte>("tick"); public byte ParticipantCount => No<byte>("participants"); public uint ParentAddress => No<uint>("parent");
        public void ServiceC5(byte[] r) => No<int>("FS:C5"); public void Actions() => No<int>("FS:E1");
        public uint RecordAddress => No<uint>("record address");
        public void BeforeHandler(int state, uint ebx, uint handler, uint ecx) { }
        /// <summary>C8C9..C8DF: a handler that returned ZF = 1 completes the action (<see cref="OriginalBuildingLifecycle.CompleteCurrentAction"/>).</summary>
        public bool AfterHandler(bool handlerZf)
        {
            if (!handlerZf) return false;
            var r = building.Record;
            var done = OriginalBuildingLifecycle.CompleteCurrentAction(new(r[0x14], r[0x15], r[0x0f]));
            r[0x14] = done.EncodedState; r[0x15] = done.Auxiliary; r[0x0f] = done.WorkFlags;
            return true;
        }
    }
}
