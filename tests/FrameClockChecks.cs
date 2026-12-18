using Northwind;
using System.Text.Json;

public partial class TestRunner
{
    private void FrameClockChecks()
    {
        using var pauses = GameData.Read<JsonDocument>("res://tests/fixtures/pause-clock.json");
        foreach (var row in pauses.RootElement.EnumerateArray())
        {
            var gate = new OriginalFrameClock(0xfd);
            gate.Pass(0, 0, row[1].GetUInt16());
            gate.PauseButton(row[0].GetByte());
            Check(gate.WaitingForKey == row[4].GetBoolean(), $"Pause entry {row}");
            if (gate.WaitingForKey)
            {
                gate.Pass(row[2].GetUInt32(), 0, 0);
                Check(gate.WaitingForKey && gate.WorldTick == 0 && gate.ObjectTick == 0 &&
                    gate.Data[0x19e8] == 1, $"Paused frame {row}");
                gate.Pass(0, 0, row[3].GetUInt16());
            }
            Check(!gate.WaitingForKey && gate.HeldKey == row[5].GetUInt16()
                && BitConverter.ToUInt16(gate.Data[0x1c37..]) == row[6].GetUInt16()
                && gate.Data[0x19e4] == row[7].GetByte(), $"Resume {row}");
            gate.Pass(0, 0, gate.HeldKey);
            Check(gate.Data[0x1c4e] == row[8].GetByte(), $"First frame after pause {row}");
        }
        using var doc = GameData.Read<JsonDocument>("res://tests/fixtures/timing.json");
        OriginalFrameClock clock = new(0xfd);
        foreach (var row in doc.RootElement.EnumerateArray())
        {
            if (row[1].GetInt32() == 0) clock = new(row[0].GetByte());
            byte previous = clock.ObjectTick;
            bool objects = clock.Pass(row[2].GetUInt32(), row[3].GetByte(), row[4].GetUInt16());
            var data = clock.Data;
            bool same = objects == (previous != row[16].GetByte());
            for (int i = 0; i < 7; i++) same &= data[0x19e4 + i] == row[5 + i].GetByte();
            for (int i = 0; i < 3; i++) same &= data[0x1c4d + i] == row[12 + i].GetByte();
            Check(same && data[0x908e] == row[15].GetByte() && clock.ObjectTick == row[16].GetByte()
                && clock.Animation == row[17].GetByte() && clock.WorldTick == row[18].GetUInt32(), $"Clock {row}");
        }
    }
}
