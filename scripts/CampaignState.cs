using System;
using System.Buffers.Binary;
namespace Northwind;

/// <summary>The state of the campaign layer of the port (docs/campaign-layer.md, docs/campaign-plan.md step 4): the table of the regions (DS:3E87, <see cref="OriginalCampaignRegions.Region"/> bytes each),
/// the campaign state byte [1EC6] (1 = the leader has left, 3 = won), and the place of the running mission [1CC7], [1CC8]. The mission is written into its region by the ported snapshot (10CA0)
/// when the leader leaves; the whole state lives in the record 0x7002 of the save file (the container of the original; the keys of the original, 0x11/0x22/0x99, stay as they are).
/// The places are the grid of the episode file (4 by 3, GAME.EPI). The army states (stride 1A35) are the blocks 1E53A/1E87A of the participants.</summary>
public sealed class CampaignState
{
    public const int Columns = 4, Rows = 3, Armies = 8, KindRecord = 0x7002;
    public byte[] Regions { get; private set; } = new byte[Columns * Rows * OriginalCampaignRegions.Region];
    public byte State { get; set; }
    public byte PlaceX { get; set; }
    /// <summary>The region written by the last snapshot (the map of the campaign shows it).</summary>
    public int LastRegion { get; private set; } = -1;
    public byte PlaceY { get; set; }
    public uint Counter;
    /// <summary>[1972]: the participant of the player, the first byte of the slot record 0x99 (FEDA).</summary>
    public byte Player { get; set; }
    /// <summary>[6C6]: the participants of the running mission; the loops over a region (10CA0, 10BD4, 110C8, 10E19, 11CC9) take as many of its sixteen records of 84h bytes. Eight on every map but the map 5, which has nine.</summary>
    public int Participants { get; set; } = Armies;
    private byte[]? _episode;
    /// <summary>[AFC1]: the armies the window of the map walks through (1A179, 1A3F7, 1A489..): the byte +5 of the block of the episode it reads from the slot record 99h, not [6C6].</summary>
    public int EpisodeArmies => Episode[5];
    /// <summary>The episode block as it lies at DS:1CC5 (GAME.EPI, 375 bytes: the grid, the participants' entries 16h bytes each from +6, the table of the maps); the slot record writes it as it is.</summary>
    public byte[] Episode => _episode ??= (byte[])CampaignEpisode.Load().Raw.Clone();
    /// <summary>44C0: the leader of the participant is dead: the first byte of his entry DS:1CCB + 16h * participant becomes FFh (the character is lost for the campaign).</summary>
    public void LeaderLost(byte participant) => Episode[6 + 0x16 * participant] = 0xff;
    /// <summary>Whether the entry of the participant is erased (<see cref="LeaderLost"/>).</summary>
    public bool IsLost(byte participant) => Episode[6 + 0x16 * participant] == 0xff;

    /// <summary>10CA0: the running mission (the participants of the battle) goes into the region of its place.</summary>
    public void Snapshot(byte[] participants, byte[] states, byte placeX, byte placeY, ICampaignRegionWorld objects)
    {
        OriginalCampaignRegions.Snapshot(Regions, states, participants, Participants = participants.Length / OriginalCampaignRegions.Participant, placeY, Columns, placeX, objects); LastRegion = placeY * Columns + placeX;
        PlaceX = placeX; PlaceY = placeY;
    }
    /// <summary>The updates of the world while a mission runs (docs/campaign-layer.md): every 1024th the populations grow and the armies at war lose strength (<see cref="OriginalCampaignRegions.Tick"/>, 10BD4);
    /// then 110C8 decides whether the campaign is won (<see cref="State"/> = 3). Returns true when the state has just become 3.</summary>
    public bool Advance(int updates, byte player)
    {
        bool won = false;
        for (int i = 0; i < updates; i++)
        {
            OriginalCampaignRegions.Tick(Regions, Columns * Rows, Participants, ref Counter, true);
            if ((Counter & 0x3ff) != 0 || State == 3) continue;
            State = OriginalCampaignRegions.End(Regions, Columns * Rows, Participants, player, State); won = State == 3;
        }
        return won;
    }
    /// <summary>The number of the regions that hold a mission.</summary>
    public int Missions { get { int n = 0; for (int r = 0; r < Columns * Rows; r++) if ((Regions[r * OriginalCampaignRegions.Region] & 1) != 0) n++; return n; } }

    private static uint Key => 0x7002;
    private sealed class SlotWorld : ISlotWorld { public void SaveState(SlotRegs r) { } public void Message(SlotRegs r) { } public bool Check(uint eax) => false; public void LoadPlace(SlotRegs r) { } }
    private const uint RegionsAt = 0x10000;
    private static byte[] NewMemory() { var ds = new byte[0x20000]; "save\\game_00 .sav\0"u8.CopyTo(ds.AsSpan(OriginalSaveContainer.Name)); return ds; }

    /// <summary>The regions and the place are written as the slot record 0x99 of the original (<see cref="OriginalCampaignSlot.Write"/>, FEC6: the header, the 0x200 bytes of the grid at DS:1CC5 with the columns, the rows
    /// and the place [1CC7]/[1CC8], and the table of the regions); the state and the counter, which the original keeps in the state record 0x11 (not ported), stay in the record 0x7002 of the port.</summary>
    public void Write(ISaveDos dos)
    {
        var ds = NewMemory();
        Episode.CopyTo(ds, 0x1cc5); ds[0x1cc7] = PlaceX; ds[0x1cc8] = PlaceY; ds[0x1972] = Player;
        BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(0x1cad), 0xffffffff);   // one hero: 1C335 of the name entry; [1CB1] and [1CB5].. keep the zeros of the image of the program
        ds[0x6c9] = Columns * Rows; BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(0x3e87), RegionsAt); Regions.CopyTo(ds, (int)RegionsAt);
        new OriginalCampaignSlot(ds, dos, new SlotWorld()).Write();
        const uint Buffer = 0x8000;
        ds[Buffer] = State; BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan((int)Buffer + 1), Counter);
        var box = new OriginalSaveContainer(ds, dos); box.FindOrCreate(Key); box.SeekIn(0); box.Write(5, Buffer); box.Finish();
    }
    /// <summary>9D99..9DCA: only the table of the regions is written over the one of the slot record 0x99 (its offset 219h: the header 19h and the 200h bytes of the grid); false when the file has no such record.</summary>
    public bool WriteRegions(ISaveDos dos)
    {
        var ds = NewMemory(); Regions.CopyTo(ds, (int)RegionsAt);
        var box = new OriginalSaveContainer(ds, dos); box.Find(OriginalCampaignSlot.Key);
        if (box.Cf) return false;
        box.SeekIn(0x219); box.Write((uint)Regions.Length, RegionsAt); box.Finish(); return true;
    }
    /// <summary>The key of the record that marks a finished campaign (LE:1 32AA: state 3 of [1EC6] finds or creates the record 66h, FA79, and closes the file, F967; the list of the saves, 196A0, looks for it).</summary>
    public const uint VictoryKey = 0x66;
    /// <summary>The state 3 (the campaign is won): the record 66h (empty) is found or created in the file.</summary>
    public static void WriteVictory(ISaveDos dos)
    {
        var ds = new byte[0x20000]; "save\\game_00 .sav\0"u8.CopyTo(ds.AsSpan(OriginalSaveContainer.Name));
        var box = new OriginalSaveContainer(ds, dos); box.FindOrCreate(VictoryKey); box.Finish();
    }
    /// <summary>Whether the file holds the record of a finished campaign (196A0).</summary>
    /// <summary>1CE9A: F8E1 looks for the slot record 0x99; the victory screen is shown only when it is found.</summary>
    public static bool HasSlot(ISaveDos dos)
    {
        var ds = new byte[0x20000]; "save\\game_00 .sav\0"u8.CopyTo(ds.AsSpan(OriginalSaveContainer.Name));
        var box = new OriginalSaveContainer(ds, dos); box.Find(OriginalCampaignSlot.Key); bool found = !box.Cf; box.Finish(); return found;
    }
    public static bool HasVictory(ISaveDos dos)
    {
        var ds = new byte[0x20000]; "save\\game_00 .sav\0"u8.CopyTo(ds.AsSpan(OriginalSaveContainer.Name));
        var box = new OriginalSaveContainer(ds, dos); box.Find(VictoryKey); bool found = !box.Cf; box.Finish(); return found;
    }
    /// <summary>The state from the file (the slot record 0x99 and the record 0x7002); false when it has none.</summary>
    public bool Read(ISaveDos dos)
    {
        var ds = NewMemory(); ds[0x6c9] = Columns * Rows; BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(0x3e87), RegionsAt); BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan(0x1cad), 0xffffffff);
        var slot = new OriginalCampaignSlot(ds, dos, new SlotWorld()); slot.Read();
        if (ds[0x1cc5] != Columns) return false;   // no slot record (the grid was not read)
        const uint Buffer = 0x8000; var box = new OriginalSaveContainer(ds, dos); box.Find(Key);
        if (box.Cf) return false;
        box.Read(5, Buffer); box.Finish();
        State = ds[Buffer]; Counter = BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan((int)Buffer + 1)); PlaceX = ds[0x1cc7]; PlaceY = ds[0x1cc8]; _episode = ds.AsSpan(0x1cc5, CampaignEpisode.Load().Raw.Length).ToArray(); Regions = ds.AsSpan((int)RegionsAt, Regions.Length).ToArray();
        return true;
    }
}
