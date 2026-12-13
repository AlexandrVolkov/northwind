namespace Northwind;

/// <summary>Initial SCN roles. The selected participant is DS:1972, independent of the army table.</summary>
public static class OriginalCampaignRoles
{
    public static byte Character(int slot, byte scenarioCharacter, int player) =>
        slot == player ? (byte)0 : scenarioCharacter;

    public static bool AtWar(uint mask, int target) =>
        (uint)target < 16 && (mask & (1u << target)) != 0;

    /// <summary>44C0..4543, state fields only. The caller handles map reveal and notifications.</summary>
    public static (byte State, uint Leader, int Timer) CheckLeader(
        byte state, uint leader, sbyte health, int timer, byte flags)
    {
        if (state != 0) return (state, leader, timer);
        if (leader == 0)
            return (timer == -1 && flags == 0 ? (byte)2 : state, 0, timer);
        if (health > 0) return (state, leader, timer);
        return (state, 0, timer == -1 ? -1 : 300);
    }
}
