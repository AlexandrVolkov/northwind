using Godot;
namespace Northwind;

/// <summary>The animals of the first map (docs/fauna.md): the wolves and bears of the neutral slots 6 and 7 (ARMY__05) are units of team 4 at war with
/// every settlement. They have no walking frames (the original does not show them: they live in the forest, see <see cref="InForest"/>), so they are not drawn.
/// Off by default (<see cref="SkirmishRules.Fauna"/>): the animals roam with random numbers and would shift other scenarios.</summary>
public sealed partial class Skirmish
{
    public const string FaunaFile = "ARMY__05.DAT";
    private readonly List<SkirmishActor> _fauna = [];
    public IReadOnlyList<SkirmishActor> Animals => _fauna;
    public static bool IsAnimal(SkirmishActor actor) => actor.Source.TemplateFile == FaunaFile;
    /// <summary>The beasts are the last participant of the scenario (n − 1, character 6: docs/campaign-plan.md); map 5 has nine participants, so its beasts are in slot 8 (slot 7 is the mage Kevin). Slots 6 and 7 stay as before (adapter: the first map).</summary>
    private bool IsFaunaSlot(int slot) => slot is 6 or 7 || (_lastSlot > 7 && slot == _lastSlot);
    private int _lastSlot = 7;
    /// <summary>The slots whose ARMY__03 map objects (the pits, the ravens and their generators) the skirmish plays: the neutral slots and the slot of the horde (map 3: the multi-pits 31 and the generators 28 of
    /// Teymur's participant; its settlement loads only ARMY__01/02, see the loader of the actors).</summary>
    private bool IsMapObjectSlot(int slot) => IsFaunaSlot(slot) || Rules.HordeSlot >= 0 && slot == Rules.HordeSlot;
    /// <summary>The slots of the settlements the skirmish loads (the player, the enemy, the rival of the scenario). The loader 2EA0 of the original reads every slot's objects; the raven of Eirik (slot 2 of map 9) stands in such a slot.</summary>
    private bool IsSettlementSlot(int slot) => slot == Rules.PlayerSlot || slot == Rules.EnemySlot || ScenarioRival && slot == Rules.RivalSlot;

    private void InitializeFauna(ScenarioData scenario, TemplatesData templates)
    {
        if (!Rules.Fauna) return;
        foreach (var slot in scenario.Slots.Where(s => IsFaunaSlot(s.SlotIndex)))
            foreach (var obj in slot.Objects.Where(o => o.TemplateFile == FaunaFile && o.TemplateIndex is 2 or 3 or 4))
            {
                var template = templates.Armies[FaunaFile].Templates[obj.TemplateIndex];
                var parameters = Convert.FromHexString(template.RawRecordHex);
                var animal = new SkirmishActor { Source = obj, Template = template, Parameters = parameters, Record = Convert.FromHexString(obj.RawRecordHex),
                    Rules = SpecOf(FaunaFile, template, parameters), Team = 4 };
                animal.Route.Attach(_routes, animal.Record);
                Actors.Add(animal); _fauna.Add(animal);
            }
        // The beasts of the forest are the allies of the mage Rufin (slot 6): at peace with everyone until somebody declares war on him (see DeclareWarByOrder:
        // the war on slot 6 brings the war with slot 7 too). User, 23.11.
    }

    /// <summary>The development tree (TRE copy) of a settlement's participant.</summary>
    public byte[] DevelopmentTree(int slot) => TreeOf(slot);
    /// <summary>How often the animals' scripts reached A444 (test evidence).</summary>
    internal int FaunaVoiceCalls;
    /// <summary>The ids of the objects A444 was asked about (test evidence; cleared by the tests).</summary>
    internal readonly System.Collections.Generic.HashSet<uint> VoiceAsked = [];
    /// <summary>A444 (FS:129, <see cref="OriginalUnitActions.FA444"/>) for an animal in the state 0 of its script: a creature not below 3/4 of the health DAT[45] (signed) plays the object's own sound EFFECT (A416; 0 = none) when
    /// the low byte of (its pointer + the update counter [19EA]) has no bit of the mask (BL = FFh) and the random byte [19EB] has none of the high byte (BH = 7): about once in 2048 updates of an animal. The pointer is the
    /// place of the object in the pool (<see cref="SkirmishObjectPool"/>).</summary>
    internal bool FaunaVoice(SkirmishActor animal, uint effect, uint mask) { FaunaVoiceCalls++; return ObjectVoice(animal, effect, mask); }

    /// <summary>The body of A444 for any object of the skirmish (the animals' state 0, the idle stable 12DA and factory F02 through FS:129 of their scripts): see <see cref="FaunaVoice"/>.</summary>
    /// <summary>The low byte of [6AA] − the table of the army (A45B..A463), by the place of the army in the list of GAME.EPI (+0 of a record). Both blocks of DPMI begin on a page (measured in the running game, docs/voice-phase.md), so only the
    /// place of the DAT in the block of 3396 remains: 12 regions of 841h bytes, then DAT, WRK, 16 TRE, SPR and, with the sound on, FX of every army, and two bytes of the header of the DAT. One number per army for the whole campaign.</summary>
    internal static readonly byte[] VoiceWithSound = [0xf2, 0x4a, 0x7f, 0x0d, 0x39, 0, 0, 0], VoiceWithoutSound = [0xf2, 0x6b, 0x21, 0xef, 0x73, 0, 0, 0];
    /// <summary>The game with a sound card; the checks put the numbers of their x86 run, a journal before the version 19 zeros (<see cref="SkirmishRules.OldVoice"/>).</summary>
    internal readonly byte[] VoicePhase = new byte[8];
    internal bool ObjectVoice(SkirmishActor animal, uint effect, uint mask)
    {
        if (VoiceAsked.Count < 4096) VoiceAsked.Add(animal.Id);
        byte max = animal.Parameters[0x45]; sbyte threshold = (sbyte)(max - (max >> 2));
        if ((sbyte)animal.Record[0x19] < threshold) return false;
        // A45B..A463: ESI − [1C49] + [19EA]. The places in the pool and in the DAT are those of the original, the distance of the two DPMI blocks is <see cref="VoicePhase"/>.
        byte key = (byte)((animal.PoolRecord >= 0 ? animal.PoolRecord : (int)animal.Id) - animal.Source.TemplateIndex * 0xab + _globalTick + VoicePhase[animal.Record[0] & 7]);
        if ((mask & 0xff & key) != 0) return false;
        if ((((mask >> 8) & 0xff) & _terrainCatalog.NextRandomByte()) != 0) return false;
        if (effect == 0) return false;
        ObjectSound(animal, effect); return true;
    }

    /// <summary>ARMY__05.WRK 1D0..20B: a bear whose health is 0 at its own turn, not below, looks round itself (FS:17B = D895, everybody but its own participant is an enemy), and the participant of the one it finds gets the event 200 of the
    /// kind 3 (A6AE), «Находка медвежих жил». A blow that takes more than the bear had left gives nobody anything (docs/world-sounds.md).</summary>
    private void BearFell(SkirmishActor bear)
    {
        if (!IsAnimal(bear) || bear.Source.TemplateIndex != 3 || bear.Record[0x19] != 0) return;
        byte own = bear.Record[3]; if (own >= Diplomacy.Count) return;
        uint saved = Diplomacy.Hostile[own]; Diplomacy.Hostile[own] = ~(1u << own); uint target;
        try { target = OriginalTargetRules.FindEnemy(bear.Id, bear.Record, bear.Parameters, false, new SearchWorld(this, own)).Target; } finally { Diplomacy.Hostile[own] = saved; }
        if (target != 0 && Find(target) is { } found && TreeOf(found.Record[3]) is { Length: > 0 } tree) OriginalTechRules.Complete(tree, 3, 200);
    }

    /// <summary>The rule of the journals before the version 37. The death of a bear opens «Находка медвежих жил» (event 200, kind 3, A6AE) in the development tree of the settlement that stood nearest.</summary>
    private void AnimalDied(SkirmishActor animal)
    {
        if (animal.Source.TemplateIndex != 3) return;
        var owner = Actors.Where(a => a.Alive && !a.Structure && !IsAnimal(a) && Distance(animal.Position, a) < 6 * 32).OrderBy(a => Distance(animal.Position, a)).FirstOrDefault();
        if (owner == null) return;
        var tree = TreeOf(owner.Record[3]);
        if (tree.Length > 0) OriginalTechRules.Complete(tree, 3, 200);
    }
}
