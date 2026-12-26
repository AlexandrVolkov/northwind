using Godot;
using Northwind;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using static System.Buffers.Binary.BinaryPrimitives;

/// <summary>The offers of the hermits played through the game's scene (docs/hermit-offers.md): the player makes war on the hermit and wounds him, or carries the blue crystal; the script of the hermit says the offer
/// itself, the window shows it, the mouse takes the answer. Then the masks +22 of his traps, the file of the campaign, the save and the neighbour map. The refusal leaves everything shut.
/// HERMIT=13 plays only the hermit of that template.</summary>
public partial class TestRunner
{
    private sealed record HermitOffer(string Name, int Template, int Map, int Hero, byte Offer, byte Yes, byte No, byte Thanks, int Trap, int Own, int Next, int There, byte Wound = 60);

    private async Task HermitOfferChecks()
    {
        HermitOffer[] offers =
        [
            new("Руфин", 13, 1, 0, 0x38, 0x39, 0x3a, 0x96, 12, 2, 2, 2), new("Онис", 14, 9, 2, 0x4f, 0x50, 0x51, 0x98, 5, 6, 6, 6), new("Мирон", 16, 4, 0, 0x4f, 0x50, 0x51, 0x97, 4, 2, 5, 2),
            new("Эфил", 20, 8, 1, 0x4f, 0x50, 0x51, 0x97, 7, 8, 5, 8), new("Магус", 17, 5, 0, 0x80, 0x81, 0x82, 0x94, 5, 0, 3, 4), new("Кочет", 21, 2, 1, 0x80, 0x81, 0x82, 0x90, 0, 0, 0, 33), new("Кочет без войска", 21, 2, 0, 0x80, 0x81, 0x82, 0x90, 0, 0, 0, 1),
            new("Руфин исчез", 13, 1, 0, 0x38, 0x39, 0x3a, 0x96, 12, 2, 2, 2, 40), new("Онис исчез", 14, 9, 2, 0x4f, 0x50, 0x51, 0x98, 5, 6, 6, 6, 40),
        ];
        string only = System.Environment.GetEnvironmentVariable("HERMIT") ?? "";
        var previous = (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current);
        string root = ProjectSettings.GlobalizePath("user://checks/hermit-offers-" + Guid.NewGuid().ToString("N")); System.IO.Directory.CreateDirectory(root);
        try
        {
            foreach (var offer in offers) foreach (bool yes in new[] { true, false })
            {
                if (!yes && (offer.Name == "Кочет без войска" || offer.Wound != 60)) continue;
                if (only != "" && offer.Template.ToString() != only) continue;
                string who = new[] { "Олег", "Игорь", "Эйрик" }[offer.Hero], name = $"{offer.Name}, {who}, {(yes ? "«да»" : "«нет»")}";
                GameSession.Slot = 9850; GameSession.HeroName = who; GameSession.HeroRecord = offer.Hero; GameSession.TestMode = false; GameSession.NewGame = true; GameSession.LoadPath = null; GameSession.StartMap = 0;
                string file = System.IO.Path.Combine(root, $"{offer.Template}-{yes}.sav");
                var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); scene.ProcessMode = ProcessModeEnum.Disabled; scene.CampaignSavePath = file;
                AddChild(scene); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                try { PlayOffer(scene, offer, yes, name); }
                finally { RemoveChild(scene); scene.QueueFree(); await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
            }
        }
        finally
        {
            (GameSession.Slot, GameSession.HeroName, GameSession.HeroRecord, GameSession.TestMode, GameSession.NewGame, GameSession.StartMap, GameSession.LoadPath, MapAssets.Current) = previous;
            System.IO.Directory.Delete(root, true);
        }
    }

    private void PlayOffer(SkirmishMain scene, HermitOffer offer, bool yes, string name)
    {
        static List<byte[]> Traps(Skirmish b, int template) => b.Pits.Concat(b.Rockfalls).Where(r => r[0] == 3 && r[0xe] == template).ToList();
        static uint Mask(byte[] r) => BitConverter.ToUInt32(r, 0x22);
        if (MapAssets.Current != offer.Map && !scene.TravelTo(offer.Map)) { Check(false, $"{name}: no way to the map {offer.Map} from {MapAssets.Current}"); return; }
        var b = scene.Battle; var window = scene.Messages!; byte me = (byte)b.Rules.PlayerSlot;
        Check(me == offer.Hero && MapAssets.Current == offer.Map, $"{name}: the player is the participant {me} on the map {MapAssets.Current}");
        var hermit = b.SceneryObjects.First(o => o.Source.TemplateFile == "ARMY__03.DAT" && o.Source.TemplateIndex == offer.Template); byte mage = hermit.Record[3];
        void Run(int passes, Action? before = null) { for (int i = 0; i < passes; i++) { before?.Invoke(); int n = scene.RunClock(1 / SkirmishMain.TimerHz); if (n > 0) b.Advance(n / b.Rules.TicksPerSecond); } }
        void Click(int x, int y) { foreach (uint buttons in new uint[] { 0, 1, 1, 0, 0 }) { scene.MessageMouse = (buttons, x, y); Run(8); } scene.MessageMouse = (0, 630, 470); }
        int At(byte[] w, int o) => ReadInt32LittleEndian(w.AsSpan(o));
        void ClickOn(byte[] w) => Click(At(w, 4) + ((w[0] & 0x3f) == 5 ? 26 : 6), At(w, 8) + ((w[0] & 0x3f) == 5 ? 26 : 6));
        DiplomacyMessage? Said(byte type) { for (int s = 0; s < 8; s++) if (b.Diplomacy.Queue[mage, s] is { } m && m.Type == type && m.Other == me) return m; return null; }
        string Queue() => string.Join(" ", Enumerable.Range(0, 8).Select(s => b.Diplomacy.Queue[mage, s]).Where(m => m.Type != 0xff).Select(m => $"{m.Type:X}→{m.Other}"));
        scene.MessageMouse = (0, 630, 470); Run(120);

        // the reason of the offer: a wounded hermit at war who sees the player's men, or the blue crystal in the player's hands
        bool war = offer.Offer != 0x80; uint now = b.MessageTime; var guards = new List<SkirmishActor>();
        if (war)
        {
            if (offer.Wound != 60) hermit.Record[0x19] = 100;   // Онис begins the map 9 with 60 (the scenario): he would ask at once
            b.SendMessage(5, mage, me); for (int k = 0; k < 2; k++) guards.Add(b.SpawnForTest(0, hermit.Cell + new Vector2I(3 + k, 2), 0));
            Run(8); Check(b.Diplomacy.AtWar(me, mage), $"{name}: the war is declared");
        }
        else { b.Diplomacy.Relations[me, mage] = b.Diplomacy.Relations[mage, me] = 1; b.Inventory[0] = 0x14; }
        // Кочет lures the nearest thirty away: around him a troop with two men to spare, the leader far off; or the leader alone (There - 1 men)
        if (offer.Template == 21)
        {
            int placed = 1;
            for (int ring = 2; ring < 12 && placed < offer.There; ring++) for (int y = -ring; y <= ring; y++) for (int x = -ring; x <= ring; x++)
                if (placed < offer.There && Math.Max(Math.Abs(x), Math.Abs(y)) == ring && hermit.Cell + new Vector2I(x, y) is var cell && b.CanStand(b.Hero, cell)) { b.SpawnForTest(0, cell, 0); placed++; }
        }
        var steps = new List<byte>();
        if (offer.Wound != 60) { Run(1500, () => { foreach (var g in guards.Append(b.Hero)) if (g.Alive) g.Record[0x19] = 100; if (hermit.Record[0x19] < 100) hermit.Record[0x19] = 100; }); for (int k = 0; k < 2; k++) guards.Add(b.SpawnForTest(0, hermit.Cell + new Vector2I(-3 - k, 3), 0)); hermit.Record[0x19] = offer.Wound; }   // one wound after a while of war: +31 is above 0Ah and he vanishes (1D13..1D49)
        for (int i = 0; i < 6000 && Said(offer.Offer) == null; i += 8)
        {
            Run(8, () => { foreach (var g in guards.Append(b.Hero)) if (g.Alive) g.Record[0x19] = 100; if (war && offer.Wound == 60 && hermit.Record[0x19] != 60 && hermit.Record[0x19] != 0x78) hermit.Record[0x19] = 60; });
            foreach (byte t in new byte[] { 0x92, 0x70 }) if (!steps.Contains(t) && Said(t) != null) steps.Add(t);
            if (war && hermit.Record[0x19] == 0x78) hermit.Record[0x19] = 60;
        }
        var said = Said(offer.Offer);
        Check(said != null, $"{name}: the hermit offers {offer.Offer:X}h by himself (health {hermit.Record[0x19]}, +32 {hermit.Record[0x32]:X}, relation {b.Diplomacy.Relations[mage, me]}, before it {string.Join(",", steps.Select(t => t.ToString("X")))}, queue {Queue()})");
        if (said == null) return;
        if (war) Check(steps.SequenceEqual(offer.Template is 16 or 20 ? new byte[] { 0x92, 0x70 } : []), $"{name}: before it he asks for peace {(offer.Template is 16 or 20 ? "with 92h and 70h" : "with nothing else")} ({string.Join(",", steps.Select(t => t.ToString("X")))})");
        if (offer.Wound != 60) { for (int i = 0; i < 100 && !Skirmish.IsHidden(hermit); i++) Run(8); Check(Skirmish.IsHidden(hermit), $"{name}: the wounded hermit vanishes (time {b.MessageTime}, health {hermit.Record[0x19]}, +31 {hermit.Record[0x31]}, +32 {hermit.Record[0x32]:X})"); }
        uint life = said.Value.Deadline == uint.MaxValue ? uint.MaxValue : said.Value.Deadline - said.Value.Time;
        Check(said.Value.Time >= now && said.Value.Time <= b.MessageTime && life == (war ? 2048u : uint.MaxValue), $"{name}: the offer is stamped by the clock of the messages ({said.Value.Time} of {b.MessageTime}, life {life})");

        var traps = Traps(b, offer.Trap); uint bit = 1u << me; uint[] shut = traps.Select(Mask).ToArray(); byte[] file = Campaign(); int men = b.Actors.Count(a => a.Alive && a.Record[3] == me), orders = b.Journal.Count;
        Check(traps.Count >= offer.Own && shut.All(m => (m & bit) != 0), $"{name}: the way is shut before the answer ({Masks(b, offer.Trap)})");
        // the popup of the offer, the window with its two lines, the line of the answer
        byte[]? Popup(byte type) => window.Widgets().FirstOrDefault(w => (w[0] & 0x3f) == 9 && w[1] >= 0x14 && w[0x1c] == type);
        for (int i = 0; i < 100 && Popup(offer.Offer) == null; i++) Run(8);
        Check(Popup(offer.Offer) != null, $"{name}: the screen shows the offer ({string.Join(" ", window.Widgets().Where(w => (w[0] & 0x3f) == 9).Select(w => w[0x1c].ToString("X")))})");
        if (Popup(offer.Offer) is not { } popup) return;
        ClickOn(popup);
        var lines = window.Widgets().Where(w => (w[0] & 0x3f) == 2 && w[1] == 5 && ReadUInt32LittleEndian(w.AsSpan(0xc)) == 0xed93).ToList();
        Check(window.Mode == 5 && lines.Select(w => w[0x1a]).SequenceEqual([offer.Yes, offer.No]), $"{name}: a click on it opens the two answers (mode {window.Mode}: {string.Join(" ", lines.Select(w => w[0x1a].ToString("X")))})");
        if (lines.Count != 2) return;
        // whom Кочет takes: thirty times the nearest of the chain, of equal distances the later one (C4BA)
        int Far(byte[] r) => Math.Max(Math.Abs(ReadInt32LittleEndian(r.AsSpan(4)) - ReadInt32LittleEndian(hermit.Record.AsSpan(4))), Math.Abs(ReadInt32LittleEndian(r.AsSpan(8)) - ReadInt32LittleEndian(hermit.Record.AsSpan(8))));
        var chain = b.ChainRecords(me).Where(r => b.Actors.Any(a => ReferenceEquals(a.Record, r) && a.Alive && !a.Structure)).ToList(); var chosen = chain.Select((r, i) => (r, i)).OrderBy(x => Far(x.r)).ThenByDescending(x => x.i).Take(30).Select(x => x.r).ToList();
        int tied = chosen.Count == 0 ? 0 : chain.Count(r => Far(r) == Far(chosen[^1]) && !chosen.Any(c => ReferenceEquals(c, r)));
        ClickOn(lines[yes ? 0 : 1]); byte answer = yes ? offer.Yes : offer.No;
        var ops = b.Journal.Skip(orders).Where(e => e.Op.StartsWith("Message")).ToArray();
        Check(!window.Open && ops.Select(e => e.Op).SequenceEqual(["MessageClear", "Message"]) && ops[1].Ints.SequenceEqual([answer, mage, me]) && Said(offer.Offer) == null,
            $"{name}: the line takes the offer away and answers {answer:X}h once ({string.Join(" ", ops.Select(e => $"{e.Op} {string.Join("/", e.Ints.Select(i => i.ToString("X")))}"))}, open {window.Open})");
        bool thanked = false; int left = men; for (int i = 0; i < 60; i++) { if (left == men) left = b.Actors.Count(a => a.Alive && a.Record[3] == me); Run(8, war && !yes ? () => { b.Hero.Record[0x19] = 100; hermit.Record[0x19] = 60; } : null); thanked |= Popup(offer.Thanks) != null; }

        var own = b.SettlementItems(me); var his = b.SettlementItems(mage); uint[] masks = traps.Select(Mask).ToArray();
        if (!yes)
        {
            Check(masks.SequenceEqual(shut) && !thanked && Said(offer.Offer) == null && Campaign().AsSpan().SequenceEqual(file), $"{name}: the refusal leaves the way shut and the file of the campaign as it was ({Masks(b, offer.Trap)}, {file.Length} → {Campaign().Length})");
            Check(war ? b.Diplomacy.AtWar(me, mage) : own.Contains((byte)0x14) && !his.Contains((byte)0x14), $"{name}: {(war ? "the war goes on" : "the crystal stays with the player")}");
            return;
        }
        Check(thanked, $"{name}: the screen shows the thanks {offer.Thanks:X}h");
        if (war) Check(!b.Diplomacy.AtWar(me, mage) && b.Diplomacy.Relations[me, mage] == 1 && b.Diplomacy.Relations[mage, me] == 1, $"{name}: the war is over ({b.Diplomacy.Relations[me, mage]}/{b.Diplomacy.Relations[mage, me]})");
        else Check(!own.Contains((byte)0x14) && his.Contains((byte)0x14), $"{name}: the crystal goes to the hermit");
        if (offer.Template == 17) Check(new byte[] { 0x1f, 0x20, 0x21 }.All(own.Contains), $"{name}: 94h gives the player the three spells 1Fh, 20h, 21h (F5AF: {string.Join(" ", own.Where(i => i != 0).Select(i => i.ToString("X")))})");
        if (offer.Wound != 60)
        {
            for (int i = 0; i < 6000 && Skirmish.IsHidden(hermit); i += 8) Run(8);
            Check(!Skirmish.IsHidden(hermit) && hermit.Alive && !b.Diplomacy.AtWar(me, mage), $"{name}: he comes back in peace (health {hermit.Record[0x19]}, +32 {hermit.Record[0x32]:X})");
        }
        Check(masks.Take(offer.Own).Select((m, i) => m == (shut[i] & ~bit)).All(same => same) && masks.Skip(offer.Own).SequenceEqual(shut.Skip(offer.Own)), $"{name}: {offer.Own} of {traps.Count} traps let the player pass, and nobody else ({Masks(b, offer.Trap)})");
        if (offer.Template == 21 && offer.There > 1)
        {
            var gone = b.Actors.Where(a => a.Alive && a.Source.TemplateFile == "ARMY__02.DAT" && a.Record[3] == mage).ToList();
            Check(men == offer.There && left == men - 30 && gone.Count <= 30 && gone.Count > 20 && b.Diplomacy.AtWar(me, mage) && b.Hero.Alive && b.Outcome == "", $"{name}: thirty men of the player go over to the hermit and it is war (90h: F057), the leader stays ({men} → {left}, {gone.Count} with him, the leader {Far(b.Hero.Record)} away)");
            Check(tied > 0 && chosen.Count == 30 && chosen.All(r => r[3] == mage), $"{name}: he takes the nearest, of equal distances the later of the chain ({chosen.Count(r => r[3] == mage)} of 30, {tied} left at the same distance)");
            string twin = ImageTwin(b, 60); Check(twin == "", $"{name}: the image after it goes on as the world ({twin})");
        }
        if (offer.Template == 21 && offer.There == 1)
        {   // the leader among the thirty: his old record is dead (D2A4) and 44C0 loses the battle, though he stands beside Кочет
            var leader = b.Actors.First(a => a.Hero && a.Alive && a.Record[3] == mage); bool told = Enumerable.Range(0, 8).Any(s => b.Diplomacy.Queue[me, s] is { Type: 0x0e } m && m.Other == me);
            uint goal = ReadUInt32LittleEndian(leader.Record.AsSpan(0x22)); int obeyed = b.Move([leader.Id], new Vector2I(60, 60)); Check(obeyed == 0 && b.Outcome == "" && ReadUInt32LittleEndian(leader.Record.AsSpan(0x22)) == goal, $"{name}: the player no longer commands him");
            for (int i = 0; i < 300 && b.Outcome == ""; i++) Run(8);
            Check(told && leader.Alive && b.Outcome.StartsWith("Поражение") && b.HasPlayer, $"{name}: the leader goes over to the hermit and the game is lost ({b.Outcome})");
            return;
        }
        if (offer.Next == 0) { Check(Campaign().AsSpan().SequenceEqual(file), $"{name}: nothing is sent to another map"); return; }
        Check(!Campaign().AsSpan().SequenceEqual(file), $"{name}: the switch goes into the file of the campaign ({file.Length} → {Campaign().Length} bytes)");

        // the save after the answer, its load and the neighbour map
        string live = MessageState(b); scene.SaveGame(System.IO.Path.Combine(System.IO.Path.GetDirectoryName(scene.CampaignSavePath)!, "offer.sav"), "Игра"); byte[] sent = Campaign();
        scene.LoadGame(System.IO.Path.Combine(System.IO.Path.GetDirectoryName(scene.CampaignSavePath)!, "offer.sav")); b = scene.Battle;
        Check(MessageState(b) == live && Campaign().AsSpan().SequenceEqual(sent), $"{name}: the save gives the same world and the same file ({sent.Length} → {Campaign().Length})");
        Check(scene.TravelTo(offer.Next), $"{name}: the leader goes to the map {offer.Next}"); b = scene.Battle; Run(80);
        var there = Traps(b, offer.Trap);
        Check(there.Count == offer.There && there.All(r => (Mask(r) & bit) == 0 && Mask(r) != 0), $"{name}: the traps of the map {offer.Next} let him pass too ({Masks(b, offer.Trap)})");
        Check(b.StandingSwitches.Count == (offer.Template == 17 ? 1 : 0), $"{name}: the second switch of Магус, and only his, stays on the map {offer.Next} ({b.StandingSwitches.Count})");

        byte[] Campaign() => System.IO.File.Exists(b.CampaignFile ?? "") ? System.IO.File.ReadAllBytes(b.CampaignFile!) : [];
        static string Masks(Skirmish b, int template) => string.Join(",", Traps(b, template).Select(r => Mask(r).ToString("X")));
    }
}
