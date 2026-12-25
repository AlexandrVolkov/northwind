using System;
using System.Buffers.Binary;
using System.Linq;
using Northwind;

/// <summary>S06 of docs/hardcoded-slots.md: Teymur (participant 4) has the AI character of his SCN record (+13): 4 the horde, 1 a settlement (maps 3, 7..10); his tent makes it 4 (1E740). The stores are those of the scenario.</summary>
public partial class TestRunner
{
    private void TeymurRoleChecks()
    {
        var templates = GameData.Read<TemplatesData>("res://assets/imported/templates.json"); var characters = GameData.Read<OriginalAiData>("res://data/original_ai.json").Table();
        int previous = MapAssets.Current;
        try
        {
            foreach (int map in Enumerable.Range(1, 10))
            {
                MapAssets.Current = map; var scenario = GameData.Read<ScenarioData>(MapAssets.Path("scenario.json")); var rules = SkirmishMain.CampaignRules(scenario, 0);
                using var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Path("map.json")), scenario, templates, rules);
                byte[] Slot(int slot) => Convert.FromHexString(scenario.Slots.Single(s => s.SlotIndex == slot).RawRecordHex);
                bool Role(int character) => battle.AiBlock(4).Slice(5, 0x53).SequenceEqual(characters.AsSpan(character * 0x53, 0x53)) && battle.CampaignParticipants()[4 * 0xf5 + 0x16] == character;
                int role = map is 3 or >= 7 ? 1 : 4; bool ai = map != 10;   // nobody has an AI settlement on the map 10, and the port makes no AI blocks there
                Check(Slot(4)[0x13] == role && (!ai || Role(role)), $"Map {map}: the character of Teymur is {role}, that of SCN +13");
                if (ai) foreach (int slot in battle.AiSlots) { var own = OriginalResourceRules.ReadScenario(Slot(slot)); Check(battle.AiResources(slot) == own, $"Map {map}: the participant {slot} starts with the stores of the scenario ({battle.AiResources(slot)})"); }
                var mine = OriginalResourceRules.ReadScenario(Slot(0)); Check(mine.First == (map == 1 ? 1000u : 500u) && battle.Resources == mine, $"Map {map}: so does the player ({battle.Resources})");
                bool castle = battle.Actors.Any(a => a.Record[3] == 4 && a.Alive && a.Source.TemplateFile == "ARMY__01.DAT" && a.Source.TemplateName == "Замок");
                Check(castle == (map == 3), $"Map {map}: a castle of Teymur stands only on the map 3 ({castle})");
                if (map == 3)
                {   battle.Advance(1 / battle.Rules.TicksPerSecond);   // the first walk of the objects: the loading runs no script
                    // B319 (FS:19F) is called by the castle of ARMY__02 (WRK 16D) and not by that of ARMY__01: Pyotr loses his three farms farther than 25 cells, Teymur keeps everything
                    int Lost(int slot) => battle.Actors.Count(a => a.Structure && a.Record[3] != slot && scenario.Slots.Single(s => s.SlotIndex == slot).Objects.Contains(a.Source));
                    Check(Lost(4) == 0 && battle.Actors.Count(a => a.Record[3] == 4 && a.Source.TemplateFile == "ARMY__01.DAT" && a.Source.TemplateName == "Ферма") == 7, $"Map 3: Teymur keeps his distant buildings, the seven farms too ({Lost(4)} lost)");
                    Check(Lost(3) == 3, $"Map 3: the castle of Pyotr hands three farms over ({Lost(3)})");
                    // a save made with the multipliers keeps its stores: they are in the rules of the file, and the journal goes over them
                    var boosted = SkirmishMain.CampaignRules(scenario, 0); boosted.PlayerStartBoost = 20; boosted.AiStartBoost = 10;
                    using var old = new Skirmish(GameData.Read<MapData>(MapAssets.Path("map.json")), scenario, templates, boosted) { Recording = true };
                    Check(old.Resources.First == 10000 && old.AiResources(4).First == 10 * battle.AiResources(4).First, $"The rules of the older saves give the multiplied stores ({old.Resources}, {old.AiResources(4)})");
                    for (int t = 0; t < 60; t++) old.Advance(1 / 18.2);
                    string path = System.IO.Path.Combine(System.IO.Path.GetTempPath(), $"northwind_teymur_{Environment.ProcessId}.sav");
                    try
                    {
                        SkirmishSave.Write(path, SkirmishSave.Capture(old, "old"), old, default, (2, 0));
                        using var back = SkirmishSave.Restore(SkirmishSave.Read(path), GameData.Read<MapData>(MapAssets.Path("map.json")), scenario, templates);
                        var differ = SkirmishSave.VerifyState(path, back, (2, 0));
                        Check(back.Resources == old.Resources && back.AiResources(4) == old.AiResources(4) && differ is { Length: 0 }, $"Such a save comes back with its stores ({back.Resources}, {back.AiResources(4)}) and the same state 0x11 ({(differ == null ? "none" : string.Join(",", differ))})");
                    }
                    finally { System.IO.File.Delete(path); }
                }
                if (map is not (1 or 3 or 7)) continue;
                for (int t = 0; t < 40; t++) battle.Advance(1 / 18.2);   // the count +5C of the AI block takes a pass
                var camp = battle.Camps[0]; BinaryPrimitives.WriteUInt32LittleEndian(camp.AsSpan(0x23), 1); for (int t = 0; t < 20; t++) battle.Advance(1 / 18.2);
                bool tent = battle.Actors.Any(a => a.Record[3] == 4 && a.Source.TemplateFile == "ARMY__01.DAT" && a.Source.TemplateName == "Шатер");
                if (map == 3) Check(!tent && camp[0x15] == 0 && BinaryPrimitives.ReadUInt32LittleEndian(camp.AsSpan(0x23)) > 0x2600 && Role(1), "Map 3: with his settlement (+5C) the camp waits again and the character stays 1");
                else Check(tent && camp[0x15] == 1 && Role(4), $"Map {map}: the camp puts up the tent, and 1E740 gives Teymur the character 4");
            }
        }
        finally { MapAssets.Current = previous; }
    }
}
