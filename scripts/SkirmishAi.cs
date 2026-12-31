using System.Buffers.Binary;
using Godot;
namespace Northwind;

/// <summary>The settlement AI of the original (LE:1 1E7EA, docs/ai.md) driving the enemy settlement of the skirmish.
///
/// Ported and verified parts run as in the original, once per game tick after the object update (LE:1 31D6): census
/// (1E87A, every 32 turns), squad steps (1ED26), squad states (1F078), garrison (209B0), military requests (20DD0), orders (227C7), economy (21E99, 221AE), upkeep (226F1), the turn
/// with its decisions (2323A), the plan executor (23667) and research (23C11). Adapters of the port, not the original:
/// <list type="bullet">
/// <item>Not yet ported steps are skipped: the worker states 9/10 (workers for mines and lumbermills), 21E99/221AE (economy), the
/// nothing of the main loop remains unported.</item>
/// <item>Commands the AI writes into OBE +14 (48h move to +22/+23, 50h/58h attack +1C, 40h stand) are carried out by
/// <see cref="ExecuteAiCommands"/> through the port's movement and attack, as the player's orders are, and replaced by
/// activity codes (0 idle, 1 moving, 2/3 attacking) inferred from what the AI reads back; the original WRK command
/// handlers are not ported.</item>
/// <item>The fog map [18DA] is real (<see cref="OriginalVisibilityRules"/>): it opens around an object when it changes cell
/// (the original: at the end of each step, 72B3) and on placement; patrols 1EBEF go to unseen cells and mine sites 22613
/// need seen ones. Objects keep their scenario visibility FFh.</item>
/// <item>Only the enemy settlement thinks; the player's block is initialised and counted (census) so that the enemy can
/// weigh it, but it gives no orders. Participant records (F5h) are rebuilt from the diplomacy state around each turn.</item>
/// <item>[18E6]/[18EA] (bounds start of B977) are taken as the map size in fixed point; [19E9] (state 6 timer) as FFh.</item>
/// </list></summary>
public sealed partial class Skirmish
{
    /// <summary>The table DS:97A holds 16 participants of F5h bytes (97Ah..18CAh, Codex C38); [6C6] is the number of the map (the first byte of SCN: 9 on map 5, 8 elsewhere).</summary>
    public const int ParticipantCapacity = 16;
    private readonly byte[][] _aiBlocks = new byte[ParticipantCapacity][];
    private readonly byte[][] _participants = Enumerable.Range(0, ParticipantCapacity).Select(_ => new byte[0xf5]).ToArray();
    /// <summary>[6C6], the number of participants of the map.</summary>
    public int ParticipantCount => _participantCount;
    /// <summary>The record F5h of the participant at DS:97A + F5h · index.</summary>
    public ReadOnlySpan<byte> Participant(int index) => _participants[index];
    private readonly uint[] _aiThreat = new uint[16];
    private readonly Dictionary<int, byte[]> _aiTrees = [];
    /// <summary>The AI settlement whose turn runs now (the original keeps it in [ED20]/[ED2C]).</summary>
    private int _aiSlot = 3;
    private byte[] _aiTree => TreeOf(_aiSlot);
    internal byte[] TreeOf(int slot) => _aiTrees.TryGetValue(slot, out var tree) ? tree : [];
    private int _aiTeam => TeamOfSlot(_aiSlot);
    /// <summary>Settlements the AI runs: the enemy and, for observation, the rival.</summary>
    public IReadOnlyList<int> AiSlots => (Rules.RivalSlot >= 0 ? [Rules.EnemySlot, Rules.RivalSlot] : (IEnumerable<int>)[Rules.EnemySlot]).Concat(Rules.HordeSlot >= 0 ? [Rules.HordeSlot] : []).Concat(Enumerable.Range(0, 32).Where(Founded)).ToList();
    /// <summary>Team of the actors of a slot: 0 the player, 1 the enemy, 2 the rival, 3 the horde, 4 the hermits and the beasts, 10 + the slot a settlement founded in a mutiny (SkirmishMutiny).</summary>
    public int TeamOfSlot(int slot) => slot == Rules.PlayerSlot ? 0 : Founded(slot) ? FoundedTeam + slot : slot == Rules.HordeSlot && slot >= 0 ? 3 : Rules.Fauna && IsFaunaSlot(slot) ? 4 : slot == Rules.RivalSlot && slot >= 0 ? 2 : 1;
    public int SlotOfTeam(int team) => team == 0 ? Rules.PlayerSlot : team >= FoundedTeam ? team - FoundedTeam : team == 3 && Rules.HordeSlot >= 0 ? Rules.HordeSlot : team == 4 && Rules.Fauna ? _lastSlot : team == 2 && Rules.RivalSlot >= 0 ? Rules.RivalSlot : Rules.EnemySlot;
    /// <summary>What a settlement's AI knows of its army: the DAT templates, the WRK producer rows, the army byte. The horde (slot 4)
    /// plays ARMY__01, the settlements ARMY__02.</summary>
    private sealed class AiContext
    {
        public byte Army; public byte[][] Templates = [];
        public Dictionary<byte, byte[]> Makes = [];
        /// <summary>The offset of the producer's WRK table (AH = 6), which the state 4 of its script passes to FS:49 too.</summary>
        public readonly Dictionary<byte, int> TableOffsets = [];
        public readonly Dictionary<(byte Producer, byte Made), byte> Intervals = [];
    }
    private readonly Dictionary<int, AiContext> _aiContexts = [];
    /// <summary>The context of a settlement of the army <paramref name="army"/>: its templates and the producers of data/original_producers.json (ARMY__02).</summary>
    private AiContext SettlementContext(byte army, string file)
    {
        var context = new AiContext { Army = army, Templates = _templates.Armies[file].Templates.Select(t => Convert.FromHexString(t.RawRecordHex)).ToArray() };
        using var producers = GameData.Read<System.Text.Json.JsonDocument>("res://data/original_producers.json");
        var root = army == 1 ? producers.RootElement.GetProperty("armies").GetProperty("1") : producers.RootElement;
        foreach (var item in root.GetProperty("producers").EnumerateObject())
        {
            byte producer = byte.Parse(item.Name);
            var makes = item.Value.GetProperty("makes").EnumerateArray().Select(v => (byte)v.GetInt32()).ToArray(); var intervals = item.Value.GetProperty("intervals").EnumerateArray().Select(v => (byte)v.GetInt32()).ToArray();
            context.Makes[producer] = makes; context.TableOffsets[producer] = item.Value.GetProperty("wrk_table_offset").GetInt32();
            for (int i = 0; i < intervals.Length; i++) context.Intervals.TryAdd((producer, makes[i]), intervals[i]);
        }
        return context;
    }
    private AiContext Ctx(int slot) => _aiContexts.TryGetValue(slot, out var c) ? c : _aiContexts.Values.First();
    private byte[][] _aiTemplates => Ctx(_aiSlot).Templates;
    private byte _aiArmy => Ctx(_aiSlot).Army;
    private byte _participantCount;
    private byte[] _aiCharacters = [];
    private OriginalAiSquadStates? _aiStates;
    private OriginalAiMilitary? _aiMilitary;
    private OriginalAiGarrison? _aiGarrison;
    private OriginalAiOrders? _aiOrders;
    private OriginalAiEconomy? _aiEconomy;
    private OriginalAiWorkers? _aiWorkers;
    private Dictionary<byte, byte[]> _aiMakes => Ctx(_aiSlot).Makes;
    private Dictionary<(byte Producer, byte Made), byte> _aiIntervals => Ctx(_aiSlot).Intervals;
    private byte[] _aiFortification = [];
    private byte[] _aiRandom = [];
    private byte _aiRandom3;
    private AiSquadWorld? _aiSquadWorld;
    private AiTurnWorld? _aiTurnWorld;

    /// <summary>When false the enemy keeps the old experimental behaviour (tests that need a passive enemy).</summary>
    public bool AiEnabled { get; set; } = true;
    /// <summary>The enemy's metal, wood, gold and people: participant +18, +1C, +20, +24 (the AI's own accounting).</summary>
    public ResourceQuad EnemyResources { get => AiResources(Rules.EnemySlot); set => SetAiResources(Rules.EnemySlot, value); }
    /// <summary>Metal, wood, gold and people of an AI settlement: participant +18, +1C, +20, +24.</summary>
    public ResourceQuad AiResources(int slot) { var p = _participants[slot]; return new(U32(p, 0x18), U32(p, 0x1c), U32(p, 0x20), U32(p, 0x24)); }
    internal void SetAiResources(int slot, ResourceQuad value)
    { var p = _participants[slot]; W32(p, 0x18, value.First); W32(p, 0x1c, value.Second); W32(p, 0x20, value.Third); W32(p, 0x24, value.Fourth); }
    public ReadOnlySpan<byte> AiBlock(int slot) => _aiBlocks[slot];
    internal byte[] AiBlockForTest(int slot) => _aiBlocks[slot];
    /// <summary>The record of the participant (0F5h bytes, DS:97A + F5h * slot), for the image of the state record.</summary>
    public ReadOnlySpan<byte> ParticipantRecord(int slot) => _participants[slot];
    private static uint U32(byte[] raw, int offset) => BinaryPrimitives.ReadUInt32LittleEndian(raw.AsSpan(offset));
    private static void W32(byte[] raw, int offset, uint value) => BinaryPrimitives.WriteUInt32LittleEndian(raw.AsSpan(offset), value);
    public ReadOnlySpan<byte> EnemyAiBlock => _aiBlocks[Rules.EnemySlot];
    public int EnemySquadCount => _aiBlocks[Rules.EnemySlot][OriginalAiSquads.List];

    private void InitializeAi(ScenarioData scenario, TemplatesData templates)
    {
        var data = GameData.Read<OriginalAiData>("res://data/original_ai.json");
        // Adapter: the enemy of the first map is the team 1; a map without team 1 objects takes the first object that is not the player's (then any), the AI templates are of its army.
        _participantCount = (byte)Math.Min(ParticipantCapacity, scenario.SlotCount);   // 2E46: [6C6] = the first byte of SCN (also on a map without movable objects)
        InitializeParticipantNames(scenario);
        // What does not belong to the AI alone, so a map without settlements (10) needs it too: the angle 6996 of the birds, the third random index, the participants and the development tree of the player.
        _arctangent = Convert.FromHexString(data.ArctangentHex);
        _aiRandom = GameData.Read<OriginalTerrainData>("res://data/original_terrain.json").RandomValues.ToArray();
        foreach (var slot in scenario.Slots.Where(s => s.SlotIndex < ParticipantCapacity))
        {
            var raw = Convert.FromHexString(slot.RawRecordHex);
            _participants[slot.SlotIndex][0] = raw[1];      // 2EEC: his own army, 3 of the neutral slot and 4 of the beasts too (DA7F does not go for things of the own army)
            _participants[slot.SlotIndex][0x16] = raw[0x13];   // character (1E53A takes participant +16 from SCN +13)
        }
        var tech = GameData.Read<OriginalTechData>("res://data/original_tech.json");
        _aiTrees[Rules.PlayerSlot] = tech.Armies[2].Build();   // the player's development tree: what he may build and hire follows what he has built and researched
        if (!Rules.OldWars) _aiCharacters = data.Table();   // 1E53A gives the hermits and the beasts their characters on the map 10 too (InitializeOtherAiBlocks)
        if (Actors.Count == 0 && Rules.OldTurnOrder) return;   // adapter of the old journals: a place without movable objects (the map 10) had no AI to start
        var enemy = Actors.FirstOrDefault(a => a.Team == 1) ?? Actors.FirstOrDefault(a => a.Team != 0) ?? Actors.FirstOrDefault();
        var file = enemy?.Source.TemplateFile ?? "ARMY__02.DAT";
        var armyByte = enemy?.Record[0] ?? 2;
        foreach (int slot in AiSlots) _aiContexts[slot] = new AiContext { Army = armyByte, Templates = templates.Armies[file].Templates.Select(t => Convert.FromHexString(t.RawRecordHex)).ToArray() };
        foreach (int slot in AiSlots) _aiTrees[slot] = tech.Armies[2].Build();
        if (Horde)
        {
            _aiContexts[Rules.HordeSlot] = new AiContext { Army = 1, Templates = templates.Armies[HordeFile].Templates.Select(t => Convert.FromHexString(t.RawRecordHex)).ToArray() };
            _aiTrees[Rules.HordeSlot] = tech.Armies[1].Build();
        }
        _aiSlot = Rules.EnemySlot;
        // The observed rival of the first map mirrors the enemy (adapter): character and starting resources of the enemy's slot; a rival of the scenario keeps its own.
        var enemyRaw = Convert.FromHexString(scenario.Slots.Single(s => s.SlotIndex == Rules.EnemySlot).RawRecordHex);
        if (Rules.RivalSlot >= 0 && !ScenarioRival) _participants[Rules.RivalSlot][0x16] = enemyRaw[0x13];
        SyncParticipants();
        foreach (int slot in AiSlots)
        {
            var start = OriginalResourceRules.ReadScenario(Horde && slot == Rules.HordeSlot || ScenarioRival && slot == Rules.RivalSlot ? Convert.FromHexString(scenario.Slots.Single(x => x.SlotIndex == slot).RawRecordHex) : enemyRaw);
            SetAiResources(slot, new ResourceQuad(start.First * Rules.AiStartBoost, start.Second * Rules.AiStartBoost, start.Third * Rules.AiStartBoost, start.Fourth));   // the multiplier is 1 in a new game (SkirmishRules.AiStartBoost)
        }
        using (var producers = GameData.Read<System.Text.Json.JsonDocument>("res://data/original_producers.json"))
            foreach (var item in producers.RootElement.GetProperty("producers").EnumerateObject())
            {
                byte producer = byte.Parse(item.Name);
                var makes = item.Value.GetProperty("makes").EnumerateArray().Select(v => (byte)v.GetInt32()).ToArray();
                var intervals = item.Value.GetProperty("intervals").EnumerateArray().Select(v => (byte)v.GetInt32()).ToArray();
                foreach (var context in _aiContexts.Values.Where(c => c.Army == armyByte))
                {
                    context.Makes[producer] = makes; context.TableOffsets[producer] = item.Value.GetProperty("wrk_table_offset").GetInt32();
                    for (int i = 0; i < intervals.Length; i++) context.Intervals.TryAdd((producer, makes[i]), intervals[i]);
                }
            }
        if (Horde)
        {
            using var hordeProducers = GameData.Read<System.Text.Json.JsonDocument>("res://data/original_producers.json");
            var context = _aiContexts[Rules.HordeSlot];
            foreach (var item in hordeProducers.RootElement.GetProperty("armies").GetProperty("1").GetProperty("producers").EnumerateObject())
            {
                byte producer = byte.Parse(item.Name);
                var makes = item.Value.GetProperty("makes").EnumerateArray().Select(v => (byte)v.GetInt32()).ToArray();
                var intervals = item.Value.GetProperty("intervals").EnumerateArray().Select(v => (byte)v.GetInt32()).ToArray();
                context.Makes[producer] = makes; context.TableOffsets[producer] = item.Value.GetProperty("wrk_table_offset").GetInt32();
                for (int i = 0; i < intervals.Length; i++) context.Intervals.TryAdd((producer, makes[i]), intervals[i]);
            }
        }
        if (!Rules.OldTurnOrder)
            foreach (var slot in scenario.Slots.Where(x => x.SlotIndex < _participantCount && x.SlotIndex != Rules.PlayerSlot && !AiSlots.Contains(x.SlotIndex)))
            {   // 2EEC and 3396 give every participant his stores and the tree of his army; those without objects on this map think too, until they collapse (232D4)
                SetAiResources(slot.SlotIndex, OriginalResourceRules.ReadScenario(Convert.FromHexString(slot.RawRecordHex)));
                byte army = _participants[slot.SlotIndex][0]; if (army is not (1 or 2)) continue;
                _aiContexts[slot.SlotIndex] = SettlementContext(army, ArmyFileName(army)); _aiTrees[slot.SlotIndex] = tech.Armies[army].Build();
            }
        _aiFortification = data.Fortifications.Count > 0 ? Convert.FromHexString(data.Fortifications[0]) : [];
        // A6AE marks a finished building in the development tree; the buildings standing at the start count as finished
        // (assumption: the scenario load path is not ported).
        foreach (var lab in Actors.Where(a => a.Team != 0 && a.Index02 == 12 && a.Record.Length >= 0x29)) { lab.Record[0x22] = lab.Record[0x23] = 1; lab.Record[0x15] = 0; }   // the laboratory's AH=0
        foreach (var built in Actors.Where(a => a.Structure && a.Team is 0 or 1 or 2 or 3)) OriginalTechRules.Complete(TreeOf(built.Record[3]), 1, (byte)built.Source.TemplateIndex);
        _aiSquadWorld = new AiSquadWorld(this);
        _aiTurnWorld = new AiTurnWorld(this);
        _aiStates = new OriginalAiSquadStates(_aiSquadWorld, Convert.FromHexString(data.ArctangentHex), Convert.FromHexString(data.SquadMessagesHex));
        _aiMilitary = new OriginalAiMilitary(_aiSquadWorld, Convert.FromHexString(data.ArmyClassesHex));
        _aiGarrison = new OriginalAiGarrison(_aiSquadWorld, _aiMilitary, _aiStates);
        _aiOrders = new OriginalAiOrders(_aiSquadWorld, _aiMilitary);
        _aiEconomy = new OriginalAiEconomy(_aiSquadWorld, _aiMilitary);
        _aiWorkers = new OriginalAiWorkers(_aiSquadWorld);
        var characters = _aiCharacters = data.Table();
        if (Rules.OldTurnOrder) foreach (byte p in AiSlots.Prepend(Rules.PlayerSlot).Select(x => (byte)x))
        {
            _aiBlocks[p] = new byte[OriginalAiRules.BlockSize];
            OriginalAiRules.Initialize(_aiBlocks[p], _participants[p], p, (byte)Rules.PlayerSlot, _aiCharacters, AiChain(p), (uint)Map.Width, (uint)Map.Height);
        }
        for (int p = 0; p < _aiBlocks.Length; p++) _aiBlocks[p] ??= new byte[OriginalAiRules.BlockSize];
        TellCharacters();
    }

    /// <summary>The byte +5 of the blocks (the first one of the character record: 1 of the hermits, 2 of the beasts, 0 of the settlements) for the message kernel, which asks it before a war and a peace (F008, F0F3) and
    /// passes over such participants in the reactions of the others (EF72).</summary>
    private void TellCharacters()
    {
        if (Rules.OldWars) return;
        for (int p = 0; p < Diplomacy.Count && p < _aiBlocks.Length; p++) Diplomacy.Dead[p] = _aiBlocks[p] is { } block && block[5] != 0;
    }

    /// <summary>1E53A runs for every participant ([6C6]) once all objects of the map are loaded, not only for the AI's and the player's: the blocks of the mages' and the animals' slots also get
    /// their cell +61/+62 and territory +63..+66 (the sweep 11C73 of the hermits reads it). Called after the scenery and the fauna are loaded (19.12; before: zero blocks).</summary>
    private void InitializeOtherAiBlocks()
    {
        if (_aiCharacters.Length == 0) return;
        for (byte p = 0; p < _participantCount; p++)
        {
            if (Rules.OldTurnOrder && (p == Rules.PlayerSlot || AiSlots.Contains(p))) continue;
            _aiBlocks[p] = new byte[OriginalAiRules.BlockSize];
            OriginalAiRules.Initialize(_aiBlocks[p], _participants[p], p, (byte)Rules.PlayerSlot, _aiCharacters, Rules.OldLesserTurns ? AiChain(p) : PoolChain(p), (uint)Map.Width, (uint)Map.Height);
        }
        TellCharacters();
    }

    /// <summary>The chain of the participant as the AI reads it: its records that 98DB has not taken out of the chain yet (a dead unit leaves it at the end of its death, <see cref="DetachFromPool"/>),
    /// without the units of the improved AI's waves (<see cref="SkirmishActor.Detached"/>). The settlement of the absent player is walked by the addresses of the pool, as in the original; the others still in the order of the
    /// port's list, which differs after a birth in a freed place.</summary>
    internal List<(byte[] Record, byte[] Template)> AiChain(byte participant, bool loyal = false) =>
        (PlayerLed && participant == Rules.PlayerSlot ? PlayerChain.OrderBy(PoolOrder) : Actors.Where(a => a.Record[3] == participant && !a.Detached && !(loyal && a.Turncoat) && a.PoolRecord != PoolDetached)).Select(a => (a.Record, a.Parameters)).ToList();
    /// <summary>The whole chain of the participant in the order of the pool, with the objects the port keeps without an actor (the dens and the generators of the beasts): the garrison 209B0 of the hermits and the beasts draws a random byte for each object it passes and picks its walker by the weights along the chain.</summary>
    private List<(byte[] Record, byte[] Template)> PoolChain(byte participant, bool loyal = false) =>
        [.. Actors.Where(a => a.Record[3] == participant && !a.Detached && !(loyal && a.Turncoat) && a.PoolRecord != PoolDetached).Select(a => (Place: PoolOrder(a), a.Record, Template: a.Parameters))
            .Concat(LooseObjects.Where(o => o.Record[3] == participant).Select(o => (o.Place, o.Record, Template: ArmyTemplate(o.Record[0], o.Record[0xe])))).OrderBy(o => o.Place).Select(o => (o.Record, o.Template))];

    /// <summary>Participant records from the diplomacy state: +12 war mask, +34 message queue, +B9 relations.</summary>
    private void SyncParticipants()
    {
        for (int p = 0; p < Math.Min(ParticipantCapacity, Diplomacy.Count); p++)
        {
            var raw = _participants[p];
            BinaryPrimitives.WriteUInt32LittleEndian(raw.AsSpan(0x12), Diplomacy.Hostile[p]);
            for (int s = 0; s < 8; s++) Diplomacy.Queue[p, s].Encode().CopyTo(raw, 0x34 + s * 14);
            for (int q = 0; q < 16 && 0xb9 + q < raw.Length; q++) raw[0xb9 + q] = Diplomacy.Relations[p, q];
        }
    }

    /// <summary>Back to the diplomacy state: war masks, relations and messages the AI marked as read.</summary>
    private void SyncDiplomacy()
    {
        for (int p = 0; p < Math.Min(ParticipantCapacity, Diplomacy.Count); p++)
        {
            var raw = _participants[p];
            Diplomacy.Hostile[p] = BinaryPrimitives.ReadUInt32LittleEndian(raw.AsSpan(0x12));
            for (int q = 0; q < 16 && 0xb9 + q < raw.Length; q++) Diplomacy.Relations[p, q] = raw[0xb9 + q];
            for (int s = 0; s < 8; s++) if (raw[0x34 + s * 14] == 0xff) Diplomacy.Queue[p, s].Type = 0xff;
        }
    }

    /// <summary>One turn of 1E7EA for the enemy settlement, a census for the player's block.</summary>
    /// <summary>1E7EA runs in every world step, twice per object update: the second pass is the original's turn only (the port's own additions — the camps, the improved strategy and the command adapter — run once per update).</summary>
    private bool _aiSecondPass;
    private void TickAi()
    {
        if (_aiStates == null || _aiMilitary == null) return;
        if (!AiEnabled) { TickPlayerSquads((byte)Rules.PlayerSlot); return; }   // a switch of the tests: the squads of the player still obey him
        Diplomacy.Time = WorldTime;
        SyncParticipants(); PlayerPurse(false);
        byte player = (byte)Rules.PlayerSlot;
        if (!Rules.OldTurnOrder)
        {
            // 1E807..1E877: all [6C8] = [6C6] blocks in the order of their numbers, each with its whole turn. What a participant may do is in the flags of his character (+19E4..+1A34), which every service asks itself.
            for (byte p = 0; p < _participantCount && p < _aiBlocks.Length; p++)
            {
                var before = TurnEnded == null ? [] : RandomIndices.ToArray(); _aiSlot = p;
                if (p != player) TurnOf(p); else if (PlayerLed) LedTurn(p); else PlayerTurn(p);
                TurnEnded?.Invoke(p, before);
            }
            _aiSlot = Rules.EnemySlot; PlayerPurse(true);
            if (ImprovedAi && !_aiSecondPass) foreach (int slot in AiSlots) Prof("ai.improved", () => { StrongSettlement(slot); ImprovedStrategy(slot); });
            return;
        }
        var mine = _aiBlocks[player];
        if (!PlayerLed)
        {
            BinaryPrimitives.WriteUInt32LittleEndian(mine.AsSpan(1), BinaryPrimitives.ReadUInt32LittleEndian(mine.AsSpan(1)) + 1);
            if ((BinaryPrimitives.ReadUInt32LittleEndian(mine.AsSpan(1)) & 0x1f) == 0)
                OriginalAiRules.Census(mine, _participants[player], AiChain(player), (byte)Map.Width, (byte)Map.Height, Rules.OldAbsence ? null : _aiSquadWorld!.Fog);
        }
        if (!PlayerLed && !Rules.OldTaxes) _aiEconomy!.Tax(mine);   // 21E99 collects before the test of +19FF: the player pays his men and gets the tax too
        if (!PlayerLed) TickPlayerSquads(player);   // 1ED26, 1F078; the rest of the turn (209B0..23C11) is closed for the player by the flags +19E4..+1A34 of the character 0
        // 1E7F7 walks all [6C8] = [6C6] blocks (docs/ai.md «Какие участники получают ИИ»): the counter +1 and the census 1E87A every 32 steps run for every participant, also the mages', the animals'
        // and the neutral ones (their strength +19F1 gates the multi-pit wrapper 2B74 and FS:1B7 readers), and so does the rest of the turn that their characters leave open (LesserTurn).
        var led = AiSlots;
        for (byte p = 0; p < _participantCount && p < _aiBlocks.Length; p++)
        {
            if (p == player || led.Contains(p) || _aiBlocks[p] is not { } other) continue;
            BinaryPrimitives.WriteUInt32LittleEndian(other.AsSpan(1), BinaryPrimitives.ReadUInt32LittleEndian(other.AsSpan(1)) + 1);
            if ((BinaryPrimitives.ReadUInt32LittleEndian(other.AsSpan(1)) & 0x1f) == 0)
                OriginalAiRules.Census(other, _participants[p], AiChain(p), (byte)Map.Width, (byte)Map.Height);
            LesserTurn(p, other);
            if (!Rules.OldTaxes) _aiEconomy!.Tax(other);
            OriginalAiTurn.Tribute(_aiTurnWorld!, p);
        }
        _aiSlot = Rules.EnemySlot;
        if (!PlayerLed) OriginalAiTurn.Tribute(_aiTurnWorld!, player);   // 23244 stands before the test of the character: a player who has capitulated pays too

        if (!PlayerLed) foreach (int slot in led) { _aiSlot = slot; TurnOf((byte)slot); }
        else foreach (int slot in led.Append(player).Order())   // the absence (10E19): the player's settlement has the character 1 and its whole turn, in its place of the walk 1E7F7
            { _aiSlot = slot; if (slot == player) LedTurn(player); else TurnOf((byte)slot); }
        _aiSlot = Rules.EnemySlot; PlayerPurse(true);
        if (ImprovedAi && !_aiSecondPass) foreach (int slot in AiSlots) Prof("ai.improved", () => { StrongSettlement(slot); ImprovedStrategy(slot); });
    }

    /// <summary>Per-section timings of the world step (milliseconds, count), filled while <see cref="ProfileOn"/> is set.</summary>
    public Dictionary<string, (double Ms, int Calls)> Profile { get; } = [];
    /// <summary>Longest single call of each profiled section (milliseconds).</summary>
    public Dictionary<string, double> ProfilePeak { get; } = [];
    public bool ProfileOn { get; set; }
    internal long P0() => ProfileOn ? System.Diagnostics.Stopwatch.GetTimestamp() : 0;
    internal void P1(string name, long start)
    {
        if (!ProfileOn) return;
        var old = Profile.GetValueOrDefault(name);
        double took = (System.Diagnostics.Stopwatch.GetTimestamp() - start) * 1000.0 / System.Diagnostics.Stopwatch.Frequency;
        Profile[name] = (old.Ms + took, old.Calls + 1); ProfilePeak[name] = Math.Max(ProfilePeak.GetValueOrDefault(name), took);
    }
    private void Prof(string name, Action work)
    {
        if (!ProfileOn) { work(); return; }
        long t = System.Diagnostics.Stopwatch.GetTimestamp(); work();
        var old = Profile.GetValueOrDefault(name);
        double took = (System.Diagnostics.Stopwatch.GetTimestamp() - t) * 1000.0 / System.Diagnostics.Stopwatch.Frequency;
        Profile[name] = (old.Ms + took, old.Calls + 1); ProfilePeak[name] = Math.Max(ProfilePeak.GetValueOrDefault(name), took);
    }

    /// <summary>The services of 1E7EA between the census and 2323A for a participant that is no settlement: the hermits (character 2, +19E4 = 3: a unit now and then walks to a random cell of their land and the units go for
    /// intruders) and the beasts (character 6, +19E4 = 5: every 2048 turns some walk to a random cell of the map; +1A14 = 2). Their characters close 221AE, 227C7, 23667 and 23C11 (+19FF, +1A15, +1A27, +1A34 = 0) and what follows
    /// the tribute in 2323A. Until 26.12 none of this ran: Мирон stood still, healed at every 256th update and declared his war sooner than in the original (docs/hermit-turn.md).
    /// A participant with an open economy and no settlement of the port (<see cref="AiSlots"/>) still gets the census alone (debt).</summary>
    internal void LesserTurn(byte p, byte[] ai)
    {
        if (Rules.OldLesserTurns || ((ai[0x19ff] | ai[0x1a15] | ai[0x1a27] | ai[0x1a34]) & 1) != 0) return;
        _aiSlot = p; _lesserTurn = true;
        OriginalAiSquadSteps.Tick(ai, _aiSquadWorld!); _aiStates!.Run(ai); _aiGarrison!.Run(ai); _aiMilitary!.Run(ai);
        OriginalAiRules.Upkeep(ai, PoolChain(p)); _lesserTurn = false;
    }
    [ImageDefault] private bool _lesserTurn;
    /// <summary>For the checks (turn-order): the end of the turn of a participant, with [19EB], [19EC] and [19ED] at its start.</summary>
    [ImageDefault] internal Action<byte, byte[]>? TurnEnded;

    /// <summary>The turn of the player on his map: the character 0 closes all but the census, the squads (1ED26, 1F078), the tax 21E99 and the tribute 23244, which stand before the tests of the character.</summary>
    private void PlayerTurn(byte player)
    {
        var mine = _aiBlocks[player];
        W32(mine, 1, U32(mine, 1) + 1);
        if ((U32(mine, 1) & 0x1f) == 0) OriginalAiRules.Census(mine, _participants[player], PoolChain(player), (byte)Map.Width, (byte)Map.Height, _aiSquadWorld!.Fog);
        TickPlayerSquads(player);
        if (!Rules.OldTaxes) _aiEconomy!.Tax(mine);   // 21E99 collects before its test of the character
        OriginalAiTurn.Tribute(_aiTurnWorld!, player);
    }

    /// <summary>1E7EA for one participant (before the version 23: for one AI settlement).</summary>
    private void TurnOf(byte me)
    {
        if (NeighbourAsleep(me)) return;   // NOT the original: the neighbours are off in the survival (docs/remake.md)
        SyncParticipants(); WatchPeace(me); WatchWaves(me); Answer(me);
        var ai = _aiBlocks[me];
        BinaryPrimitives.WriteUInt32LittleEndian(ai.AsSpan(1), BinaryPrimitives.ReadUInt32LittleEndian(ai.AsSpan(1)) + 1);
        var chain = Rules.OldTurnOrder ? AiChain(me) : PoolChain(me);
        if ((BinaryPrimitives.ReadUInt32LittleEndian(ai.AsSpan(1)) & 0x1f) == 0)
            Prof("ai.census", () => OriginalAiRules.Census(ai, _participants[me], chain, (byte)Map.Width, (byte)Map.Height, _aiSquadWorld!.Fog));
        Prof("ai.steps", () => OriginalAiSquadSteps.Tick(ai, _aiSquadWorld!));
        Prof("ai.states", () => _aiStates!.Run(ai));
        Prof("ai.garrison", () => _aiGarrison!.Run(ai, Rules.OldTurnOrder ? null : (ushort)(ai[OriginalAiSquads.List] * 0x101)));
        Prof("ai.military", () => _aiMilitary!.Run(ai));
        Prof("ai.orders", () => _aiOrders!.Run(ai));
        Prof("ai.economy", () => { _aiEconomy!.Plan(ai); _aiEconomy.Execute(ai); });
        Prof("ai.upkeep", () => OriginalAiRules.Upkeep(ai, chain));
        if (OriginalAiTurn.Decide(_aiTurnWorld!, me, 0, (uint)Map.Width, _aiThreat)) _aiEconomy.Construction(ai);   // 23551..23666
        Prof("ai.plans", () => OriginalAiPlans.Execute(_aiTurnWorld!, me, _aiThreat));
        // 23C11 takes ECX = [ED2D] (the participant's record 97Ah + F5h·owner) from 2323A; EDX and EBP at the entry never reach a record:
        // +83B is emptied at the end of each pass, so its only request is 23CBF's, after the registers are set (docs/ai-research-registers.md).
        // The addresses are the port's: 68A0's table of the army as SkirmishActionWorld gives it (the low word of the original's heap address
        // goes into +6/+7 of the order 6Ah, a debt in docs/continuation.md); the tree and the chain reach only EBP's upper word (+A/+B, not read by 227C7).
        var registers = new ResearchRegisters { Ecx = 0x97au + 0xf5u * me };
        OriginalAiResearch.Step(ai, me, _aiArmy, _aiTree, _aiTemplates, chain, _terrainCatalog.NextRandomByte, new ResearchAddresses(0x70000000u + _aiArmy * 0x10000u, 0, 0), ref registers);
        SyncDiplomacy();
        if (!_aiSecondPass) Prof("ai.commands", ExecuteAiCommands);
    }

    /// <summary>Carries out the commands the AI wrote into OBE +14 of the enemy's units (adapter, see the class summary). A
    /// command (bit 40h: 40h stand, 48h move to +22/+23, 50h/58h attack +1C) is replaced by the activity the original's
    /// command handlers leave in +14 — 0 idle, 1 moving, 2/3 attacking — as read by 1EE02 (retarget of idle, moving and
    /// out-of-area attackers) and by the squad census (205FB counts +14 &amp; 7 when bit 40h is clear). Moving ends in 0 on
    /// arrival, attacking when the target is gone.</summary>
    private void ExecuteAiCommands()
    {
        if (FastTick)   // G196: iterate only structures (~20 instead of thousands of units)
        {
            var structs = StaticStructures();
            for (int i = 0, n = structs.Count; i < n; i++)
            {
                var building = structs[i];
                if (building.Team != _aiTeam || !building.Alive || !building.Structure) continue;
                if (building.ConstructionRemaining > 0 && (building.Record[0x14] & 0x80) != 0 && ConstructionScriptKind(building) < 0 && (Rules.OldPlayerMaps || !LineScript(building))) building.Record[0x14] &= 7;
            }
            return;
        }
        foreach (var building in Actors.Where(a => a.Team == _aiTeam && a.Alive && a.Structure).ToArray())
        {
            // A building under construction carries 81h; its WRK script clears the bit 80h on its first update (StepConstructionScript; the buildings without a script keep the adapter of StepConstruction).
            if (building.ConstructionRemaining > 0 && (building.Record[0x14] & 0x80) != 0 && ConstructionScriptKind(building) < 0 && (Rules.OldPlayerMaps || !LineScript(building))) building.Record[0x14] &= 7;
            // the research of the laboratory (CCCB) runs in its WRK script (k 29, state 0: FS:81), StepBuildingScript
            // produce (22F76: +22 = the template, +14 = (+14 & 7) | 60h): the producer's WRK script takes the next action 4 itself (the idle handler answers ZF, C8C9 gives the state 4, FS:49 = A879;
            // StepBuildingScript, AiScriptProducer). The former adapter (state 4 for the producers outside AiScriptProducer, the unit-like scripts k ≥ 20) was reached in no test mode (probe 19.12) and is gone.
            // build (22F82: +22 = the template, +14 = (+14 & 7) | 58h): the building's WRK script takes the next action 3 itself (the idle handler answers ZF, C8C9 gives the state 3); the state 3 of a castle
            // or factory calls FS:51 = AFDB → EnemyBuild, that of the other producers (the horde's tent ARMY__01 D70h and the like) is an empty «xor al,al» (StepBuildingScript, AiScriptBuilder)
        }
        // the units of the AI (workers, soldiers, riders, mages, beasts, siege engines) read the commands in +14 themselves: the original brain (8227 and its handlers); the former adapter loop for units outside the brain is gone (8.12: no unit reached it in any test mode)
    }

    private readonly Dictionary<int, PopulationTotals> _enemyPopulation = [];
    /// <summary>Whose free people D40C counts besides the player's: every participant but the last ([6C6] - 1 of them); before the version 23 the settlements of the port alone.</summary>
    private IEnumerable<int> GrowingSlots => Rules.OldTurnOrder ? AiSlots : Enumerable.Range(0, Math.Max(0, _participantCount - 1)).Where(p => p != Rules.PlayerSlot);
    /// <summary>D3E5 for the AI settlements, in the same world step as the player's (<see cref="TickPopulation"/>): the recount D453 when [19E9] &amp; 1Fh is zero (and once at the start), then
    /// the growth D40C of the free people (participant +24) by the step counter.</summary>
    private void TickEnemyPopulation()
    {
        if (!AiEnabled) return;
        foreach (int slot in GrowingSlots)
        {
            if (_aiBlocks[slot] == null) continue;
            if (!_enemyPopulation.TryGetValue(slot, out var population))
            {
                _enemyPopulation[slot] = population = PopulationOf((byte)slot);
                // D453 keeps participant +28 (load) and +2C (farm support); the AI's census and 21E99 read them.
                var record = _participants[slot];
                W32(record, 0x28, population.Used); W32(record, 0x2c, population.FarmSupport);
            }
            var r = AiResources(slot);
            uint people = OriginalPopulationRules.Grow(WorldTime, r.Fourth, population.Used, population.FarmSupport, population.Limit);
            if (people != r.Fourth) SetAiResources(slot, r with { Fourth = people });
        }
    }

    /// <summary>B1B7..B1DF, the end of the builder AFDB, for the buildings the orders of the player lay: A6AE (kind 1, the template), D453, and with +2C from 28h to 32h A6AE (kind 2, 0). The building is not finished yet; nothing in the
    /// original touches the tree when it is.</summary>
    private void BuildingLaid(SkirmishActor building)
    {
        var tree = TreeOf(building.Record[3]); if (Rules.OldBuildEvents || tree.Length == 0) return;
        if (!building.Smithy) OriginalTechRules.Complete(tree, 1, (byte)building.Source.TemplateIndex);
        RecountPopulation(); StoreCensus();
        if (Population.FarmSupport is >= 0x28 and <= 0x32) OriginalTechRules.Complete(tree, 2, 0);
    }
    /// <summary>A6AE when an enemy building is finished, in the journals older than the version 27: kind 1 «after building template N» in the AI's tree.</summary>
    private void EnemyBuildingFinished(SkirmishActor building)
    {
        var tree = TreeOf(building.Record[3]);
        if (tree.Length > 0) OriginalTechRules.Complete(tree, 1, (byte)building.Source.TemplateIndex);
        if (tree.Length > 0 && BinaryPrimitives.ReadUInt32LittleEndian(_participants[building.Record[3]].AsSpan(0x2c)) is >= 0x28 and <= 0x32) OriginalTechRules.Complete(tree, 2, 0);   // AFDB's end of a build: farms support 28h..32h
    }

    /// <summary>Enemy objects that make something (WRK AH=6 table with rows): castle, barracks, factory, stable…</summary>
    private bool IsEnemyProducer(SkirmishActor actor) =>
        actor.Team != 0 && actor.Structure && !actor.Scenery /* a decoration: the living fir is a structure of the mages' slot, which has no AI context */ && Ctx(actor.Record[3]) is var ctx && actor.Record[0] == ctx.Army   // the tables are by the template of the context's army: the ARMY__02 gate of the horde (ARMY__01) is not its stable 14
        && ctx.Makes.TryGetValue((byte)actor.Source.TemplateIndex, out var makes) && makes.Length > 0;

    /// <summary>An AI producer led by its WRK script: a finished building whose script kind (ARMY__01 k 0, 1, 3, 7, 8; ARMY__02 k 9, 10, 16, 17) has the table of data/original_producers.json
    /// (<see cref="OriginalBuildingScripts.Tables"/>: the table of AH = 6 is the one the state 4 passes to FS:49 in EDX) with rows.</summary>
    internal bool AiScriptProducer(SkirmishActor actor)
    {
        if (actor.Team == 0 || !actor.Structure || actor.Record.Length < 0x29 || actor.ConstructionRemaining > 0 || !IsEnemyProducer(actor)) return false;
        int k = ConstructionScriptKind(actor);
        return k >= 0 && k < OriginalBuildingScripts.Tables.Length && Ctx(actor.Record[3]).TableOffsets.TryGetValue((byte)actor.Source.TemplateIndex, out int at) && at == OriginalBuildingScripts.Tables[k];
    }

    /// <summary>Production interval of the producer's WRK row for the template (data/original_producers.json).</summary>
    private byte EnemyInterval(SkirmishActor producer, byte template) =>
        Ctx(producer.Record[3]).Intervals.TryGetValue(((byte)producer.Source.TemplateIndex, template), out var interval) ? interval : (byte)40;

    /// <summary>FS:51 = AFDB of an AI castle or factory in its state 3 (command 58h of 22F82): build the template +22 of the builder's army on the site +29/+2B
    /// with the ported builder engine (<see cref="OriginalBuilder"/>); +22 is cleared afterwards.</summary>
    internal void EnemyBuild(SkirmishActor builder)
    {
        byte index = builder.Record[0x22];
        // 22F82/B030: the template +22 is an index into the DAT of the builder's own army ([6CEh + 56h·army])
        if (!_templates.Armies.TryGetValue(ArmyFileName(builder.Record[0]), out var army)) { builder.Record[0x22] = 0xff; return; }
        var templates = army.Templates;
        if (index >= templates.Count()) { builder.Record[0x22] = 0xff; return; }
        int slot = builder.Record[3];
        var template = templates[index];
        // C167: cancel a reserved queued footprint before AFDB debits any segment.
        if (LegendTracking && LegendQueuedBuildRefused(builder, Convert.FromHexString(template.RawRecordHex)) || GroundRefused(builder, Convert.FromHexString(template.RawRecordHex)))
        { builder.Record[0x22] = 0xff; builder.Record[0x14] &= 0xf8; return; }
        // The builder engine AFDB (ported): pays per segment, probes, creates the segments and steps along a line (bridges, fences).
        var engine = new OriginalBuilder(_arctangent) { Toggle = _builderToggle };
        // The player's stock is the port's wallet (Resources), not the participant's +18..+24: it is handed over for the payment and taken back, as ProductionWorld does.
        var participant = _participants[slot]; var wallet = Wallet(builder.Team);
        if (builder.Team == 0) { W32(participant, 0x18, wallet.First); W32(participant, 0x1c, wallet.Second); W32(participant, 0x20, wallet.Third); W32(participant, 0x24, wallet.Fourth); }
        var purse = PurseIn(participant); engine.Run(new SkirmishBuilderWorld(this, slot), builder.Record, Convert.FromHexString(template.RawRecordHex), participant); Book(LedgerKind.Build, slot, purse, PurseIn(participant));
        if (builder.Team == 0)
        {
            var now = new ResourceQuad(BinaryPrimitives.ReadUInt32LittleEndian(participant.AsSpan(0x18)), BinaryPrimitives.ReadUInt32LittleEndian(participant.AsSpan(0x1c)),
                BinaryPrimitives.ReadUInt32LittleEndian(participant.AsSpan(0x20)), BinaryPrimitives.ReadUInt32LittleEndian(participant.AsSpan(0x24)));
            if (now != wallet) SetWallet(0, now);
        }
        _builderToggle = engine.Toggle;
        builder.Record[0x22] = 0xff;
    }

    /// <summary>What the next tax and wages will do to the player (21E99, docs/tax.md) with the people and the soldiers he has now: the updates until then, the metal and the wood, the gold.</summary>
    public (int Updates, int Goods, int Gold) NextTax
    {
        get
        {
            if (Rules.OldTaxes || Rules.PlayerSlot >= _aiBlocks.Length || _aiBlocks[Rules.PlayerSlot] is not { } block) return default;
            int steps = 0x2000 - (int)((BinaryPrimitives.ReadUInt32LittleEndian(block.AsSpan(1)) + 0xd) & 0x1fff);
            return ((steps + 1) / 2, TributeNow.Goods, TributeNow.Gold - WagesNow);
        }
    }
    /// <summary>The record of the participant as LE:1 reads it at DS:97A + F5h·owner: the port keeps the player's stores in <see cref="Resources"/> and every inventory in the item world, so
    /// +18..+24 and the 20 slots +CD come from there (a copy: the readers 89F1 and BE2E only read it).</summary>
    /// <summary>The record of a participant for a reader of the war mask +12 alone.</summary>
    private byte[] WarView(byte owner) { var view = new byte[0xf5]; if (owner < Diplomacy.Count) W32(view, 0x12, Diplomacy.Hostile[owner]); return view; }
    internal byte[] ParticipantView(byte owner)
    {
        var view = (byte[])_participants[owner].Clone();
        var wallet = Wallet(TeamOfSlot(owner)); W32(view, 0x18, wallet.First); W32(view, 0x1c, wallet.Second); W32(view, 0x20, wallet.Third); W32(view, 0x24, wallet.Fourth);
        ItemWorld.Inventory(owner).AsSpan(0, InventorySlots).CopyTo(view.AsSpan(0xcd));
        return view;
    }
    /// <summary>22E46 for the participant <paramref name="owner"/> (AL): 223B4 with AL = 1 lists the open templates of the class (ECX mask, EDX value) in the tree of the participant's army
    /// (AH = participant +0); none: ZF = 1 and EDX = the pushed EAX; otherwise 9E41 picks one (AH of rand · count), EAX = DH:template, EDX = EDI = its template (68A0), ZF = 0.</summary>
    internal void Ai22E46(ActionRegs g, Func<uint, uint> templatePointer)
    {
        byte owner = g.Al, army = _participants[owner][0];
        uint saved = (uint)(army << 8) | (byte)(0xf5 * owner);   // 22E4A mov eax, 0F5h; mul bl; mov ah, [eax+97A]: the upper word of EAX is 0
        var templates = Enumerable.Range(0, _templates.Armies[_armyFiles[army]].Templates.Count()).Select(i => ArmyTemplate(army, i)).ToArray();
        uint ecx = g.Ecx, edx = g.Edx;
        var open = OriginalTechRules.Buildable(templates, TreeOf(owner), (uint)(army << 8) | 1, g.Ecx, g.Edx, ref ecx, ref edx);
        g.Ecx = ecx; g.Edx = saved;
        if (open.Count == 0) { g.Eax = (g.Eax & 0xffffff00); g.Zf = true; return; }
        byte template = open[(_terrainCatalog.NextRandomByte() * open.Count) >> 8];   // 22E66 9E41; mul bl; movzx eax, ah
        g.Eax = (uint)(army << 8) | template; g.Edx = g.Edi = templatePointer((uint)(army << 8) | template); g.Zf = false;
    }

    /// <summary>The template the leader founds (ARMY__02.WRK 1197: FS:51 = AFDB with EDX = 6 reads the byte at 1197's return address 11A2 + 6 + 7 = 11AF; tests/test_leader_build.py checks it in the WRK).</summary>
    public const byte LeaderBuildTemplate = 2;
    /// <summary>LE:1 51AC: the template the button of mode 5 previews, [2849] = the byte of the leader's script (the castle, <see cref="LeaderBuildTemplate"/>) of its army.</summary>
    public TemplateEntry? LeaderBuildEntry(SkirmishActor leader) =>
        _templates.Armies.TryGetValue(ArmyFileName(leader.Record[0]), out var army) && LeaderBuildTemplate < army.Templates.Count() ? army.Templates.ElementAt(LeaderBuildTemplate) : null;
    /// <summary>[27F4] of the placement preview of 51AC: 1D685 sets it, then AEA8 runs AF07 (<see cref="OriginalBuildCheck.Allowed"/>) and clears it when the build is refused. AF07 gets AL = [284D] (the WRK byte,
    /// <see cref="LeaderBuildTemplate"/>), AH = [284E] (the leader's army), BL = the owner +3 of [1969] and the point [2841]/[2845]: the cell ×32 plus [27EC]/[27F0] = (DAT[3] / DAT[4] &lt;&lt; 4) &amp; 10h (AE57).
    /// Clear when allowed, otherwise Rejected (AF07 answers only ZF).</summary>
    public ConstructionPlacement ProbeLeaderBuild(SkirmishActor leader, Vector2I cell)
    {
        if (!Inside(cell) || LeaderBuildEntry(leader) is not { } entry) return new(ConstructionPlacementStatus.Rejected);
        var template = Convert.FromHexString(entry.RawRecordHex);
        uint x = (uint)(cell.X << 5) + (uint)((template[3] << 4) & 0x10), y = (uint)(cell.Y << 5) + (uint)((template[4] << 4) & 0x10);
        bool allowed = OriginalBuildCheck.Allowed(new SkirmishBuildCheckWorld(this, leader.Record[3]), template, LeaderBuildTemplate, leader.Record[0], leader.Record[3], x, y);
        return new(allowed ? ConstructionPlacementStatus.Clear : ConstructionPlacementStatus.Rejected);
    }
    /// <summary>LE:1 520B, the click of mode 5 with a valid place ([27F4] != 0, [4] &amp; 8): +32/+33 = the cell of [4F8]/[4FC], +14 = (+14 &amp; 7) | [19C0];
    /// [19C0] = 60h is 61C7's request of slot 4 (40h | 4 &lt;&lt; 3), so the next update runs the leader's state 4 (ARMY__02.WRK 1197, <see cref="LeaderBuild"/>).</summary>
    public bool OrderLeaderBuild(SkirmishActor leader, Vector2I cell)
    {
        LogOrder("OrderLeaderBuild", [leader.Id], cell.X, cell.Y);
        if (Paused || Outcome != "" || !leader.Alive || ProbeLeaderBuild(leader, cell).Status != ConstructionPlacementStatus.Clear) return false;
        leader.Record[0x32] = (byte)cell.X; leader.Record[0x33] = (byte)cell.Y;
        leader.Record[0x14] = (byte)((leader.Record[0x14] & 7) | OriginalBuildingLifecycle.QueueDirectCommand(0, 4));
        return true;
    }

    /// <summary>[0D] of the main view (486D: 48E7..4923) for an object the player points at: <see cref="OriginalOrderCursor.ObjectClass"/> of its DAT[40], owner +3, the player and [1971] (the last slot). The exception of the
    /// flags 20020h is that of the small map alone (4580: 4624..4631), so a chest of a peaceful hermit asks for the war here.</summary>
    public byte PlayerObjectClass(SkirmishActor obj) => OriginalOrderCursor.ObjectClass(System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(obj.Parameters.AsSpan(0x40)) & (Rules.OldWars ? uint.MaxValue : ~0x20020u), obj.Record[3],
        (byte)Rules.PlayerSlot, (byte)_lastSlot, obj.Record[3] != Rules.PlayerSlot && (IsLocalLegend(obj) || Diplomacy.AtWar(Rules.PlayerSlot, obj.Record[3])) /* C167: hostile cursor, unchanged national masks. */);
    /// <summary>LE:1 52A6, the click of mode 6 («Захватить», slot 3) on an object (<see cref="OriginalPointerCommands.ObjectOrder(byte[])"/>): valid when [0D] has bit 10h and (& 3) != 2
    /// (the player's own or an enemy at war, not a peaceful neighbour). The single object [1969] gets +1C = the target and +14 = (+14 &amp; 7) | [19C0]; [19C0] = 58h is 61C7's request of slot 3
    /// (40h | 3 &lt;&lt; 3), so the next update runs the state 3 = 843E, the visit (a siege machine takes the visitor in 8917).</summary>
    public bool OrderCapture(SkirmishActor unit, uint targetId)
    {
        LogOrder("OrderCapture", [unit.Id], (int)targetId);
        if (Paused || Outcome != "" || !unit.Alive || Find(targetId) is not { Alive: true } target || IsHidden(target)) return false;
        byte cl = PlayerObjectClass(target);
        if ((cl & 0x10) == 0 || (cl & 3) == 2) return false;
        System.Buffers.Binary.BinaryPrimitives.WriteUInt32LittleEndian(unit.Record.AsSpan(0x1c), target.Id);
        unit.Record[0x14] = (byte)((unit.Record[0x14] & 7) | OriginalBuildingLifecycle.QueueDirectCommand(0, 3));
        return true;
    }

    /// <summary>ARMY__02.WRK 1197, the state 4 of the leader: FS:51 = AFDB with EDX = 6. A builder without DAT[40] bit 8 takes the WRK branch AFED..B02E: the template is the WRK byte <see cref="LeaderBuildTemplate"/>
    /// of the builder's army, the place the cell +32/+33 (×32, +16 for an odd footprint side), and B069 goes on with the ported builder engine (<see cref="OriginalBuilder.RunAt"/>; the three copies of EAX
    /// the branch pushes under X, Y are the line end, which a castle does not read). With the bit 8 AFDB jumps to B030, the builder's +22 (<see cref="EnemyBuild"/>).</summary>
    internal void LeaderBuild(SkirmishActor builder)
    {
        if ((BinaryPrimitives.ReadUInt32LittleEndian(builder.Parameters.AsSpan(0x40)) & 8) != 0) { EnemyBuild(builder); return; }
        if (!_templates.Armies.TryGetValue(ArmyFileName(builder.Record[0]), out var army) || LeaderBuildTemplate >= army.Templates.Count()) return;
        var template = Convert.FromHexString(army.Templates[LeaderBuildTemplate].RawRecordHex);
        uint x = (uint)(builder.Record[0x32] * 32 + (template[3] & 1) * 16), y = (uint)(builder.Record[0x33] * 32 + (template[4] & 1) * 16);
        uint packed = (uint)(builder.Record[0] << 8) | LeaderBuildTemplate;   // AFF6..AFFC: AL = the byte, AH = the army; the upper word of EAX is what 8227 left (not read for a castle)
        int slot = builder.Record[3];
        var engine = new OriginalBuilder(_arctangent) { Toggle = _builderToggle };
        var participant = _participants[slot]; var wallet = Wallet(builder.Team);
        if (builder.Team == 0) { W32(participant, 0x18, wallet.First); W32(participant, 0x1c, wallet.Second); W32(participant, 0x20, wallet.Third); W32(participant, 0x24, wallet.Fourth); }
        var purse = PurseIn(participant); engine.RunAt(new SkirmishBuilderWorld(this, slot), builder.Record, template, participant, LeaderBuildTemplate, x, y, packed, packed); Book(LedgerKind.Build, slot, purse, PurseIn(participant));
        if (builder.Team == 0)
        {
            var now = new ResourceQuad(BinaryPrimitives.ReadUInt32LittleEndian(participant.AsSpan(0x18)), BinaryPrimitives.ReadUInt32LittleEndian(participant.AsSpan(0x1c)),
                BinaryPrimitives.ReadUInt32LittleEndian(participant.AsSpan(0x20)), BinaryPrimitives.ReadUInt32LittleEndian(participant.AsSpan(0x24)));
            if (now != wallet) SetWallet(0, now);
        }
        _builderToggle = engine.Toggle;
    }

    /// <summary>AA07..AA35: a produced unit counts in its class (DAT[41] &amp; 0Fh) in the settlement's statistics (+1A16 + class); the tenth
    /// of class 8 (militia, knights) completes development event (8, kind 2), the tenth of class 9 (archers, arsonists) event 9.</summary>
    private void CountProduced(SkirmishActor recruit)
    {
        if (recruit.Record[3] >= _aiBlocks.Length || _aiBlocks[recruit.Record[3]] is not { } stats) return;
        stats[0x1a16 + (recruit.Parameters[0x41] & 0xf)]++;
        var tree = TreeOf(recruit.Record[3]);
        if (tree.Length == 0) return;
        if (stats[0x1a1e] == 10) OriginalTechRules.Complete(tree, 2, 8);
        if (stats[0x1a1f] == 10) OriginalTechRules.Complete(tree, 2, 9);
    }

    /// <summary>The port's own AI logic (a choice of the settings) or the original's (default): see <see cref="IAiMilitaryWorld.Improved"/>.</summary>
    public bool ImprovedAi { get; set; } = !DisplaySettings.OriginalAi;
    private byte[] _arctangent = [];
    private readonly OriginalLineNeighbors _lineNeighbors = OriginalLineNeighbors.From(GameData.Read<LineNeighborData>("res://data/line_neighbors.json"));
    private byte _builderToggle = 1;

    /// <summary>The builder's world in the skirmish: AD5F on the occupancy, A758 as a new actor under construction (adapter for
    /// the timing); registration and tree updates happen when the building is finished.</summary>
    /// <summary>The laboratory's research (CCCB): items of the settlement's tree (A716), the random byte 9E41, completion A6AE.</summary>
    private sealed class SkirmishLabWorld(Skirmish battle, byte owner, SkirmishActor lab) : ILabResearchWorld
    {
        public IReadOnlyList<(byte Id, uint Cost)> Researchable(byte owner, byte army)
        {
            var tree = battle.TreeOf(owner);
            return tree.Length == 0 ? [] : OriginalTechRules.Researchable(tree).Select(at => (tree[at + 1], StillToPay(lab, tree[at + 1], BinaryPrimitives.ReadUInt32LittleEndian(tree.AsSpan(at + 7))))).ToList();
        }
        public byte Random() => battle._terrainCatalog.NextRandomByte();
        public void Complete(byte item) { var tree = battle.TreeOf(owner); if (tree.Length > 0) OriginalTechRules.Complete(tree, 0, item); }
    }

    /// <summary>The template of a site the AI looks for: of the army of the order (the horde of map 3 builds of ARMY__01, docs/ai-maps.md); the journals before the version 30 took the one of ARMY__02 with the same number.</summary>
    private byte[] SiteTemplate(byte army, byte template) => Convert.FromHexString(_templates.Armies[Rules.OldAiMaps ? "ARMY__02.DAT" : ArmyFileName(army)].Templates[template].RawRecordHex);

    private sealed class SkirmishBuildCheckWorld(Skirmish battle, int slot) : IBuildCheckWorld
    {
        private readonly SkirmishBuilderWorld _probe = new(battle, slot);
        public BuilderProbe Probe(byte template, byte army, uint x, uint y, out byte[]? blocker) => _probe.Probe(template, army, x, y, out blocker);
        public IEnumerable<(byte[] Record, byte[] Template)> Objects(byte participant) =>
            battle.Actors.Where(a => a.Alive && a.Record[3] == participant && (!battle.Rules.OldAiMaps && a.PoolRecord != PoolDetached || a.Source.TemplateFile == "ARMY__02.DAT")).Select(a => (a.Record, a.Parameters));
        /// <summary>WRK AH=4 of the mine (template 6): ore of type 1 or 2 must lie under the site (FS:59, as the deposit at its completion);
        /// the pit (template 19) asks DE0C for 4 × 4 flat and empty cells (<see cref="PitGround"/>); the other templates answer «allowed» (the entry returns at once, ZF=0).</summary>
        public BuilderProbe CreationProbe(byte template, byte army, byte plane, uint x, uint y) =>
            battle.LegendTracking && battle.LegendBuildRefused(slot, battle.SiteTemplate(army, template)[3], battle.SiteTemplate(army, template)[4], x, y) ? BuilderProbe.Rejected : // C167
            battle is not { OpenDoors: false, WideSites: false, LostSites.Count: 0 } && !battle.GoodGround(battle.SiteTemplate(army, template), slot, new Vector2I((int)(x >> 5), (int)(y >> 5))) ? BuilderProbe.Rejected :
            OriginalCreationPlacement.Probe((byte)battle.Map.Width, (byte)battle.Map.Height, battle.Map.Cells, battle._properties, battle.Occupancy.Cells, Math.Min(plane, (byte)2),
                battle.SiteTemplate(army, template), x, y,
                reference => { var a = battle.FastTick ? battle.FindLiveActor(reference)! : battle.Actors.First(x => x.Id == reference); return (a.Record, a.Parameters); }).Status;   // G196
        public bool Hook(byte template, byte army, uint x, uint y) =>
            army != 2 && !battle.Rules.OldAiMaps || (template == PitTemplate ? battle.PitGround(x, y) : template != 6 || OriginalMineRules.Initialize(battle.Map.Cells, battle.Map.Width, battle.Map.Height, x, y).Remaining > 0);
        public bool Line(byte template, byte army, uint x, uint y) => battle._lineNeighbors.Allowed((byte)battle.Map.Width, (byte)battle.Map.Height,
            (plane, cell) => battle.Occupancy.Cells[plane * battle.Map.Width * battle.Map.Height + cell] is var id and not 0 ? (battle.FastTick ? battle.Find(id) : battle.Actors.FirstOrDefault(a => a.Alive && a.Id == id))?.Record : null,   // G196
            index => battle._aiTemplates[index], template, x, y);
        public bool Explored(byte participant, uint x, uint y)
        {
            int cell = (int)((y >> 5) * battle.Map.Width + (x >> 5));
            return cell < 0 || cell >= battle.FogMap.Length || (battle.FogMap[cell] & (1 << participant)) == 0;
        }
    }

    private sealed class SkirmishBuilderWorld(Skirmish battle, int slot) : IBuilderWorld
    {
        public BuilderProbe Probe(byte template, byte army, uint x, uint y, out byte[]? blocker)
        {
            blocker = null;
            var cell = new Vector2I((int)(x >> 5), (int)(y >> 5));
            if (!battle.Inside(cell)) return BuilderProbe.Rejected;
            // the template +22 is an index into the DAT of the builder's army (22F82, B030)
            var parameters = battle._templates.Armies[battle.ArmyFileName(army)].Templates[template].Construction;
            if (parameters.FootprintWidth == 0) return BuilderProbe.Rejected;
            if (battle.LegendBuildRefused(slot, parameters.FootprintWidth, parameters.FootprintHeight, x, y)) return BuilderProbe.Rejected; // C167
            var result = OriginalConstructionRules.ProbePlacement(battle.Occupancy.Width, battle.Occupancy.Height, battle.Map.Cells, battle._properties, battle.Occupancy.Cells,
                parameters.FootprintWidth, parameters.FootprintHeight, parameters.TerrainMask.ToArray(), x, y);
            if (result.Status == ConstructionPlacementStatus.Rejected) return BuilderProbe.Rejected;
            if (result.Status == ConstructionPlacementStatus.Occupied)
            {
                blocker = (battle.FastTick ? battle.Find(result.BlockingObjectOffset) : battle.Actors.FirstOrDefault(a => a.Alive && a.Id == result.BlockingObjectOffset))?.Record;   // G196
                return blocker == null ? BuilderProbe.Rejected : BuilderProbe.Blocked;
            }
            return battle is { OpenDoors: false, WideSites: false, LostSites.Count: 0 } || battle.GoodGround(battle.ArmyTemplate(army, template), slot, cell) ? BuilderProbe.Clear : BuilderProbe.Rejected;
        }
        public byte[]? Create(byte army, byte owner, byte template, byte variant, uint x, uint y) =>
            battle.EnemyConstruct(template, new Vector2I((int)(x >> 5), (int)(y >> 5)), slot).Record;
        public void Register(byte[] record) { }
        public void Complete(byte template, byte kind) { if (!battle.Rules.OldBuildEvents && battle.TreeOf(slot) is { Length: > 0 } tree) OriginalTechRules.Complete(tree, kind, template); }
        public void Recount(byte[] builder) { if (!battle.Rules.OldBuildEvents) { battle.RecountPopulation(); battle.StoreCensus(); } }
    }

    /// <summary>A new enemy building under construction at the cell (the castle's 58h and 23551's A758, adapter).</summary>
    /// <param name="whole">23551 and 116BA leave the health A758 has given (DAT[45]): only the builder B16A begins with 1, so their castle is finished in its first turn (docs/mutiny.md).</param>
    private SkirmishActor EnemyConstruct(byte index, Vector2I cell, int slot, bool whole = false)
    {
        string file = FileOf(slot);
        var template = _templates.Armies[file].Templates[index];
        var building = NewEconomyActor(index, cell, false, false, TeamOfSlot(slot), file);
        if (!building.Structure)
        {
            // The planner may put a man into +22 of a castle that has already taken the command 58h (22F76 after 22F82, the state 3 still to run): AFDB then makes the man on the site. The port had no walk for such a man and stopped at his first step.
            // Adapter: he comes out whole and at once, as from the door (the original's first turn of such an object has not been traced).
            if (building.Worker) OriginalWorkerDelivery.InitializeEmpty(building.Record, building.Parameters, _terrainCatalog.NextRandomByte()); else InitializeSoldier(building.Record, building.Parameters);
            building.Route.Attach(_routes, building.Record); Actors.Add(building); BookOf(LedgerKind.Made, building);
            Occupancy.WriteFootprint(building.Parameters[3], building.Parameters[4], building.Record[0x0d], (uint)building.Position.X, (uint)building.Position.Y, building.Id); return building;
        }
        // A line template stands in the plane DAT[77] & 3 names (the bridge in plane 0: units walk in plane 1 and cross water on a bridge found below them, 7EAC).
        if ((BinaryPrimitives.ReadUInt32LittleEndian(building.Parameters.AsSpan(0x40)) & 0x80) != 0) building.Record[0x0d] = (byte)(building.Parameters[0x77] & 3);
        building.ConstructionDuration = building.ConstructionRemaining = template.InitialCondition * Math.Max(1, (int)building.Parameters[0x57]) / (double)Rules.TicksPerSecond;
        OriginalBuildingLifecycle.MarkConstruction(building.Record); if (whole) building.Record[0x19] = template.InitialCondition;
        if (ConstructionScriptKind(building) < 0 && (Rules.OldPlayerMaps || !LineScript(building))) building.Record[0x14] &= 7;   // adapter for the buildings without a script: the bit 80h is cleared at once (the scripts clear it on their first update)
        if (building.Record.Length > 0x20) building.Record[0x20] = 0xff;
        if (building.Record.Length >= 0x28 && (building.Index02 != 12 || Rules.OldBuildEvents)) { building.Record.AsSpan(0x22, 5).Fill(0xff); building.Record[0x27] = 0xff; }   // producers' queue; the laboratory has none: +24 is what it has paid
        if (building.Index02 == 12) { building.Record[0x22] = building.Record[0x23] = 1; building.Record[0x15] = 0; }   // the laboratory's AH=0
        if (building.Index02 == 4 && !Rules.OldBuildEvents || file == "ARMY__01.DAT" && index == 13 && !Rules.OldAiMaps) { building.Record[0x23] = 100; building.Record[0x24] = 0; }   // the sawmill, as in BuildMill
        if (building.Index02 != -1 && template.Name == "Шахта" && building.Record.Length >= 0x28)
        {
            var deposit = OriginalMineRules.Initialize(Map.Cells, Map.Width, Map.Height, (uint)building.Position.X, (uint)building.Position.Y);
            building.Record[0x23] = deposit.Type; BinaryPrimitives.WriteUInt32LittleEndian(building.Record.AsSpan(0x24), deposit.Remaining * OreShare);
        }
        Actors.Add(building);
        Occupancy.WriteFootprint(building.Parameters[3], building.Parameters[4], building.Record[0x0d], (uint)building.Position.X, (uint)building.Position.Y, building.Id);
        if (building.Index02 != -1 && (BinaryPrimitives.ReadUInt32LittleEndian(building.Parameters.AsSpan(0x40)) & 0x80) != 0) ReshapeLine(building);   // WRK AH=0 → FS:55
        return building;
    }

    private ConstructionPlacementStatus EnemyPlacement(byte template, Vector2I cell)
    {
        var parameters = _templates.Armies["ARMY__02.DAT"].Templates[template].Construction;
        if (parameters.FootprintWidth == 0) return ConstructionPlacementStatus.Rejected;
        var result = OriginalConstructionRules.ProbePlacement(Occupancy.Width, Occupancy.Height, Map.Cells, _properties, Occupancy.Cells,
            parameters.FootprintWidth, parameters.FootprintHeight, parameters.TerrainMask.ToArray(), (uint)(cell.X * 32 + 16), (uint)(cell.Y * 32 + 16));
        return result.Status;
    }

    /// <summary>Move one unit like <see cref="Move"/> does for the player: the nearest free standing place around the cell.</summary>
    private bool OrderMove(SkirmishActor actor, Vector2I destination, int reach = 5)
    {
        if (!Inside(destination)) return false;
        for (int radius = 0; radius <= reach; radius++)
        for (int y = -radius; y <= radius; y++)
        for (int x = -radius; x <= radius; x++)
        {
            var goal = destination + new Vector2I(x, y);
            if (!Inside(goal) || !CanStand(actor, goal)) continue;
            if (!actor.Stepping && !Plan(actor, goal)) continue;
            actor.Target = 0; actor.Goal = goal; actor.ResumeGoal = null; actor.ReplanTimer = 0;
            if (actor.Stepping) actor.Route.Clear();
            return true;
        }
        return false;
    }

    private sealed class AiSquadWorld(Skirmish battle) : IAiGarrisonWorld, IAiSquadStateWorld, IAiOrdersWorld, IAiEconomyWorld, IAiWorkerWorld
    {
        public (byte X0, byte Y0, byte X1, byte Y1) EnemyArea(byte me, byte enemy) => battle.EnemyArea(me, enemy);
        public void Taxed(byte participant, uint goods, uint gold, uint wages)
        { if (participant == battle.Rules.PlayerSlot && battle.TributeWait > 0) battle.TributeWait--; if (battle.Booked == null) return; battle.Booked(new(LedgerKind.Tax, participant, goods, goods, gold)); if (wages > 0) battle.Booked(new(LedgerKind.Wages, participant, 0, 0, -(long)wages)); }
        public uint Tithe(byte participant, uint gold) => battle.Tithe(participant, gold);
        public uint Goods(byte participant, uint goods, uint gold) => battle.TaxGoods(participant, goods, gold);
        public uint Unpaid(uint mood) => battle.WageMood ? mood + WageMoodStep : 0x2711;
        private SearchWorld _search => new(battle, (byte)battle._aiSlot);   // the settlement whose turn runs
        public IReadOnlyList<(byte[] Record, byte[] Template)> Chain(byte participant) => battle._lesserTurn || !battle.Rules.OldTurnOrder ? battle.PoolChain(participant, true) : battle.AiChain(participant, true);   // the turncoats of the player take no orders of their people
        public (byte[] Record, byte[] Template) Resolve(uint reference) => _search.Resolve(reference);
        // Cells outside the map read memory beyond the grid in the original; here they are empty.
        public uint Occupant(int plane, int cell) => cell >= 0 && cell < battle.Map.Width * battle.Map.Height ? _search.Occupant(plane, cell) : 0;
        public byte MapWidth => (byte)battle.Map.Width;
        public byte MapHeight => (byte)battle.Map.Height;
        public uint HostileMask(byte participant) => participant < battle.Diplomacy.Count ? battle.Diplomacy.Hostile[participant] : 0;
        public (uint X, uint Y) BoundsLimit => ((uint)battle.Map.Width * 32, (uint)battle.Map.Height * 32);
        private readonly OriginalAiFormations _formations = OriginalAiFormations.From(GameData.Read<OriginalAiData>("res://data/original_ai.json"));
        /// <summary>Step 4 (1EF26, ported) with its message A4C2.</summary>
        public bool StepFour(Span<byte> squad, bool started)
        {
            byte x = squad[0x20], y = squad[0x21];
            return _formations.Step(squad, Chain(squad[0]), text => battle.WorkSound(text, x, y), MapWidth, MapHeight);
        }
        /// <summary>1F72C: the squad that draws back (the state 6) counts its time only in the world step with [19E9] = FF, once in 128 updates.</summary>
        public byte Global19E9 => battle.Rules.OldRetreat ? (byte)0xff : battle.Tick19E9(battle._poolStep);
        public byte Random() => battle._terrainCatalog.NextRandomByte();
        public byte Random2() => battle._terrainCatalog.NextSecondaryByte();
        public byte Random3() => battle._aiRandom[battle._aiRandom3++];   // 9E69: third index [19ED] into the same table
        public byte Fog(int cell)
        {
            return cell >= 0 && cell < battle.FogMap.Length ? battle.FogMap[cell] : (byte)0xff;   // the real [18DA]
        }
        public Span<byte> ParticipantRecord(byte participant) => battle._participants[participant];
        public byte TileOre(int cell) => cell >= 0 && cell < battle.Map.Cells.Length ? (byte)(battle.Map.Cells[cell] >> 16) : (byte)0;
        /// <summary>D363 (ported, <see cref="OriginalBuildCheck.SiteAllowed"/>).</summary>
        public bool SiteAllowed(byte template, byte army, byte participant, byte x, byte y) =>
            battle.Inside(new Vector2I(x, y)) && OriginalBuildCheck.SiteAllowed(new SkirmishBuildCheckWorld(battle, participant),
                battle.SiteTemplate(army, template), template, army, participant, x, y);
        public void Send(byte type, byte other, byte owner, byte bh, uint parameter) => battle._aiTurnWorld!.Send(type, other, owner, bh, parameter);
        /// <summary>10AD2 (ported, <see cref="OriginalCreationPlacement"/>): random points in growing squares around the point,
        /// each checked by AC63 on the occupancy planes.</summary>
        public (uint X, uint Y)? FreeSpot(uint templateArmy, byte variant, uint x, uint y)
        {
            long t0 = battle.P0(); try {
            var template = battle._aiTemplates[(byte)templateArmy];
            byte plane = (byte)Math.Min(variant & 3, 2);
            BuilderProbe Probe(uint px, uint py) => OriginalCreationPlacement.Probe((byte)battle.Map.Width, (byte)battle.Map.Height, battle.Map.Cells, battle._properties,
                battle.Occupancy.Cells, plane, template, px, py, reference => _search.Resolve(reference)).Status;
            var result = OriginalCreationPlacement.Search(Random, Random2, (uint)battle.Map.Width * 32, (uint)battle.Map.Height * 32, template, x, y, Probe);
            return result.Found ? (result.X, result.Y) : null;
            } finally { battle.P1("w.freespot", t0); }
        }
        /// <summary>AF07 (ported, <see cref="OriginalBuildCheck"/>): probe, range of a centre building, explored cell. The template's own
        /// check (WRK AH=4) is not ported and allows; the neighbour rule of lines is BC2E (ported).</summary>
        /// <summary>22FE4 (<see cref="OriginalAiOrders.Site"/>): AF07 and one free cell around the footprint; before the version 31 it was AF07 alone (docs/player-maps.md).</summary>
        public bool BuildingSite(uint templateArmy, byte participant, byte x, byte y) => !battle.Rules.OldPlayerMaps
            ? battle._aiOrders!.Site((byte)templateArmy, (byte)(templateArmy >> 8), participant, x, y) :
            battle.Inside(new Vector2I(x, y)) && OriginalBuildCheck.Allowed(new SkirmishBuildCheckWorld(battle, participant),
                battle.SiteTemplate((byte)(templateArmy >> 8), (byte)templateArmy), (byte)templateArmy, battle.Rules.OldAiMaps ? (byte)2 : (byte)(templateArmy >> 8), participant, (uint)(x * 32 + 16), (uint)(y * 32 + 16));
        public byte[]? Create(byte participant, byte army, byte template, byte variant, uint x, uint y) =>
            battle.AiSlots.Contains(participant) || battle.PlayerLed && participant == battle.Rules.PlayerSlot ? battle.EnemyConstruct(template, new Vector2I((int)(x >> 5), (int)(y >> 5)), participant, !battle.Rules.OldMutiny).Record : null;
        public void Register(byte[] record) { }
        /// <summary>A4C2: the squad's message is a sound of WORK.FX at the squad's centre.</summary>
        public void Message(ReadOnlySpan<byte> squad, uint text) => battle.WorkSound(text, squad[0x20], squad[0x21]);
        public byte Army(byte participant) => battle._participants[participant][0];
        public void WorkerState(Span<byte> ai, int at) => battle._aiWorkers!.Run(ai, at);
        public uint TileProperty(int cell) => cell >= 0 && cell < battle.Map.Cells.Length
            ? BinaryPrimitives.ReadUInt32LittleEndian(battle._properties.AsSpan((int)(battle.Map.Cells[cell] & 0xffff) * 8)) : 0;
        public Span<byte> Block(byte participant) => battle._aiBlocks[participant];
        public ReadOnlySpan<byte> Participant(byte participant) => battle._participants[participant];
        public byte ParticipantCount => battle._participantCount;
        /// <summary>The templates of an army request. In the journals older than the version 27 without the siege engines (16, 26), which the original leaves in (docs/build-events.md).</summary>
        public bool Improved => battle.ImprovedAi && battle._aiSlot != battle.Rules.PlayerSlot;   // the settlement of the absent player is led by the original's character 1
        public IReadOnlyList<byte> ArmyFill(byte participant, uint mask, uint value) => Improved || !battle.Rules.OldBuildEvents ? Buildable(participant, mask, value) : Buildable(participant, mask, value).Where(t => t is not (16 or 26)).ToList();
        public IReadOnlyList<byte> Buildable(byte participant, uint mask, uint value) => OriginalTechRules.Buildable(battle.Ctx(participant).Templates, battle.TreeOf(participant), true, mask, value);
        public byte[] Template(byte participant, byte template) => battle.Ctx(participant).Templates[template];
        public uint Reference(byte[] record) { long t = battle.P0(); var id = battle.ActorOfRecord(record)?.Id ?? 0; battle.P1("w.reference", t); return id; }
        public IReadOnlyList<byte> Makes(byte template) => battle._aiMakes.TryGetValue(template, out var m) ? m : [];
        public byte TemplateCount => (byte)battle._aiTemplates.Length;
        /// <summary>AF07 (ported, <see cref="OriginalBuildCheck"/>): the same permission as <see cref="BuildingSite"/>, for the points of the plan (pixels).</summary>
        public bool PlacementAllowed(byte template, byte army, byte participant, uint x, uint y) =>
            battle.Inside(new Vector2I((int)(x >> 5), (int)(y >> 5))) && OriginalBuildCheck.Allowed(new SkirmishBuildCheckWorld(battle, participant),
                battle.SiteTemplate(army, template), template, battle.Rules.OldAiMaps ? (byte)2 : army, participant, x, y);
        public byte TileClass(int cell) => cell >= 0 && cell < battle.Map.Cells.Length ? (byte)(battle._properties[(int)(battle.Map.Cells[cell] & 0xffff) * 8] & 7) : (byte)0;
        public byte[]? Fortification(uint index) => index == 0 && battle._aiFortification.Length > 0 ? battle._aiFortification : null;
        public bool TreeAllows(byte participant, byte template) => OriginalTechRules.Available(battle.TreeOf(participant), template);
    }

    private sealed class AiTurnWorld(Skirmish battle) : IAiTurnWorld
    {
        public void Paid(int from, int to, int resource, uint amount)
        {
            if (battle.Booked == null || amount == 0) return; long metal = resource == 0x18 ? amount : 0, wood = resource == 0x1c ? amount : 0, gold = resource == 0x20 ? amount : 0;
            battle.Booked(new(LedgerKind.Tribute, from, -metal, -wood, -gold)); battle.Booked(new(LedgerKind.Tribute, to, metal, wood, gold));
        }
        private SearchWorld _search => new(battle, (byte)battle._aiSlot);   // the settlement whose turn runs
        public bool Restrained(byte me, byte target) => battle.Restrained(me, target);
        public bool Provoked(byte me, byte target) => battle.Provoked(me, target);
        public bool Resting(byte me, byte target) => battle.Resting(me, target);
        public int Count => battle._participantCount;
        public Span<byte> Block(int participant) => battle._aiBlocks[participant];
        public Span<byte> Participant(int participant) => battle._participants[participant];
        public void Send(byte type, byte other, byte owner, byte bh, uint parameter)
        {
            battle.SyncDiplomacy();   // keep messages the AI already marked as read
            battle._diplomacyRules.Send(battle.Diplomacy, type, other, owner, bh, parameter);
            battle.SyncParticipants();
        }
        public byte MapWidth => _search.MapWidth;
        public byte MapHeight => _search.MapHeight;
        public uint Occupant(int plane, int cell) => _search.Occupant(plane, cell);
        public (byte[] Record, byte[] Template) Resolve(uint reference) => _search.Resolve(reference);
        public uint HostileMask => _search.HostileMask;
        public bool Contact(byte owner) => _search.Contact(owner);
        public byte TerrainClass(ReadOnlySpan<byte> record) => _search.TerrainClass(record);
        public void Contacted(FirstContact contact) => _search.Contacted(contact);
    }
}
