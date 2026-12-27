using Godot;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void OriginalLabScreenChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/lab-screen.json");
        int passed = 0, total = 0, moved = 0; string first = "";
        foreach (var c in fixture.RootElement.GetProperty("cases").EnumerateArray())
        {
            total++;
            var lab = Convert.FromHexString(c.GetProperty("lab").GetString()!); var widget = Convert.FromHexString(c.GetProperty("widget").GetString()!); var part = Convert.FromHexString(c.GetProperty("part").GetString()!);
            var ds = new byte[0x2000]; BitConverter.GetBytes(c.GetProperty("ds1951").GetUInt32()).CopyTo(ds, 0x1951);
            var g = new ActionRegs { Esi = 0x400900 }; var kind = c.GetProperty("kind").GetString();
            var before = (byte[])widget.Clone();
            if (kind == "rate") OriginalLabScreen.RateSlider(ds, g, lab, widget);
            else if (kind == "staff") OriginalLabScreen.StaffSlider(ds, g, lab, widget, part);
            else OriginalLabScreen.Animation(c.GetProperty("fs13d").GetByte(), widget);
            if ((widget[0] & 0x80) != 0 && (before[0] & 0x80) == 0) moved++;
            var outHex = Convert.ToHexStringLower([.. lab, .. widget, .. part, .. ds.AsSpan(0x1946, 4).ToArray(), .. ds.AsSpan(0x1965, 4).ToArray(), .. BitConverter.GetBytes(kind == "animation" ? 0u : g.Eax)]);
            if (outHex == c.GetProperty("out").GetString()) passed++; else if (first == "") first = $"{total - 1} {kind}";
        }
        Check(total == 600 && passed == total && moved > 20, $"The laboratory screen widgets BBD/BE5/C2E answer as ARMY__02.WRK with BF55 on every x86 case ({passed}/{total}, sliders moved {moved}; first difference {first})");
        OriginalLabDialogChecks();
    }

    /// <summary>The sliders of the screen «Вход» are orders of the journal: the replay leads the laboratory, the free people and the gold the same way (J01 of docs/order-journal.md).</summary>
    private void LabJournalChecks()
    {
        Skirmish Fresh() { var b = CreateFundedSkirmish(); b.AiEnabled = false; b.LocalVictory = false; return b; }
        using var battle = Fresh(); battle.Recording = true; battle.QueueWorker(); var data = InterfaceData.Load().LabScreen!; var castle = battle.PlayerCastle.Cell;
        for (int i = 0; i < 3000 && !battle.Actors.Any(a => a.Team == 0 && a.Worker); i++) battle.Advance(SquadStep);
        var lab = (from r in Enumerable.Range(8, 10) from k in Enumerable.Range(0, 8) let at = castle + new Vector2I((int)Math.Round(r * Math.Cos(k * Math.PI / 4)), (int)Math.Round(r * Math.Sin(k * Math.PI / 4))) where battle.Inside(at) select battle.BuildIndex(12, at)).First(x => x != null)!;
        for (int i = 0; i < 12000 && lab.ConstructionRemaining > 0; i++) battle.Advance(SquadStep); Check(Skirmish.IsPlayerLab(lab), "A laboratory stands");
        var dialog = new OriginalLabDialog(Convert.FromHexString(data.BlockHex), 2); byte staff = lab.Record[0x22], rate = lab.Record[0x23]; uint free = battle.FreePeople;
        void Click(int k, bool upper)
        {
            var w = data.Widgets[k]; ushort x = (ushort)(w.X + w.Width / 2), y = (ushort)(w.Y + (upper ? 2 : w.Height - 2));
            foreach (uint buttons in new uint[] { 1, 0, 0 }) battle.LabScreenPass(dialog, lab, 0, buttons, x, y, 0);
        }
        int before = battle.Journal.Count(e => e.Op == "LabScreen"); for (int i = 0; i < 3; i++) { Click(1, true); battle.Advance(SquadStep); } Click(0, true); for (int i = 0; i < 700; i++) battle.Advance(SquadStep); Click(1, false); for (int i = 0; i < 300; i++) battle.Advance(SquadStep);
        Check(battle.Journal.Count(e => e.Op == "LabScreen") - before == 5 && lab.Record[0x22] == staff + 2 && lab.Record[0x23] == rate + 1, $"Every step of a slider is an order (staff {staff} → {lab.Record[0x22]}, rate {rate} → {lab.Record[0x23]}, free people {free} → {battle.FreePeople})");
        using var again = Fresh(); again.Replay([.. battle.Journal], [.. battle.SearchCuts]);
        Check(WorldFingerprint(again) == WorldFingerprint(battle) && again.Resources == battle.Resources, $"The replay gives the same world ({again.Resources} for {battle.Resources})");
        using var deaf = Fresh(); deaf.Replay([.. battle.Journal.Where(e => e.Op != "LabScreen")], [.. battle.SearchCuts]);
        Check(deaf.Resources != battle.Resources, "Without them it does not");
    }

    /// <summary>The screen «Вход» over the block 0B59 of ARMY__02.WRK (interface.json): a click (press, release) in the upper half of a slider steps it once on the pass
    /// after E08B saw the release (+3 = 9), in the lower half back; the staff takes the people from the participant +24; the animation steps on an odd FS:13D.</summary>
    private void OriginalLabDialogChecks()
    {
        var data = InterfaceData.Load().LabScreen!;
        var dialog = new OriginalLabDialog(Convert.FromHexString(data.BlockHex), 2);
        var lab = new byte[0x30]; lab[0x23] = 3; lab[0x22] = 2; lab[0x19] = 50; var part = new byte[0xf5]; part[0x24] = 5; sbyte floor = 10;
        bool P(byte fs13d, uint buttons, ushort x, ushort y, ushort key = 0) => dialog.Pass(lab, floor, part, fs13d, buttons, x, y, key);
        Check(dialog.Widgets.Length == 3 && dialog.Handlers.SequenceEqual(new uint[] { 0xbbd, 0xbe5, 0xc2e }) && dialog.Widgets.All(w => w[0x16] == 2),
            $"The block 0B59 gives the widgets BBD, BE5, C2E with the army of the laboratory in +16 ({string.Join(",", dialog.Handlers.Select(h => h.ToString("X")))})");
        void Click(int k, bool upper, byte fs13d = 0)
        {
            var w = data.Widgets[k]; ushort x = (ushort)(w.X + w.Width / 2), y = (ushort)(w.Y + (upper ? 2 : w.Height - 2));
            P(fs13d, 1, x, y); P(fs13d, 0, x, y); P(fs13d, 0, x, y);
        }
        P(0, 0, 0, 0);
        Check(lab[0x23] == 3 && lab[0x22] == 2 && part[0x24] == 5 && dialog.Frame(0) == 0x69d && dialog.Frame(1) == 0x6a6 && dialog.Frame(2) == 0x6b3,
            $"A pass without the mouse shows the rate 3 and the staff 2 (frames {dialog.Frame(0):X}, {dialog.Frame(1):X}, {dialog.Frame(2):X})");
        Click(0, true);
        Check(lab[0x23] == 4 && dialog.Frame(0) == 0x69e, $"A click in the upper half of the rate slider raises the rate by one (+23 {lab[0x23]}, frame {dialog.Frame(0):X})");
        Click(0, false);
        Check(lab[0x23] == 3, $"A click in its lower half lowers it again (+23 {lab[0x23]})");
        Click(1, true);
        Check(lab[0x22] == 3 && part[0x24] == 4 && dialog.Frame(1) == 0x6a7, $"The staff slider takes one person from the participant +24 (+22 {lab[0x22]}, +24 {part[0x24]}, frame {dialog.Frame(1):X})");
        var pressedOnly = (byte[])lab.Clone(); var w0 = data.Widgets[0];
        P(0, 1, (ushort)(w0.X + 4), (ushort)(w0.Y + 2)); P(0, 1, (ushort)(w0.X + 4), (ushort)(w0.Y + 2));
        Check(lab.SequenceEqual(pressedOnly), "A held button steps nothing until it is released");
        P(0, 0, 600, 400); P(0, 0, 600, 400);
        Check(lab.SequenceEqual(pressedOnly), "A release away from the slider steps nothing");
        int frame = dialog.Frame(2); P(1, 0, 0, 0); int odd = dialog.Frame(2); P(2, 0, 0, 0);
        Check(odd == frame + 1 && dialog.Frame(2) == odd, $"The animation steps on an odd FS:13D only ({frame:X} → {odd:X} → {dialog.Frame(2):X})");

        // 5DA5, the first callback: Esc ([1C35] = 1), the right button or the health +19 at +46 of the template or below leave the screen before the sliders run.
        var w1 = data.Widgets[0]; ushort ux = (ushort)(w1.X + w1.Width / 2), uy = (ushort)(w1.Y + 2); var before = (byte[])lab.Clone();
        bool pressed = P(0, 1, ux, uy), released = P(0, 0, ux, uy), escaped = P(0, 0, ux, uy, 1);
        Check(pressed && released && !escaped && lab.SequenceEqual(before), $"Esc leaves the screen before the rate slider steps on a release ({pressed}, {released}, {escaped}, +23 {lab[0x23]})");
        Check(P(0, 0, 0, 0, 0x4e) && !P(0, 2, 0, 0) && P(0, 0, 0, 0), "Another key stays, the right button leaves");
        lab[0x19] = 11; bool above = P(0, 0, 0, 0); lab[0x19] = 10; bool at = P(0, 0, 0, 0); lab[0x19] = 0xf0; bool negative = P(0, 0, 0, 0);
        Check(above && !at && !negative, $"The screen stays only while the health is above +46 of the template, signed ({above}, {at}, {negative})");
    }
}
