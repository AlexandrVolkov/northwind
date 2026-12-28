using System.Buffers.Binary;

namespace Northwind;

/// <summary>The mutiny of the discontented (LE:1 1188F → 117C5 → 116BA, docs/mutiny.md): the counter +73h of a participant's block grows while he is strong and has nobody left to deal with, or jumps to 2711h when the wages are
/// not paid (<see cref="OriginalAiEconomy.Tax"/>); then half of his stores and a part of his army go over to an empty participant, who founds a castle and is at war with him from then on.</summary>
public sealed partial class Skirmish
{
    /// <summary>The participants (a bit each) whom 116BA has settled though the port had no settlement there at the start (<see cref="AiSlots"/>).</summary>
    [ImageDefault] private uint _foundedSlots;
    private bool Founded(int slot) => slot >= 0 && (_foundedSlots & 1u << slot) != 0;
    /// <summary>The team of a founded settlement: a number of its own, so that its purse and its buildings are not those of the enemy.</summary>
    private const int FoundedTeam = 10;
    /// <summary>For the checks: the rebel and the recipient of a mutiny that has happened.</summary>
    [ImageDefault] internal Action<byte, byte>? Mutinied;

    /// <summary>F000 (<see cref="OriginalDiplomacyRules.WarPenalty"/>): a war takes 2500 off the discontent +73h of the one on whom it is declared, down to 0.</summary>
    private void WarPenalty(byte them)
    {
        if (Rules.OldMutiny || them >= _aiBlocks.Length || _aiBlocks[them] is not { } block) return;
        W32(block, 0x73, (uint)Math.Max(0, (int)U32(block, 0x73) - 2500));
    }

    /// <summary>What a strong participant without neighbours gains in a step of 1188F: 156 in the original.</summary>
    public const uint MoodStep = 0x9c, SlowMoodStep = 8;
    /// <summary>NOT in the original (docs/remake.md, asked for by the user, 27.12), off in the port: the discontent grows by <see cref="SlowMoodStep"/> instead of 156, about twenty times slower, for everybody.</summary>
    [field: ImageDefault] public bool SlowMood { get; private set; }
    /// <summary>The slow discontent from now on. An order of the journal and not a rule, so that it also works in the maps begun before it, and their saves repeat what was played.</summary>
    public void SetSlowMood(bool on) { if (SlowMood == on) return; LogOrder("SlowMood", null, on ? 1 : 0); SlowMood = on; }

    /// <summary>A fifth of the threshold of 10000.</summary>
    public const uint WageMoodStep = 2000;
    /// <summary>NOT in the original (asked for by the user, 28.12), off in the port: wages that were not paid add <see cref="WageMoodStep"/> to the discontent instead of putting it past the threshold at once, for everybody.</summary>
    [field: ImageDefault] public bool WageMood { get; private set; }
    public void SetWageMood(bool on) { if (WageMood == on) return; LogOrder("WageMood", null, on ? 1 : 0); WageMood = on; }

    /// <summary>1188F, the last call of D3E5: only in the steps with [19EA] = 0. The discontent of a participant with the strength +19F1 of 25000 and more grows by 156 when no living settlement (strength over 1999, character byte +5 = 0)
    /// is in contact with him, at war or in the relation 4; above 10000 it breaks out with the chance 1/64.</summary>
    private void Discontent()
    {
        if (Rules.OldMutiny || !AiEnabled || _aiStates == null || _globalTick != 0) return;
        int count = Math.Min(_participantCount, _aiBlocks.Length);
        for (byte p = 0; p < count; p++)
        {
            var block = _aiBlocks[p]; if (p == Rules.PlayerSlot && Cheat(SkirmishCheats.NoMutiny)) { W32(block, 0x73, 0); continue; }
            if (U32(block, 0x19f1) >= 0x61a8 && !Enumerable.Range(0, count).Any(q => U32(_aiBlocks[q], 0x19f1) > 0x7cf && _aiBlocks[q][5] == 0 && Diplomacy.Relations[p, q] is 1 or 2 or 4))
                W32(block, 0x73, U32(block, 0x73) + (SlowMood ? SlowMoodStep : MoodStep));
            if ((int)U32(block, 0x73) <= 0x2710 || (_terrainCatalog.NextRandomByte() & 0x3f) != 0) continue;
            W32(block, 0x73, 0); Mutiny(p);
        }
    }

    /// <summary>The discontent of the player's people (a mutiny may break out above 10000), and whether it grows because his army is strong and he has no living neighbour he has met.</summary>
    public (int Discontent, bool Lonely) PlayerDiscontent
    {
        get
        {
            int p = Rules.PlayerSlot, count = Math.Min(_participantCount, _aiBlocks.Length); if (Rules.OldMutiny || !AiEnabled || _aiStates == null || p < 0 || p >= count || Cheat(SkirmishCheats.NoMutiny)) return default;
            return ((int)U32(_aiBlocks[p], 0x73), U32(_aiBlocks[p], 0x19f1) >= 0x61a8 && !Enumerable.Range(0, count).Any(q => U32(_aiBlocks[q], 0x19f1) > 0x7cf && _aiBlocks[q][5] == 0 && Diplomacy.Relations[p, q] is 1 or 2 or 4));
        }
    }
    internal void SetPlayerDiscontentForTest(uint value) => W32(_aiBlocks[Rules.PlayerSlot], 0x73, value);
    private ResourceQuad StoresOf(int slot) => slot == Rules.PlayerSlot ? Resources : AiResources(slot);
    /// <summary>117C5: half of the four stores and the units of the chain (+0Eh … +9), as long as half of the strength of the army (+19E9) pays for them (DAT[76]), go to the participant of 116BA; EDD5(0Fh) puts the war between the two.
    /// Buildings (DAT[40] bit 8) and the class 0Fh of DAT[41] (the leader) stay.</summary>
    private void Mutiny(byte rebel)
    {
        if (FoundSettlement(5) is not { } recipient) return;
        var mine = StoresOf(rebel); var half = new ResourceQuad(mine.First >> 1, mine.Second >> 1, mine.Third >> 1, mine.Fourth >> 1); var theirs = StoresOf(recipient);
        if (rebel == Rules.PlayerSlot) SetResources(half); else SetAiResources(rebel, half);
        SetAiResources(recipient, new ResourceQuad(theirs.First + half.First, theirs.Second + half.Second, theirs.Third + half.Third, theirs.Fourth + half.Fourth));
        Booked?.Invoke(new(LedgerKind.MutinyBegins, rebel, half.First, half.Second, half.Third, null, recipient));
        uint budget = U32(_aiBlocks[rebel], 0x19e9) >> 1;
        SyncObjectPool();
        var actors = Actors.Where(a => a.Record[3] == rebel && a.PoolRecord >= 0).GroupBy(a => a.PoolRecord).ToDictionary(g => g.Key, g => g.First()); uint start = ObjectPool.Hint(rebel);
        foreach (int place in ObjectPool.Chain(rebel).Where(o => o >= start).ToArray())
        {
            var actor = actors.GetValueOrDefault(place); var record = ObjectPool.Record(place, 0x0f);
            var template = actor != null ? actor.Parameters : ArmyTemplate(record[0], record[0x0e]); uint flags = U32(template, 0x40);
            if ((flags & 8) != 0 || (flags >> 8 & 0x0f) == 0x0f) continue;
            if (budget < template[0x76]) break;
            budget -= template[0x76];
            if (actor != null) HandOver(actor, recipient);   // a record without an actor (what a hand-over has left behind, for a moment) only costs its price: ADAPTER
        }
        _diplomacyRules.Send(Diplomacy, 0x0f, rebel, recipient, 0, 0); SyncParticipants();
        Booked?.Invoke(new(LedgerKind.MutinyEnds, rebel, 0, 0, 0, null, recipient)); Mutinied?.Invoke(rebel, recipient);
    }

    /// <summary>116BA: the first participant from the number 3 on with the strength +19F1 of at most 1999 takes the character <paramref name="character"/>, 1000 of each store, 50 people and the strength 2000, and begins a castle of his army at a
    /// random place of the map. Null when the army has no castle (the beasts) or no place is found: the discontent is spent all the same.</summary>
    private byte? FoundSettlement(byte character)
    {
        int found = Enumerable.Range(3, Math.Max(0, Math.Min(_participantCount, _aiBlocks.Length) - 3)).FirstOrDefault(p => U32(_aiBlocks[p], 0x19f1) <= 0x7cf, -1);
        if (found < 0) return null;   // the original looks one block further than the last; the beasts have no strength, so it never gets there
        byte slot = (byte)found; if (TreeOf(slot).Length == 0 || _participants[slot][0] is not (1 or 2)) return null;   // 22E46: ZF = 1 without a random byte
        var g = new ActionRegs { Eax = slot, Ecx = 0xf08, Edx = 0x508 }; Ai22E46(g, _ => 0);
        if (g.Zf) return null;
        byte index = g.Al, army = g.Ah; var template = ArmyTemplate(army, index); byte plane = (byte)(template[0x77] & 3);
        uint x = (uint)(_terrainCatalog.NextRandomByte() * Map.Width >> 8) << 5, y = (uint)(_terrainCatalog.NextSecondaryByte() * Map.Height >> 8) << 5;
        var (free, px, py) = OriginalCreationPlacement.Search(_terrainCatalog.NextRandomByte, _terrainCatalog.NextSecondaryByte, (uint)Map.Width * 32, (uint)Map.Height * 32, template, x, y,
            (cx, cy) => ExitPlace(template, plane, cx, cy, out _) switch { 0 => BuilderProbe.Clear, 2 => BuilderProbe.Blocked, _ => BuilderProbe.Rejected });
        if (!free) return null;
        if (!AiSlots.Contains(slot))
        {
            _foundedSlots |= 1u << slot;
            foreach (var actor in Actors.Where(a => a.Record[3] == slot && !a.Scenery && a.Team == 1)) actor.Team = TeamOfSlot(slot);
        }
        var castle = EnemyConstruct(index, new Godot.Vector2I((int)(px >> 5), (int)(py >> 5)), slot, true); castle.Record[0x14] = 0x81; castle.Record[0x1a] = 1;
        OriginalAiRules.SetCharacter(_aiBlocks[slot], _participants[slot], character, _aiCharacters); TellCharacters();
        W32(_aiBlocks[slot], 0x19f1, 0x7d0); SetAiResources(slot, new ResourceQuad(1000, 1000, 1000, 50));
        return slot;
    }
}
