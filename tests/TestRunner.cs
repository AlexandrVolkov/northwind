using Godot;
using Northwind;

public partial class TestRunner : Node
{
    private int _checks;
    private void Check(bool condition, string message)
    {
        _checks++;
        if (!condition)
        {
            // CHECK_CONTINUE=1 lists every failing check instead of stopping at the first (the survey of what a switch of the engine changes)
            if (System.Environment.GetEnvironmentVariable("CHECK_CONTINUE") == "1") { _failed++; GD.PrintErr("CHECK FAILED: " + message); return; }
            throw new InvalidOperationException(message);
        }
    }
    private int _failed;
    public override async void _Ready()
    {
        try
        {
            GD.Print($"Runtime: {System.Runtime.InteropServices.RuntimeInformation.FrameworkDescription}");
            string mode = OS.GetCmdlineUserArgs().FirstOrDefault() ?? "simulation";
            switch (mode)
            {
                case "footprint-scene": await FootprintSceneChecks(); break;
                case "campaign-soak": CampaignSoakChecks(); break;
                case "campaign-random": CampaignRandomChecks(); break;
                case "remake-peace-world": RemakePeaceWorldChecks(); break;
                case "remake-hostile-world": RemakeHostileWorldChecks(); break;
                case "remake-random": CampaignRandomChecks(true); break;
                case "remake-dead-forge-report": RemakeDeadForgeReport(); break;
                case "remake-refunds": RemakeRefundChecks(); break;
                case "campaign-hour": CampaignHourChecks(); break;
                case "player-research": PlayerResearchChecks(); break;
                case "remake-opponents": RemakeOpponentChecks(); break;
                case "teymur-roles": TeymurRoleChecks(); WalkContactChecks(); break;
                case "forest-sight": ForestSightChecks(); ForestTalkerChecks(); await ForestSightScene(); break;
                case "map5-slots": Map5SlotChecks(); await Map5SceneChecks(); break;
                case "fade-scene": await FadeSceneChecks(); break;
                case "scene": AtlasChecks(); await SceneChecks(); await SaveLoadSceneChecks(); await Map2SceneChecks(); await LeaderBuildSceneChecks(); await WorkerPitSceneChecks(); await CaptureSceneChecks(); await FootprintSceneChecks(); await BorderCrossingSceneChecks(); await TestModeSceneChecks(); await FadeSceneChecks(); break;
                case "hud": await HudChecks(); break;
                case "pause": await PauseChecks(); break;
                case "build-events": await BuildEventsChecks(); break;
                case "siege": SiegeStormChecks(); break;
                case "ai-maps": AiMapsChecks(); break;
                case "player-maps": PlayerMapsChecks(); break;
                case "transfer-replay": TransferReplayChecks(); break;
                case "hermit-things": HermitThingsChecks(); break;
                case "remake": await RemakeChecks(); break;
                case "remake-rules": await RemakeRuleChecks(); break;
                case "remake-comforts": await RemakeComfortChecks(); break;
                case "remake-look": await RemakeLook(); break;
                case "remake-towers": await RemakeTowerChecks(); break;
                case "remake-smithy": await RemakeSmithyChecks(); break;
                case "remake-grades": await RemakeGradeChecks(); break;
                case "remake-skills": await RemakeSkillsChecks(); break;
                case "remake-bribe": await RemakeBribeChecks(); break;
                case "remake-balance": RemakeBalance(); break;
                case "remake-campaign": await RemakeCampaignChecks(); break;
                case "remake-ai": RemakeAiChecks(); break;
                case "remake-peace": RemakePeaceChecks(); break;
                case "remake-wilds": RemakeWildsChecks(); break;
                case "remake-nine": RemakeNineChecks(); break;
                case "remake-survival": RemakeSurvivalChecks(); break;
                case "remake-aitables": RemakeAiTablesChecks(); break;   // G197
                case "remake-engine": RemakeEngineChecks(); break;
                case "remake-march": await RemakeMarchWarnChecks(); break;   // G190
                case "remake-workers": await RemakeWorkersChecks(); break;   // G191
                case "remake-pools": RemakePoolsChecks(); break;   // G193
                case "remake-routes": RemakeRoutesChecks(); break;   // G194
                case "remake-frame": await RemakeFrameChecks(); break;   // G195
                case "remake-tick": RemakeTickChecks(); break;   // G196
                case "remake-horde": await RemakeHordeChecks(); break; // C166
                case "remake-legend-sites": RemakeLegendSiteChecks(); break; // C167: preparatory admission checks.
                case "remake-legend-health": RemakeLegendHealthChecks(); break; // C167
                case "remake-legend-spawn": RemakeLegendSpawnChecks(); break; // C167
                case "remake-legend-hits": RemakeLegendHitChecks(); break; // C167
                case "remake-legend-territory": RemakeLegendTerritoryChecks(); break; // C167
                case "remake-legend-return": RemakeLegendReturnChecks(); break; // C167
                case "remake-legend-building": RemakeLegendBuildingChecks(); break; // C167
                case "remake-legend-ui": await RemakeLegendUiChecks(); break; // C167
                case "remake-legend-travel": await RemakeLegendTravelChecks(); break; // C167
                case "remake-select-frame": await RemakeSelectFrameChecks(); break; // 31.12
                case "remake-lab-lessons": RemakeLabLessonChecks(); break; // 31.12
                case "remake-legend-look": await RemakeLegendLookChecks(); break; // 31.12
                case "remake-best": RemakeBestChecks(); break; // 31.12
                case "remake-legend-hero": RemakeLegendHeroChecks(); break; // 31.12
                case "remake-legend-life": RemakeLegendLifeChecks(); break; // 01.01.2027
                case "remake-crafts": RemakeCraftChecks(); break; // 01.01.2027
                case "remake-calm": RemakeCalmChecks(); break; // 01.01.2027
                case "remake-steady-march": RemakeSteadyMarchChecks(); break; // 01.01.2027
                case "remake-legend-auto": await RemakeLegendAutoChecks(); break; // C167
                case "remake-legend-engine-compat": RemakeLegendEngineCompatChecks(); break; // C167
                case "remake-legends": await RemakeLegendsChecks(); break; // C167
                case "remake-statistics": RemakeStatisticsChecks(); break;
                case "remake-cheats": await RemakeCheatChecks(); break;
                case "shots": await Shots(); break;
                case "horde-shot": await HordeShot(); break;
                case "tent-fall": await TentFall(); break;
                case "bridge-shot": await BridgeShot(); break;
                case "castle-shot": await CastleShot(); break;
                case "tower-shot": await TowerShot(); break;
                case "flag-shot": await FlagShot(); break;
                case "fence-shot": await FenceShot(); break;
                case "list-shot": await ListShot(); break;
                case "rock-shot": await RockShot(); break;
                case "story-shot": await StoryShot(); break;
                case "scenery-shot": await SceneryShot(); break;
                case "bird-shot": await BirdShot(); break;
                case "research-chain": ResearchChainChecks(); break;
                case "lab-shot": await LabShot(); break;
                case "group-shot": await GroupShot(); break;
                case "inventory-shot": await InventoryShot(); break;
                case "manuscript-scene": await ManuscriptSceneChecks(); break;
                case "dialog-shot": await DialogShot(); break;
                case "mage-shot": await MageShot(); break;
                case "collapse-shot": await CollapseShot(); break;
                case "effects-shot": await EffectsShot(); break;
                case "draw-perf": await DrawPerf(); break;
                case "display": await DisplayChecks(); break;
                case "menus": await MenuChecks(); break;
                case "build-menu": OriginalBuildPanelChecks(); await BuildMenuChecks(); break;
                case "cursor": await CursorChecks(); break;
                case "status-bars": await StatusBarChecks(); break;
                case "sound": await SoundChecks(); break;
                case "interface-sounds": await InterfaceSoundChecks(); break;
                case "video": await VideoChecks(); break;
                case "help": await HelpChecks(); break;
                case "original-texts": OriginalTextsChecks(); break;
                case "building-effect-services": BuildingEffectServiceChecks(); BuildingFlagChecks(); break;
                case "campaign-time": CampaignTimeChecks(); ClockStepChecks(); break;
                case "worker-squad-world": WorkerSquadWorldChecks(); break;
                case "worker-squad-world-scene": WorkerSquadWorldSceneChecks(); break;
                case "player-away-ai": PlayerAwayAiChecks(); break;
                case "absent-player": AbsentPlayerChecks(); break;
                case "player-away-ai-scene": await PlayerAwayAiSceneChecks(); break;
                case "start-phantom": StartPhantomChecks(); break;
                case "start-phantom-scene": await StartPhantomSceneChecks(); break;
                case "voice-phase-scene": await VoicePhaseSceneChecks(); break;
                case "campaign-time-scene": await CampaignTimeSceneChecks(); break;
                case "arrival-world": ArrivalWorldChecks(); break;
                case "container-world": ContainerWorldChecks(); break;
                case "template-pointer": TemplatePointerChecks(); break;
                case "campaign-map-ui": await CampaignMapUiChecks(); break;
                case "campaign-map-scene": await CampaignMapSceneChecks(); break;
                case "fog-scene": await FogSceneChecks(); break;
                case "campaign-map-input": CampaignMapInputChecks(); break;
                case "campaign-start": CampaignStartChecks(); break;
                case "campaign-start-scene": await CampaignStartSceneChecks(); break;
                case "campaign-revisit-scene": await CampaignRevisitSceneChecks(); break;
                case "campaign-return": await CampaignReturnChecks(); break;
                case "campaign-revisit": CampaignRevisitChecks(); break;
                case "campaign-endings": CampaignEndingChecks(); break;
                case "map-event-oracle": MapEventOracleChecks(); break;
                case "campaign-settlements": CampaignSettlementsChecks(); break;
                case "story-objects": StoryObjectChecks(); break;
                case "story-items": await StoryItemChecks(); break;
                case "story-items-shot": await StoryItemShot(); break;
                case "campaign-walk": await CampaignWalkChecks(); break;
                case "hermit-passages": HermitPassageChecks(); break;
                case "handover-pass": HandOverPassChecks(); break;
                case "first-turn": FirstTurnChecks(); break;
                case "hermit-land": HermitLandChecks(); break;
                case "flow-birds": FlowBirdChecks(); break;
                case "battle-turn": BattleTurnChecks(); break;
                case "hermit-offers": await HermitOfferChecks(); break;
                case "quest-chests": await QuestChestChecks(); break;
                case "hermit-war": HermitWarChecks(); break;
                case "world-image": WorldImageChecks(); break;
                case "campaign-tour": await CampaignTourChecks(); break;
                case "campaign-finish": await CampaignFinishChecks(); break;
                case "route-circles": RouteCircleChecks(); break;
                case "hermit-turn": HermitTurnChecks(); break;
                case "tax": TaxChecks(); break;
                case "turn-order": TurnOrderChecks(); break;
                case "mutiny": MutinyChecks(); break;
                case "checkpoints": await CheckpointChecks(); break;
                case "campaign-army": await CampaignArmyChecks(); break;
                case "contact-queue": ContactQueueChecks(); break;
                case "player-group-oracle": PlayerGroupOracleChecks(); break;
                case "horde-ore-depletion": HordeOreDepletionChecks(); break;
                case "wrk-dispatch-tails": WrkDispatchTailChecks(); break;
                case "wrk-tail-calls": WrkTailCallChecks(); break;
                case "horde-ore-cycle": HordeOreCycleChecks(); WrkTailCallChecks(); break;
                case "phantom-appearance": PhantomAppearanceChecks(); break;
                case "capture-cursor": CaptureCursorChecks(); break;
                case "step-footprint": StepFootprintChecks(); break;
                case "new-unit-facing": NewUnitFacingChecks(); break;
                case "player-clicks": await PlayerClickChecks(); break;
                case "building-capture": CaptureChecks(); SquadTargetChecks(); PhantomPlaceChecks(); HandOverStepChecks(); StepKeptChecks(); break;
                case "order-capture": OrderCaptureChecks(); CaptureCursorChecks(); break;
                case "leader-buildcheck": BuildCheckOracleChecks(); break;
                case "carrier-prologue": CarrierPrologueChecks(); break;
                case "wrk-worker": WrkWorkerChecks(); OriginalBuildingScriptChecks(); OriginalUnitScriptChecks(); CarrierPrologueChecks(); break;
                case "effect-sparks": EffectSparkChecks(); break;
                case "occupancy-claim": OccupancyClaimChecks(); break;
                case "pool-allocator": PoolAllocatorChecks(); OriginalObjectAllocChecks(); break;
                case "waiting-visitor": WaitingVisitorChecks(); break;
                case "population-pool": PopulationPoolChecks(); OriginalParticipantStatsChecks(); break;
                case "goods-dispatch": GoodsDispatchChecks(); OriginalItemChecks(); break;
                case "worker-cycle": WorkerCycleChecks(); WorkerReceiverChecks(); WorkerMotionChecks(); OriginalUnitMotionChecks(); break;
                case "cfac-calls": CfacCallsChecks(); OriginalForestryMapChecks(); break;
                case "route-contact": RouteContactChecks(); break;
                case "object-cycle": ObjectCycleChecks(); break;
                case "tower-tail": TowerTailChecks(); break;
                case "volcano-script": VolcanoScriptChecks(); break;
                case "mage-dispatch": MageDispatchChecks(); break;
                case "fog-pass": FogPassChecks(); break;
                case "world-step": WorldStepChecks(); break;
                case "ai-scenario": AiScenarioOracleChecks(); break;
                case "save-load": SaveLoadChecks(); break;
                case "frame-clock": FrameClockChecks(); break;
                case "mission-rules": MissionRulesChecks(); break;
                case "palette-clock": PaletteClockChecks(); break;
                case "pointer-commands": PointerCommandsChecks(); PlayerGroupOracleChecks(); OrderCaptureChecks(); CaptureCursorChecks(); break;
                case "sprite-renderer": SpriteRendererChecks(); break;
                case "manuscript-window": ManuscriptWindowChecks(); break;
                case "ground-items": GroundItemChecks(); GroundItemSkirmishChecks(); LootSeekChecks(); break;
                case "complete-save": CompleteSaveChecks(); break;
                case "footstep-frames": FootstepFrameChecks(); break;
                case "inventory-window": InventoryWindowChecks(); break;
                case "message-window": MessageWindowChecks(); break;
                case "player-messages": await PlayerMessageChecks(); break;
                case "building-services": BuildingServicesChecks(); DistantHandOverChecks(); BuildingRegisterChecks(); BuildingVoiceChecks(); CastleBuildChecks(); FactoryBuildChecks(); PlayerCastleBuildChecks(); break;
                case "episode-files": CampaignEpisodeFilesChecks(); break;
                case "demo-recording": DemoRecordingChecks(); break;
                case "slot-snapshot": SlotSnapshotChecks(); break;
                case "fog-readers": FogReadersChecks(); break;
                case "fog": await FogChecks(); break;
                case "work-sprites": OriginalWorkSpriteChecks(); break;
                case "original-sound": OriginalSoundChecks(); break;
                case "skirmish": Skirmish.FlowDefault = false; await SkirmishChecks(); FootprintChecks(); ObjectPoolChecks(); StateImageChecks(); SkirmishFireChecks(); DeterminismChecks(); ReplaySaveChecks(); MapAssetsChecks(); Map2ObserverChecks(); CampaignCarryChecks(); HermitSwitchChecks(); CampaignHermitChecks(); StoneFaceChecks(); LivingFirChecks(); StoneWallChecks(); RavenChecks(); RivalRavenChecks(); BirdChestChecks(); TalkingChecks(); HordeSlotObjectChecks(); MultiPitCensusChecks(); DragonFireChecks(); DragonChecks(); DragonSideChecks(); LevelExitChecks(); HordeMageChecks(); HordeBeaconChecks(); CampaignAdvanceChecks(); break;
                case "replay-audit": ReplayMutationChecks(); break;
                case "occupied-routes": OccupiedRouteChecks(); break;
                case "motion-dispatch": OriginalUnitMotionChecks(); break;
                case "original-route-search": OriginalRouteSearchChecks(); RouteSearchIntegrationChecks(); RouteOracleChecks(); GuidanceOwnerChecks(); WalkOracleChecks(); WalkOracleRealChecks(); FightOracleChecks(); break;
                case "c27-strings": OriginalStringBoundsChecks(); break;
                case "original-route-pool": OriginalRoutePoolChecks(); PackedRouteIntegrationChecks(); break;
                case "original-movement-admission": OriginalMovementAdmissionChecks(); OriginalProbeChecks(); MovementBridgeChecks(); break;
                case "original-worker-approach": OriginalWorkerApproachChecks(); break;
                case "original-worker-delivery": OriginalWorkerDeliveryChecks(); break;
                case "original-worker-animation": OriginalWorkerAnimationChecks(); break;
                case "original-forestry": OriginalForestryChecks(); OriginalForestryMapChecks(); break;
                case "production": Skirmish.FlowDefault = false; await ProductionChecks(); break;
                case "mine": await MineChecks(); break;
                case "player-orders": PlayerOrderChecks(); break;
                case "pool-pass": PoolPassChecks(); break;
                case "player-squads": PlayerSquadBattleChecks(); PlayerSquadWorkerChecks(); PlayerSquadJobChecks(); break;
                case "player-squad-soak": PlayerSquadSoak(); break;
                case "squad-shot": await PlayerSquadShots(); break;
                case "player-squad-scene": SquadFlagLimit(); SquadWorkMouse(); await PlayerSquadSceneChecks(); break;
                case "death-effects": DeathEffectChecks(); break;
                case "death-shot": await DeathEffectShot(); break;
                case "population": Skirmish.FlowDefault = false; await PopulationChecks(); break;
                case "economy": Skirmish.FlowDefault = false; await EconomyChecks(); break;
                case "campaign-c32": OriginalCampaignMarksChecks(); OriginalCampaignWindowsChecks(); break;
                case "campaign-c33": OriginalScreenPlayersChecks(); OriginalScreenExitChecks(); break;
                case "simulation": FreeRegionsChecks(); OriginalBuildPanelChecks(); MageSweepChecks(); SoundTextChecks(); ScreenRowsChecks(); OccupiedRouteChecks(); PaletteClockChecks(); SaveLoadChecks(); FrameClockChecks(); MissionRulesChecks(); PointerCommandsChecks(); PlayerGroupOracleChecks(); OrderCaptureChecks(); CaptureCursorChecks(); SoundMixerChecks(); AiScenarioOracleChecks(); AiResearchRegistersChecks(); SpriteRendererChecks(); WorldStepChecks(); ObjectCycleChecks(); RouteContactChecks(); CfacCallsChecks(); WorkerCycleChecks(); WorkerReceiverChecks(); WorkerMotionChecks(); GoodsDispatchChecks(); WaitingVisitorChecks(); PopulationPoolChecks(); OccupancyClaimChecks(); PoolAllocatorChecks(); EffectSparkChecks(); WrkWorkerChecks(); TowerTailChecks(); VolcanoScriptChecks(); MageDispatchChecks(); FogPassChecks(); ManuscriptWindowChecks(); BuildingEffectServiceChecks(); GroundItemChecks(); CompleteSaveChecks(); FootstepFrameChecks(); InventoryWindowChecks(); BuildingServicesChecks(); CampaignEpisodeFilesChecks(); DemoRecordingChecks(); SlotSnapshotChecks(); FogReadersChecks(); CampaignRolesChecks(); OriginalCampaignLeaderFramesChecks(); OriginalBuildingDispatchChecks(); PlayerScreenDataChecks(); OriginalCampaignTransitionsChecks(); OriginalDefeatInputChecks(); OriginalVictoryServicesChecks(); OriginalEntryFragmentsChecks(); OriginalRuntimeEntriesChecks(); OriginalAudioInterruptChecks(); OriginalClippedRowsChecks(); OriginalInputInterruptsChecks(); OriginalPlacementEntriesChecks(); OriginalMessageLoopChecks(); OriginalPaletteCyclesChecks(); OriginalDatWrkChecks(); OriginalSmackerBlocksChecks(); OriginalCallbackLoopsChecks(); OriginalFormatDispatchChecks(); OriginalFormatFixedChecks(); OriginalExtenderChecks(); OriginalStartupChecks(); OriginalSoundEnvironmentChecks(); OriginalStereoMixerChecks(); OriginalAmbientWeightsChecks(); OriginalAmbientClassChecks(); OriginalDemoPlaybackChecks(); OriginalRuntimeExitChecks(); OriginalPixelLoopsChecks(); OriginalCampaignSummaryChecks(); OriginalCampaignTotalsChecks(); OriginalDiplomacyWindowChecks(); OriginalScreenPlayersChecks(); OriginalScreenExitChecks(); OriginalCampaignMarksChecks(); OriginalCampaignWindowsChecks(); OriginalStringBoundsChecks(); OriginalCampaignChecks(); OriginalCreditsChecks(); CreditsScreenChecks(); LabJournalChecks(); OriginalFogChecks(); OriginalMenuAnimationChecks(); OriginalMenuHourglassChecks(); OriginalMenuPlaqueChecks(); OriginalMenuPlaqueHoverChecks(); OriginalMenuWidgetChecks(); OriginalOrderDispatchChecks(); Skirmish.ShadowAll = true; OriginalWorkSpriteChecks(); OriginalTextsChecks(); OriginalSoundChecks(); SimulationChecks(); OriginalCommandPanelChecks(); OriginalCursorChecks(); OriginalScrollChecks(); OriginalStatusBarChecks(); OriginalBuildingChecks(); OriginalLifecycleChecks(); OriginalConstructionChecks(); OriginalOccupancyChecks(); OriginalSpatialChecks(); OriginalMotionPreparationChecks(); OriginalLumbermillChecks(); OriginalForestryChecks(); OriginalWorkerAnimationChecks(); OriginalWorkerDeliveryChecks(); OriginalWorkerApproachChecks(); OriginalMovementAdmissionChecks(); OriginalProbeChecks(); MovementBridgeChecks(); OriginalRoutePoolChecks(); PackedRouteIntegrationChecks(); OriginalRouteSearchChecks(); RouteSearchIntegrationChecks(); OriginalPopulationChecks(); OriginalResourceChecks(); OriginalProductionChecks(); OriginalOreChecks(); HordeOreCycleChecks(); HordeOreDepletionChecks(); WrkTailCallChecks(); WrkDispatchTailChecks(); OriginalCombatChecks(); OriginalAttackChecks(); OriginalArrowChecks(); OriginalCatapultChecks(); OriginalFireChecks(); OriginalBurnChecks(); OriginalWindChecks(); OriginalCorpseChecks(); OriginalVisibilityChecks(); OriginalBuilderChecks(); OriginalPlacementChecks(); OriginalBuildCheckChecks(); BuildCheckOracleChecks(); OriginalLineNeighborChecks(); OriginalLabResearchChecks(); OriginalLabScreenChecks(); OriginalGroupPanelChecks(); OriginalProductionStepChecks(); OriginalBuildingFramesChecks(); OriginalCampChecks(); OriginalPitChecks(); OriginalTowerChecks(); OriginalItemChecks(); OriginalItemUseChecks(); OriginalContainerChecks(); OriginalVisitChecks(); OriginalQuestChecks(); OriginalRufinChecks(); OriginalOnisChecks(); OriginalIrvilChecks(); OriginalMironChecks(); OriginalKevinChecks(); OriginalGarikChecks(); OriginalMagusChecks(); OriginalEfilChecks(); OriginalKochetChecks(); OriginalMage0Checks(); OriginalMageCloakChecks(); OriginalMageSpellChecks(); OriginalSpotChecks(); OriginalPhantomChecks(); PhantomAppearanceChecks(); OriginalFrameRangeChecks(); OriginalUnitMotionChecks(); OriginalUnitWalkChecks(); OriginalUnitMoveChecks(); WalkShadowChecks(); OriginalCampaignRegionChecks(); OriginalCampaignLossChecks(); OriginalCampaignCatchupChecks(); OriginalParticipantStatsChecks(); OriginalStatsPopulationChecks(); OriginalEffectTypesChecks(); OriginalGateMotionChecks(); OriginalUnitOrdersChecks(); OriginalObjectScriptChecks(); MapEventOracleChecks(); CampaignEndingChecks(); CampaignRevisitChecks(); CampaignStartChecks(); CampaignMapInputChecks(); TemplatePointerChecks(); ContainerWorldChecks(); CampaignTimeChecks(); StartPhantomChecks(); PlayerAwayAiChecks(); WorkerSquadWorldChecks(); OriginalUnitScriptChecks(); CarrierPrologueChecks(); OriginalBuildingScriptChecks(); OriginalCarrierChecks(); OriginalHordeCarrierChecks(); OriginalArmy01EffectChecks(); OriginalObjectAllocChecks(); OriginalObjectTransferChecks(); OriginalUnitActionChecks(); PixelShuffleChecks(); BlockPortChecks(); BlockPortGapChecks(); OriginalGapsChecks(); OriginalEffectPoolChecks(); OriginalDeathChecks(); OriginalTargetChecks(); OriginalDiplomacyChecks(); ContactQueueChecks(); OriginalAiChecks(); OriginalAiInitChecks(); OriginalAiTurnChecks(); OriginalAiPlanChecks(); OriginalAiUpkeepChecks(); OriginalTechChecks(); OriginalAiResearchChecks(); OriginalAiSquadChecks(); OriginalAiSquadStepChecks(); OriginalAiSquadStateChecks(); OriginalAiMilitaryChecks(); OriginalAiGarrisonChecks(); OriginalAiOrderChecks(); OriginalAiEconomyChecks(); OriginalAiWorkerChecks(); OriginalAiFormationChecks(); Check(Skirmish.OriginalStepTotal >= 100 && Skirmish.ShadowTotal >= 100 && Skirmish.ShadowDifferencesTotal == 0 && Skirmish.RouteEndRebuilds >= 1, $"The ported route step 7FA7 answers like the adapter on every step of the simulation checks, which the ported 7FA7 itself drives ({Skirmish.OriginalStepTotal} steps; {Skirmish.ShadowTotal} shadowed, {Skirmish.ShadowWaitTotal} waits, {Skirmish.ShadowSkippedTotal} not shadowed, {Skirmish.ShadowDifferencesTotal} differences: {Skirmish.ShadowFirstDifferenceTotal}); routes rebuilt at their end: {Skirmish.RouteEndRebuilds}"); Skirmish.ShadowAll = false; break;
                case "original-buildings": OriginalBuildingChecks(); OriginalLifecycleChecks(); OriginalConstructionChecks(); OriginalOccupancyChecks(); break;
                case "imported-occupancy": ImportedOccupancyChecks(); break;
                case "original-spatial": OriginalSpatialChecks(); break;
                case "original-motion": OriginalMotionPreparationChecks(); break;
                case "original-lumbermill": OriginalLumbermillChecks(); break;
                case "original-ore": OriginalOreChecks(); HordeOreCycleChecks(); WrkTailCallChecks(); break;
                case "walk-shadow": WalkShadowChecks(); break;
                case "pixel-shuffles": PixelShuffleChecks(); break;
                case "action-inventory": ActionInventory(); break;
                case "brain-perf": BrainPerf(); break;
                case "script-kinds": ScriptKinds(); break;
                case "fixed-field": OriginalFormatFixedChecks(); break;
                case "campaign-roles": CampaignRolesChecks(); break;
                case "campaign-leaders": OriginalCampaignLeaderFramesChecks(); break;
                case "player-screen-data": PlayerScreenDataChecks(); break;
                case "campaign-transitions": OriginalCampaignTransitionsChecks(); break;
                case "defeat-input": OriginalDefeatInputChecks(); break;
                case "victory-services": OriginalVictoryServicesChecks(); break;
                case "building-dispatch": OriginalBuildingDispatchChecks(); break;
                case "entry-fragments": OriginalEntryFragmentsChecks(); break;
                case "runtime-entries": OriginalRuntimeEntriesChecks(); break;
                case "audio-interrupt": OriginalAudioInterruptChecks(); break;
                case "clipped-rows": OriginalClippedRowsChecks(); break;
                case "input-interrupts": OriginalInputInterruptsChecks(); break;
                case "placement-entries": OriginalPlacementEntriesChecks(); break;
                case "message-loop": OriginalMessageLoopChecks(); break;
                case "palette-cycles": OriginalPaletteCyclesChecks(); break;
                case "dat-wrk": OriginalDatWrkChecks(); break;
                case "smacker-blocks": OriginalSmackerBlocksChecks(); break;
                case "callback-loops": OriginalCallbackLoopsChecks(); break;
                case "format-dispatch": OriginalFormatDispatchChecks(); break;
                case "startup27": OriginalStartupChecks(); break;
                case "sound-environment": OriginalSoundEnvironmentChecks(); break;
                case "stereo-mixer": OriginalStereoMixerChecks(); break;
                case "sound-mixer": SoundMixerChecks(); break;
                case "ambient-weights": OriginalAmbientWeightsChecks(); OriginalAmbientClassChecks(); break;
                case "campaign-totals": OriginalCampaignTotalsChecks(); break;
                case "extended-flags": ExtendedFlagsChecks(); break;
                case "demo-playback": OriginalDemoPlaybackChecks(); break;
                case "extenders27": OriginalExtenderChecks(); break;
                case "exit27": OriginalRuntimeExitChecks(); break;
                case "pixel-loops": OriginalPixelLoopsChecks(); break;
                case "campaign-c36": OriginalCampaignSummaryChecks(); OriginalDiplomacyWindowChecks(); break;
                case "campaign-c35": OriginalGapsChecks(); break;
                case "block-port": SoundTextChecks(); ScreenRowsChecks(); ExtendedFlagsChecks(); BlockPortChecks(); BlockPortGapChecks(); OriginalGapsChecks(); break;
                case "original-combat": OriginalSaveContainerChecks(); OriginalCampaignTransferChecks(); OriginalCampaignArriveChecks(); OriginalCampaignSlotChecks(); OriginalCampaignMapInitChecks(); OriginalCampaignFlagFitChecks(); OriginalCampaignWidgetChecks(); OriginalNameLookupChecks(); OriginalVictoryTextChecks(); OriginalLoadDialogChecks(); OriginalStateWriterChecks(); OriginalStateReaderChecks(); OriginalFaunaChecks(); OriginalVolcanoChecks(); OriginalCombatChecks(); OriginalAttackChecks(); OriginalArrowChecks(); OriginalCatapultChecks(); OriginalFireChecks(); OriginalBurnChecks(); OriginalWindChecks(); OriginalCorpseChecks(); OriginalVisibilityChecks(); OriginalBuilderChecks(); OriginalPlacementChecks(); OriginalBuildCheckChecks(); BuildCheckOracleChecks(); OriginalLineNeighborChecks(); OriginalLabResearchChecks(); OriginalLabScreenChecks(); OriginalGroupPanelChecks(); OriginalProductionStepChecks(); OriginalBuildingFramesChecks(); OriginalCampChecks(); OriginalPitChecks(); OriginalTowerChecks(); OriginalItemChecks(); OriginalItemUseChecks(); OriginalContainerChecks(); OriginalVisitChecks(); OriginalQuestChecks(); OriginalRufinChecks(); OriginalOnisChecks(); OriginalIrvilChecks(); OriginalMironChecks(); OriginalKevinChecks(); OriginalGarikChecks(); OriginalMagusChecks(); OriginalEfilChecks(); OriginalKochetChecks(); OriginalMage0Checks(); OriginalMageCloakChecks(); OriginalMageSpellChecks(); OriginalSpotChecks(); OriginalPhantomChecks(); PhantomAppearanceChecks(); OriginalFrameRangeChecks(); OriginalUnitMotionChecks(); OriginalUnitWalkChecks(); OriginalUnitMoveChecks(); WalkShadowChecks(); OriginalCampaignRegionChecks(); OriginalCampaignLossChecks(); OriginalCampaignCatchupChecks(); OriginalParticipantStatsChecks(); OriginalStatsPopulationChecks(); OriginalEffectTypesChecks(); OriginalGateMotionChecks(); OriginalUnitOrdersChecks(); OriginalObjectScriptChecks(); MapEventOracleChecks(); CampaignEndingChecks(); CampaignRevisitChecks(); CampaignStartChecks(); CampaignMapInputChecks(); TemplatePointerChecks(); ContainerWorldChecks(); CampaignTimeChecks(); StartPhantomChecks(); PlayerAwayAiChecks(); WorkerSquadWorldChecks(); OriginalUnitScriptChecks(); CarrierPrologueChecks(); OriginalBuildingScriptChecks(); OriginalCarrierChecks(); OriginalHordeCarrierChecks(); OriginalArmy01EffectChecks(); OriginalObjectAllocChecks(); OriginalObjectTransferChecks(); OriginalUnitActionChecks(); PixelShuffleChecks(); BlockPortChecks(); BlockPortGapChecks(); OriginalGapsChecks(); OriginalEffectPoolChecks(); OriginalDeathChecks(); OriginalTargetChecks(); break;
                case "original-diplomacy": OriginalDiplomacyChecks(); break;
                case "original-campaign": OriginalCampaignChecks(); break;
                case "order-dispatch": OriginalOrderDispatchChecks(); break;
                case "credits-screen": CreditsScreenChecks(); break;
                case "lab-journal": LabJournalChecks(); break;
                case "original-credits": OriginalCreditsChecks(); break;
                case "original-lab-screen": OriginalLabScreenChecks(); break;
                case "original-production-step": OriginalProductionStepChecks(); break;
                case "original-tech": OriginalTechChecks(); break;
                case "ai-workers": OriginalAiWorkerChecks(); break;
                case "ai-formations": OriginalAiFormationChecks(); break;
                case "perf": PerfProbe(); break;
                case "rival-shots": await RivalShots(); return;
                case "original-ai": OriginalAiChecks(); OriginalAiInitChecks(); OriginalAiTurnChecks(); OriginalAiPlanChecks(); OriginalAiUpkeepChecks(); OriginalAiResearchChecks(); OriginalAiSquadChecks(); OriginalAiSquadStepChecks(); OriginalAiSquadStateChecks(); OriginalAiMilitaryChecks(); OriginalAiGarrisonChecks(); OriginalAiOrderChecks(); OriginalAiEconomyChecks(); OriginalAiWorkerChecks(); OriginalAiFormationChecks(); break;
                case "missing-assets": MissingAssetsChecks(); break;
                case "aiperf": Perf(); break;
                case "world-sounds": WorldSoundsChecks(); break;
                case "draw-speed": await DrawSpeed(); break;
                case "worker-pit": PitPlaceChecks(); WorkerPitChecks(); await WorkerPitSceneChecks(); break;
                case "skirmish-ai": GuidanceWayChecks(); AiFellerChecks(); AiCarrierCycleChecks(); AiMinerChecks(); DeadTargetSwingChecks(); SquadTargetChecks(); PhantomPlaceChecks(); HordeWorkerChecks(); LeaderDeathChecks(); ScenarioRivalChecks(); HordeSettlementChecks(); ScenarioWorkerChecks(); SiegeChecks(); SiegeCrewChecks(); SiegeBoardingChecks(); BewitchedChecks(); ChainedWarriorChecks(); WorkerWalkChecks(); DebrisChecks(); BridgeChecks(); FenceChecks(); RepairChecks(); FlowChecks(); ChopNearbyChecks(); IdleWorkerChecks(); TreeFallChecks(); ProducerChecks(); LabChecks(); AiScriptProductionChecks(); FaunaChecks(); BirdChecks(); SceneryChecks(); FaunaBehaviourChecks(); TowerChecks(); CaptureChecks(); SmokeChecks(); FrameTailChecks(); DamageExplosionChecks(); GateChecks(); ContainerChecks(); PhantomJugChecks(); DialogChecks(); PitChecks(); RockfallChecks(); SkirmishHordeChecks(); SkirmishAiChecks(); SkirmishRivalChecks(); SkirmishImprovedChecks(); break;
                default: throw new ArgumentException($"Unknown test mode: {mode}");
            }
            if (_failed > 0) throw new InvalidOperationException($"C# {mode}: FAIL ({_failed}/{_checks} checks)");
            GD.Print($"C# {mode}: PASS ({_checks} checks)");
            await ToSignal(GetTree().CreateTimer(0.25), SceneTreeTimer.SignalName.Timeout);   // freed scenes and the audio server drop their stopped playbacks (the looped channels of the menus and the mission)
            GC.Collect(); GC.WaitForPendingFinalizers(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);   // no finalizer of a Godot object is left for the closing of the engine
            GetTree().Quit();
        }
        catch (Exception error) { GD.PushError(error.ToString()); GetTree().Quit(1); }
    }
    private void SimulationChecks()
    {
        var rules = GameData.Read<GameRules>("res://data/prototype_rules.json");
        rules.SpawnCenter = [3, 3];
        rules.Units = [new Spawn { Id = 1, Team = 0, Offset = [0, 0] }, new Spawn { Id = 2, Team = 1, Offset = [2, 0] }];
        var map = new MapData { Width = 7, Height = 7, Cells = new uint[49], Terrain = ["ground", "water", "forest"] };
        map.Cells[2 * 7 + 3] = 1; map.Cells[4 * 7 + 3] = 2;
        using var model = new Simulation(); model.Setup(map, rules);
        Check(model.Units.Count == 2, "Two units spawn"); var unit = model.GetUnit(1)!;
        Check(model.MoveUnit(1, new(3, 2)).Count == 0, "Water blocks movement");
        Check(model.MoveUnit(1, new(5, 3)).Count == 0, "Occupied target blocked");
        Check(model.MoveUnit(1, new(7, 3)).Count == 0, "Outside target blocked");
        Check(!model.Attack(1, 2), "Attack at range rejected");
        Check(unit.Moves == 6 && unit.Cell == new Vector2I(3, 3), "Rejected actions leave state unchanged");
        Check(model.RouteCost(model.PathFor(unit, new(3, 4))) == 2, "Forest movement cost");
        Check(model.MoveUnit(1, new(4, 3)).Count == 2 && unit.Moves == 5, "Movement and budget");
        Check(model.Attack(1, 2), "Adjacent attack");
        Check(model.GetUnit(2)!.Hp == 7 && unit.Hp == 9, "Damage and retaliation");
        Check(!model.Attack(1, 2) && unit.Moves == 0, "No double attack");
        Check(model.MoveUnit(1, new(4, 4)).Count == 0, "Exhausted unit cannot move");
        model.EndTurn();
        Check(model.Turn == 2 && unit.Moves == 6 && !unit.Attacked, "Friendly turn resets");
        Check(unit.Hp == 6, "Enemy retaliates on its turn");
        model.GetUnit(2)!.Hp = 0;
        Check(model.UnitAt(new(5, 3)) == null, "Dead unit does not occupy cell");
        Check(model.Outcome() != "", "Victory detected");
        model.EndTurn(); Check(model.Turn == 2, "Finished battle cannot advance");
        model.Setup(map, rules);
        for (int y = 0; y < 7; y++) model.Grid.SetPointSolid(new(4, y), true);
        Check(model.PathFor(model.GetUnit(1), new(6, 6)).Count == 0, "Unreachable path");
        model.GetUnit(2)!.Team = 0; Check(!model.Attack(1, 2), "Friendly fire rejected");
        // Lethal attacks must not trigger retaliation.
        model.Setup(map, rules); model.GetUnit(1)!.Cell = new(4, 3); model.GetUnit(2)!.Hp = 3;
        model.Attack(1, 2); Check(model.GetUnit(1)!.Hp == 10 && model.GetUnit(2) == null, "No retaliation after death");
        // Enemy movement must remain within budget and not overlap friendly units.
        model.Setup(map, rules); model.EndTurn();
        Check(model.Units.Select(u => u.Cell).Distinct().Count() == 2, "AI does not overlap units");
        Check(model.Grid.GetPointWeightScale(new(3, 4)) == 2, "Weighted pathfinding retained");
    }
    private void MissingAssetsChecks()
    {
        Check(!Godot.FileAccess.FileExists("res://assets/imported/map.json"), "Fixture must not contain imported assets");
        var scene = GD.Load<PackedScene>("res://scenes/main.tscn").Instantiate<Main>();
        AddChild(scene);
        Check(!scene.ReadyToPlay && scene.EndButton.Disabled, "Missing resource fixture shows recovery instructions and disables battle");
        RemoveChild(scene); scene.Free();
    }
    private async Task Click(Main scene, Vector2I cell, MouseButton button)
    {
        var point = scene.GetViewport().GetCanvasTransform() * Main.CenterOf(cell);
        Input.WarpMouse(point); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        var e = new InputEventMouseButton { Position = point, ButtonIndex = button, Pressed = true };
        Input.ParseInputEvent(e); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        Input.ParseInputEvent(new InputEventMouseButton { Position = point, ButtonIndex = button, Pressed = false });
        await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
    }
    private async Task SceneChecks()
    {
        GetTree().Root.Size = new Vector2I(1280, 800);
        var scene = GD.Load<PackedScene>("res://scenes/main.tscn").Instantiate<Main>(); AddChild(scene);
        for (int i = 0; i < 5; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        Check(scene.ReadyToPlay, "Imported assets load"); Check(scene.Model.Units.Count == 4, "Four units spawn");
        var unit = scene.Model.GetUnit(2)!; await Click(scene, unit.Cell, MouseButton.Left);
        Check(scene.Selected == 2, "Mouse selection");
        var target = new[] { Vector2I.Right, Vector2I.Down, Vector2I.Left, Vector2I.Up }.Select(d => unit.Cell + d)
            .First(c => { var p = scene.Model.PathFor(unit, c); return p.Count > 1 && scene.Model.RouteCost(p) <= unit.Moves; });
        await Click(scene, target, MouseButton.Right); Check(unit.Cell == target, "Right-click movement");
        for (int i = 0; i < 10; i++) scene._Process(1);
        Check(scene.Animations.Count == 0, "Animation completes");
        Check(scene.Positions[2].DistanceTo(Main.CenterOf(target)) < .1f, "Sprite arrives");
        scene.EndButton.EmitSignal(Button.SignalName.Pressed); Check(scene.Model.Turn == 2, "End-turn button");
        for (int i = 0; i < 100; i++) scene._Process(1);
        scene._UnhandledInput(new InputEventKey { PhysicalKeycode = Key.R, Pressed = true });
        Check(scene.Model.Turn == 1 && scene.Animations.Count == 0, "Reset key");
        Check(scene.OriginalObjects.Count > 0, "Original OBE records imported");
        Check(scene.OriginalObjects.All(o => o.Record.TemplateName.Length > 0 && o.Record.TemplateFile.EndsWith(".DAT")), "OBE objects link to named DAT templates");
        var castle = GameData.Read<TemplatesData>("res://assets/imported/templates.json").Armies["ARMY__02.DAT"].Templates[2];
        Check(castle is { RuntimeRecordBytes: 49, InitialCondition: 127, InitialFrame: 876 }, "Original creation parameters import from DAT");
        Check(castle.Commands.Length == 6 && castle.Commands[1] is { Present: true, Slot: 1, Label: "Ремонт", Mode: 0, HotkeyScanCode: 0x23 },
            "Original repair command imports with its slot, mode and scan code");
        Check(OriginalBuildingLifecycle.QueueDirectCommand(0, castle.Commands[1]) == 0x48,
            "Imported repair command queues the original action state");
        bool rejectedMenuMode = false;
        try { OriginalBuildingLifecycle.QueueDirectCommand(0, castle.Commands[3]); }
        catch (ArgumentException) { rejectedMenuMode = true; }
        Check(rejectedMenuMode, "A placement/menu command cannot silently become a direct order");
        var barracks = GameData.Read<TemplatesData>("res://assets/imported/templates.json").Armies["ARMY__02.DAT"].Templates[3].Construction;
        Check(barracks.FootprintWidth == 4 && barracks.FootprintHeight == 2 && barracks.UpfrontCosts.SequenceEqual(new uint[] { 50, 80, 150, 2 }),
            "Original footprint and four upfront costs import from DAT");
        var costs = barracks.UpfrontCosts;
        var payment = OriginalConstructionRules.TryDebitUpfront(new(50, 80, 150, 2), new(costs[0], costs[1], costs[2], costs[3]));
        Check(payment.Accepted && payment.Balances == new ResourceQuad(), "Imported construction price debits exact balances");
        var sourceMap = GameData.Read<MapData>("res://assets/imported/map.json");
        var properties = Convert.FromHexString(sourceMap.SegmentPropertiesHex);
        var occupancy = new uint[sourceMap.Width * sourceMap.Height * 3]; // Controlled empty fixture, not reconstructed live occupancy.
        var mask = castle.Construction.TerrainMask.ToArray();
        var place = OriginalConstructionRules.ProbePlacement((byte)sourceMap.Width, (byte)sourceMap.Height,
            sourceMap.Cells, properties, occupancy, castle.Construction.FootprintWidth, castle.Construction.FootprintHeight, mask, 608, 720);
        Check(place.Status == ConstructionPlacementStatus.Clear, "SEG properties permit the known castle footprint on a controlled empty map");
        occupancy[21 * sourceMap.Width + 17] = 0x10;
        place = OriginalConstructionRules.ProbePlacement((byte)sourceMap.Width, (byte)sourceMap.Height,
            sourceMap.Cells, properties, occupancy, castle.Construction.FootprintWidth, castle.Construction.FootprintHeight, mask, 608, 720);
        Check(place == new ConstructionPlacement(ConstructionPlacementStatus.Occupied, 0x10), "Controlled occupancy blocks the imported footprint");
        Check(scene.OriginalOccupancy is { MatchesReference: true }, "Main loads the source-backed initial occupancy snapshot");
        var live = new OriginalOccupancyMap((byte)sourceMap.Width, (byte)sourceMap.Height);
        live.LoadCells(scene.OriginalOccupancy!.Grid.Cells);
        place = OriginalConstructionRules.ProbePlacement(live.Width, live.Height, sourceMap.Cells, properties, live.Cells,
            castle.Construction.FootprintWidth, castle.Construction.FootprintHeight, mask, 608, 720);
        Check(place == new ConstructionPlacement(ConstructionPlacementStatus.Occupied, 1) && scene.OriginalOccupancy.References[1].TemplateName == "Замок",
            "Imported castle occupies its true footprint with nonzero runtime reference 1");
        live.WriteFootprint(4, 3, 1, 608, 720, 0);
        place = OriginalConstructionRules.ProbePlacement(live.Width, live.Height, sourceMap.Cells, properties, live.Cells, 4, 3, mask, 608, 720);
        Check(place.Status == ConstructionPlacementStatus.Clear, "Clearing the original footprint changes placement immediately");
        var fresh = OriginalBuildingLifecycle.CreateFreshCastleRecord(2, 0, 2, 608, 720, 1, castle.InitialFrame, castle.InitialCondition);
        OriginalBuildingLifecycle.MarkConstruction(fresh);
        uint appendedReference = 1 + (uint)GameData.Read<ScenarioData>("res://assets/imported/scenario.json").Slots[0].ObjectBytes;
        live.WriteFootprint(4, 3, fresh[0x0d], 608, 720, appendedReference);
        place = OriginalConstructionRules.ProbePlacement(live.Width, live.Height, sourceMap.Cells, properties, live.Cells, 4, 3, mask, 608, 720);
        Check(place == new ConstructionPlacement(ConstructionPlacementStatus.Occupied, appendedReference),
            "A newly created castle record registers in the same mutable occupancy map");
        ImportedSpatialChecks(scene.OriginalOccupancy, sourceMap, castle);
        var before = scene.Model.Units.Select(u => (u.Id, u.Cell, u.Hp, u.Moves)).ToArray();
        scene.ToggleOriginalView();
        Check(scene.OriginalView && scene.EndButton.Disabled, "Original view disables battle");
        scene.FinishTurn();
        scene._UnhandledInput(new InputEventMouseButton { ButtonIndex = MouseButton.Right, Pressed = true, Position = new Vector2(600, 400) });
        Check(scene.Model.Turn == 1 && before.SequenceEqual(scene.Model.Units.Select(u => (u.Id, u.Cell, u.Hp, u.Moves))), "Viewing original records cannot mutate demo simulation");
        for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        var panel = scene.GetChildren().OfType<CanvasLayer>().Single().GetChildren().OfType<PanelContainer>().Single();
        Check(panel.GetCombinedMinimumSize().Y <= GetTree().Root.Size.Y, "OBE panel fits the viewport");
        if (DisplayServer.GetName() != "headless")
        {
            for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            DirAccess.MakeDirRecursiveAbsolute("res://build");
            GetTree().Root.GetTexture().GetImage().SavePng("res://build/objects-view.png");
        }
        scene.ToggleOriginalView(); Check(!scene.OriginalView, "Can return to demo");
        scene.OpenObservation();
        Check(scene.Observation!.Visible && scene.Observation.ImageLoaded && scene.Observation.SampleCount == 2, "Verified observations load");
        scene.Observation.ShowSample(1); Check(scene.Observation.ImageLoaded, "Castle body observation loads");
        if (DisplayServer.GetName() != "headless")
        {
            for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            GetTree().Root.GetTexture().GetImage().SavePng("res://build/castle-observation.png");
        }
        scene.Observation.Hide();
        scene.OpenGallery();
        Check(scene.Gallery!.Visible && scene.Gallery.AtlasLoaded, "Template gallery opens with a loaded atlas");
        Check(scene.Gallery.EntryCount == 123 && scene.Gallery.CandidateCount > 0 && scene.Gallery.CandidateCount < scene.Gallery.EntryCount, "Gallery reports decoded and unresolved templates");
        if (DisplayServer.GetName() != "headless")
        {
            for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            GetTree().Root.GetTexture().GetImage().SavePng("res://build/template-gallery.png");
        }
        scene.Gallery.Hide();
        scene.OpenScenario(); Check(scene.ScenarioDialog!.Visible && scene.ScenarioText!.Text.Length > 0, "Scenario inspector"); scene.ScenarioDialog.Hide();
        for (int i = 0; i < 5; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        if (DisplayServer.GetName() != "headless")
        {
            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            DirAccess.MakeDirRecursiveAbsolute("res://build");
            Check(GetTree().Root.GetTexture().GetImage().SavePng("res://build/dotnet-smoke.png") == Error.Ok, "Rendered screenshot");
        }
        scene.QueueFree(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
    }
}
