using System.Buffers.Binary;
using Godot;
namespace Northwind;

/// <summary>The mages of the forest (ARMY__03 13 «Руфин» … 21 «Кочет») run their quest script (<see cref="OriginalRufin"/>, ARMY__03.WRK 8EC): they say what they want to the player
/// through the message queue (the dialog window shows it), take the answers and switch the traps off. ADAPTERS in the world below: the creation of
/// the switch object (FS:45) and the reveal of the map (clears the fog of the player). His turn stands in the pass of the pool (<see cref="StepMage"/>).</summary>
public sealed partial class Skirmish
{
    private SkirmishRufinWorld? _rufinWorld;
    public byte[] ItemWorldInventory(int participant) => ItemWorld.Inventory(participant);
    public static bool IsPhantom(SkirmishActor actor) => actor.Source.TemplateFile == "ARMY__03.DAT" && actor.Source.TemplateIndex is 3 or 32;
    /// <summary>A mage or his phantom: the units of the mage's script (the discharge, the vanishing action).</summary>
    public static bool IsMageUnit(SkirmishActor actor) => IsHermit(actor) || IsPhantom(actor) || IsFirstMage(actor);
    /// <summary>The fighting mages of the first mage's script (ARMY__03.WRK 0, <see cref="OriginalMage0"/>): the Mage 0, Farih 22 and Zakir 23 (the horde of Teymur on map 3, slot 4). No quest script.</summary>
    public static bool IsFirstMage(SkirmishActor actor) => actor.Scenery && actor.Source.TemplateFile == "ARMY__03.DAT" && actor.Source.TemplateIndex is 0 or 22 or 23;
    public static bool IsHermit(SkirmishActor actor) => actor.Scenery && actor.Source.TemplateFile == "ARMY__03.DAT" && actor.Source.TemplateIndex is >= 13 and <= 21;

    /// <summary>A mage at war with the player, or a phantom: the player's side of it only (the marks, the checks). The script itself does not ask: 82C3 looks for the enemies of his participant at every eighth update, and at peace there are none.</summary>
    public bool MageFights(SkirmishActor mage) => IsMageUnit(mage) && (IsPhantom(mage) || Diplomacy.AtWar(mage.Record[3], Rules.PlayerSlot));
    public static bool IsHiddenPhantom(SkirmishActor actor) => actor.Source.TemplateFile == "ARMY__03.DAT" && actor.Source.TemplateIndex == 32;

    /// <summary>The flashes of the mages' strikes (ARMY__03 effect type 0, 22h-byte records): 72×72, F0h + 4·heading + stage. They stand in the pool of the effects; in the journals before the version 16 apart from it.</summary>
    public IEnumerable<byte[]> MageFlashes => _looseFlashes.Concat(Stones.Where(r => r[0] == 0 && ArmyFileName(r[1]) == "ARMY__03.DAT"));
    private readonly List<byte[]> _looseFlashes = [];
    private SkirmishSpellWorld? _spellWorld;

    /// <summary>9727 with BL = DAT[70] = 0 for an attacker of army 3: the mage's strike creates the effect type 0 of ARMY__03 (<see cref="OriginalMageSpell"/>); its ending decides between
    /// the blast (type 8, BD0F around the point), fire (ARMY__00 type 13h) and, one time in eight, a summoned phantom.</summary>
    private void MageDischarge(SkirmishActor mage, WorkerImpact impact)
    {
        if (impact.X >= Map.Width * 32 || impact.Y >= Map.Height * 32) return;
        _spellWorld ??= new SkirmishSpellWorld(this); _spellWorld.Attacker = mage; _spellWorld.At = new Vector2(impact.X, impact.Y);
        if (!Rules.OldEffectPass) { Fx.Flash(impact.Army, impact.Layer, impact.X, impact.Y, r => OriginalMageSpell.Create(_spellWorld, r, mage.Record, impact.TargetX, impact.TargetY)); return; }
        var flash = new byte[0x22]; flash[1] = impact.Army; flash[5] = impact.Layer;
        BinaryPrimitives.WriteUInt32LittleEndian(flash.AsSpan(7), impact.X); BinaryPrimitives.WriteUInt32LittleEndian(flash.AsSpan(0xc), impact.Y);
        OriginalMageSpell.Create(_spellWorld, flash, mage.Record, impact.TargetX, impact.TargetY);
        _looseFlashes.Add(flash);
    }
    private void TickMageFlashes()
    {
        foreach (var flash in _looseFlashes) OriginalMageSpell.Step(flash);
        _looseFlashes.RemoveAll(f => f[0] == 0xff);
    }

    private sealed class SkirmishSpellWorld(Skirmish battle) : IMageSpellWorld
    {
        public SkirmishActor Attacker = null!;
        /// <summary>+07/+0C of the flash: A47E plays its sound there, a cell or two before the mage (until 27.12 the sound came from the mage).</summary>
        public Vector2 At;
        public void Effect(byte army, byte type, byte layer, uint x, uint y)   // 9727
        {
            using var source = battle.LegendDamageFrom(Attacker.Id); // C167
            if ((type & 0x80) != 0) { army = 0; type &= 0x7f; }
            if (x >= battle.Map.Width * 32 || y >= battle.Map.Height * 32) return;
            if (army == 0 && type == OriginalBurnRules.Small) { battle.FireWorld.Spawn(0, type, layer, x, y, null); return; }
            if (army == 3 && type == OriginalMageSpell.Blast)
            {
                var blast = new byte[0x22]; blast[1] = army; blast[5] = layer;
                BinaryPrimitives.WriteUInt32LittleEndian(blast.AsSpan(7), x); BinaryPrimitives.WriteUInt32LittleEndian(blast.AsSpan(0xc), y);
                OriginalMageSpell.BlastStep(this, blast, Attacker.Record);
            }
        }
        public void Sound(uint id) { var flash = new byte[0x22]; flash[1] = 3; BinaryPrimitives.WriteUInt32LittleEndian(flash.AsSpan(7), (uint)At.X); BinaryPrimitives.WriteUInt32LittleEndian(flash.AsSpan(0xc), (uint)At.Y); battle.EffectSound(flash, (int)id); }
        public void Blast(byte attack, byte kind, byte planes, byte cellX, byte cellY, byte width, byte height)   // BD0F
        {
            int plane = battle.Occupancy.Width * battle.Occupancy.Height; var struck = new List<SkirmishActor>();
            OriginalCatapultRules.Hit(attack, kind, planes, cellX, cellY, width, height, (byte)battle.Map.Width, (byte)battle.Map.Height,
                (p, cell) => p * plane + cell < battle.Occupancy.Cells.Length ? battle.Occupancy.Cells[p * plane + cell] : 0,
                r => battle.StruckRecord(r, struck), battle.ExtendedReceiver); // C167
            foreach (var victim in struck) if (!victim.Alive) battle.Kill(victim);
        }
        public byte Towards { get; private set; } = 4;
        public (bool Found, byte Layer, uint X, uint Y) FindSpot(byte template, byte army)   // 9064 beside the mage
        {
            var phantom = Convert.FromHexString(battle._templates.Armies["ARMY__03.DAT"].Templates[template].RawRecordHex);
            var spot = OriginalSpotFinder.Find(Attacker.Record, phantom, Attacker.Parameters, battle._terrainCatalog.NextRandomByte, (layer, x, y) =>
            {   // AC63 (OriginalCreationPlacement.Probe): the plane is empty under the footprint and the terrain bears the phantom
                return battle.ExitPlace(phantom, layer, x, y, out _) == 0;   // with the cells the walkers have taken for the step (8114 writes the footprint there at once)
            });
            Towards = (byte)(spot.Direction + 4 & 7);   // ARMY__03.WRK 2EF3..2EFB
            return (spot.Found, spot.Layer, spot.X, spot.Y);
        }
        public byte[]? CreateObject(byte army, byte owner, byte template, byte layer, uint x, uint y)
        { var phantom = battle.SpawnPhantom(owner, template, layer, x, y, Towards); if (phantom != null) battle.Log("Руфин призывает фантома."); return null; }   // A758; the set-up 43E5 is the script's AH = 0
        public void Setup(byte[] created) { }
        public byte Random() => battle._terrainCatalog.NextRandomByte();
        public byte[] Inventory(int owner) => battle.ItemWorld.Inventory(owner);
    }

    // ---- the vanishing of the hurt mage (docs/rufin.md): the continuation of the unit step and the action FS:105
    private sealed class MageDrop(Skirmish battle) : IMageWorld
    { public void DropItems(byte cellX, byte cellY, byte owner) => battle.DropItems(owner, cellX, cellY); }
    private MageDrop? _mageDrop;

    /// <summary>FS:DD (90E9) of a mage: the living one is wounded, healed and draws his random byte by <see cref="TickVitals"/> (the motion 9210 follows in <see cref="OriginalBrainUpdate"/>, nothing stands between them);
    /// a health of 0 or less goes to 95D3, the death, as for any unit.</summary>
    private void MageVitals(SkirmishActor mage)
    {
        _mageTurn = mage.Alive ? mage : null;
        if (mage.Alive) { TickVitals(mage); return; }
        if (StruckDown(mage)) Bury(mage);
        if (mage.Dying) LieDown(mage);
    }
    [ImageDefault] private SkirmishActor? _mageTurn;   // only inside one turn: who came alive to his vitals
    /// <summary>FS:E1 (8227) with the table of the script and the continuation after it. 8227 counts the updates of the dead too, and the continuation runs for them: that is where a dead hermit drops his items (FS:197).</summary>
    private void MageUnitStep(SkirmishActor mage)
    {
        var r = mage.Record;
        if (mage.Alive || !Rules.OldPlayerMaps && _mageTurn == mage) OriginalBrainUpdate(mage); else r[0x2e]++;   // whose last point of health went in 90E9 of this turn still makes its motion
        if (IsPhantom(mage)) { if (mage.Source.TemplateIndex == 3) OriginalPhantom.Continuation(r); return; }   // 28B: his life has run out, +19 = 0; he dies on his next turn. The hidden phantom 32 (2BA7) ends with FS:E1
        _mageDrop ??= new MageDrop(this);
        // the continuation after the FS:E1 table is the hermit's own (verified for all nine, tests/fixtures/mage-cloak.json)
        switch (mage.Source.TemplateIndex)
        {
            case 13 or 14 or 15 or 19 or 21: OriginalMageCloak.Step(_mageDrop, r, OriginalMageCloak.RufinLow, OriginalMageCloak.RufinHigh, true); break;
            case 17: OriginalMageCloak.Step(_mageDrop, r, OriginalMageCloak.RufinLow, OriginalMageCloak.RufinHigh, true, 0x55, 0x1f); break;
            case 16 or 18 or 20: OriginalMageCloak.FlagStep(_mageDrop, r); break;
            default: OriginalMageCloak.Step(_mageDrop, r, OriginalMageCloak.FirstMageLow, OriginalMageCloak.FirstMageHigh, false); break;
        }
    }

    /// <summary>The frame of the vanishing animation while it plays (state 5 of the motion byte), null otherwise.</summary>
    public int? VanishFrame(SkirmishActor mage) => IsMageUnit(mage) && (mage.Record[0x2d] & 15) == 5 ? BinaryPrimitives.ReadUInt16LittleEndian(mage.Record.AsSpan(1)) : null;
    /// <summary>A hidden mage (+32 ≠ 0, visibility mask +20 = 0) is seen and targeted by nobody.</summary>
    public static bool IsHidden(SkirmishActor actor) => IsHermit(actor) && actor.Record[0x20] == 0;
    /// <summary>A mage or a phantom in state 3 (the vanishing action): he plays the frames and does nothing else.</summary>
    public bool IsVanishing(SkirmishActor actor) => IsMageUnit(actor) && ((actor.Record[0x14] & 7) == 3 || (actor.Record[0x2d] & 15) == 5 || (actor.Record[0x2d] >> 4) == 5);

    /// <summary>FS:16F = 11C73 of the hermit for the participant (tests).</summary>
    internal void MageSweep(SkirmishActor mage, byte participant) { _rufinWorld ??= new SkirmishRufinWorld(this); _rufinWorld.Prepare(mage); _rufinWorld.Sweep(participant); }
    /// <summary>FS:163 = 11C1A of the hermit (tests).</summary>
    internal IReadOnlyList<byte[]> HermitLand(SkirmishActor mage) { _rufinWorld ??= new SkirmishRufinWorld(this); _rufinWorld.Prepare(mage); return _rufinWorld.Territory(); }
    internal byte[] AiBlockRaw(int slot) => _aiBlocks[slot];

    /// <summary>AH = 1 of a mage or a phantom at his turn of the pass (42BB), living or dead: the start of his script (ARMY__03.WRK; the quest part of a hermit), FS:DD, FS:E1 with the table of the script, the continuation.</summary>
    internal void StepMage(SkirmishActor mage)
    {
        using var source = LegendDamageFrom(mage.Id); // C167
        if (IsPhantom(mage)) { _phantomWorld ??= new PhantomWorld(this); _phantomWorld.Phantom = mage; OriginalPhantom.Update(_phantomWorld, mage.Record); return; }   // 246, 2BDB
        _rufinWorld ??= new SkirmishRufinWorld(this); _rufinWorld.Prepare(mage);
        switch (mage.Source.TemplateIndex)
        {
            case 14: OriginalOnis.Step(_rufinWorld, mage.Record); break;
            case 15: OriginalIrvil.Step(_rufinWorld, mage.Record); break;
            case 16: OriginalMiron.Step(_rufinWorld, mage.Record); break;
            case 17: OriginalMagus.Step(_rufinWorld, mage.Record); break;
            case 18: OriginalKevin.Step(_rufinWorld, mage.Record); break;
            case 19: OriginalGarik.Step(_rufinWorld, mage.Record); break;
            case 20: OriginalEfil.Step(_rufinWorld, mage.Record); break;
            case 21: OriginalKochet.Step(_rufinWorld, mage.Record); break;
            case 0 or 22 or 23: OriginalMage0.Step(_rufinWorld, mage.Record); break;   // ARMY__03.WRK 0: the redraw, then the standard step (vitals, FS:E1, the cloak 79..C5)
            default: OriginalRufin.Step(_rufinWorld, mage.Record); break;
        }
    }

    /// <summary>The summoning of the discharge (1 in 8 of the strikes): a phantom stands up beside the mage (FS:16B then FS:45).</summary>
    public SkirmishActor? SummonPhantom(SkirmishActor mage)
    {
        _spellWorld ??= new SkirmishSpellWorld(this); _spellWorld.Attacker = mage;
        var spot = _spellWorld.FindSpot(3, mage.Record[0]);
        return spot.Found ? SpawnPhantom(mage.Record[3], 3, spot.Layer, spot.X, spot.Y, _spellWorld.Towards) : null;
    }
    public IReadOnlyList<SkirmishActor> Phantoms => _phantoms;
    private readonly List<SkirmishActor> _phantoms = [];
    private sealed class PhantomWorld(Skirmish battle) : IPhantomWorld
    {
        public SkirmishActor? Phantom;
        public void Appearance(byte direction) => battle.Face(Phantom!, direction);   // FS:4D (AE3A)
        public void Redraw() { }
        public void Vitals() => battle.MageVitals(Phantom!);      // FS:DD
        public void UnitStep() => battle.MageUnitStep(Phantom!);  // FS:E1 and the continuation after its table
        public byte Random() => battle._terrainCatalog.NextRandomByte();
    }
    private PhantomWorld? _phantomWorld;

    /// <summary>The phantoms the scenario itself places (map 1, participant 0: the phantom of Oleg). The loader 2EA0 takes the record as it is and calls no script: the record already holds what AH = 0 writes
    /// (+14 = D8, +20 = FF, +31 = 7F, +32 = FF), so he appears and lives his 7Fh × 8 updates (212..29A).</summary>
    private void InitializePhantoms(ScenarioData scenario, TemplatesData templates)
    {
        foreach (var slot in scenario.Slots) foreach (var obj in slot.Objects)
        {
            if (obj.TemplateFile != "ARMY__03.DAT" || obj.TemplateIndex is not (3 or 32)) continue;
            var template = templates.Armies[obj.TemplateFile].Templates[obj.TemplateIndex]; var parameters = Convert.FromHexString(template.RawRecordHex);
            var phantom = new SkirmishActor { Source = obj, Template = template, Parameters = parameters, Record = Convert.FromHexString(obj.RawRecordHex), Rules = SpecOf(obj.TemplateFile, template, parameters), Team = TeamOfSlot(slot.SlotIndex) };
            phantom.Route.Attach(_routes, phantom.Record);
            Actors.Add(phantom); _phantoms.Add(phantom);
        }
    }

    /// <summary>FS:45 (A758) for the phantom: a new unit of the mage's settlement at the point, then AH = 0 of its script (<see cref="OriginalPhantom"/>).</summary>
    private SkirmishActor? SpawnPhantom(byte owner, byte template, byte layer, uint x, uint y, byte direction = 4)
    {
        if (x >= Map.Width * 32 || y >= Map.Height * 32) return null;
        var cell = new Vector2I((int)(x >> 5), (int)(y >> 5));
        var phantom = NewEconomyActor(template, cell, false, true, 4, "ARMY__03.DAT", Rules.OldAiMaps ? null : owner);   // A758: into the chain of the owner
        var r = phantom.Record; r[3] = owner; r[0x0d] = layer;
        BinaryPrimitives.WriteUInt32LittleEndian(r.AsSpan(4), x); BinaryPrimitives.WriteUInt32LittleEndian(r.AsSpan(8), y);
        _phantomWorld ??= new PhantomWorld(this);
        _phantomWorld.Phantom = phantom; OriginalPhantom.Initialize(_phantomWorld, r, direction);
        phantom.Route.Attach(_routes, r);
        Actors.Add(phantom); _phantoms.Add(phantom);
        Occupancy.WriteFootprint(phantom.Parameters[3], phantom.Parameters[4], r[0x0d], x, y, phantom.Id);
        return phantom;
    }
    /// <summary>The line of a message the player has to answer (or read): the text of the type with the player's name, the answers the type offers, the update at which it fades.</summary>
    public sealed record DialogLine(int Speaker, byte Type, string Text, IReadOnlyList<(byte Type, string Text)> Answers, uint Deadline);
    private readonly Dictionary<(int, byte), int> _dialogVariant = [];

    public DialogLine? CurrentDialog()
    {
        var data = _diplomacyData ??= GameData.Read<OriginalDiplomacyData>("res://data/original_diplomacy.json");
        int player = Rules.PlayerSlot; int bestSpeaker = -1, bestSlot = -1; uint bestTime = 0;
        for (int speaker = 0; speaker < Diplomacy.Count; speaker++)
        {
            if (speaker == player) continue;
            for (int s = 0; s < 8; s++)
            {
                var m = Diplomacy.Queue[speaker, s];
                if (m.Type == 0xff || m.Other != player || m.Type < 33 || m.Type >= data.Types.Count || m.Deadline <= Diplomacy.Time || data.Types[m.Type].Text.Length == 0) continue;
                if (bestSlot < 0 || m.Time >= bestTime) { bestSpeaker = speaker; bestSlot = s; bestTime = m.Time; }   // the latest message is the one on the screen
            }
        }
        if (bestSlot < 0) return null;
        var message = Diplomacy.Queue[bestSpeaker, bestSlot]; var type = data.Types[message.Type];
        var answers = new List<(byte, string)>();
        if (type.Parameters.Count >= 3 && type.Parameters[1] != 0 && type.Parameters[2] != 0)
            foreach (var a in new[] { type.Parameters[1], type.Parameters[2] }) if (a != 0 && a < data.Types.Count) answers.Add(((byte)a, Variant(data.Types[a].Text, 0)));
        return new DialogLine(bestSpeaker, message.Type, Variant(type.Text, (int)(message.Time & 0x7fffffff)).Replace("%n1", PlayerName), answers, message.Deadline);
    }
    private OriginalDiplomacyData? _diplomacyData;
    public string PlayerName { get; set; } = "Олег";
    /// <summary>FS:18B (11CC9) for the armies 0..14h, counted when the table of the campaign changes: only the snapshot 10CA0 changes what it counts (the growth 10BD4 touches the armies above 7CFh alone). The
    /// journal keeps every change, so a loaded battle hears the same answers of the mages.</summary>
    private byte[] _freeRegions = new byte[0x15];
    public void TakeFreeRegions(byte[] regions) =>
        SetFreeRegions(Enumerable.Range(0, _freeRegions.Length).Select(army => OriginalFreeRegions.Count(regions, CampaignState.Columns * CampaignState.Rows, _participantCount, (byte)army)).ToArray());
    internal void SetFreeRegions(byte[] counts)
    {
        if (counts.AsSpan().SequenceEqual(_freeRegions)) return;
        LogOrder("FreeRegions", null, counts.Select(c => (int)c).ToArray()); _freeRegions = counts;
    }

    /// <summary>The first group of the text of a type: [count] variant · variant … (variants end with A0h); the variant by the seed.</summary>
    private static string Variant(string text, int seed)
    {
        if (text.Length == 0) return "";
        int count = Math.Max(1, text[0] & 0x1f);
        var parts = text[1..].Split('\xa0');
        return parts[Math.Abs(seed) % Math.Min(count, parts.Length)].Replace("\r", "\n");
    }

    /// <summary>The player chooses an answer of the dialog: the answer message goes from the player to the speaker (its handler makes the trade).</summary>
    public void AnswerDialog(DialogLine line, byte answerType)
    {
        LogOrder("Answer", null, line.Speaker, line.Type, answerType);
        _diplomacyRules.Send(Diplomacy, answerType, (byte)line.Speaker, (byte)Rules.PlayerSlot, (byte)line.Speaker, 0);
        for (int s = 0; s < 8; s++) if (Diplomacy.Queue[line.Speaker, s].Type == line.Type && Diplomacy.Queue[line.Speaker, s].Other == Rules.PlayerSlot) Diplomacy.Queue[line.Speaker, s].Type = 0xff;
    }

    private sealed class SkirmishRufinWorld(Skirmish battle) : IMironWorld, IMagusWorld, IKochetWorld
    {
        // FS:18B = 11CC9 (ported, OriginalFreeRegions over the campaign table [3E87] of CampaignState: [6C9] = 12 regions, [6C6] = 8 armies); a skirmish outside the campaign has no table: 0
        public byte CountFreeRegions(byte army) => army < battle._freeRegions.Length ? battle._freeRegions[army] : (byte)0;
        public byte[]? NearestUnit(byte[] hermit, uint mask, uint value)   // C439: the nearest living object of the participant in +3 whose template flags & mask = value
        {
            if (!battle.Rules.OldHermits) return battle.NearestOf(hermit, mask, value)?.Record;   // the chain of the participant; of equal distances the later (C4BA)
            var self = battle.Actors.FirstOrDefault(a => ReferenceEquals(a.Record, hermit)); if (self == null) return null;
            return battle.Actors.Where(a => a.Alive && a.Record[3] == hermit[3] && !ReferenceEquals(a, self) && (BinaryPrimitives.ReadUInt32LittleEndian(a.Parameters.AsSpan(0x40)) & mask) == value && (sbyte)a.Record[0x19] > (sbyte)a.Parameters[0x46])
                .OrderBy(a => Math.Max(Math.Abs(a.Position.X - self.Position.X), Math.Abs(a.Position.Y - self.Position.Y))).FirstOrDefault()?.Record;
        }
        public void TakeOver(byte[] unit, byte newOwner)   // FS:193 = D1BA: the object passes to the participant (the copy in the pool chain of the new owner: Skirmish.HandOver)
        {
            if (battle.Actors.FirstOrDefault(a => ReferenceEquals(a.Record, unit)) is not { } actor || unit[3] == newOwner) return;
            if (battle.HandOver(actor, newOwner)) battle.Log("Кочет переманивает бойца.");
        }
        public uint Time => battle.WorldTime;
        public uint Dim4 => (uint)battle.Map.Width * 32; public uint Dim0 => (uint)battle.Map.Height * 32;   // FS:4 = [18E6] = the map width << 5 and FS:0 = [18EA] = the height << 5 (LE:1 3822..383D, 2613..2622)
        public byte Random2() => battle._terrainCatalog.NextSecondaryByte();
        public (bool Found, uint X, uint Y) FreeSpot(byte radius, byte army, byte flag, uint x, uint y)
        {
            var template = Convert.FromHexString(battle._templates.Armies["ARMY__03.DAT"].Templates[3].RawRecordHex);
            var found = OriginalCreationPlacement.Search(battle._terrainCatalog.NextRandomByte, battle._terrainCatalog.NextSecondaryByte, (uint)battle.Map.Width * 32, (uint)battle.Map.Height * 32, template, x, y, (px, py) =>
            {   // AC63 on the plane of the flag
                return battle.ExitPlace(template, flag, px, py, out _) switch { 0 => BuilderProbe.Clear, 2 => BuilderProbe.Blocked, _ => BuilderProbe.Rejected };
            });
            return found;
        }
        public void Occupy(byte[] record) { }   // 43E5: SpawnPhantom registers the footprint itself
        private SkirmishActor _mage = null!;
        private Dictionary<byte[], SkirmishActor> _byRecord = new(ReferenceEqualityComparer.Instance);
        public void Prepare(SkirmishActor mage) { _mage = mage; }
        public DiplomacyState Diplomacy => battle.Diplomacy;
        public int ParticipantCount => battle._participantCount; /* [6C6] */ public byte Tick => (byte)battle._globalTick;
        public bool HasItem(int participant, byte item) => Array.IndexOf(battle.ItemWorld.Inventory(participant), item) >= 0;
        public byte[]? FindObject(int owner, byte army, byte template, int skip)
        {
            return battle.FindChainObject((byte)owner, army, template, (byte)skip);   // FS:14F = 11BE0 over the chain of the owner in the pool
        }
        public void Say(byte message, byte participant, byte speakerOwner) { battle.Diplomacy.Time = battle.WorldTime; battle._diplomacyRules.Send(battle.Diplomacy, message, participant, speakerOwner, participant, 0); }
        public void Reveal(uint x, uint y, uint size)   // 11C3D: 219C3 clips the area (size = DL width, DH height) round the cell, 8197 clears the bit of the player in it
        {
            var area = OriginalTargetRules.Clip((byte)(x >> 5), (byte)(y >> 5), (byte)size, (byte)(size >> 8), (byte)battle.Map.Width, (byte)battle.Map.Height);
            OriginalVisibilityRules.Clear(battle.FogMap, (byte)battle.Map.Width, area.Left, area.Top, (byte)(area.Right - area.Left + 1), (byte)(area.Bottom - area.Top + 1), (byte)battle.Rules.PlayerSlot);
        }
        /// <summary>11C1A, and the head of 11C73: the objects D7B1 finds on the planes in the territory of the participant of the mage, the corners [+63..+66] of its block (1EAD8). Every object, the units too.</summary>
        private IReadOnlyList<uint> Land()
        {
            var ai = battle._aiBlocks[_mage.Record[3]]; byte left = ai?[0x63] ?? 0, top = ai?[0x64] ?? 0, right = ai?[0x65] ?? 0, bottom = ai?[0x66] ?? 0;
            return OriginalTargetRules.Collect(new SearchWorld(battle, _mage.Record[3]), left, top, unchecked((byte)(right - left + 1)), unchecked((byte)(bottom - top + 1)));
        }
        public void Sweep(byte participant)   // FS:16F = 11C73: the objects of the participant in the territory of the mage whose template has the bit 8 of +40 pass to the last participant (D1BA, AL = [6C6] - 1)
        {
            // 11C73 (ported F11C73): the area is the territory of the participant of the mage, the corners [+63..+66] of its block of the statistics (1EAD8); D7B1 lists the occupants of the
            // rectangle (ECX = the corner, EDX = the far corner - the corner + 101h: right - left + 1 by bytes); an object of the participant AL whose template has the bit 8 of +40 passes to
            // the last participant ([6C6] - 1). Before the first census the corners are zero: the area is the cell (0, 0), as in the original (19.12; before: a circle of 20 cells, adapter).
            foreach (uint reference in Land())
            {
                if (battle.Find(reference) is not { } a || a.Record[3] != participant || (BinaryPrimitives.ReadUInt32LittleEndian(a.Parameters.AsSpan(0x40)) & 8) == 0) continue;
                TakeOver(a.Record, (byte)(battle.ParticipantCount - 1));   // AL = [6C6] - 1
            }
        }
        public (bool Found, byte[]? Object) ScanAttacker(byte mode)
        {
            var found = OriginalTargetRules.FindEnemy(_mage.Id, _mage.Record, _mage.Parameters, mode != 0, new SearchWorld(battle, _mage.Record[3]));
            var target = battle.Find(found.Target); return (target != null, target?.Record);
        }
        public (bool Created, byte[]? Object) Create(byte army, byte owner, byte template, byte layer, uint x, uint y)
        {
            if (army == 0 && (template == 1 || template == 0x17 && !battle.Rules.OldHermits)) { var sw = battle.PlaceLoose(owner, army, template, layer, x, y); return (sw != null, sw); }   // FS:45 = A758: the switch of ARMY__00 (WRK 52; 17h of Магус, 1C30: WRK 371) in the chain of the owner
            if (army == 3 && template == 3 && layer == 1) { var phantom = battle.SpawnPhantom(owner, template, layer, x, y); return (phantom != null, phantom?.Record); }   // Miron's phantom
            return (false, null);   // the scripts of the hermits create nothing else
        }
        // FS:18F = 103EC: the switch leaves for the place (CL, CH) of the campaign (Rufin (1, 0), Miron (1, 1), ...: ARMY__03.WRK C31, 17D0) through the record (place, 0x22) of the file
        // of the campaign; it opens the traps of the hermit's army on that map when the map is entered (Skirmish.StepStandingSwitch). A failed send (AL = FFh) is not looked at by the scripts.
        public void Initialize(byte[] record, uint eax, uint ecx) => battle.SendLoose(record, (byte)ecx, (byte)(ecx >> 8), eax, 0);
        public void Remove(byte[] record) => battle.RemoveLoose(record);   // FS:15 = 98CC: the switch leaves the chain of its owner
        public void Redraw() { }
        public IReadOnlyList<byte[]> Territory()
        {
            _byRecord.Clear();
            if (battle.Rules.OldHermitLand) { foreach (var a in battle.Actors.Where(a => a.Alive && a.Structure && a.Position.DistanceTo(_mage.Position) < 20 * 32)) _byRecord[a.Record] = a; }   // before the version 15: a circle of 20 cells, buildings only
            else foreach (uint reference in Land()) if (battle.Find(reference) is { } a) _byRecord[a.Record] = a;
            return _byRecord.Keys.ToList();
        }
        public uint ObjectFlags(byte[] record, out byte threshold)
        {
            threshold = 0; if (!_byRecord.TryGetValue(record, out var a)) return 0;
            threshold = a.Parameters[0x46]; return BinaryPrimitives.ReadUInt32LittleEndian(a.Parameters.AsSpan(0x40));
        }
        public bool IsBuilding(byte[] record, out byte threshold)
        {
            threshold = 0; if (!_byRecord.TryGetValue(record, out var a)) return false;
            threshold = a.Parameters[0x46]; uint flags = BinaryPrimitives.ReadUInt32LittleEndian(a.Parameters.AsSpan(0x40)); return (flags & 8) != 0 && (flags & 0x20) == 0;
        }
        public void StandardVitals() => battle.MageVitals(_mage);        // FS:DD
        public void StandardActions() => battle.MageUnitStep(_mage);     // FS:E1 and the continuation after its table
        public void Voice(ushort id) { }
        public void Appearance(byte army) { }
        public byte Random() => battle._terrainCatalog.NextRandomByte();
    }
}
