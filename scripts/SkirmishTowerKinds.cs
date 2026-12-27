using System.Buffers.Binary;
using Godot;
namespace Northwind;

/// <summary>What stands on a tower of the remake. The plain tower is the original's.</summary>
public enum TowerKind : byte { Plain, Catapult, Ballista, Scout }

/// <summary>The machine and scout towers (NOT the original's, asked for by the user, 26.12; <see cref="SkirmishRules.TowerKinds"/>, off in the port): a tower is built with a catapult, a ballista or a scout on its top.
/// The machines throw the stone and the bolt of the original (<see cref="OriginalCatapultRules"/>) with the loading of the original, from the sight of the tower. The scout shoots nothing: what stands in the forest within
/// <see cref="ScoutRadius"/> cells of him is seen and can be shot at by every tower and unit of his people that reaches it.</summary>
public sealed partial class Skirmish
{
    public const int ScoutRadius = 12;
    /// <summary>Accuracy of the machines on a tower for 9A1B: that of an arrow. On wheels it is 1 (the catapult) and 0 (the ballista), where a stone thrown over 9 cells hardly ever hits.</summary>
    public const byte TowerAccuracy = 8;

    /// <summary>The stone of a tower breaks up: the enemies in the cells around the place lose so much less their defence. <see cref="TowerStones"/> is its mark in <see cref="SkillShot.Power"/>.</summary>
    public const int TowerSplash = 5;
    private const int TowerStones = 0;
    /// <summary>The template of what stands on the top: the catapult, the ballista, the archer.</summary>
    public static int TowerTop(TowerKind kind) => kind switch { TowerKind.Catapult => 16, TowerKind.Ballista => 26, TowerKind.Scout => 1, _ => -1 };
    public static string TowerName(TowerKind kind) => kind switch { TowerKind.Catapult => "Башня с катапультой", TowerKind.Ballista => "Башня с баллистой", TowerKind.Scout => "Башня разведчика", _ => "Башня" };
    /// <summary>The base is the plain tower without its archer; a machine adds half of its price, the scout nothing. The people are those of the plain tower for all (the user's decision, 27.12).</summary>
    public ResourceQuad TowerPrice(TowerKind kind)
    {
        var tower = Price(TowerTemplate); if (kind == TowerKind.Plain) return tower;
        var archer = Price(TemplateOf(TowerTop(TowerKind.Scout))); var top = kind == TowerKind.Scout ? default : Price(TemplateOf(TowerTop(kind)));
        static uint Part(uint tower, uint archer, uint top) => tower - Math.Min(tower, archer) + top / 2;
        var whole = new ResourceQuad(Part(tower.First, archer.First, top.First), Part(tower.Second, archer.Second, top.Second), Part(tower.Third, archer.Third, top.Third), tower.Fourth);
        return kind == TowerKind.Scout && Rules.Balance > 0 ? new(whole.First / 2, whole.Second / 2, whole.Third / 2, whole.Fourth) : whole;   // it does not shoot
    }
    /// <summary>The people build it: the machines have to be known to them already, like for the factory.</summary>
    public bool KnowsTower(TowerKind kind, int participant) => Rules.TowerKinds && OriginalTechRules.Available(TreeOf(participant), 13)
        && (kind == TowerKind.Scout || kind is TowerKind.Catapult or TowerKind.Ballista && OriginalTechRules.Available(TreeOf(participant), (byte)TowerTop(kind)));

    /// <summary>The order of the player: a tower of this kind at the cell, like <see cref="BuildIndex"/>.</summary>
    public SkirmishActor? BuildTower(TowerKind kind, Vector2I cell)
    {
        LogOrder("BuildTower", null, (int)kind, cell.X, cell.Y);
        if (Paused || Outcome != "" || !PlayerCastle.Alive || !KnowsTower(kind, Rules.PlayerSlot)) return null;
        if (ProbeIndex(13, cell).Status != ConstructionPlacementStatus.Clear) { Log("Для постройки (башня) нужна свободная площадка рядом с замком."); return null; }
        var payment = OriginalConstructionRules.TryDebitUpfront(Resources, TowerPrice(kind)); if (!payment.Accepted) { Log(MissingResources(TowerPrice(kind))); return null; }
        Book(LedgerKind.Build, Rules.PlayerSlot, Resources, payment.Balances); SetResources(payment.Balances); var tower = PlaceIndex(13, cell); tower.TowerKind = kind; tower.TowerFacing = 4;
        Log($"{TowerName(kind)} строится."); return tower;
    }
    /// <summary>One update of a finished tower of another kind; false: the tower is the original's and shoots as it does.</summary>
    private bool StepTowerKind(SkirmishActor tower)
    {
        if (!Rules.TowerKinds || tower.TowerKind == TowerKind.Plain) return false;
        if ((sbyte)tower.Record[0x19] <= (sbyte)tower.Parameters[0x46]) return true;
        if (tower.TowerKind != TowerKind.Scout) { var machine = MachineTemplate(tower); LookWhenLoaded(tower, machine[0x75]); OriginalTowerFire.Step(new SkirmishTowerWorld(this, tower, machine), tower.Record, machine); }
        else if (((_globalTick + tower.Id) & 31) == 0)
        { EnsureFog(); OriginalVisibilityRules.Reveal(FogMap, (byte)Map.Width, (byte)Map.Height, tower.Record[3], (uint)tower.Position.X, (uint)tower.Position.Y, (byte)ScoutSight(tower), 0); }
        return true;
    }
    /// <summary>The template of the tower with the weapon of the machine: the effect, the attack, the layers it reaches and the loading (DAT[70], [71], [74], [75]). The sight and the muzzles stay those of the tower.</summary>
    private byte[] MachineTemplate(SkirmishActor tower)
    {
        var machine = Convert.FromHexString(TemplateOf(TowerTop(tower.TowerKind)).RawRecordHex); var made = tower.Parameters.ToArray();
        foreach (int at in new[] { 0x70, 0x71, 0x74, 0x75 }) made[at] = machine[at];
        if (tower.Grade > 0) made[0x75] = (byte)TowerLoading(tower.TowerKind, tower.Grade);
        return made;
    }
    /// <summary>The stone or the bolt from the top of a tower: the effect of the original with a steadier aim.</summary>
    private void TowerShot(SkirmishActor tower, byte type, byte layer, uint x, uint y, uint targetX, uint targetY)
    {
        var shot = ShotRecord(tower); shot[0] = type; shot[2] = tower.Record[3]; shot[5] = layer; uint w = (uint)(Map.Width * 32), h = (uint)(Map.Height * 32);
        BinaryPrimitives.WriteUInt32LittleEndian(shot.AsSpan(7), x); BinaryPrimitives.WriteUInt32LittleEndian(shot.AsSpan(0xc), y);
        var (tx, ty) = OriginalArrowRules.Scatter(SteadyTower(tower, AimOf(tower, TowerAccuracy), TowerAccuracy), targetX, targetY, TowerAccuracy, w, h, _terrainCatalog.NextRandomByte, _terrainCatalog.NextSecondaryByte);
        bool bolt = type == OriginalCatapultRules.Bolt; BinaryPrimitives.WriteUInt16LittleEndian(shot.AsSpan(3), (ushort)(bolt ? 0x226 : 0xbb));
        OriginalArrowRules.Velocity(shot, tx, ty, (byte)(bolt ? 12 : 9)); if (bolt) OriginalArrowRules.Direction(shot);
        tower.TowerFacing = OriginalTowerFire.Direction((uint)tower.Position.X, (uint)tower.Position.Y, targetX, targetY) & 7;
        if (!bolt && Rules.Balance > 0) Tag(shot, new() { Kind = SkillKind.Grapeshot, Power = TowerStones });
        EffectSound(shot, 6); Shot(shot); Stones.Add(shot);
    }

    /// <summary>A scout tower of the people has this point in its sight: the forest hides nothing there from them.</summary>
    public bool Scouted(Vector2I cell, int participant)
    {
        if (!Rules.TowerKinds) return false;
        foreach (var a in Actors)
            if (a.TowerKind == TowerKind.Scout && a.ConstructionRemaining <= 0 && a.Record[3] == participant && a.Standing && Math.Max(Math.Abs(a.Cell.X - cell.X), Math.Abs(a.Cell.Y - cell.Y)) <= ScoutSight(a)) return true;
        return false;
    }
}
