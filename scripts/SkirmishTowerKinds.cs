using System.Buffers.Binary;
using Godot;
namespace Northwind;

/// <summary>What stands on a tower of the remake. The plain tower is the original's.</summary>
public enum TowerKind : byte { Plain, Catapult, Ballista, Scout }

/// <summary>The machine and scout towers (NOT the original's, asked for by the user, 26.12; <see cref="SkirmishRules.TowerKinds"/>, off in the port): a finished tower gets a catapult, a ballista or a scout on its top.
/// The machines throw the stone and the bolt of the original (<see cref="OriginalCatapultRules"/>) with the loading of the original, from the sight of the tower. The scout shoots nothing: what stands in the forest within
/// <see cref="ScoutRadius"/> cells of him is seen and can be shot at by every tower and unit of his people that reaches it.</summary>
public sealed partial class Skirmish
{
    public const int ScoutRadius = 12;
    /// <summary>Accuracy of the machines on a tower for 9A1B: that of an arrow. On wheels it is 1 (the catapult) and 0 (the ballista), where a stone thrown over 9 cells hardly ever hits.</summary>
    public const byte TowerAccuracy = 8;

    /// <summary>The template whose price is paid and whose picture stands on the tower: the catapult, the ballista, the archer.</summary>
    public static int TowerTop(TowerKind kind) => kind switch { TowerKind.Catapult => 16, TowerKind.Ballista => 26, TowerKind.Scout => 1, _ => -1 };
    /// <summary>Seconds the tower is rebuilt for; it does not shoot meanwhile.</summary>
    public static double TowerWorkSeconds(TowerKind kind) => kind == TowerKind.Scout ? 10 : 20;
    public bool IsPlainTower(SkirmishActor a) => a is { Index02: 13, Standing: true, ConstructionRemaining: <= 0, TowerKind: TowerKind.Plain, TowerNext: TowerKind.Plain };
    /// <summary>The machines have to be known to the people already, like for the factory.</summary>
    public bool KnowsTower(TowerKind kind, int participant) => kind is TowerKind.Scout || kind is TowerKind.Catapult or TowerKind.Ballista && OriginalTechRules.Available(TreeOf(participant), (byte)TowerTop(kind));

    /// <summary>The order of the player: rebuild his plain tower.</summary>
    public bool RebuildTower(SkirmishActor tower, TowerKind kind)
    {
        LogOrder("TowerKind", [tower.Id], (int)kind);
        if (Paused || Outcome != "" || tower.Team != 0 || !StartTowerWork(tower, kind)) return false;
        Log(kind == TowerKind.Scout ? "На башню поднимается разведчик." : kind == TowerKind.Catapult ? "На башню ставят катапульту." : "На башню ставят баллисту."); return true;
    }
    private bool StartTowerWork(SkirmishActor tower, TowerKind kind)
    {
        if (!Rules.TowerKinds || !IsPlainTower(tower) || !KnowsTower(kind, tower.Record[3])) return false;
        var template = TemplateOf(TowerTop(kind)); var payment = OriginalConstructionRules.TryDebitUpfront(Wallet(tower.Team), Price(template));
        if (!payment.Accepted) { if (tower.Team == 0) Log(MissingResources(template)); return false; }
        SetWallet(tower.Team, payment.Balances); tower.TowerNext = kind; tower.TowerWork = (int)(TowerWorkSeconds(kind) * Rules.TicksPerSecond); return true;
    }
    /// <summary>One update of a tower of another kind; false: the tower is the original's and shoots as it does.</summary>
    private bool StepTowerKind(SkirmishActor tower)
    {
        if (!Rules.TowerKinds || tower.TowerKind == TowerKind.Plain && tower.TowerNext == TowerKind.Plain) return false;
        if ((sbyte)tower.Record[0x19] <= (sbyte)tower.Parameters[0x46]) return true;
        if (tower.TowerNext != TowerKind.Plain)
        {
            if (--tower.TowerWork > 0) return true;
            tower.TowerKind = tower.TowerNext; tower.TowerNext = TowerKind.Plain; tower.TowerWork = 0; tower.Record[0x24] = 0;
            if (tower.TowerKind == TowerKind.Scout)
            { EnsureFog(); OriginalVisibilityRules.Reveal(FogMap, (byte)Map.Width, (byte)Map.Height, tower.Record[3], (uint)tower.Position.X, (uint)tower.Position.Y, ScoutRadius, 0); }
            if (tower.Team == 0) Log("Башня перестроена.");
            return true;
        }
        if (tower.TowerKind != TowerKind.Scout) { var machine = MachineTemplate(tower); OriginalTowerFire.Step(new SkirmishTowerWorld(this, tower, machine), tower.Record, machine); }
        return true;
    }
    /// <summary>The template of the tower with the weapon of the machine: the effect, the attack, the layers it reaches and the loading (DAT[70], [71], [74], [75]). The sight and the muzzles stay those of the tower.</summary>
    private byte[] MachineTemplate(SkirmishActor tower)
    {
        var machine = Convert.FromHexString(TemplateOf(TowerTop(tower.TowerKind)).RawRecordHex); var made = tower.Parameters.ToArray();
        foreach (int at in new[] { 0x70, 0x71, 0x74, 0x75 }) made[at] = machine[at];
        return made;
    }
    /// <summary>The stone or the bolt from the top of a tower: the effect of the original with a steadier aim.</summary>
    private void TowerShot(SkirmishActor tower, byte type, byte layer, uint x, uint y, uint targetX, uint targetY)
    {
        var shot = new byte[0x22]; shot[0] = type; shot[2] = tower.Record[3]; shot[5] = layer; uint w = (uint)(Map.Width * 32), h = (uint)(Map.Height * 32);
        BinaryPrimitives.WriteUInt32LittleEndian(shot.AsSpan(7), x); BinaryPrimitives.WriteUInt32LittleEndian(shot.AsSpan(0xc), y);
        var (tx, ty) = OriginalArrowRules.Scatter(tower.Record, targetX, targetY, TowerAccuracy, w, h, _terrainCatalog.NextRandomByte, _terrainCatalog.NextSecondaryByte);
        bool bolt = type == OriginalCatapultRules.Bolt; BinaryPrimitives.WriteUInt16LittleEndian(shot.AsSpan(3), (ushort)(bolt ? 0x226 : 0xbb));
        OriginalArrowRules.Velocity(shot, tx, ty, (byte)(bolt ? 12 : 9)); if (bolt) OriginalArrowRules.Direction(shot);
        tower.TowerFacing = OriginalTowerFire.Direction((uint)tower.Position.X, (uint)tower.Position.Y, targetX, targetY) & 7;
        EffectSound(shot, 6); Stones.Add(shot);
    }

    /// <summary>A scout tower of the people has this point in its sight: the forest hides nothing there from them.</summary>
    public bool Scouted(Vector2I cell, int participant)
    {
        if (!Rules.TowerKinds) return false;
        foreach (var a in Actors)
            if (a.TowerKind == TowerKind.Scout && a.Record[3] == participant && a.Standing && Math.Max(Math.Abs(a.Cell.X - cell.X), Math.Abs(a.Cell.Y - cell.Y)) <= ScoutRadius) return true;
        return false;
    }
}
