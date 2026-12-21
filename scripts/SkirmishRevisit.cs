using System.Buffers.Binary;
using Godot;
namespace Northwind;

/// <summary>The map the leader has left and comes back to (docs/campaign-revisit.md, docs/campaign-blockers.md B02). The original writes the whole world of the map into the record (place, 0x11) of the save file
/// (3282 → FAB4), reads it back on the return (3353 → FC63: the participants, the fog, the cells, the planes, the pool, the routes, the armies, the counters and the random indices), lets the time spent elsewhere pass
/// (335B..336F → 10E19) and only then receives the leader (3184 → 10802). ADAPTER of the storage: the port keeps the world itself — the object of the skirmish in memory, its journal in the save (docs/port-saves.md) —
/// in place of the image 0x11; the world is the same one either way.</summary>
public sealed partial class Skirmish
{
    /// <summary>The leader has left this map and has not come back: 44C0 is not called by the world steps of 11087, so his dead record is not a defeat.</summary>
    public bool LeaderAway { get; private set; }
    /// <summary>The objects that left the map (103EC: the record is dead, +19 = 0, +17 has 280h); the next object pass takes them out of the chain (98CC).</summary>
    private readonly List<SkirmishActor> _departed = [];

    /// <summary>The leader goes to the place (x, y) at (px, py): <see cref="SendToMap"/> (103EC) and the end of 103EC on this map (10771..10789: the cells are freed by 43B0, the record is dead).</summary>
    public bool Depart(byte placeX, byte placeY, uint px, uint py, ISaveDos dos)
    {
        var hero = Hero; if (!hero.Alive || !SendToMap(hero, placeX, placeY, px, py, dos)) return false;
        LogOrder("Depart", [hero.Id], placeX, placeY, (int)px, (int)py);
        Occupancy.ClearReference(hero.Id); ReleaseStep(hero.Id); hero.Route.Clear();
        hero.Record[0x19] = 0; hero.Stepping = false; hero.Dying = false; hero.Removed = true; hero.Target = 0; hero.Goal = null;
        _departed.Add(hero); LeaderAway = true; return true;
    }

    /// <summary>The first arrival on this map repeats a save of the versions 3 and 4: without the five steps and with the search 10AD2 on a zero table, as the port did before 21.12.</summary>
    public bool OldArrival { get; set; }
    /// <summary>The first arrival on a map (3376..3389, 3184): 2D9E has loaded it (the random indices are 0), 11087(5) runs five steps of its world without the leader, then 10802 receives him. DEBT: five steps
    /// are two updates of the port here (the unit of the original is C123).</summary>
    public List<SkirmishActor> FirstArrival(byte placeX, byte placeY, ISaveDos dos)
    {
        if (OldArrival) return ReceiveFromMap(placeX, placeY, dos, true);
        LeaderAway = true; RunSteps(5); LeaderAway = false; return ReceiveFromMap(placeX, placeY, dos);
    }

    /// <summary>The leader comes back: <paramref name="away"/> world steps have passed on the other maps ([1CA9] now less the saved one). <paramref name="region"/> is the region of this place in the table of the
    /// campaign (841h bytes, <see cref="OriginalCampaignRegions"/>), <paramref name="campaign"/> the file with the record (place, 0x22). Returns the arrived objects.</summary>
    public List<SkirmishActor> Return(byte placeX, byte placeY, uint away, byte[] region, string campaign)
    {
        var packed = Pack(System.IO.File.ReadAllBytes(campaign)); var area = Pack(region);
        LogOrder("Return", null, [placeX, placeY, (int)away, ViewCorner.X, ViewCorner.Y, area.Length, .. area, .. packed]);
        CatchUp(away, region); ReturnFile = System.IO.File.ReadAllBytes(campaign);
        var dos = new FileSaveDos(campaign); var arrived = ReceiveFromMap(placeX, placeY, dos); dos.Close();
        LeaderAway = false; _leaderGone = false; return arrived;
    }

    /// <summary>The file of the campaign the last return read (the first arrival is <see cref="ArrivalFile"/>); null when the leader has not come back to this map.</summary>
    public byte[]? ReturnFile { get; private set; }

    /// <summary>335B..336F: nothing when no time has passed, else 10E19 (<see cref="OriginalCampaignCatchup.Away"/>): the relations and the losses of the region record, then 800h world steps (11087).</summary>
    private void CatchUp(uint away, byte[] region)
    {
        if (away == 0) return;
        const int P = OriginalCampaignRegions.Participant, S = OriginalCampaignRegions.State;
        int count = Math.Min((int)_participantCount, 8);   // the table of the campaign layer holds eight armies in the port (CampaignState.Armies)
        SyncParticipants();
        var participants = new byte[P * count]; var states = new byte[S * count];
        for (int i = 0; i < count; i++)
        {
            _participants[i].AsSpan(0, P).CopyTo(participants.AsSpan(i * P));
            if (_aiBlocks.Length > i && _aiBlocks[i] is { } block) block.AsSpan(0, Math.Min(S, block.Length)).CopyTo(states.AsSpan(i * S));
        }
        uint budget = away, time = 0; var world = new CatchUpWorld(this, () => { for (int i = 0; i < count; i++) participants.AsSpan(i * P + 0xb9, 16).CopyTo(_participants[i].AsSpan(0xb9)); SyncDiplomacy(); });
        OriginalCampaignCatchup.Away(region, states, participants, count, ref budget, ref time, 0, 1, 0, (byte)Rules.PlayerSlot, world);
        AwaySteps += time;
    }
    /// <summary>The world steps that passed on the other maps beyond the 800h run by the catch-up: 10E2E adds them to the time of the world [1CA9].</summary>
    public uint AwaySteps { get; private set; }

    private sealed class CatchUpWorld(Skirmish battle, Action relations) : ICampaignCatchupWorld
    {
        public void Casualties(uint loss, int army)
        {
            if (battle._aiBlocks[army] is not { } block) return;
            OriginalCampaignLosses.Apply(block, loss, battle.AiChain((byte)army));
        }
        public void ResetMission() => relations();   // the relations of the region are in the participants now; 1E6C2 itself gives the player his character 0, which he has already
        /// <summary>1E740(player, 1): the settlement of the player is led by the character 1 while the time passes, and 338E (1E6C2) takes it back. DEBT: the port has no AI turn for the player's participant
        /// (<see cref="AiSlots"/>), so his settlement only works off its orders.</summary>
        public void System(byte army, byte mode) { }
        public void RunWorld(uint steps) => battle.RunSteps(steps);
    }
    /// <summary>11087: 42BB, 96CD, D3E5, 1E7EA, 9BF9 per step, without 44C0 and without sound; an update of the port is two steps.</summary>
    private void RunSteps(uint steps)
    {
            double step = 1.0 / Rules.TicksPerSecond; bool inTick = _inTick; double limit = SearchTimeLimitMs; _inTick = true;
            SearchTimeLimitMs = 0;   // nobody waits for a frame here: the clock must not cut the searches
            try { for (uint n = steps / 2; n > 0 && Outcome == ""; n--) { Tick(step); UpdatesRun++; } } finally { _inTick = inTick; SearchTimeLimitMs = limit; }
            Sounds.Clear();
    }

    private void DetachDeparted()
    {
        if (_departed.Count == 0) return;
        foreach (var actor in _departed) DetachFromPool(actor);
        _departed.Clear();
    }

    private void ReplayDepart(ReplayEvent e)
    {
        string path = TempFile(); var dos = new FileSaveDos(path);   // an empty file: what the send does to this map does not depend on the records of the file
        bool sent = Depart((byte)e.Ints[0], (byte)e.Ints[1], (uint)e.Ints[2], (uint)e.Ints[3], dos); dos.Close(); System.IO.File.Delete(path);
        if (!sent) throw new InvalidOperationException("The journal's leader did not leave the map");
    }
    private void ReplayReturn(ReplayEvent e)
    {
        ViewCorner = new Vector2I(e.Ints[3], e.Ints[4]); int area = e.Ints[5]; string path = TempFile();
        System.IO.File.WriteAllBytes(path, Unpack(e.Ints.AsSpan(6 + area))); Return((byte)e.Ints[0], (byte)e.Ints[1], (uint)e.Ints[2], Unpack(e.Ints.AsSpan(6, area)), path); System.IO.File.Delete(path);
    }
    internal static string TempFile() => System.IO.Path.Combine(System.IO.Path.GetTempPath(), $"northwind-{Guid.NewGuid():N}.sav");

    /// <summary>Bytes as the numbers of a journal event: the length, then the deflated bytes four to a number.</summary>
    private static int[] Pack(byte[] bytes)
    {
        var small = SkirmishSave.Deflate(bytes); var ints = new int[1 + (small.Length + 3) / 4]; ints[0] = small.Length;
        Buffer.BlockCopy(small, 0, ints, 4, small.Length); return ints;
    }
    private static byte[] Unpack(ReadOnlySpan<int> ints) => SkirmishSave.Inflate(System.Runtime.InteropServices.MemoryMarshal.AsBytes(ints[1..])[..ints[0]].ToArray());
}
