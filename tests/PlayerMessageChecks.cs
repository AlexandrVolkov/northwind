using Godot;
using Northwind;
using System.Buffers.Binary;

public partial class TestRunner
{
    /// <summary>The windows of the messages in the running game (docs/diplomacy-ui.md): the popups on the world steps of F5CE, the choice of a line as an order of the journal, the end of the messages (EEBB),
    /// the capitulation (F09C, F154) and the message of the leader's death (44C0).</summary>
    private async System.Threading.Tasks.Task PlayerMessageChecks()
    {
        MessageExpiryChecks(); CapitulationChecks();
        var scene = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(scene);
        for (int i = 0; i < 3; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
        scene.SetProcess(false);
        var b = scene.Battle; var window = scene.Messages!; byte me = (byte)b.Rules.PlayerSlot;
        for (int t = 0; t < 40; t++) b.Advance(1 / 18.2);   // 1E87A: the strengths +19F1 the windows look at
        b.AiEnabled = false; for (int p = 0; p < b.Diplomacy.Count; p++) { for (int s = 0; s < 8; s++) b.Diplomacy.Queue[p, s].Type = 0xff; }
        window.Reset(me, (byte)b.Diplomacy.Count, b.MessageTime);
        int Popups() => window.Widgets().Count(w => (w[0] & 0x3f) == 9);
        void Run(int passes) { for (int i = 0; i < passes; i++) { int n = scene.RunClock(1 / SkirmishMain.TimerHz); if (n > 0) b.Advance(n / b.Rules.TicksPerSecond); } }
        void Put(byte type, byte from, int slot) => b.Diplomacy.Queue[from, slot] = new DiplomacyMessage { Type = type, Other = me, Time = b.MessageTime, Deadline = b.MessageTime + 512 };

        // F629 looks once in sixteen world steps and takes the messages with a time above the last look: one that is stamped after the look of the same step is lost for the screen
        uint want = 15; bool put = false;
        void Late() { if (!put && (b.MessageTime & 15) == want) { put = true; Put(2, 6, 0); } }
        b.MessageScan += Late;   // runs after the look of the scene
        int heard = scene.MessageSounds; Run(200); Check(put && Popups() == 1 && scene.MessageSounds == heard + 1, $"A message of an ordinary step appears at the next look with one sound ({Popups()}, {scene.MessageSounds - heard})");
        for (int i = 0; i < 400 && Popups() > 0; i++) Run(10);
        Check(Popups() == 0 && window.Widgets().Count() == 1, "The popup leaves after its time and only the button stays");
        b.Diplomacy.Queue[6, 0].Type = 0xff; want = 0; put = false;
        Run(200); Check(put && Popups() == 0, $"A message stamped after the look of its own step is never shown ({Popups()})");
        b.MessageScan -= Late; b.Diplomacy.Queue[6, 0].Type = 0xff;
        // four places 14h..17h: the fifth message of one look is lost
        for (byte k = 0; k < 5; k++) Put((byte)new[] { 2, 7, 0x0f, 0x13, 1 }[k], 6, k);
        Run(200); int shown = Popups(); Check(shown == 4, $"At most four popups at once ({shown})");
        for (int s = 0; s < 8; s++) b.Diplomacy.Queue[6, s].Type = 0xff;
        for (int i = 0; i < 400 && Popups() > 0; i++) Run(10);

        // the button, the portrait of the enemy, his portrait again, «Объявляю тебе войну»
        byte enemy = (byte)b.Rules.EnemySlot;
        b.Diplomacy.Relations[me, enemy] = b.Diplomacy.Relations[enemy, me] = 1; b.Diplomacy.Hostile[me] = b.Diplomacy.Hostile[enemy] = 0;
        void Click(int x, int y) { foreach (uint buttons in new uint[] { 0, 1, 1, 0, 0 }) { scene.MessageMouse = (buttons, x, y); Run(8); } }
        void ClickOn(byte[] w) => Click(BinaryPrimitives.ReadInt32LittleEndian(w.AsSpan(4)) + ((w[0] & 0x3f) == 5 ? 26 : 6), BinaryPrimitives.ReadInt32LittleEndian(w.AsSpan(8)) + ((w[0] & 0x3f) == 5 ? 26 : 6));
        byte[]? Portrait(byte mode, byte of) => window.Widgets().FirstOrDefault(w => (w[0] & 0x3f) == 5 && w[1] == mode && w[0x12] == 64 && w[0x15] == 195 + b.ParticipantRecord(of)[0xb8]);
        Click(500, 455); Check(window.Mode == 1 && Portrait(1, enemy) != null, $"«Дипломатия» shows the peoples the player knows (mode {window.Mode})");
        Check(scene.MessageTakesClick(new Vector2(100, 300)) && scene.Hud.Click(new Vector2(100, 300), MouseButton.Left), "The map does not get a click while a window is open");
        ClickOn(Portrait(1, enemy)!); Check(window.Mode == 2, $"The portrait opens the messages of the people (mode {window.Mode})");
        ClickOn(Portrait(2, enemy)!); Check(window.Mode == 3, $"The portrait again opens our offers (mode {window.Mode})");
        var line = window.Widgets().FirstOrDefault(w => (w[0] & 0x3f) == 2 && BinaryPrimitives.ReadUInt32LittleEndian(w.AsSpan(0xc)) == 0xed64 && w[0x1a] == 5);
        Check(line != null, "In peace the war can be declared");
        ClickOn(line!);
        Check(b.Diplomacy.AtWar(me, enemy) && b.Diplomacy.AtWar(enemy, me) && b.Journal.Count(e => e.Op == "Message") == 1 && !window.Open, $"The line declares the war once and closes the window (journal {b.Journal.Count(e => e.Op == "Message")}, open {window.Open})");
        // F057 of the war offers the peace back? The other way: an offer of the enemy is answered, ED93 clears it before the answer goes
        for (int s = 0; s < 8; s++) b.Diplomacy.Queue[enemy, s].Type = 0xff;
        scene.MessageMouse = (0, 630, 470); Run(40); Put(6, enemy, 0); Click(500, 455); ClickOn(Portrait(1, enemy)!);
        var offer = window.Widgets().FirstOrDefault(w => (w[0] & 0x3f) == 2 && w[1] == 2 && BinaryPrimitives.ReadUInt32LittleEndian(w.AsSpan(0xc)) == 0xecd8); Check(offer != null, "The offer of an alliance is among their messages");
        ClickOn(offer!); Check(window.Mode == 5, $"An offer with two answers opens them (mode {window.Mode})");
        ClickOn(window.Widgets().First(w => (w[0] & 0x3f) == 2 && BinaryPrimitives.ReadUInt32LittleEndian(w.AsSpan(0xc)) == 0xed93 && w[0x1a] == 7));
        var ops = b.Journal.Where(e => e.Op.StartsWith("Message")).Select(e => e.Op).ToArray();
        Check(ops.SequenceEqual(["Message", "MessageClear", "Message"]) && b.Diplomacy.Queue[enemy, 0].Type != 6 && !b.Diplomacy.AtWar(me, enemy) && b.Diplomacy.Relations[me, enemy] == 3,
            $"The answer clears the offer, makes the alliance ({string.Join(' ', ops)}, relation {b.Diplomacy.Relations[me, enemy]})");

        // «Обнаружен неизвестный народ!»: a click moves the view to the cell of the parameter and queues the type 95h with the people that was met (its number is in the bits 16..19), not with the player
        for (int p = 0; p < b.Diplomacy.Count; p++) for (int s = 0; s < 8; s++) b.Diplomacy.Queue[p, s].Type = 0xff;
        scene.MessageMouse = (0, 630, 470); for (int i = 0; i < 400 && Popups() > 0; i++) Run(10);
        b.Diplomacy.Queue[enemy, 0] = new DiplomacyMessage { Type = 3, Other = me, Time = b.MessageTime, Deadline = b.MessageTime + 2000, Parameter = ((uint)enemy << 16) | (60 << 8) | 50 }; Run(40);
        var from = scene.Camera.Position; ClickOn(window.Widgets().First(w => (w[0] & 0x3f) == 9));
        Check(Enumerable.Range(0, 8).Any(s => b.Diplomacy.Queue[enemy, s] is { Type: 0x95 } m && m.Other == me) && !Enumerable.Range(0, 8).Any(s => b.Diplomacy.Queue[me, s].Type == 0x95) && scene.Camera.Position != from,
            $"A click on the news of a people shows the place and answers from its queue (camera {from} → {scene.Camera.Position})");

        // the button with Esc: [1C35] = 1 closes
        scene.MessageMouse = (0, 630, 470); Run(10); Click(500, 455); bool opened = window.Open; scene.HeldKey = 1; Run(3); scene.HeldKey = 0; Check(opened && !window.Open, "Esc closes the window");

        // 44C0
        int old = Popups(); b.Hero.Health = 0; b.Hero.Record[0x19] = 0; var cell = b.Hero.Cell; Run(3);
        bool sent = Enumerable.Range(0, 8).Any(s => b.Diplomacy.Queue[me, s] is { Type: 0x0e } m && m.Other == me);
        bool looked = b.ViewRequest == cell || b.ViewRequest == null; Run(120);
        Check(sent && looked && (Popups() > old || b.Outcome != ""), $"The death of the leader sends «Главный герой погиб!» to the player's own queue and it appears ({sent}, {old} → {Popups()})");
        for (int i = 0; i < 300 && b.Outcome == ""; i++) Run(10);
        Check(b.Outcome.StartsWith("Поражение"), $"and the battle is lost ({b.Outcome})");
        // the windows are a view: a game played with them open and clicked is the game its journal gives without them, and a load shows none of the old messages
        scene.Restart(); b = scene.Battle; for (int t = 0; t < 40; t++) b.Advance(1 / 18.2); b.SendMessage(5, enemy, me);
        scene.MessageMouse = (0, 630, 470); Run(300); Click(500, 455); bool seen = window.Open; if (Portrait(1, enemy) is { } face) { ClickOn(face); ClickOn(Portrait(2, enemy)!); }
        if (window.Widgets().FirstOrDefault(w => (w[0] & 0x3f) == 2 && BinaryPrimitives.ReadUInt32LittleEndian(w.AsSpan(0xc)) == 0xed64) is { } any) ClickOn(any);
        Click(500, 455); Run(700); scene.SaveGame(); string live = MessageState(b); scene.LoadGame();
        Check(scene.Battle != b && MessageState(scene.Battle) == live, "The save of a game played with the windows gives the same world");
        Check(seen && Popups() == 0 && window.Widgets().Count() == 1, $"The load starts with the button only ({window.Widgets().Count()})");
        scene.QueueFree();
        MessageReplayChecks();
    }

    private static string MessageState(Skirmish b)
    {
        var text = new System.Text.StringBuilder($"{b.MessageTime} {b.Resources} ");
        for (int p = 0; p < b.Diplomacy.Count; p++)
        {
            text.Append(b.Diplomacy.Hostile[p]).Append(':').AppendJoin(',', Enumerable.Range(0, 16).Select(k => b.Diplomacy.Relations[p, k])).Append(':');
            for (int s = 0; s < 8; s++) { var m = b.Diplomacy.Queue[p, s]; if (m.Type != 0xff) text.Append($"{m.Type}/{m.Other}/{m.Time}/{m.Deadline}/{m.Parameter} "); }
        }
        foreach (var a in b.Actors) text.Append(Convert.ToHexString(a.Record));
        return text.ToString();
    }
    private void MessageReplayChecks()
    {
        List<ReplayEvent> journal; string played; int war;
        using (var b = CreateSkirmish())
        {
            b.Recording = true; byte enemy = (byte)b.Rules.EnemySlot;
            for (int t = 0; t < 90; t++) b.Advance(1 / 18.2);
            b.SendMessage(5, enemy, (byte)b.Rules.PlayerSlot); b.SendMessage(6, enemy, (byte)b.Rules.PlayerSlot); b.ClearMessage((byte)b.Rules.PlayerSlot, Enumerable.Range(0, 8).First(s => b.Diplomacy.Queue[b.Rules.PlayerSlot, s].Type == 6), 6);
            for (int t = 0; t < 120; t++) b.Advance(1 / 18.2);
            journal = [.. b.Journal]; played = MessageState(b); war = b.Diplomacy.AtWar(b.Rules.PlayerSlot, enemy) ? 1 : 0;
        }
        using var again = CreateSkirmish(); again.Replay(journal);
        Check(war == 1 && journal.Count(e => e.Op == "Message") == 2 && journal.Count(e => e.Op == "MessageClear") == 1 && MessageState(again) == played, "The lines taken in the windows are orders: the replay gives the same relations, queues and objects");
    }
    private void MessageExpiryChecks()
    {
        using var b = CreateSkirmish(); b.AiEnabled = false; byte me = (byte)b.Rules.PlayerSlot;
        b.Advance(1 / 18.2); uint start = b.MessageTime; Check(start == 2, $"[1CA9] counts the world steps, two in an update ({start})");
        b.Diplomacy.Queue[6, 0] = new DiplomacyMessage { Type = 2, Other = me, Time = start, Deadline = start + 47 }; b.Diplomacy.Queue[6, 1] = new DiplomacyMessage { Type = 7, Other = me, Time = start, Deadline = start + 4000 };
        uint gone = 0; for (int t = 0; t < 100 && gone == 0; t++) { b.Advance(1 / 18.2); if (b.Diplomacy.Queue[6, 0].Type == 0xff) gone = b.MessageTime; }
        Check(gone is 50 && b.Diplomacy.Queue[6, 1].Type == 7, $"EEBB takes a message out at the first step with ([1CA9] + 0Fh) & 1Fh = 0 after its time (49, seen at {gone})");
    }
    private void CapitulationChecks()
    {
        static uint Block(Skirmish b, int p, int at) => BinaryPrimitives.ReadUInt32LittleEndian(b.AiBlock(p)[at..]);
        using (var b = CreateSkirmish())
        {
            byte me = (byte)b.Rules.PlayerSlot, enemy = (byte)b.Rules.EnemySlot; b.Advance(1 / 18.2);
            b.Diplomacy.Hostile[me] |= 1u << enemy; b.Diplomacy.Hostile[enemy] |= 1u << me; b.Diplomacy.Relations[me, enemy] = b.Diplomacy.Relations[enemy, me] = 2;
            b.SendMessage(1, enemy, me);   // the player accepts: F09C
            Check(b.Diplomacy.Relations[enemy, me] == 4 && b.Diplomacy.Relations[me, enemy] == 5 && !b.Diplomacy.AtWar(me, enemy) && !b.Diplomacy.AtWar(enemy, me) && Block(b, enemy, 0x1a28) == uint.MaxValue,
                $"An accepted capitulation: the enemy pays (4), the player is his lord (5), the war is over ({b.Diplomacy.Relations[enemy, me]}, {b.Diplomacy.Relations[me, enemy]})");
            b.Advance(2 / 18.2); Check(Block(b, enemy, 0x1a28) == b.EnemyResources.Third, "The first turn takes nothing and remembers the purse of the vassal (23244)");
            // half of what he gets goes to the player, whose purse is not in his record in the port
            var r = b.EnemyResources; uint gold = b.Gold; b.EnemyResources = r with { Third = r.Third + 100 }; b.Advance(1 / 18.2);
            Check(b.Gold - gold is >= 50 and < 60, $"The vassal pays half of his gain to the player ({gold} → {b.Gold})");
            // the other way: the enemy accepts the capitulation of the player, who pays now
            b.SendMessage(1, me, enemy); b.Advance(1 / 18.2); gold = b.Gold; uint his = b.EnemyResources.Third; typeof(Skirmish).GetProperty("Gold")!.SetValue(b, gold + 100); b.Advance(1 / 18.2);
            Check(b.Diplomacy.Relations[me, enemy] == 4 && b.Gold == gold + 50 && b.EnemyResources.Third >= his + 50, $"A player who has capitulated pays half of his gain ({gold} → {b.Gold}, {his} → {b.EnemyResources.Third})");
        }
        using (var b = CreateSkirmish())
        {
            byte me = (byte)b.Rules.PlayerSlot, enemy = (byte)b.Rules.EnemySlot; b.Advance(1 / 18.2);
            var before = b.Resources; int own = b.Actors.Count(a => a.Alive && a.Record[3] == me);
            b.SendMessage(0, enemy, me);
            Check(b.Resources == before && b.Actors.Count(a => a.Alive && a.Record[3] == me) == own, "A capitulation before a people with buildings only waits for the answer");
            byte bare = 1;   // a people of the scenario without an object ([+CB] = 0) and not out of the game; the mages are (+5 = 1) and never take a capitulation
            b.SendMessage(0, 6, me); Check(b.Resources == before, "nor does it pass to a mage");
            var his = b.AiResources(bare); b.SendMessage(0, bare, me);
            Check(b.Resources == new ResourceQuad(0, 0, 0, 0) && b.AiResources(bare) == his && b.Actors.Count(a => a.Alive && a.Record[3] == me) < own && b.Diplomacy.Relations[me, 0] == 0,
                $"before one without a territory ([+CB] = 0) the objects pass at once and the purse is lost (F181: {his} → {b.AiResources(bare)}; {own} → {b.Actors.Count(a => a.Alive && a.Record[3] == me)} objects, gold {b.AiResources(bare).Third})");
            Check(b.Hero.Alive && b.Actors.All(a => !a.Alive || a.Record[3] != me || a == b.Hero), "only the leader stays (class 0Fh of his template: DAT +40 = 200F00h)");
        }
    }
}
