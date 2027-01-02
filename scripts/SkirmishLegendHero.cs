using System.Text.Json;
namespace Northwind;

/// <summary>NOT the original (docs/legends.md, «Сила предводителя», 31.12, by Alexandr's wish «по силе как гг с максимальным опытом»; health 300 by his later word): the base of a legend is the leader
/// (ARMY__02 template 20) at the top of his experience, not the plain knight. Thirty times his health and his strike, the armour 2 of the knight (Alexandr's word), his experience 7Fh (90E9 raises +16 no
/// higher), with what it gives a unit of the original: the shorter swing of 8AF4 and the healing of 90E9 (experience >> 5 of the wound since the unit's last turn).</summary>
public sealed partial class Skirmish
{
    public const byte LegendExperience = 0x7f;
    /// <summary>90E9: a unit heals +16 >> 5 of what it lost since its last turn.</summary>
    public const int LegendHeal = LegendExperience >> 5;
    [ImageDefault] private bool _legendHero;
    [ImageDefault] private int _legendArmour;
    public int LegendMaximum => _legendMaximum;
    public bool LegendsHeroLike => _legendHero;
    /// <summary>The armour of every legend (2, Alexandr's word). Their templates keep their own +44 (the swordsman's 0, the knight's and the bear's 2), so that the native code
    /// and the image see the bytes of the original: the receiver of a legend's loss gives it back what the template's armour took off, or takes what it left.</summary>
    public int LegendArmour => _legendHero ? _legendArmour : 0;
    private int LegendArmoured(SkirmishActor actor, int amount) => _legendHero && actor.LegendName != null ? Math.Max(1, amount + actor.Parameters[0x44] - _legendArmour) : amount;

    private (int Maximum, int Attack, int Armour) LegendStrength(JsonElement baseline)
    {
        var template = _templates.Armies[baseline.GetProperty("file").GetString()!].Templates[baseline.GetProperty("template").GetInt32()];
        int maximum = checked(template.InitialCondition * baseline.GetProperty("health_multiplier").GetInt32());
        int attack = checked(OriginalCombatRules.StrikeAttack(baseline.GetProperty("experience").GetByte()) * baseline.GetProperty("attack_multiplier").GetInt32());
        int armour = baseline.TryGetProperty("armour", out var given) ? given.GetInt32() : Convert.FromHexString(template.RawRecordHex)[0x44];   // 31.12, Alexandr: «добавь броню 2»
        if (maximum <= 0 || attack is <= 0 or > 255) throw new InvalidDataException("C167: invalid legend strength");
        return (maximum, attack, armour);
    }
    private void MakeHeroLike(SkirmishActor actor)
    {
        actor.Record[0x16] = LegendExperience;
    }
    /// <summary>A world whose legends were born on the knight's base (before 31.12) takes the leader's: the living ones keep their share of health.</summary>
    public void TakeHeroLegends()
    {
        if (!Legends || _legendHero || _legends == null) return;
        using var document = GameData.Read<JsonDocument>("res://data/remake_legends.json");
        var (maximum, attack, armour) = LegendStrength(document.RootElement.GetProperty("baseline"));
        LogOrder("HeroLegends", null);
        int before = Math.Max(1, _legendMaximum);
        _legendMaximum = maximum; _legendAttack = attack; _legendArmour = armour; _legendHero = true;
        foreach (var site in _legends)
            if (site.Actor is { ExtendedHealth: { } wide } actor && actor.Alive)
            {
                int share = (int)Math.Max(1, (long)actor.Health * maximum / before);
                wide.Resize(maximum); actor.Health = share; MakeHeroLike(actor);
            }
    }
    /// <summary>31.12, Alexandr's wish: the fall of a legend is told once. Won by the player when the last blow was of one of his own (the line of the message strip, like
    /// «Обнаружен неизвестный народ!»); <see cref="LegendFell"/> lets the remake show it on the screen too.</summary>
    [ImageSkip] internal Action<LocalLegend, bool>? LegendFell;
    private void MournLegend(LocalLegend site)
    {
        site.Fallen = true;
        if (_legendLife) TakeLegendSpoils(site);   // 01.01.2027
        bool won = ActorOf(site.LastAttacker) is { } killer && killer.Record[3] == Rules.PlayerSlot;
        Log(won ? $"Повержена местная легенда: {site.Name}!" : $"Местная легенда {site.Name} пала");
        LegendFell?.Invoke(site, won);
    }
    private void HealLegend(LocalLegend site, SkirmishActor actor)
    {
        if (!_legendHero || site.Wound <= 0) return;
        int heal = Math.Min(site.Wound, LegendHeal); site.Wound = 0;
        if (actor.Alive) actor.Health = Math.Min(actor.MaxHealth, actor.Health + heal);
    }
}
