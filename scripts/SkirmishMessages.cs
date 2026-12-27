using Godot;
using System.Buffers.Binary;
namespace Northwind;

/// <summary>The messages of the participants in the running battle: the time they are stamped with, their end (EEBB), what the windows of the player ask for (<see cref="OriginalMessageWindow"/>).</summary>
public sealed partial class Skirmish
{
    private uint _worldSteps;   // 9BF9 raises [1CA9] at the end of every world step
    /// <summary>[1CA9]: the world steps of this battle and the time that passed on the other maps (<see cref="AwaySteps"/>). The messages live by it (+0Ch of their type is a number of steps).</summary>
    internal uint WorldTime => _worldSteps + AwaySteps;
    /// <summary>[19EA] and the low byte of [1CA9] as 9E69 and F629 read them.</summary>
    public byte UpdateCounter => _globalTick;
    public uint MessageTime => WorldTime;
    /// <summary>[19E9] inside a world step or between two updates.</summary>
    public byte StepCounter(bool inStep) => inStep ? Tick19E9(_poolStep) : (byte)(2 * _globalTick - (HalfStep ? 1 : 0) - _runningShift);

    /// <summary>F5CE of every world step, between 44C0 and 1E7EA: the screen looks for new messages. A step whose scan sees no message that was stamped later in the same step loses it for the
    /// screen, as in the original, so the place in the step matters. Not raised by 11087 (the time spent on other maps).</summary>
    public event Action? MessageScan;
    /// <summary>44C0 has moved the view (A320) to the cell where the leader of the player died; the scene takes it.</summary>
    public Vector2I? ViewRequest { get; set; }

    /// <summary>EEBB (D401, every world step): when ([19E9] + 0Fh) &amp; 1Fh is zero every message whose time is over leaves its queue. Without it the eight places fill up for good.</summary>
    private void ExpireMessages(int step)
    {
        if (((Tick19E9(step) + 0x0f) & 0x1f) != 0) return;
        for (int p = 0; p < Math.Min(Diplomacy.Count, (int)_participantCount); p++)
            for (int s = 0; s < 8; s++) if (Diplomacy.Queue[p, s].Type != 0xff && Diplomacy.Queue[p, s].Deadline <= WorldTime) Diplomacy.Queue[p, s].Type = 0xff;
    }

    /// <summary>44C0 of a world step: the leader of the player died — the view goes to him (A320), EDD5(0Eh) «Главный герой погиб!» goes to the player's own queue and [1974] is cleared; on a later pass with
    /// [1CAD] = -1 (no rotation of the participants in the port) and the low byte of the update counter [19EA] = 0 the battle is lost: up to 256 updates later.</summary>
    private void CheckLeader()
    {
        // ADAPTER: a map without any leader of the player is run by the checks only (campaign-soak); the original loses it at once ([1974] = 0, 4531). A building may fall to the empty participant 0 there (CC0C).
        if (LeaderAway || LeaderSent != null || NoDefeat || Outcome != "" || _leaderTaken == null && (Hero == SkirmishActor.Nobody || Hero.Alive)) return;   // 11087 runs the world without 44C0 (Skirmish.CatchUp)
        if (AwaitHero()) return;
        if (!_leaderGone)
        {
            _leaderGone = true; ViewRequest = _leaderTaken ?? Hero.Cell; byte me = (byte)Rules.PlayerSlot;
            _diplomacyRules.Send(Diplomacy, 0x0e, me, me, me, 0);
        }
        else if (_globalTick == 0) Outcome = "Поражение — предводитель погиб";
    }

    /// <summary>EDD5 (AL, AH, BL) for a line the player took in a window (ED64, ED93: into his own queue, addressed to <paramref name="other"/>) and for a click on «Обнаружен неизвестный народ!» (F862: the
    /// type 95h into the queue of the people that was met, addressed to the player).</summary>
    public void SendMessage(byte type, byte other, byte owner)
    {
        LogOrder("Message", null, type, other, owner);
        byte me = (byte)Rules.PlayerSlot; if (other >= Diplomacy.Count || owner >= Diplomacy.Count) return;
        Diplomacy.Time = WorldTime;
        _diplomacyRules.Send(Diplomacy, type, other, owner, other, 0);
        if (Rules.OldWars && type == 5 && owner == me && other == 6 && Rules.Fauna) _diplomacyRules.Send(Diplomacy, 5, 7, me, 7, 0);   // as in DeclareWarByOrder
    }
    /// <summary>ED32 / ED93 took a message out of a queue (EE49 and FFh): the player calls his own offer back or answers the one of <paramref name="owner"/>.</summary>
    public void ClearMessage(byte owner, int slot, byte type)
    {
        LogOrder("MessageClear", null, owner, slot, type);
        if (owner < Diplomacy.Count && slot is >= 0 and < 8 && Diplomacy.Queue[owner, slot].Type == type) Diplomacy.Queue[owner, slot].Type = 0xff;
    }

    /// <summary>The records of the participants and what is read of their blocks (+5, +19F1), copied into <paramref name="window"/> before its pass.</summary>
    public void FillMessageWindow(OriginalMessageWindow window)
    {
        SyncParticipants();
        for (int p = 0; p < OriginalMessageWindow.Slots; p++)
        {
            if (p < _participants.Length) _participants[p].CopyTo(window.Participants[p], 0);
            if (p >= _aiBlocks.Length || _aiBlocks[p] is not { } block) continue;
            window.StatsBlocks[OriginalMessageWindow.Stats * p + 5] = block[5];
            block.AsSpan(0x19f1, 4).CopyTo(window.StatsBlocks.AsSpan(OriginalMessageWindow.Stats * p + 0x19f1));
        }
        WriteName(window.Participants[Rules.PlayerSlot], PlayerName);
    }
    /// <summary>The name +A4 of a participant: up to 19 characters of the code page 866 and FFh.</summary>
    private static void WriteName(byte[] participant, string name)
    {
        System.Text.Encoding.RegisterProvider(System.Text.CodePagesEncodingProvider.Instance);
        var bytes = System.Text.Encoding.GetEncoding(866).GetBytes(name.Length > 19 ? name[..19] : name);
        participant.AsSpan(0xa4, 20).Fill(0xff); bytes.CopyTo(participant, 0xa4);
    }
    /// <summary>2EEC..2F4A: the name +A4 (SCN +25h, 20 bytes), the portrait +B8 (SCN +39h) and the name of the settlement +E1 (SCN +5Eh, 20 bytes) of every participant.</summary>
    private void InitializeParticipantNames(ScenarioData scenario)
    {
        foreach (var slot in scenario.Slots.Where(s => s.SlotIndex < _participants.Length))
        {
            var raw = Convert.FromHexString(slot.RawRecordHex); if (raw.Length < 0x72) continue;
            var part = _participants[slot.SlotIndex];
            raw.AsSpan(0x25, 20).CopyTo(part.AsSpan(0xa4)); part[0xb8] = raw[0x39]; raw.AsSpan(0x5e, 20).CopyTo(part.AsSpan(0xe1));
            if (!Rules.OldHermitThings) raw.AsSpan(0x4a, InventorySlots).CopyTo(ItemWorld.Inventory(slot.SlotIndex));   // 2F4E..2F5C: the items, +CD of the participant
        }
    }
    /// <summary>ADAPTER: the purse of the player lies in the port outside his record: +18 metal, +1C wood, +20 gold, +24 free people go into it before the turn of the
    /// participants (the census 1E87A and the tribute 23244 read them); what the vassals have added to it in the turn goes back. Only the difference: a message of the turn may change the purse itself.</summary>
    private void PlayerPurse(bool back)
    {
        int me = Rules.PlayerSlot;
        if (back)
        {
            var r = AiResources(me); var o = _purseOut; if (r == o) return; var n = Resources;
            SetResources(new(unchecked(n.First + r.First - o.First), unchecked(n.Second + r.Second - o.Second), unchecked(n.Third + r.Third - o.Third), unchecked(n.Fourth + r.Fourth - o.Fourth))); return;
        }
        _purseOut = Resources; SetAiResources(me, Resources);
    }
    private ResourceQuad _purseOut;
    /// <summary>D453 for every participant: +28 the load, +2C the support of the farms, +C9..+CC the territory around the buildings (all zero without one).</summary>
    private void StoreCensus()
    {
        var led = GrowingSlots.ToList();
        for (int p = 0; p < _participantCount && p < _participants.Length; p++)
        {
            var t = p == Rules.PlayerSlot ? Population : PopulationOf((byte)p); var record = _participants[p];
            W32(record, 0x28, t.Used); W32(record, 0x2c, t.FarmSupport); (record[0xc9], record[0xca], record[0xcb], record[0xcc]) = (t.Left, t.Top, t.Right, t.Bottom);
            if (AiEnabled && led.Contains(p)) _enemyPopulation[p] = t;
        }
    }
    /// <summary>F0B6 of F09C: the resources of the vassal at his last tribute (+1A28, +1A2C, +1A30) are set from [ECX + 20h/18h/1Ch], but ECX is the count of the loop of EDD5 (8 for a message in the first place),
    /// so the original reads the interrupt vectors at the address 0 (tests/test_vassal_tribute.py): far pointers, larger than any purse. 23244 then takes nothing on the first turn and remembers the purse.
    /// ADAPTER: the state of the machine is not reproduced, the port writes that outcome.</summary>
    internal void StartTribute(byte vassal)
    {
        if (vassal >= _aiBlocks.Length || _aiBlocks[vassal] is not { } block) return;
        W32(block, 0x1a28, uint.MaxValue); W32(block, 0x1a2c, uint.MaxValue); W32(block, 0x1a30, uint.MaxValue);
    }
    /// <summary>F154 after EEFA, the offer of a capitulation: a participant without a territory ([+CB] = 0: D453 found no standing building of it) that is not out of the game (+5) takes everything at once — the
    /// purse, the people, the items that fit and the objects (D1BA: health above DAT +46, neither class 0Fh, which keeps the leader, nor the flags C8024h) — and 23A6E runs with EDX = 0: [giver][0] = the taker, [0][giver] = 0.
    /// Otherwise the offer only waits in the queue for the answer (types 1 and 2). ADAPTER: written over the actors of the battle by the instructions of F154 (the port of the function itself,
    /// <see cref="OriginalUnitActions.F154"/>, runs over flat memory); the objects without an actor (pits, rockfalls, camps, generators) all carry a flag of C8024h, so F1F8 leaves them with the giver as well (docs/pool-without-actors.md).</summary>
    /// <remarks>The purse and the items are lost: 1EAD8 at F172 leaves in EAX 1A35h · taker, the offset of his block, and F181 makes of it the address of his record, so everything is added beside the record of any taker but the
    /// participant 0, whose offset is zero (docs/tribute-surrender.md). ADAPTER: what lies there is not touched. The journals before the version 38 gave it all to the taker (<see cref="SkirmishRules.OldSurrender"/>).</remarks>
    internal void Surrender(byte giver, byte taker)
    {
        if (_participants[taker][0xcb] != 0 || _aiBlocks[taker] is not { } block || block[5] != 0) return;
        ResourceQuad Purse(int p) => p == Rules.PlayerSlot ? Resources : AiResources(p);
        void Put(int p, ResourceQuad r) { if (p == Rules.PlayerSlot) SetResources(r); else SetAiResources(p, r); }
        var a = Purse(giver); var b = Purse(taker);
        bool given = taker == 0 || Rules.OldSurrender;
        if (given) Put(taker, new(unchecked(a.First + b.First), unchecked(a.Second + b.Second), unchecked(a.Third + b.Third), unchecked(a.Fourth + b.Fourth))); Put(giver, new(0, 0, 0, 0));
        Booked?.Invoke(new(LedgerKind.Tribute, giver, -(long)a.First, -(long)a.Second, -(long)a.Third)); if (given) Booked?.Invoke(new(LedgerKind.Tribute, taker, a.First, a.Second, a.Third));
        var from = ItemWorld.Inventory(giver); var to = ItemWorld.Inventory(taker);   // the items stay with the giver too (F1CA..F1F6 never clears them)
        for (int k = 0; k < InventorySlots && given; k++) if (from[k] != 0 && Array.IndexOf(to, (byte)0, 0, InventorySlots) is >= 0 and var free) to[free] = from[k];
        foreach (var actor in Actors.Where(x => x.Alive && x.Record[3] == giver).OrderBy(PoolOrder).ToArray())
        {
            uint flags = BinaryPrimitives.ReadUInt32LittleEndian(actor.Parameters.AsSpan(0x40));
            if ((sbyte)actor.Record[0x19] <= (sbyte)actor.Parameters[0x46] || (flags >> 8 & 0xf) == 0xf || (flags & 0xc8024) != 0) continue;
            HandOver(actor, taker);
        }
        Diplomacy.Relations[giver, 0] = taker; Diplomacy.Relations[0, giver] = 0;
    }
}
