using Godot;
namespace Northwind;

/// <summary>The dying men run home (NOT the original's, chosen by the user, 27.12; <see cref="SkirmishRules.WoundedHome"/>, off in the port). In the original a man with 2 points of health and less runs to a random cell, loses a point with
/// the chance 1/32 in every update and never gets one back. Here a man of the player runs to the nearest castle of his side instead, does not bleed on the way, and rests beside it until the usual healing goes on.
/// Without a castle on the map all is as in the original. The random bytes are drawn as before.</summary>
public sealed partial class Skirmish
{
    /// <summary>The health at which a man runs (90E9), the health from which the original's quarter heals him again.</summary>
    private const int DyingAt = 2, HealsFrom = 4;
    /// <summary>Updates for a point of health beside the castle.</summary>
    private const int RestUpdates = 64;
    /// <summary>The castle to which the dying man runs; null: the rules of the original.</summary>
    private SkirmishActor? RefugeOf(SkirmishActor actor)
    {
        if (!Rules.WoundedHome || actor.Team != 0 || actor.Structure || (sbyte)actor.Record[0x19] is <= 0 or >= HealsFrom || (actor.Parameters[0x40] & 0x10) != 0) return null;
        if (FastTick)   // G196
        {
            SkirmishActor? best = null;
            float bestDist = float.MaxValue;
            var structs = StaticStructures();
            for (int i = 0; i < structs.Count; i++)
            {
                var a = structs[i];
                if (a is not { Team: 0, Standing: true, ConstructionRemaining: <= 0 } || a.Source.TemplateName != "Замок") continue;
                float d = a.Position.DistanceSquaredTo(actor.Position);
                if (best == null || d < bestDist || (d == bestDist && a.Id < best.Id)) { best = a; bestDist = d; }
            }
            return best;
        }
        return Actors.Where(a => a is { Team: 0, Standing: true, ConstructionRemaining: <= 0 } && a.Source.TemplateName == "Замок").OrderBy(a => a.Position.DistanceSquaredTo(actor.Position)).ThenBy(a => a.Id).FirstOrDefault();
    }
    /// <summary>He stops two cells from the castle and mends within six: others may push him about.</summary>
    private bool AtRefuge(SkirmishActor actor, SkirmishActor castle, int cells) => Bounds(castle).Grow(cells * 32 + 16).HasPoint(actor.Position);
    /// <summary>After 90E9: the random cell of 8E0E becomes the cell before the castle.</summary>
    private void RunHome(SkirmishActor actor, SkirmishActor castle)
    {
        if ((sbyte)actor.Record[0x19] <= 0) return;
        if (AtRefuge(actor, castle, 6) && ((_globalTick + actor.Id) & (RestUpdates - 1)) == 0) actor.Record[0x19]++;
        if ((sbyte)actor.Record[0x19] > DyingAt || (actor.Record[0x14] & 7) == 3 || (actor.Record[0x2d] & 15) == 4) return;   // nobody ran in 90E9 either
        if (AtRefuge(actor, castle, 2)) { actor.Record[0x22] = (byte)actor.Cell.X; actor.Record[0x23] = (byte)actor.Cell.Y; return; }
        actor.Record[0x22] = (byte)Math.Clamp(castle.Cell.X, 0, Map.Width - 1); actor.Record[0x23] = (byte)Math.Clamp(castle.Cell.Y + castle.Parameters[4] / 2 + 2, 0, Map.Height - 1);
    }
}

/// <summary>What the settlement may do while its leader is on other maps.</summary>
public enum AbsenceOrder { AsOriginal, DefendOnly, SpendNothing }

public sealed partial class Skirmish
{
    /// <summary>The order of the player for the time he is away (NOT the original's, chosen by the user, 27.12): the port never gives one, and the settlement is led by the character 1 (<see cref="BeginAbsence"/>).</summary>
    [field: ImageDefault] public AbsenceOrder Absence { get; private set; }
    public void SetAbsence(AbsenceOrder order) { if (Absence == order) return; LogOrder("Absence", null, (int)order); Absence = order; }
    /// <summary>The bits of the character that the order takes away: the plans of war with the new buildings (+1A27) and the research (+1A34); then also the economy (+19FF), the orders of men and buildings (+1A15) and the repairs (+1A14).</summary>
    private void KeepOrders(byte[] block)
    {
        if (Absence == AbsenceOrder.AsOriginal) return;
        block[0x1a27] = (byte)(block[0x1a27] & ~1); block[0x1a34] = 0;
        if (Absence == AbsenceOrder.SpendNothing) { block[0x19ff] = 0; block[0x1a15] = 0; block[0x1a14] = 0; }
    }
    /// <summary>How many of these men, one after another, the record (place, 0x22) of the file of the campaign still takes (103EC: 2000h bytes for a side, 100h of them kept for the leader).</summary>
    public int RoomFor(IEnumerable<SkirmishActor> men, byte placeX, byte placeY)
    {
        int used = (int)WaitingBytes(placeX, placeY), count = 0;   // 103EC counts what is there twice: the bytes with the new man against the room that is left
        foreach (var man in men) { int size = man.Parameters[0]; if (used + size > 0x2000 - used - 0x100) break; used += size; count++; }
        return count;
    }
    private uint WaitingBytes(byte placeX, byte placeY)
    {
        if (CampaignFile == null || !System.IO.File.Exists(CampaignFile)) return 0;
        var dos = new FileSaveDos(CampaignFile);
        try
        {
            var ds = new byte[0x8000]; var box = new OriginalSaveContainer(ds, dos); box.Find((uint)placeY << 24 | (uint)placeX << 16 | 0x22); if (box.Cf) return 0;
            const uint At = 0x3000; box.SeekIn(0xf50); box.Read(0x40, At); box.Finish(); return BitConverter.ToUInt32(ds, (int)At + 4 * Rules.PlayerSlot);
        }
        finally { dos.Close(); }
    }
}
