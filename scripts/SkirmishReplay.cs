using Godot;
namespace Northwind;

/// <summary>One event of the journal of a skirmish: the number of world updates run since the previous event (Op "Ticks", Ints[0]) or an order of the player (Move, Attack, Stop, GatherTimber, DeliverTimber, WorkMine, Visit,
/// the building orders, the queues of the producers, repair, demolition, gates, research, Pause; Ids the selected units, Ints the numbers of the order).</summary>
public sealed record ReplayEvent(string Op, uint[] Ids, int[] Ints);

/// <summary>The saves of the port by replay (docs/port-saves.md, variant 3): the world is deterministic (tests DeterminismChecks), so the journal of the orders of the player between whole
/// updates restores it exactly. Orders given during an update (the AI) are not recorded: replaying the updates repeats them.</summary>
public sealed partial class Skirmish
{
    /// <summary>The journal is written while this is set (before the first update).</summary>
    public bool Recording { get; set; }
    public List<ReplayEvent> Journal { get; } = [];
    private bool _replaying, _inTick;
    /// <summary>The world was read from the image of its save (<see cref="WorldImage"/>), not run again.</summary>
    public bool LoadedFromImage { get; set; }

    private void LogOrder(string op, IEnumerable<uint>? ids, params int[] ints)
    {
        if (!_inTick) { EndHold(op, ids, ints); EndErrands(op, ids, ints); EndMarch(op, ids); }
        if (!Recording || _replaying || _inTick) return;
        Journal.Add(new ReplayEvent(op, ids?.ToArray() ?? [], ints));
    }

    private void LogTicks(int count)
    {
        if (!Recording || _replaying || count == 0) return;
        if (Journal.Count > 0 && Journal[^1].Op == "Ticks") Journal[^1] = Journal[^1] with { Ints = [Journal[^1].Ints[0] + count] };
        else Journal.Add(new ReplayEvent("Ticks", [], [count]));
    }

    /// <summary>Runs the journal on a fresh skirmish of the same data: the same updates and the same orders in the same order.</summary>
    public void Replay(IEnumerable<ReplayEvent> journal, IReadOnlyList<long>? searchCuts = null, IReadOnlyList<long>? healKept = null)
    {
        _healReplay = healKept == null ? null : [.. healKept];
        _replaying = true; _searchReplay = [.. searchCuts ?? []];
        try
        {
            double step = 1.0 / Rules.TicksPerSecond;
            foreach (var e in journal)
            {
                // An order is written before it is looked at: the one to an object that is dead by then (the castle has fallen, the player still presses «Нанять») does nothing, and Find does not give the dead
                void For(Action<SkirmishActor> order) { if (Find(e.Ids[0]) is { } actor) order(actor); }
                switch (e.Op)
                {
                    case "Ticks": for (int n = e.Ints[0]; n > 0 && Outcome == ""; n--) { _inTick = true; try { Tick(step); UpdatesRun++; } finally { _inTick = false; } } break;
                    case "Move": Move(e.Ids, new Vector2I(e.Ints[0], e.Ints[1])); break;
                    case "Attack": Attack(e.Ids, (uint)e.Ints[0]); break;
                    case "Stop": Stop(e.Ids); break;
                    case "Box": SelectBox(new Vector2I(e.Ints[0], e.Ints[1]), new Vector2I(e.Ints[2], e.Ints[3])); break;
                    case "Squad": FormSquad(e.Ids); break;
                    case "SquadLeave": LeaveSquad(e.Ids); break;
                    case "SquadMove": SquadMove((byte)e.Ints[0], new Vector2I(e.Ints[1], e.Ints[2])); break;
                    case "SquadAttack": SquadAttack((byte)e.Ints[0], (uint)e.Ints[1]); break;
                    case "SquadTimber": SquadTimber((byte)e.Ints[0], new Vector2I(e.Ints[1], e.Ints[2])); break;
                    case "SquadMine": SquadMine((byte)e.Ints[0], (uint)e.Ints[1]); break;
                    case "SquadCapture": SquadCapture((byte)e.Ints[0], (uint)e.Ints[1]); break;
                    case "SquadIdle": SquadIdle((byte)e.Ints[0]); break;
                    case "GatherTimber": GatherTimber(e.Ids, new Vector2I(e.Ints[0], e.Ints[1])); break;
                    case "CarryLoad" or "DeliverTimber": CarryLoad(e.Ids); break;   // DeliverTimber: the click on a sawmill, an order of the port until 24.12
                    case "GrantPeople": GrantPeople((uint)e.Ints[0]); break;
                    case "Queue": For(b => QueueRecruit(b, (byte)e.Ints[0])); break;
                    case "Order": For(b => QueueRecruit(b, (byte)e.Ints[0], false)); break;
                    case "Produce": For(b => StartProduction(b)); break;
                    case "Halt": For(b => StopProduction(b)); break;
                    case "Cancel": For(b => CancelRecruitment(b)); break;
                    case "Hold": Hold(e.Ids); break;
                    case "CancelOne": For(b => CancelOrderAt(b, e.Ints[0])); break;
                    case "BuildMill": BuildMill(new Vector2I(e.Ints[0], e.Ints[1])); break;
                    case "BuildFarm": BuildFarm(new Vector2I(e.Ints[0], e.Ints[1])); break;
                    case "BuildBarracks": BuildBarracks(new Vector2I(e.Ints[0], e.Ints[1])); break;
                    case "BuildMine": BuildMine(new Vector2I(e.Ints[0], e.Ints[1])); break;
                    case "BuildIndex": BuildIndex(e.Ints[0], new Vector2I(e.Ints[1], e.Ints[2])); break;
                    case "OrderCapture": For(u => OrderCapture(u, (uint)e.Ints[0])); break;
                    case "OrderLeaderBuild": For(u => OrderLeaderBuild(u, new Vector2I(e.Ints[0], e.Ints[1]))); break;
                    case "OrderDig": For(u => OrderDig(u, new Vector2I(e.Ints[0], e.Ints[1]))); break;
                    case "BuildBridge": if (e.Ints.Length > 4) LineIndex = e.Ints[4]; BuildBridge(new Vector2I(e.Ints[0], e.Ints[1]), new Vector2I(e.Ints[2], e.Ints[3])); break;
                    case "Repair": For(b => StartRepair(b, e.Ints[0] != 0)); break;
                    case "Tribute": CollectTribute(); break;
                    case "Trade": OldTrade(e.Ints[0] != 0, e.Ints[1] != 0, e.Ints[2]); break;
                    case "Barter": Exchange(e.Ints[0], e.Ints[1], e.Ints[2], e.Ints[3]); break;
                    case "TributeWait": TakeTributeWait(e.Ints[0]); break;
                    case "Retreat": Withdraw(e.Ids!); break;
                    case "Together": WalkTogether(e.Ids!, e.Ints[0] != 0); break;
                    case "Absence": SetAbsence((AbsenceOrder)e.Ints[0]); break;
                    case "AutoRepair": For(b => SetAutoRepair(b, e.Ints[0] != 0)); break;
                    case "Cheats": SetCheats((SkirmishCheats)e.Ints[0]); break;
                    case "BuildTower": BuildTower((TowerKind)e.Ints[0], new Vector2I(e.Ints[1], e.Ints[2])); break;
                    case "BuildSmithy": BuildSmithy(new Vector2I(e.Ints[0], e.Ints[1])); break;
                    case "Forge": For(b => Forge(b, (UpgradeKind)e.Ints[0])); break;
                    case "CancelForge": For(b => CancelForge(b, e.Ints[0])); break;
                    case "Improve": For(b => Improve(b)); break;
                    case "CancelImprove": For(b => CancelImprove(b)); break;
                    case "AutoGrades": SetAutoGrades(e.Ints[0]); break;
                    case "LateRepair": SetLateRepair(e.Ints[0] != 0); break;
                    case "RoundShots": SetRoundShots(e.Ints[0] != 0); break;
                    case "CarefulAim": SetCarefulAim(e.Ints[0] != 0); break;
                    case "SlowMood": SetSlowMood(e.Ints[0] != 0); break;
                    case "LongPeace": SetLongPeace(e.Ints[0] != 0); break;
                    case "Hostile": TakeHostile(); break;
                    case "TopAi": TakeTopAi(); break;
                    case "WideSites": TakeWideSites(); break;
                    case "HordeIncome": TakeHordeIncome(); break;
                    case "HordeForge": TakeHordeForge(); break; // C166
                    case "Legends": TakeLegends(); break; // C167
                    case "HeroLegends": TakeHeroLegends(); break; // 31.12
                    case "LegendLife": TakeLegendLife(); break; // 01.01.2027
                    case "WildBeasts": TakeWildBeasts(); break;
                    case "EvenTax": TakeEvenTax(); break;
                    case "Crowds": TakeCrowds(); break;
                    case "MillDetours": TakeMillDetours(); break;
                    case "Feasts": TakeFeasts(); break;
                    case "Feast": Feast(); break;
                    case "Treaties": TakeTreaties(); break;
                    case "PayDemand": PayDemand(e.Ints[0]); break;
                    case "Present": Present(e.Ints[0], (uint)e.Ints[1]); break;
                    case "BuyPeace": BuyPeace(e.Ints[0]); break;
                    case "Ultimatum": Ultimatum(e.Ints[0], (uint)e.Ints[1]); break;
                    case "UnevenWaves": TakeUnevenWaves(); break;
                    case "NoPeeking": SetNoPeeking(e.Ints[0] != 0); break;
                    case "Packs": TakePacks(); break;
                    case "Survival": TakeSurvival(); break;
                    case "MarchAlerts": TakeMarchAlerts(); break;   // G190
                    case "WorkerPanel": TakeWorkerPanel(); break;   // G191
                    case "BigPools": TakeBigPools(); break;   // G193
                    case "LongRoutes": TakeLongRoutes(); break;   // G194
                    case "AutoGrade": For(b => SetAutoGrade(b, e.Ints[0] != 0)); break;
                    case "Smithy": TakeSmithyState(e.Ints.Select(v => (byte)v).ToArray()); break;
                    case "Outrun": DropOutrun(e.Ints.Select(v => (byte)v).ToArray()); break;
                    case "Learn": For(b => Learn(b, (SkillKind)e.Ints[0])); break;
                    case "LearnCancel": For(b => CancelLesson(b)); break;
                    case "LabLesson": For(b => StartLabLesson(b, (byte)e.Ints[0])); break;   // 31.12
                    case "LabLessonCancel": For(b => CancelLabLesson(b)); break;
                    case "Craft": For(b => StartCraft(b, (WorkerCraft)e.Ints[0])); break;   // 01.01.2027
                    case "CraftCancel": For(b => CancelCraft(b)); break;
                    case "Skill": UseSkill(e.Ids, (SkillKind)e.Ints[0], new Vector2I(e.Ints[1], e.Ints[2]), (uint)e.Ints[3]); break;
                    case "SkillAuto": SetSkillAuto(e.Ids, (SkillKind)e.Ints[0], e.Ints[1] != 0); break;
                    case "Skills": TakeSkillState(e.Ints.Select(v => (byte)v).ToArray()); break;
                    case "Gift": ChooseGift((SkillKind)e.Ints[0]); break;
                    case "GiftTaken": TakeGift((byte)e.Ints[0]); break;
                    case "RichMines": TakeRichMines(); break;
                    case "GiftsInOrder": TakeGiftsInOrder(); break;
                    case "WageMood": SetWageMood(e.Ints[0] != 0); break;
                    case "AlliesSpare": SetAlliesSpare(e.Ints[0] != 0); break;
                    case "Bribe": Bribe(e.Ints[0], e.Ints[1]); break;
                    case "HeroHome": PromiseHeroHome(); break;
                    case "MoveBuilding": For(b => MoveBuilding(b, new Vector2I(e.Ints[0], e.Ints[1]))); break;
                    case "Demolish": For(b => Demolish(b)); break;
                    case "GateMode": For(b => SetGateMode(b, e.Ints[0])); break;
                    case "Research": For(b => { if (ResearchRows().FirstOrDefault(r => r.Id == e.Ints[0]) is { } row) StartResearch(b, row); }); break;
                    case "QuickLab": TakeQuickLab(); break;
                    case "LabLessons": TakeLabLessons(); break;   // 31.12
                    case "WorkerCrafts": TakeWorkerCrafts(); break;   // 01.01.2027
                    case "CalmGrades": TakeCalmGrades(); break;   // 01.01.2027
                    case "SteadyMarch": TakeSteadyMarch(); break;   // 01.01.2027
                    case "SolidFences": TakeSolidFences(); break;   // 02.01.2027
                    case "TowerRings": TakeTowerRings(); break;   // 02.01.2027
                    case "TowerClusters": TakeTowerClusters(); break;   // 02.01.2027
                    case "OpenDoors": TakeOpenDoors(); break;
                    case "WarySites": TakeWarySites(); break;
                    case "LabScreen": For(b => TakeLabScreen(b, (byte)e.Ints[0], (byte)e.Ints[1])); break;
                    case "LabPace": For(b => SetLabPace(b, e.Ints[0] != 0)); break;
                    case "LabStaff": For(b => StaffLab(b, e.Ints[0])); break;
                    case "Visit": break;   // the order of the port until 24.12: the "Move" it gave stands after it in the journal
                    case "WorkMine": WorkMine(e.Ids, (uint)e.Ints[0]); break;
                    case "Answer": AnswerDialog(new DialogLine(e.Ints[0], (byte)e.Ints[1], "", [], 0), (byte)e.Ints[2]); break;
                    case "Message": SendMessage((byte)e.Ints[0], (byte)e.Ints[1], (byte)e.Ints[2]); break;
                    case "MessageClear": ClearMessage((byte)e.Ints[0], e.Ints[1], (byte)e.Ints[2]); break;
                    case "Depart": ReplayDepart(e); break;
                    case "Return": ReplayReturn(e); break;
                    case "UseItem": ApplyItem(new((byte)e.Ints[0], (byte)e.Ints[1], (byte)e.Ints[2], (byte)e.Ints[3], (byte)e.Ints[4], (uint)e.Ints[5])); break;
                    case "FreeRegions": SetFreeRegions(e.Ints.Select(v => (byte)v).ToArray()); break;
                    case "Items": TakeItemState(e.Ints.Select(v => (byte)v).ToArray()); break;
                    case "Pause": Paused = e.Ints[0] != 0; break;
                    default: throw new InvalidOperationException($"Unknown event of the journal: {e.Op}");
                }
            }
        }
        finally { Sounds.Clear(); _replaying = false; _searchReplay = null; _healReplay = null; if (searchCuts != null) _searchCuts.AddRange(searchCuts); }
    }
}

/// <summary>The DOS calls of the save container over a real file (the name DS:2B8 is replaced by the path of the save).</summary>
public sealed class FileSaveDos(string path) : ISaveDos
{
    private System.IO.FileStream? _file;
    public void Close() { _file?.Dispose(); _file = null; }
    public void Int21(DosRegs r, byte[] ds)
    {
        byte ah = (byte)(r.Eax >> 8), al = (byte)r.Eax;
        try
        {
            switch (ah)
            {
                case 0x3d:
                    if (!System.IO.File.Exists(path)) { r.Cf = true; r.Eax = 2; break; }
                    Close(); _file = new System.IO.FileStream(path, System.IO.FileMode.Open, System.IO.FileAccess.ReadWrite); r.Cf = false; r.Eax = 5; break;
                case 0x3c: Close(); System.IO.Directory.CreateDirectory(System.IO.Path.GetDirectoryName(System.IO.Path.GetFullPath(path))!); _file = new System.IO.FileStream(path, System.IO.FileMode.Create, System.IO.FileAccess.ReadWrite); r.Cf = false; r.Eax = 5; break;
                case 0x3e: Close(); r.Cf = false; break;
                case 0x3f: { int n = _file == null ? 0 : _file.Read(ds, (int)r.Edx, (int)r.Ecx); r.Cf = _file == null; r.Eax = _file == null ? 6u : (uint)n; break; }
                case 0x40: if (_file == null) { r.Cf = true; r.Eax = 6; break; } _file.Write(ds, (int)r.Edx, (int)r.Ecx); r.Cf = false; r.Eax = r.Ecx; break;
                case 0x42:
                {
                    if (_file == null) { r.Cf = true; r.Eax = 6; break; }
                    long offset = ((r.Ecx & 0xffff) << 16) | (r.Edx & 0xffff);
                    _file.Seek(offset, al == 0 ? System.IO.SeekOrigin.Begin : al == 1 ? System.IO.SeekOrigin.Current : System.IO.SeekOrigin.End);
                    uint pos = (uint)_file.Position; r.Cf = false; r.Eax = (r.Eax & ~0xffffu) | (pos & 0xffff); r.Edx = (r.Edx & ~0xffffu) | (pos >> 16);
                    break;
                }
                default: throw new InvalidOperationException($"DOS function {ah:X}");
            }
        }
        catch (System.IO.IOException) { r.Cf = true; r.Eax = 5; }
    }
}

/// <summary>The save file of the port: a container of the original (docs/save-format.md) with the record 0x99 (the header of the slot) and the record 0x7001 (the skirmish by replay: the rules, the
/// switches and the journal, docs/port-saves.md) with its version inside.</summary>
public static class SkirmishSave
{
    public const int Version = 38, TypeSkirmish = 0x7001, TypeSlot = 0x99;
    private const int Buffer = 0x4000, Chunk = 0x2000;
    private static readonly string[] Switches = ["ImprovedAi", "FlowAdapters", "AiEnabled", "OriginalBrain", "MageBrain", "FaunaBrain", "BirdBrain",
        "OriginalEngagement", "MotionAutomaton", "OriginalWalkEnd", "MotionSwing", "ProvisionalGuidance"];

    /// <summary>The save of the port. Version 4 adds <paramref name="Arrival"/> — the file of the campaign as the arrival on this map read it (the record (place, 0x22) of the leader who came from
    /// another map, <see cref="Skirmish.ReceiveFromMap"/>), with the place <paramref name="ArrivalX"/>/<paramref name="ArrivalY"/> — <paramref name="Campaign"/>, the file of the campaign at the save, and the leader's name and GAME.EPI record (<see cref="GameSession"/>).
    /// Version 9 adds <paramref name="Image"/> — the world itself (<see cref="WorldImage"/>, deflated): it is loaded at once when the same build of the game has written it, otherwise the journal runs again as before.
    /// Version 10: the map is loaded as the original does it (<see cref="SkirmishRules.OldLoad"/> is off) and the clock of an arrival holds the wind; the rules of an older save get OldLoad, so that its journal runs in the world it was made in.
    /// Version 11: an order to serve a foreign mine is obeyed (<see cref="SkirmishRules.OldOwners"/> is off); an older save keeps the old rule.
    /// Version 12: a new unit looks in the direction its maker gives it (<see cref="SkirmishRules.NorthRecruits"/> is off).
    /// Version 13: the answers of Магус and Кочет do all that the original does (<see cref="SkirmishRules.OldHermits"/> is off).
    /// Version 14: an object that changes hands leaves its old record in the chain (<see cref="SkirmishRules.OldHandOver"/> is off).
    /// Version 15: a unit killed before its first turn opens the fog around it (<see cref="SkirmishRules.OldDeathTurn"/> is off), and a hermit looks at the land of his participant, not at a circle (<see cref="SkirmishRules.OldHermitLand"/> is off).
    /// Version 16: a bird over a building or an exit is left alone by the help of the flow (<see cref="SkirmishRules.OldBirdFlow"/> is off), and a shot is made even when its target has died during the swing (<see cref="SkirmishRules.OldLostShot"/> is off), and the beasts at rest move their state on as the original does (<see cref="SkirmishRules.OldBeastState"/> is off), and a new unit loses the bit 80h of +14 before its vitals (<see cref="SkirmishRules.OldFirstTurn"/> is off), and the scripts of the effects read fs:[10], the flash of a mage in their pool (<see cref="SkirmishRules.OldEffectPass"/> is off), and an open pit trap holds its cells (<see cref="SkirmishRules.OldPits"/> is off).
    /// Version 17: a unit of the player whom the search of the original leads round and round is led to the goal (<see cref="SkirmishRules.OldCircles"/> is off).
    /// Version 18: a war on a hermit is his alone, and his chest asks for it (<see cref="SkirmishRules.OldWars"/> is off).
    /// Version 19: the voice of an object at rest comes in the updates of the original (<see cref="SkirmishRules.OldVoice"/> is off).
    /// Version 20: the settlement of the player is led by the AI while he is on other maps (<see cref="SkirmishRules.OldAbsence"/> is off).
    /// Version 21: the hermits, their phantoms and the beasts walk about as the turn of the AI of their participants tells them (<see cref="SkirmishRules.OldLesserTurns"/> is off).
    /// Version 22: the player collects the tax and pays the wages too (<see cref="SkirmishRules.OldTaxes"/> is off).
    /// Version 23: every participant has his whole turn in the order of the numbers (<see cref="SkirmishRules.OldTurnOrder"/> is off).
    /// Version 24: the discontented of a participant who does not pay his army go over to another one (<see cref="SkirmishRules.OldMutiny"/> is off).
    /// Version 25: one unit is sent to the very cell of the click (<see cref="SkirmishRules.OldMoveCell"/> is off).
    /// Version 26: a unit leaves a target that is beaten by the target's own DAT[46] (<see cref="SkirmishRules.OldBeaten"/> is off).
    /// Version 27: a building opens the next ones as soon as it is laid (<see cref="SkirmishRules.OldBuildEvents"/> is off).
    /// Version 28: the siege goes as in the original, docs/siege.md (<see cref="SkirmishRules.OldSiege"/> is off).
    /// Version 29: the hermits hold the items of the scenario and find their rockfall (<see cref="SkirmishRules.OldHermitThings"/> is off).
    /// Version 30: the enemy of the maps 2–9 goes as in the original, docs/ai-maps.md (<see cref="SkirmishRules.OldAiMaps"/> is off).
    /// Version 31: the troop of the player goes and fights as in the original, docs/player-maps.md (<see cref="SkirmishRules.OldPlayerMaps"/> is off).
    /// Version 32: the horde's workers carry ore, docs/player-maps.md (<see cref="SkirmishRules.OldHordeOre"/> is off).
    /// Version 33: the player's buildings are mended and pulled down by their scripts, docs/player-maps.md (<see cref="SkirmishRules.OldPanelOrders"/> is off).
    /// Version 34: a blow marks the fallen too, the fire does not follow a building to its new owner, docs/squad-orders.md (<see cref="SkirmishRules.OldFallenBlows"/> is off).
    /// Version 35: the leader leaves the map inside the update, docs/campaign-transition.md (<see cref="SkirmishRules.OldLeave"/> is off).
    /// Version 36: a drop of the dragon's fire ends on whom it strikes, docs/last-map.md (<see cref="SkirmishRules.OldDragonFire"/> is off).
    /// Version 37: a squad of the AI draws back for 33 rounds of [19E9], the sinews of a bear and the stones of the face go after the original, docs/world-sounds.md (<see cref="SkirmishRules.OldRetreat"/> is off).
    /// Version 38: the purse and the items of a capitulation are lost, docs/tribute-surrender.md (<see cref="SkirmishRules.OldSurrender"/> is off).</summary>
    public sealed record Data(string RulesJson, Dictionary<string, bool> Switches, int TreeKillPercent, List<ReplayEvent> Journal, string Title, List<long> SearchCuts, int MapNumber,
        byte[]? Arrival = null, int ArrivalX = 0, int ArrivalY = 0, byte[]? Campaign = null, string Hero = "", int HeroRecord = 0, List<LeftMap>? Left = null, bool OldArrival = false, WorldClock? Clock = null, bool LateFootprints = false, List<long>? HealKept = null, bool PocketArrivals = false, byte[]? Image = null, string? Extra = null);
    /// <summary>A map the leader has left (version 5): its place, the counter of the campaign at the leaving and its own save (<see cref="Encode"/>), deflated.</summary>
    public sealed record LeftMap(int X, int Y, uint Counter, byte[] Saved);

    /// <summary>The save of the battle as it stands; <paramref name="image"/>: with the image of the world.</summary>
    public static Data Capture(Skirmish battle, string title, int map = 0, bool image = false)
    {
        byte[]? world = null;
        if (image) try { world = Deflate(WorldImage.Write(battle)); } catch (Exception e) when (e is not OutOfMemoryException) { battle.Log($"Сохранение без образа мира (загрузка повторит журнал): {e.Message}"); }   // whatever fails in the image, the save and the way to another map go on without it
        var flags = new Dictionary<string, bool>();
        foreach (var name in Switches) flags[name] = (bool)typeof(Skirmish).GetProperty(name)!.GetValue(battle)!;
        return new Data(System.Text.Json.JsonSerializer.Serialize(battle.Rules), flags, battle.TreeKillPercent, [.. battle.Journal], title, [.. battle.SearchCuts], map > 0 ? map : MapAssets.Current,
            battle.ArrivalFile, battle.ArrivalPlace.X, battle.ArrivalPlace.Y, OldArrival: battle.OldArrival, Clock: battle.ArrivalClock, LateFootprints: battle.LateFootprints, HealKept: [.. battle.HealKept], PocketArrivals: battle.PocketArrivals, Image: world);
    }

    /// <summary>Builds the skirmish of the save: the same rules and switches, <paramref name="setup"/> (what the game does to a new skirmish before the first update) and the journal; the journal goes on being written.</summary>
    public static Skirmish Restore(Data data, MapData map, ScenarioData scenario, TemplatesData templates, Action<Skirmish>? setup = null)
    {
        if (FromImage(data, templates) is { } ready) return ready;
        var rules = System.Text.Json.JsonSerializer.Deserialize<SkirmishRules>(data.RulesJson)!;
        var battle = new Skirmish(map, scenario, templates, rules) { TreeKillPercent = data.TreeKillPercent };
        foreach (var (name, value) in data.Switches) typeof(Skirmish).GetProperty(name)?.SetValue(battle, value);   // a switch of an older save may be gone
        setup?.Invoke(battle);
        battle.OldArrival = data.OldArrival; battle.LateFootprints = data.LateFootprints; battle.PocketArrivals = data.PocketArrivals;
        battle.CampaignPlace = data.Arrival is { Length: > 0 } ? ((byte)data.ArrivalX, (byte)data.ArrivalY) : CampaignEpisode.Load().PlaceOf(data.MapNumber) is { } place ? ((byte)place.X, (byte)place.Y) : null;
        if (data.Arrival is { Length: > 0 } arrival)
        {   // the leader came from another map: the arrival reads the same file of the campaign before the first update, as in SkirmishMain.CheckBorderCrossing
            string path = Skirmish.TempFile(); battle.CampaignFile = path;
            System.IO.File.WriteAllBytes(path, arrival);
            if (data.Journal.TakeWhile(e => e.Op != "Ticks").FirstOrDefault(e => e.Op == "FreeRegions") is { } regions) battle.SetFreeRegions([.. regions.Ints.Select(v => (byte)v)]);   // the game counts them before the steps of the arrival
            var dos = new FileSaveDos(path); battle.FirstArrival((byte)data.ArrivalX, (byte)data.ArrivalY, dos, data.Clock); dos.Close();
            battle.ArrivalFile = arrival; battle.ArrivalPlace = ((byte)data.ArrivalX, (byte)data.ArrivalY);
        }
        // the scripts of the world send objects into the file of the campaign (FS:18F): the replay gives them a file of its own, the real one is put back by the game
        string scratch = battle.CampaignFile ??= Skirmish.TempFile();   // after an arrival: the file it has read, as in the game
        try { battle.Replay(data.Journal, data.SearchCuts, data.HealKept); }
        finally { battle.CampaignFile = null; System.IO.File.Delete(scratch); }
        battle.TakeLeaderExit(); battle.TakeLeaderSent();   // an exit the game did not take (or has taken: the order Depart) is not repeated after the load
        battle.ViewRequest = null;   // nor is a jump of the view
        battle.Journal.AddRange(data.Journal); battle.Recording = true;
        return battle;
    }

    /// <summary>The world of the image of the save (it needs no setup: that is in it), or null: the save has none, a build with other fields or tables has written it or it cannot be read.</summary>
    private static Skirmish? FromImage(Data data, TemplatesData templates)
    {
        if (data.Image == null) return null;
        Skirmish? battle;
        try { battle = WorldImage.Read(Inflate(data.Image), templates, System.Text.Json.JsonSerializer.Deserialize<SkirmishRules>(data.RulesJson)); }
        catch (Exception e) when (e is not OutOfMemoryException) { GD.Print($"The image of the world in the save cannot be read, the journal runs again: {e.GetType().Name} {e.Message}"); return null; }
        if (battle == null) { GD.Print($"The image of the world is of another build of the game, the journal runs again: {WorldImage.Refused}"); return null; }
        battle.TakeSkippedDefaults(); battle.CampaignFile = null; battle.TakeLeaderExit(); battle.TakeLeaderSent(); battle.Journal.AddRange(data.Journal); battle.Recording = true; battle.LoadedFromImage = true;
        return battle;
    }

    /// <summary>The save of a left map inside the save of the game.</summary>
    public static byte[] Pack(Data data) => Deflate(Encode(data));
    public static Data Unpack(byte[] bytes) => Decode(Inflate(bytes));
    internal static byte[] Deflate(byte[] bytes)
    {
        using var stream = new System.IO.MemoryStream(); using (var z = new System.IO.Compression.DeflateStream(stream, System.IO.Compression.CompressionLevel.Optimal, true)) z.Write(bytes);
        return stream.ToArray();
    }
    internal static byte[] Inflate(byte[] bytes)
    {
        using var stream = new System.IO.MemoryStream(); using (var z = new System.IO.Compression.DeflateStream(new System.IO.MemoryStream(bytes), System.IO.Compression.CompressionMode.Decompress)) z.CopyTo(stream);
        return stream.ToArray();
    }
    private static byte[] Encode(Data data)
    {
        using var stream = new System.IO.MemoryStream(); using var w = new System.IO.BinaryWriter(stream, System.Text.Encoding.UTF8);
        w.Write(Version); w.Write(data.RulesJson); w.Write(data.TreeKillPercent); w.Write(data.Title); w.Write(data.Switches.Count);
        foreach (var (name, value) in data.Switches) { w.Write(name); w.Write(value); }
        w.Write(data.Journal.Count);
        foreach (var e in data.Journal) { w.Write(e.Op); w.Write(e.Ids.Length); foreach (var id in e.Ids) w.Write(id); w.Write(e.Ints.Length); foreach (var v in e.Ints) w.Write(v); }
        w.Write(data.SearchCuts.Count); foreach (var cut in data.SearchCuts) w.Write(cut);
        w.Write(data.MapNumber);
        WriteBytes(w, data.Arrival); w.Write(data.ArrivalX); w.Write(data.ArrivalY); WriteBytes(w, data.Campaign); w.Write(data.Hero); w.Write(data.HeroRecord);
        w.Write(data.OldArrival); w.Write(data.Left?.Count ?? 0); foreach (var left in data.Left ?? []) { w.Write(left.X); w.Write(left.Y); w.Write(left.Counter); WriteBytes(w, left.Saved); }
        w.Write(data.Clock != null); if (data.Clock is { } clock) { w.Write(clock.Time); w.Write(clock.Wind); w.Write(clock.Running); w.Write(clock.Objects); w.Write(clock.WindX); w.Write(clock.WindY); w.Write(clock.WindTo); }   // version 6; the wind: 10
        w.Write(data.LateFootprints); w.Write(data.HealKept?.Count ?? -1); foreach (var kept in data.HealKept ?? []) w.Write(kept);   // version 7
        w.Write(data.PocketArrivals);   // version 8
        WriteBytes(w, data.Image);   // version 9
        if (data.Extra != null) w.Write(data.Extra);   // the very last: what another game on these rules keeps beside the world (SkirmishMain.KeepExtra); the port writes none and does not read it
        return stream.ToArray();
    }
    private static void WriteBytes(System.IO.BinaryWriter w, byte[]? bytes) { w.Write(bytes?.Length ?? -1); if (bytes != null) w.Write(bytes); }
    private static byte[]? ReadBytes(System.IO.BinaryReader r) { int n = r.ReadInt32(); return n < 0 ? null : r.ReadBytes(n);
    }

    private static string WithOldRules(string json, int version) { var rules = System.Text.Json.JsonSerializer.Deserialize<SkirmishRules>(json)!; rules.OldLoad |= version < 10; rules.OldOwners |= version < 11; rules.NorthRecruits |= version < 12; rules.OldHermits |= version < 13; rules.OldHandOver |= version < 14; rules.OldDeathTurn |= version < 15; rules.OldHermitLand |= version < 15; rules.OldBirdFlow |= version < 16; rules.OldLostShot |= version < 16; rules.OldBeastState |= version < 16; rules.OldFirstTurn |= version < 16; rules.OldEffectPass |= version < 16; rules.OldPits |= version < 16; rules.OldCircles |= version < 17; rules.OldWars |= version < 18; rules.OldVoice |= version < 19; rules.OldAbsence |= version < 20; rules.OldLesserTurns |= version < 21; rules.OldTaxes |= version < 22; rules.OldTurnOrder |= version < 23; rules.OldMutiny |= version < 24; rules.OldMoveCell |= version < 25; rules.OldBeaten |= version < 26; rules.OldBuildEvents |= version < 27; rules.OldSiege |= version < 28; rules.OldHermitThings |= version < 29; rules.OldAiMaps |= version < 30; rules.OldPlayerMaps |= version < 31; rules.OldHordeOre |= version < 32; rules.OldPanelOrders |= version < 33; rules.OldFallenBlows |= version < 34; rules.OldLeave |= version < 35; rules.OldDragonFire |= version < 36; rules.OldRetreat |= version < 37; rules.OldSurrender |= version < 38; return System.Text.Json.JsonSerializer.Serialize(rules); }
    private static Data Decode(byte[] bytes)
    {
        using var stream = new System.IO.MemoryStream(bytes); using var r = new System.IO.BinaryReader(stream, System.Text.Encoding.UTF8);
        int version = r.ReadInt32();
        if (version is not (>= 3 and <= Version)) throw new System.IO.InvalidDataException($"The version {version} of the save is not supported");
        string rules = r.ReadString(); if (version < Version) rules = WithOldRules(rules, version); int kill = r.ReadInt32(); string title = r.ReadString(); var flags = new Dictionary<string, bool>();
        for (int n = r.ReadInt32(); n > 0; n--) flags[r.ReadString()] = r.ReadBoolean();
        var journal = new List<ReplayEvent>();
        for (int n = r.ReadInt32(); n > 0; n--)
        {
            string op = r.ReadString(); var ids = new uint[r.ReadInt32()]; for (int i = 0; i < ids.Length; i++) ids[i] = r.ReadUInt32();
            var ints = new int[r.ReadInt32()]; for (int i = 0; i < ints.Length; i++) ints[i] = r.ReadInt32();
            journal.Add(new ReplayEvent(op, ids, ints));
        }
        var cuts = new List<long>(); for (int n = r.ReadInt32(); n > 0; n--) cuts.Add(r.ReadInt64());
        int map = r.ReadInt32();
        if (version == 3) return new Data(rules, flags, kill, journal, title, cuts, map, LateFootprints: true, PocketArrivals: true);
        var arrivalFile = ReadBytes(r); int ax = r.ReadInt32(), ay = r.ReadInt32();
        var campaign = ReadBytes(r);
        string hero = r.ReadString(); int heroRecord = r.ReadInt32(); var left = new List<LeftMap>();
        bool old = version < 5 || r.ReadBoolean();
        if (version >= 5) for (int n = r.ReadInt32(); n > 0; n--) left.Add(new LeftMap(r.ReadInt32(), r.ReadInt32(), r.ReadUInt32(), ReadBytes(r)!));
        WorldClock? clock = version >= 6 && r.ReadBoolean() ? new WorldClock(r.ReadUInt32(), r.ReadByte(), r.ReadByte(), r.ReadByte(), version >= 10 ? r.ReadInt32() : 0, version >= 10 ? r.ReadInt32() : 0, version >= 10 ? r.ReadByte() : (byte)0) : null;
        bool late = version < 7 || r.ReadBoolean(); List<long>? healKept = null;
        if (version >= 7 && r.ReadInt32() is var count and >= 0) { healKept = []; for (; count > 0; count--) healKept.Add(r.ReadInt64()); }
        bool pockets = version < 8 || r.ReadBoolean(); var image = version >= 9 ? ReadBytes(r) : null;
        return new Data(rules, flags, kill, journal, title, cuts, map, arrivalFile, ax, ay, campaign, hero, heroRecord, left, old, clock, late, healKept, pockets, image, stream.Position < stream.Length ? r.ReadString() : null);
    }

    /// <summary>Writes the file: the header of the slot (record 0x99: 19h bytes, 200h of text, no trees) and the record of the skirmish.</summary>
    public static void Write(string path, Data data, Skirmish? battle = null, (uint X, uint Y) view = default, (byte X, byte Y) place = default)
    {
        if (System.IO.File.Exists(path)) System.IO.File.Delete(path);
        var dos = new FileSaveDos(path); var ds = new byte[0x7000]; var box = new OriginalSaveContainer(ds, dos);
        var slot = new byte[0x219]; System.Text.Encoding.RegisterProvider(System.Text.CodePagesEncodingProvider.Instance);
        System.Text.Encoding.GetEncoding(866).GetBytes(data.Title.Length > 0x1f0 ? data.Title[..0x1f0] : data.Title).CopyTo(slot, 0x19);   // the text of the slot as the original (DOS code page 866)
        WriteRecord(box, ds, TypeSlot, slot); WriteRecord(box, ds, TypeSkirmish, Encode(data));
        if (battle != null) WriteState(dos, battle, view, place);
        dos.Close();
    }

    private sealed class NoStateWorld : IStateWorld, IStateReadWorld { public void Snapshot(SlotRegs r) { } public void Message(SlotRegs r) { } public bool LoadMap(SlotRegs r) => false; }
    /// <summary>F9: reads the state record 0x11 of the file with the ported reader (FC63) into the image of the loaded world and compares the regions: the names of the regions that differ (the replay must give back the saved world byte for byte),
    /// null when the file has no record 0x11 (a save of an older version) or the sizes do not agree.</summary>
    public static string[]? VerifyState(string path, Skirmish battle, (byte X, byte Y) place = default)
    {
        var expected = new OriginalSkirmishImage(battle, place.X, place.Y, 0); var saved = new OriginalSkirmishImage(battle, place.X, place.Y, 0);
        foreach (var r in Regions(saved)) Array.Clear(saved.Ds, (int)r.At, r.Size);
        var dos = new FileSaveDos(path); var reader = new OriginalStateReader(saved.Ds, dos, new NoStateWorld()); reader.Read(); dos.Close();
        if (reader.Cf) return null;
        return [.. Regions(expected).Where(r => !expected.Ds.AsSpan((int)r.At, r.Size).SequenceEqual(saved.Ds.AsSpan((int)r.At, r.Size))).Select(r => r.Name).Distinct()];
    }
    private static (string Name, uint At, int Size)[] Regions(OriginalSkirmishImage i) =>
    new (string Name, uint At, int Size)[] {("fog", i.Fog, i.Width * i.Width), ("cells", i.Cells, 4 * i.Width * i.Width), ("planes", i.Planes, 12 * i.Width * i.Width), ("pool", i.Pool, OriginalSkirmishImage.Segments * 0x10000),
     ("routes", i.Routes, OriginalSkirmishImage.Segments * 0x2000), ("ai", i.Parts, OriginalSkirmishImage.Participants * 0x1a35)}
    .Concat(Enumerable.Range(0, 16).Select(n => (Name: "participants", At: (uint)(0x97a + 0xf5 * n + 9), Size: 0xec))).ToArray();   // FC63 restores 0ECh bytes of each 0F5h record (the first 9 bytes are not part of the record)
    private sealed class NoSnapshot : IStateWorld { public void Snapshot(SlotRegs r) { } }
    /// <summary>The state record 0x11 of the original (FAB4: the pool of the objects, the planes of occupancy, the fog and the header) after the records of the port; the reader of the port skips it (it finds the record 0x7001).
    /// The key is built from the place of the map in the campaign (DS:1CC7/1CC8; (0,0) for a plain skirmish); the zero regions of the image are listed in docs/continuation.md.</summary>
    public static void WriteState(FileSaveDos dos, Skirmish battle, (uint X, uint Y) view = default, (byte X, byte Y) place = default)
    {
        var image = new OriginalSkirmishImage(battle, place.X, place.Y, 0, view);
        new OriginalStateWriter(image.Ds, dos, new NoSnapshot()).Write();
    }

    private static void WriteRecord(OriginalSaveContainer box, byte[] ds, uint key, byte[] body)
    {
        box.Create(key);
        for (int at = 0; at < body.Length; at += Chunk)
        {
            int n = Math.Min(Chunk, body.Length - at); Array.Copy(body, at, ds, Buffer, n); box.Write((uint)n, Buffer);
        }
        box.Finish();
    }

    public static Data Read(string path)
    {
        var dos = new FileSaveDos(path); var ds = new byte[0x7000]; var box = new OriginalSaveContainer(ds, dos);
        box.Find(TypeSkirmish);
        if (box.Cf) { dos.Close(); throw new System.IO.InvalidDataException("No skirmish record in the save"); }
        uint size = BitConverter.ToUInt32(ds, OriginalSaveContainer.Size); var body = new byte[size];
        for (uint at = 0; at < size; at += Chunk)
        {
            uint n = Math.Min(Chunk, size - at); box.Read(n, Buffer); Array.Copy(ds, Buffer, body, at, n);
        }
        box.Finish(); dos.Close();
        return Decode(body);
    }
}
