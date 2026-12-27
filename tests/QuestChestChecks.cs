using Godot;
using Northwind;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using static System.Buffers.Binary.BinaryPrimitives;

/// <summary>The thing a hermit asks for lies in a chest of his own (docs/quest-chests.md; the maps 1, 7 and 9). The whole errand through the scene: the leader walks to the cell beside the chest by an ordinary order, stands
/// there without one, breaks the chest and takes the thing (82C3 → 902F → 12406) with no war, then gives it by the window of the hermit, who allows him his land and asks for the next thing. The other way is the war of the
/// second click (4F02), after which the hermit himself offers peace (59h), and after the answer the errand goes on as before. QUEST=1 plays only the map 1.</summary>
public partial class TestRunner
{
    private sealed record ChestQuest(string Hermit, int Mage, int Map, int Hero, int Chest, byte Item, byte Ask, byte Have, byte Yes, byte Next);

    /// <summary>The swordsman and the archer beside the chest of the map 1 as NORWIND.EXE leads them (tools/make_quest_chest_oracle.py): idle at peace, idle at war, and the swordsman with the order of the two clicks. By the rule
    /// before the version 26 (8ABF with the unit's own DAT[46]) the ordered one goes on striking until the chest and the thing in it are gone.</summary>
    private void QuestChestOracleChecks()
    {
        using var fixture = GameData.Read<System.Text.Json.JsonDocument>("res://tests/fixtures/quest-chests.json"); int previous = MapAssets.Current;
        try
        {
            foreach (var scene in fixture.RootElement.GetProperty("scenes").EnumerateArray().Where(s => s.GetProperty("map").GetInt32() == 1))
                foreach (bool old in new[] { false, true })
                {
                    string how = scene.GetProperty("how").GetString()!; if (old && how != "chest-order") continue;
                    using var b = WarBattle(1, 0, false); b.Rules.OldBeaten = old; b.ImprovedAi = false; SkirmishMain.StartTweaks(b); for (int i = 0; i <= 300; i++) b.Advance(1 / 18.2);
                    var chest = b.SceneryObjects.First(a => a.Source.TemplateFile == "ARMY__03.DAT" && a.Source.TemplateIndex is 9 or 10 or 11); SoakDump.LayChest(b, how);
                    var rows = new List<string>(); string last = ""; int updates = scene.GetProperty("updates").GetInt32();
                    for (int i = 0; i < updates; i++) { b.Advance(1 / 18.2); string row = b.SceneryObjects.Contains(chest) ? $"{chest.Record[0x14]},{chest.Record[0x19]},{chest.Record[0x31]}" : "gone"; if (row != last) rows.Add($"{i}:{last = row}"); }
                    var native = scene.GetProperty("chest").EnumerateArray().Select(r => r.GetString()!).ToArray(); bool same = rows.SequenceEqual(native);
                    if (!old) Check(same, $"quest-chests, {how}: the chest goes as in the original ({string.Join(" ", rows)}; original {string.Join(" ", native)})");
                    else Check(!same && rows[^1].EndsWith("gone") && !b.Inventory.Contains((byte)6), $"quest-chests: by the rule before the version 26 the ordered swordsman destroys the chest with the crystal ({rows[^1]})");
                    if (!old) Check(b.Inventory.Contains((byte)6) && b.Diplomacy.AtWar(0, 6) == (how != "chest"), $"quest-chests, {how}: the crystal is the player's, {(how == "chest" ? "no war" : "the war")}");
                }
        }
        finally { MapAssets.Current = previous; }
    }

    private async Task QuestChestChecks()
    {
        if (System.Environment.GetEnvironmentVariable("QUEST") is null or "" or "x86") QuestChestOracleChecks();
        if (System.Environment.GetEnvironmentVariable("QUEST") == "x86") return;
        ChestQuest[] quests = [new("Руфин", 13, 1, 0, 9, 0x06, 0x21, 0x22, 0x23, 0x29), new("Ирвил", 15, 7, 1, 11, 0x0e, 0x52, 0x53, 0x54, 0x45), new("Онис", 14, 9, 2, 10, 0x0c, 0x41, 0x42, 0x43, 0x45)];
        string only = System.Environment.GetEnvironmentVariable("QUEST") ?? "";
        var previous = (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current);
        string root = ProjectSettings.GlobalizePath("user://checks/quest-chests-" + Guid.NewGuid().ToString("N")); System.IO.Directory.CreateDirectory(root);
        try
        {
            foreach (var quest in quests) foreach (bool war in new[] { false, true })
            {
                if (only != "" && quest.Map.ToString() != only) continue;
                string who = new[] { "Олег", "Игорь", "Эйрик" }[quest.Hero];
                GameSession.Slot = 9851; GameSession.HeroName = who; GameSession.HeroRecord = quest.Hero; GameSession.TestMode = false; GameSession.NewGame = true; GameSession.LoadPath = null; GameSession.StartMap = 0;
                var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); scene.ProcessMode = ProcessModeEnum.Disabled; scene.CampaignSavePath = System.IO.Path.Combine(root, $"{quest.Map}-{war}.sav");
                AddChild(scene); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                try { PlayChestQuest(scene, quest, war, $"{quest.Hermit}, {who}, {(war ? "the war" : "the peace")}"); }
                finally { RemoveChild(scene); scene.QueueFree(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
            }
        }
        finally
        {
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current) = previous;
            System.IO.Directory.Delete(root, true);
        }
    }

    private void PlayChestQuest(SkirmishMain scene, ChestQuest quest, bool war, string name)
    {
        var b = scene.Battle; var window = scene.Messages!; byte me = (byte)b.Rules.PlayerSlot; var hero = b.Hero;
        Check(me == quest.Hero && MapAssets.Current == quest.Map, $"{name}: the player is the participant {me} on the map {MapAssets.Current}");
        SkirmishActor Thing(int template) => b.SceneryObjects.First(o => o.Source.TemplateFile == "ARMY__03.DAT" && o.Source.TemplateIndex == template);
        var hermit = Thing(quest.Mage); var chest = Thing(quest.Chest); byte mage = hermit.Record[3];
        Check(chest.Record[3] == mage && chest.Record[0x31] == quest.Item, $"{name}: the chest with the thing {quest.Item:X} is the hermit's own");
        int updates = 0;
        void Run(int passes) { for (int i = 0; i < passes; i++) { int n = scene.RunClock(1 / SkirmishMain.TimerHz); if (n <= 0) continue; hero.Record[0x19] = 100; b.Advance(n / b.Rules.TicksPerSecond); updates += n; } }   // the leader is kept alive: the beasts of the way are not what is checked
        bool Until(Func<bool> done, int most) { for (int i = 0; i < most && !done(); i += 8) Run(8); return done(); }
        void Click(int x, int y) { foreach (uint buttons in new uint[] { 0, 1, 1, 0, 0 }) { scene.MessageMouse = (buttons, x, y); Run(8); } scene.MessageMouse = (0, 630, 470); }
        int At(byte[] w, int o) => ReadInt32LittleEndian(w.AsSpan(o));
        void ClickOn(byte[] w) => Click(At(w, 4) + ((w[0] & 0x3f) == 5 ? 26 : 6), At(w, 8) + ((w[0] & 0x3f) == 5 ? 26 : 6));
        bool Said(byte type) => Enumerable.Range(0, 8).Any(s => b.Diplomacy.Queue[mage, s] is { } m && m.Type == type && m.Other == me);
        byte[]? Popup(byte type) => window.Widgets().FirstOrDefault(w => (w[0] & 0x3f) == 9 && w[1] >= 0x14 && w[0x1c] == type);
        bool Answer(byte offer, byte answer)   // the popup, the window, the line
        {
            if (!Until(() => Popup(offer) != null, 4000)) return false;
            ClickOn(Popup(offer)!); var line = window.Widgets().FirstOrDefault(w => (w[0] & 0x3f) == 2 && w[1] == 5 && ReadUInt32LittleEndian(w.AsSpan(0xc)) == 0xed93 && w[0x1a] == answer);
            if (line == null) return false;
            ClickOn(line); return true;
        }
        scene.MessageMouse = (0, 630, 470); Run(120);

        // the way: the free cell beside the chest, by the order of a click on the ground
        var beside = new[] { new Vector2I(0, 1), new Vector2I(1, 0), new Vector2I(-1, 0), new Vector2I(0, -1), new Vector2I(1, 1), new Vector2I(-1, 1), new Vector2I(1, -1), new Vector2I(-1, -1) }.Select(d => chest.Cell + d).Where(c => b.CanStand(hero, c)).ToArray();
        Check(beside.Length > 0, $"{name}: a free cell beside the chest at {chest.Cell}"); if (beside.Length == 0) return;
        var from = hero.Cell; int start = updates; bool Near() => Math.Max(Math.Abs(hero.Cell.X - chest.Cell.X), Math.Abs(hero.Cell.Y - chest.Cell.Y)) <= 1;
        for (int tries = 0; tries < 12 && !Near(); tries++) { b.Move([hero.Id], beside[tries % beside.Length]); Until(Near, 24000); }
        int walked = updates - start; Check(Near(), $"{name}: the leader walks from {from} to the chest at {chest.Cell} ({walked} updates, he is at {hero.Cell})"); if (!Near()) return;

        start = updates;
        if (war)
        {
            Check(chest.Record[0x14] == 0 && !b.Diplomacy.AtWar(me, mage), $"{name}: the chest is whole and it is peace"); if (chest.Record[0x14] != 0) return;
            chest.Record[0x20] = 0xff; bool first = b.Attack([hero.Id], chest.Id); bool warned = !b.Diplomacy.AtWar(me, mage); bool second = b.Attack([hero.Id], chest.Id);
            Check(!first && warned && second && b.Diplomacy.AtWar(me, mage), $"{name}: the first click on the chest warns, the second one is the war");
            // the popup of 59h stands on the screen for a quarter of a minute and is not shown again: the player answers it at once
            Check(Answer(0x59, 0x5a) && Until(() => !b.Diplomacy.AtWar(me, mage), 2000), $"{name}: the hermit himself offers peace, 59h, and the answer 5Ah ends the war ({b.Diplomacy.Relations[me, mage]}/{b.Diplomacy.Relations[mage, me]})");
        }
        // beside the chest and idle he takes the thing himself; a wolf may draw him away, then the player sends him back
        bool Taken() => b.Inventory.Contains(quest.Item);
        for (int tries = 0; tries < 12 && !Until(Taken, 1200) && b.SceneryObjects.Contains(chest); tries++) if (!Near() || (hero.Record[0x14] & 7) == 0 && ReadUInt32LittleEndian(hero.Record.AsSpan(0x1c)) == 0) { b.Move([hero.Id], beside[tries % beside.Length]); Until(Near, 2400); }
        bool taken = Taken();
        Check(b.SceneryObjects.Contains(chest), $"{name}: the chest is not struck to pieces");
        Check(taken && chest.Record[0x31] == 0 && chest.Record[0x14] == 3, $"{name}: the chest is broken and the thing {quest.Item:X} is the player's ({updates - start} updates, the chest {chest.Record[0x14]}/{chest.Record[0x19]}, {string.Join(" ", b.Inventory.Where(i => i != 0).Select(i => i.ToString("X")))})");
        if (!taken) return;
        Check(!b.Diplomacy.AtWar(me, mage), $"{name}: no war with the hermit (relation {b.Diplomacy.Relations[me, mage]}/{b.Diplomacy.Relations[mage, me]})"); int took = updates - start;

        // the hermit: they must have met; at war he offers peace himself
        bool met = b.Diplomacy.Relations[mage, me] != 0;
        if (!met) { var cell = Enumerable.Range(-6, 13).SelectMany(y => Enumerable.Range(-6, 13).Select(x => hermit.Cell + new Vector2I(x, y))).Where(c => b.CanStand(hero, c)).OrderBy(c => c.DistanceSquaredTo(hermit.Cell)).Skip(8).First(); for (int tries = 0; tries < 6 && b.Diplomacy.Relations[mage, me] == 0; tries++) { b.Move([hero.Id], cell); Until(() => b.Diplomacy.Relations[mage, me] != 0, 24000); } }
        Check(b.Diplomacy.Relations[mage, me] != 0, $"{name}: the leader meets the hermit at {hermit.Cell} ({hero.Cell})");
        bool asked = Until(() => Said(quest.Have), 12000); Check(asked, $"{name}: he sees the thing with the player and asks for it, {quest.Have:X}h"); if (!asked) return;
        Check(!Allowed(), $"{name}: his land is still closed");
        Check(Answer(quest.Have, quest.Yes), $"{name}: the window has the answer {quest.Yes:X}h"); bool given = Until(() => b.SettlementItems(mage).Contains(quest.Item) && Allowed(), 2000);
        Check(given && !b.Inventory.Contains(quest.Item) && !b.Diplomacy.AtWar(me, mage), $"{name}: the thing goes to the hermit and he allows his land (+45 = {ReadUInt16LittleEndian(hermit.Record.AsSpan(0x45)):X})");
        bool next = Until(() => Said(quest.Next), 4000); Check(next, $"{name}: then he asks for the next thing, {quest.Next:X}h");
        if (given && next) GD.Print($"quest-chests: {name}: the way {walked} updates, the chest {took}, the hermit content");
        bool Allowed() => (ReadUInt16LittleEndian(hermit.Record.AsSpan(0x45)) & 1 << me) != 0;
    }
}
