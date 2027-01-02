using System.Buffers.Binary;
using Godot;
namespace Northwind;

public sealed class SkirmishRules
{
    public int PlayerSlot { get; set; }
    public int EnemySlot { get; set; } = 3;
    /// <summary>A second AI settlement for observation: its slot (−1 none). It is a copy of the enemy settlement shifted by
    /// <see cref="RivalShiftX"/> cells and at war with it from the start (adapter, not a scenario of the original).</summary>
    public int RivalSlot { get; set; } = -1;
    /// <summary>The horde of Teymur (slot 4, ARMY__01; docs/horde.md): -1 off.</summary>
    public int HordeSlot { get; set; } = -1;
    /// <summary>The wolves and bears of slots 6 and 7 (docs/fauna.md); off by default.</summary>
    public bool Fauna { get; set; }
    /// <summary>The test mode of the campaign (an exception the user asked for, 20.12; docs/test-mode.md, not the original): the player's stores and free people stay at
    /// <see cref="Skirmish.TestStores"/>/<see cref="Skirmish.TestPeople"/>, the leader gets his full condition back every update, and the port's own skirmish victory does not stop the world.</summary>
    public bool TestMode { get; set; }
    /// <summary>Not the original, off in the port (<c>SkirmishExtraRules.cs</c>): a fallen leader of the player comes back at his nearest castle, on this map or on another one.</summary>
    public bool HeroReturns { get; set; }
    /// <summary>Not the original, off in the port (<c>SkirmishExtraRules.cs</c>): the buildings of the player are repaired by themselves, each of them until it is told not to.</summary>
    public bool AutoRepair { get; set; }
    /// <summary>Not the original, off in the port (<c>SkirmishTowerKinds.cs</c>): towers with a catapult, a ballista or a scout on the top.</summary>
    public bool TowerKinds { get; set; }
    /// <summary>Not the original, off in the port (<c>SkirmishWounded.cs</c>): the dying men of the player run to his nearest castle and recover there, not to a random cell until they fall.</summary>
    public bool WoundedHome { get; set; }
    /// <summary>Not the original, off in the port: the axe of a worker does not strike his own people. In the original a wood-cutter called away in the middle of a swing finishes it, and the blow kills the man who stands at the aim.</summary>
    public bool CarefulAxes { get; set; }
    /// <summary>NOT in the original (docs/remake.md, asked for by the user, 27.12): the workers cut the bushes that stand in the way of a building (<see cref="Skirmish.Bush"/>).</summary>
    public bool ClearBushes { get; set; }
    /// <summary>NOT in the original (docs/remake.md, asked for by the user, 27.12): buildings may stand as far from any finished building as from the castle (<see cref="Skirmish.ReachCentres"/>).</summary>
    public bool GrowingReach { get; set; }
    /// <summary>NOT in the original (docs/remake.md, chosen by the user, 27.12): units ordered to walk together keep the pace of the slowest of them.</summary>
    public bool PaceTogether { get; set; }
    /// <summary>NOT in the original (docs/remake.md, chosen by the user, 27.12): the order to withdraw, on which a man does not turn round to fight (<see cref="Skirmish.Retreat"/>).</summary>
    public bool Retreats { get; set; }
    /// <summary>NOT in the original (docs/remake.md, asked for by the user, 27.12): the tribute out of turn (<see cref="Skirmish.CollectTribute"/>).</summary>
    public bool ExtraTribute { get; set; }
    /// <summary>NOT in the original (docs/remake.md, chosen by the user, 27.12): ore and wood for gold and back (<see cref="Skirmish.Trade"/>).</summary>
    public bool Trades { get; set; }
    /// <summary>NOT in the original (docs/remake.md, chosen by the user, 27.12): the player chooses what his laboratory researches; what was paid for another item stays paid.</summary>
    public bool ChooseResearch { get; set; }
    /// <summary>Not the original, off in the port (<c>SkirmishSmithy.cs</c>): the smithy and the upgrades of the troops.</summary>
    public bool Smithy { get; set; }
    /// <summary>Not the original, off in the port (<c>SkirmishGrades.cs</c>): the three levels of the buildings.</summary>
    public bool Grades { get; set; }
    /// <summary>Not the original, off in the port (<c>SkirmishSkills.cs</c>): the skills of the troops.</summary>
    public bool Skills { get; set; }
    /// <summary>Not the original, off in the port (<c>SkirmishGifts.cs</c>): the leader chooses a skill.</summary>
    public bool HeroSkills { get; set; }
    /// <summary>Not the original, off in the port, which has no such cheat in its game: an order cancelled while the units are free gives nothing back. Off in the saves made before it.</summary>
    public bool FreeOrdersReturnNothing { get; set; }
    /// <summary>Not the original, off in the port (<c>SkirmishBribe.cs</c>): the player may bribe the warriors of other peoples.</summary>
    public bool Bribes { get; set; }
    /// <summary>Not the original, 0 in the port (docs/remake.md, «Баланс»): the set of the numbers of the smithy, the towers, the bribes and the skills. 0: the first ones, for the saves made with them; 1: those the user has accepted (27.12). Other numbers: a new value.</summary>
    public int Balance { get; set; }
    /// <summary>Not the original, 0 in the port (<c>SkirmishStrongAi.cs</c>): how strong the settlements of the AI are, 1 on the first map of the leader and one more on every next one, 10 at the most.</summary>
    public int AiLevel { get; set; }
    /// <summary>Multipliers of the starting metal, wood and gold of the player and of the AI settlements. The game leaves them at 1, the stores of the scenario (2F03..2F1B; user decision 22.12); 20 and 10 come only from
    /// the rules kept in a save made before that, so that its journal is played on the stores it was made with, and from the checks that need rich sides.</summary>
    public uint PlayerStartBoost { get; set; } = 1;
    public uint AiStartBoost { get; set; } = 1;
    /// <summary>Not the original, off in the port (asked for by the user, 28.12): on the first map of his campaign the player has the stores of Илья, 10000 metal and wood, 20000 gold and 50 free people. Off in the saves made before it.</summary>
    public bool RichStart { get; set; }
    /// <summary>The pit traps of slot 6 (docs/campaign-items.md); off by default.</summary>
    public bool Pits { get; set; }
    public int RivalShiftX { get; set; } = 44;
    /// <summary>The map is loaded as the port did before 25.12 (saves of a version before 10; their journals were made in such a world): the buildings of the scenario have left their state 1 before the first update, the stone walls draw a
    /// random byte, the loading makes no step of the wind (260E) and the sounds of 11087 are raised. Off: as the original (docs/arrival-random.md, «Загрузка»).</summary>
    public bool OldLoad { get; set; }
    /// <summary>A journal older than the version 11: an order to serve a foreign mine did nothing, a mine that changed hands turned its workers away while their squad kept it as its object, and a worker with ore looked for a castle of his team, not of his participant.</summary>
    public bool OldOwners { get; set; }
    /// <summary>A journal older than the version 12: every new unit looks north (<see cref="Skirmish.Face"/>).</summary>
    public bool NorthRecruits { get; set; }
    /// <summary>A journal older than the version 13: the second switch of Магус is not made, and the men Кочет lures away go in the order of the port, their leader without a defeat.</summary>
    public bool OldHermits { get; set; }
    /// <summary>A journal older than the version 14: an object that changes hands leaves no old record behind (<see cref="Skirmish.OldRecords"/>), its script goes on with the copy, and a building of the player taken by an enemy put the enemy's stores in the place of his own.</summary>
    public bool OldHandOver { get; set; }
    /// <summary>A journal older than the version 15: a unit without health goes to its death at once, without the head of its script: a loaded carrier fell with the frames of the load, an empty siege machine at half the speed (<see cref="Skirmish.DeathHead"/>).</summary>
    public bool OldDeathTurn { get; set; }
    /// <summary>A journal older than the version 15: a hermit takes for his land a circle of 20 cells and looks at the buildings alone (FS:163 = 11C1A takes the territory of his participant, and Магус and Гарик mind the units too).</summary>
    public bool OldHermitLand { get; set; }
    /// <summary>A journal older than the version 16: the help of the flow (docs/flow.md) sends a hovering raven of the player away from a building and takes it for the unit that blocks an exit.</summary>
    public bool OldBirdFlow { get; set; }
    /// <summary>A journal older than the version 16: a shot or a blow whose target died during the swing is not made (945C asks nobody: the arrow flies to the point taken at the start of the swing).</summary>
    public bool OldLostShot { get; set; }
    /// <summary>A journal older than the version 16: the wolves, the bears and the phantom 32 at rest enter 82C3 with the request bit of the step in BL. In the original their own code has changed BL by then (FS:129, D895, FS:71).</summary>
    public bool OldBeastState { get; set; }
    /// <summary>A journal older than the version 16: a new unit loses the bit 80h of +14 after the vitals 90E9, so the one that dies in its first turn keeps it.</summary>
    public bool OldFirstTurn { get; set; }
    /// <summary>A journal older than the version 16: the scripts of the effects and of the things on the ground read the counter of the world steps [19E9] in place of fs:[10], and the flash of a mage stands outside the pool of the effects.</summary>
    public bool OldEffectPass { get; set; }
    /// <summary>A journal older than the version 16: an open pit trap does not take the cells of the walkers, they walk over it.</summary>
    public bool OldPits { get; set; }
    /// <summary>A journal older than the version 17: a unit of the player whose search leads it round and round goes on so, as in the original (docs/route-circles.md).</summary>
    public bool OldCircles { get; set; }
    /// <summary>A journal older than the version 18: the hermits and the beasts count as settlements when a war is declared on them (F000 in place of F057), the war on the participant 6 is declared to the participant 7 too, and a
    /// chest or a jug of a peaceful hermit is struck without the question about the war (docs/war-declarations.md).</summary>
    public bool OldWars { get; set; }
    /// <summary>A journal older than the version 19: the distance between the pool and the tables of the armies counts as 0 for the voice of an object at rest (<see cref="Skirmish.VoicePhase"/>), so it draws its random byte in other updates.</summary>
    public bool OldVoice { get; set; }
    /// <summary>A journal older than the version 20: the settlement of the player is led by nobody while he is on other maps (<see cref="Skirmish.PlayerLed"/>), and his census does not count the explored share +1A01.</summary>
    public bool OldAbsence { get; set; }
    /// <summary>A journal older than the version 21: the hermits, their phantoms and the beasts get no turn of the AI and never leave their places by themselves (<see cref="Skirmish.LesserTurn"/>).</summary>
    public bool OldLesserTurns { get; set; }
    /// <summary>A journal older than the version 22: only the settlements of the AI collect the tax and pay the wages every 8192 turns, not the player (<see cref="OriginalAiEconomy.Tax"/>, docs/tax.md).</summary>
    public bool OldTaxes { get; set; }
    /// <summary>A journal older than the version 23: only the settlements the port lists (<see cref="Skirmish.AiSlots"/>) have the whole turn 1E7F7, after the turns of all the others and along the chains of the port's list; the map 10 has no turns at all (docs/turn-order.md).</summary>
    public bool OldTurnOrder { get; set; }
    /// <summary>A journal older than the version 24: nobody mutinies over unpaid wages, and a war does not calm the discontented (<see cref="Skirmish.Discontent"/>, docs/mutiny.md).</summary>
    public bool OldMutiny { get; set; }
    /// <summary>A journal older than the version 25: the order «go» of one unit to a taken or closed cell gets a free cell beside it (<see cref="Skirmish.Move"/>), and the guidance leads him round a taken goal he has reached (docs/move-order.md).</summary>
    public bool OldMoveCell { get; set; }
    /// <summary>A journal older than the version 26: a unit leaves its target only when the target has no health at all (it read its own DAT[46]), so it struck an opened chest to pieces, and a fallen target gave it the experience of its own
    /// kind (<see cref="OriginalUnitActions.F8ABF"/>, docs/quest-chests.md).</summary>
    public bool OldBeaten { get; set; }
    /// <summary>A journal older than the version 30: the horde looks for the sites of its buildings by the templates of ARMY__02, its tent is built from one point of health, the fog opens in the middle of a step and the rest of the table of docs/ai-maps.md.</summary>
    public bool OldAiMaps { get; set; }
    /// <summary>The journals before the version 32: a mine gave no ore to the workers of the horde (docs/player-maps.md).</summary>
    public bool OldHordeOre { get; set; }
    /// <summary>Saves before the version 33: «Ремонт» of the player went on beside the work of the building, «Разрушить» began at once (docs/player-maps.md).</summary>
    public bool OldPanelOrders { get; set; }
    /// <summary>Saves before the version 34: a blow on a cell passed a fallen unit by, the fire of a building went over to its new owner (docs/squad-orders.md).</summary>
    public bool OldFallenBlows { get; set; }
    /// <summary>Saves before the version 35: the leader left the map after the last update of it, not inside (docs/campaign-transition.md).</summary>
    public bool OldLeave { get; set; }
    /// <summary>Saves before the version 36: the drops of the dragon's fire flew on through whom they struck, and the woken dragon breathed at himself (docs/last-map.md).</summary>
    public bool OldDragonFire { get; set; }
    /// <summary>Saves before the version 37: a squad of the AI that draws back (the state 6) was back in its former state after 16 updates, any slain bear gave its sinews to the nearest, the stone face threw from its own point (docs/world-sounds.md).</summary>
    public bool OldRetreat { get; set; }
    /// <summary>Saves before the version 38: a capitulation gave the purse and the items to any taker (docs/tribute-surrender.md), a squad of workers took no order to fell at a cell without timber (docs/interface-sounds.md).</summary>
    public bool OldSurrender { get; set; }
    /// <summary>The journals before the version 31: the troop of the player and its battle with the AI had the differences of docs/player-maps.md.</summary>
    public bool OldPlayerMaps { get; set; }
    /// <summary>A journal older than the version 29: the participants of the map come without the items of the scenario (the staffs of the hermits, the blue stone), and the hermit does not find his rockfall, so the way stays shut (docs/hermit-things.md).</summary>
    public bool OldHermitThings { get; set; }
    /// <summary>A journal older than the version 28: the wounded flee to the cell of the update before, a goal off the map has no way, a fallen building stays in the chain of its owner, the objects of a new map see each other in the first pass before
    /// their turn, the requests of the AI follow a building to its new owner, a finished research leaves the neighbour of the laboratory alone (docs/siege.md).</summary>
    public bool OldSiege { get; set; }
    /// <summary>A journal older than the version 27: a building counts in the development tree when it is finished, not when it is laid (<see cref="Skirmish.BuildingLaid"/>, docs/build-events.md), and the sawmill of the AI has no 64h in +23.</summary>
    public bool OldBuildEvents { get; set; }
    /// <summary>Object updates per second. Original: PIT 1193182/16384 Hz, world step every 2 ticks at speed FDh, objects every 2nd step.</summary>
    public double TicksPerSecond { get; set; } = 1193182.0 / 16384 / 4;
    public float AggroRange { get; set; } = 360;
    public Dictionary<string, SkirmishUnitRules> Units { get; set; } = [];
    public EconomyRules Economy { get; set; } = new();
}
public sealed class SkirmishUnitRules
{
    public int Health { get; set; }
    public int Damage { get; set; }
    public float Range { get; set; }
    public float Cooldown { get; set; } = 1;
    public bool Worker { get; set; }
}
public sealed partial class SkirmishActor // C167: optional extended health lives in its own file.
{
    /// <summary>The stand-in of the hero and the castle of a map whose slot of the player is empty (the map 2, docs/campaign-plan.md): dead, outside of the world, the id 0xFFFFFFFF; the screens and the checks of the player's side see a dead player.</summary>
    public static readonly SkirmishActor Nobody = new() { Source = new ObjectRecord { RuntimeReference = uint.MaxValue }, Record = Empty() };
    private static byte[] Empty() { var record = new byte[0x100]; Array.Fill(record, (byte)0xff, 0x22, 5); return record; }   // an empty queue of recruitment
    public uint Id => Source.RuntimeReference;
    /// <summary>The offset of the record of the object in the shadow pool of the original (-1: not placed or the chain of the owner was full).</summary>
    public int PoolRecord { get; set; } = -1;
    public ObjectRecord Source { get; init; } = new();
    public TemplateEntry Template { get; set; } = new();
    public byte[] Parameters { get; set; } = [];
    public byte[] Record { get; init; } = [];
    public SkirmishUnitRules Rules { get; init; } = new();
    public int Team { get; set; }
    /// <summary>Original condition byte OBE[19] (signed); damage, healing and death act on the record.</summary>
    public int Health { get => ExtendedHealth?.Current ?? Math.Max(0, (int)(sbyte)Record[0x19]); set => SetHealth(value); } // C167
    /// <summary>DAT initial condition. OBE[1A] is the condition at the previous update (42BB), not a maximum.</summary>
    public int MaxHealth => ExtendedHealth?.Maximum ?? Math.Max(1, (int)Template.InitialCondition); // C167
    public bool Alive => Health > 0;
    /// <summary>A completed building at or below its DAT[46] condition threshold counts as destroyed (8ABF/C439 use the same test).</summary>
    public bool Ruined => Structure && ConstructionRemaining <= 0 && (sbyte)Record[0x19] <= (sbyte)Parameters[0x46];
    public bool Standing => Alive && !Ruined;
    public bool Worker => Rules.Worker;
    /// <summary>A building by its DAT flag (bit 8 of DAT[40]); a tower has an attack, so the rule table's damage cannot tell it from a soldier.</summary>
    public bool Structure => Parameters.Length > 0x43 ? (BinaryPrimitives.ReadUInt32LittleEndian(Parameters.AsSpan(0x40)) & 8) != 0 : Rules.Damage == 0 && !Worker;
    /// <summary>Template index within ARMY__02, or -1 for another army (index-keyed rules of the ARMY__02 tree must not hit the horde's ARMY__01 indices).</summary>
    public int Index02 => Source.TemplateFile == "ARMY__02.DAT" ? Source.TemplateIndex : -1;
    public bool Hero => Source.TemplateName == "Предводитель";
    public Vector2 Position => new(BinaryPrimitives.ReadUInt32LittleEndian(Record.AsSpan(4)), BinaryPrimitives.ReadUInt32LittleEndian(Record.AsSpan(8)));
    public Vector2I Cell => new((int)Position.X >> 5, (int)Position.Y >> 5);
    public ushort Frame => BinaryPrimitives.ReadUInt16LittleEndian(Record.AsSpan(1));
    public SkirmishRoute Route { get; } = new();
    [ImageSkip] internal byte[]? FastCachedParams;   // G196
    [ImageSkip] internal byte FastCachedArmy, FastCachedModes;   // G196
    [ImageSkip] internal ushort FastKindFlags;   // G196: bit 15 = valid
    [ImageSkip] internal uint[]? FastBrainHandlers;   // G196
    internal Vector2I? GuidanceGoal { get; set; }
    /// <summary>The cells the native search has started from on the way to <see cref="SearchedGoal"/> (for <c>Skirmish.GoesRound</c>, the exception against the circles).</summary>
    [field: ImageDefault(Empty = true)] internal List<Vector2I> SearchedFrom { get; } = [];
    [field: ImageDefault] internal Vector2I? SearchedGoal { get; set; }
    public Vector2I? Goal { get; set; }
    /// <summary>The move the unit was on when an enemy struck or came in sight: it stops, fights, then goes on (user, 22.11).</summary>
    public Vector2I? ResumeGoal { get; set; }
    /// <summary>Closest the actor has come to its goal and when (adapter: an AI move that makes no progress ends, see
    /// <c>Skirmish.ExecuteAiCommands</c>).</summary>
    public uint Target { get; set; }
    /// <summary>ADAPTER (until Target, the mirror of +1C, is gone). +1C at the end of the last update of the original brain. While <see cref="Target"/> still equals it, nobody in the port has ordered another target, and what stands in +1C now (the squads of the AI write there) leads.</summary>
    internal uint MirroredTarget { get; set; }
    /// <summary>Taken out of the original AI's squads by the improved logic: it is on an attack wave and invisible to the squad machinery.</summary>
    public bool Detached { get; set; }
    /// <summary>The building is being repaired: the maintenance step C80D pays its price at every condition step (WorkFlags = 1).</summary>
    public bool Repairing { get; set; }
    /// <summary>The player has switched the repair by itself off here (<see cref="SkirmishRules.AutoRepair"/>).</summary>
    [field: ImageDefault] public bool NoAutoRepair { get; set; }
    /// <summary>«Держать позицию» (<see cref="Skirmish.Hold"/>): strikes who is in reach and goes after nobody.</summary>
    [field: ImageDefault] public bool Holding { get; set; }
    /// <summary>The squad that keeps together on the way (<see cref="Skirmish.WalkTogether"/>): the id of its first unit; 0: none.</summary>
    [field: ImageDefault] public uint Together { get; internal set; }
    /// <summary>Where he withdraws to (<see cref="Skirmish.Retreat"/>), and how often his way there has broken off.</summary>
    [field: ImageDefault] public Vector2I? Withdraws { get; internal set; }
    [field: ImageDefault] internal byte Balks { get; set; }
    /// <summary>The worker was sent to a bush and goes on with the bushes around it (<see cref="SkirmishRules.ClearBushes"/>).</summary>
    [field: ImageDefault] public bool Clearing { get; internal set; }
    [field: ImageDefault] public bool Arrived { get; internal set; }   // G191 Q07
    /// <summary>What a laboratory still has to pay for the researches the player put aside, by their numbers (<see cref="SkirmishRules.ChooseResearch"/>).</summary>
    [field: ImageDefault] internal uint[]? ResearchLeft { get; set; }
    /// <summary>What stands on this tower and where its machine looks (<see cref="SkirmishRules.TowerKinds"/>).</summary>
    [field: ImageDefault] public TowerKind TowerKind { get; set; }
    [field: ImageDefault] public int TowerFacing { get; set; }
    /// <summary>The strong AI has thought about what stands on this tower of its own.</summary>
    [field: ImageDefault] internal bool TowerThought { get; set; }
    /// <summary>Where the men before the door of this building stood at the last look, and how many looks they have stood there (<see cref="Skirmish.OpenDoors"/>).</summary>
    [field: ImageDefault] internal uint DoorQueue { get; set; }
    [field: ImageDefault] internal int DoorLooks { get; set; }
    /// <summary>The man with a load before the door of a sawmill: the cell where he was at the last look and the looks he has stood there (<see cref="Skirmish.MillDetours"/>).</summary>
    [field: ImageDefault] internal Vector2I QueueCell { get; set; }
    [field: ImageDefault] internal int QueueLooks { get; set; }
    /// <summary>The other sawmill he goes to with his load (0: none). The original has no order to bring wood to a chosen sawmill: he walks there and then brings it to the nearest.</summary>
    [field: ImageDefault] internal uint DetourMill { get; set; }
    /// <summary>The enemy this soldier of an AI goes after, taken out of his squad (<see cref="Skirmish.WarySites"/>); 0: none.</summary>
    [field: ImageDefault] internal uint Hunting { get; set; }
    /// <summary>This laboratory is a smithy (<see cref="SkirmishRules.Smithy"/>).</summary>
    [field: ImageDefault] public bool Smithy { get; set; }
    /// <summary>What the smithy has to forge (<see cref="UpgradeKind"/>, FFh: nothing) and the seconds spent on the first of them.</summary>
    [field: ImageDefault] internal byte[]? Forge { get; set; }
    [field: ImageDefault] internal double ForgeDone { get; set; }
    /// <summary>Bribed by the player and still in hiding among his people (<see cref="SkirmishRules.Bribes"/>).</summary>
    [field: ImageDefault] public bool Turncoat { get; set; }
    /// <summary>Whom he is on the way to strike, and where that one stood; 0: nobody.</summary>
    [field: ImageDefault] internal uint TurncoatAim { get; set; }
    [field: ImageDefault] internal Vector2I TurncoatAimCell { get; set; }
    /// <summary>The seconds his former comrades still do not look for him, and whose man he was.</summary>
    [field: ImageDefault] internal double Surprise { get; set; }
    [field: ImageDefault] internal byte FormerOwner { get; set; }
    /// <summary>The upgrades <see cref="Parameters"/> are made with: 1 the reach, 2 the horse.</summary>
    [field: ImageDefault] internal byte Tuned { get; set; }
    /// <summary>The level of the building (<see cref="SkirmishRules.Grades"/>), 0..3, and the seconds of work to the next one; 0: nobody works on it.</summary>
    [field: ImageDefault] public byte Grade { get; internal set; }
    /// <summary>01.01.2027 (<see cref="Skirmish.CalmGrades"/>): the levels a building of the last level has over it after five minutes without a wound (2: «как за 4 и 5 уровень»), the seconds of its calm and its health at the last step.</summary>
    [field: ImageDefault] internal byte CalmBonus { get; set; }
    [field: ImageDefault] public double CalmFor { get; internal set; }
    [field: ImageDefault] internal int CalmHealth { get; set; }
    /// <summary>The level that works: <see cref="Grade"/> and the bonus of the calm.</summary>
    public int Power => Grade + CalmBonus;
    [field: ImageDefault] internal double GradeLeft { get; set; }
    /// <summary>The player has told this tower not to improve by itself.</summary>
    [field: ImageDefault] public bool NoAutoGrade { get; internal set; }
    /// <summary>The orders behind the five slots of the record, and the units made beside the first one (<see cref="Skirmish.SideLines"/> records of a producer).</summary>
    [field: ImageDefault] internal byte[]? Waiting { get; set; }
    [field: ImageDefault] internal byte[]? Lines { get; set; }
    /// <summary>The level of the mine whose ore the worker carries.</summary>
    [field: ImageDefault] internal byte Haul { get; set; }
    /// <summary>The skill of the man (<see cref="SkirmishRules.Skills"/>): seconds until it is ready, seconds it still works, ordered for the next blow or shot, not used by himself, used up (the rage, the ambush).</summary>
    [field: ImageDefault] public double SkillWait { get; internal set; }
    [field: ImageDefault] public double SkillLeft { get; internal set; }
    [field: ImageDefault] public bool SkillAsked { get; internal set; }
    [field: ImageDefault] public bool SkillByOrder { get; internal set; }
    [field: ImageDefault] internal bool SkillSpent { get; set; }
    [field: ImageDefault] internal double SkillClock { get; set; }
    /// <summary>The place the arsonist goes to set on fire; the machine the worker mends.</summary>
    [field: ImageDefault] public Vector2I? SkillPoint { get; internal set; }
    [field: ImageDefault] public uint Mending { get; internal set; }
    /// <summary>The arrows of a volley still to come, their target, the point they start from beside the archer and the updates to the next one.</summary>
    [field: ImageDefault] internal int VolleyLeft { get; set; }
    [field: ImageDefault] internal uint VolleyAt { get; set; }
    [field: ImageDefault] internal Vector2I VolleyFrom { get; set; }
    [field: ImageDefault] internal int VolleyWait { get; set; }
    /// <summary>The lesson in the house: the kind of the skill + 1, whose it is, the seconds that have passed.</summary>
    [field: ImageDefault] internal byte Lesson { get; set; }
    [field: ImageDefault] internal byte LessonOwner { get; set; }
    [field: ImageDefault] public double LessonDone { get; internal set; }
    /// <summary>The cells of the run of a rider and his last one; the updates without one, or without a fight for an archer in the forest.</summary>
    [field: ImageDefault] internal int RunLength { get; set; }
    [field: ImageDefault] internal Vector2I? RunFrom { get; set; }
    [field: ImageDefault] internal int QuietUpdates { get; set; }
    /// <summary>The name for the player: a smithy is not a laboratory.</summary>
    public string Title => LegendName ?? (Smithy ? "Кузница" : TowerKind != TowerKind.Plain ? Skirmish.TowerName(TowerKind) : Source.TemplateName); // C167: the legend label keeps its native template identity.
    /// <summary>The player ordered «Разрушить» (state 5 of the script): the frame tail that makes the condition negative hands the building to the collapse of the skirmish.</summary>
    public bool Demolished { get; set; }
    /// <summary>A building whose condition fell to zero or below while its script still steps: the frame tail C8E0 counts +19 from FFh down to FAh, then makes the ruin DAT[50] and removes it (98CC).
    /// It stays in the world (drawn, its cells held) until then. <see cref="Struck"/>: it was beaten down (Kill), so the port's debris falls when it goes.</summary>
    public bool Collapsing { get; set; }
    public bool Struck { get; set; }
    /// <summary>Not an object of the world but the old record of one that D1BA has moved (<see cref="Skirmish.OldRecords"/>).</summary>
    internal bool OldRecord => Successor != 0;
    /// <summary>The object the old record was: its copy.</summary>
    internal uint Successor { get; init; }
    /// <summary>Removed from the world (Skirmish.Remove); a later Kill does not start a new countdown.</summary>
    public bool Removed { get; set; }
    /// <summary>Gate mode (docs/gates.md): 0 closed, 1 open, 2 automatic; GateIsOpen is what is drawn and what blocks the footprint.</summary>
    public int GateMode { get; set; }
    /// <summary>A decoration of the first map (jug, chest, manuscript, the mage): drawn, never attacked, not on the minimap (docs/world.md).</summary>
    public bool Scenery { get; set; }
    /// <summary>WorkFlags (+0F) of the building before the repair (the maintenance step uses WorkFlags = 1 inside).</summary>
    public byte RepairFlags { get; set; }
    /// <summary>The last work order (felling or mining) and when the worker became idle (−1: not idle); see Skirmish.WorkerRetryTick.</summary>
    public WorkerJob? LastJob { get; set; }
    public double IdleSince { get; set; } = -1;
    /// <summary>OBE[20], the mask of the owners that can see the object: FFh from its creation (A855); only the scripts change it (the trap DC91, the vanished mages, the ravens). The trees do not: there the drawing hides
    /// the object (1D4C6, <see cref="Skirmish.HiddenFrom"/>) and the searches take a foreign one only nearer than 30h (D9E8, 8B94, 11E63, 12CD8).</summary>
    public byte VisibleTo => Record.Length > 0x20 ? Record[0x20] : (byte)0xff;
    public bool Stepping { get; set; }
    public bool Turning { get; set; }
    public Vector2I StepGoal { get; set; }
    public double AttackTimer { get; set; }
    public double ReplanTimer { get; set; }
    /// <summary>Updates to wait after the idle search found an enemy: the original sets the target (+1C, +15 = 1) on the search update and starts the approach (+2D request) one update later.</summary>
    public int EngageDelay { get; set; }
    /// <summary>The step that brought the unit into reach of its target has ended: the walk state stays 02h for one update (the request is withdrawn) and the swing is asked for on the next one.</summary>
    public bool FinishPending { get; set; }
    public int StalledTicks { get; set; }
    public double ConstructionRemaining { get; set; }
    public double ConstructionDuration { get; set; }
    /// <summary>Dead unit still running the original death animation (A4DF); false once 98DB would remove it.</summary>
    public bool Dying { get; set; }
    public string JobText { get; set; } = "Без задания";
}
public sealed class BattleEffect
{
    public Vector2 From { get; init; }
    public Vector2 To { get; init; }
    public int Team { get; init; }
    public double Remaining { get; set; } = .22;
}

/// <summary>Playable experimental mission. Native contour search and motion kernels; provisional distant-order guidance, collisions, combat and timing.</summary>
public sealed partial class Skirmish : IDisposable
{
    public MapData Map { get; }
    public SkirmishRules Rules { get; }
    public List<SkirmishActor> Actors { get; } = [];
    public List<BattleEffect> Effects { get; } = [];
    /// <summary>The effects the original scripts ask for through FS:19 (9727) and the skirmish does not draw yet: (army, type, x, y) in the order of the request. The pool 9727/96CD is driven by <see cref="Fx"/>; ADAPTER: the requests of types the pool does not run are only kept (the last 256).</summary>
    public List<(byte Army, byte Type, uint X, uint Y)> EffectRequests { get; } = [];
    /// <summary>The reference of an effect's creator that stands outside the object pool (a building): this base plus its id (the pool of the original holds every object; the shadow pool only the units).</summary>
    public const uint OffPoolBase = 0x40000000;
    public static uint EffectParent(SkirmishActor actor) => actor.PoolRecord >= 0 ? (uint)actor.PoolRecord : OffPoolBase + (uint)actor.Id;
    /// <summary>[19E9] as the effect scripts and the item handlers of world step <paramref name="step"/> (0 or 1) of the object update see it: 9BF9 raises it at the end of every world step and 42BB updates the objects (and raises
    /// [19EA] with fs:[10], here <c>_globalTick</c>, before the update) on every second step, so during the update number k (<c>_globalTick</c> = k + 1) it is 2k + step.</summary>
    /// <summary>fs:[10], which the scripts of ARMY__0n.WRK read, those of the effects and of the things on the ground too: 42E1 raises it together with [19EA], once in an update of the objects, so both steps of the pool see the same number.
    /// The journals before the version 16 have [19E9] of the world step there.</summary>
    internal byte ScriptTick(int step) => Rules.OldEffectPass ? Tick19E9(step) : _globalTick;
    internal byte Tick19E9(int step) => (byte)(2 * (_globalTick - 1) + step - _runningShift);
    private int _runningShift;   // [19E9] and [19EA] go on over the maps (2D9E does not clear them), and an odd number of steps moves them against each other
    private SkirmishEffects? _fx;
    /// <summary>The effect pool (9727/96CD) with the scripts of the armies; made when the first effect is asked for.</summary>
    /// <summary>The footprint effects asked for by the walkers (9727 at the end of a stride, DAT[A2] of the template): most end at once off the terrain class 4.</summary>
    public int FootstepCalls { get; private set; }
    public SkirmishEffects Fx
    {
        get
        {
            if (_fx != null) { BindLegendSources(); return _fx; } // C167: rebind transient observers after an image.
            using var table = System.Text.Json.JsonDocument.Parse(Godot.FileAccess.GetFileAsString("res://data/original_effect_types.json"));
            _fx = new SkirmishEffects(OriginalEffectTypes.Load(table.RootElement), (uint)Map.Width * 32, (uint)Map.Height * 32, new SkirmishEffectWorld(this), Stones, StepStone, FootWorldOf, CreateStone, StoneWorldOf,
                new SkirmishEffects.DeathServices { File = FileNumber, World = DeathWorldOf, Corpse = RunCorpse }) { Own = IsOwnEffect };
            BindLegendSources(); return _fx; // C167
        }
    }
    // The calls the world keeps are named methods: the image of the world finds them again after a rebuild (WorldImage).
    private IObjectScriptWorld FootWorldOf(byte[] r) => new RockfallWorld(this, r) { Rock = r };
    private IObjectScriptWorld StoneWorldOf(byte[] r, uint aimX, uint aimY) => new RockfallWorld(this, r) { Rock = r, Step = _poolStep }.Aim(aimX, aimY);
    private bool IsOwnEffect(byte[] r) => !Rules.OldEffectPass && IsOwnScript(r);
    private void MakeFootstep(byte army, byte type, uint x, uint y, byte[] creator) { FootstepCalls++; Fx.Create(army, type, 0, x, y, creator, 0); }
    /// <summary>FS:19 asked by a script: kept in <see cref="EffectRequests"/> and, for a type the pool runs (<see cref="SkirmishEffects.Kind"/>), made in the pool with the record of the creator.</summary>
    public void RequestEffect(byte army, byte type, uint x, uint y, byte[]? parent = null, uint parentRel = 0, byte layer = 1)
    {
        using var source = LegendDamageFromParent(parent); // C167
        EffectRequests.Add((army, type, x, y)); if (EffectRequests.Count > 256) EffectRequests.RemoveAt(0);
        if (parent != null) Fx.Create(army, type, layer, x, y, parent, parentRel);
    }
    /// <summary>The world the effect scripts of the pool see. The flags of the finished buildings and their sparks (ARMY__01 1258/12E5, ARMY__02 18FC/1989, docs/object-scripts.md «C55») call FS:AD, A5, A9
    /// (<see cref="OriginalBuildingEffectServices.Service"/> on the record being run), FS:71 (the template of the building), the wind byte fs:[0Ch]+8 and FS:35; the other services are not there yet.</summary>
    private sealed class SkirmishEffectWorld(Skirmish battle) : IArmy01EffectWorld, IEffectCursor
    {
        private static T No<T>() => throw new InvalidOperationException("This effect script needs a service the skirmish pool does not give yet");
        /// <summary>The record the pool is running (ESI/EDI of the services).</summary>
        public byte[] Current { get; set; } = [];
        public void Service(int slot, BuildingRegs g)
        {
            if (slot == 0xa1)   // 982B: EDI = the object under the effect, AL the terrain class
            {
                int plane = battle.Occupancy.Width * battle.Occupancy.Height;
                var found = OriginalCombatRules.FindStruck(BinaryPrimitives.ReadUInt32LittleEndian(Current.AsSpan(7)), BinaryPrimitives.ReadUInt32LittleEndian(Current.AsSpan(0xc)), Current[5], (byte)battle.Map.Width, battle.Map.Cells, battle._properties,
                    (p, cell) => p * plane + cell < battle.Occupancy.Cells.Length ? battle.Occupancy.Cells[p * plane + cell] : 0, r => battle.FindStanding(r) is { } a ? (a.Record, a.Parameters) : null);
                g.Zf = found.Reference == 0; g.Eax = (g.Eax & 0xffffff00) | found.TerrainClass; _under = battle.FindStanding(found.Reference); _found = _under?.Record ?? _found; return;
            }
            if (slot == 0x119)   // BFC9 on the object 982B has found (EDI): AL the attack, AH the kind; EDX its template
            {
                g.Zf = _under == null || !OriginalCombatRules.Hit(_under.Record, _under.Parameters, battle.LegendEffectStrength((byte)g.Eax), (byte)(g.Eax >> 8), Random, battle.ExtendedReceiver); // C167: route full damage to the optional world counter.
                if (_under is { Alive: false }) battle._blowVictim = _under.Id;
                return;
            }
            Fly(slot, g);
        }
        private SkirmishActor? _under;
        private void Fly(int slot, BuildingRegs g) => OriginalBuildingEffectServices.Service(slot, Current, g, (uint)battle.Map.Width * 32, (uint)battle.Map.Height * 32,
            () => battle._terrainCatalog.NextRandomByte(), () => battle._terrainCatalog.NextSecondaryByte(), Strike);
        /// <summary>FS:A9 = D740 (<see cref="OriginalBuildingEffectServices.Strike"/>): the blow of the strength AL and the kind AH on the object 982B finds under the record; AL = the terrain class. A victim killed by it dies
        /// in the skirmish (Kill); the decorations and birds are not struck (as in the rockfall, adapter).</summary>
        private byte Strike(ushort ax)
        {
            int plane = battle.Occupancy.Width * battle.Occupancy.Height; SkirmishActor? victim = null;
            byte terrain = OriginalBuildingEffectServices.Strike(Current, ax, (byte)battle.Map.Width, battle.Map.Cells, battle._properties,
                (p, cell) => p * plane + cell < battle.Occupancy.Cells.Length ? battle.Occupancy.Cells[p * plane + cell] : 0,
                r => battle.FindStanding(r) is { Scenery: false } a && !IsBird(a) ? (victim = a) is { } v ? (v.Record, v.Parameters) : null : null, battle.ExtendedReceiver); // C167
            if (victim is { Alive: false }) battle.Kill(victim);
            return terrain;
        }
        public byte[] ObjectAt(uint rel) => (rel >= Skirmish.OffPoolBase ? battle.Find(rel - Skirmish.OffPoolBase)?.Record : battle.Actors.FirstOrDefault(a => a.PoolRecord >= 0 && a.PoolRecord == (int)rel)?.Record ?? battle.OldRecords.GetValueOrDefault((int)rel)?.Record) ?? new byte[0x50];   // the object behind the pointer; a gone one is a record with no health (the effect that follows it ends)
        /// <summary>FS:71 = 68BD for the object behind the pointer: its template (DAT).</summary>
        public byte[] Template71(uint rel) => (rel >= Skirmish.OffPoolBase ? battle.Find(rel - Skirmish.OffPoolBase) : battle.Actors.FirstOrDefault(a => a.PoolRecord >= 0 && a.PoolRecord == (int)rel) ?? battle.OldRecords.GetValueOrDefault((int)rel))?.Parameters ?? new byte[0xab];
        /// <summary>fs:[0Ch] = 1C8E (29FD), the wind: +8 is its direction (<see cref="WindState.Direction"/>).</summary>
        public byte StateByte() => battle.Wind.Direction;
        /// <summary>FS:35 = A47E (<see cref="OriginalBuildingEffectServices.Sound"/>): the sound of the bank of the effect's army at its point.</summary>
        public void Sound35(uint eax) => battle.EffectSound(Current, (int)eax);
        public byte Random() => (byte)battle._terrainCatalog.NextRandomByte();
        public byte Random10D() => battle._terrainCatalog.NextSecondaryByte();
        /// <summary>EDI after FS:19 = 9727: the record it made (<see cref="Effect19"/>).</summary>
        public byte[] Found => _found ?? Current;   // a refused 9727 leaves EDI as it was (324C reads it before it looks at ZF)
        private byte[]? _found, _freed;
        public byte[] TemplateRaw => _under?.Parameters ?? No<byte[]>();
        public uint Limit0 => (uint)battle.Map.Width * 32;
        public uint Limit4 => (uint)battle.Map.Height * 32;
        /// <summary>FS:19 = 9727 (<see cref="OriginalEffectPool.Create"/>): the effect of the type BL (bit 80h: the army 0) of the army AL, the layer BH, at (ECX, EDX); the three stack dwords go to its AH = 0 as EBX, ECX, EDX.
        /// ZF = 1 (xor al,al) and EDI = the new record when it is made, ZF = 0 when refused. A record whose AH = 0 freed it (FFh) at once stays in EDI; if the caller brings it back (324C turns it into the fire 13h), it keeps its slot (<see cref="Settle"/>).</summary>
        public bool Effect19(uint eax, uint ebx, uint ecx, uint edx, uint a, uint b, uint c)
        {
            Settle();
            var made = battle.Fx.Request((byte)eax, (byte)ebx, (byte)(ebx >> 8), ecx, edx, Current, 0, a, b, c);
            if (made == null) return false;
            _found = made; if (made[0] == 0xff) _freed = made;
            return true;
        }
        /// <summary>The record 9727 freed at once and the script wrote over takes back the lowest free slot, the one it had (nothing was made in between).</summary>
        public void Settle()
        {
            if (_freed is { } r && r[0] != 0xff && battle.Stones.SlotOf(r) < 0) battle.Stones.Add(r);
            _freed = null;
        }
        public (byte[] Part, uint Ptr) Part6D() => No<(byte[], uint)>();
        public byte[] Service1B7(byte al) => No<byte[]>();
        public byte Tick => battle.ScriptTick(battle._poolStep);
        /// <summary>The jump of a blow into 6FE or 735 with AH = 0: its record becomes the spark.</summary>
        public void Jump(uint target, uint eax, uint ebx)
        {
            if (target is not (0x6fe or 0x735)) No<int>();
            OriginalObjectScripts.Spark(Random, Current, 0, target == 0x735);
        }
    }
    public OriginalOccupancyMap Occupancy { get; }
    public List<string> Events { get; } = [];
    public string Outcome { get; private set; } = "";
    private bool _paused;
    public bool Paused { get => _paused; set { if (_paused != value) LogOrder("Pause", null, value ? 1 : 0); _paused = value; } }
    public double Elapsed { get; private set; }
    /// <summary>How many world updates have run (the campaign layer counts them, docs/campaign-layer.md).</summary>
    public long UpdatesRun { get; private set; }
    /// <summary>[19EA]: the counter 42BB raises before it updates the objects.</summary>
    internal byte GlobalTick => _globalTick;
    private readonly OriginalRouteSearch _search = new();
    private readonly AStarGrid2D _guidance = new();
    private readonly Dictionary<(int, int, int), (AStarGrid2D Grid, double At)> _guidanceGrids = [];
    /// <summary>The shared blocked-cell grid is rebuilt this often (seconds). The original AI's mode keeps the exact per-search rebuild (its checks depend on the timing of paths).</summary>
    /// <summary>ADAPTER (until the user has seen the original's paths on his own units, docs/campaign-soak.md). The port-only AStar guidance for orders whose partial native path makes no progress: the original stops the unit there
    /// (73F5 gives no step, 80A4 with AH = 1). It leads only the units <see cref="FlowHelps"/> names: the player's, and those of the AI with the improved one; the units of the original AI walk by 73F5 alone. Off reproduces the original for all.</summary>
    public bool ProvisionalGuidance { get; set; } = true;
    /// <summary>The engagement timing of the original unit script (the search update, the request and start of the walk, the swing delay counted on every update, the walk withdrawn within reach): equal to the original tick for tick in tests/fixtures/fight-oracle.json. Off by default: with it on the army march of skirmish-ai changes (to be understood).</summary>
    public bool OriginalEngagement { get; set; } = true;
    /// <summary>The unit is led by the original brain (<see cref="OriginalBrain"/>): orders become requests of the record, the route is found by 7FA7.</summary>
    private static readonly bool BrainTrace = System.Environment.GetEnvironmentVariable("BRAIN_TRACE") == "1";
    public bool IsBrainLed(SkirmishActor actor) => BrainLed(actor);
    internal bool BrainLed(SkirmishActor actor) => OriginalBrain && actor.Worker ? RecordLed(actor) : OriginalBrain && !actor.Structure && ((Engages(actor) && !actor.Scenery && BrainHandlers(actor) != null) || MageLed(actor));
    /// <summary>The hermits, the other mages and the phantoms are led by their own scripts (<see cref="StepMage"/>), at peace too.</summary>
    private bool MageLed(SkirmishActor actor) => MageBrain && actor.Alive && IsMageUnit(actor);
    private bool Engages(SkirmishActor actor) => OriginalEngagement && !IsMageUnit(actor);
    private double GuidanceRefresh => ImprovedAi ? 0.5 : 0;
    internal static AStarGrid2D NewGuidanceGrid(int width, int height)
    {
        var grid = new AStarGrid2D(); SetUpGuidanceGrid(grid, width, height); return grid;
    }
    internal static void SetUpGuidanceGrid(AStarGrid2D grid, int width, int height)
    {
        grid.Region = new Rect2I(0, 0, width, height); grid.DiagonalMode = AStarGrid2D.DiagonalModeEnum.Always;
        grid.DefaultComputeHeuristic = grid.DefaultEstimateHeuristic = AStarGrid2D.Heuristic.Chebyshev; grid.Update();
    }
    /// <summary>The tables of the armies the world was built from (<see cref="WorldImage"/>).</summary>
    internal TemplatesData TemplatesOfWorld => _templateData;
    public int GuidedRouteSearches { get; private set; }
    /// <summary>How many circles of the native search the guidance has ended (<see cref="GoesRound"/>).</summary>
    [field: ImageDefault] public int CirclesLeft { get; private set; }
    /// <summary>Those of them for units that are not the player's: none with the original AI.</summary>
    public int GuidedAiSearches { get; private set; }
    private readonly OriginalRoutePool _routes = new();
    /// <summary>The routes of the owners (8192 bytes each), for the image of the state record.</summary>
    internal OriginalRoutePool RoutePool => _routes;
    private readonly byte[] _properties;
    private readonly Dictionary<uint, MovementObject> _sourceMovementObjects = [];
    private readonly Func<uint, MovementObject> _resolveMovement;
    private double _accumulator;
    private bool _leaderGone;   // 44C0 has seen the dead leader ([1974] cleared)
    private Vector2I? _leaderTaken;   // the cell where D1BA has handed the leader over to another participant (HandOver)
    /// <summary>Bridge-only route replanning delay: 21 object updates (0.7 s at the former experimental 30/s).</summary>
    public double ReplanDelay => 21 / Rules.TicksPerSecond;
    /// <summary>The shadow of the pool of the object records of the original (<see cref="SkirmishObjectPool"/>).</summary>
    public SkirmishObjectPool ObjectPool { get; private set; } = null!;
    internal const int PoolDetached = -2;
    /// <summary>98DB at the end of a death: the record leaves the chain of the owner and the owner's loss counters [19F5]/[19F9] of its AI block count the object (OriginalAiRules reads 19F9 when it sizes an attack).</summary>
    internal void DetachFromPool(SkirmishActor actor)
    {
        if (actor.PoolRecord < 0 || actor.Parameters.Length < 0x44) return;
        if (actor.Record.Length >= 0x10) ObjectPool.Store(actor.PoolRecord, actor.Record, actor.Record[0], actor.Record[0xe]);   // in the original the record is the memory of the pool: its last bytes stay there until the place is taken again
        if (DetachPoolRecord(actor.Record[3], actor.PoolRecord, actor.Parameters)) actor.PoolRecord = PoolDetached;
    }
    /// <summary>98DB for the record at <paramref name="offset"/> of the chain of <paramref name="owner"/> with the template <paramref name="parameters"/>; false when the record is not in the chain.</summary>
    internal bool DetachPoolRecord(int owner, int offset, byte[] parameters)
    {
        if (owner >= SkirmishObjectPool.Owners || parameters.Length < 0x44) return false;
        var block = _aiBlocks[owner]; var counters = block == null ? default : new OriginalRemovalCounters(BinaryPrimitives.ReadUInt32LittleEndian(block.AsSpan(0x19f5)), BinaryPrimitives.ReadUInt32LittleEndian(block.AsSpan(0x19f9)));
        _detachGrid ??= new OriginalOccupancyMap((byte)Map.Width, (byte)Map.Height);
        if (!ObjectPool.Detach(owner, offset, parameters[3], parameters[4], BinaryPrimitives.ReadUInt32LittleEndian(parameters.AsSpan(0x40)), ref counters, _detachGrid)) return false;
        if (block == null) return true;
        BinaryPrimitives.WriteUInt32LittleEndian(block.AsSpan(0x19f5), counters.Counter19F5); BinaryPrimitives.WriteUInt32LittleEndian(block.AsSpan(0x19f9), counters.Counter19F9);
        return true;
    }
    /// <summary>D1BA for an actor (FS:193): the object passes to the participant <paramref name="newOwner"/>: the record is copied into the chain of the new owner of the pool and the old one dies there (<see cref="SkirmishObjectPool.Transfer"/>),
    /// the actor goes over with its own record (owner +3, the flags 80h and 200h of +17 off) and the team of the new owner, its order ends. Returns false when the chain of the new owner is full.</summary>
    public bool HandOver(SkirmishActor actor, byte newOwner)
    {
        var unit = actor.Record;
        // D1BA does not compare the owners: a building held by a soldier of the participant who owns it already (two of them went in one after another) is copied inside the same chain and loses 280h of +17 like any
        // other. Refused here (until 23.12) it kept the 200h that CC00 sets before the call, and the tail of 42BB (4360) took it from every attacker as a target for the rest of the battle.
        if (newOwner >= SkirmishObjectPool.Owners) return false;
        // D1C0..D1C9: an object without the flags 148008h that is on its way is put at the end of its step first (9A8E), whether the chain of the new owner has room for it or not.
        if (unit.Length >= 0x2e && actor.Parameters.Length > 0x43 && (BinaryPrimitives.ReadUInt32LittleEndian(actor.Parameters.AsSpan(0x40)) & 0x148008) == 0) EndStep(actor);
        int copy = actor.PoolRecord;
        if (actor.PoolRecord >= 0 && unit.Length >= 0x10)
        {
            ObjectPool.Store(actor.PoolRecord, unit, unit[0], unit[0xe]);
            copy = ObjectPool.Transfer(actor.PoolRecord, newOwner);
            if (copy < 0) return false;
            if (Rules.OldHandOver) actor.PoolRecord = copy;
        }
        if (newOwner != unit[3]) { actor.Forge = null; actor.GradeLeft = 0; actor.Waiting = actor.Lines = null; }   // the smiths and the masons leave their work
        actor.Turncoat = false; actor.TurncoatAim = 0;   // whoever takes him takes him as he is
        if (unit[3] != newOwner) BookOf(LedgerKind.Passed, actor, newOwner);
        if (Rules.OldPlayerMaps || Rules.OldHandOver || actor.PoolRecord < 0)
            foreach (var other in Actors) if (other != actor && other.Record.Length >= 0x20 && BinaryPrimitives.ReadUInt32LittleEndian(other.Record.AsSpan(0x1c)) == actor.Id) _staleTargets[other.Id] = actor.Id;
        if (!Rules.OldOwners) ForgetInSquads(actor.Id);
        if (!Rules.OldSiege && actor.PoolRecord >= 0) ForgetInRequests(actor.Id, OldRecordIds + (uint)actor.PoolRecord);
        // [1974] stays on the old record, whose health is now 0: 44C0 takes the leader for dead (only Кочет, WRK 25C7: his mask 4800Ch lets the leader through; 11C73 and B319 hand over buildings)
        if (!Rules.OldHermits && actor.Hero && actor.Team == 0 && actor.Alive && newOwner != Rules.PlayerSlot) _leaderTaken = actor.Cell;
        if (!Rules.OldHandOver) { SplitRecord(actor, copy, newOwner); return true; }
        _chainChanged = true; unit[3] = newOwner; actor.Team = TeamOfSlot(newOwner);
        BinaryPrimitives.WriteUInt16LittleEndian(unit.AsSpan(0x17), (ushort)(BinaryPrimitives.ReadUInt16LittleEndian(unit.AsSpan(0x17)) & 0xfd7f));
        actor.Target = 0; actor.ResumeGoal = null; actor.Route.Clear();
        actor.Goal = unit.Length >= 0x2e && (unit[0x2d] & 15) == 2 ? new Vector2I(unit[0x22], unit[0x23]) : null;   // the copy still walks (+2D, +22/+23 are copied): 7FA7 searches the way again from the state 0 of 9A8E
        return true;
    }
    /// <summary>The object of a squad (+0F) is the address of the old record too, whose health D1BA has set to 0: the next walk 1F078 of the squads takes it off (1F096..1F09C), so a squad of workers is disbanded and does not go on
    /// sending them to the mine the enemy has taken. The id of the port follows the object, therefore it is taken off here.</summary>
    private void ForgetInSquads(uint id)
    {
        foreach (var ai in _aiBlocks)
            for (int k = 0; ai != null && k < ai[OriginalAiSquads.List]; k++)
                if (BinaryPrimitives.ReadUInt32LittleEndian(ai.AsSpan(OriginalAiSquads.Record(k) + 0x0f)) == id) BinaryPrimitives.WriteUInt32LittleEndian(ai.AsSpan(OriginalAiSquads.Record(k) + 0x0f), 0);
    }
    /// <summary>The military requests hold the address of the old record as well (+8 of the kinds 4 and 9): 212D3 finds it without health and the request ends (2142B). The requests of the port go to the old record too.</summary>
    private void ForgetInRequests(uint id, uint old)
    {
        foreach (var ai in _aiBlocks)
            for (int k = 0; ai != null && k < 20; k++)
            {
                var r = ai.AsSpan(OriginalAiMilitary.List + k * OriginalAiMilitary.Size, OriginalAiMilitary.Size);
                if (r[0] is 4 or 9 && BinaryPrimitives.ReadUInt32LittleEndian(r[8..]) == id) BinaryPrimitives.WriteUInt32LittleEndian(r[8..], old);
            }
    }
    /// <summary>The record at the first place of the pool (offset 1, the first object of the participant 0), dead or alive (98DB leaves the bytes), or null.</summary>
    internal byte[]? FirstOfPool() => (Actors.FirstOrDefault(a => PoolOrder(a) == 1) ?? Actors.FirstOrDefault(a => ObjectPool.OffsetOf(a.Source) == 1))?.Record;
    /// <summary>Who had an object in +1C when D1BA copied it away: his reference stays on the old record, which carries 200h, and his next tail (4360) takes it off.</summary>
    private readonly Dictionary<uint, uint> _staleTargets = [];
    private OriginalOccupancyMap? _detachGrid;
    /// <summary>FS:19F (B319) found a distant object in a pool chain that has no actor (it is not handed over).</summary>
    internal int DistantWithoutActor;
    /// <summary>How many objects FS:19F (B319) handed over to the last participant.</summary>
    internal int DistantHandedOver;
    /// <summary>The records of the actors are put into their places of the shadow pool (the actors of the scenario are found by their object, the objects of the skirmish have their address from the creation).</summary>
    /// <summary>The place of the actor in the pool for the order of 42BB: its record's offset (an actor of the scenario by its object), past the end when it has none.</summary>
    private int PoolOrder(SkirmishActor actor) => actor.PoolRecord >= 0 ? actor.PoolRecord : actor.PoolRecord == -1 && ObjectPool.OffsetOf(actor.Source) is var at and >= 0 ? at : int.MaxValue;
    public void SyncObjectPool()
    {
        foreach (var actor in Actors)
        {
            if (actor.PoolRecord == PoolDetached) continue;
            if (actor.PoolRecord == -1) actor.PoolRecord = ObjectPool.OffsetOf(actor.Source);
            if (actor.PoolRecord < 0 || actor.Record.Length < 0x10) continue;
            ObjectPool.Store(actor.PoolRecord, actor.Record, actor.Record[0], actor.Record[0xe]);
        }
        foreach (var (place, old) in _oldRecords) ObjectPool.Store(place, old.Record, old.Record[0], old.Record[0xe]);
    }
    /// <summary>CD64..CD6A at the end of a research: the dword at +73 of the laboratory's record, which is shorter than that, so it lies in a neighbour of the pool; when it is not above zero, it becomes 0. A unit there loses its
    /// +25..+28, a walk its way, the next one something else, as in the original (docs/siege.md).</summary>
    internal void ClearBehindLab(SkirmishActor lab)
    {
        if (Rules.OldSiege || lab.PoolRecord < 0) return;
        SyncObjectPool(); int at = lab.PoolRecord + 0x73;
        if (!ObjectPool.ClearIfSpent(at)) return;
        void Clear(int place, byte[] record, int size) { for (int i = Math.Max(at, place); i < Math.Min(at + 4, place + Math.Min(size, record.Length)); i++) record[i - place] = 0; }
        foreach (var a in Actors) if (a.PoolRecord >= 0) Clear(a.PoolRecord, a.Record, a.Parameters[0]);
        foreach (var (record, place) in LooseObjects) Clear(place, record, ArmyTemplate(record[0], record[0xe])[0]);
    }
    /// <summary>The leader of the player ([1974]): the last one, because a leader who left the map and came back is a new object beside his dead record (<see cref="Depart"/>).</summary>
    public SkirmishActor Hero => Actors.LastOrDefault(a => a.Team == 0 && a.Hero) ?? SkirmishActor.Nobody;
    /// <summary>The enemy's first castle (the AI may found more later).</summary>
    /// <summary>The scenario has a castle of the enemy (the maps 10 and 21 have none): the hint of the port about its fall makes sense.</summary>
    public bool HasObjective { get; private set; }
    public SkirmishActor Objective => Actors.FirstOrDefault(a => a.Team == 1 && a.Source.TemplateName == "Замок") ?? SkirmishActor.Nobody;   // a map without the enemy castle: nobody (adapter)

    /// <summary>The fog map [18DA]: one byte per cell, bit n set while participant n has not seen the cell (all set at the start).</summary>
    public byte[] FogMap { get; private set; } = [];
    private readonly Dictionary<SkirmishActor, Vector2I> _revealedAt = [];
    /// <summary>The fog map is made on first use, every bit set (nobody has seen a cell).</summary>
    /// <summary>The dword <paramref name="index"/> of [18DA]. The fog, a byte for every cell, lies right behind the three planes of dwords (4259..4269): the reads that fall behind the third plane (DE0C) meet it. Behind the
    /// fog the block of 420D is not filled by the game (24E6 fills a byte per cell): 0.</summary>
    internal uint FogWord(int index)
    {
        EnsureFog(); uint word = 0;
        for (int k = 0; k < 4; k++) if (index * 4 + k < FogMap.Length) word |= (uint)FogMap[index * 4 + k] << (8 * k);
        return word;
    }
    internal void EnsureFog() { if (FogMap.Length != Map.Width * Map.Height) { FogMap = new byte[Map.Width * Map.Height]; Array.Fill(FogMap, (byte)0xff); } }
    /// <summary>813E of one object.</summary>
    private void Reveal(SkirmishActor actor) { EnsureFog(); OriginalVisibilityRules.Reveal(FogMap, (byte)Map.Width, (byte)Map.Height, actor.Record[3], BinaryPrimitives.ReadUInt32LittleEndian(actor.Record.AsSpan(4)), BinaryPrimitives.ReadUInt32LittleEndian(actor.Record.AsSpan(8)), actor.Parameters[0x47], actor.Record[0x16]); }
    /// <summary>813E by the record alone, of an object with an actor or without: at the end of a step (72B3), every fourth update of a flight (12A7B) and in the first instructions of a new object (FS:1D = 81D9).</summary>
    private void RevealRecord(byte[] r)
    {
        if (Rules.OldAiMaps || r[0] == 0) return;   // no script of ARMY__00 (the jug 1Dh, the items) comes to 813E
        EnsureFog(); OriginalVisibilityRules.Reveal(FogMap, (byte)Map.Width, (byte)Map.Height, r[3], BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(4)), BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(8)), ArmyTemplate(r[0], r[0xe])[0x47], r[0x16]);
    }
    /// <summary>The journals before the version 30: the square round every object opens when its point comes to another cell, in the middle of a step, so a diagonal step opened also a corner it only touched.</summary>
    private void TickFog()
    {
        EnsureFog(); if (!Rules.OldAiMaps) return;
        foreach (var actor in Actors)
        {
            if (!actor.Alive || !Rules.OldLoad && actor.Record[0] == 0) continue;   // no script of ARMY__00 (the jug 1Dh, the items) comes to 813E
            var cell = actor.Cell;
            if (_revealedAt.TryGetValue(actor, out var last) && last == cell) continue;
            _revealedAt[actor] = cell;
            Reveal(actor);
        }
    }
    private readonly Dictionary<int, int> _colorTables = [];
    /// <summary>COLOR_NN.TAB number of an owner: byte 0 of its scenario slot record (LE:1 2F79..2F90). The rival copy uses
    /// the table of its own slot.</summary>
    public int ColorTable(int slot) => _colorTables.GetValueOrDefault(slot, 2);

    private SkirmishObjectPool BuildObjectPool(ScenarioData scenario, TemplatesData templates)
    {
        var sizes = new byte[_armyFiles.Count][];
        var flags = new uint[_armyFiles.Count][]; var health = new byte[_armyFiles.Count][]; var frames = new ushort[_armyFiles.Count][]; var scripts = new uint[_armyFiles.Count][];
        for (int a = 0; a < sizes.Length; a++)
        {
            var list = templates.Armies.TryGetValue(_armyFiles[a], out var armyData) ? armyData.Templates : [];
            sizes[a] = new byte[Math.Max(list.Length, 1)];
            for (int i = 0; i < list.Length; i++) sizes[a][i] = (byte)list[i].RuntimeRecordBytes;   // A758 and its first-fit walk take the size of a template from DAT[0] (movzx ecx, byte [edi] at A78C)
            flags[a] = new uint[sizes[a].Length];
            health[a] = new byte[sizes[a].Length]; frames[a] = new ushort[sizes[a].Length]; scripts[a] = new uint[sizes[a].Length];
            for (int i = 0; i < list.Length; i++)
            {
                var raw = Convert.FromHexString(list[i].RawRecordHex);
                if (raw.Length >= 0x44) flags[a][i] = BinaryPrimitives.ReadUInt32LittleEndian(raw.AsSpan(0x40));
                if (raw.Length >= 0x4a) { health[a][i] = raw[0x45]; frames[a][i] = BinaryPrimitives.ReadUInt16LittleEndian(raw.AsSpan(0x48)); scripts[a][i] = BinaryPrimitives.ReadUInt32LittleEndian(raw.AsSpan(0x3b)); }
            }
        }
        var pool = new SkirmishObjectPool(sizes, flags, health, frames, scripts);
        foreach (var slot in scenario.Slots)
            foreach (var obj in slot.Objects)
            {
                int army = _armyFiles.IndexOf(obj.TemplateFile);
                if (army < 0 || slot.SlotIndex is < 0 or >= SkirmishObjectPool.Owners || obj.TemplateIndex >= sizes[army].Length) continue;
                try { pool.Append(slot.SlotIndex, (byte)army, (byte)obj.TemplateIndex, obj, obj.RecordBytes); } catch (InvalidOperationException) { }
            }
        return pool;
    }

    public Skirmish(MapData map, ScenarioData scenario, TemplatesData templates, SkirmishRules rules)
    {
        _resolveMovement = ResolveMovementObject;
        _armyFiles = scenario.ArmyFiles.ToList(); _templateData = templates; if (rules.Grades) LightenChurch(templates);
        foreach (var s in scenario.Slots) _colorTables[s.SlotIndex] = Convert.FromHexString(s.RawRecordHex)[0];
        Map = map; Rules = rules; if (rules.AiLevel > 0) ImprovedAi = true; _properties = Convert.FromHexString(map.SegmentPropertiesHex);
        var snapshot = OriginalOccupancySnapshot.Build(map, scenario, templates);
        if (!snapshot.MatchesReference) throw new InvalidDataException("Scenario occupancy does not match its source profile");
        Occupancy = snapshot.Grid; _firstPass = true;
        foreach (var (reference, obj) in snapshot.References)
            _sourceMovementObjects[reference] = new(Convert.FromHexString(obj.RawRecordHex),
                Convert.FromHexString(templates.Armies[obj.TemplateFile].Templates[obj.TemplateIndex].RawRecordHex));
        ScenarioRival = rules.RivalSlot >= 0 && HasSettlement(scenario, rules.RivalSlot);
        foreach (var slot in scenario.Slots.Where(s => s.SlotIndex == rules.PlayerSlot || s.SlotIndex == rules.EnemySlot || ScenarioRival && s.SlotIndex == rules.RivalSlot || s.SlotIndex == rules.HordeSlot))
        foreach (var obj in slot.Objects)
        {
            bool horde = slot.SlotIndex == rules.HordeSlot;
            if (horde ? obj.TemplateFile is not ("ARMY__01.DAT" or "ARMY__02.DAT") : !rules.Units.ContainsKey(obj.TemplateName)) continue;
            if (slot.SlotIndex == rules.RivalSlot && obj.TemplateFile != "ARMY__02.DAT") continue;
            var template = templates.Armies[obj.TemplateFile].Templates[obj.TemplateIndex];
            var parameters = Convert.FromHexString(template.RawRecordHex);
            // the settlement of the horde (Teymur on map 3: ARMY__01 buildings and soldiers, ARMY__02 fences and gates) gets the rules of its own army, as the objects that arrive from another map
            SkirmishUnitRules? spec = !horde || obj.TemplateFile == "ARMY__02.DAT" ? rules.Units.GetValueOrDefault(obj.TemplateName) : SpecOf(obj.TemplateFile, template, parameters);
            if (spec == null) continue;   // the workers of the scenario too (the loader 2EA0 reads every record)
            Actors.Add(new SkirmishActor { Source = obj, Template = template, Parameters = parameters,
                Record = Convert.FromHexString(obj.RawRecordHex), Rules = spec, Team = slot.SlotIndex == rules.PlayerSlot ? 0 : slot.SlotIndex == rules.EnemySlot ? 1 : horde ? 3 : 2 });
        }
        SetUpGuidanceGrid(_guidance, map.Width, map.Height);
        foreach (var actor in Actors.Where(a => !a.Structure)) actor.Route.Attach(_routes, actor.Record);
        ObjectPool = BuildObjectPool(scenario, templates);
        InitializeEconomy(scenario, templates);
        InitializePopulation(scenario);
        InitializeDiplomacy(scenario);
        InitializeProduction();
        if (rules.RivalSlot >= 0 && !ScenarioRival) CreateRival(scenario, templates);   // the observation adapter of the first map; a settlement of the scenario is loaded above
        InitializeAi(scenario, templates); KeepHordeStart(scenario);
        InitializeHorde(scenario);
        InitializeFauna(scenario, templates);
        InitializeBirds(scenario, templates);
        InitializeScenery(scenario, templates);
        HasObjective = Objective != SkirmishActor.Nobody;
        InitializePhantoms(scenario, templates);
        InitializeStoryObjects(scenario, templates);
        InitializePits(scenario);
        InitializeRockfalls(scenario);
        InitializeOtherAiBlocks();   // 1E53A for the participants outside the AI and the player, once their objects are loaded
        if (!Rules.OldVoice) VoiceWithSound.CopyTo(VoicePhase, 0);
        if (Rules.OldLoad) StartBuildingScripts(); else LoadWind(default);
        EnsureFog();   // [18DA] is closed until the first walk of the objects opens it (81D9)
        Log("Выделите войско и атакуйте красный замок. Берегите предводителя.");
    }
    // The fallen stay in Actors with Alive = false, so an index over the list is extended lazily with the new tail. An object that leaves the list (98CC: an item, a jug, a captive) goes through RemoveActor.
    private readonly Dictionary<uint, SkirmishActor> _actorIndex = [];
    private int _actorsIndexed;
    // Index of the actors by their record array (the AI addresses units by record): extended lazily with the tail like the id index.
    private readonly Dictionary<byte[], SkirmishActor> _recordIndex = new(ReferenceEqualityComparer.Instance);
    private int _recordsIndexed;
    internal SkirmishActor? ActorOfRecord(byte[] record)
    {
        for (; _recordsIndexed < Actors.Count; _recordsIndexed++) _recordIndex.TryAdd(Actors[_recordsIndexed].Record, Actors[_recordsIndexed]);
        return _recordIndex.TryGetValue(record, out var actor) ? actor : null;
    }
    /// <summary>G196: enables zero-behavior-change O(1) indexes and allocation-free tick paths; toggled to false only by parity checks in <c>remake-tick</c>.</summary>
    [field: ImageSkip] internal bool FastTick { get; set; } = true;   // G196
    [ImageSkip] private Dictionary<uint, (SkirmishActor Actor, MovementObject Obj)>? _liveMovementIndex;   // G196
    [ImageSkip] private int _liveMovementIndexed;   // G196
    private void SyncLiveMovementIndex()
    {
        var map = _liveMovementIndex ??= new Dictionary<uint, (SkirmishActor, MovementObject)>(Math.Max(64, Actors.Count));
        for (; _liveMovementIndexed < Actors.Count; _liveMovementIndexed++)
        {
            var a = Actors[_liveMovementIndexed];
            map.TryAdd(a.Id, (a, new MovementObject(a.Record, a.Parameters)));
        }
    }
    internal SkirmishActor? FindLiveActor(uint id)
    {
        SyncLiveMovementIndex();
        return _liveMovementIndex!.TryGetValue(id, out var entry) ? entry.Actor : null;
    }
    private MovementObject? FindLiveMovement(uint id)
    {
        SyncLiveMovementIndex();
        if (!_liveMovementIndex!.TryGetValue(id, out var entry)) return null;
        if (!ReferenceEquals(entry.Obj.Template, entry.Actor.Parameters) || !ReferenceEquals(entry.Obj.Record, entry.Actor.Record))
        {
            entry.Obj = new MovementObject(entry.Actor.Record, entry.Actor.Parameters);
            _liveMovementIndex[id] = entry;
        }
        return entry.Obj;
    }
    [ImageSkip] private List<SkirmishActor>? _structuresCache;   // G196
    [ImageSkip] private int _structuresIndexed;   // G196
    internal List<SkirmishActor> StaticStructures()
    {
        var list = _structuresCache ??= new List<SkirmishActor>(32);
        for (; _structuresIndexed < Actors.Count; _structuresIndexed++)
        {
            var a = Actors[_structuresIndexed];
            if (a.Structure || (a.Parameters.Length > 0x43 && (BinaryPrimitives.ReadUInt32LittleEndian(a.Parameters.AsSpan(0x40)) & 0x0a) != 0))
                list.Add(a);
        }
        return list;
    }
    internal ulong ComputeStaticWorldSignature()   // G196: fast O(structures) signature for static passability cache invalidation
    {
        ulong h = (ulong)TerrainRevision * 0x9E3779B97F4A7C15ul;
        var structs = StaticStructures();
        h ^= (ulong)structs.Count * 0xBF58476D1CE4E5B9ul;
        int w = Map.Width, area = w * Map.Height;
        var occ = Occupancy.Cells;
        for (int i = 0; i < structs.Count; i++)
        {
            var s = structs[i];
            uint f = s.Parameters.Length > 0x43 ? BinaryPrimitives.ReadUInt32LittleEndian(s.Parameters.AsSpan(0x40)) & 0x0au : 0;
            bool above = s.Parameters.Length > 0x46 && (sbyte)s.Record[0x19] > (sbyte)s.Parameters[0x46];
            uint x = BinaryPrimitives.ReadUInt32LittleEndian(s.Record.AsSpan(4)) >> 5;
            uint y = BinaryPrimitives.ReadUInt32LittleEndian(s.Record.AsSpan(8)) >> 5;
            int occIdx = (s.Record[0x0d] & 3) * area + (int)y * w + (int)x;
            bool onOcc = (uint)occIdx < (uint)occ.Length && occ[occIdx] == s.Id;
            ulong v = s.Id ^ ((ulong)x << 20) ^ ((ulong)y << 28) ^ ((ulong)f << 36) ^ (above ? 1ul << 44 : 0) ^ (onOcc ? 1ul << 45 : 0) ^ ((ulong)s.Parameters[0x3f] << 46) ^ ((ulong)(s.Record[0x0d] & 3) << 54);
            h = (h ^ v) * 0x94D049BB133111EBul;
        }
        return h;
    }
    private const ushort FlagWorkerPit = 1 << 0, FlagStructure = 1 << 1, FlagMageUnit = 1 << 2, FlagBewitched = 1 << 3,
        FlagInvincible = 1 << 4, FlagFauna0 = 1 << 5, FlagChained = 1 << 6, FlagBird = 1 << 7,
        FlagSiege = 1 << 8, FlagBrainLed = 1 << 9, FlagValid = 0x8000;
    /// <summary>31.12: a world read from its image is made without its constructor (WorldImage), so the fields it does not keep lose their initial values: FastTick came back off,
    /// and the loaded world searched its long routes by the slow branch while the journal of the same world ran the fast one (the tour of Олег 1→2→1 found them apart). Set them as a new world has them.</summary>
    internal void TakeSkippedDefaults()
    {
        FastTick = true; _walkChainActorsCount = _walkChainScriptsCount = -1; _pickUpdate = -1; _pickCount = -1;
    }
    private byte FastBrainModeBits() => (byte)((OriginalBrain ? 1 : 0) | (BirdBrain ? 2 : 0) | (FaunaBrain ? 4 : 0) | (MageBrain ? 8 : 0));
    internal ushort EnsureActorFastCache(SkirmishActor actor)   // G196: caches static per-actor predicates and BrainHandlers once per parameter/army version
    {
        byte modes = FastBrainModeBits();
        if ((actor.FastKindFlags & FlagValid) != 0 && ReferenceEquals(actor.FastCachedParams, actor.Parameters) && actor.FastCachedArmy == actor.Record[0] && actor.FastCachedModes == modes)
            return actor.FastKindFlags;
        ushort flags = FlagValid;
        if (IsWorkerPit(actor)) flags |= FlagWorkerPit;
        bool isStruct = actor.Structure;
        if (isStruct) flags |= FlagStructure;
        if (IsMageUnit(actor)) flags |= FlagMageUnit;
        if (IsBewitched(actor)) flags |= FlagBewitched;
        if (IsInvincible(actor)) flags |= FlagInvincible;
        if (actor.Source.TemplateFile == FaunaFile && actor.Source.TemplateIndex == 0) flags |= FlagFauna0;
        if (actor.Source.TemplateFile == "ARMY__01.DAT" && actor.Parameters.Length > 0x3e && BinaryPrimitives.ReadUInt32LittleEndian(actor.Parameters.AsSpan(0x3b)) == 0xf64) flags |= FlagChained;
        if (IsBird(actor)) flags |= FlagBird;
        if (SiegeScript(actor)) flags |= FlagSiege;
        var handlers = BrainHandlers(actor);
        actor.FastBrainHandlers = handlers;
        if (OriginalBrain && !actor.Worker && !isStruct && ((Engages(actor) && !actor.Scenery && handlers != null) || MageLed(actor))) flags |= FlagBrainLed;
        actor.FastCachedParams = actor.Parameters;
        actor.FastCachedArmy = actor.Record[0];
        actor.FastCachedModes = modes;
        actor.FastKindFlags = flags;
        return flags;
    }
    /// <summary>Takes an object out of <see cref="Actors"/>. The list gets shorter, so both indexes are brought to its end first: otherwise the next object created would stand before their mark and never be found.</summary>
    private void RemoveActor(SkirmishActor actor)
    {
        ActorOf(0); ActorOfRecord(actor.Record);
        if (Actors.Remove(actor)) { _actorsIndexed = Actors.Count; _recordsIndexed = Actors.Count; _liveMovementIndex = null; _liveMovementIndexed = 0; _structuresCache = null; _structuresIndexed = 0; _walkChainActorsCount = -1; }   // G196
    }
    /// <summary>Who stands on the cell for 982B (FS:A1): the killed too, until the turn in which he falls (90E9) takes him off the planes. A second arrow of the same pass strikes him with a spark. The journals before the version 16 see the living only.</summary>
    internal SkirmishActor? FindStanding(uint id) => Find(id) ?? (!Rules.OldLostShot && _actorIndex.TryGetValue(id, out var fallen) && (StruckDown(fallen) || fallen.Collapsing && !fallen.Removed) ? fallen : null);
    public SkirmishActor? Find(uint id)
    {
        for (; _actorsIndexed < Actors.Count; _actorsIndexed++) _actorIndex.TryAdd(Actors[_actorsIndexed].Id, Actors[_actorsIndexed]);   // the first of equal ids, as before
        return _actorIndex.TryGetValue(id, out var actor) && actor.Alive ? actor : null;
    }
    /// <summary>The record behind a reference whether its object lives or not: 98DB only unlinks a dead object from its participant's chain and
    /// leaves its 64 bytes in the pool, so 93AD/93DF read the last X, Y and +0D of a target that is gone (docs/dead-target-swing-audit.md, G30).
    /// The references of the port are not reused, so A758's reuse of the slot by a new object of the same owner does not arise.</summary>
    internal byte[]? RecordOf(uint id) => ActorOf(id)?.Record;
    /// <summary>The object behind a reference, living or dead (<see cref="Find"/> gives the living only).</summary>
    internal SkirmishActor? ActorOf(uint id)
    {
        if (id is >= OldRecordIds and < OldRecordIds + 0x1000000) return _oldRecords.GetValueOrDefault((int)(id - OldRecordIds));   // the address of a record D1BA has copied away
        for (; _actorsIndexed < Actors.Count; _actorsIndexed++) _actorIndex.TryAdd(Actors[_actorsIndexed].Id, Actors[_actorsIndexed]);
        return _actorIndex.GetValueOrDefault(id);
    }
    public bool Inside(Vector2I cell) => cell.X >= 0 && cell.Y >= 0 && cell.X < Map.Width && cell.Y < Map.Height;
    public void Log(string text) { Events.Add(text); if (Events.Count > 5) Events.RemoveAt(0); }
    public Rect2 Bounds(SkirmishActor a)
    {
        if (!a.Structure) return new(a.Position - Vector2.One * 15, Vector2.One * 30);
        var size = new Vector2I(a.Parameters[3], a.Parameters[4]);
        return new Rect2((Vector2)((a.Cell - size / 2) * 32), (Vector2)(size * 32));
    }
    private Rect2 HitBounds(SkirmishActor actor)
    {
        var preview = actor.Template.Preview;
        var image = new Rect2(SkirmishMain.OriginalAnchor(actor, preview.Width, preview.Height), new Vector2(preview.Width, preview.Height));   // the frame as 1D3A4 draws it
        return Bounds(actor).Merge(image).Grow(actor.Structure ? 0 : 3);
    }
    private float Distance(Vector2 position, SkirmishActor target)
    {
        if (!target.Structure) return position.DistanceTo(target.Position);
        var box = Bounds(target);
        return position.DistanceTo(new Vector2(Mathf.Clamp(position.X, box.Position.X, box.End.X), Mathf.Clamp(position.Y, box.Position.Y, box.End.Y)));
    }
    internal byte TerrainByte(Vector2I cell) => _properties[(int)(Map.Cells[cell.Y * Map.Width + cell.X] & 0xffff) * 8];
    internal byte[] ResolveMovementRecord(uint reference) => ResolveMovementObject(reference).Record;
    internal string ArmyFileName(byte army) => _armyFiles.Count > army ? _armyFiles[army] : $"army {army}";
    private readonly Dictionary<(byte, int), byte[]> _armyTemplates = [];
    /// <summary>The template record of an army (index of the list of the army files of the scenario) by its number.</summary>
    internal byte[] ArmyTemplate(byte army, int index)
    {
        if (_armyTemplates.TryGetValue((army, index), out var found)) return found;
        var file = _armyFiles.Count > army ? _armyFiles[army] : throw new ActionNotDriven($"army {army} without a file");
        return _armyTemplates[(army, index)] = Convert.FromHexString(_templates.Armies[file].Templates[index].RawRecordHex);
    }
    internal byte[] ResolveMovementObjectTemplate(uint reference) => ResolveMovementObject(reference).Template;
    internal MovementObject ResolveMovementObject(uint reference)
    {
        // Runtime records override the initial snapshot, including worker template changes.
        if (FastTick)   // G196
        {
            if (FindLiveMovement(reference) is { } live) return live;
            if (_sourceMovementObjects.TryGetValue(reference, out var src)) return src;
            if (ActorOf(reference) is { } gone) return new(gone.Record, gone.Parameters);
            throw new InvalidDataException($"Unknown movement reference {reference:X}");
        }
        var actor = Actors.FirstOrDefault(a => a.Id == reference);
        if (actor != null) return new(actor.Record, actor.Parameters);
        if (_sourceMovementObjects.TryGetValue(reference, out var obj)) return obj;
        if (ActorOf(reference) is { } left) return new(left.Record, left.Parameters);
        throw new InvalidDataException($"Unknown movement reference {reference:X}");
    }
    private static readonly int[] StepDirectionLookup = [7, 0, 1, 6, -1, 2, 5, 4, 3];   // G196: (dy+1)*3 + (dx+1) -> index in StepDirections
    private static int StepDirectionIndex(int dx, int dy) => StepDirectionLookup[(Math.Sign(dy) + 1) * 3 + (Math.Sign(dx) + 1)];
    /// <summary>809D, the contact answer (DL = 3): BB26 takes the record in the cell one footprint away in the direction of the step; a living one (health +19 above 0) is struck down (+19 = 0, +17 = (+17 and E0h) or 11h).</summary>
    private void Trample(SkirmishActor actor, Vector2I cell)
    {
        var here = new Vector2I((int)(BinaryPrimitives.ReadUInt32LittleEndian(actor.Record.AsSpan(4)) >> 5), (int)(BinaryPrimitives.ReadUInt32LittleEndian(actor.Record.AsSpan(8)) >> 5));
        int d = FastTick ? StepDirectionIndex(cell.X - here.X, cell.Y - here.Y) : Array.IndexOf(StepDirections, (cell - here).Sign()); if (d < 0) return;   // G196
        byte column = unchecked((byte)(here.X + (sbyte)(byte)(actor.Parameters[3] * StepDirections[d].X))), row = unchecked((byte)(here.Y + (sbyte)(byte)(actor.Parameters[4] * StepDirections[d].Y)));
        if (row >= Occupancy.Height || column >= Occupancy.Width) return;
        uint reference = Occupancy.Cells[(actor.Record[0x0d] & 3) * Occupancy.Width * Occupancy.Height + (ushort)(row * Occupancy.Width) + column];
        if (reference == 0) return;
        var o = ResolveMovementObject(reference).Record;
        if ((sbyte)o[0x19] <= 0) return;
        if (ExtendedReceiver?.Invoke(o, int.MaxValue) != true) o[0x19] = 0; // C167: a crush is explicitly lethal.
        o[0x17] &= 0xe0; o[0x17] |= 0x11;
    }
    /// <summary>7A36: is the cell next to the unit in the direction free, and where is the first blocker (<see cref="OriginalMovementAdmission.ProbeNeighbour"/>).</summary>
    internal (bool Free, uint Pointer) ProbeNeighbour(SkirmishActor actor, int direction) =>
        OriginalMovementAdmission.ProbeNeighbour(Occupancy.Width, Occupancy.Height, Map.Cells, _properties, Occupancy.Cells, actor.Record, actor.Parameters, (byte)direction,
            StepMask(actor, actor.Record[3] < Diplomacy.Count ? Diplomacy.Hostile[actor.Record[3]] : 0, actor.Cell.X + StepDirections[direction & 7].X - actor.Parameters[3] / 2, actor.Cell.Y + StepDirections[direction & 7].Y - actor.Parameters[4] / 2), _resolveMovement, actor.Id);
    private static readonly Vector2I[] StepDirections = [new(0, -1), new(1, -1), new(1, 0), new(1, 1), new(0, 1), new(-1, 1), new(-1, 0), new(-1, -1)];
    public bool CanStand(SkirmishActor actor, Vector2I cell) => StepAdmission(actor, cell) == 0;
    /// <summary>The admission code of a step as 7C63 gives it (DL: 0 free, 1 and 2 wait, 3 contact, FFh blocked). A walker stands in two cells of the plane from the start of its step (43B7 at 8114) to the middle of it (9B0D), so its next cell answers by its record like the one it is leaving.</summary>
    public byte StepAdmission(SkirmishActor actor, Vector2I cell)
    {
        if (!Inside(cell) || FireStops(actor, cell) || !LegendMayEnter(actor, cell)) return 0xff; // C167
        byte fw = actor.Parameters[3], fh = actor.Parameters[4];
        if (FastTick && fw == 1 && fh == 1)   // G196: inline 1x1 ProbeArea (exact parity with OriginalMovementAdmission.ProbeArea)
        {
            int layer = actor.Record[0x0d] & 3;
            if (layer < 3)
            {
                int w = Occupancy.Width, h = Occupancy.Height, area = w * h;
                int x = cell.X, y = cell.Y;
                if ((uint)x < (uint)w && (uint)y < (uint)h)
                {
                    int idx = y * w + x;
                    var occ = Occupancy.Cells;
                    var tmpl = actor.Parameters;
                    byte code = 0;
                    uint reference = occ[layer * area + idx];
                    if (reference != 0 && reference != actor.Id)
                    {
                        var other = ResolveMovementObject(reference);
                        var rec = other.Record; var param = other.Template;
                        byte owner = rec[3];
                        uint warMask = StepMask(actor, actor.Record[3] < Diplomacy.Count ? Diplomacy.Hostile[actor.Record[3]] : 0, x, y);
                        bool skip = false;
                        if ((warMask & (1u << owner)) != 0)
                        {
                            code = 3;
                            if (tmpl[0x3f] - param[0x3f] >= 10) skip = true;
                        }
                        if (!skip)
                        {
                            if ((BinaryPrimitives.ReadUInt32LittleEndian(param.AsSpan(0x40)) & 8) != 0) return 0xff;
                            code = 1;
                            if ((rec[0x14] & 0x40) == 0)
                            {
                                if ((rec[0x2d] >> 4) != 2 || rec[0x24] == 2) return 0xff;
                                int hxF = (int)(BinaryPrimitives.ReadUInt32LittleEndian(actor.Record.AsSpan(4)) >> 5);
                                int hyF = (int)(BinaryPrimitives.ReadUInt32LittleEndian(actor.Record.AsSpan(8)) >> 5);
                                int stepF = StepDirectionIndex(x - hxF, y - hyF);
                                if (((rec[0x25] + 4) & 7) == (stepF < 0 ? 0 : stepF)) code = 2;
                            }
                        }
                    }
                    int prop = (int)(Map.Cells[idx] & 65535) * 8;
                    byte terrain = _properties[prop], val = tmpl[0x58 + (terrain & 15)];
                    byte adj = (val & 128) != 0 ? (byte)(val & 127) : unchecked((byte)(val - (terrain >> 3)));
                    if ((sbyte)adj <= 0)
                    {
                        if (layer != 1 || occ[idx] == 0) return 0xff;
                        var sup = ResolveMovementObject(occ[idx]);
                        if ((BinaryPrimitives.ReadUInt32LittleEndian(sup.Template.AsSpan(0x40)) & 2) == 0 ||
                            (sbyte)sup.Record[0x19] <= (sbyte)sup.Template[0x46] || sup.Template[0x3f] < tmpl[0x3f]) return 0xff;
                    }
                    return code;
                }
            }
        }
        byte left = unchecked((byte)(cell.X - fw / 2)), top = unchecked((byte)(cell.Y - fh / 2));
        // 7C63 reads the war mask of the owner (97A + F5 * owner + 12 = Diplomacy.Hostile) and the direction of the step.
        int hx = (int)(BinaryPrimitives.ReadUInt32LittleEndian(actor.Record.AsSpan(4)) >> 5), hy = (int)(BinaryPrimitives.ReadUInt32LittleEndian(actor.Record.AsSpan(8)) >> 5);
        int step = FastTick ? StepDirectionIndex(cell.X - hx, cell.Y - hy) : Array.IndexOf(StepDirections, (cell - new Vector2I(hx, hy)).Sign());   // G196
        uint warMaskSlow = StepMask(actor, actor.Record[3] < Diplomacy.Count ? Diplomacy.Hostile[actor.Record[3]] : 0, left, top);
        var result = OriginalMovementAdmission.ProbeArea(Occupancy.Width, Occupancy.Height, Map.Cells, _properties,
            Occupancy.Cells, actor.Parameters, actor.Record[0x0d], left, top, (byte)(step < 0 ? 0 : step), warMaskSlow, _resolveMovement, actor.Id);
        return result.Code;
    }
    private static IEnumerable<Vector2I> FootprintCells(SkirmishActor actor, Vector2I center)
    {
        int fw = actor.Parameters[3], fh = actor.Parameters[4];
        for (int y = center.Y - fh / 2; y < center.Y - fh / 2 + fh; y++)
        for (int x = center.X - fw / 2; x < center.X - fw / 2 + fw; x++) yield return new(x, y);
    }
    private byte[] _searchCache = [];   // reused between searches (a fresh map-sized array per search cost allocations)
    /// <summary>ADAPTER (docs/route-failure.md, C155): 73F5 runs forever when the cell of the walker has become forbidden under him (the forest under a bear changed on the update 14365 of
    /// the map 1, seed 10) and only one neighbour is free: the original hangs in 75A5. The port stops it at its guard; here that is «no way», the walker stands and searches again later.</summary>
    internal static OriginalRouteSearchResult SafeFind(OriginalRouteSearch search, byte width, byte height, byte footprintWidth, byte footprintHeight, RouteCell start, RouteCell target, Func<byte, byte, byte, bool> admit)
    {
        try { return search.Find(width, height, footprintWidth, footprintHeight, start, target, admit); }
        catch (InvalidDataException) { SearchLoops++; return new OriginalRouteSearchResult(false, [], start); }
    }
    /// <summary>How many searches ran into the endless loop of 75A5 (for the checks).</summary>
    public static int SearchLoops { get; private set; }
    internal List<Vector2I> SearchPath(SkirmishActor actor, Vector2I goal)
    {
        if (!ProfileOn) return SearchPathCore(actor, goal);   // G196
        long t0 = P0(); var res = SearchPathCore(actor, goal); P1("u.search", t0); return res;
    }
    private List<Vector2I> SearchPathCore(SkirmishActor actor, Vector2I goal)
    {
        // A goal off the map is a wrapped byte of +22/+23 (a retreat past the edge): 73F5 searches the way to it all the same and goes as near as it can (docs/siege.md).
        bool off = !Inside(goal);
        if (!Inside(actor.Cell) || off && (Rules.OldSiege || (byte)goal.X != goal.X || (byte)goal.Y != goal.Y)) return [actor.Cell];
        int fw = actor.Parameters[3], fh = actor.Parameters[4];
        var offset = new Vector2I(fw / 2, fh / 2);
        var start = actor.Cell - offset;
        if (_searchCache.Length != Map.Width * Map.Height) _searchCache = new byte[Map.Width * Map.Height]; else Array.Clear(_searchCache);
        var cache = _searchCache;
        bool Admit(byte left, byte top, byte direction)
        {
            if (left > Map.Width - fw || top > Map.Height - fh) return false;
            int index = top * Map.Width + left;
            if (cache[index] == 0) cache[index] = (OriginalBrain ? StepAdmission(actor, new Vector2I(left, top) + offset) != 0xff :   // 7D4C: BL = [1F0A] (0 free, 1 a moving or commanded occupant, 2 head-on, 3 hostile) with ZF set, FFh with ZF clear; the callers (74FE, 75A5) test only JNE, so codes 0..3 are admitted
                 CanStand(actor, new Vector2I(left, top) + offset)) ? (byte)1 : (byte)2;
            return cache[index] == 1;
        }
        List<Vector2I> NativePath(Vector2I destination)
        {
            // The search consumes top-left coordinates; UI orders address the anchor cell.
            var end = destination - offset;
            // A top-left outside the map (a unit at the edge with a large footprint, a goal beyond the edge): no route (the contour search accepts only valid top-lefts).
            if (!Rules.OldSiege) end = new((byte)end.X, (byte)end.Y);   // 74CB..: the corner is counted in bytes
            if (start.X < 0 || start.Y < 0 || start.X > Map.Width - fw || start.Y > Map.Height - fh) return [actor.Cell];
            if (Rules.OldSiege && (end.X < 0 || end.Y < 0 || end.X > Map.Width - fw || end.Y > Map.Height - fh)) return [actor.Cell];
            var result = SafeFind(_search, Occupancy.Width, Occupancy.Height, (byte)fw, (byte)fh,
                new((byte)start.X, (byte)start.Y), new((byte)end.X, (byte)end.Y), Admit);
            var path = new List<Vector2I> { actor.Cell };
            foreach (byte direction in result.Directions)
            {
                var delta = OriginalRouteSearch.Deltas[direction];
                path.Add(path[^1] + new Vector2I(delta.X, delta.Y));
            }
            return path;
        }
        if (LongRoutes && !off) return SearchLongPath(actor, goal, Admit, NativePath);   // G194
        bool guided = !off && ProvisionalGuidance && FlowHelps(actor);
        if (!guided) actor.GuidanceGoal = null;   // also when the mode of the AI has changed on the way
        if (actor.GuidanceGoal != goal)
        {
            actor.GuidanceGoal = null;
            var native = NativePath(goal);
            if (native.Count > 1 && native[^1] != actor.Cell && !(guided && GoesRound(actor, goal, native[^1]))) return native;
            // The original (7FF0 -> 73F5) walks the partial path and searches again from the new cell; when the search gives no step the unit stops (80A2).
            // The provisional AStar guidance below is a port-only adaptation of the improved mode (docs/reference-run.md: oracle on the live original).
            if (!guided) return native;
            // Beside a goal he cannot stand on there is no nearer cell: the unit rests, as in the original, instead of going round to another neighbour (docs/move-order.md).
            if (!Rules.OldMoveCell && Math.Max(Math.Abs(goal.X - actor.Cell.X), Math.Abs(goal.Y - actor.Cell.Y)) == 1 && !CanStand(actor, goal)) return native;
            actor.GuidanceGoal = goal;
        }
        // Provisional distant-order guidance. Do not present these waypoints as recovered AI.
        GuidedRouteSearches++; if (actor.Team != 0) GuidedAiSearches++;
        // The blocked-cell grid of a footprint class is shared by all searches of that class and rebuilt every few seconds (the build costs a CanStand per cell).
        var key = (fw, fh, actor.Record[0x0d] & 3);
        if (!_guidanceGrids.TryGetValue(key, out var entry) || Elapsed - entry.At > GuidanceRefresh)
        {
            var grid = entry.Grid ?? NewGuidanceGrid(Map.Width, Map.Height);
            for (int y = 0; y < Map.Height; y++) for (int x = 0; x < Map.Width; x++)
                grid.SetPointSolid(new(x, y), !CanStand(actor, new(x, y)));
            _guidanceGrids[key] = entry = (grid, Elapsed);
        }
        entry.Grid.SetPointSolid(actor.Cell, false);
        if (CanStand(actor, goal)) entry.Grid.SetPointSolid(goal, false);
        var guide = GuidanceWay(entry.Grid, actor.Cell, goal);
        if (guide.Count == 0 && !Rules.OldCircles) guide = GuidanceWay(StandingGrid(actor, goal), actor.Cell, goal);
        for (int i = Math.Min(16, guide.Count - 1); i > 0; i--)
        {
            var native = NativePath(guide[i]);
            if (native.Count > 1 && native[^1] == guide[i]) return native;
        }
        return [actor.Cell];
    }
    /// <summary>ADAPTER, an exception the user asked for (25.12, «Убрать хождение кругами»; docs/route-circles.md): 73F5 looks 16 cells far, and between two dead ends the original walks a far order round and round for ever. The search depends on
    /// the cell and the goal alone, so a way that ends where a search for the same goal has already started closes such a circle: the guidance of the port leads the unit from here. The goal itself is no circle. Only for the units
    /// <see cref="FlowHelps"/> helps: those of the original AI go round as in the original.</summary>
    private bool GoesRound(SkirmishActor actor, Vector2I goal, Vector2I end)
    {
        if (Rules.OldCircles) return false;
        if (actor.SearchedGoal != goal) { actor.SearchedGoal = goal; actor.SearchedFrom.Clear(); }
        if (!actor.SearchedFrom.Contains(actor.Cell)) actor.SearchedFrom.Add(actor.Cell);
        if (end == goal || !actor.SearchedFrom.Contains(end)) return false;
        CirclesLeft++; actor.SearchedFrom.Clear(); return true;
    }
    /// <summary>ADAPTER (docs/route-circles.md): the guidance grid without the units, for a goal the first one gives no way to. A troop in a narrow passage half the map away is a wall for that one, and the unit stood where it was for good;
    /// the units move on, and the search of the original does not take the ones that walk or fight for walls either. Made again every two seconds.</summary>
    private AStarGrid2D StandingGrid(SkirmishActor actor, Vector2I goal)
    {
        byte fw = actor.Parameters[3], fh = actor.Parameters[4]; var key = ((int)fw, (int)fh, actor.Record[0x0d] & 3 | 4);
        if (!_guidanceGrids.TryGetValue(key, out var entry) || Elapsed - entry.At > 2)
        {
            var grid = entry.Grid ?? NewGuidanceGrid(Map.Width, Map.Height); var cells = Occupancy.Cells.ToArray(); var units = new Dictionary<uint, bool>();
            for (int i = 0; i < cells.Length; i++)
            {
                if (cells[i] == 0) continue;
                if (!units.TryGetValue(cells[i], out bool unit)) units[cells[i]] = unit = ActorOf(cells[i]) is { Structure: false, Scenery: false };
                if (unit) cells[i] = 0;
            }
            for (int y = 0; y < Map.Height; y++) for (int x = 0; x < Map.Width; x++)
                grid.SetPointSolid(new(x, y), x < fw / 2 || y < fh / 2 || x - fw / 2 + fw > Map.Width || y - fh / 2 + fh > Map.Height || OriginalMovementAdmission.ProbeArea(Occupancy.Width, Occupancy.Height, Map.Cells, _properties,
                    cells, actor.Parameters, actor.Record[0x0d], (byte)(x - fw / 2), (byte)(y - fh / 2), 0, 0, _resolveMovement, actor.Id).Code != 0);
            _guidanceGrids[key] = entry = (grid, Elapsed);
        }
        entry.Grid.SetPointSolid(actor.Cell, false); if (CanStand(actor, goal)) entry.Grid.SetPointSolid(goal, false); return entry.Grid;
    }
    /// <summary>The way of the guidance to the goal or, when there is none, to the nearest cell from which the grid has a way (the rings 1..8, row by row). The goal of an attack is the cell of the target (a building, a unit): the cells
    /// around it are closed (the footprint, the walls); the original's search also ends at the nearest point.
    /// A search that fails visits everything the unit can reach, and a waiting unit repeats it in every update: a walled-in unit tried up to 288 cells (21.12: 80 ms), a carrier in the queue of a sawmill four and the whole map
    /// (24.12: 15 ms). So a cell in a small closed place is recognised from its own side, and after a few failures the reachable cells are found once. The result is the same (GuidanceWayChecks).</summary>
    internal static Godot.Collections.Array<Vector2I> GuidanceWay(AStarGrid2D grid, Vector2I from, Vector2I goal)
    {
        var closed = new HashSet<Vector2I>(); var none = new Godot.Collections.Array<Vector2I>();
        if (grid.IsInBoundsv(goal) && !grid.IsPointSolid(goal) && !ClosedPlace(grid, goal, from, closed)) { var way = grid.GetIdPath(from, goal); if (way.Count > 0) return way; }
        HashSet<Vector2I>? reachable = null; int failed = 0;
        for (int radius = 1; radius <= 8; radius++)
            for (int dy = -radius; dy <= radius; dy++)
                for (int dx = -radius; dx <= radius; dx++)
                {
                    if (Math.Max(Math.Abs(dx), Math.Abs(dy)) != radius) continue;
                    var near = goal + new Vector2I(dx, dy);
                    if (!grid.IsInBoundsv(near) || grid.IsPointSolid(near) || reachable?.Contains(near) == false || ClosedPlace(grid, near, from, closed)) continue;
                    var way = grid.GetIdPath(from, near);
                    if (way.Count > 0) return way;
                    if (++failed == 4) reachable = GuidanceReach(grid, from);
                }
        return none;
    }
    /// <summary>The cell lies in a closed place of at most 64 cells that does not hold <paramref name="from"/> (all its cells go into <paramref name="closed"/>): no way leads there.</summary>
    private static bool ClosedPlace(AStarGrid2D grid, Vector2I cell, Vector2I from, HashSet<Vector2I> closed)
    {
        if (closed.Contains(cell)) return true;
        var seen = new HashSet<Vector2I> { cell }; var queue = new Queue<Vector2I>(); queue.Enqueue(cell);
        while (queue.TryDequeue(out var at))
        {
            if (at == from || seen.Count > 64) return false;
            for (int dy = -1; dy <= 1; dy++) for (int dx = -1; dx <= 1; dx++)
            {
                var next = at + new Vector2I(dx, dy);
                if (!seen.Contains(next) && grid.IsInBoundsv(next) && !grid.IsPointSolid(next)) { seen.Add(next); queue.Enqueue(next); }
            }
        }
        closed.UnionWith(seen); return true;
    }
    /// <summary>The cells the guidance grid connects with the cell (the diagonals are always open, <see cref="NewGuidanceGrid"/>).</summary>
    private static HashSet<Vector2I> GuidanceReach(AStarGrid2D grid, Vector2I from)
    {
        var seen = new HashSet<Vector2I> { from }; var queue = new Queue<Vector2I>(); queue.Enqueue(from);
        while (queue.TryDequeue(out var at))
            for (int dy = -1; dy <= 1; dy++) for (int dx = -1; dx <= 1; dx++)
            {
                var next = at + new Vector2I(dx, dy);
                if (seen.Contains(next) || !grid.IsInBoundsv(next) || grid.IsPointSolid(next)) continue;
                seen.Add(next); queue.Enqueue(next);
            }
        return seen;
    }
    private bool Plan(SkirmishActor actor, Vector2I goal)
    {
        if (BrainLed(actor))
        {
            // 8CA1: the order is the point +22/+23 and the request of the walk (+2D high nibble 2); the route is searched by 7FA7 itself when the walk starts.
            if ((actor.Record[0x2d] & 15) == 2) actor.Route.Clear();
            actor.Record[0x22] = (byte)goal.X; actor.Record[0x23] = (byte)goal.Y; actor.Record[0x2d] = (byte)((actor.Record[0x2d] & 0x0f) | 0x20);
            actor.Record[0x14] = (byte)((actor.Record[0x14] & 0xc0) | 1);   // the script state 1: the action 8273 walks to the point (the next state 0 = idle after it)
            return true;
        }
        actor.Route.Clear();
        if (!CanStand(actor, goal) || goal == actor.Cell) return goal == actor.Cell;
        var route = SearchPath(actor, goal);
        return actor.Route.Set(route, LongRoutes);   // G194
    }
    /// <summary>The order of a button (46F7: 4755..4759, 6234: 6243..624C): +14 = (+14 &amp; 7) | 40h | 8 · the next state; the handler that runs now ends by the bit 40h at a point it may, and 8227 goes over to the state.
    /// +1C stays, as in the original: only the attack order writes it.</summary>
    private static void WriteOrder(SkirmishActor actor, byte order)
    {
        actor.Record[0x14] = (byte)(actor.Record[0x14] & 7 | order);
        actor.Target = BinaryPrimitives.ReadUInt32LittleEndian(actor.Record.AsSpan(0x1c));   // the mirror of +1C
    }
    /// <summary>The unit obeys the order bytes of <see cref="WriteOrder"/>: the soldiers under the brain and the workers led by their records.</summary>
    private bool TakesOrders(SkirmishActor actor) => actor.Worker
        ? RecordLed(actor) : BrainLed(actor);
    public int Move(IEnumerable<uint> ids, Vector2I destination)
    {
        LogOrder("Move", ids, destination.X, destination.Y);
        if (Paused || Outcome != "" || !Inside(destination)) return 0;
        int accepted = 0; var used = new HashSet<(Vector2I Cell, int Layer)>();
        var ordered = ids.Distinct().Select(Find).OfType<SkirmishActor>().Where(a => Commanded(a) && !a.Structure).ToList();
        foreach (var actor in ordered)
        {
            actor.TurncoatAim = 0;
            bool assigned = false;
            // 4DC8..4DD8: one unit gets the very cell of the click, whoever stands there; 7FA7 leads it to the nearest point. The rings around the service buildings stay out of it (docs/flow.md, the user's exception).
            if (!Rules.OldMoveCell && ordered.Count == 1 && TakesOrders(actor) && !IsServiceCell(destination, actor.Team))
            {
                actor.Target = 0; actor.Goal = destination; actor.ResumeGoal = null; actor.ReplanTimer = 0; actor.LastJob = null;
                actor.Record[0x22] = (byte)destination.X; actor.Record[0x23] = (byte)destination.Y; WriteOrder(actor, 0x48); accepted++; BeginMarch(actor, destination);
                continue;
            }
            // First pass keeps out of the rings around the service buildings (the way to a mine, a sawmill, the castle must stay open), the second takes any cell.
            for (int pass = 0; pass < 2 && !assigned; pass++)
            for (int radius = 0; radius <= 5 && !assigned; radius++)
            for (int y = -radius; y <= radius && !assigned; y++)
            for (int x = -radius; x <= radius && !assigned; x++)
            {
                var goal = destination + new Vector2I(x, y);
                if (pass == 0 && IsServiceCell(goal, actor.Team)) continue;
                if (FootprintCells(actor, goal).Any(c => used.Contains((c, actor.Record[0x0d] & 3))) || !CanStand(actor, goal)) continue;
                bool led = TakesOrders(actor);
                if (!led && !actor.Stepping && !Plan(actor, goal)) continue;
                actor.Target = 0; actor.Goal = goal; actor.ResumeGoal = null; actor.ReplanTimer = 0;
                actor.LastJob = null;
                if (led) { actor.Record[0x22] = (byte)goal.X; actor.Record[0x23] = (byte)goal.Y; WriteOrder(actor, 0x48); }
                else if (actor.Stepping) actor.Route.Clear();
                foreach (var cell in FootprintCells(actor, goal)) used.Add((cell, actor.Record[0x0d] & 3));
                assigned = true; accepted++; BeginMarch(actor, goal);
            }
        }
        Log(accepted > 0 ? $"Приказ движения: {accepted} отр. · цель отмечена на карте." : "До указанного места нет прохода.");
        return accepted;
    }
    public bool Attack(IEnumerable<uint> ids, uint targetId)
    {
        LogOrder("Attack", ids, (int)targetId);
        if (Paused || Outcome != "" || Find(targetId) is not { } foe || IsHidden(foe) || HiddenDragon(foe) || !Attackable(foe)) return false;
        if (ids.Distinct().Select(Find).OfType<SkirmishActor>().Any(a => Commanded(a) && !a.Structure && TakesAttack(a)) && !DeclareWarByOrder(foe)) return false;
        bool accepted = false;
        foreach (var actor in ids.Distinct().Select(Find).OfType<SkirmishActor>().Where(a => Commanded(a) && !a.Structure && TakesAttack(a)))
        {
            if (actor.Turncoat) { Stalk(actor, foe); accepted = true; continue; }
            if (actor.Worker) actor.LastJob = null;
            actor.Target = targetId; actor.Goal = null; actor.ResumeGoal = null; actor.ReplanTimer = 0; accepted = true;
            if (BrainLed(actor)) { BinaryPrimitives.WriteUInt32LittleEndian(actor.Record.AsSpan(0x1c), targetId); WriteOrder(actor, 0x50); }   // 485D..4864
            else actor.Route.Clear();
        }
        if (accepted) Log($"Атаковать: {Find(targetId)!.Source.TemplateName}. Отряды сами сблизятся.");
        return accepted;
    }
    /// <summary>The template has «Атаковать» (the slot 2, the mode 2): the soldiers and the empty worker, not the carriers 8FE and 9ED.</summary>
    private bool TakesAttack(SkirmishActor actor) => !actor.Worker || CanFell(actor);
    /// <summary>Settlement relations, war masks and message queues (docs/diplomacy.md).</summary>
    public DiplomacyState Diplomacy { get; private set; } = new(8);
    private OriginalDiplomacyRules _diplomacyRules = null!;
    private IQuestWorld ItemWorldForQuest => ItemWorld;
    private uint _warWarning;
    public bool AtWar(SkirmishActor a, SkirmishActor b) => LegendTracking && (a.LegendName != null || b.LegendName != null) ? a != b : Diplomacy.AtWar(a.Record[3], b.Record[3]); // C167: local hostility creates no national war.
    private void InitializeDiplomacy(ScenarioData scenario)
    {
        // The number of participants n is the first byte of the SCN header (2DF8: [6C6] = n, [1971] = n − 1); map 5 has nine, the others eight.
        int count = Math.Max(8, scenario.SlotCount);
        _lastSlot = count - 1;
        Diplomacy = new DiplomacyState(count);
        // 2EF1/2F60: participant +12 from SCN +0F and relations +B9 from SCN +3A (all zero on the first map).
        foreach (var slot in scenario.Slots.Where(s => s.SlotIndex < count))
        {
            var raw = Convert.FromHexString(slot.RawRecordHex);
            Diplomacy.Hostile[slot.SlotIndex] = BitConverter.ToUInt32(raw, 0x0f);
            for (int q = 0; q < 16 && q < count; q++) Diplomacy.Relations[slot.SlotIndex, q] = raw[0x3a + q];
        }
        // 26D6 (2646): every participant knows the last one from the start ([+B9 + [1971]] = 1).
        for (int p = 0; p < count; p++) Diplomacy.Relations[p, count - 1] = 1;
        _diplomacyRules = new OriginalDiplomacyRules(GameData.Read<OriginalDiplomacyData>("res://data/original_diplomacy.json"));
        // the dialog handlers (LE:1 F072..F5CE): the type they leave in the queue may differ from the one sent
        _diplomacyRules.QuestHandler = RunQuest; if (!Rules.OldMutiny) _diplomacyRules.WarPenalty = WarPenalty;
    }
    private byte RunQuest(uint handler, ushort regs, DiplomacyMessage record) => OriginalQuestRules.Run(ItemWorldForQuest, handler, (byte)(regs & 255), (byte)(regs >> 8), record.Other, record.Parameter, record.Type);
    /// <summary>4E6F..4E76: an attack order takes any object whose class [0D] has no bit 8 (DAT[40] 8000h: the traps, the stones, the items on the ground); the peaceful ones (class 2) ask for the war first (4F04).
    /// ADAPTER: the player's own objects are left out (the original strikes them too).</summary>
    public bool Attackable(SkirmishActor foe) => foe.Team != 0 && !foe.Turncoat && (PlayerObjectClass(foe) & 8) == 0;
    /// <summary>4F04..4F3B: an attack order on another settlement that is not at war first warns, a repeated order on the same
    /// object sends message 5 «Объявляю тебе войну» (F000 sets war both ways and lets third parties react).</summary>
    private bool DeclareWarByOrder(SkirmishActor foe)
    {
        if (LegendTracking && foe.LegendName != null) return true; // C167: attacking a local legend is not a declaration to a people.
        byte me = (byte)Rules.PlayerSlot, them = foe.Record[3];
        if ((PlayerObjectClass(foe) & 3) != 2) return true;   // 4EF9..4F02: the question only for [0D] & 3 = 2 (another owner, no war); an object of [1971] is struck without it
        if (_warWarning != foe.Id)
        {
            _warWarning = foe.Id;
            if (!Rules.OldWars)
            {   // 4F12..4F26: the message 93h «Нападение на обьект развяжет войну!» to the player himself, a waiting one is replaced
                for (int s = 0; s < 8; s++) if (Diplomacy.Queue[me, s] is { Type: 0x93 } m && m.Other == me) { Diplomacy.Queue[me, s].Type = 0xff; break; }
                Diplomacy.Time = WorldTime; _diplomacyRules.Send(Diplomacy, 0x93, me, me, 0, 0);
            }
            Log("Этот народ с вами не воюет. Повторите приказ атаки, чтобы объявить войну.");
            return false;
        }
        Diplomacy.Time = WorldTime;
        _diplomacyRules.Send(Diplomacy, 5, them, me, them, 0);
        if (Rules.OldWars && them == 6 && Rules.Fauna) _diplomacyRules.Send(Diplomacy, 5, 7, me, 7, 0);   // 21459 joins two participants only: the tame wolves (ARMY__05:4) belong to the hermit himself, the wolves 2 and the bears hunt everybody without a war
        Log("Вы объявили войну.");
        return Diplomacy.AtWar(me, them);
    }
    public void Stop(IEnumerable<uint> ids)
    {
        LogOrder("Stop", ids);
        if (Paused || Outcome != "") return;
        foreach (var actor in ids.Select(Find).OfType<SkirmishActor>().Where(Commanded))
        { actor.TurncoatAim = 0; actor.Target = 0; actor.Goal = null; actor.ResumeGoal = null; actor.LastJob = null; if (TakesOrders(actor)) WriteOrder(actor, 0x40); else actor.Route.Clear(); actor.JobText = "Без задания"; }
    }
    public void Advance(double delta)
    {
        if (Paused || Outcome != "") return;
        _accumulator += Math.Max(0, delta);
        double step = 1.0 / Rules.TicksPerSecond;
        // Retain time rather than discarding it when frame rate drops.
        int budget = 240;
        // A frame may spend at most FrameBudgetMs on world steps (a large army made steps slower than the frame, and the retained time
        // then ran ever more steps per frame); the time that does not fit is dropped beyond a quarter second, the game slows down instead of freezing.
        long frameStart = System.Diagnostics.Stopwatch.GetTimestamp();
        double limit = FrameBudgetMs * System.Diagnostics.Stopwatch.Frequency / 1000.0;
        // A small tolerance keeps whole-tick requests (n / TicksPerSecond) from losing a tick to rounding.
        int ran = 0;
        while (_accumulator >= step - 1e-9 && budget-- > 0 && Outcome == "")
        {
            _inTick = true; try { Tick(step); } finally { _inTick = false; }
            ran++; _accumulator -= step;
            if (LeaderExit) break;   // the leader leaves this map before the next update
            if (FrameBudgetMs > 0 && System.Diagnostics.Stopwatch.GetTimestamp() - frameStart > limit) { _accumulator = Math.Min(_accumulator, 0.25); break; }
        }
        UpdatesRun += ran; LogTicks(ran);
    }
    /// <summary>The wind (9E7D), updated on every running timer tick (9BF9); its vector drifts smoke and carries fire.</summary>
    /// <summary>Real milliseconds one frame may spend on world steps; 0 = unlimited (tests, headless runs).</summary>
    public double FrameBudgetMs { get; set; }
    private int _poolStep;   // 0 or 1: which of the two world steps of an update the pool scripts run in
    public WindState Wind;
    private byte _windTimer;   // [19E8]
    /// <summary>The corner cell of the view ([1906], [190A]) — set by the screen; the heal of 11B4E leaves the 14 × 14 cells from it alone.</summary>
    public Vector2I ViewCorner { get; set; }
    /// <summary>11B4E (every world step, after D3E5): ten random cells (9E41 × width, 9E55 × height, high bytes) outside the rectangle of 0Eh × 0Eh cells at <see cref="ViewCorner"/>: a cell whose tile has the subtype 3 (the crater of a
    /// stone, byte 1 of the descriptor &amp; 0Fh) is given a random surface of the subtype 0 again (CFAC AX = 0): out of sight the craters heal over.</summary>
    private void HealStep()
    {
        for (int n = 0; n < 10; n++)
        {
            byte cl = (byte)((_terrainCatalog.NextRandomByte() * (byte)Map.Width) >> 8), ch = (byte)((_terrainCatalog.NextSecondaryByte() * (byte)Map.Height) >> 8);
            int cell = ch * Map.Width + cl; if (cell >= Map.Cells.Length) continue;
            int tile = (int)(Map.Cells[cell] & 0xffff);
            if (tile * 8 + 1 >= _properties.Length || (_properties[tile * 8 + 1] & 0xf) != 3 || HealInView(cl, ch)) continue;   // the original asks for the view first; the answer matters for a crater only
            if (System.Environment.GetEnvironmentVariable("NOHEAL") == null && _terrainCatalog.Crater(Map.Cells, (byte)Map.Width, (byte)Map.Height, cl, ch, 0) > 0) TerrainRevision++;
        }
    }
    /// <summary>11B7B..11B9B: the cell lies on the screen of the player. The world depends on the camera here, and the camera is no order: the numbers of the craters that were kept because they were in view go into the
    /// save, and a replay answers the same for the same craters (as <see cref="SearchTimeUp"/> does for the clock). A save without them (before version 7) asks <see cref="ViewCorner"/>.</summary>
    private bool HealInView(byte cl, byte ch)
    {
        long n = _healCalls++; byte dl = (byte)ViewCorner.X, dh = (byte)ViewCorner.Y;
        bool inside = _healReplay != null ? _healReplay.Contains(n) : !(cl < dl || ch < dh || cl > (byte)(dl + 0x0d) || ch > (byte)(dh + 0x0d));
        if (inside) _healKept.Add(n);
        return inside;
    }
    private long _healCalls; private readonly List<long> _healKept = []; private HashSet<long>? _healReplay;
    /// <summary>The craters 11B4E met on the screen of the player, by the number of the question.</summary>
    public IReadOnlyList<long> HealKept => _healKept;
    /// <summary>9BF9 at the end of a world step: [19E8] rises and 9E7D moves the wind (twice per object update, once after each step of the pool).</summary>
    private void WindStep()
    {
        _windTimer++; _worldSteps++; Diplomacy.Time = WorldTime;   // [19E8], [1CA9]
        OriginalWindRules.Step(ref Wind, _windTimer, _terrainCatalog.NextRandomByte, _terrainCatalog.NextSecondaryByte);
    }
    /// <summary>The end of the loading 2D9E for the random streams and the wind: 2559..2563 have cleared the three indices, 2604..260E clear the wind [1C8E]/[1C92] and make one step 9E7D. No object of the scenario takes a byte (2EA0 runs no script),
    /// so a map begins with [19EB] = [19EC] = 1 when [19E8] = 0 and with zeros otherwise. The timer, the acceleration and the direction are those of the map the leader left (nothing clears them).</summary>
    private void LoadWind(WorldClock clock)
    {
        _terrainCatalog.RandomIndex = 0; _terrainCatalog.SecondaryIndex = 0; _aiRandom3 = 0;
        Wind = new WindState { AccelerationX = clock.WindX, AccelerationY = clock.WindY, Direction = clock.WindTo };
        OriginalWindRules.Step(ref Wind, clock.Wind, _terrainCatalog.NextRandomByte, _terrainCatalog.NextSecondaryByte);
    }
    /// <summary>[1C4F] = 2: 42BB has walked the objects in the last world step, so the next one has no walk. An update of the port is two world steps, the first of them with the walk; after an odd number of steps (11087(5) of an arrival,
    /// the end of the mission loop 319F in the step in which the leader left) it is the second step of the last walk, the walk and its first step instead, for the rest of the map (docs/campaign-time.md).</summary>
    public bool HalfStep { get; private set; }
    private void Tick(double dt)
    {
        UpdateStart(dt); LeaderExit = false; LeaderSent = null;
        bool second = HalfStep; if (second) WorldStep(1);
        if (!second || Outcome == "") { ObjectPass(dt); WorldStep(0); }
        HalfStep = second || LeaderExit;   // the loop 319F ends with the step in which the leader left: its second step belongs to the next mission
        if (!HalfStep && Outcome == "") WorldStep(1);
        if (LeaderSent != null) { LeaderAway = true; HeroGoesHome = false; }
        TestModeStep();
        if (!LeaderAway && !(HasPlayer && !Hero.Alive) && !_enemyKnown && Actors.Any(a => a.Team == 1)) _enemyKnown = true;
        // The local victory is a rule of the port's test skirmish, not of the original (docs/campaign-blockers.md B03): the campaign (the game's scene, LocalVictory = false)
        // goes on after an enemy settlement falls, the leader may leave the map, and only 110C8/11148 or the exit of map 10 end it ([1EC6] = 3).
        if (LocalVictory && !Rules.TestMode && !(HasPlayer && !Hero.Alive) && _enemyKnown && !Actors.Any(a => a.Team == 1 && a.Source.TemplateName == "Замок" && a.Standing) && !Actors.Any(a => a.Team == 1 && !a.Structure && a.Alive)) Outcome = "Победа — вражеское поселение разбито";
    }
    /// <summary>One world step alone (the odd step of 11087): the second step of the last walk, or a walk with its first step.</summary>
    private void SingleStep(double dt)
    {
        if (HalfStep) { HalfStep = false; WorldStep(1); return; }
        UpdateStart(dt); ObjectPass(dt); HalfStep = true; WorldStep(0); UpdatesRun++;
    }
    private void UpdateStart(double dt)
    {
        _rebuildBudget = 5;   // 9C23: [1C61] = 5 at every update of the counters
        Elapsed += dt; _tickStartStamp = System.Diagnostics.Stopwatch.GetTimestamp();
        foreach (var effect in Effects) effect.Remaining -= dt;
        Effects.RemoveAll(e => e.Remaining <= 0);
        for (int i = Ruins.Count - 1; i >= 0; i--)
        {
            var ru = Ruins[i];
            if (ru.Left <= 1) { Ruins.RemoveAt(i); continue; }
            Ruins[i] = ru with { Left = ru.Left - 1 };
            if ((ru.Left & 3) == 0) CollapseDust(ru);   // dust rises while the walls fall
        }
        TestModeStep();
    }
    /// <summary>A unit whose health another record has written down to 0 (the contact blow 80C4 of 7FA7) and who has not had his own turn since: his death starts there (90EF → 95D3). Until 23.12 nobody buried him:
    /// he was skipped as dead and his footprint blocked the cell for the rest of the battle.</summary>
    internal bool StruckDown(SkirmishActor actor) => !actor.Alive && !actor.Structure && !actor.Removed && !actor.Dying && !IsContainer(actor) && !IsDragon(actor) && !IsCaptive(actor) && !IsGroundItem(actor);
    /// <summary>42BB when [1C4F] lets it: the walk of the objects (the first world step of every two).</summary>
    private void ObjectPass(double dt)
    {
        DetachDeparted(); Diplomacy.Time = WorldTime;
        _globalTick = unchecked((byte)(_globalTick + 1));   // 42BB raises [19EA] (fs:[10]) before it updates the objects
        StepLegendWorld(); // C167: one saved clock per object pass, source cleanup and pending births.
        Prof("remake.rules", () => { CheatStep(); StepSmithies(dt); StepGrades(dt); StepSkills(dt); StepLabLessons(dt); StepCrafts(dt); StepTurncoats(dt); });   // G196
        Prof("remake.wilds", StepWilds); Prof("remake.survival", StepSurvival); Prof("remake.mills", WatchMills); Prof("remake.marches", WatchMarches); Prof("remake.steady", StepMarches); Prof("remake.packs", StepPacks);   // G190, G196
        Prof("pass", () => WalkPool(dt));
        Prof("flow", () => { if (Rules.OldEffectPass) TickRocks(); TickFlow(); TickRepairs(); }); _poolStep = 0;   // G196; 96CD: the scripts of the pool step twice per object update, like the stones of TickStones
        Prof("fog", TickFog);
    }
    /// <summary>42F4..43A9: every participant in order, every object of his chain (buildings, units and the dying together) in the order of the pool, from +0E by the strides +10. The end of the chain (+9) is read again
    /// after each object (4384), so an object made during the pass behind the current one still gets its update, and one handed over to a later participant (D1BA) gets it there.
    /// An actor without a place in the pool comes last among those of his owner. The objects without an actor (traps, generators, camps, switches) stand in the chain with their scripts (<see cref="Script"/>).
    /// The mages and the phantoms have their whole script there too (<see cref="StepMage"/>).</summary>
    [ImageSkip] private List<(int Owner, int Place, int Seq, SkirmishActor? Actor, byte[] Record)>? _walkChain;   // G196
    [ImageSkip] private HashSet<byte[]>? _walkUnplaced;   // G196
    [ImageSkip] private int _walkChainActorsCount = -1, _walkChainScriptsCount = -1;   // G196
    private static int CompareWalkEntry((int Owner, int Place, int Seq, SkirmishActor? Actor, byte[] Record) a, (int Owner, int Place, int Seq, SkirmishActor? Actor, byte[] Record) b)
    {
        int c = a.Owner.CompareTo(b.Owner);
        if (c != 0) return c;
        c = a.Place.CompareTo(b.Place);
        return c != 0 ? c : a.Seq.CompareTo(b.Seq);
    }
    private bool WalkActorActive(SkirmishActor a) => a.Dying || a.Collapsing || !a.Removed && (a.Structure || a.Scenery || a.Alive || StruckDown(a));
    private void FillWalkChainAll(List<(int Owner, int Place, int Seq, SkirmishActor? Actor, byte[] Record)> chain)
    {
        chain.Clear();
        int seq = 0;
        for (int idx = 0; idx < Actors.Count; idx++)
        {
            var a = Actors[idx];
            chain.Add((a.Record[3], PoolOrder(a), seq++, a, a.Record));
        }
        foreach (var s in _scripts)
            if (!s.Value.Actor) chain.Add((s.Key[3], s.Value.Place, seq++, null, s.Key));
        bool sorted = true;
        for (int idx = 1; idx < chain.Count; idx++)
            if (CompareWalkEntry(chain[idx - 1], chain[idx]) > 0) { sorted = false; break; }
        if (!sorted) System.Runtime.InteropServices.CollectionsMarshal.AsSpan(chain).Sort(CompareWalkEntry);
        _walkChainActorsCount = Actors.Count;
        _walkChainScriptsCount = _scripts.Count;
    }
    private bool WalkChainValid(List<(int Owner, int Place, int Seq, SkirmishActor? Actor, byte[] Record)> chain)
    {
        if (Actors.Count != _walkChainActorsCount || _scripts.Count != _walkChainScriptsCount) return false;
        for (int i = 0; i < chain.Count; i++)
        {
            var e = chain[i];
            if (e.Actor != null)
            {
                if (e.Actor.Record[3] != e.Owner || PoolOrder(e.Actor) != e.Place) return false;
            }
            else if (!_scripts.TryGetValue(e.Record, out var s) || s.Actor || e.Record[3] != e.Owner || s.Place != e.Place) return false;
        }
        return true;
    }
    private void WalkPool(double dt)
    {
        ReviveBewitched(); LiftFootprints();
        if (FastTick)   // G196
        {
            var chainFast = _walkChain ??= new(Math.Max(64, Actors.Count));
            var unplacedFast = _walkUnplaced ??= new(ReferenceEqualityComparer.Instance);
            unplacedFast.Clear();
            long tFast = P0();
            if (_chainChanged || !WalkChainValid(chainFast)) FillWalkChainAll(chainFast);
            P1("pass.chain", tFast);
            int countFast = Actors.Count;
            var lastFast = countFast > 0 ? Actors[countFast - 1] : null;
            _chainChanged = false;
            for (int i = 0; i < chainFast.Count; i++)
            {
                var (owner, place, _, actor, record) = chainFast[i];
                if (actor != null && !WalkActorActive(actor)) continue;
                if (place == int.MaxValue && !unplacedFast.Add(record)) continue;
                if (_lifted != null) PutFootprint(actor?.Id ?? (uint)place);
                if (actor != null) VisitObject(actor, dt); else VisitLoose(record);
                int nowCount = Actors.Count;
                var nowLast = nowCount > 0 ? Actors[nowCount - 1] : null;
                if (nowCount == countFast && ReferenceEquals(nowLast, lastFast) && !_chainChanged) continue;
                countFast = nowCount; lastFast = nowLast; _chainChanged = false;
                long tReFast = P0(); FillWalkChainAll(chainFast); P1("pass.chain", tReFast);
                int found = -1;
                for (int j = 0; j < chainFast.Count; j++)
                {
                    var e = chainFast[j];
                    if (e.Actor != null && !WalkActorActive(e.Actor)) continue;
                    if (e.Owner > owner || (e.Owner == owner && (e.Place > place || e.Place == int.MaxValue))) { found = j; break; }
                }
                i = found - 1;
                if (i < -1) break;
            }
            if (_lifted != null) { foreach (uint id in _lifted.Keys.ToList()) PutFootprint(id); _lifted = null; }
            return;
        }
        (int Owner, int Place) Key(SkirmishActor a) => (a.Record[3], PoolOrder(a));
        List<((int Owner, int Place) Key, SkirmishActor? Actor, byte[] Record)> Chain() => [.. Actors.Where(a => a.Dying || a.Collapsing || !a.Removed && (a.Structure || a.Scenery || a.Alive || StruckDown(a))).Select(a => (Key(a), (SkirmishActor?)a, a.Record))
            .Concat(_scripts.Where(s => !s.Value.Actor).Select(s => (((int)s.Key[3], s.Value.Place), (SkirmishActor?)null, s.Key))).OrderBy(e => e.Item1)];   // OrderBy is stable: those without a place keep the order of their creation
        long tChain = P0();
        var chain = Chain(); var unplaced = new HashSet<byte[]>(ReferenceEqualityComparer.Instance); int count = Actors.Count; var last = Actors.LastOrDefault(); _chainChanged = false;
        P1("pass.chain", tChain);
        for (int i = 0; i < chain.Count; i++)
        {
            var (key, actor, record) = chain[i];
            if (key.Place == int.MaxValue && !unplaced.Add(record)) continue;
            if (_lifted != null) PutFootprint(actor?.Id ?? (uint)key.Place);
            if (actor != null) VisitObject(actor, dt); else VisitLoose(record);
            if (Actors.Count == count && ReferenceEquals(Actors.LastOrDefault(), last) && !_chainChanged) continue;
            count = Actors.Count; last = Actors.LastOrDefault(); _chainChanged = false;
            long tRe = P0(); chain = Chain(); P1("pass.chain", tRe);
            i = chain.FindIndex(e => e.Key.CompareTo(key) > 0 || e.Key.Place == int.MaxValue && e.Key.Owner == key.Owner) - 1;
            if (i < -1) break;   // nothing left behind the current object
        }
        if (_lifted != null) { foreach (uint id in _lifted.Keys.ToList()) PutFootprint(id); _lifted = null; }   // the objects the port does not walk
    }
    /// <summary>The loader gives the objects of the scenario no place on the planes: each of them writes it (81D9, D2D1) in the first instructions of its own first turn, so in the first pass of a map an object finds only those of the chains
    /// before it. Who meets whom first (D997, the message 3) depends on it. The port has them all on the planes from the start (the orders and the camera need them) and lifts them for this pass; journals older than the version 28 do not.</summary>
    [ImageDefault] private bool _firstPass;
    [ImageDefault] private Dictionary<uint, List<int>>? _lifted;   // only within the pass
    private void LiftFootprints()
    {
        if (!_firstPass) return;
        _firstPass = false; if (Rules.OldSiege) return;
        _lifted = []; var cells = Occupancy.Cells;
        for (int i = 0; i < cells.Length; i++)
            if (cells[i] != 0 && _sourceMovementObjects.ContainsKey(cells[i])) { if (!_lifted.TryGetValue(cells[i], out var own)) _lifted[cells[i]] = own = []; own.Add(i); }
        foreach (uint id in _lifted.Keys) Occupancy.ClearReference(id);
    }
    private void PutFootprint(uint id) { if (_lifted!.Remove(id, out var own)) foreach (int cell in own) Occupancy.SetCell(cell, id); }
    /// <summary>An object has moved to the chain of another participant during the pass, or an object without an actor has come or gone.</summary>
    private bool _chainChanged;
    /// <summary>The objects whose script (AH = 1) is not that of a unit or a building, by their record: the place in the pool, whether an actor carries the record (a face, a wall, a chest with birds: his turn runs the script) and the script.</summary>
    private readonly Dictionary<byte[], (int Place, bool Actor, ScriptKind Kind, SkirmishActor? Of)> _scripts = new(ReferenceEqualityComparer.Instance);
    private void Script(byte[] record, int place, ScriptKind kind, bool actor = false, SkirmishActor? of = null) { _scripts[record] = (place >= 0 ? place : int.MaxValue, actor, kind, of); _chainChanged = true; }
    /// <summary>The scripts of <see cref="_scripts"/>. Named, not closures: the image of the world (<see cref="WorldImage"/>) holds them over a rebuild of the game.</summary>
    private enum ScriptKind : byte { Pit = 1, Rockfall, Birds, Ravens, Camp, OldRecord, ArrivedSwitch, StandingSwitch }
    private void RunScript(byte[] record, (int Place, bool Actor, ScriptKind Kind, SkirmishActor? Of) script)
    {
        switch (script.Kind)
        {
            case ScriptKind.Pit: StepPit(record, script.Place == int.MaxValue ? -1 : script.Place); break;
            case ScriptKind.Rockfall: RunRockfall(new RockfallWorld(this, record), record, 1); break;
            case ScriptKind.Birds: OriginalFauna.Generator(new BirdGeneratorWorld(this, record), 1, record); break;
            case ScriptKind.Ravens: OriginalObjectScripts.Generator(new RavenGeneratorWorld(this, record), record, 1); break;
            case ScriptKind.Camp: StepCamp(record); break;
            case ScriptKind.OldRecord: StepOldRecord(script.Of!); break;
            case ScriptKind.ArrivedSwitch: StepArrivedSwitch(record); break;
            case ScriptKind.StandingSwitch: StepStandingSwitch(record); break;
            default: throw new InvalidOperationException($"No script {script.Kind}");
        }
    }
    private void EndScript(byte[] record) { if (_scripts.Remove(record)) _chainChanged = true; }
    /// <summary>430E..4384 of an object without an actor. No record of the chain is shorter than 22h, so +1C is always its own.</summary>
    private void VisitLoose(byte[] record)
    {
        if (!_scripts.TryGetValue(record, out var script)) return;
        VisitedRecord?.Invoke(record); if ((record[0x14] & 0x80) != 0 && script.Kind is not (ScriptKind.Birds or ScriptKind.Ravens or ScriptKind.Rockfall)) RevealRecord(record);   // the generators do not call FS:1D, the traps call it themselves
        RunScript(record, script); Tail(record, 0);
    }
    /// <summary>For the checks: the record of every object at its turn of the pass, with an actor or without.</summary>
    internal Action<byte[]>? VisitedRecord;
    /// <summary>For the checks: the objects of the pass without an actor and their places in the pool.</summary>
    internal IEnumerable<(byte[] Record, int Place)> LooseObjects => _scripts.Where(s => !s.Value.Actor).Select(s => (s.Key, s.Value.Place));
    /// <summary>430E..4384 of one object: its script with AH = 1, then the tail (the condition of this update into +1A, a removed or dead target out of +1C, the marks of the hits).</summary>
    private void VisitObject(SkirmishActor actor, double dt)
    {
        using var source = LegendDamageFrom(actor.Id); // C167: actor identity also covers delayed native effect creation.
        int place = actor.PoolRecord; Visited?.Invoke(actor); VisitedRecord?.Invoke(actor.Record);
        if ((actor.Record[0x14] & 0x80) != 0 && !_rockfallTemplates.ContainsKey(actor.Record)) RevealRecord(actor.Record);
        _turn = actor; UpdateObject(actor, dt); _turn = null;
        if (_handed != null) { EndSplitTurn(actor); return; }
        if (actor.PoolRecord == place || place < 0) ObjectTail(actor);   // after D1BA the tail works on the old record, the copy has its own turn
    }
    /// <summary>For the checks: one turn of a unit whose next random bytes are those at <paramref name="random"/> of the table 297E.</summary>
    internal void SeedForTest(byte first, byte second) { _terrainCatalog.RandomIndex = first; _terrainCatalog.SecondaryIndex = second; }
    internal void VisitForTest(SkirmishActor actor, byte random) { SeedForTest(random, 0); VisitObject(actor, 0); }
    /// <summary>For the checks: every object at its turn of the pass.</summary>
    internal Action<SkirmishActor>? Visited;
    /// <summary>For the checks: each of the two steps of the effect pool (96CD) of an update.</summary>
    internal Action? PoolStepping;
    private void UpdateObject(SkirmishActor actor, double dt)
    {
        if (actor.Scenery && StepScenery(actor)) return;   // by the kind, before the rest: a jug is a structure too, and a broken one or a fallen dragon still runs its script
        if (FastTick)   // G196: cached per-actor kind flags avoid repeated string/bitfield scans per unit per tick
        {
            ushort flags = EnsureActorFastCache(actor);
            if ((flags & FlagWorkerPit) != 0) { StepWorkerPit(actor); return; }
            if ((flags & FlagStructure) != 0) { StepBuilding(actor); return; }
            if ((flags & FlagMageUnit) != 0) { StepMage(actor); _mageTurn = null; return; }
            if (!actor.Alive)
            {
                if (StruckDown(actor) && !Rules.OldRetreat) BearFell(actor);
                if (StruckDown(actor)) Bury(actor);
                if (actor.Dying) StepDeath(actor);
                return;
            }
            if ((flags & FlagBewitched) != 0) StepBewitched(actor);
            else if ((flags & FlagInvincible) != 0) { StepInvincible(actor); if (!actor.Alive) return; }
            UpdateUnitFast(actor, dt, flags);
            if (!BirdBrain && (flags & FlagBird) != 0) StepAdapterBird(actor);
            if (!actor.Alive) LeaderContinuation(actor);
            return;
        }
        if (IsWorkerPit(actor)) { StepWorkerPit(actor); return; }
        if (actor.Structure) { StepBuilding(actor); return; }
        if (IsMageUnit(actor)) { StepMage(actor); _mageTurn = null; return; }   // living or dead: the script is his own
        if (!actor.Alive)
        {
            if (StruckDown(actor) && !Rules.OldRetreat) BearFell(actor);   // ARMY__05.WRK 1D0, before the service 90E9
            if (StruckDown(actor)) Bury(actor);   // 90EF: a health of 0 at the unit's own turn goes to 95D3, the death
            if (actor.Dying) StepDeath(actor);
            return;
        }
        if (IsBewitched(actor)) StepBewitched(actor);
        else if (IsInvincible(actor)) { StepInvincible(actor); if (!actor.Alive) return; }
        UpdateUnit(actor, dt);   // a health that ends in his own turn (912E, 91FE, his own blast) waits for the next one as well: 90E9 goes on to the motion (9210)
        if (!BirdBrain && IsBird(actor)) StepAdapterBird(actor);
        if (!actor.Alive) LeaderContinuation(actor);   // the leader's 116E comes after FS:E1 of this very turn
    }
    private void UpdateUnitFast(SkirmishActor actor, double dt, ushort flags)   // G196
    {
        if (!actor.Alive || actor.Scenery) return;
        if (actor.LegendName != null && LegendTurn(actor)) return;   // C167, as UpdateUnit
        actor.AttackTimer -= dt; actor.ReplanTimer -= dt;
        _returnTable = null;
        if (!Rules.OldFirstTurn && (actor.Record[0x14] & 0x80) != 0) FirstTurn(actor);
        if ((flags & FlagFauna0) != 0) ObjectVoice(actor, 0, 0x7ff);
        bool led = actor.Worker && RecordLed(actor);
        if (!Rules.OldAiMaps && led) EmptyCarrier(actor);
        if (ProfileOn) { long t0 = P0(); TickVitals(actor); P1("u.vitals", t0); } else TickVitals(actor);   // G196
        if ((flags & FlagChained) != 0)
        {
            if ((actor.Record[0x14] & 0x80) != 0) actor.Record[0x14] &= 0x7f;
            if ((_globalTick & 3) == 0)
            {
                ushort frame = (ushort)(BinaryPrimitives.ReadUInt16LittleEndian(actor.Record.AsSpan(1)) + 1);
                if (frame >= 0x912) frame = 0x907;
                BinaryPrimitives.WriteUInt16LittleEndian(actor.Record.AsSpan(1), frame);
            }
            return;
        }
        if (Rules.OldPlayerMaps ? (actor.Worker && RecordLed(actor)) : led) { if (actor.Alive) HelpWorker(actor); RecordWorkerStep(actor); return; }
        bool brainLed = actor.Worker ? RecordLed(actor) : (flags & FlagBrainLed) != 0;
        if (brainLed)
        {
            if (BrainTrace) System.Console.Error.WriteLine($"U {actor.Id} {actor.Source.TemplateName} {actor.Cell} 14={actor.Record[0x14]:X2} 2D={actor.Record[0x2d]:X2} goal={actor.Goal} route={actor.Route.Count}");
            OriginalBrainUpdate(actor, flags);
            if ((actor.SkillLeft > 0 && RageTurn(actor)) || ((GiftChosen != 0 || GiftsInOrder) && GiftTurn(actor))) OriginalBrainUpdate(actor);
            return;
        }
        actor.Record[0x2e]++;
        MoveTick(actor);
    }
    /// <summary>The first instructions of the script of a unit (TEST [ESI+14], 80h; AND 7Fh; FS:1D): a new object loses the bit and opens the fog around it, before 90E9 (which may take its health in this very turn).</summary>
    private void FirstTurn(SkirmishActor actor)
    {
        if ((actor.Record[0x14] & 0x80) == 0) return;
        actor.Record[0x14] &= 0x7f; if (actor.Record[0] != 0) Reveal(actor);
    }
    /// <summary>What the script of a unit (AH = 1) does before 90E9 sends the one without health to its death: a new object loses the bit 80h of +14 and FS:1D = 81D9 opens the fog around it (813E; its place on the planes, 43E5, goes
    /// again in the same turn, A4FE), a loaded carrier drops the load and becomes an empty worker (A37..A43, 948..954), a struck siege machine throws its debris.</summary>
    internal void DeathHead(SkirmishActor actor)
    {
        if (!Rules.OldDeathTurn)
        {
            FirstTurn(actor);
            EmptyCarrier(actor);
        }
        else if (actor.OldRecord) EmptyCarrier(actor);
        SiegeDebris(actor);
    }
    /// <summary>FS:E1 = 8227 at the end of the script of a dead unit only counts the update in +2E. The siege machines (ARMY__02.WRK 103B..1045, 1511..151B) skip it without a crew (+31 = FFh) and write +0F = 7 with one.</summary>
    private void DeathTail(SkirmishActor actor)
    {
        if (actor.Record.Length <= 0x2e) return;
        if (!Rules.OldDeathTurn && SiegeScript(actor)) { if (actor.Record[0x31] == 0xff) return; actor.Record[0x0f] = 7; }
        FallenLeader(actor); actor.Record[0x2e]++;
    }
    /// <summary>434D..4384.</summary>
    private void ObjectTail(SkirmishActor actor) => Tail(actor.Record, actor.Id);
    private void Tail(byte[] record, uint id)
    {
        uint reference = BinaryPrimitives.ReadUInt32LittleEndian(record.AsSpan(0x1c));
        bool stale = _staleTargets.Count > 0 && _staleTargets.Remove(id, out uint old) && old == reference;   // G196
        var engaged = reference == 0 || stale ? null : ActorOf(reference);   // the dead too: a target with the health 0 keeps the reference until his own turn makes it negative (4368)
        if (engaged is { Removed: true, Dying: false, Collapsing: false }) engaged = null;
        OriginalCombatRules.AfterUpdate(record, engaged != null ? engaged.Record : ReadOnlySpan<byte>.Empty, _globalTick);
    }
    /// <summary>AH = 1 of an object that is neither a unit nor a building: a jug, a chest, an item on the ground, a captive, a trap with a picture. False for the mages (<see cref="StepMage"/>) and the decorations without a script.</summary>
    private bool StepScenery(SkirmishActor actor)
    {
        if (_scripts.TryGetValue(actor.Record, out var script)) { RunScript(actor.Record, script); return true; }
        if (IsContainer(actor)) { StepContainer(actor); return true; }
        if (IsGroundItem(actor)) { StepGroundItem(actor); return true; }
        if (IsManuscript(actor)) { StepManuscript(actor); return true; }
        if (IsCaptive(actor)) { StepCaptive(actor); return true; }
        return false;
    }
    /// <summary>The rest of a world step in the order of the frame 319F (31A4..321C, docs/continuation.md 8.12): 96CD (the pool, with the stones), D3E5 (population), 11B4E (craters), 12383 (items),
    /// 1E7EA (the AI; the second step is the original's turn only), 9BF9 (the counters and the wind). The AI, the craters and the wind draw from the same streams 9E41/9E55, so the order is part of the result.
    /// <paramref name="step"/> is 0 for the step with the walk of the objects, 1 for the other.</summary>
    private void WorldStep(int step)
    {
        _poolStep = step;
        Prof("world.fx", () => { PoolStepping?.Invoke(); Fx.Update(); StepDust(); TickMageFlashes(); FinishStones(); });   // G196
        Prof("population", () => PopulationStep(step));
        Prof("world.items", () => { if (!LeaderAway) { HealStep(); ItemStep(step); } CheckLeader(); if (!LeaderAway) MessageScan?.Invoke(); });   // G196; 31C2, 31C7, 44C0, F5CE
        _aiSecondPass = step == 1; Prof("ai", TickAi);
        Prof("world.wind", WindStep);   // G196
        _poolStep = 0; _aiSecondPass = false;
    }
    /// <summary>The port's test skirmish ends with «Победа» when the enemy settlement falls (not the original: docs/campaign-blockers.md B03); the game's campaign turns it off.</summary>
    public bool LocalVictory { get; set; } = true;
    /// <summary>The stores (metal, wood, gold) and the free people the test mode keeps for the player (<see cref="SkirmishRules.TestMode"/>).</summary>
    public const uint TestStores = 999_999, TestPeople = 9_999;
    /// <summary>The test mode (not the original, asked for by the user): before and after every update the player's stores and free people are topped up and the leader gets his full
    /// condition (+19 back to the template's initial condition, kept when higher) back. A leader killed within one update (a pit, a burst of hits) still dies: the game then offers the autosave.</summary>
    private void TestModeStep()
    {
        if (!Rules.TestMode) return;
        if (Metal != TestStores || Wood != TestStores || Gold != TestStores || FreePeople < TestPeople) SetResources(new ResourceQuad(TestStores, TestStores, TestStores, Math.Max(FreePeople, TestPeople)));
        foreach (var hero in Actors.Where(a => a.Team == 0 && a.Hero && a.Alive)) hero.Record[0x19] = (byte)Math.Clamp(Math.Max((int)(sbyte)hero.Record[0x19], hero.Template.InitialCondition), 1, 127);
    }
    /// <summary>The victory of the skirmish is the port's own (the original has only the campaign victory 110C8, docs/campaign-plan.md): it needs an enemy that once stood on the map, so a map without one (10, 21) is not won on the first update.</summary>
    private bool _enemyKnown;
    private void UpdateUnit(SkirmishActor actor, double dt)
    {
            if (!actor.Alive || actor.Scenery) return;   // decorations do nothing
            if (LegendTurn(actor)) return; // C167: site/chase/return decisions over the original brain.
            actor.AttackTimer -= dt; actor.ReplanTimer -= dt;
            _returnTable = null;
            if (!Rules.OldFirstTurn) FirstTurn(actor);
            if (actor.Source.TemplateFile == FaunaFile && actor.Source.TemplateIndex == 0) ObjectVoice(actor, 0, 0x7ff);   // ARMY__05.WRK 27..31: FS:129 with no sound before the vitals; its random byte is spent (the raven has no such call)
            if (!Rules.OldAiMaps && RecordLed(actor)) EmptyCarrier(actor);   // the first instructions of the carriers' scripts, before FS:DD: his random byte comes first
            bool led = RecordLed(actor);
            long t0 = P0(); TickVitals(actor); P1("u.vitals", t0);
            if (actor.Source.TemplateFile == "ARMY__01.DAT" && BinaryPrimitives.ReadUInt32LittleEndian(actor.Parameters.AsSpan(0x3b)) == 0xf64)
            {
                // ARMY__01.WRK F64 (the chained warrior): the script only turns the frame +1 (every fourth update, 907h..911h) and never calls the unit step: it does not walk, search or strike.
                if ((actor.Record[0x14] & 0x80) != 0) actor.Record[0x14] &= 0x7f;
                if ((_globalTick & 3) == 0)
                {
                    ushort frame = (ushort)(BinaryPrimitives.ReadUInt16LittleEndian(actor.Record.AsSpan(1)) + 1);
                    if (frame >= 0x912) frame = 0x907;
                    BinaryPrimitives.WriteUInt16LittleEndian(actor.Record.AsSpan(1), frame);
                }
                return;
            }
            if (Rules.OldPlayerMaps ? RecordLed(actor) : led) { if (actor.Alive) HelpWorker(actor); RecordWorkerStep(actor); return; }   // a worker whose last point of health went in 90E9 still makes the motion of this turn
            if (BrainLed(actor)) { if (BrainTrace) System.Console.Error.WriteLine($"U {actor.Id} {actor.Source.TemplateName} {actor.Cell} 14={actor.Record[0x14]:X2} 2D={actor.Record[0x2d]:X2} goal={actor.Goal} route={actor.Route.Count}"); OriginalBrainUpdate(actor); if (RageTurn(actor) || GiftTurn(actor)) OriginalBrainUpdate(actor); return; }
            // The units that no table of the original leads (a peaceful phantom, a unit with the brain switched off) only finish a walk in progress: the fight, the search for the enemy, the approach and the order of the walk belong to the original brain (OriginalBrainUpdate).
            // The adapter that planned a route to the goal of such a unit (Plan, ReplanTimer) never ran in any test mode (8.12: every unit that got here had no goal) and is gone.
            actor.Record[0x2e]++;   // 8227 counts every update of a living unit
            MoveTick(actor);
    }
    private long _tickStartStamp;
    /// <summary>Real milliseconds of a world step after which no further route searches start (one failed search can scan the whole map); 0 = no limit (headless tests).</summary>
    public double SearchTimeLimitMs { get; set; }
    /// <summary>The route searches are cut by the clock: the only place where the world depends on real time. The numbers of the evaluations that answered «time is up» go into the journal, and a replay answers
    /// the same at the same evaluations (the evaluations themselves are the same in both runs).</summary>
    private bool SearchTimeUp
    {
        get
        {
            long n = _searchCalls++;
            if (_searchReplay != null) return _searchReplay.Contains(n);
            bool up = SearchTimeLimitMs > 0 && (System.Diagnostics.Stopwatch.GetTimestamp() - _tickStartStamp) * 1000.0 / System.Diagnostics.Stopwatch.Frequency > SearchTimeLimitMs;
            if (up && Recording) _searchCuts.Add(n);
            return up;
        }
    }
    private long _searchCalls; private readonly List<long> _searchCuts = []; private HashSet<long>? _searchReplay;
    public IReadOnlyList<long> SearchCuts => _searchCuts;
    private SkirmishWalkWorld? _walkWorld; private OriginalUnitWalk? _walkStep;
    private SkirmishMotionWorld? _motionWorld; private OriginalUnitMotion? _motion;
    /// <summary>When true the walk goes through the ported motion machine 9210 (state 2 calls 70B0), else 70B0 is called directly (the previous adapter).</summary>
    public bool MotionAutomaton { get; set; } = true;
    /// <summary>True: the walk ends one update after the last step as in the original (7FA7 answers «none» on the next update); false: the adapter ends it at once.</summary>
    public bool OriginalWalkEnd { get; set; } = true;
    /// <summary>The number of updates that went through the motion machine (a check that it drives the walk).</summary>
    public long MotionSteps { get; private set; }
    /// <summary>When true the swing and the turn of an engaged unit go through the ported motion machine 9210 (states 1 and 3), else through <see cref="OriginalWorkerAnimation"/> (the previous partial port).</summary>
    public bool MotionSwing { get; set; } = true;
    /// <summary>The number of updates of engaged units that went through the motion machine.</summary>
    public long SwingSteps { get; private set; }
    [ImageSkip] private WalkCalls? _reusableWalkCalls, _reusableMotionCalls;   // G196
    internal WorkerImpact? SwingStep(SkirmishActor actor, SkirmishActor? target)
    {
        if (!MotionSwing) return target == null ? OriginalWorkerAnimation.Step(actor.Record, actor.Parameters) : OriginalWorkerAnimation.Step(actor.Record, actor.Parameters, target.Record);
        EnsureMotion(); BindWalk(actor);   // the walk world too: TickWorker did not bind it, and the walk its automaton began was written into the record of the last unit that had walked
        _motionWorld!.Record = actor.Record; _motionWorld.Template = actor.Parameters; _motionWorld.Impact = null; _motionWorld.LastWalkFlags = 0; _motionWorld.Walked = false;
        _motionWorld.PlayerOwner = BorderOwner; _motionWorld.MapWidth = (byte)Map.Width; _motionWorld.MapHeight = (byte)Map.Height;
        if (FastTick)   // G196: bind _motionWorld delegates once and rebind actor/target in place
        {
            if (_reusableMotionCalls == null)
            {
                _reusableMotionCalls = new WalkCalls(this, actor, target);
                _motionWorld.MoveStepOf = _reusableMotionCalls.Move; _motionWorld.Border = _reusableMotionCalls.Border; _motionWorld.Cross = _reusableMotionCalls.Cross; _motionWorld.Resolver = _reusableMotionCalls.Resolve;
            }
            else _reusableMotionCalls.Rebind(actor, target);
        }
        else
        {
            _reusableMotionCalls = null;
            var calls = new WalkCalls(this, actor, target); _motionWorld.MoveStepOf = calls.Move; _motionWorld.Border = calls.Border; _motionWorld.Cross = calls.Cross; _motionWorld.Resolver = calls.Resolve;
        }
        _walkStep!.Cap = actor.Together != 0 ? PaceOf(actor) : (byte)0; _motion!.Step(actor.Record, actor.Parameters, actor.Id); _walkStep.Cap = 0; MotionSteps++; SwingSteps++;   // G196
        return _motionWorld.Impact;
    }
    private void EnsureMotion()
    {
        if (_motionWorld != null) return;
        if (_walkWorld == null) { _walkWorld = new SkirmishWalkWorld(Occupancy, Map.Cells, _properties) { Footstep = MakeFootstep, Fog = Rules.OldAiMaps ? null : RevealRecord }; _walkStep = new OriginalUnitWalk(_walkWorld); }
        _motionWorld = new SkirmishMotionWorld(_walkStep!) { BeforeWalk = _walkWorld!.GiveBackEarlyRoute }; _motion = new OriginalUnitMotion(_motionWorld); _motionWorld.Motion = _motion;
    }
    /// <summary>12930 (state 4 of the motion machine) for the actor: the pixel move along the heading toward the goal cell +22/+23 (the flight of the birds); AC63 (the place is free) is the admission of the cell, 43B0 the footprint.</summary>
    private byte MoveStepOf(SkirmishActor actor, byte bl)
    {
        var mover = new OriginalUnitMove(new SkirmishMoveWorld(this, actor));
        mover.Step(actor.Record, actor.Parameters, actor.Record[0x22], actor.Record[0x23], bl, actor.Id);
        return mover.Flags;
    }
    private sealed class SkirmishMoveWorld(Skirmish battle, SkirmishActor actor) : IMoveWorld
    {
        public uint LimitX => (uint)battle.Map.Width * 32; public uint LimitY => (uint)battle.Map.Height * 32;
        public uint Angle(uint goalX, uint x, uint goalY, uint y) => OriginalDirectionRules.Word(battle._arctangent, x, y, goalX, goalY);   // 6996
        public void Occupancy(uint reference) => battle.Occupancy.WriteFootprint(actor.Parameters[3], actor.Parameters[4], actor.Record[0x0d],
            BinaryPrimitives.ReadUInt32LittleEndian(actor.Record.AsSpan(4)), BinaryPrimitives.ReadUInt32LittleEndian(actor.Record.AsSpan(8)), reference);
        /// <summary>AC63 (<see cref="OriginalCreationPlacement.Probe"/>) for the pixel (x, y) on the plane of the unit: the plane is empty under the footprint (the unit has taken its own off with 43B0) and the terrain bears it.</summary>
        public bool Free(byte army, byte template, byte layer, uint x, uint y) => OriginalCreationPlacement.Probe((byte)battle.Map.Width, (byte)battle.Map.Height, battle.Map.Cells, battle._properties,
            battle.Occupancy.Cells, Math.Min((byte)(layer & 3), (byte)2), actor.Parameters, x, y, reference => { var o = battle.ResolveMovementObject(reference); return (o.Record, o.Template); }).Status == BuilderProbe.Clear;
        public void RevealFog() => battle.RevealRecord(actor.Record);
        public void Finish() { actor.Record[0x2d] = (byte)((actor.Record[0x2d] & 0x0f) | 0x60); }   // 12BF2: the request 6 (rest)
    }
    private byte WalkOnce(SkirmishActor actor)
    {
        if (!MotionAutomaton) { _walkWorld!.GiveBackEarlyRoute(); return _walkStep!.Step(actor.Record, actor.Parameters, 2, 2, 0); }
        EnsureMotion();
        _motionWorld!.Record = actor.Record; _motionWorld.Template = actor.Parameters; _motionWorld.LastWalkFlags = 0; _motionWorld.Walked = false;
        _motionWorld.PlayerOwner = BorderOwner; _motionWorld.MapWidth = (byte)Map.Width; _motionWorld.MapHeight = (byte)Map.Height;
        if (FastTick)   // G196
        {
            if (_reusableMotionCalls == null)
            {
                _reusableMotionCalls = new WalkCalls(this, actor, null);
                _motionWorld.MoveStepOf = _reusableMotionCalls.Move; _motionWorld.Border = _reusableMotionCalls.Border; _motionWorld.Cross = _reusableMotionCalls.Cross; _motionWorld.Resolver = _reusableMotionCalls.Resolve;
            }
            else _reusableMotionCalls.Rebind(actor, null);
        }
        else
        {
            _reusableMotionCalls = null;
            var calls = new WalkCalls(this, actor, null); _motionWorld.MoveStepOf = calls.Move; _motionWorld.Border = calls.Border; _motionWorld.Cross = calls.Cross;
        }
        _walkStep!.Cap = PaceOf(actor); _motion!.Step(actor.Record, actor.Parameters, actor.Id); _walkStep.Cap = 0; MotionSteps++;
        return _motionWorld.LastWalkFlags;
    }
    /// <summary>The walk of a unit: the ported step 70B0 (<see cref="OriginalUnitWalk"/>) over the route in the original route pool; 7FA7 writes the unit into the next cell of the occupancy map when the step is granted (43B7), 9B0D clears the old one in the middle of the step.</summary>
    /// <summary>[1C61]: how many times per update a unit may search for a new route when its step is blocked (7FF5: at 0 the step only waits).</summary>
    private int _rebuildBudget;
    /// <summary>7FF0 -> 8120, 73F5, 802C: the route is released and searched again from the current cell toward the goal of the order. 0 = the allowance is spent (the unit waits), 1 = a new route is stored (7FA7 reads its first step at once), 2 = no route or no goal of a plain order (an adapter: the walk ends blocked and the planner of the skirmish searches later; the attack approach has no goal here).</summary>
    private byte RebuildRoute(SkirmishActor actor)
    {
        if (_rebuildBudget == 0) return 0;
        _rebuildBudget--;
        if (actor.Goal is not { } goal) return 2;
        return Plan(actor, goal) && actor.Route.Count > 0 ? (byte)1 : (byte)2;
    }
    private void BindWalk(SkirmishActor actor)
    {
        if (_walkWorld == null)
        {
            _walkWorld = new SkirmishWalkWorld(Occupancy, Map.Cells, _properties) { Footstep = MakeFootstep, Fog = Rules.OldAiMaps ? null : RevealRecord }; _walkStep = new OriginalUnitWalk(_walkWorld);
        }
        var world = _walkWorld; world.Record = actor.Record; world.Template = actor.Parameters; world.Reference = actor.Id;
        if (FastTick)   // G196: bind _walkWorld delegates once and rebind actor in place; keep SkirmishRoute as RouteCount/Peek/Release target for WorldImage parity
        {
            world.RouteCount = actor.Route.LiveDelegate; world.RoutePeek = actor.Route.PeekDelegate; world.Release = actor.Route.ClearDelegate;
            if (_reusableWalkCalls == null)
            {
                var callsFast = _reusableWalkCalls = new WalkCalls(this, actor, null);
                world.RouteDequeue = callsFast.Dequeue;
                world.Search = callsFast.Search;
                world.Admission = callsFast.Admission; world.Contact = callsFast.Contact; world.Rebuild = callsFast.Rebuild; world.AtTerminator = callsFast.AtTerminator;
                world.RouteWanted = callsFast.RouteWanted; world.Wrap = callsFast.Wrap; world.OriginalStep = callsFast.NextStep; world.Granted = callsFast.Granted;
            }
            else _reusableWalkCalls.Rebind(actor, null);
            world.CanEnter = null;
            return;
        }
        _reusableWalkCalls = null;
        var calls = new WalkCalls(this, actor, null);
        world.RouteCount = actor.Route.Live; world.RoutePeek = actor.Route.Peek; world.RouteDequeue = calls.Dequeue; world.Release = actor.Route.Clear;
        world.Search = calls.Search;
        world.Admission = calls.Admission; world.Contact = calls.Contact; world.Rebuild = calls.Rebuild; world.AtTerminator = calls.AtTerminator;
        // A unit without a route on the cell of its goal asks too: 7FF0..800F spends a search of the update ([1C61]) on it before 73F5 finds nothing, and the units after it in the pass may be left without one.
        // ADAPTER (BrainLed): a unit the port still leads (the player's worker with a job of the port) does not ask there, because MoveTick takes the end of the walk on the goal for an arrival, not for a refusal.
        world.RouteWanted = calls.RouteWanted; world.Wrap = calls.Wrap; world.OriginalStep = calls.NextStep; world.Granted = calls.Granted;
        // Every unit walks by the route step of the original (7FA7 with its waits and rebuilds); the CanEnter adapter is gone (7.12).
        world.CanEnter = null;
    }
    /// <summary>The services of the walk and of the motion machine for the unit of this step (<see cref="BindWalk"/>, <see cref="SwingStep"/>): named methods, so that the image of the world finds them after a rebuild (<see cref="WorldImage"/>).</summary>
    private sealed class WalkCalls(Skirmish battle, SkirmishActor actor, SkirmishActor? target)
    {
        public void Rebind(SkirmishActor a, SkirmishActor? t) { actor = a; target = t; }   // G196: mutates primary-constructor fields without changing WorldImage field shape
        public byte Move(byte bl) => battle.MoveStepOf(actor, bl);
        public byte Border() => battle.BorderClass(actor);
        public bool Cross() => battle.CrossBorder(actor);
        public byte[]? Resolve(uint id) => target != null && id == target.Id ? target.Record : battle.RecordOf(id);
        public void Dequeue() => actor.Route.Dequeue();
        public void Search(byte mode) { if (battle.FastTick) battle.FindEnemyFast(actor.Id, actor.Record, actor.Parameters, mode != 0, actor.Record[3], actor, out _); else OriginalTargetRules.FindEnemy(actor.Id, actor.Record, actor.Parameters, mode != 0, new SearchWorld(battle, actor.Record[3], actor)); }   // G196
        public byte Admission(Vector2I cell) => battle.StepAdmission(actor, cell);
        public void Contact(Vector2I cell) => battle.Trample(actor, cell);
        public byte Rebuild() => battle.RebuildRoute(actor);
        public bool AtTerminator() => actor.Route.AtTerminator;
        public bool RouteWanted() => battle.OriginalBrain && actor.Goal != null && (actor.Goal != actor.Cell || battle.BrainLed(actor) || !battle.Rules.OldPlayerMaps && !actor.Alive);
        public (byte Heading, byte Code) Wrap(Func<(byte Heading, byte Code)> core) => battle.ShadowedNextStep(actor, core);
        public (byte Heading, byte Code) NextStep(Vector2I next) => battle.OriginalRouteStep(actor, next);
        public void Granted(Vector2I cell) => actor.StepGoal = cell;
    }
    /// <summary>The unit is between two cells: 70B0 in the phases 3 (the turn toward the granted cell) and 4 (the way there).</summary>
    private static bool InStep(SkirmishActor actor) => (actor.Record[0x2d] & 15) == 2 && (actor.Record[0x24] & 7) is (3 or 4) && actor.Record[0x2c] != 0;
    private void MoveTick(SkirmishActor actor)
    {
        // The record knows best whether a step is under way: the motion machine may have begun it itself (SwingStep of a worker without a brain), and a step begun anew here would leave the unit in the cell 43B7 has given him.
        if (InStep(actor)) actor.Stepping = true;
        if (!actor.Stepping)
        {
            if (actor.Route.Count == 0)
            {
                if ((actor.Record[0x2d] & 15) == 2)
                {
                    // 7FA7 answers «none» on the update after the last step: the walk finishes and the machine goes to rest (92CA, the standing frame).
                    if (OriginalWalkEnd && MotionAutomaton) 
                    {
                        BindWalk(actor); WalkOnce(actor);
                        // Short of the goal 7FA7 searches again at the end of the route and may take the first step at once (7FD7..7FF0): the walk goes on. Until 23.12 it was wiped here in the middle of the step (a wounded worker in flight).
                        if (InStep(actor)) { actor.Stepping = true; actor.StalledTicks = 0; return; }
                        actor.Record[0x24] = 0;
                    }
                    if ((actor.Record[0x2d] & 15) == 2) actor.Record[0x2d] = 0;
                }
                return;
            }
            actor.Stepping = true; actor.StalledTicks = 0; actor.Record[0x2d] = 0x22; actor.Record[0x24] = 1;   // the route exists: the walk waits for its next step (state 1; state 0 would reset the route cursor +28)   // movement state 2 for every unit (90E9 skips idle-only rules)
        }
        BindWalk(actor);
        uint x = System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(actor.Record.AsSpan(4)), y = System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(actor.Record.AsSpan(8));
        byte flags = WalkOnce(actor);
        // Adapter: the original ends the walk one update after the last step (7FA7 answers «none» on the next update); the tuned engagement timing of the port ends it at once, as the previous adapter did (docs/unit-motion.md).
        if (!OriginalWalkEnd && flags == 0 && actor.Record[0x2c] == 0 && (actor.Record[0x24] & 7) == 1 && actor.Route.Count == 0) flags = WalkOnce(actor);
        bool moved = x != System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(actor.Record.AsSpan(4)) || y != System.Buffers.Binary.BinaryPrimitives.ReadUInt32LittleEndian(actor.Record.AsSpan(8));
        if ((actor.Record[0x24] & 7) >= 3 && !moved && actor.Record[0x2c] != 0) actor.StalledTicks++; else actor.StalledTicks = 0;
        if (actor.StalledTicks > 120)
        {
            EndStep(actor); actor.Route.Clear(); actor.Goal = null; actor.Target = 0;   // ADAPTER: the original would stand here for ever; 9A8E gives up the cell the unit was leaving
            Log($"{actor.Source.TemplateName}: движение остановлено свойствами местности.");
        }
        if ((flags & 0x80) != 0) { actor.Route.Clear(); actor.ReplanTimer = 0; actor.Record[0x2d] = 0; }   // 7FA7 refused the step (the cell is not free any more): the route is dropped, the goal is kept
        bool stepOver = flags == 0 && actor.Record[0x2c] == 0 && (actor.Record[0x24] & 7) == 1;   // 71F5: the step ended; the next one is taken on the next update
        if (stepOver) actor.Stepping = false;
        if ((flags & 0xc0) != 0 || actor.StalledTicks > 120)
        {
            actor.Stepping = false; actor.Record[0x24] = 0;
            if ((flags & 0x80) == 0 && actor.Route.Count == 0) actor.Record[0x2d] = 0;   // 92CA: the walk ends in rest; the standing frame was written by the finish of 70B0
        }
    }
    /// <summary>Phase-1 attack loop of 843E/8EC7: reach 8B5E, swing delay 8AF4, turn, swing request 8C7C and the
    /// animation impact (945E) resolved by the strike effect. Returns true while the unit stays engaged in place.</summary>
    /// <summary>A sound to play: bank (ARMY__0n.FX), number, the random byte that picks the variant (9E69) and the point.</summary>
    public readonly record struct SoundEvent(string Bank, int Id, byte Random, Vector2 Position);
    /// <summary>Sounds raised by the simulation since the scene last drained them.</summary>
    public List<SoundEvent> Sounds { get; } = [];
    private byte SoundRandom() => _aiRandom.Length > 0 ? _aiRandom[_aiRandom3++] : (byte)0;
    /// <summary>1416B: the byte 9E69 is taken before the free voice is looked for (14188 before 141A1), so the stream [19ED], from which the garrisons of the AI draw too (209B0), goes on also when the sound is not heard. Until 25.12 a full list
    /// took no byte: only the scene empties the list, so a world that ran its journal again came to another [19ED] than the one that was played.
    /// 11087 runs its steps with the sound switched off (1109C: [9091] = 0), and 1416B then returns before it takes the byte: an arrival and the time spent on other maps are silent and leave [19ED] alone.</summary>
    internal void Raise(string bank, int id, Vector2 at) { if (LeaderAway && !Rules.OldLoad || NoSound) return; byte variant = SoundRandom(); if (Sounds.Count < 64) Sounds.Add(new(bank, id, variant, at)); }
    /// <summary>A416: a sound of the object's army bank at its position; number 0 is silent.</summary>
    /// <summary>The army byte of an object (+00) indexes the scenario's list of army files (ARMY__00..03 and ARMY__05 on the first map).</summary>
    private string ArmyBank(byte army) => _armyFiles.Count > army ? _armyFiles[army].Replace(".DAT", ".FX") : $"ARMY__{army:00}.FX";
    private List<string> _armyFiles = [];
    /// <summary>The template table of the army (0ABh bytes per template, the records of the DAT file), for the tables of the armies of the state record.</summary>
    public byte[] ArmyTemplateTable(int army)
    {
        if (army >= _armyFiles.Count || !_templateData.Armies.TryGetValue(_armyFiles[army], out var data)) return [];
        var table = new byte[data.Templates.Length * 0xab];
        for (int i = 0; i < data.Templates.Length; i++) Convert.FromHexString(data.Templates[i].RawRecordHex).AsSpan(0, Math.Min(0xab, data.Templates[i].RawRecordHex.Length / 2)).CopyTo(table.AsSpan(i * 0xab));
        return table;
    }
    private TemplatesData _templateData = new();
    private void ObjectSound(SkirmishActor actor, uint id)
    {
        if (id != 0) Raise(ArmyBank(actor.Record[0]), (int)id, actor.Position);
    }
    /// <summary>A4C2: a sound of the shared bank WORK.FX at the cell (+20/+21 of a squad or command); number 0 is allowed.</summary>
    private void WorkSound(uint id, byte cellX, byte cellY)
    {
        Raise("WORK.FX", (int)id, new Vector2(cellX * 32 + 16, cellY * 32 + 16));
    }
    /// <summary>A47E: a sound of the effect's army bank (+01) at the effect point (+07/+0C); number 0 is allowed.</summary>
    internal void EffectSound(ReadOnlySpan<byte> effect, int? id)
    {
        if (id is not { } sound) return;
        Raise(ArmyBank(effect[1]), sound, new Vector2(BinaryPrimitives.ReadUInt32LittleEndian(effect[7..]), BinaryPrimitives.ReadUInt32LittleEndian(effect[0xc..])));
    }
    /// <summary>Live arrow effect records (22h bytes, ARMY__00.WRK type 2).</summary>
    public List<byte[]> Arrows => [.. Stones.Where(r => r[0] == ArrowType && r[1] == 0)];
    public const byte ArrowType = 2;
    /// <summary>One AH = 1 step of an arrow (type 2 of army 0, WRK 593) inside the pool pass of 96CD.</summary>
    private void StepArrow(byte[] arrow)
    {
        int plane = Occupancy.Width * Occupancy.Height;
        {
            uint x = BinaryPrimitives.ReadUInt32LittleEndian(arrow.AsSpan(7)), y = BinaryPrimitives.ReadUInt32LittleEndian(arrow.AsSpan(0xc));
            var found = OriginalCombatRules.FindStruck(x, y, arrow[5], (byte)Map.Width, Map.Cells, _properties,
                (p, cell) => Occupancy.Cells[p * plane + cell], r => FindStanding(r) is { } a ? (a.Record, a.Parameters) : null);
            var victim = FindStanding(found.Reference); byte owner = arrow[2]; int whole = victim?.Health ?? 0;
            var (state, arrowSound, argument) = OriginalArrowRules.Step(arrow, victim != null ? victim.Record : new byte[54], victim != null ? victim.Parameters : new byte[171],
                victim != null, (uint)(Map.Width * 32), (uint)(Map.Height * 32), _terrainCatalog.NextRandomByte, ExtendedReceiver); // C167
            EffectSound(arrow, arrowSound);
            if (state == ArrowState.Flying) return;
            SkilledShot(arrow, victim, whole); ForgedBlow(owner, UpgradeBranch.Archers, victim, whole); OneBlow(owner, victim, whole);
            // The arrow's record goes on in its slot: as a spark (6FE, 735: the pool steps it), as a fallen arrow (7FE) or one that sticks in the object (AEB).
            if (state is ArrowState.Dropped or ArrowState.Stuck) { if (!Fx.SpendArrow(arrow, state == ArrowState.Stuck, argument)) Stones.Remove(arrow); }
            else if (state == ArrowState.Freed) Stones.Remove(arrow);
            if (victim is { Alive: false }) Kill(victim);
        }
    }
    /// <summary>Live missile effects, 22h-byte records: catapult stones (type 8) and their explosions (10), fire shots (11h)
    /// and their smoke (12h).</summary>
    public EffectRecords Stones { get; } = new();
    /// <summary>Effect loop 96CD for stones: flight D6E6; on landing BD0F hits the cell (planes 0 and 1) and the stone
    /// becomes an explosion; the cell gets a crater (CFAC AX=300h).</summary>
    /// <summary>AH = 0 of the stones that 9727 makes in the pool (<see cref="SkirmishEffects"/>): the smoke column 0Bh (9D5), the big explosion 0Ch (A44: frame 85h, the sound 9) and the explosions 0Dh/0Eh
    /// (A6C/AB4, <see cref="OriginalObjectScripts.Explosion"/>: the sound 0Ah/0Bh and, at BL ≥ 4, 3 or 5 fragments of the army 0 type 9 (8DA, planks), which the pool makes and steps (SkirmishEffects.FragmentKind)).</summary>
    private void CreateStone(byte[] r, byte bl)
    {
        if (r[0] == OriginalBurnRules.Column) OriginalBurnRules.CreateColumn(r);
        else if (r[0] == OriginalBurnRules.Small) { var outer = FireWorld.Current; FireWorld.Current = r; OriginalBurnRules.Ignite(r, FireWorld); FireWorld.Current = outer; }   // CE3 AH = 0
        else if (r[0] == OriginalCatapultRules.BigExplosion) EffectSound(r, OriginalCatapultRules.CreateBigExplosion(r));
        else OriginalObjectScripts.Explosion(new ExplosionWorld(this, r), r, 0, bl, r[0] == 0x0e);
    }
    /// <summary>The services of the explosions A6C/AB4: the sound FS:35 and the fragments FS:19 (9727 with the army of the record, type 9, layer 1).</summary>
    private sealed class ExplosionWorld(Skirmish battle, byte[] record) : StubObjectScriptWorld("explosion A6C/AB4")
    {
        public override void Sound35(uint id) => battle.EffectSound(record, (int)id);
        public override void EffectAt(byte army, byte type, byte layer, uint x, uint y) => battle.Fx.Create(army, type, layer, x, y, record, 0);
    }
    /// <summary>BDCF takes the object of the plane whether it has health or not: a fallen unit that waits for its turn gets the mark of the blow (+17), and dies by it (95D3).</summary>
    private (byte[] Record, byte[] Template) StruckRecord(uint reference, List<SkirmishActor> struck, List<int>? whole = null)
    {
        if (Find(reference) is { } standing) { struck.Add(standing); whole?.Add(standing.Health); return (standing.Record, standing.Parameters); }
        return !Rules.OldFallenBlows && ActorOf(reference) is { } fallen ? (fallen.Record, fallen.Parameters) : (new byte[0x40], new byte[171]);
    }
    private void StepStone(byte[] stone) { using var source = LegendDamageFrom(LegendSourceOf(stone)); _striker = ShotBy(stone); _shotGrade = stone.Length > 0x22 ? stone[0x22] : 0; FlyStone(stone); _striker = 0; _shotGrade = 0; }
    private void FlyStone(byte[] stone)
    {
        if (_skillShots != null && StepFlame(stone)) return;
        if (IsOwnScript(stone)) { StepRock(stone, _poolStep); return; }
        if (stone[0] == ArrowType) { StepArrow(stone); return; }
        int plane = Occupancy.Width * Occupancy.Height;
        {
            if (stone[0] == OriginalCatapultRules.Stone) OriginalCatapultRules.StoneStep(new StoneBridge(this, stone), stone);
            else if (stone[0] == OriginalCatapultRules.Explosion) OriginalCatapultRules.Smoke(stone, Wind.X, Wind.Y);
            else if (stone[0] == OriginalCatapultRules.Bolt)
            {
                uint width = (uint)(Map.Width * 32), height = (uint)(Map.Height * 32);
                var landed = OriginalCatapultRules.StepBolt(stone, width, height, _terrainCatalog.NextRandomByte, _terrainCatalog.NextSecondaryByte, (tx, ty) =>
                {
                    uint sx = BinaryPrimitives.ReadUInt32LittleEndian(stone.AsSpan(7)), sy = BinaryPrimitives.ReadUInt32LittleEndian(stone.AsSpan(0xc));
                    if (sx >= width || sy >= height) return null;   // 9727 rejects points outside the map
                    var shot = new byte[0x22]; shot[5] = 1;
                    BinaryPrimitives.WriteUInt32LittleEndian(shot.AsSpan(7), sx); BinaryPrimitives.WriteUInt32LittleEndian(shot.AsSpan(0xc), sy);
                    EffectSound(shot, OriginalFireRules.Create(shot, ReadOnlySpan<byte>.Empty, tx, ty, width, height, _terrainCatalog.NextRandomByte, _terrainCatalog.NextSecondaryByte));
                    Shot(shot); Stones.Add(shot); return shot;
                });
                if (landed is var (bx, by))
                {
                    var struck = new List<SkirmishActor>(); var whole = new List<int>();
                    OriginalCatapultRules.Hit(OriginalCatapultRules.Attack, 3, 3, bx, by, 1, 1, (byte)Map.Width, (byte)Map.Height,
                        (p, cell) => p * plane + cell < Occupancy.Cells.Length ? Occupancy.Cells[p * plane + cell] : 0,
                        r => StruckRecord(r, struck, whole), ExtendedReceiver); // C167
                    foreach (var (victim, health) in struck.Zip(whole)) { ForgedBlow(stone[2], UpgradeBranch.Siege, victim, health); OneBlow(stone[2], victim, victim.Health); if (!victim.Alive) Kill(victim); }
                    PierceOn(stone, struck); EffectSound(stone, OriginalCatapultRules.CreateBigExplosion(stone));
                }
            }
            else if (stone[0] == OriginalCatapultRules.BigExplosion) OriginalCatapultRules.StepBigExplosion(stone);
            else if (stone[0] is 0x0d or 0x0e) OriginalObjectScripts.Explosion(new ExplosionWorld(this, stone), stone, 1, 0, stone[0] == 0x0e);   // AD5: the frames, then free
            else if (stone[0] == OriginalFireRules.Shot)
            {
                SkirmishActor? hit = null; byte owner = stone[2]; int whole = 0;
                var (outcome, fireSound) = OriginalFireRules.Step(stone, (x0, y0) =>
                    {
                        if (x0 >= Map.Width * 32 || y0 >= Map.Height * 32) return;   // 9727 rejects points outside the map
                        var trail = new byte[0x22]; trail[5] = 1;
                        BinaryPrimitives.WriteUInt32LittleEndian(trail.AsSpan(7), x0); BinaryPrimitives.WriteUInt32LittleEndian(trail.AsSpan(0xc), y0);
                        OriginalFireRules.CreateTrail(trail); Stones.Add(trail);
                    },
                    (px, py) =>
                    {
                        var found = OriginalCombatRules.FindStruck(px, py, stone[5], (byte)Map.Width, Map.Cells, _properties,
                            (p, cell) => Occupancy.Cells[p * plane + cell], r => FindStanding(r) is { } a ? (a.Record, a.Parameters) : null);
                        hit = FindStanding(found.Reference); whole = hit?.Health ?? 0;
                        return (hit != null ? (hit.Record, hit.Parameters) : null, found.TerrainClass);
                    }, (uint)(Map.Width * 32), (uint)(Map.Height * 32), _terrainCatalog.NextRandomByte, ExtendedReceiver); // C167
                if (outcome != FireOutcome.Flying) { SkilledShot(stone, hit, whole); ForgedBlow(owner, UpgradeBranch.Archers, hit, whole); OneBlow(owner, hit, whole); }
                if (hit is { Alive: false }) Kill(hit);
                EffectSound(stone, fireSound);
                FireWorld.Current = stone;
                if (outcome == FireOutcome.Ignite) OriginalBurnRules.Ignite(stone, FireWorld);
                else if (outcome == FireOutcome.Deflect) OriginalBurnRules.CreateEmbers(stone);
            }
            else if (stone[0] == OriginalFireRules.Trail) OriginalFireRules.StepTrail(stone, Wind.X, Wind.Y);
            else if (stone[0] is OriginalBurnRules.Small or OriginalBurnRules.Medium or OriginalBurnRules.Large) 
            {
                FireWorld.Current = stone; FightFire(stone); var burning = Rules.Grades && stone[0x17] == 2 ? Find(BinaryPrimitives.ReadUInt32LittleEndian(stone.AsSpan(0x18))) : null; int whole = burning?.Health ?? 0;
                OriginalBurnRules.Step(stone, FireWorld); GradedBlow(burning, whole);
            }
            else if (stone[0] == OriginalBurnRules.Embers) OriginalBurnRules.StepEmbers(stone);
            else if (stone[0] == OriginalBurnRules.Column) OriginalBurnRules.StepColumn(stone, Wind.X, Wind.Y, (uint)(Map.Width * 32), (uint)(Map.Height * 32));
        }
    }
    /// <summary>After one pass of the pool: the objects that the fire touched and that died.</summary>
    private void FinishStones()
    {
        foreach (var burnt in _fireWorld?.Touched ?? []) if (!burnt.Alive && Actors.Contains(burnt) && !burnt.Dying) { _striker = BurntBy(burnt); Kill(burnt); _striker = 0; } else Wounded(burnt, BurntBy(burnt));
        _fireWorld?.Touched.Clear(); _burntBy?.Clear();
    }
    /// <summary>The services of the stone script (85A) over the skirmish: the cell is struck by BD0F with the attack 0Ah of kind 2 on planes 0 and 1, the crater is CFAC AX = 300h.</summary>
    private sealed class StoneBridge(Skirmish battle, byte[] stone) : OriginalCatapultRules.IStoneWorld
    {
        public uint WidthPixels => (uint)(battle.Map.Width * 32);
        public uint HeightPixels => (uint)(battle.Map.Height * 32);
        public void Sound(Span<byte> effect, int id) => battle.EffectSound(effect, id);
        public void StrikeCell(byte x, byte y)
        {
            if (battle.ScatterStones(stone, x, y)) return; byte owner = stone[2];
            int plane = battle.Occupancy.Width * battle.Occupancy.Height;
            var struck = new List<SkirmishActor>(); var whole = new List<int>();
            OriginalCatapultRules.Hit(OriginalCatapultRules.Attack, 2, 3, x, y, 1, 1, (byte)battle.Map.Width, (byte)battle.Map.Height,
                (p, cell) => p * plane + cell < battle.Occupancy.Cells.Length ? battle.Occupancy.Cells[p * plane + cell] : 0,
                r => battle.StruckRecord(r, struck, whole), battle.ExtendedReceiver); // C167
            foreach (var (victim, health) in struck.Zip(whole)) { battle.ForgedBlow(owner, UpgradeBranch.Siege, victim, health); battle.OneBlow(owner, victim, victim.Health); if (!victim.Alive) battle.Kill(victim); }
        }
        public void Crater(byte x, byte y)
        {
            if (battle._terrainCatalog.Crater(battle.Map.Cells, (byte)battle.Map.Width, (byte)battle.Map.Height, x, y, 3) > 0) battle.TerrainRevision++;
        }
    }
    private FireWorldBridge? _fireWorld;
    private FireWorldBridge FireWorld => _fireWorld ??= new(this);
    /// <summary>World of the fire (CE3) in the skirmish, with the ported wind and burnt ground (CFAC AX=101h). Sounds are
    /// not played.</summary>
    private sealed class FireWorldBridge(Skirmish battle) : IFireWorld
    {
        public bool Damage(byte[] record, int amount) => battle.ExtendedReceiver?.Invoke(record, amount) == true; // C167
        public bool? Repaired(byte[] record) => battle.WideBurnHealed(Current, record); // C167
        public readonly HashSet<SkirmishActor> Touched = [];
        /// <summary>The effect being updated (A47E takes its army and point).</summary>
        public byte[] Current = new byte[0x22];
        private int Plane => battle.Occupancy.Width * battle.Occupancy.Height;
        public (byte[] Record, byte[] Template) Resolve(uint reference)
        {
            var actor = reference >= OldRecordIds ? battle.ActorOf(reference) : (battle.FastTick ? battle.FindLiveActor(reference) : battle.Actors.FirstOrDefault(a => a.Id == reference));   // G196
            if (actor == null) return (new byte[0x40], new byte[171]);   // gone: reads as dead
            Touched.Add(actor); battle.Burnt(actor); return (actor.Record, actor.Parameters);
        }
        public (uint Reference, byte Terrain) Struck(uint x, uint y, byte layer)
        {
            var found = OriginalCombatRules.FindStruck(x, y, layer, (byte)battle.Map.Width, battle.Map.Cells, battle._properties,
                (p, cell) => battle.Occupancy.Cells[p * Plane + cell], r => battle.FindStanding(r) is { } a ? (a.Record, a.Parameters) : null);
            return (found.Reference, found.TerrainClass);
        }
        public (uint Reference, byte Terrain) InCell(uint x, uint y, byte layer)
        {
            int cell = (byte)(y >> 5) * battle.Map.Width + (int)(x >> 5);
            if (cell < 0 || cell >= battle.Map.Cells.Length) return (0, 0);
            return (battle.Occupancy.Cells[(layer & 3) * Plane + cell], (byte)(battle._properties[(int)(battle.Map.Cells[cell] & 0xffff) * 8] & 7));
        }
        public void Spawn(byte army, byte type, byte layer, uint x, uint y, byte? height)
        {
            if (x >= battle.Map.Width * 32 || y >= battle.Map.Height * 32) return;   // 9727 rejects points outside the map
            var effect = new byte[0x22]; effect[1] = army; effect[5] = layer;
            BinaryPrimitives.WriteUInt32LittleEndian(effect.AsSpan(7), x); BinaryPrimitives.WriteUInt32LittleEndian(effect.AsSpan(0xc), y);
            if (type == OriginalBurnRules.Embers) { OriginalBurnRules.CreateEmbers(effect); if (height is { } h) effect[0x11] = h; }
            else if (type == OriginalBurnRules.Small) { var outer = Current; Current = effect; OriginalBurnRules.Ignite(effect, this); Current = outer; }
            else return;
            if (effect[0] != 0xff) { battle.Shot(effect); battle.Stones.Add(effect); }
        }
        public void Sound(int id) => battle.EffectSound(Current, id);
        public void Scorch(byte x, byte y)
        {
            if (battle._terrainCatalog.Scorch(battle.Map.Cells, (byte)battle.Map.Width, (byte)battle.Map.Height, x, y, 1) > 0) battle.TerrainRevision++;   // CFAC AX=101h
        }
        public (int X, int Y) Drift => (battle.Wind.X, battle.Wind.Y);
    }
    /// <summary>Sparks and chips (ARMY__00 effect types 4 and 5) alive in the effect pool: the records of 22h bytes (+0 type, +3 frame, +7/+0Ch point). 8 frames of 2 updates (WRK 6FE, 735).</summary>
    public List<byte[]> Sparks => _fx?.Records(0, 4, 5) ?? [];
    /// <summary>The fragments of the army 0 (type 9, 8DA, flying planks) that the explosions throw: flying (height +10, 8.8 px), then lying for a while.</summary>
    public List<byte[]> Fragments => _fx?.Records(0, 9) ?? [];
    /// <summary>The live records of the pool of the army whose type is among the given ones (for the drawing).</summary>
    public List<byte[]>? PoolEffects(byte army, params byte[] types) => _fx?.Records(army, types);
    /// <summary>True for a record of <see cref="Stones"/> that the effect scripts of the armies drive (sparks, the dust of the cargo and of the gates): the skirmish does not step or draw them itself.</summary>
    public bool IsPoolDriven(byte[] record) => _fx?.Drives(record) ?? false;
    /// <summary>True for a pool record whose picture is drawn from the pool (not the stones, which the skirmish draws).</summary>
    public bool IsPoolDrawn(byte[] record) => _fx?.Drawn(record) ?? false;
    private void AddSpark(byte[] effect, uint x, uint y) => Fx.Adopt(0, effect[0], effect[5], x, y, effect);

    /// <summary>The axe of a worker at a tree (effect type 6, WRK 762): the hit on the cell, a chopped-tree sound and chips (hard spark).</summary>
    private void ChopHit(SkirmishActor worker, WorkerImpact hit)
    {
        using var source = LegendDamageFrom(worker.Id); // C167
        if (hit.X >= Map.Width * 32 || hit.Y >= Map.Height * 32) return;
        int plane = Occupancy.Width * Occupancy.Height;
        (uint X, uint Y) at = Rules.OldPlayerMaps ? (hit.X, hit.Y) : (hit.TargetX, hit.TargetY);   // 77B..781: FS:11 looks into the cell of the aim (+28/+2A of 93AD), the chips fly from the axe; before the version 31 the cell of the axe was asked
        if (at.X >= Map.Width * 32 || at.Y >= Map.Height * 32) return;
        // The layer of the blow is +27 (9488), where C0F6 keeps its count of 50 updates: an order to dig in the middle of a swing gives the plane 3, [18DA], the bytes of the fog. The original takes four of them for a
        // reference; 0 is no object, any other value points beside the objects, and what lies there cannot be repeated. ADAPTER: the port finds nothing there.
        var found = OriginalCombatRules.CellObject(at.X, at.Y, hit.Layer, (byte)Map.Width, Map.Cells, _properties, (p, cell) => p < 3 ? Occupancy.Cells[p * plane + cell] : 0);
        var victim = FindStanding(found.Reference); if (Rules.CarefulAxes && victim is { Structure: false } && victim.Record[3] == worker.Record[3]) { victim = null; found = default; }
        var effect = new byte[0x22]; effect[0] = 6; effect[5] = hit.Layer;
        BinaryPrimitives.WriteUInt32LittleEndian(effect.AsSpan(7), hit.X); BinaryPrimitives.WriteUInt32LittleEndian(effect.AsSpan(0xc), hit.Y);
        int? sound = OriginalCombatRules.CellHitEffect(effect, worker.Record, victim != null ? victim.Record : new byte[54], victim != null ? victim.Parameters : worker.Parameters,
            victim != null ? found : found with { Reference = 0 }, _terrainCatalog.NextRandomByte, ExtendedReceiver); // C167
        EffectSound(effect, sound);
        if (effect[0] is 4 or 5) AddSpark(effect, hit.X, hit.Y);
        if (victim is { Alive: false }) Kill(victim);
        if (victim == null && WorkerCrafts) SharpAxe(worker);   // 01.01.2027: «Острые топоры»
    }

    private void ResolveImpact(SkirmishActor actor, SkirmishActor? target, WorkerImpact impact) { using var source = LegendDamageFrom(actor.Id); _striker = actor.Id; LandImpact(actor, target, impact); _striker = 0; }
    private void LandImpact(SkirmishActor actor, SkirmishActor? target, WorkerImpact impact)
    {
        if (impact.X >= Map.Width * 32 || impact.Y >= Map.Height * 32) return; // 9727 rejects points outside the map
        Effects.Add(new BattleEffect { From = actor.Position, To = new Vector2(impact.X, impact.Y), Team = actor.Team });
        if (impact.Code == 0 && impact.Army == 3 && IsMageUnit(actor)) { MageDischarge(actor, impact); return; }   // 9727: BL = 0, the effect table of army 3
        if (impact.Code >= 128 && (impact.Code & 0x7f) == 0)
        {
            int plane = Occupancy.Width * Occupancy.Height;
            var found = OriginalCombatRules.FindStruck(impact.X, impact.Y, impact.Layer, (byte)Map.Width, Map.Cells, _properties,
                (p, cell) => Occupancy.Cells[p * plane + cell], r => FindStanding(r) is { } a ? (a.Record, a.Parameters) : null);
            var victim = FindStanding(found.Reference);
            var strike = new byte[0x22]; strike[5] = impact.Layer; int whole = victim?.Health ?? 0;   // 9727: BH
            int? strikeSound = OriginalCombatRules.StrikeEffect(strike, actor.Record, victim != null ? victim.Record : new byte[54],
                victim != null ? victim.Parameters : actor.Parameters, victim != null, _terrainCatalog.NextRandomByte, ExtendedReceiver, LegendStrike(actor)); // C167
            var point = new byte[0x22]; BinaryPrimitives.WriteUInt32LittleEndian(point.AsSpan(7), impact.X); BinaryPrimitives.WriteUInt32LittleEndian(point.AsSpan(0xc), impact.Y);
            EffectSound(point, strikeSound);
            if (strike[0] is 4 or 5) AddSpark(strike, impact.X, impact.Y);
            bool heavy = SkilledBlow(actor, victim, whole); ForgedBlow(actor.Record[3], BranchOf(actor), victim, whole, heavy); OneBlow(actor.Record[3], victim, whole);
            if (victim is { Alive: false }) Kill(victim);
            return;
        }
        if (impact.Code >= 128 && (impact.Code & 0x7f) == 2)
        {
            // 9727 places effect type 2 (army 0) at the strike point; WRK 593 aims and launches the arrow.
            var arrow = new byte[0x22]; arrow[0] = 2; arrow[1] = 0; arrow[5] = impact.Layer;
            BinaryPrimitives.WriteUInt32LittleEndian(arrow.AsSpan(7), impact.X); BinaryPrimitives.WriteUInt32LittleEndian(arrow.AsSpan(0xc), impact.Y);
            EffectSound(arrow, OriginalArrowRules.Create(arrow, actor.Record, impact.TargetX, impact.TargetY, (uint)(Map.Width * 32), (uint)(Map.Height * 32),
                _terrainCatalog.NextRandomByte, _terrainCatalog.NextSecondaryByte));
            Shot(arrow); SkilledLaunch(actor, target, arrow, impact); Stones.Add(arrow); return;
        }
        if (impact.Code >= 128 && (impact.Code & 0x7f) == OriginalCatapultRules.Stone)
        {
            // 9727 places effect type 8 at the strike point; WRK 85A aims and launches the stone.
            var stone = new byte[0x22]; stone[0] = OriginalCatapultRules.Stone; stone[5] = impact.Layer;
            BinaryPrimitives.WriteUInt32LittleEndian(stone.AsSpan(7), impact.X); BinaryPrimitives.WriteUInt32LittleEndian(stone.AsSpan(0xc), impact.Y);
            EffectSound(stone, OriginalCatapultRules.Create(stone, AimOf(actor, 1), impact.TargetX, impact.TargetY, (uint)(Map.Width * 32), (uint)(Map.Height * 32),
                _terrainCatalog.NextRandomByte, _terrainCatalog.NextSecondaryByte));
            Shot(stone); SkilledLaunch(actor, target, stone, impact); Stones.Add(stone); return;
        }
        if (impact.Code >= 128 && (impact.Code & 0x7f) == OriginalFireRules.Shot)
        {
            // 9727 places effect type 11h at the strike point; WRK BAB aims and launches the fire shot.
            var shot = new byte[0x22]; shot[0] = OriginalFireRules.Shot; shot[5] = impact.Layer;
            BinaryPrimitives.WriteUInt32LittleEndian(shot.AsSpan(7), impact.X); BinaryPrimitives.WriteUInt32LittleEndian(shot.AsSpan(0xc), impact.Y);
            EffectSound(shot, OriginalFireRules.Create(shot, actor.Record, impact.TargetX, impact.TargetY, (uint)(Map.Width * 32), (uint)(Map.Height * 32),
                _terrainCatalog.NextRandomByte, _terrainCatalog.NextSecondaryByte));
            Shot(shot); Stones.Add(shot); return;
        }
        if (impact.Code >= 128 && (impact.Code & 0x7f) == OriginalCatapultRules.Bolt)
        {
            // 9727 places effect type 1Dh at the strike point; WRK 12EC aims and launches the bolt.
            var bolt = new byte[0x22]; bolt[0] = OriginalCatapultRules.Bolt; bolt[5] = impact.Layer;
            BinaryPrimitives.WriteUInt32LittleEndian(bolt.AsSpan(7), impact.X); BinaryPrimitives.WriteUInt32LittleEndian(bolt.AsSpan(0xc), impact.Y);
            OriginalCatapultRules.CreateBolt(bolt, AimOf(actor, 0), impact.TargetX, impact.TargetY, (uint)(Map.Width * 32), (uint)(Map.Height * 32),
                _terrainCatalog.NextRandomByte, _terrainCatalog.NextSecondaryByte);
            Shot(bolt); SkilledLaunch(actor, target, bolt, impact); Stones.Add(bolt); return;
        }
        // 99h (10B3), 9Ch (129D), A1h (1481), A2h (14CE): the blow of a raven, of the bewitched warrior, of a wolf, of a bear; its AH = 0 strikes and turns into a spark. Any other type is only asked for.
        EffectRequests.Add((impact.Army, impact.Code, impact.X, impact.Y)); if (EffectRequests.Count > 256) EffectRequests.RemoveAt(0);
        _blowTarget = target; Fx.Request(impact.Army, impact.Code, impact.Layer, impact.X, impact.Y, actor.Record, EffectParent(actor), 0, 0, 0); _blowTarget = null;
        if (target is { Alive: false, Removed: false }) Kill(target);
        if (_blowVictim != 0 && (FastTick ? FindLiveActor(_blowVictim) : Actors.FirstOrDefault(a => a.Id == _blowVictim)) is { Alive: false, Removed: false } struck) Kill(struck);   // G196
        _blowVictim = 0;
    }
    /// <summary>The debris of a collapsing building falls on the units standing in its footprint and one cell around it: each takes a hit of
    /// <see cref="DebrisAttack"/> (the combat formula BFC9, kind 3), weak ones die. An addition of the port (asked for; the original code of the
    /// ruin effects, ARMY__02 types 21h..28h, only leaves the ruin picture for 5000 ticks).</summary>
    private const byte DebrisAttack = 16;
    /// <summary>For the checks against the original (mode siege): the debris the user asked for hurts nobody.</summary>
    [field: ImageDefault] internal bool NoDebris { get; set; }
    /// <summary>The checks against the stand, which has no 44C0: the fall of the leader does not end the game, nor does the way out of the cave (map 10)</summary>
    [field: ImageDefault] internal bool NoDefeat { get; set; }
    /// <summary>For the comparison with the original: a game without a sound card, where 1416B returns before it takes a byte of the third stream.</summary>
    [field: ImageDefault] internal bool NoSound { get; set; }
    /// <summary>Destroyed buildings that are still falling apart (the port's collapse, asked for by the user 22.11): the rest of the destruction frames run, dust rises; Left counts down
    /// from <see cref="CollapseTicks"/>. The ruin that stays after it is the original's: the effect DAT[50] of the pool (<see cref="CollapseEffect"/>).</summary>
    public List<(int Template, ushort Frame, Vector2 Point, byte Owner, int Left)> Ruins { get; } = [];
    /// <summary>The updates of the port's fall through the remaining destruction frames.</summary>
    public const int CollapseTicks = 90;
    /// <summary>The ruins of the pool: ARMY__02 types 21h..25h, 27h, 28h (1A65..1ABE: the frame +1 and the owner +3 of the collapsed building, 1388h steps of the pool, two per update).</summary>
    /// <summary>The ruins of the pool: ARMY__02 types 21h..28h (1A65..) and ARMY__01 types 16h..1Ah (117B, 11A2, 11AC, 11B6, 11C0: the same record, the frame +3 and the owner +2 of the building for 1388h steps).</summary>
    public List<byte[]> PoolRuins => _fx == null ? [] : [.. _fx.Records(2, 0x21, 0x22, 0x23, 0x24, 0x25, 0x27, 0x28), .. _fx.Records(1, 0x16, 0x17, 0x18, 0x19, 0x1a)];
    /// <summary>CA28..CA3B: the collapse of a finished building (+17 bit 80h clear) calls 9727 with the ruin DAT[50] of its army (BH = 0, the record pushed: the script copies its frame and owner); FFh: none.</summary>
    private void CollapseEffect(SkirmishActor building)
    {
        var r = building.Record; if ((BinaryPrimitives.ReadUInt16LittleEndian(r.AsSpan(0x17)) & 0x80) != 0 || building.Parameters.Length <= 0x50 || building.Parameters[0x50] == 0xff) return;
        Fx.Create(r[0], building.Parameters[0x50], 0, BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(4)), BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(8)), r, building.Id);
    }
    /// <summary>The dust of the falling buildings, a picture of the port. It has no slot in the pool of the effects: there it shifted the slots of the arrows, and they flew in another order than in the original (docs/player-maps.md).</summary>
    [field: ImageDefault(Empty = true)] public List<byte[]> Dust { get; } = [];
    private void StepDust()
    {
        foreach (var dust in Dust) OriginalBurnRules.StepColumn(dust, Wind.X, Wind.Y, (uint)(Map.Width * 32), (uint)(Map.Height * 32));
        Dust.RemoveAll(d => d[0] == 0xff);
    }
    private void CollapseDust((int Template, ushort Frame, Vector2 Point, byte Owner, int Left) ru)
    {
        var template = _templates.Armies["ARMY__02.DAT"].Templates[ru.Template]; var fp = template.Construction;
        // The dust is a picture of the port: it may not take the random numbers of the world, or every fight after a fallen building goes another way (docs/siege.md).
        byte Any(int n) => Rules.OldSiege ? _terrainCatalog.NextRandomByte() : (byte)((ru.Left * 0x9e35 + n * 0x5bd1 + (int)ru.Point.X) >> 5);
        int rx = Any(0) % Math.Max(1, fp.FootprintWidth * 32) - fp.FootprintWidth * 16, ry = Any(1) % Math.Max(1, fp.FootprintHeight * 32) - fp.FootprintHeight * 16;
        var dust = new byte[0x22]; OriginalBurnRules.CreateColumn(dust);
        BinaryPrimitives.WriteUInt32LittleEndian(dust.AsSpan(7), (uint)Math.Max(0, ru.Point.X + rx)); BinaryPrimitives.WriteUInt32LittleEndian(dust.AsSpan(0xc), (uint)Math.Max(0, ru.Point.Y + ry + fp.FootprintHeight * 8));
        if (Rules.OldPlayerMaps) Stones.Add(dust); else Dust.Add(dust);
    }
    private void CollapseDebris(SkirmishActor building)
    {
        if (NoDebris) return;
        var area = new HashSet<Vector2I>();
        foreach (var cell in FootprintCells(building, building.Cell))
            for (int dy = -1; dy <= 1; dy++) for (int dx = -1; dx <= 1; dx++) area.Add(cell + new Vector2I(dx, dy));
        int hurt = 0;
        foreach (var unit in Actors.Where(a => a.Alive && !a.Structure && area.Contains(a.Cell)).ToArray())
        {
            OriginalCombatRules.Hit(unit.Record, unit.Parameters, DebrisAttack, 3, _terrainCatalog.NextRandomByte, ExtendedReceiver); // C167: route full damage to the optional world counter.
            hurt++;
            if (!unit.Alive) Kill(unit);
        }
        if (hurt > 0 && building.Team == 0) Log($"Обломки здания ({building.Source.TemplateName.ToLowerInvariant()}) задели бойцов: {hurt}.");
    }
    /// <summary>A unit with the health 0 keeps his cell and his place until his next turn of the pass, where 90EF finds it (<see cref="StruckDown"/>, <see cref="Bury"/>), whoever struck him; the rest dies at once.</summary>
    private void Kill(SkirmishActor target)
    {
        if (target.OldRecord) { EndOldRecord(target); return; }
        BookSlain(target);
        if (StruckDown(target) || !Rules.OldLostShot && target.Collapsing) return;   // he falls in his own turn; a building in the countdown of its tail is dead already, a late arrow changes nothing (BFC9 asks for +19 > 0)
        Bury(target);
    }
    internal void StrikeForTest(SkirmishActor target) { target.Health = 0; Kill(target); }
    private void Bury(SkirmishActor target)
    {
        BledToDeath(target); LeaderContinuation(target); if (StruckDown(target)) DeathHead(target); Remove(target, true);
    }
    /// <summary>The removal at the end of the frame tail's countdown (C8E0..CA3B: at +19 = FAh the tail has just made the ruin DAT[50] and calls 98CC). The port's debris falls on the beaten-down
    /// and the demolished buildings, not on the worn and decayed ones (with it there the red AI loses the soldiers of its march, SkirmishRivalChecks — debt, docs/continuation.md).</summary>
    private void KillAfterTail(SkirmishActor target) { if (target.OldRecord) EndOldRecord(target); else RemoveAfterTail(target); }
    private void RemoveAfterTail(SkirmishActor target) => Remove(target, target.Demolished || target.Struck, ruin: false, now: true);
    /// <summary>Kill, with the port's debris that hurts the units around a collapsing building only when <paramref name="debris"/> is set. A building whose script runs the frame tail
    /// (<see cref="TailLed"/>) is not removed here: it is left to the tail's countdown FFh→FAh (Collapsing), which removes it through <see cref="KillAfterTail"/>; <paramref name="now"/> removes it at once.</summary>
    private void Remove(SkirmishActor target, bool debris, bool ruin = true, bool now = false, bool ordered = false)
    {
        if (IsWorkerPit(target) || IsContainer(target) || IsDragon(target) || IsCaptive(target) || IsGroundItem(target) || IsManuscript(target) || _scripts.ContainsKey(target.Record)) return;   // a broken jug or chest falls apart by its own script (OriginalContainer); so does the dragon (2924..2945: FAh, the fall 11h, 98CC)
        if (target.Structure && !ordered && target is { Removed: false, Collapsing: false, Demolished: false }) SiteFell(target);
        if (!now && target.Structure && TailLed(target)) { if (!target.Removed) { target.Collapsing = true; target.Struck |= debris; } return; }
        if (!target.Removed) BookOf(ordered || target.Structure && target.Demolished && !target.Struck ? LedgerKind.Demolished : LedgerKind.Lost, target);
        target.Collapsing = false; target.Removed = true;
        if (IsPhantom(target)) _phantoms.Remove(target);
        Occupancy.ClearReference(target.Id);
        target.Route.Clear(); target.Stepping = false;
        target.Dying = !target.Structure;
        if (target.Structure) { if (debris) CollapseDebris(target); if (target.Index02 is 2 or 3 or 4 or 5 or 6 or 7 or 9 or 12 or 13 or 15 or 22 or 23 or 24) Ruins.Add((target.Index02, target.Frame, target.Position, target.Record[3], CollapseTicks)); if (ruin) CollapseEffect(target); }
        if (target.Structure && !Rules.OldSiege) DetachFromPool(target);   // 98CC: the record of a fallen building leaves the chain and counts as a loss of its owner ([19F5]/[19F9]); older journals kept it (docs/siege.md)
        if (IsAnimal(target) && Rules.OldRetreat) AnimalDied(target);
        Log($"{target.Title} {Gender(target.Title, target.Team == 0 ? ("потерян", "потеряна", "потеряны") : ("уничтожен", "уничтожена", "уничтожены"))}.");
    }
    /// <summary>95D3/A4DF for dead units: death frames by hit kind, then removal. Occupancy was already cleared by Kill.</summary>
    private void StepDeath(SkirmishActor actor)
    {
        LieDown(actor);
        DeathTail(actor);   // A4DF turns its frames on the even updates of +2E
    }
    private void LieDown(SkirmishActor actor)
    {
        var (special, voice) = OriginalDeathRules.Dispatch(actor.Record, actor.Parameters);
        if (special) { FallingDeath(actor); return; }
        if (voice is { } deathSound) ObjectSound(actor, deathSound);   // DAT[A7]
        OriginalDeathRules.Step(actor.Record, actor.Parameters, new DeathWorld(this, actor));
    }
    private sealed class DeathWorld(Skirmish battle, SkirmishActor actor) : IDeathWorld
    {
        /// <summary>A4FE: 43B0 with zero. A unit on the map has lost its footprint in <see cref="Skirmish.Remove"/> already; one whom CB21 has let out of a building after his death (3Ch of CB77) has just got it back.</summary>
        public void ClearOccupancy()
        {
            var place = actor.Record.AsSpan(4, 8).ToArray();   // A4F1..A506: 9A8E ends the step (+24 = 0), but he lies where he was
            if (actor.Record.Length >= 0x2e) battle.EndStep(actor);
            battle.Occupancy.ClearReference(actor.Id); place.CopyTo(actor.Record, 4);
        }
        /// <summary>9727 of the corpse: the type DAT[53 + kind] of the army of the dead unit (SkirmishDeathEffects).</summary>
        public void Corpse(byte army, byte code, uint x, uint y) => battle.DeathEffect(actor, army, code, x, y);
        public void Remove() { actor.Dying = false; battle.DetachFromPool(actor); }
        public byte TerrainClass() => (byte)(battle._properties[(int)(battle.Map.Cells[actor.Cell.Y * battle.Map.Width + actor.Cell.X] & 0xffff) * 8] & 7);
    }
    /// <summary>90E9 unit prefix; returns true when the unit died this update.</summary>
    private void TickVitals(SkirmishActor actor)
    {
        if (actor.ExtendedHealth != null) return; // C167: legends heal through their return rule, never the byte vitals.
        byte before = actor.Record[0x2d];
        (_vitalsWorld ??= new(this)).Current = actor; var refuge = RefugeOf(actor);
        OriginalCombatRules.Vitals(actor.Record, actor.Parameters, _globalTick, (byte)Map.Width, (byte)Map.Height, Map.Cells, _properties, _terrainCatalog, _vitalsWorld, bleeds: refuge == null);
        if (refuge != null) RunHome(actor, refuge);
        // 8E0E: a unit with +19 of 2 and less draws a new random cell in every update, and 939A of the same update reads that cell from +22/+23. The mirror follows it before the walk (docs/siege.md).
        if (!Rules.OldSiege)
        {
            if ((actor.Record[0x2d] >> 4) == 2)   // G196: avoid Vector2I alloc/compare when no walk request
            {
                var point = new Vector2I(actor.Record[0x22], actor.Record[0x23]);
                if (actor.Goal != point && (!actor.Worker || RecordLed(actor) || !Rules.OldPlayerMaps && !actor.Alive)) { actor.Goal = point; if (FlowHelps(actor)) actor.Route.Clear(); actor.ReplanTimer = 0; }
            }
        }
        else if (!actor.Worker && (actor.Record[0x2d] >> 4) == 2 && (before >> 4) != 2)
        { actor.Target = 0; actor.Goal = new Vector2I(actor.Record[0x22], actor.Record[0x23]); if (FlowHelps(actor)) actor.Route.Clear(); actor.ReplanTimer = 0; }
    }
    private VitalsWorld? _vitalsWorld;
    /// <summary>The participants whose leader entry [1CCB + 16h · participant] 8A54 erased (FFh: the character is lost for the campaign).</summary>
    public HashSet<byte> LostLeaderEntries { get; } = [];
    internal void LeaderEntryLost(byte participant) => LostLeaderEntries.Add(participant);
    /// <summary>ARMY__02.WRK 116E, the continuation of the leader's step after FS:E1: a dead leader (+19 ≤ 0) whose +17 bit 80h is clear asks FS:1AF = 8A54 (the ported F8A54: 12588 drops every item
    /// of the owner on his cell, [1CCB] of the owner gets FFh, 4473). The skirmish removes a dead unit when it dies (Kill, from every source of damage), so the continuation runs there, once, before the removal.</summary>
    private void LeaderContinuation(SkirmishActor actor)
    {
        if (ArmyFileName(actor.Record[0]) != "ARMY__02.DAT" || BinaryPrimitives.ReadUInt32LittleEndian(actor.Parameters.AsSpan(0x3b)) != 0x10f1) return;
        if (actor.Dying || (sbyte)actor.Record[0x19] > 0 || (BinaryPrimitives.ReadUInt16LittleEndian(actor.Record.AsSpan(0x17)) & 0x80) != 0) return;
        if (Rules.HeroReturns && actor.Team == 0) return;   // he comes back with his items, his entry in the campaign stays
        OriginalUnitActions.F8A54(new SkirmishActionWorld(this, actor, actor.Record), new ActionRegs { Esi = actor.Id }, actor.Record);
    }
    /// <summary>World inputs of D895 for one searching settlement: war mask and relations from the diplomacy state.</summary>
    internal IEnemySearchWorld SearchWorldForTest(byte owner) => new SearchWorld(this, owner);
    // G196: zero-allocation, O(1)-dedup equivalent of OriginalTargetRules.FindEnemy (exact byte-for-byte parity)
    [ImageSkip] private List<uint>? _fastSearchList;
    [ImageSkip] private uint[]? _fastSeenKey;
    [ImageSkip] private int[]? _fastSeenStamp;
    [ImageSkip] private int _fastSeenRun;

    internal EnemySearch FindEnemyFast(uint self, byte[] unit, byte[] template, bool moving, byte owner, SkirmishActor? seeker, out List<uint> collected, bool all = false, bool gate = false)
    {
        byte radius = template[0x72];
        if (!moving)
        {
            radius = template[0x47];
            if ((BinaryPrimitives.ReadUInt32LittleEndian(template.AsSpan(0x40)) & 8) == 0 && unit[0x16] >= 0x28) radius++;
        }
        int mapW = Map.Width, mapH = Map.Height;
        byte twice = unchecked((byte)(radius * 2));
        var (left, top, right, bottom) = OriginalTargetRules.Clip(
            (byte)(BinaryPrimitives.ReadUInt32LittleEndian(unit.AsSpan(4)) >> 5),
            (byte)(BinaryPrimitives.ReadUInt32LittleEndian(unit.AsSpan(8)) >> 5),
            unchecked((byte)(template[3] + twice)),
            unchecked((byte)(template[4] + twice)),
            (byte)mapW, (byte)mapH);

        int width = unchecked((byte)(right - left + 1));
        int height = unchecked((byte)(bottom - top + 1));
        if (width == 0) width = 256;
        if (height == 0) height = 256;

        var list = _fastSearchList ??= new List<uint>(64);
        list.Clear();
        var seenKey = _fastSeenKey ??= new uint[1024];
        var seenStamp = _fastSeenStamp ??= new int[1024];
        int run = ++_fastSeenRun;
        if (run == int.MaxValue - 1) { Array.Clear(seenStamp); run = _fastSeenRun = 1; }

        var occ = Occupancy.Cells;
        int plane1 = Occupancy.Width * Occupancy.Height;
        int plane2 = plane1 + plane1;
        int count = 0;

        for (int row = 0; row < height; row++)
        {
            int rowBase = (top + row) * mapW + left;
            for (int col = 0; col < width; col++)
            {
                int cell = rowBase + col;
                uint r0 = occ[cell];
                if (r0 != 0 && count < 504)
                {
                    int slot = (int)((r0 * 0x9E3779B1u) >> 22);
                    while (true)
                    {
                        if (seenStamp[slot] != run) { seenStamp[slot] = run; seenKey[slot] = r0; list.Add(r0); count++; break; }
                        if (seenKey[slot] == r0) break;
                        slot = (slot + 1) & 1023;
                    }
                }
                uint r1 = occ[plane1 + cell];
                if (r1 != 0 && count < 504)
                {
                    int slot = (int)((r1 * 0x9E3779B1u) >> 22);
                    while (true)
                    {
                        if (seenStamp[slot] != run) { seenStamp[slot] = run; seenKey[slot] = r1; list.Add(r1); count++; break; }
                        if (seenKey[slot] == r1) break;
                        slot = (slot + 1) & 1023;
                    }
                }
                uint r2 = occ[plane2 + cell];
                if (r2 != 0 && count < 504)
                {
                    int slot = (int)((r2 * 0x9E3779B1u) >> 22);
                    while (true)
                    {
                        if (seenStamp[slot] != run) { seenStamp[slot] = run; seenKey[slot] = r2; list.Add(r2); count++; break; }
                        if (seenKey[slot] == r2) break;
                        slot = (slot + 1) & 1023;
                    }
                }
            }
        }

        collected = list;
        if (count == 1) return new(0, 0, 0, false);

        for (; _actorsIndexed < Actors.Count; _actorsIndexed++) _actorIndex.TryAdd(Actors[_actorsIndexed].Id, Actors[_actorsIndexed]);
        var actorIndex = _actorIndex;
        bool hasBribes = _bribes != null;
        bool oldSiege = Rules.OldSiege;
        bool round = RoundShots && !gate;
        byte unitOwner = unit[3];
        byte visibility = unitOwner < 8 ? (byte)(1 << unitOwner) : (byte)0;
        uint hostile = owner < Diplomacy.Count ? Diplomacy.Hostile[owner] : 0;
        bool legends = LegendTracking; var legendSeeker = legends ? seeker ?? (_turn?.Record[3] == owner ? _turn : null) : null;   // C167 as SearchWorld
        if (legends) hostile = LegendTacticalMask(owner, legendSeeker, hostile);
        uint unitX = BinaryPrimitives.ReadUInt32LittleEndian(unit.AsSpan(4));
        uint unitY = BinaryPrimitives.ReadUInt32LittleEndian(unit.AsSpan(8));
        byte t74 = template[0x74];
        byte t71 = template[0x71];
        bool shootsRound = round && moving && RoundReach.Shoots(template);

        uint best = 0, bestDistance = uint.MaxValue, enemies = 0, others = 0;
        for (int i = 0; i < count; i++)
        {
            uint reference = list[i];
            if (reference == self) continue;
            byte[] record;
            byte[] targetTemplate;
            if (actorIndex.TryGetValue(reference, out var foundActor) && foundActor.Alive)
            {
                if ((!legends || !LegendSearchIgnores(legendSeeker, foundActor)) && (all || !hasBribes || !Overlooked(owner, seeker, foundActor)))   // C167 as SearchWorld.Resolve
                {
                    record = foundActor.Record;
                    targetTemplate = foundActor.Parameters;
                }
                else
                {
                    record = SearchWorld.EmptySearchRecord;
                    targetTemplate = SearchWorld.EmptySearchTemplate;
                }
            }
            else if (!oldSiege && reference >= OldRecordIds && _oldRecords.TryGetValue((int)(reference - OldRecordIds), out var leftRec))
            {
                record = leftRec.Record;
                targetTemplate = leftRec.Parameters;
            }
            else if (!oldSiege && foundActor != null)
            {
                record = foundActor.Record;
                targetTemplate = foundActor.Parameters;
            }
            else if (_sourceMovementObjects.TryGetValue(reference, out var srcObj))
            {
                record = srcObj.Record;
                targetTemplate = srcObj.Template;
            }
            else
            {
                record = SearchWorld.EmptySearchRecord;
                targetTemplate = SearchWorld.EmptySearchTemplate;
            }

            byte recOwner = record[3];
            if (recOwner == unitOwner) { others++; continue; }
            if ((record[0x20] & visibility) == 0) continue;
            if ((sbyte)record[0x19] <= (sbyte)targetTemplate[0x46]) continue;
            uint flags = BinaryPrimitives.ReadUInt32LittleEndian(targetTemplate.AsSpan(0x40));
            uint bit = 1u << (recOwner & 31);
            bool hasContact = legends && (owner == LegendOwner || recOwner == LegendOwner) || owner < Diplomacy.Count && recOwner < 16 && Diplomacy.Relations[owner, recOwner] != 0;   // C167
            if (!hasContact && (flags & 0x20) == 0)
            {
                byte cx = (byte)(BinaryPrimitives.ReadUInt32LittleEndian(record.AsSpan(4)) >> 5);
                byte cy = (byte)(BinaryPrimitives.ReadUInt32LittleEndian(record.AsSpan(8)) >> 5);
                if (owner < Diplomacy.Count && recOwner < Diplomacy.Count)
                {
                    Diplomacy.Time = WorldTime;
                    bool sent = _diplomacyRules.Send(Diplomacy, 3, owner, owner, recOwner, ((uint)recOwner << 16) | ((uint)cy << 8) | cx);
                    if (sent && (owner == Rules.PlayerSlot || recOwner == Rules.PlayerSlot)) Log("Обнаружен неизвестный народ!");
                }
                continue;
            }
            if ((flags & 0x400000) == 0 && (hostile & bit) == 0) { others++; continue; }
            if ((flags & 0x8020) != 0) continue;
            if (shootsRound && RoundReach.Cells(RoundReach.Gap(unit, record, template, targetTemplate)) > radius) continue;
            enemies++;
            if (((t74 >> (record[0x0d] & 3)) & 1) == 0) continue;
            if (t71 <= targetTemplate[0x44]) continue;
            uint rx = BinaryPrimitives.ReadUInt32LittleEndian(record.AsSpan(4));
            uint ry = BinaryPrimitives.ReadUInt32LittleEndian(record.AsSpan(8));
            uint dx = unitX - rx;
            uint dy = unitY - ry;
            if ((dx & 0x80000000) != 0) dx = unchecked(0u - dx);
            if ((dy & 0x80000000) != 0) dy = unchecked(0u - dy);
            uint distance = dx > dy ? dx : dy;
            if ((record[0x0d] & 2) == 0 && distance >= 0x30)
            {
                int idx = (int)(ry >> 5) * mapW + (int)(rx >> 5);
                byte kind = (byte)(_properties[(int)(Map.Cells[idx] & 0xffff) * 8] & 7);
                if (kind == 1 && !Scouted(new Vector2I(idx % mapW, idx / mapW), owner)) continue;
            }
            if (distance > bestDistance) continue;
            if (distance == bestDistance && BinaryPrimitives.ReadUInt32LittleEndian(record.AsSpan(0x1c)) != self) continue;
            best = reference; bestDistance = distance;
        }
        return new(best, enemies, others, true);
    }

    private sealed class SearchWorld(Skirmish battle, byte owner, SkirmishActor? seeker = null, bool all = false, bool gate = false) : IEnemySearchWorld
    {
        private SkirmishActor? Seeker => seeker ?? (battle._turn?.Record[3] == owner ? battle._turn : null); // C167
        public bool Round => battle.RoundShots && !gate;
        public byte MapWidth => (byte)battle.Map.Width;
        public byte MapHeight => (byte)battle.Map.Height;
        public uint Occupant(int plane, int cell) => battle.Occupancy.Cells[plane * battle.Occupancy.Width * battle.Occupancy.Height + cell];
        internal static readonly byte[] EmptySearchRecord = MakeEmptySearchRecord();   // G196
        internal static readonly byte[] EmptySearchTemplate = new byte[171];   // G196
        private static byte[] MakeEmptySearchRecord() { var r = new byte[54]; r[0x19] = 0x80; return r; }
        public (byte[] Record, byte[] Template) Resolve(uint reference)
        {
            // OBE[20] is the record's own visibility mask: creation (A855/8815) and every scenario object use FFh; hidden traps (DC91) differ.
            if (battle.Find(reference) is { } actor) { if (!battle.LegendSearchIgnores(Seeker, actor) && (all || !battle.Overlooked(owner, seeker, actor))) return (actor.Record, actor.Parameters); return (EmptySearchRecord, EmptySearchTemplate); }   // C167
            if (!battle.Rules.OldSiege)
            {
                // The reference is an address of the pool: a dead object reads there with the health it died with, and the old record of one that was handed over with 0 (ForgetInRequests), not as the scenario made it.
                if (reference >= OldRecordIds && battle._oldRecords.TryGetValue((int)(reference - OldRecordIds), out var left)) return (left.Record, left.Parameters);
                if (battle.ActorOf(reference) is { } dead) return (dead.Record, dead.Parameters);
            }
            if (battle._sourceMovementObjects.TryGetValue(reference, out var source)) return (source.Record, source.Template);
            return (EmptySearchRecord, EmptySearchTemplate);
        }
        public uint HostileMask => battle.LegendTacticalMask(owner, Seeker, owner < battle.Diplomacy.Count ? battle.Diplomacy.Hostile[owner] : 0); // C167
        public bool Contact(byte their) => battle.LegendTracking && (owner == LegendOwner || their == LegendOwner) || owner < battle.Diplomacy.Count && their < 16 && battle.Diplomacy.Relations[owner, their] != 0; // C167
        public byte TerrainClass(ReadOnlySpan<byte> record)
        {
            int index = (int)(BinaryPrimitives.ReadUInt32LittleEndian(record[8..]) >> 5) * battle.Map.Width + (int)(BinaryPrimitives.ReadUInt32LittleEndian(record[4..]) >> 5);
            byte kind = (byte)(battle._properties[(int)(battle.Map.Cells[index] & 0xffff) * 8] & 7);
            return kind == 1 && battle.Scouted(new Vector2I(index % battle.Map.Width, index / battle.Map.Width), owner) ? (byte)0 : kind;
        }
        public void Contacted(FirstContact contact)
        {
            if (battle.LegendTracking && (contact.Owner == LegendOwner || contact.TheirOwner == LegendOwner)) return; // C167: no fictitious encounter with Vladimir.
            if (contact.Owner >= battle.Diplomacy.Count || contact.TheirOwner >= battle.Diplomacy.Count) return;
            battle.Diplomacy.Time = battle.WorldTime;
            // D98F..D997: message 3 to the searcher's own queue; F250 marks contact both ways.
            bool sent = battle._diplomacyRules.Send(battle.Diplomacy, 3, contact.Owner, contact.Owner, contact.TheirOwner,
                ((uint)contact.TheirOwner << 16) | ((uint)contact.CellY << 8) | contact.CellX);
            if (!sent) return;   // the message about this people already waits in the queue
            if (contact.Owner == battle.Rules.PlayerSlot || contact.TheirOwner == battle.Rules.PlayerSlot) battle.Log("Обнаружен неизвестный народ!");
        }
    }
    private sealed class VitalsWorld(Skirmish battle) : IVitalsWorld
    {
        public SkirmishActor? Current;
        private int _plane => battle.Occupancy.Width * battle.Occupancy.Height;   // G196 (no field: the images before it have none)
        public void Sound(uint reference) { if (Current != null) battle.ObjectSound(Current, reference); }   // the wound sound DAT[A3]
        public uint Occupant(int plane, int cell) => battle.Occupancy.Cells[plane * _plane + cell];   // G196
    }
    public void Dispose() { _guidance.Dispose(); foreach (var g in _guidanceGrids.Values) g.Grid.Dispose(); }
}
