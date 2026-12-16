using Godot;

public partial class TestRunner
{
    // tools/replay_mutations.py runs this on clean and isolated altered inputs.
    private void ReplayMutationChecks()
    {
        var checks = new (string Name, Action Run)[]
        {
            ("complete-save", CompleteSaveChecks),
            ("ai-economy", OriginalAiEconomyChecks),
            ("ai-orders", OriginalAiOrderChecks),
            ("buildcheck", OriginalBuildCheckChecks),
            ("building-scripts", OriginalBuildingScriptChecks),
            ("campaign-arrive", OriginalCampaignArriveChecks),
            ("campaign-catchup", OriginalCampaignCatchupChecks),
            ("campaign-mapinit", OriginalCampaignMapInitChecks),
            ("campaign-regions", OriginalCampaignRegionChecks),
            ("campaign-slot", OriginalCampaignSlotChecks),
            ("campaign-transfer", OriginalCampaignTransferChecks),
            ("mage-spell", OriginalMageSpellChecks),
            ("object-transfer", OriginalObjectTransferChecks),
            ("participant-stats", OriginalParticipantStatsChecks),
            ("phantom", OriginalPhantomChecks),
            ("placement", OriginalPlacementChecks),
            ("spot", OriginalSpotChecks),
            ("state-reader", OriginalStateReaderChecks),
            ("state-writer", OriginalStateWriterChecks),
            ("unit-scripts", OriginalUnitScriptChecks),
            ("visibility", OriginalVisibilityChecks),
            ("slot-snapshot", SlotSnapshotChecks),
        };
        bool altered = OS.GetCmdlineUserArgs().Skip(1).SequenceEqual(new[] { "altered" });
        int rejected = 0;
        foreach (var item in checks)
        {
            try
            {
                int before = _checks;
                item.Run();
                GD.Print($"REPLAY {item.Name} PASS {_checks-before}");
            }
            catch (InvalidOperationException ex) when (altered && ex.TargetSite?.Name == nameof(Check))
            {
                rejected++;
                GD.Print($"REPLAY {item.Name} REJECT {ex.Message}");
            }
        }
        if (altered) Check(rejected == checks.Length, $"Only {rejected}/{checks.Length} mutations detected");
    }
}
