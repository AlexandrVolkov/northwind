using Northwind;
using System.Text.Json;

public partial class TestRunner
{
    private void CompareTalkWorld(DiplomacyState state, int tick, JsonElement participants, ref string? firstParameterMismatch)
    {
        int count = participants.GetArrayLength();
        Check(count == state.Count, $"C145 participant count {count} vs {state.Count}");
        for (int slot = 0; slot < count; slot++)
        {
            var entry = participants[slot];
            var hostile = BitConverter.ToUInt32(Convert.FromHexString(entry[0].GetString()!));
            Check(state.Hostile[slot] == hostile, $"C145 tick={tick} slot={slot} wars {state.Hostile[slot]} vs {hostile}");
            var relations = Convert.FromHexString(entry[1].GetString()!);
            for (int other = 0; other < count; other++)
                Check(state.Relations[slot, other] == relations[other],
                    $"C145 tick={tick} slot={slot} relation to {other}: {state.Relations[slot, other]} vs {relations[other]}");
            int active = 0;
            for (int i = 0; i < 8; i++)
            {
                var message = state.Queue[slot, i];
                if (message.Type == 0xff) continue;
                string actual = Convert.ToHexStringLower(message.Encode());
                Check(active < entry[2].GetArrayLength() && entry[2][active][0].GetInt32() == i, $"C145 tick={tick} slot={slot} queue[{i}]={actual} vs {entry[2]}");
                string expected = entry[2][active][1].GetString()!;
                Check(expected.Length == 28 && actual[..20] == expected[..20],
                    $"C145 tick={tick} slot={slot} queue[{i}]={actual} vs {expected}");
                // Still fail the replay, but measure how far the rest of the world agrees.
                if (actual != expected && firstParameterMismatch == null)
                {
                    firstParameterMismatch = $"C145 tick={tick} slot={slot} queue[{i}]={actual} vs {expected}";
                    Godot.GD.Print(firstParameterMismatch);
                }
                active++;
            }
            Check(active == entry[2].GetArrayLength(), $"C145 tick={tick} slot={slot} missing message {entry[2]}");
        }
    }
}
