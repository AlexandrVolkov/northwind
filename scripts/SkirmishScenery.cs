using Godot;
namespace Northwind;

/// <summary>The decorations of the first map that are not animals, birds or traps (slots 6 and 7, docs/world.md): the jugs (ARMY__03 1, 30, 33; ARMY__00 29), the chests
/// (9, 10, 11, 29), the manuscripts (24..26) and the hermits (13 Rufin … 21 Kochet). They stand on the frame the scenario gives them and belong to a peaceful slot, so nobody attacks
/// them. Their WRK scripts (breaking, opening, giving items, phantoms) are not ported yet: only the picture.</summary>
public sealed partial class Skirmish
{
    private static readonly HashSet<(string, int)> SceneryTemplates =
        [("ARMY__03.DAT", 1), ("ARMY__03.DAT", 9), ("ARMY__03.DAT", 10), ("ARMY__03.DAT", 11), ("ARMY__03.DAT", 13), ("ARMY__03.DAT", 24), ("ARMY__03.DAT", 25),
         ("ARMY__03.DAT", 26), ("ARMY__03.DAT", 29), ("ARMY__03.DAT", 30), ("ARMY__03.DAT", 33), ("ARMY__00.DAT", 29), ("ARMY__03.DAT", 4), ("ARMY__03.DAT", 5), ("ARMY__03.DAT", 7), ("ARMY__03.DAT", 27),   // 4 the stone face, 5 the stone wall, 7 the living fir, 27 the dragon (their scripts run with the rockfalls, SkirmishRockfall)
        
         // the hermits of the other campaign maps (20.12): Onis 14, Irvil 15, Miron 16, Magus 17, Kevin 18, Garik 19, Efil 20, Kochet 21 — their ported scripts run in TickMages
         ("ARMY__03.DAT", 14), ("ARMY__03.DAT", 15), ("ARMY__03.DAT", 16), ("ARMY__03.DAT", 17), ("ARMY__03.DAT", 18), ("ARMY__03.DAT", 19), ("ARMY__03.DAT", 20), ("ARMY__03.DAT", 21)];
    private readonly List<SkirmishActor> _scenery = [];
    public IReadOnlyList<SkirmishActor> SceneryObjects => _scenery;
    /// <summary>DAT+40 &amp; 80000h: the sprite list of the original (1D227) leaves the object out.</summary>
    public static bool UndrawnTemplate(SkirmishActor actor) => actor.Parameters.Length >= 0x44 && (BitConverter.ToUInt32(actor.Parameters, 0x40) & 0x80000) != 0;
    /// <summary>A hermit (ARMY__03 13 Rufin … 21 Kochet): the only decorations that may be attacked.</summary>
    /// <summary>The dragon (ARMY__03 27, <see cref="OriginalObjectScripts.Dragon"/>): its own script lets it fall and go, the kill of the skirmish leaves it alone.</summary>
    public static bool IsDragon(SkirmishActor actor) => actor.Source.TemplateFile == "ARMY__03.DAT" && actor.Source.TemplateIndex == 27;
    /// <summary>1D227 leaves out an object with bit 80h of +17 (the hidden dragon; applied here to the dragon only).</summary>
    public static bool HiddenDragon(SkirmishActor actor) => IsDragon(actor) && (actor.Record[0x17] & 0x80) != 0;
    public static bool IsMage(SkirmishActor actor) => actor.Source.TemplateFile == "ARMY__03.DAT" && actor.Source.TemplateIndex is >= 13 and <= 21 or 0 or 22 or 23;

    private void InitializeScenery(ScenarioData scenario, TemplatesData templates)
    {
        if (!Rules.Fauna) return;
        // the first mage's figures of the horde's slot (Farih 22 and Zakir 23 of map 3, slot 4) belong to it: they fight with the horde
        foreach (var obj in scenario.Slots.Where(s => IsFaunaSlot(s.SlotIndex)).SelectMany(s => s.Objects).Where(o => SceneryTemplates.Contains((o.TemplateFile, o.TemplateIndex)))
            .Concat(scenario.Slots.Where(s => Rules.HordeSlot >= 0 && s.SlotIndex == Rules.HordeSlot).SelectMany(s => s.Objects).Where(o => o.TemplateFile == "ARMY__03.DAT" && o.TemplateIndex is 0 or 22 or 23)))
        {
            var template = templates.Armies[obj.TemplateFile].Templates[obj.TemplateIndex];
            var parameters = Convert.FromHexString(template.RawRecordHex);
            var record = Convert.FromHexString(obj.RawRecordHex);
            if (obj.TemplateFile == "ARMY__03.DAT" && obj.TemplateIndex == 27 && record.Length < 0x50) Array.Resize(ref record, 0x50);   // ADAPTER: the dragon's record is 2Bh bytes in the pool; the step admission 7C63 of a walker beside it reads its +24/+25/+2D, which are the bytes of the next record there (the port gives zeros)
            if ((sbyte)record[0x19] <= 0) record[0x19] = record[0x1a] = (byte)Math.Min(127, (int)template.InitialCondition);   // the mage's record holds a negative condition: he is a living figure
            var actor = new SkirmishActor { Source = obj, Template = template, Parameters = parameters, Record = record, Rules = SpecOf(obj.TemplateFile, template, parameters), Team = obj.TemplateFile == "ARMY__03.DAT" && obj.TemplateIndex is 0 or 22 or 23 ? TeamOfSlot(record[3]) : 4, Scenery = true };
            if (!actor.Structure && !IsDragon(actor)) actor.Route.Attach(_routes, actor.Record);   // the dragon's record is 2Bh bytes, as a wall's: it never walks
            Actors.Add(actor); _scenery.Add(actor);
        }
    }
}
