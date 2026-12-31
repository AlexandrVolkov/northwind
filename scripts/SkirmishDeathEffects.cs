using System;
using System.Buffers.Binary;
using System.Collections.Generic;
using System.Linq;
namespace Northwind;

/// <summary>The effects a death leaves (B14, docs/death-effects.md): A4DF and 12D08 ask 9727 for the type DAT[53 + kind of the hit] of the army of the dead object, with the object as EBX of the script's AH = 0.
/// The corpses (161D, 102D) and the blood, the raven's and the bird's remains, the hermits' lightning storm (300B, 340F), their messages (2F75, 2FA7, 2FD9) and the stone walls that Фарих and Закир hold (319C, 31D0).</summary>
public sealed partial class Skirmish
{
    /// <summary>The corpses (type 1 of ARMY__01 and ARMY__02) and the blood (type 3 of the army 0) in the pool.</summary>
    public List<byte[]> Corpses => [.. Stones.Where(r => r[1] == 0 ? r[0] == OriginalCorpseRules.Blood : r[1] is 1 or 2 && r[0] == OriginalCorpseRules.Corpse)];

    /// <summary>The records of the pool that the deaths and the arrows leave and that have a picture (for the drawing).</summary>
    public IEnumerable<byte[]> DeathPictures => Stones.Where(r => _fx?.Kind(r[1], r[0]) is SkirmishEffects.CorpseKind or SkirmishEffects.SpentArrowKind or SkirmishEffects.BirdRemainsKind
        or SkirmishEffects.MageDeathKind + 1 or SkirmishEffects.MageDeathKind + 0xf or SkirmishEffects.MageDeathKind + 0x14);
    /// <summary>The object the striker fights during its blow (its [+1Ch], read by 10B3) and the one the blow has killed.</summary>
    private SkirmishActor? _blowTarget;
    private uint _blowVictim;
    /// <summary>n of the files ARMY__0n behind an army byte.</summary>
    private int FileNumber(byte army) => army < _armyFiles.Count && int.TryParse(_armyFiles[army].AsSpan(6, 2), out int n) ? n : army;
    /// <summary>The world of a script of a blow or a death: the spent arrows fly by the services of the rocks.</summary>
    private IObjectScriptWorld DeathWorldOf(byte[] r, byte[] parent)
        => r[1] == 0 && r[0] is 7 or 0x0f ? new RockfallWorld(this, r) { Rock = r, Step = _poolStep } : new DeathEffectWorld(this, r, parent) { Victim = _blowTarget };

    /// <summary>9727 for the type <paramref name="code"/> of the army byte of a dead object, the layer 0, the object on the stack (EBX).</summary>
    private void DeathEffect(SkirmishActor dead, byte army, byte code, uint x, uint y)
    {
        EffectRequests.Add((army, code, x, y)); if (EffectRequests.Count > 256) EffectRequests.RemoveAt(0);
        Fx.Request(army, code, 0, x, y, dead.Record, EffectParent(dead), 0, 0, 0);
    }

    /// <summary>12D08 (<see cref="OriginalUnitActions.F12D08"/>), the death of an object with DAT[40] bit 100000h (the birds and the ravens): it falls along its heading for 1Eh updates with the voice DAT[A7], leaves its
    /// remains and is taken off its chain (98DB).</summary>
    private void FallingDeath(SkirmishActor actor)
    {
        bool gone = false;
        var world = new SkirmishActionWorld(this, actor, actor.Record)
        {
            Effect9727 = g => DeathEffect(actor, g.Al, g.Bl, g.Ecx, g.Edx),
            Detach = () => gone = true,
            ObjectVoice = id => ObjectSound(actor, id),
        };
        var ds = world.Ds;
        BitConverter.TryWriteBytes(ds.AsSpan(0x1c49), world.ArmyTable(actor.Record[0]) + (uint)actor.Source.TemplateIndex * 0xab);
        BitConverter.TryWriteBytes(ds.AsSpan(0x18e6), (uint)Map.Width * 32); BitConverter.TryWriteBytes(ds.AsSpan(0x18ea), (uint)Map.Height * 32); ds[0x19ea] = _globalTick;
        OriginalUnitActions.F12D08(world, new ActionRegs { Esi = actor.Id }, actor.Record);
        if (gone) { actor.Dying = false; DetachFromPool(actor); }
    }

    /// <summary>The services of the effect scripts of ARMY__03 1..0Fh and 14h and of the strike 10B3: <paramref name="r"/> the record of the effect, <paramref name="parent"/> the object that made it (the dead mage).</summary>
    private sealed class DeathEffectWorld(Skirmish battle, byte[] r, byte[] parent) : StubObjectScriptWorld("death effect"), IFaunaRemainsWorld
    {
        private static uint U32(byte[] raw, int at) => BinaryPrimitives.ReadUInt32LittleEndian(raw.AsSpan(at));
        /// <summary>[ESI + 1Ch] of the strike 10B3 as the skirmish holds it: the object the striker fights.</summary>
        public SkirmishActor? Victim { get; init; }
        public override byte Random() => battle._terrainCatalog.NextRandomByte();
        public override byte Random2() => battle._terrainCatalog.NextSecondaryByte();
        public override byte Tick => battle.ScriptTick(battle._poolStep);
        public override uint MapWidthPx => (uint)battle.Map.Width * 32;
        public override uint MapHeightPx => (uint)battle.Map.Height * 32;
        public override void Sound35(uint id) => battle.EffectSound(r, (int)id);
        public override byte[]? FindObject(byte owner, byte army, byte template, byte skip) => battle.FindChainObject(owner, army, template, skip);
        /// <summary>FS:19 from 340F (the fire 93h of the lightning): the script leaves ECX = [EBP + 0Ch] of its own 9727, which is the return address of the call of 300B. A code address lies beyond the width of every map,
        /// so 9727 refuses the fire each time.</summary>
        public override void EffectAt(byte army, byte type, byte layer, uint x, uint y) { if (type != 0x93) No<int>($"effect {type:X2}"); }
        /// <summary>FS:19 from 300B: the lightning 14h with the random byte &amp; 7 on the stack (its picture).</summary>
        public override void EffectPushed(byte army, byte type, byte layer, uint x, uint y, uint pushed) => battle.Fx.Request(army, type, layer, x, y, r, 0, pushed, 0, 0);
        public override (bool Zf, byte Al, byte[] Object, uint Reference) ServiceA1()
        {
            var (found, terrain) = battle.StruckAt(r);
            return (found == null, terrain, found?.Record ?? new byte[0x40], found?.Id ?? 0);
        }
        public override uint FoundFlags => battle.StruckAt(r).Found is { } a ? U32(a.Parameters, 0x40) : 0;
        public (bool Zf, uint Flags) Lookup(byte[] record) => battle.StruckAt(record).Found is { } a ? (false, U32(a.Parameters, 0x40)) : (true, 0);
        /// <summary>FS:17B = D895 with AL = 0 for the dead mage (ESI): the nearest enemy within DAT[47].</summary>
        public override (bool Found, byte[]? Object) Scan17B(uint eax, uint ebx, uint ecx, uint edx, uint esi)
        {
            if (battle.Actors.FirstOrDefault(a => ReferenceEquals(a.Record, parent)) is not { } mage) return (false, null);
            var found = OriginalTargetRules.FindEnemy(mage.Id, mage.Record, mage.Parameters, (byte)eax != 0, new SearchWorld(battle, parent[3]));
            var target = battle.Find(found.Target); return (target != null, target?.Record);
        }
        /// <summary>FS:143 = EE38: the message into the queue of the speaker's participant.</summary>
        public override void Say143(byte message, byte participant, byte speakerOwner) 
        {   // not SendMessage: that is an order of the player and goes into the journal
            if (participant >= battle.Diplomacy.Count || speakerOwner >= battle.Diplomacy.Count) return;
            battle.Diplomacy.Time = battle.WorldTime; battle._diplomacyRules.Send(battle.Diplomacy, message, participant, speakerOwner, participant, 0);
        }
        /// <summary>FS:119 = BFC9 on the victim of the striker (10B3): AL the attack, AH the kind.</summary>
        public override (bool Zf, uint Flags) Service119(ushort ax)
        {
            if (Victim == null) return (true, 0);
            bool hit = OriginalCombatRules.Hit(Victim.Record, Victim.Parameters, battle.LegendEffectStrength((byte)ax), (byte)(ax >> 8), Random, battle.ExtendedReceiver); // C167
            return (!hit, U32(Victim.Parameters, 0x40));
        }
    }

    /// <summary>982B (FS:A1) at the point and the layer of an effect.</summary>
    private (SkirmishActor? Found, byte Terrain) StruckAt(byte[] r)
    {
        int plane = Occupancy.Width * Occupancy.Height;
        var found = OriginalCombatRules.FindStruck(BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(7)), BinaryPrimitives.ReadUInt32LittleEndian(r.AsSpan(0xc)), r[5], (byte)Map.Width, Map.Cells, _properties,
            (p, cell) => p * plane + cell < Occupancy.Cells.Length ? Occupancy.Cells[p * plane + cell] : 0, q => FindStanding(q) is { } a ? (a.Record, a.Parameters) : null);
        return (FindStanding(found.Reference), found.TerrainClass);
    }

    /// <summary>AH = 0 and 1 of the corpses 161D and 102D and of the blood 6C7 in the pool.</summary>
    private void RunCorpse(byte[] r, int ah, byte[] unit)
    {
        OriginalCorpseRules.Run(r, ah, unit, e => { var (found, terrain) = StruckAt(e); return (found != null && (BinaryPrimitives.ReadUInt32LittleEndian(found.Parameters.AsSpan(0x40)) & 2) != 0, terrain); },
            _terrainCatalog.NextRandomByte, (army, x, y) => Fx.Request(army, 0x80 | OriginalCorpseRules.Blood, 0, x, y, r, 0, 0, 0, 0));
    }
}
