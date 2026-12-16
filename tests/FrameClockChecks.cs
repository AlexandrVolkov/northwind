using Northwind;
using System.Text.Json;

public partial class TestRunner
{
    private void FrameClockChecks()
    {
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
