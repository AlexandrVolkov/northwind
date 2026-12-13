using System;
using System.Buffers.Binary;
using System.Collections.Generic;
using System.Linq;
using Godot;
namespace Northwind;

/// <summary>The DOS services of the transfer between the maps over the real save file: the name <c>save\game_00 .sav</c> is the file of the port, any other name (the objects file of
/// the place, the file the size of which the send asks for) is a synthetic file of the adapter: the objects file has the name of the second file at the place the original looks for it,
/// that one is empty, so the room of the record of the participant is the whole segment. The scenario files (SCENA_NN.SCN) and the objects files named in them (MAP_n_NN.OBE) are the original ones (assets/imported/campaign); the synthetic file is only the fallback for a name that is not among them.</summary>
public sealed class CampaignDos(ISaveDos real) : ISaveDos
{
    private byte[]? _synthetic; private long _position; private bool _open;
    private const string Save = "save\\game_00 .sav";
    /// <summary>The scenario file of the place (SCENA_NN.SCN) or the objects file named in it (MAP_n_NN.OBE), the original bytes from assets/imported/campaign; null for any other name.</summary>
    private static byte[]? Original(string name)
    {
        string file = name.Replace('/', '\\'); file = file[(file.LastIndexOf('\\') + 1)..].ToUpperInvariant();
        string folder = file.StartsWith("SCENA_") && file.EndsWith(".SCN") ? "scena" : file.StartsWith("MAP_") && file.EndsWith(".OBE") ? "obe" : "";
        string path = $"res://assets/imported/campaign/{folder}/{file}";
        return folder != "" && Godot.FileAccess.FileExists(path) ? Godot.FileAccess.GetFileAsBytes(path) : null;
    }
    public void Int21(DosRegs r, byte[] ds)
    {
        byte ah = (byte)(r.Eax >> 8), al = (byte)r.Eax;
        if (ah == 0x3d)
        {
            int end = (int)r.Edx; while (ds[end] != 0) end++;
            if (System.Text.Encoding.ASCII.GetString(ds, (int)r.Edx, end - (int)r.Edx) != Save)
            {
                var real_file = Original(System.Text.Encoding.ASCII.GetString(ds, (int)r.Edx, end - (int)r.Edx));
                if (real_file != null) { _synthetic = real_file; _position = 0; _open = true; r.Cf = false; r.Eax = 6; return; }
                _synthetic = new byte[0x400]; "data\\empty.bin\0"u8.CopyTo(_synthetic.AsSpan(0x10 + 0x72 * 0 + 2)); _position = 0; _open = true; r.Cf = false; r.Eax = 6; return;
            }
            _open = false;
        }
        if (r.Ebx == 6 && ah is 0x3e or 0x3f or 0x42)
        {
            switch (ah)
            {
                case 0x3e: _open = false; r.Cf = false; return;
                case 0x3f: { int n = (int)Math.Max(0, Math.Min((long)r.Ecx, _synthetic!.Length - _position)); Array.Copy(_synthetic!, _position, ds, (int)r.Edx, n); _position += n; r.Cf = false; r.Eax = (uint)n; return; }
                default: { long offset = ((r.Ecx & 0xffff) << 16) | (r.Edx & 0xffff); long size = _synthetic!.Length; _position = al == 0 ? offset : al == 1 ? _position + offset : size + offset; uint pos = (uint)_position; r.Cf = false; r.Eax = (r.Eax & ~0xffffu) | (pos & 0xffff); r.Edx = (r.Edx & ~0xffffu) | (pos >> 16); return; }
            }
        }
        real.Int21(r, ds);
    }
}

public sealed partial class Skirmish
{
    private const uint CampaignPool = 0x400000, CampaignTemplates = 0x408000, CampaignBuffer = 0x430000, CampaignMemorySize = 0x450000;

    /// <summary>The data memory the transfer functions of the original (<see cref="OriginalCampaignTransfer"/>, <see cref="OriginalCampaignArrive"/>) work on, built from the port: the template
    /// table DS:6CA with the raw template records, the participants DS:97A, the sizes of the map and the places of the campaign (DS:1CC5 = the episode file GAME.EPI, the grid 4 by 3).</summary>
    private byte[] CampaignMemory()
    {
        var ds = new byte[CampaignMemorySize];
        void W32(uint at, uint v) => BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan((int)at), v);
        CampaignEpisode.Load().CopyTo(ds); ds[0x6c6] = _participantCount; ds[0x6c7] = (byte)_armyFiles.Count; ds[0x1972] = (byte)Rules.PlayerSlot;
        "save\\game_00 .sav\0"u8.CopyTo(ds.AsSpan(0x2b8));
        W32(0x696, CampaignBuffer); W32(0x6aa, CampaignPool); W32(0x18e6, (uint)Map.Width * 32); W32(0x18ea, (uint)Map.Height * 32);
        for (int army = 0; army < _armyFiles.Count; army++)
        {
            uint table = (uint)(0x6ca + army * 0x56); W32(table + 4, CampaignTemplates + (uint)army * 0x8000);
            var templates = _templates.Armies[_armyFiles[army]].Templates;
            for (int i = 0; i < templates.Length; i++) { var raw = Convert.FromHexString(templates[i].RawRecordHex); raw.AsSpan(0, Math.Min(raw.Length, 0xab)).CopyTo(ds.AsSpan((int)(CampaignTemplates + army * 0x8000 + i * 0xab))); }
        }
        for (int slot = 0; slot < _participants.Length; slot++) _participants[slot].CopyTo(ds, 0x97a + 0xf5 * slot);   // the 16 places of DS:97A..18CA (FADF copies F50h bytes)
        return ds;
    }
    private void CampaignPlayerToMemory(byte[] ds)
    {
        var quad = Resources; var at = 0x97a + 0xf5 * Rules.PlayerSlot;
        BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(at + 0x18), quad.First); BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(at + 0x1c), quad.Second); BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(at + 0x20), quad.Third);
    }

    /// <summary>The stores of the player from the record of his participant in the transfer memory (DS:97A + 0xF5 · slot, +0x18/+0x1C/+0x20: metal, wood, gold).</summary>
    private void TakePlayerStores(byte[] ds)
    {
        int at = 0x97a + 0xf5 * Rules.PlayerSlot; uint R(int o) => BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan(at + o));
        SetResources(Resources with { First = R(0x18), Second = R(0x1c), Third = R(0x20) });
    }

    /// <summary>The participants of the battle in the layout of the original (0xF5 bytes each, DS:97A), with the stores of the player.</summary>
    public byte[] CampaignParticipants() { var ds = CampaignMemory(); CampaignPlayerToMemory(ds); return ds.AsSpan(0x97a, 0xf5 * 8).ToArray(); }

    /// <summary>The states of the armies in the layout of the original (stride 1A35): the blocks of the ported AI (they carry +61/+62, the cell of the settlement, +19E9 the value, +19F1 the population, 1E53A);
    /// the armies without a block (the player, the animals) stay zero but for the army number.</summary>
    public byte[] CampaignArmyStates()
    {
        var states = new byte[8 * OriginalCampaignRegions.State];
        for (int slot = 0; slot < 8; slot++)
        {
            var block = _aiBlocks[slot]; if (block == null) continue;
            block.AsSpan(0, Math.Min(block.Length, OriginalCampaignRegions.State)).CopyTo(states.AsSpan(slot * OriginalCampaignRegions.State));
            states[slot * OriginalCampaignRegions.State] = (byte)slot;
        }
        return states;
    }

    private sealed class SendWorld : ITransferWorld { public bool Left; public void LeaveWorld(uint esi, uint eax) => Left = true; public void ClearOccupancy(uint esi, uint eax) { } }

    /// <summary>The object leaves for the place (x, y) of the campaign at the position (px, py) of that map: <see cref="OriginalCampaignTransfer.Send"/> writes it into the record (place, 0x22) of the save
    /// file; the record of the actor takes what the function does to it (it is dead on this map, 9A8E/43B0 are the adapter: the world loses the object by its condition byte).</summary>
    public bool SendToMap(SkirmishActor actor, byte placeX, byte placeY, uint px, uint py, ISaveDos dos)
    {
        var ds = CampaignMemory(); CampaignPlayerToMemory(ds);
        const uint Object = CampaignPool + 0x100;
        actor.Record.AsSpan(0, Math.Min(actor.Record.Length, 0x100)).CopyTo(ds.AsSpan((int)Object));
        var world = new SendWorld(); var send = new OriginalCampaignTransfer(ds, new CampaignDos(dos), world);
        send.Send(Object, placeX, placeY, px, py);
        if ((send.Eax & 0xff) != 0) return false;
        ds.AsSpan((int)Object, actor.Record.Length).CopyTo(actor.Record);
        for (int slot = 0; slot < _participants.Length; slot++) ds.AsSpan(0x97a + 0xf5 * slot, 0xf5).CopyTo(_participants[slot]);
        if (actor.Team == 0 && actor.Hero) TakePlayerStores(ds);   // the leader leaves with half of the stores (the record of the participant, 106F4..)
        return true;
    }

    private sealed class ArriveWorld(Skirmish battle, List<uint> created) : IArriveWorld
    {
        public bool Allocate(uint eax, uint ebx, out uint edi) { edi = CampaignPool + 0x1000u + 0x100u * (uint)created.Count; created.Add(edi); return true; }
        public bool Probe(uint eax, uint ebx, uint ecx, uint edx)
        {
            var file = battle._armyFiles[(byte)(eax >> 8)]; var template = Convert.FromHexString(battle._templates.Armies[file].Templates[(byte)eax].RawRecordHex);
            return OriginalCreationPlacement.Probe((byte)battle.Map.Width, (byte)battle.Map.Height, battle.Map.Cells, battle._properties, battle.Occupancy.Cells, Math.Min((byte)(ebx & 3), (byte)2), template, ecx, edx,
                reference => { var o = battle.ResolveMovementObject(reference); return (o.Record, o.Template); }).Status == BuilderProbe.Clear;
        }
        public void Occupy(uint eax, uint esi) { }
    }

    /// <summary>The arrival: <see cref="OriginalCampaignArrive.Arrive"/> reads the record (place, 0x22) of the save file for the place of this map and the objects it gives are put on the map (adapter: the new
    /// object is made from the record bytes the function copies, and its footprint is written to the occupancy here); returns the new actors.</summary>
    public List<SkirmishActor> ReceiveFromMap(byte placeX, byte placeY, ISaveDos dos)
    {
        var ds = CampaignMemory(); CampaignPlayerToMemory(ds); ds[0x1cc7] = placeX; ds[0x1cc8] = placeY;
        var created = new List<uint>(); var arrive = new OriginalCampaignArrive(ds, new CampaignDos(dos), new ArriveWorld(this, created));
        arrive.Arrive();
        var result = new List<SkirmishActor>();
        foreach (uint at in created)
        {
            byte army = ds[at], index = ds[at + 0xe], owner = ds[at + 3];
            if (army >= _armyFiles.Count) continue;
            var file = _armyFiles[army]; var template = _templates.Armies[file].Templates[index]; int size = Math.Max(template.RuntimeRecordBytes, 0x30);
            var raw = new byte[size]; ds.AsSpan((int)at, Math.Min(size, 0x100)).CopyTo(raw);
            var parameters = Convert.FromHexString(template.RawRecordHex);
            var actor = new SkirmishActor { Source = new ObjectRecord { RuntimeReference = _nextEconomyId++, TemplateName = template.Name, TemplateFile = file, TemplateIndex = index, RecordBytes = size,
                    RawX = BinaryPrimitives.ReadUInt32LittleEndian(raw.AsSpan(4)), RawY = BinaryPrimitives.ReadUInt32LittleEndian(raw.AsSpan(8)), RawLayer = raw[0x0d] },
                Template = template, Parameters = parameters, Record = raw, Rules = SpecOf(file, template, parameters), Team = owner == Rules.PlayerSlot ? 0 : 1 };
            if (!actor.Structure) actor.Route.Attach(_routes, actor.Record);
            Actors.Add(actor);
            Occupancy.WriteFootprint(parameters[3], parameters[4], raw[0x0d], BinaryPrimitives.ReadUInt32LittleEndian(raw.AsSpan(4)), BinaryPrimitives.ReadUInt32LittleEndian(raw.AsSpan(8)), actor.Id);
            result.Add(actor);
        }
        TakePlayerStores(ds);   // the stores of the record of the transfer are added to those of the player (10852..)
        return result;
    }
}
