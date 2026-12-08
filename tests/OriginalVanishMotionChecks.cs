using Godot;
using Northwind;

public partial class TestRunner
{
    private sealed class QuietMotion : IMotionWorld
    {
        public byte PlayerOwner => 0xff; public byte MapWidth => 128; public byte MapHeight => 128;
        public byte WalkStep(uint request) => 0; public byte MoveStep(uint request) => 0x40; public bool TurnStep(byte target) => true;
        public byte BorderEvents() => 0; public bool DeathCheck() => false; public void Die() { }
        public void Effect(byte army, byte type, byte layer, uint x, uint y, uint selfReference, uint targetX, uint targetY) { }
        public byte[]? Resolve(uint reference) => null;
    }

    /// <summary>The slice of 9210 the vanishing mage used (<see cref="OriginalVanishAction.Motion"/>) answers like the whole machine (<see cref="OriginalUnitMotion"/>, Unicorn-verified): the vanishing and the return of every mage of ARMY__03, all headings, 300 updates each.</summary>
    private void OriginalVanishMotionChecks()
    {
        var templates = GameData.Read<TemplatesData>("res://assets/imported/templates.json").Armies["ARMY__03.DAT"].Templates;
        var machine = new OriginalUnitMotion(new QuietMotion());
        int runs = 0, steps = 0, differences = -1;
        foreach (int index in new[] { 13, 14, 15, 16, 17, 18, 19, 20, 21 })
            foreach (byte back in new byte[] { 0, 1 })
                for (byte heading = 0; heading < 8; heading++)
                {
                    var t = Convert.FromHexString(templates[index].RawRecordHex);
                    var a = new byte[0x40]; a[0x14] = 3; a[0x25] = heading; a[0x32] = back; a[0x19] = 0x78; a[0x20] = 0xff;
                    var b = (byte[])a.Clone();
                    for (int u = 0; u < 300; u++)
                    {
                        OriginalVanishAction.Step(a, t); OriginalVanishAction.Motion.Step(a, t);
                        OriginalVanishAction.Step(b, t); machine.Step(b, t);
                        steps++;
                        if (!a.AsSpan().SequenceEqual(b) && differences < 0) { differences = steps; GD.Print($"VANISH MOTION DIFFERENCE template {index} back {back} heading {heading} update {u}: a {Convert.ToHexString(a)} b {Convert.ToHexString(b)}"); }
                    }
                    runs++;
                }
        Check(runs == 144 && differences < 0, $"The vanishing slice of 9210 answers like the whole motion machine ({runs} runs, {steps} updates, first difference {differences})");
    }
}
