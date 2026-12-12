using System.Security.Cryptography;
using System.Text.Json;
using Northwind;
using static System.Buffers.Binary.BinaryPrimitives;

public partial class TestRunner
{
    private void OriginalStereoMixerChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/stereo-mixer.json");
        var samples = Enumerable.Range(0, 1024).Select(n => (byte)n).ToArray();
        int[] slots = [0, 117, 254];
        for (int group = 0; group < 3; group++)
        {
            using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            for (int i = 0; i < 300; i++)
            {
                int frames = 1+i%47;
                var output = new byte[256];
                output.AsSpan().Fill(0x55);
                var voices = new byte[255*32];
                for (int j = 0; j < (group == 2 ? 3 : 1); j++)
                {
                    var voice = voices.AsSpan(32*slots[j], 32);
                    int count = new[] { 1, frames, frames+1, 2*frames }[(i/3+j)%4];
                    int address = 0x50000+i+j*128;
                    voice[0] = 1;
                    voice[1] = (byte)((i/4+j)%4);
                    WriteInt32LittleEndian(voice[2..], count+5);
                    WriteInt32LittleEndian(voice[6..], address+1);
                    WriteInt32LittleEndian(voice[10..], count);
                    WriteInt32LittleEndian(voice[14..], address);
                    WriteInt32LittleEndian(voice[18..], 24+(i+7*j)%33);
                    WriteInt32LittleEndian(voice[22..], 24+(i/3+3*j)%33);
                    voice[26] = (byte)(128 | (group < 2 ? group : j%2));
                }
                var mixer = new OriginalStereoMixer((byte)(i%2));
                foreach (int delta in new[] { i%3-1, 1, 0 })
                {
                    mixer.Fill(output, frames, (uint)(2*frames+delta), i/2%2 != 0, voices, samples, 0x50000, 33, 33);
                    hash.AppendData(new byte[] { 32, mixer.CurrentHalf, mixer.PreviousHalf });
                    foreach (int offset in new[] { mixer.LeftOffset, mixer.RightOffset })
                        hash.AppendData(BitConverter.GetBytes(offset < 0 ? 0 : 0x40000+offset));
                    hash.AppendData(output);
                    hash.AppendData(voices);
                }
            }
            Check(Convert.ToHexStringLower(hash.GetHashAndReset()) ==
                fixture.RootElement.GetProperty("hashes")[group].GetString(),
                $"14279 stereo mix group {group} matches 900 x86 buffers");
        }
    }
}
