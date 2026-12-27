using System.Buffers.Binary;
using Godot;
namespace Northwind;

/// <summary>[1CA9] (the world steps), [19E8] (the wind), [19E9] (the running steps) and [19EA] (the walks of the objects): one clock for all the maps of the campaign.</summary>
public readonly record struct WorldClock(uint Time, byte Wind, byte Running, byte Objects, int WindX = 0, int WindY = 0, byte WindTo = 0)
{
    /// <summary>The four counters without the state of the wind (tests).</summary>
    internal WorldClock Counters => new(Time, Wind, Running, Objects);
}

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
        WriteTree(dos); LeaveWorld(hero); LeaderExit = false; LeaderAway = true; HeroGoesHome = false; return true;
    }

    /// <summary>The first arrival on this map repeats a save of the versions 3 and 4: without the five steps and with the search 10AD2 on a zero table, as the port did before 21.12.</summary>
    public bool OldArrival { get; set; }
    /// <summary>The arrivals on this map (the first and the returns) repeat a save of a version before 7: the footprints were written after all the objects had come, so the ones who came together did not see each other.
    /// The battle keeps this to its end, because its journal holds arrivals of both kinds.</summary>
    public bool LateFootprints { get; set; }
    /// <summary>The first arrival on a map (3376..3389, 3184): 2D9E has loaded it (the random indices are 0), 11087(5) runs five steps of its world without the leader, then 10802 receives him. The five steps
    /// walk the objects three times ([1C4F] = 1 after 2D9E), and the next step of the map has no walk (<see cref="HalfStep"/>). <paramref name="clock"/> is that of the map the leader left: 334D keeps [1CA9] over the loading (which clears it),
    /// 337E puts it back before the steps; [19E8], [19E9] and [19EA] are not cleared at all. Null: a save of the version 5, whose arrival ran four steps and began the time anew. The step of the wind that ends the loading is made again with this clock (<see cref="LoadWind"/>).</summary>
    public List<SkirmishActor> FirstArrival(byte placeX, byte placeY, ISaveDos dos, WorldClock? clock)
    {
        ArrivalClock = clock;
        if (OldArrival) return ReceiveFromMap(placeX, placeY, dos, true);
        if (clock is { } c) TakeClock(c);
        ArrivalSteps(clock == null ? 4 : 5); return ReceiveFromMap(placeX, placeY, dos);
    }
    /// <summary>The map goes on with the clock of the one the leader left.</summary>
    internal void TakeClock(WorldClock c) { AwaySteps = c.Time; _windTimer = c.Wind; _globalTick = c.Objects; _runningShift = 2 * c.Objects - c.Running; if (!Rules.OldLoad) LoadWind(c); }
    /// <summary>11087 of an arrival: the steps of the world before the leader is received.</summary>
    internal void ArrivalSteps(int steps, Action<int>? after = null) { LeaderAway = true; if (after == null) RunSteps((uint)steps); else for (int i = 0; i < steps; i++) { RunSteps(1); after?.Invoke(i); } LeaderAway = false; }
    /// <summary>[19EB], [19EC], [19ED].</summary>
    internal byte[] RandomIndices => [_terrainCatalog.RandomIndex, _terrainCatalog.SecondaryIndex, _aiRandom3];
    /// <summary>The clock with which the leader came to this map first (kept in the save).</summary>
    public WorldClock? ArrivalClock { get; private set; }
    /// <summary>The counters of 9BF9 and 42BB between two updates.</summary>
    public WorldClock Clock => new(WorldTime, _windTimer, StepCounter(false), _globalTick, Wind.AccelerationX, Wind.AccelerationY, Wind.Direction);

    /// <summary>The leader comes back: <paramref name="away"/> world steps have passed on the other maps (335B: [1CA9] now less the one of the map). <paramref name="region"/> is the region of this place in the table of the
    /// campaign (841h bytes, <see cref="OriginalCampaignRegions"/>), <paramref name="campaign"/> the file with the record (place, 0x22). Returns the arrived objects.</summary>
    public List<SkirmishActor> Return(byte placeX, byte placeY, uint away, byte[] region, string campaign)
    {
        var packed = Pack(System.IO.File.ReadAllBytes(campaign)); var area = Pack(region);
        LogOrder("Return", null, [placeX, placeY, (int)away, ViewCorner.X, ViewCorner.Y, area.Length, .. area, .. packed]);
        CatchUp(away, region); ReturnFile = System.IO.File.ReadAllBytes(campaign);
        var dos = new FileSaveDos(campaign); var arrived = ReceiveFromMap(placeX, placeY, dos); dos.Close();
        LeaderAway = false; _leaderGone = false; _leaderTaken = null; return arrived;
    }

    /// <summary>The file of the campaign the last return read (the first arrival is <see cref="ArrivalFile"/>); null when the leader has not come back to this map.</summary>
    public byte[]? ReturnFile { get; private set; }

    /// <summary>335B..336F: nothing when no time has passed, else 10E19 (<see cref="OriginalCampaignCatchup.Away"/>): the relations and the losses of the region record, then 800h world steps (11087).</summary>
    private void CatchUp(uint away, byte[] region)
    {
        if (away == 0) return;
        const int P = OriginalCampaignRegions.Participant, S = OriginalCampaignRegions.State;
        int count = _participantCount;   // [6C6] of this map
        SyncParticipants();
        var participants = new byte[P * count]; var states = new byte[S * count];
        for (int i = 0; i < count; i++)
        {
            _participants[i].AsSpan(0, P).CopyTo(participants.AsSpan(i * P));
            if (_aiBlocks.Length > i && _aiBlocks[i] is { } block) block.AsSpan(0, Math.Min(S, block.Length)).CopyTo(states.AsSpan(i * S));
        }
        uint budget = away, time = 0; var world = new CatchUpWorld(this, () => { for (int i = 0; i < count; i++) participants.AsSpan(i * P + 0xb9, 16).CopyTo(_participants[i].AsSpan(0xb9)); SyncDiplomacy(); });
        try { OriginalCampaignCatchup.Away(region, states, participants, count, ref budget, ref time, 0, 1, 0, (byte)Rules.PlayerSlot, world); }
        finally { EndAbsence(); }   // 338E, before 10802 receives the leader
        AwaySteps += time;
    }
    /// <summary>The part of the time of the world [1CA9] that this map has not stepped itself: the time it began with (337E) and the steps on the other maps beyond the 800h of the catch-up (10E2E).</summary>
    public uint AwaySteps { get; private set; }

    private sealed class CatchUpWorld(Skirmish battle, Action relations) : ICampaignCatchupWorld
    {
        public void Casualties(uint loss, int army)
        {
            if (battle._aiBlocks[army] is not { } block) return;
            OriginalCampaignLosses.Apply(block, loss, battle.AiChain((byte)army));
        }
        public void ResetMission() => relations();   // the relations of the region are in the participants now; 1E6C2 itself (10EB2) returns at once: the player has the character 0 (1E6CD)
        /// <summary>1E740(player, 1): the settlement of the player is led by the character 1 while the time passes, and 338E (1E6C2) takes it back (<see cref="EndAbsence"/>).</summary>
        public void System(byte army, byte mode) => battle.BeginAbsence(army, mode);
        public void RunWorld(uint steps) => battle.RunSteps(steps);
    }
    /// <summary>1E740(player, character) of 10E19 has given the player a character: the whole turn 1E7EA runs for his settlement (<see cref="TickAi"/>), and the help the port gives to his units and producers (docs/flow.md) rests.</summary>
    [field: ImageDefault] internal bool PlayerLed { get; private set; }
    /// <summary>10EBE: 1E740 for the player. The AI of the port also needs what it knows of an army (<see cref="AiContext"/>); the player's is ARMY__02, for the time of the absence only.</summary>
    internal void BeginAbsence(byte player, byte character)
    {
        if (Rules.OldAbsence || !AiEnabled || _aiStates == null || _aiCharacters.Length == 0) return;
        _aiContexts[player] = SettlementContext(_participants[player][0], FileOf(player));
        OriginalAiRules.SetCharacter(_aiBlocks[player], _participants[player], character, _aiCharacters);
        PlayerLed = true; KeepOrders(_aiBlocks[player]);
    }
    /// <summary>338E: 1E6C2 gives the player the character 0 again and empties his plans; the squads, the buildings begun and the queues of the producers stay as the AI has left them. The other half of 1E6C2 — the first
    /// participant with the character 0 before him takes that of the scenario (1E70F..1E72E, one and no more) — finds nobody: no participant of the twelve scenarios but the player has the character 0.</summary>
    internal void EndAbsence()
    {
        if (!PlayerLed) return;
        byte player = (byte)Rules.PlayerSlot; PlayerLed = false; _aiContexts.Remove(player);
        OriginalAiRules.SetCharacter(_aiBlocks[player], _participants[player], 0, _aiCharacters);
    }
    /// <summary>For the checks (absent-player): an object goes out of the world as in 103EC, without the file of the campaign.</summary>
    internal void LeaveWorldForTest(SkirmishActor actor) => LeaveWorld(actor);
    /// <summary>For the checks (absent-player): [19EB], [19EC] and [19ED] of the original at 1E807, the start of each turn of the player's settlement; null in the game.</summary>
    [field: ImageDefault] internal Queue<(byte First, byte Second, byte Third)>? LedRandomForTest { get; set; }
    /// <summary>11087: 42BB, 96CD, D3E5, 1E7EA, 9BF9 per step, without 44C0 and without sound; an update of the port is two steps, an odd one is made alone.</summary>
    private void RunSteps(uint steps)
    {
            double step = 1.0 / Rules.TicksPerSecond; bool inTick = _inTick; double limit = SearchTimeLimitMs; _inTick = true;
            SearchTimeLimitMs = 0;   // nobody waits for a frame here: the clock must not cut the searches
            try { for (uint n = steps / 2; n > 0 && Outcome == ""; n--) { Tick(step); UpdatesRun++; } if ((steps & 1) != 0 && Outcome == "") SingleStep(step); } finally { _inTick = inTick; SearchTimeLimitMs = limit; }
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
        ViewCorner = new Vector2I(e.Ints[3], e.Ints[4]); int area = e.Ints[5]; string path = CampaignFile ?? TempFile();   // the units that cross the border later go into the same file, as in the game
        System.IO.File.WriteAllBytes(path, Unpack(e.Ints.AsSpan(6 + area))); Return((byte)e.Ints[0], (byte)e.Ints[1], (uint)e.Ints[2], Unpack(e.Ints.AsSpan(6, area)), path); if (CampaignFile == null) System.IO.File.Delete(path);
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
