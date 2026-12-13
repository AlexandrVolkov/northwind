using Northwind;
using System.Security.Cryptography;
using System.Text.Json;

public partial class TestRunner
{
    private void OriginalAudioInterruptChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/audio-interrupt.json");
        using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        byte[] memory = new byte[0x7100], buffer = new byte[32], voices = new byte[255*32];
        void Event(uint code, uint value)
        {
            hash.AppendData(BitConverter.GetBytes(code));
            hash.AppendData(BitConverter.GetBytes(value));
        }
        void Compare(string name) => Check(Convert.ToHexStringLower(hash.GetHashAndReset()) ==
            fixture.RootElement.GetProperty("hashes").GetProperty(name).GetString(), $"{name} audio trace");

        for (int i = 0; i < 64; i++)
        {
            Array.Fill(buffer, (byte)0x55);
            memory[0x7085] = 0;
            memory[0x7086] = (byte)(i%2);
            memory[0x7087] = (byte)(i/3%3);
            var mixer = new OriginalStereoMixer(memory[0x7086]);
            OriginalAudioInterrupt.Run(memory, () => Event(0x702b, 0), () =>
            {
                Event(0x140fb, memory[0x7087]);
                return (uint)(15+i%3);
            }, () => Event(0x20, 0x20), count =>
            {
                mixer.Fill(buffer, 8, count, false, voices, Array.Empty<byte>(), 0, 0, 0);
                memory[0x7085] = mixer.CurrentHalf;
                memory[0x7086] = mixer.PreviousHalf;
            });
            hash.AppendData(memory, 0x7085, 3);
            hash.AppendData(buffer);
        }
        Compare("14223");

        for (int i = 0; i < 128; i++)
        {
            int polls = 0;
            foreach (var _ in OriginalAudioInterrupt.Release(i%4 != 0 ? (uint)(0x30000+i) : 0,
                () => (byte)(i*17+polls++*(1+i%9)), Event)) { }
            hash.AppendData(new byte[] { (byte)Math.Max(0, polls-1) });
        }
        Compare("13849");
    }
}
