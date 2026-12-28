using Godot;
using Northwind;
using Northwind.Remake;

public partial class TestRunner
{
    /// <summary>The bribery of the remake (docs/remake.md, «Подкуп»): the offer and its price, the life in hiding, the orders, coming over, the save, the window, the icon.</summary>
    private async System.Threading.Tasks.Task RemakeBribeChecks()
    {
        bool drawn = DisplayServer.GetName() != "headless"; if (drawn) RenderingServer.RenderLoopEnabled = false;
        async System.Threading.Tasks.Task Frames(int n) { for (int i = 0; i < n; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        await Frames(2); var director = RemakeDirector.Install(GetTree()); var game = GD.Load<PackedScene>("res://scenes/skirmish.tscn").Instantiate<SkirmishMain>(); AddChild(game);
        await Frames(3); var overlay = game.GetChildren().OfType<RemakeOverlay>().Single(); game.SetProcess(false);
        void Run(Skirmish w, double seconds) { for (int k = 0; k < seconds * 18.2; k++) w.Advance(1 / w.Rules.TicksPerSecond); }
        // The enemy's own army is taken away: only the men of the check are left, and the AI is quiet unless asked for.
        Skirmish Fresh(bool on = true, bool war = true, bool ai = false)
        {
            SkirmishMain.ExtraRules = x => { RemakeDirector.Rules(x); x.Bribes = on; x.PlayerStartBoost = 20; x.Fauna = false; x.AiLevel = 0; }; game.Restart(); var w = game.Battle; w.AiEnabled = ai; w.ImprovedAi = false; byte p = (byte)w.Rules.PlayerSlot, e = (byte)w.Rules.EnemySlot;
            if (war) { w.Diplomacy.Hostile[p] |= 1u << e; w.Diplomacy.Hostile[e] |= 1u << p; } w.Diplomacy.Relations[p, e] = w.Diplomacy.Relations[e, p] = 1; w.SetAiResources(e, new(5000, 5000, 5000, 20)); return w;
        }
        Vector2I Field(Skirmish w, int from = 14)
        {
            var home = w.PlayerCastle.Cell;
            for (int r = from; r < 70; r++) for (int y = -r; y <= r; y++) for (int x = -r; x <= r; x++)
            {
                if (Math.Max(Math.Abs(x), Math.Abs(y)) != r) continue; var c = home + new Vector2I(x, y);
                if (Enumerable.Range(-1, 18).All(k => Enumerable.Range(-5, 11).All(v => w.CanStand(w.Hero, c + new Vector2I(k, v)) && !w.InForestCell(c + new Vector2I(k, v))))) return c;
            }
            throw new InvalidOperationException("no field");
        }
        List<SkirmishActor> Troop(Skirmish w, Vector2I at, int militia, int knights = 0, int team = 1) => [.. Enumerable.Range(0, militia + knights).Select(k => w.SpawnForTest(k < militia ? 0 : 18, at + new Vector2I(k / 5 * 2, k % 5 * 2 - 4), team))];
        void Alone(Skirmish w, IEnumerable<SkirmishActor> keep) { var kept = keep.ToHashSet(); foreach (var a in w.ArmyOf(w.Rules.EnemySlot)) if (!kept.Contains(a)) a.Health = 0; Run(w, 3); }

        // ---- the offer ----
        var b = Fresh(); int me = b.Rules.PlayerSlot, he = b.Rules.EnemySlot; var field = Field(b); var troop = Troop(b, field, 8, 4); Alone(b, troop); int army = b.ArmyOf(he).Count; Check(army == 12, $"Twelve warriors, the leader and the workers are not for sale ({army})");
        var ten = b.OfferBribe(he, 10); var half = b.OfferBribe(he, 50); Check(ten.Men.Count == 2 && half.Men.Count == 6 && b.OfferBribe(he, 90).Men.Count == 6, "10 % of twelve are two, never more than a half");
        Check(ten.Men.SequenceEqual(half.Men.Take(2)) && half.Gold == half.Men.Sum(a => a.Index02 == 18 ? 300 : 150), $"The price is three times the hire ({half.Gold})");
        var kinds = new HashSet<string>(); for (int k = 0; k < 6; k++) { var w = b.OfferBribe(he, 50).Men; kinds.Add(string.Join(",", w.Select(a => a.Id).Order())); b.CountBribeForTest(he); } Check(kinds.Count > 2, "Chance chooses the men"); b = Fresh(); troop = Troop(b, field, 8, 4); Alone(b, troop);
        var man = b.OfferBribe(he, 10).Men[0]; int plain = b.BribePrice(man); man.Health = man.MaxHealth / 2 - 1; Check(b.BribePrice(man) == plain * 75 / 100, "The hurt one is cheaper"); man.Health = man.MaxHealth;
        b.SetAiResources(he, new(0, 0, 100, 0)); Check(b.CannotPay(he) && b.BribePrice(man) == plain * 2 / 3, "A people without gold too, but not below two prices of a recruit"); man.Health = man.MaxHealth / 2 - 1; Check(b.BribePrice(man) == plain * 2 / 3, "The discounts end there"); b.Rules.Balance = 0; Check(b.BribePrice(man) == plain * 35 / 100, "A match with the first numbers keeps them"); b.Rules.Balance = 1; man.Health = man.MaxHealth; b.SetAiResources(he, new(5000, 5000, 5000, 20));
        var guard = b.SpawnForTest(20, man.Cell + new Vector2I(3, 0), 1); Check(b.Watched(man) && b.BribePrice(man) == plain * 150 / 100, "Beside his leader he is dearer"); guard.Health = 0; Run(b, 1);
        Check(b.OfferBribe(me, 50).Men.Count == 0 && !b.Bribe(me, 50) && b.OfferBribe(99, 50).Men.Count == 0, "Nobody bribes his own people");
        b.Diplomacy.Relations[me, he] = b.Diplomacy.Relations[he, me] = 0; Check(!b.Bribe(he, 50), "Strangers cannot be bribed"); b.Diplomacy.Relations[me, he] = b.Diplomacy.Relations[he, me] = 1;
        b.SetResources(b.Resources with { Third = 100 }); Check(!b.Bribe(he, 50) && b.Resources.Third == 100 && !b.Turncoats.Any(), "No gold, no turncoats"); b.SetResources(b.Resources with { Third = 20000 });

        // ---- the bribe ----
        long lines = 0; b.Booked = l => { if (l.Slot == me) lines += l.Gold; }; half = b.OfferBribe(he, 50); uint wars = b.Diplomacy.Hostile[he]; var letters = Enumerable.Range(0, 8).Select(s => b.Diplomacy.Queue[he, s].Type).ToArray();
        Check(b.Bribe(he, 50) && b.Resources.Third == 20000 - half.Gold && lines == -half.Gold, "The gold is paid at once and stands in the books"); b.Booked = null;
        var spies = b.Turncoats.ToList(); Check(spies.Count == 6 && spies.TrueForAll(a => a.Record[3] == he && a.Team == 1) && b.ArmyOf(he).Count == 12, "Six are his in secret; their people counts twelve");
        Check(wars == b.Diplomacy.Hostile[he] && letters.SequenceEqual(Enumerable.Range(0, 8).Select(s => b.Diplomacy.Queue[he, s].Type)), "The leader is told nothing"); Check(b.OfferBribe(he, 10).Men.Count == 0 && !b.Bribe(he, 10), "A half is the end");

        // ---- in hiding: nobody strikes them, they strike none of the player ----
        var friend = b.SpawnForTest(18, spies[0].Cell + new Vector2I(1, 0), 0); var loyal = b.SpawnForTest(0, field + new Vector2I(15, 4), 1); foreach (var a in troop.Except(spies)) a.Health = 0; var tower = b.SpawnForTest(13, spies[0].Cell + new Vector2I(4, 4), 0); Run(b, 1);
        int before = spies.Sum(a => a.Health), mine = friend.Health; Run(b, 12); Check(spies.Sum(a => a.Health) == before && friend.Health == mine && b.Turncoats.Count() == 6, $"The knight and the tower stand among them in peace ({before} → {spies.Sum(a => a.Health)}, {mine} → {friend.Health})");
        Check(!b.Attackable(spies[0]) && !b.Attack([friend.Id], spies[0].Id), "He cannot be struck by an order"); var dark = spies[0]; int seen = b.FogMap[dark.Cell.Y * b.Map.Width + dark.Cell.X]; Check((seen & 1 << me) == 0, "The player sees what they see");
        var place = spies[0].Cell; b.Move([friend.Id], spies[1].Cell); Run(b, 3); Check(spies.TrueForAll(a => a.Alive), "Nobody is ridden down");

        // ---- the orders ----
        var there = field + new Vector2I(9, -4); Check(b.Move([spies[0].Id], there) == 1, "He takes the order to go"); Run(b, 14); Check(Math.Max(Math.Abs(spies[0].Cell.X - there.X), Math.Abs(spies[0].Cell.Y - there.Y)) <= 1 && spies[0].Turncoat, $"He goes there as an enemy ({spies[0].Cell} / {there})");
        var save = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "bribe", image: true)); Check(save.Turncoats.Select(a => a.Id).Order().SequenceEqual(spies.Select(a => a.Id).Order()) && save.BribesOf(he) == 1, "The image of the world keeps them"); save.Dispose();
        b.Stop([spies[0].Id]); Check(b.Attack(spies.Take(3).Select(a => a.Id), loyal.Id) && spies.TrueForAll(a => a.Turncoat), "The order to strike does not give them away"); double hidden = 0; while (spies.Take(3).All(a => a.Turncoat) && hidden < 30) { Run(b, .1); hidden += .1; }
        var open = spies.Take(3).First(a => !a.Turncoat); Check(open.Record[3] == me && open.Team == 0 && open.Surprise > 0 && Math.Max(Math.Abs(open.Cell.X - loyal.Cell.X), Math.Abs(open.Cell.Y - loyal.Cell.Y)) <= 2, $"He comes over beside his victim, after {hidden:0.0} s");
        Run(b, 14); Check(!loyal.Alive, "The victim falls");
        Run(b, 1); Check(!b.Turncoats.Any() && spies.TrueForAll(a => !a.Alive || a.Record[3] == me), "The last ones of a people come over by themselves"); Check(b.Move([open.Id], field) == 1 && b.FormSquad(spies.Where(a => a.Alive).Select(a => a.Id)).Squad != 0, "They are common men of the player now");

        // ---- the surprise ----
        b = Fresh(); field = Field(b); troop = Troop(b, field, 6); Alone(b, troop); b.SetResources(b.Resources with { Third = 20000 }); b.Bribe(he, 50); var one = b.Turncoats.First(); var victim = troop.First(a => !a.Turncoat); b.Attack([one.Id], victim.Id); for (int k = 0; k < 300 && one.Turncoat; k++) Run(b, .1);
        var others = troop.Where(a => !a.Turncoat && a != one && a != victim).ToList(); Run(b, 3.5); Check(others.TrueForAll(a => a.Target != one.Id), "The others do not strike back at once"); Run(b, 10); Check(!one.Alive || one.Health < one.MaxHealth || others.Exists(a => a.Target == one.Id) || !others.Exists(a => a.Alive), "but later they do");

        // ---- home ----
        b = Fresh(); var yard = b.PlayerCastle.Cell; var walker = b.SpawnForTest(0, yard + new Vector2I(0, b.PlayerCastle.Parameters[4] / 2 + 3), 1); var spots = new List<Vector2I>(); for (int r = 9; r < 13; r++) for (int y = -r; y <= r; y++) for (int x = -r; x <= r; x++) { var c = yard + new Vector2I(x, y); if (Math.Max(Math.Abs(x), Math.Abs(y)) == r && spots.Count < 8 && spots.TrueForAll(o => (o - c).LengthSquared() > 3) && b.Inside(c) && b.CanStand(walker, c) && b.SearchPath(walker, c) is [.., var last] && last == c) spots.Add(c); } walker.Health = 0; troop = [.. spots.Select(c => b.SpawnForTest(0, c, 1))]; Alone(b, troop); b.SetResources(b.Resources with { Third = 20000 }); b.Bribe(he, 50); spies = [.. b.Turncoats]; b.Move(spies.Select(a => a.Id), b.PlayerCastle.Cell + new Vector2I(0, b.PlayerCastle.Parameters[4] / 2 + 3)); Run(b, 45);
        Check(spies.Count == 4 && spies.Count(a => a.Alive && a.Record[3] == me) == 4, $"At the castle of the player they are his openly ({string.Join(" ", spies.Select(a => $"{a.Cell} {a.Record[3]} {a.Health} {a.Goal} {a.Record[0x14]:X}"))}; castle {b.PlayerCastle.Cell})");

        // ---- peace: the attack asks for the war first ----
        b = Fresh(war: false); troop = Troop(b, Field(b), 6); Alone(b, troop); b.SetResources(b.Resources with { Third = 20000 }); b.Bribe(he, 50); one = b.Turncoats.First(); victim = troop.First(a => !a.Turncoat);
        Check(!b.Attack([one.Id], victim.Id) && !b.Diplomacy.AtWar(me, he) && b.Attack([one.Id], victim.Id) && b.Diplomacy.AtWar(me, he), "In peace the second order declares the war");

        // ---- the AI: the squads lose them, the wages do not; the journal repeats all of it ----
        b = Fresh(ai: true); b.SetResources(b.Resources with { Third = 60000 }); Run(b, 60); var own = b.ArmyOf(he); if (own.Count < 4) { Troop(b, Field(b), 8); own = b.ArmyOf(he); }
        Check(b.Bribe(he, 50), $"An army led by the AI ({own.Count})"); spies = [.. b.Turncoats]; var stood = spies.ToDictionary(a => a, a => a.Cell); Run(b, 40);
        Check(b.Turncoats.All(a => a.Record[0x1b] == 0 && Math.Max(Math.Abs(a.Cell.X - stood[a].X), Math.Abs(a.Cell.Y - stood[a].Y)) <= 3), $"The AI does not lead them ({b.Turncoats.Count()} of {spies.Count})");
        uint census = BitConverter.ToUInt32(b.AiBlockForTest(he), 0x19ed); Check(census >= b.ArmyOf(he).Count - 2 && census > b.ArmyOf(he).Count(a => !a.Turncoat), $"The census that sets the wages counts them ({census} of {b.ArmyOf(he).Count})");
        game.Battle.Move([spies[0].Id], spies[0].Cell + new Vector2I(4, 0)); Run(b, 5);

        // Only orders of the journal here: the war is declared, the army is the one the AI has hired.
        SkirmishMain.ExtraRules = x => { RemakeDirector.Rules(x); x.PlayerStartBoost = 20; x.AiStartBoost = 20; x.Fauna = false; }; game.Restart(); b = game.Battle; b.SendMessage(5, (byte)he, (byte)me); for (int k = 0; k < 40 && b.ArmyOf(he).Count < 3; k++) Run(b, 10);
        Check(b.Bribe(he, 50), $"The army the AI has hired by {b.WorldTime} ({b.ArmyOf(he).Count})"); Run(b, 5); one = b.Turncoats.First(); b.Move([one.Id], one.Cell + new Vector2I(3, 1)); Run(b, 5); if (b.ArmyOf(he).FirstOrDefault(a => !a.Turncoat) is { } prey) b.Attack([one.Id], prey.Id); Run(b, 8);
        var twin = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "bribe")); string State(Skirmish w) => string.Join(";", w.Actors.Where(a => a.Alive).Select(a => $"{a.Id} {a.Cell} {a.Health} {a.Record[3]} {a.Turncoat}")) + w.Resources + w.UpdatesRun; Check(State(twin) == State(b), "The journal repeats the bribe and the orders"); twin.Dispose();

        // The allies of the player pass his turncoats by (28.12): the relation 3 both ways, only with the switch.
        b = Fresh(); troop = Troop(b, Field(b), 6); Alone(b, troop); b.SetResources(b.Resources with { Third = 20000 }); b.Bribe(he, 50); one = b.Turncoats.First(); int third = Enumerable.Range(0, b.Diplomacy.Count).First(s => s != me && s != he);
        bool Sees(int owner) => (sbyte)b.SearchWorldForTest((byte)owner).Resolve(one.Id).Record[0x19] > 0; b.SetAlliesSpare(true); Check(Sees(third) && !Sees(me), "A stranger strikes him");
        b.Diplomacy.Relations[me, third] = b.Diplomacy.Relations[third, me] = 3; Check(!Sees(third), "An ally does not"); b.SetAlliesSpare(false); Check(Sees(third), "Without the switch as before"); b.SetAlliesSpare(true); twin = SkirmishMain.RestoreSkirmish(SkirmishSave.Capture(b, "bribe", image: true)); Check(twin.AlliesSpare, "The save keeps it"); twin.Dispose();

        b = Fresh(false); troop = Troop(b, Field(b), 8); Check(b.OfferBribe(he, 50).Men.Count == 0 && !b.Bribe(he, 50) && !b.Turncoats.Any(), "Without the rule nobody can be bribed");

        // ---- the window, the icon, the card ----
        b = Fresh(ai: true); field = Field(b); troop = Troop(b, field, 9, 5); Alone(b, troop); b.SetResources(b.Resources with { Third = 5000 }); foreach (var a in troop.Take(3)) a.Health = 3; for (int y = -12; y < 13; y++) for (int x = -14; x < 26; x++) if (b.Inside(field + new Vector2I(x, y))) b.FogMap[(field.Y + y) * b.Map.Width + field.X + x] &= (byte)~(1 << me);
        game.FocusWorld((Vector2)(field + new Vector2I(3, 1)) * 32); game.SetProcess(true); await Frames(3); var panel = overlay.Panel;
        overlay.OpenDiplomacy(); await ToSignal(GetTree().CreateTimer(.8), SceneTreeTimer.SignalName.Timeout); Check(panel.BribeOffered, $"The windows of the talks offer the bribe ({game.ReadyToPlay} {b.Paused} {game.Hud.MenuOpen} {game.CampaignMapOpen} {game.Messages?.Open} {overlay.WindowOpen} {overlay.Notice} {ReferenceEquals(b, game.Battle)})"); game.SetProcess(false); await RemakeShot("remake-bribe-talks"); game.SetProcess(true);
        panel.Press(panel.BribeButton.GetCenter(), MouseButton.Left); await ToSignal(GetTree().CreateTimer(.4), SceneTreeTimer.SignalName.Timeout); Check(overlay.BribeOpen && overlay.MapActive && game.TimeStopped, "The press opens the window, the talks close, the time stands"); game.SetProcess(false);
        int row = overlay.BribePeoples.IndexOf(he); panel.Press(panel.BribePeopleRect(row).GetCenter(), MouseButton.Left); panel.Press(panel.BribeShareRect(3).GetCenter(), MouseButton.Left); Check(overlay.BribePeople == he && overlay.BribeShare == 40, "The people and the share are chosen"); await RemakeShot("remake-bribe-window");
        int gold = (int)b.Gold; var offer = b.OfferBribe(he, 40); panel.Press(panel.PayRect.GetCenter(), MouseButton.Left); Check(!overlay.BribeOpen && b.Turncoats.Count() == offer.Men.Count && b.Gold == gold - offer.Gold, "The button pays");
        panel.Press(panel.TurncoatRect.GetCenter(), MouseButton.Left); Check(game.Selection.SetEquals(b.Turncoats.Select(a => a.Id)) && game.SelectedSquad == 0, "The icon selects them all"); await RemakeShot("remake-bribe-masks");
        game.FocusWorld(Vector2.Zero); panel.Press(panel.TurncoatRect.GetCenter(), MouseButton.Left); Check(b.Turncoats.Any(a => game.VisibleWorld().HasPoint(a.Position)), "The second press shows them");
        var card = panel.Commands.Card(); Check(card.Count == 4 && card.Select(c => c.Cell).Distinct().Count() == 4, "Four orders on the card"); Check(panel.Commands.PressKey("A", false) && game.PendingOrder == 3, "Attack waits for its target"); victim = b.ArmyOf(he).First(a => !a.Turncoat);
        Check(overlay.OrderAt((Vector2)(field + new Vector2I(-1, 5)) * 32, MouseButton.Left) && game.PendingOrder == 3, "The bare ground is no target for them"); game.CancelOrder(); Check(panel.Commands.PressKey("M", false) && game.PendingOrder == 2, "Going waits for its place"); game.CancelOrder();
        Check(panel.Commands.PressKey("R", false) && b.Turncoats.All(a => a.Goal != null) && panel.Commands.PressKey("S", false) && b.Turncoats.All(a => a.Goal == null), "Home, and stop"); overlay.ShowJournal(0); await RemakeShot("remake-bribe-journal"); panel.Press(panel.BribeEntry.GetCenter(), MouseButton.Left); Check(overlay.BribeOpen, "The journal has the same way in"); overlay.ShowBribe(false);
        game.SelectArmy(); Check(!game.Selection.Any(id => b.Find(id)!.Turncoat), "The key of the army leaves them out");
        director.QueueFree(); game.QueueFree(); await Frames(1); if (drawn) RenderingServer.RenderLoopEnabled = true;
    }
}
