using System;
using System.Buffers.Binary;
using System.Collections.Generic;
using System.Linq;
using Godot;
namespace Northwind;

/// <summary>The DOS services of the transfer between the maps over the real save file: the name <c>save\game_00 .sav</c> is the file of the port; the scenario file of the place (SCENA_NN.SCN, 10527) and the
/// objects file named in it (MAP_n_NN.OBE, 36F0) are the original ones (assets/imported/campaign). Any other name is a file that is not there: the open returns CF = 1 and AX = 2 as DOS does, and the
/// send ends with AL = FFh (1052E, 10795).</summary>
public sealed class CampaignDos(ISaveDos real) : ISaveDos
{
    private byte[]? _data; private long _position; private bool _open;
    private const string Save = "save\\game_00 .sav";
    /// <summary>Every file of the game the transfer has asked for (tests).</summary>
    public static event Action<string>? Opened;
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
                string name = System.Text.Encoding.ASCII.GetString(ds, (int)r.Edx, end - (int)r.Edx); var file = Original(name); Opened?.Invoke(name);
                if (file == null) { _open = false; r.Cf = true; r.Eax = r.Eax & 0xffff0000 | 2; GD.PushWarning($"DOS: the file «{name}» is not there"); return; }   // 1052E, 10795: the send fails (AL = FFh)
                _data = file; _position = 0; _open = true; r.Cf = false; r.Eax = 6; return;
            }
            _open = false;
        }
        if (r.Ebx == 6 && ah is 0x3e or 0x3f or 0x42)
        {
            switch (ah)
            {
                case 0x3e: _open = false; r.Cf = false; return;
                case 0x3f: { int n = (int)Math.Max(0, Math.Min((long)r.Ecx, _data!.Length - _position)); Array.Copy(_data!, _position, ds, (int)r.Edx, n); _position += n; r.Cf = false; r.Eax = (uint)n; return; }
                default: { long offset = ((r.Ecx & 0xffff) << 16) | (r.Edx & 0xffff); long size = _data!.Length; _position = al == 0 ? offset : al == 1 ? _position + offset : size + offset; uint pos = (uint)_position; r.Cf = false; r.Eax = (r.Eax & ~0xffffu) | (pos & 0xffff); r.Edx = (r.Edx & ~0xffffu) | (pos >> 16); return; }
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
        "save\\game_00 .sav\0"u8.CopyTo(ds.AsSpan(0x2b8)); "scena_01.scn\0"u8.CopyTo(ds.AsSpan(0x190));   // the names of LE:2; 10523 writes the number of the map into the second one
        W32(0x696, CampaignBuffer); W32(0x6aa, CampaignPool); W32(0x18e6, (uint)Map.Width * 32); W32(0x18ea, (uint)Map.Height * 32);
        for (int army = 0; army < _armyFiles.Count; army++)
        {
            uint table = (uint)(0x6ca + army * 0x56); W32(table + 4, CampaignTemplates + (uint)army * 0x8000);
            var templates = _templates.Armies[_armyFiles[army]].Templates;
            for (int i = 0; i < templates.Length; i++) { var raw = Convert.FromHexString(templates[i].RawRecordHex); raw.AsSpan(0, Math.Min(raw.Length, 0xab)).CopyTo(ds.AsSpan((int)(CampaignTemplates + army * 0x8000 + i * 0xab))); }
        }
        for (int slot = 0; slot < _participants.Length; slot++) _participants[slot].CopyTo(ds, 0x97a + 0xf5 * slot);   // the 16 places of DS:97A..18CA (FADF copies F50h bytes)
        if (CampaignPlace is { } place) { ds[0x1cc7] = place.X; ds[0x1cc8] = place.Y; }   // [1CC7]/[1CC8]: the place of the running mission (103EC keeps it in the record 0x22 as the place left)
        return ds;
    }
    private void CampaignPlayerToMemory(byte[] ds)
    {
        var quad = Resources; var at = 0x97a + 0xf5 * Rules.PlayerSlot;
        BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(at + 0x18), quad.First); BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(at + 0x1c), quad.Second); BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(at + 0x20), quad.Third); BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(at + 0x24), quad.Fourth);
        Inventory.CopyTo(ds, at + 0xcd);   // the 20 slots go with the record of the participant (106A1..), 103EC clears them here and 10802 merges them there
    }

    /// <summary>The item table LE:3 4191h as the leader carries it: the uses +0E, the curse timers and the marks of the stones +15..+18 (the flag +17 of the staff of Kochet and of the blue stone). The table of
    /// the original is one for the whole process: no map loads it anew (only 123AE, 12458, 12529, 1254F and 12643 refer to it), so the next map goes on with it. Written into the journal, which carries it into a save.</summary>
    public byte[] ItemState() => ItemRules.Entries.SelectMany(e => new[] { e[0x0e], e[0x15], e[0x16], e[0x17], e[0x18] }).ToArray();
    public void TakeItemState(byte[] state)
    {
        LogOrder("Items", null, state.Select(b => (int)b).ToArray());
        for (int i = 0; i < OriginalItemRules.TableEntries && 5 * i + 5 <= state.Length; i++)
        {
            var e = ItemRules.Entries[i]; e[0x0e] = state[5 * i]; state.AsSpan(5 * i + 1, 4).CopyTo(e.AsSpan(0x15));
        }
    }
    /// <summary>The stores of the player from the record of his participant in the transfer memory (DS:97A + 0xF5 · slot, +0x18/+0x1C/+0x20: metal, wood, gold) and his items (+0xCD, 20 slots).</summary>
    private void TakePlayerStores(byte[] ds)
    {
        int at = 0x97a + 0xf5 * Rules.PlayerSlot; uint R(int o) => BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan(at + o));
        SetResources(Resources with { First = R(0x18), Second = R(0x1c), Third = R(0x20) });
        ds.AsSpan(at + 0xcd, InventorySlots).CopyTo(Inventory);
    }

    /// <summary>The participants of the battle in the layout of the original (0xF5 bytes each, DS:97A), with the stores of the player.</summary>
    public byte[] CampaignParticipants() { var ds = CampaignMemory(); CampaignPlayerToMemory(ds); return ds.AsSpan(0x97a, 0xf5 * _participantCount).ToArray(); }

    /// <summary>The states of the armies in the layout of the original (stride 1A35): the blocks of the ported AI (they carry +61/+62, the cell of the settlement, 1E53A, and +19E9, +19F1, +5C
    /// of the census 1E87A, which runs for every participant).</summary>
    public byte[] CampaignArmyStates()
    {
        var states = new byte[_participantCount * OriginalCampaignRegions.State];
        for (int slot = 0; slot < _participantCount; slot++)
        {
            var block = _aiBlocks[slot]; if (block == null) continue;
            block.AsSpan(0, Math.Min(block.Length, OriginalCampaignRegions.State)).CopyTo(states.AsSpan(slot * OriginalCampaignRegions.State));
            states[slot * OriginalCampaignRegions.State] = (byte)slot;
            if (slot != Rules.PlayerSlot) continue;   // the gold and the metal the player has mined are counted outside his block (AddStatistics)
            BinaryPrimitives.WriteUInt32LittleEndian(states.AsSpan(slot * OriginalCampaignRegions.State + 0x1a08), ProducedGold); BinaryPrimitives.WriteUInt32LittleEndian(states.AsSpan(slot * OriginalCampaignRegions.State + 0x1a0c), ProducedMetal);
        }
        return states;
    }

    /// <summary>1ECA0 for the snapshot 10CA0: the first living object of the army with the class of a leader.</summary>
    public ICampaignRegionWorld CampaignObjects => new RegionObjects(this);
    private sealed class RegionObjects(Skirmish battle) : ICampaignRegionWorld
    {
        public (uint X, uint Y)? FindObject(byte army, uint mask, uint value) => OriginalAiResearch.FirstObject(battle.AiChain(army), mask, value) is { } r
            ? (BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(4)), BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(8))) : null;
    }

    /// <summary>The end of 103EC on the map left. 9A8E ends the walk step of an object in the state 2; at the border 92E8 has already put the unit at rest, so it returns at once, and the step cell the port holds goes with
    /// <see cref="LeaveWorld"/>. 43B0 with EAX = 0 frees the cells. The objects without an actor (the switches, the camps) have the flag 40000h and do not come here.</summary>
    private sealed class SendWorld(Skirmish battle, SkirmishActor? actor) : ITransferWorld
    {
        public void LeaveWorld(uint esi, uint eax) { }
        public void ClearOccupancy(uint esi, uint eax) { if (actor != null) battle.Occupancy.ClearReference(actor.Id); }
    }

    /// <summary>The object leaves for the place (x, y) of the campaign at the position (px, py) of that map: <see cref="OriginalCampaignTransfer.Send"/> writes it into the record (place, 0x22) of the save
    /// file; the record of the actor takes what the function does to it (it is dead on this map: <see cref="LeaveWorld"/>).</summary>
    public bool SendToMap(SkirmishActor actor, byte placeX, byte placeY, uint px, uint py, ISaveDos dos)
    {
        var ds = SendRecord(actor.Record, placeX, placeY, px, py, dos, actor); if (ds == null) return false;
        if (actor.Team == 0 && actor.Hero) TakePlayerStores(ds);   // the leader leaves with half of the stores (the record of the participant, 106F4..)
        return true;
    }
    /// <summary>103EC over a record: the record and the participants take what the function does to them; null when the send fails (AL = FFh).</summary>
    private byte[]? SendRecord(byte[] record, byte placeX, byte placeY, uint px, uint py, ISaveDos dos, SkirmishActor? actor = null)
    {
        var ds = CampaignMemory(); CampaignPlayerToMemory(ds);
        const uint Object = CampaignPool + 0x100;
        record.AsSpan(0, Math.Min(record.Length, 0x100)).CopyTo(ds.AsSpan((int)Object));
        var world = new SendWorld(this, actor); var send = new OriginalCampaignTransfer(ds, new CampaignDos(dos), world);
        send.Send(Object, placeX, placeY, px, py);
        if ((send.Eax & 0xff) != 0) return null;
        ds.AsSpan((int)Object, Math.Min(record.Length, 0x100)).CopyTo(record);
        for (int slot = 0; slot < _participants.Length; slot++) ds.AsSpan(0x97a + 0xf5 * slot, 0xf5).CopyTo(_participants[slot]);
        return ds;
    }

    /// <summary>The file of the campaign that FS:18F (103EC) of the object scripts writes the sent objects into (<see cref="SkirmishMain.CampaignSavePath"/>); null outside the game: the send is
    /// not made (as AL = FFh of a failed send).</summary>
    public string? CampaignFile { get; set; }
    /// <summary>The place of this map in the campaign ([1CC7]/[1CC8]); null outside the campaign.</summary>
    public (byte X, byte Y)? CampaignPlace { get; set; }

    /// <summary>FS:18F = 103EC of a script: the object of the pool (<see cref="PlaceLoose"/>) leaves for the place (CL, CH) of the campaign at (EAX, EBX) through the record (place, 0x22) of the
    /// file of the campaign. The hermits send their switch (ARMY__00 №1) so: it opens the traps of their army on that map when the map is entered.</summary>
    internal bool SendLoose(byte[] record, byte placeX, byte placeY, uint px, uint py)
    {
        if (CampaignFile == null) return false;
        var dos = new FileSaveDos(CampaignFile);
        try { return SendRecord(record, placeX, placeY, px, py, dos) != null; } finally { dos.Close(); }
    }

    /// <summary>The objects of the pool that have no actor in the skirmish (the switches of ARMY__00, template 1): the record and its offset in the pool.</summary>
    private readonly Dictionary<byte[], int> _loose = new(ReferenceEqualityComparer.Instance);
    /// <summary>The switches that arrived with the record of the transfer, waiting for their update (AH = 1 of ARMY__00.WRK 52).</summary>
    private readonly List<byte[]> _arrivedSwitches = [];
    /// <summary>The script of the switch of ARMY__00 (DAT+3B of template 1).</summary>
    private const uint SwitchScript = 0x52;
    /// <summary>The script of the second switch (template 23, WRK 371, <see cref="OriginalObjectScripts.Switch2"/>): sent to the map 3 by the staff of Kochet, it stays there and every 32 updates takes +31 from Farikh and Zakir.</summary>
    private const uint StandingSwitchScript = 0x371;
    private readonly List<byte[]> _standingSwitches = [];
    public IReadOnlyList<byte[]> StandingSwitches => _standingSwitches;
    /// <summary>The script of the camp of ARMY__00 (DAT+3B of template 0: WRK 0, AH = 1 jumps to FS:131 = 11943).</summary>
    private const uint CampScript = 0;

    /// <summary>FS:45 = A758 for an object the skirmish has no actor for (the switch of ARMY__00): the first-fit block of the chain of the owner (<see cref="SkirmishObjectPool.Place"/>); AH = 0 of
    /// the script of the switch returns at once (WRK 52). Null when the chain of the owner is full (AL = FFh).</summary>
    internal byte[]? PlaceLoose(byte owner, byte army, byte template, byte layer, uint x, uint y)
    {
        if (owner >= SkirmishObjectPool.Owners || army >= _armyFiles.Count) return null;
        var row = ObjectPool.TemplateRow(army, template);
        int at = ObjectPool.Place(owner, army, template, x, y, layer, row.Health, row.Frame);
        if (at < 0) return null;
        var record = ObjectPool.Record(at, row.Size).ToArray(); _loose[record] = at; return record;
    }
    /// <summary>FS:15 = 98CC of an object without an actor: it leaves the chain of its owner.</summary>
    internal bool RemoveLoose(byte[] record)
    {
        EndScript(record);
        if (!_loose.Remove(record, out int at)) return false;
        DetachPoolRecord(record[3], at, ArmyTemplate(record[0], record[0xe])); return true;
    }

    /// <summary>FS:14F = 11BE0 (the ported <see cref="OriginalUnitActions.F11BE0"/>) over the pool: the (skip + 1)-th object of the chain of the owner, from its hint (+0Eh of the participant) to
    /// its end (+09), with the army +0 and the template +0E. The records are those of the actors (after <see cref="SyncObjectPool"/>) or of the objects without an actor.</summary>
    internal byte[]? FindChainObject(byte owner, byte army, byte template, byte skip)
    {
        if (owner >= SkirmishObjectPool.Owners) return null;
        SyncObjectPool();
        var g = new ActionRegs { Eax = (uint)(army << 8 | template), Ebx = (uint)(skip << 8 | owner) };
        OriginalUnitActions.F11BE0(new ChainWorld(ObjectPool), g);
        if (g.Zf) return null;   // the end of the chain
        return RecordAt((int)g.Edi);
    }
    /// <summary>The record of the skirmish that stands at the offset of the pool: an actor's, an object without an actor (<see cref="PlaceLoose"/>), a trap or a camp; null for a record of the chain
    /// the skirmish keeps nothing for (a dead one the port keeps buried).</summary>
    private byte[]? RecordAt(int at)
    {
        foreach (var actor in Actors) if (actor.PoolRecord == at) return actor.Record;
        foreach (var (record, offset) in _loose) if (offset == at) return record;
        if (_pitRecords.TryGetValue(at, out var pit)) return pit;   // the traps are records of the skirmish without an actor
        if (_campRecords.TryGetValue(at, out var camp)) return camp;   // so are the camps of the horde
        return null;
    }
    /// <summary>The records of the chain of the owner from its hint (+0Eh of the participant) to its end (+09), in the order of the chain (the walk of 11B03 and 11BE0).</summary>
    internal IEnumerable<byte[]> ChainRecords(byte owner)
    {
        if (owner >= SkirmishObjectPool.Owners) yield break;
        SyncObjectPool();
        int at = (int)ObjectPool.Hint(owner), end = owner * SkirmishObjectPool.Span + (int)ObjectPool.Length(owner);
        while (at != end)
        {
            if (RecordAt(at) is { } record) yield return record;
            int step = (int)BinaryPrimitives.ReadUInt32LittleEndian(ObjectPool.Record(at, 0x14)[0x10..]);
            if (step <= 0) yield break;
            at += step;
        }
    }
    private sealed class ChainWorld(SkirmishObjectPool pool) : StubActionWorld("11BE0")
    {
        public override uint PoolBase => 0;
        public override byte[] PartOf(byte owner)
        {
            var part = new byte[0x20];
            BinaryPrimitives.WriteUInt32LittleEndian(part.AsSpan(9), (uint)(owner * SkirmishObjectPool.Span) + pool.Length(owner));
            BinaryPrimitives.WriteUInt32LittleEndian(part.AsSpan(0xe), pool.Hint(owner));
            return part;
        }
        public override byte[] ObjectAt(uint pointer) => pool.Record((int)pointer, 0x14).ToArray();
    }

    /// <summary>AH = 1 of a switch that came with the transfer: ARMY__00.WRK 371 (<see cref="OriginalObjectScripts.Switch2"/>), or 52 (<see cref="OriginalObjectScripts.RunSwitch"/>: FS:14F finds the objects,
    /// their mask +22 loses the bit of the participant) and FS:15.</summary>
    private void StepStandingSwitch(byte[] record) => OriginalObjectScripts.Switch2(new RockfallWorld(this, record), record, 1);
    private void StepArrivedSwitch(byte[] record) { OriginalObjectScripts.RunSwitch(FindChainObject, record); RemoveLoose(record); _arrivedSwitches.Remove(record); }

    /// <summary>The arrived objects whose script AH = 0 the port does not know (A758 runs it; the copy of the record overwrites what it writes, but not the random bytes it spends).</summary>
    public int ArrivalsWithoutInit { get; private set; }
    /// <summary>The index of the random stream 9E41 ([19EB]), for the checks.</summary>
    internal byte RandomIndex => _terrainCatalog.RandomIndex;
    internal byte SecondaryIndex => _terrainCatalog.SecondaryIndex;
    /// <summary>AH = 0 of the script of an arriving object, as A758 runs it in the arrival (10802..): what it writes into the record is overwritten by the copy that follows, so only what it spends
    /// elsewhere stays — the bytes of 9E41. The camp (ARMY__00.WRK 0, <see cref="OriginalObjectScripts.CampInit"/>) runs its own AH = 0; the other scripts spend the bytes of
    /// data/original_wrk_init.json (tools/wrk_init_random.py: an AH = 0 branch with only FS:4D = AE3A, which writes the record, and FS:109 — the units, the leader, the mages, the beasts: one byte;
    /// the buildings, the items and the switch: none). The fences and bridges (FS:1D, FS:55) and scripts outside the table are counted in <see cref="ArrivalsWithoutInit"/> (debt).</summary>
    private void ArrivalInit(byte army, byte template)
    {
        var dat = ArmyTemplate(army, template); if (dat.Length < 0x3f) { ArrivalsWithoutInit++; return; }
        uint script = BinaryPrimitives.ReadUInt32LittleEndian(dat.AsSpan(0x3b)); string file = _armyFiles[army];
        if (file == "ARMY__00.DAT" && script == CampScript) { OriginalObjectScripts.CampInit(new byte[0x28], _terrainCatalog.NextRandomByte); return; }
        _wrkInit ??= GameData.Read<WrkInitData>("res://data/original_wrk_init.json");
        if (!_wrkInit.Armies.TryGetValue(file, out var scripts) || !scripts.Random.TryGetValue(script.ToString("x"), out int bytes)) { ArrivalsWithoutInit++; return; }
        for (int i = 0; i < bytes; i++) _terrainCatalog.NextRandomByte();
    }
    private static WrkInitData? _wrkInit;

    private sealed class ArriveWorld(Skirmish battle, byte[]? ds, List<(uint At, int Offset)> created, Action<int> occupy) : IArriveWorld
    {
        public bool Allocate(uint eax, uint ebx, out uint edi)   // A758 in the chain of the participant AH (SkirmishObjectPool.Place); the record is copied into the data memory and stored into the pool after
        {
            byte army = (byte)eax, owner = (byte)(eax >> 8), template = (byte)ebx, layer = (byte)(ebx >> 8); edi = 0;
            if (owner >= SkirmishObjectPool.Owners || army >= battle._armyFiles.Count) return false;
            var row = battle.ObjectPool.TemplateRow(army, template);
            int offset = battle.ObjectPool.Place(owner, army, template, 0, 0, layer, row.Health, row.Frame);
            if (offset < 0) return false;   // the chain of the owner is full: AL = FFh
            if (ds != null) battle._terrainCatalog.RandomIndex = ds[0x19eb];
            _refused = null; battle.ArrivalInit(army, template); if (ds != null) ds[0x19eb] = battle._terrainCatalog.RandomIndex;   // one stream: the search 10AD2 reads it in the data memory
            edi = CampaignPool + 0x1000u + 0x100u * (uint)created.Count; created.Add((edi, offset)); return true;
        }
        public bool Probe(uint eax, uint ebx, uint ecx, uint edx)
        {
            var file = battle._armyFiles[(byte)(eax >> 8)]; var template = Convert.FromHexString(battle._templates.Armies[file].Templates[(byte)eax].RawRecordHex);
            byte plane = Math.Min((byte)(ebx & 3), (byte)2);
            if (OriginalCreationPlacement.Probe((byte)battle.Map.Width, (byte)battle.Map.Height, battle.Map.Cells, battle._properties, battle.Occupancy.Cells, plane, template, ecx, edx,
                reference => { var o = battle.ResolveMovementObject(reference); return (o.Record, o.Template); }).Status != BuilderProbe.Clear) return false;
            if (battle.PocketArrivals || plane != 1 || !battle.InPocket(template, ecx, edx)) return true;
            _refused ??= (ecx, edx); return false;
        }
        private (uint X, uint Y)? _refused;
        /// <summary>The whole search found only pockets: the first of them after all (an object without a place would be lost, 10984).</summary>
        public bool Refused(out uint x, out uint y) { (x, y) = _refused ?? (0, 0); bool any = _refused != null; _refused = null; return any; }
        /// <summary>43B0 at 109D3: the new object holds its cells before the next one looks for a place (10AD2 → AC63).</summary>
        public void Occupy(uint eax, uint esi) => occupy(created.Count - 1);
    }

    /// <summary>The arrivals on this map repeat a save of a version before 8: an object may be put into a pocket among the rocks, as 10AD2 → AC63 of the original does.</summary>
    public bool PocketArrivals { get; set; }
    /// <summary>The smallest region without a way out that is a part of the map: the pockets of the twelve maps have 1..9 cells, the next region has 300 (map 4).</summary>
    private const int PocketCells = 64;
    /// <summary>EXCEPTION asked for by the user (25.12, docs/questions.md): the one who arrives is not put into a pocket, a few cells he can stand on with rocks or water all around (the cell (67,1) of the map 6).
    /// The original has no such rule: AC63 looks at the cell alone. Only the ground (and the bridges of the plane 0) counts, not units, trees or houses.</summary>
    internal bool InPocket(byte[] template, uint x, uint y)
    {
        int width = Map.Width, height = Map.Height, area = width * height; var planes = Occupancy.Cells.ToArray(); Array.Clear(planes, area, area);
        var seen = new HashSet<int> { (int)(y >> 5) * width + (int)(x >> 5) }; var queue = new Queue<int>(seen);
        while (queue.TryDequeue(out int cell))
        {
            for (int dy = -1; dy <= 1; dy++) for (int dx = -1; dx <= 1; dx++)
            {
                int cx = cell % width + dx, cy = cell / width + dy; if (cx < 0 || cy < 0 || cx >= width || cy >= height || seen.Contains(cy * width + cx)) continue;
                if (OriginalCreationPlacement.Probe((byte)width, (byte)height, Map.Cells, _properties, planes, 1, template, (uint)cx * 32 + (x & 31), (uint)cy * 32 + (y & 31),
                    reference => { var o = ResolveMovementObject(reference); return (o.Record, o.Template); }).Status != BuilderProbe.Clear) continue;
                seen.Add(cy * width + cx); queue.Enqueue(cy * width + cx); if (seen.Count >= PocketCells) return false;
            }
        }
        return true;
    }

    /// <summary>The arrival: <see cref="OriginalCampaignArrive.Arrive"/> reads the record (place, 0x22) of the save file for the place of this map and the objects it gives are put on the map (adapter: the new
    /// object is made from the record bytes the function copies, when 43B0 puts it on the plane); returns the new actors.</summary>
    /// <summary>The file of the campaign the arrival on this map read and its place (a save of the port keeps them to repeat the arrival before the journal; null: the map was started, not arrived at).</summary>
    public byte[]? ArrivalFile { get; set; }
    public (byte X, byte Y) ArrivalPlace { get; set; }
    public List<SkirmishActor> ReceiveFromMap(byte placeX, byte placeY, ISaveDos dos, bool oldRandom = false)
    {
        var ds = CampaignMemory(); CampaignPlayerToMemory(ds); ds[0x1cc7] = placeX; ds[0x1cc8] = placeY;
        var created = new List<(uint At, int Offset)>(); var result = new List<SkirmishActor>(); int made = 0;
        var arrive = new OriginalCampaignArrive(ds, new CampaignDos(dos), new ArriveWorld(this, oldRandom ? null : ds, created, last => { while (!LateFootprints && made <= last) Make(created[made++], made > last); }));
        // 10AD2 looks for a free cell around the point of arrival with the random streams 9E41/9E55: the table DS:297E and the indices [19EB]/[19EC] are those of the world
        if (!oldRandom) { _terrainCatalog.RandomValues.CopyTo(ds.AsSpan(0x297e)); ds[0x19eb] = _terrainCatalog.RandomIndex; ds[0x19ec] = _terrainCatalog.SecondaryIndex; }
        arrive.Arrive(); if (!oldRandom) { _terrainCatalog.RandomIndex = ds[0x19eb]; _terrainCatalog.SecondaryIndex = ds[0x19ec]; }
        while (made < created.Count) Make(created[made++], LateFootprints);   // the objects 43B0 is not called for (DAT[40] & 40000h)
        TakePlayerStores(ds);   // the stores of the record of the transfer are added to those of the player (10852..)
        if (arrive.TreeKey != 0) TakeTree(dos);
        return result;

        void Make((uint At, int Offset) place, bool occupies)
        {
            var (at, offset) = place; byte army = ds[at], index = ds[at + 0xe], owner = ds[at + 3];
            if (army >= _armyFiles.Count) return;
            var file = _armyFiles[army]; var template = _templates.Armies[file].Templates[index]; var parameters = Convert.FromHexString(template.RawRecordHex);
            if (army == 0 && parameters.Length >= 0x3f && BinaryPrimitives.ReadUInt32LittleEndian(parameters.AsSpan(0x3b)) is var switchScript && (switchScript is SwitchScript or StandingSwitchScript))
            {   // the switch of a hermit: an object of the pool without an actor that runs its script on the next update
                var record = new byte[ObjectPool.TemplateRow(army, index).Size]; ds.AsSpan((int)at, record.Length).CopyTo(record);
                ObjectPool.Store(offset, record, army, index); _loose[record] = offset; bool arrived = switchScript == SwitchScript; (arrived ? _arrivedSwitches : _standingSwitches).Add(record);
                Script(record, offset, arrived ? ScriptKind.ArrivedSwitch : ScriptKind.StandingSwitch); return;
            }
            if (army == 0 && parameters.Length >= 0x3f && BinaryPrimitives.ReadUInt32LittleEndian(parameters.AsSpan(0x3b)) == CampScript)
            {   // a camp of the horde (the beacon of an alert, state 2): it is updated with the camps of the map (FS:131 = 11943)
                var record = new byte[ObjectPool.TemplateRow(army, index).Size]; ds.AsSpan((int)at, record.Length).CopyTo(record);
                ObjectPool.Store(offset, record, army, index); _loose[record] = offset; AddCamp(record, offset); return;
            }
            int size = Math.Max(template.RuntimeRecordBytes, 0x30);
            var raw = new byte[size]; ds.AsSpan((int)at, Math.Min(size, 0x100)).CopyTo(raw);
            var actor = new SkirmishActor { Source = new ObjectRecord { RuntimeReference = _nextEconomyId++, TemplateName = template.Name, TemplateFile = file, TemplateIndex = index, RecordBytes = size,
                    RawX = BinaryPrimitives.ReadUInt32LittleEndian(raw.AsSpan(4)), RawY = BinaryPrimitives.ReadUInt32LittleEndian(raw.AsSpan(8)), RawLayer = raw[0x0d] },
                Template = template, Parameters = parameters, Record = raw, Rules = SpecOf(file, template, parameters), Team = TeamOfSlot(owner), PoolRecord = offset };
            ObjectPool.Store(offset, raw, army, index);
            if (!actor.Structure) actor.Route.Attach(_routes, actor.Record);
            actor.Arrived = true;   // G191 Q07
            Actors.Add(actor);
            if (occupies) Occupancy.WriteFootprint(parameters[3], parameters[4], raw[0x0d], BinaryPrimitives.ReadUInt32LittleEndian(raw.AsSpan(4)), BinaryPrimitives.ReadUInt32LittleEndian(raw.AsSpan(8)), actor.Id);
            result.Add(actor);
        }
    }
}

/// <summary>data/original_wrk_init.json (tools/wrk_init_random.py): the bytes of 9E41 that AH = 0 of each script entry spends, by army file and entry (hex); <c>Other</c> lists the entries whose AH = 0 does more.</summary>
public sealed class WrkInitData
{
    public Dictionary<string, WrkInitArmy> Armies { get; set; } = [];
}
public sealed class WrkInitArmy
{
    public Dictionary<string, int> Random { get; set; } = [];
    public Dictionary<string, string> Other { get; set; } = [];
}
