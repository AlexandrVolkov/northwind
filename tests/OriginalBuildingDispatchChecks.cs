using System.Text.Json;
using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>Replays tests/fixtures/building-dispatch.json (tools/verify_building_dispatch.py): LE:1 C88C, the action dispatcher of the buildings.</summary>
    private void OriginalBuildingDispatchChecks()
    {
        using var reference = GameData.Read<JsonDocument>("res://tests/fixtures/building-dispatch.json");
        var root = reference.RootElement;
        uint table = root.GetProperty("table").GetUInt32(), esi = root.GetProperty("record").GetUInt32(), participant = root.GetProperty("participant").GetUInt32();
        int count = 0, firstMismatch = -1; string detail = "";
        var memory = new byte[0x150000];
        foreach (var c in root.GetProperty("cases").EnumerateArray())
        {
            Array.Clear(memory);
            var offsets = c.GetProperty("offsets").EnumerateArray().Select(o => o.GetUInt32()).ToArray();
            for (int k = 0; k < offsets.Length; k++) BitConverter.GetBytes(offsets[k]).CopyTo(memory, (int)table + 4 * k);
            BitConverter.GetBytes(participant).CopyTo(memory, 0x1c49);
            memory[participant + 0x45] = (byte)c.GetProperty("b45").GetInt32();
            memory[esi + 0x0f] = (byte)c.GetProperty("b0f").GetInt32(); memory[esi + 0x14] = (byte)c.GetProperty("b14").GetInt32(); memory[esi + 0x19] = (byte)c.GetProperty("b19").GetInt32();
            uint ecx = c.GetProperty("ecx").GetUInt32();
            OriginalBuildingDispatch.Entry seen = default;
            bool zf = OriginalBuildingDispatch.Dispatch(memory, esi, c.GetProperty("ebx").GetUInt32(), table, e => { seen = e; return ecx == 0; });
            var o = c.GetProperty("out");
            var s = o.GetProperty("seen").EnumerateArray().Select(v => v.GetUInt32()).ToArray();
            bool ok = (zf ? "C8C9" : "C8E0") == o.GetProperty("exit").GetString() && seen.Eax == s[0] && seen.Ebx == s[1] && seen.Edx == s[2]
                && seen.Edi == o.GetProperty("edi").GetUInt32() && seen.Return == o.GetProperty("ret").GetUInt32()
                && BitConverter.ToUInt32(memory, 0x50e) == o.GetProperty("handler").GetUInt32() && memory[esi + 0x0f] == o.GetProperty("b0f").GetInt32();
            if (!ok && firstMismatch < 0) { firstMismatch = count; detail = $"state {c.GetProperty("b14").GetInt32() & 7}: eax {seen.Eax} ebx {seen.Ebx:x} edx {seen.Edx:x} +0F {memory[esi + 0x0f]:x}"; }
            count++;
        }
        Check(count == 800 && firstMismatch < 0, $"The action dispatcher of the buildings (LE:1 C88C) matches original x86: the state, EBX, the handler from the inline table, [50E], +0F bit 2 and the return past the table ({count} cases; first mismatch {firstMismatch} {detail})");
    }
}
