using System;
using System.Buffers.Binary;
namespace Northwind;

/// <summary>The state of the campaign layer of the port (docs/campaign-layer.md, docs/campaign-plan.md step 4): the table of the regions (DS:3E87, <see cref="OriginalCampaignRegions.Region"/> bytes each),
/// the campaign state byte [1EC6] (1 = the leader has left, 3 = won), and the place of the running mission [1CC7], [1CC8]. The mission is written into its region by the ported snapshot (10CA0)
/// when the leader leaves; the whole state lives in the record 0x7002 of the save file (the container of the original; the keys of the original, 0x11/0x22/0x99, stay as they are).
/// Adapters: the places are a row of the maps (24 by 1), the army states (stride 1A35) are the blocks of the ported AI (the player and the animals have none: zeros but for the army number).</summary>
public sealed class CampaignState
{
    public const int Columns = 24, Armies = 8, KindRecord = 0x7002;
    public byte[] Regions { get; private set; } = new byte[Columns * OriginalCampaignRegions.Region];
    public byte State { get; set; }
    public byte PlaceX { get; set; }
    /// <summary>The region written by the last snapshot (the map of the campaign shows it).</summary>
    public int LastRegion { get; private set; } = -1;
    public byte PlaceY { get; set; }
    public uint Counter;

    private sealed class NoObjects : ICampaignRegionWorld { public (uint X, uint Y)? FindObject(byte army, uint mask, uint value) => null; }

    /// <summary>10CA0: the running mission (the participants of the battle) goes into the region of its place.</summary>
    public void Snapshot(byte[] participants, byte[] states, byte placeX, byte placeY)
    {
        OriginalCampaignRegions.Snapshot(Regions, states, participants, Armies, placeY, Columns, placeX, new NoObjects()); LastRegion = placeY * Columns + placeX;
        PlaceX = placeX; PlaceY = placeY;
    }
    /// <summary>The updates of the world while a mission runs (docs/campaign-layer.md): every 1024th the populations grow and the armies at war lose strength (<see cref="OriginalCampaignRegions.Tick"/>, 10BD4);
    /// then 110C8 decides whether the campaign is won (<see cref="State"/> = 3). Returns true when the state has just become 3.</summary>
    public bool Advance(int updates, byte player)
    {
        bool won = false;
        for (int i = 0; i < updates; i++)
        {
            OriginalCampaignRegions.Tick(Regions, Columns, Armies, ref Counter, true);
            if ((Counter & 0x3ff) != 0 || State == 3) continue;
            State = OriginalCampaignRegions.End(Regions, Columns, Armies, player, State); won = State == 3;
        }
        return won;
    }
    /// <summary>The number of the regions that hold a mission.</summary>
    public int Missions { get { int n = 0; for (int r = 0; r < Columns; r++) if ((Regions[r * OriginalCampaignRegions.Region] & 1) != 0) n++; return n; } }

    private static uint Key => 0x7002;
    /// <summary>The state in the record 0x7002 of the file (found or created).</summary>
    public void Write(ISaveDos dos)
    {
        var ds = new byte[0x20000]; "save\\game_00 .sav\0"u8.CopyTo(ds.AsSpan(OriginalSaveContainer.Name));
        const uint Buffer = 0x8000;
        ds[Buffer] = State; ds[Buffer + 1] = PlaceX; ds[Buffer + 2] = PlaceY; BinaryPrimitives.WriteUInt32LittleEndian(ds.AsSpan((int)Buffer + 3), Counter); Regions.CopyTo(ds, (int)Buffer + 7);
        var box = new OriginalSaveContainer(ds, dos); box.FindOrCreate(Key); box.SeekIn(0); box.Write((uint)(7 + Regions.Length), Buffer); box.Finish();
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
    public static bool HasVictory(ISaveDos dos)
    {
        var ds = new byte[0x20000]; "save\\game_00 .sav\0"u8.CopyTo(ds.AsSpan(OriginalSaveContainer.Name));
        var box = new OriginalSaveContainer(ds, dos); box.Find(VictoryKey); bool found = !box.Cf; box.Finish(); return found;
    }
    /// <summary>The state from the file; false when it has none.</summary>
    public bool Read(ISaveDos dos)
    {
        var ds = new byte[0x20000]; "save\\game_00 .sav\0"u8.CopyTo(ds.AsSpan(OriginalSaveContainer.Name));
        const uint Buffer = 0x8000; var box = new OriginalSaveContainer(ds, dos); box.Find(Key);
        if (box.Cf) return false;
        box.Read((uint)(7 + Regions.Length), Buffer); box.Finish();
        State = ds[Buffer]; PlaceX = ds[Buffer + 1]; PlaceY = ds[Buffer + 2]; Counter = BinaryPrimitives.ReadUInt32LittleEndian(ds.AsSpan((int)Buffer + 3)); Regions = ds.AsSpan((int)Buffer + 7, Regions.Length).ToArray();
        return true;
    }
}
