using System.Buffers.Binary;
namespace Northwind;

/// <summary>The player's laboratory: the list of researchable items of his tree (A716: id, cost, text of the TRE record) and the ported research executor
/// <see cref="OriginalLabResearch"/> (CCCB), which pays from the third store, gold, every 256th update. The AI's laboratories pick an item at random; the player
/// chooses (docs/tech.md).</summary>
public sealed partial class Skirmish
{
    public sealed record ResearchRow(int Offset, byte Id, string Text, uint Cost);
    private Dictionary<int, string>? _techTexts;
    /// <summary>One pass of the screen «Вход» of the player's laboratory (<see cref="OriginalLabDialog.Pass"/>): the participant of the player is his wallet, its +24
    /// the free people that the staff slider BE5 hands to the laboratory (+22) and takes back. Returns false when the screen is left (5DA5).</summary>
    public bool LabScreenPass(OriginalLabDialog dialog, SkirmishActor lab, byte fs13d, uint buttons, ushort x, ushort y, ushort key)
    {
        byte staff = lab.Record[0x22], rate = lab.Record[0x23]; var participant = new byte[0xf5]; BinaryPrimitives.WriteUInt32LittleEndian(participant.AsSpan(0x24), FreePeople);
        bool open = dialog.Pass(lab.Record, (sbyte)lab.Parameters[0x46], participant, fs13d, buttons, x, y, key);
        uint free = BinaryPrimitives.ReadUInt32LittleEndian(participant.AsSpan(0x24));
        if (free != FreePeople) SetResources(Resources with { Fourth = free });
        if (lab.Record[0x22] != staff || lab.Record[0x23] != rate) LogOrder("LabScreen", [lab.Id], lab.Record[0x22], lab.Record[0x23]);
        return open;
    }
    /// <summary>The replay of the sliders of the screen «Вход»: the staff +22 and the rate +23 as they were left, the free people make up the difference (BE5).</summary>
    private void TakeLabScreen(SkirmishActor lab, byte staff, byte rate)
    {
        if (staff != lab.Record[0x22]) SetResources(Resources with { Fourth = unchecked(FreePeople + lab.Record[0x22] - staff) });
        lab.Record[0x22] = staff; lab.Record[0x23] = rate;
    }
    public static bool IsPlayerLab(SkirmishActor actor) => actor.Alive && actor.Team == 0 && actor.Structure && actor.Index02 == 12 && !actor.Smithy && actor.ConstructionRemaining <= 0;

    private string TechText(int offset)
    {
        _techTexts ??= GameData.Read<OriginalTechData>("res://data/original_tech.json").Armies[2].Records.Where(r => r.Text != null).ToDictionary(r => r.Offset, r => r.Text!);
        return _techTexts.GetValueOrDefault(offset, "Исследование");
    }

    /// <summary>The items the player's laboratory may research now (kind 0 records without unmet conditions).</summary>
    public IReadOnlyList<ResearchRow> ResearchRows()
    {
        var tree = TreeOf(Rules.PlayerSlot);
        return tree.Length == 0 ? [] : OriginalTechRules.Researchable(tree)
            .Select(at => new ResearchRow(at, tree[at + 1], TechText(at), BinaryPrimitives.ReadUInt32LittleEndian(tree.AsSpan(at + 7)))).ToList();
    }

    public enum ResearchStep { Done, Running, Open, Closed }
    /// <summary>What the player's laboratory may still learn, in the order of the tree of ARMY__02: the template that is opened, its state and the whole cost.</summary>
    public IReadOnlyList<(byte Id, ResearchStep Step, uint Cost)> ResearchTree(SkirmishActor lab)
    {
        var tree = TreeOf(Rules.PlayerSlot); var list = new List<(byte, ResearchStep, uint)>(); if (tree.Length == 0) return list;
        foreach (byte id in new byte[] { 16, 22, 26 })
        {
            int at = OriginalTechRules.Find(tree, 0, id); if (at < 0) { list.Add((id, ResearchStep.Done, 0)); continue; }
            if (LabLessons && !(lab.Record[0x15] != 0 && lab.Record[0x28] == id)) { list.Add((id, LabLessonStep(lab, tree, id), LabLessonGold)); continue; }   // 31.12
            list.Add((id, lab.Record[0x15] != 0 && lab.Record[0x28] == id ? ResearchStep.Running : tree[at + 2] == 0 ? ResearchStep.Open : ResearchStep.Closed, BinaryPrimitives.ReadUInt32LittleEndian(tree.AsSpan(at + 7))));
        }
        return list;
    }

    /// <summary>The running research of a laboratory: its item and the cost still to pay (record +28 and +24, flag +15).</summary>
    public (string Text, uint Remaining)? Researching(SkirmishActor lab)
    {
        if (lab.Record.Length < 0x29 || lab.Record[0x15] == 0) return null;
        var tree = TreeOf(Rules.PlayerSlot); int at = tree.Length == 0 ? -1 : OriginalTechRules.Find(tree, 0, lab.Record[0x28]);
        return (at >= 0 ? TechText(at) : "Исследование", BinaryPrimitives.ReadUInt32LittleEndian(lab.Record.AsSpan(0x24)));
    }

    /// <summary>The rest of a research the player has put aside, or its whole cost.</summary>
    public static uint StillToPay(SkirmishActor? lab, byte id, uint cost) => lab?.ResearchLeft?[id] is > 0 and var left ? left : cost;
    /// <summary>Not in the original (port's addition, kept for the old replays and the list of the panel): the player would pick the item. The original's laboratory picks a random item itself (CCCB) as
    /// soon as it is idle, so this only succeeds when the laboratory has nothing to research yet; the player's screen of the original sets the rate +23 and the staff +22 (not ported).</summary>
    public bool StartResearch(SkirmishActor lab, ResearchRow row)
    {
        LogOrder("Research", [lab.Id], row.Id);
        if (Paused || Outcome != "" || !IsPlayerLab(lab) || lab.Record[0x15] != 0 && (!Rules.ChooseResearch || lab.Record[0x28] == row.Id && !(QuickLab && lab.Record[0x23] < FullLabRate))) return false;
        if (QuickLab) lab.Record[0x23] = FullLabRate; if (lab.Record[0x15] != 0 && lab.Record[0x28] == row.Id) return true;   // the click on the running one only speeds it up
        if (lab.Record[0x15] != 0) (lab.ResearchLeft ??= new uint[256])[lab.Record[0x28]] = BinaryPrimitives.ReadUInt32LittleEndian(lab.Record.AsSpan(0x24));   // put aside
        lab.Record[0x28] = row.Id; BinaryPrimitives.WriteUInt32LittleEndian(lab.Record.AsSpan(0x24), StillToPay(lab, row.Id, row.Cost)); lab.Record[0x15] = 1;
        Log($"Исследование начато: {row.Text}.");
        return true;
    }

    /// <summary>The ends of the sliders of the screen «Вход»: the rate +23 and the staff +22 (docs/tech.md).</summary>
    public const byte FullLabRate = 10, MostLabStaff = 14;
    /// <summary>NOT in the original, never on in the port (docs/remake.md, a complaint of the user, 27.12): a research the player chooses goes on at the full rate of the slider of the original, short gold only slows it down,
    /// and his orders set the rate and the staff. An order of the journal and no rule of the battle, so that a mission begun before it gets it too.</summary>
    [field: ImageDefault] public bool QuickLab { get; private set; }
    public void TakeQuickLab() { if (QuickLab) return; LogOrder("QuickLab", null); QuickLab = true; }
    private bool LabHears(SkirmishActor lab) => QuickLab && !Paused && Outcome == "" && IsPlayerLab(lab);
    /// <summary>The slider of the rate as one order (<see cref="QuickLab"/>): the full rate, or the lowest one, which saves gold.</summary>
    public bool SetLabPace(SkirmishActor lab, bool full)
    {
        LogOrder("LabPace", [lab.Id], full ? 1 : 0); if (!LabHears(lab)) return false;
        lab.Record[0x23] = full ? FullLabRate : (byte)1; return true;
    }
    /// <summary>The slider of the staff as an order: free people go to the laboratory and come back; one always stays.</summary>
    public bool StaffLab(SkirmishActor lab, int change)
    {
        LogOrder("LabStaff", [lab.Id], change); if (!LabHears(lab)) return false;
        int had = lab.Record[0x22], now = Math.Min(Math.Clamp(had + change, 1, MostLabStaff), had + (int)Math.Min(FreePeople, MostLabStaff)); if (now == had) return false;
        lab.Record[0x22] = (byte)now; SetResources(Resources with { Fourth = (uint)(FreePeople + had - now) }); return true;
    }
    /// <summary>The gold a laboratory takes at one payment: 10 · the rate · the staff in the arithmetic of CCCB.</summary>
    public static uint LabPayment(SkirmishActor lab) => (ushort)((byte)(10 * lab.Record[0x23]) * lab.Record[0x22]);
    /// <summary>How long the laboratory needs for so much gold at its rate, with its staff and its levels; null when it takes nothing.</summary>
    public double? LabSeconds(SkirmishActor lab, uint left)
    {
        uint pay = LabPayment(lab); if (pay == 0) return null; double speed = Rules.Grades ? (int)(4 * WorkSpeed(lab)) / 4.0 : 1;
        return Math.Ceiling((double)left / pay) * 256 / speed / Rules.TicksPerSecond;
    }
}
