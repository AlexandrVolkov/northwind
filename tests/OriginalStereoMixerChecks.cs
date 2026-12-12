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
        for (int group = 0; group < 5; group++)
        {
            using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            for (int i = 0; i < 300; i++)
            {
                int frames = 1+i%47;
                var output = new byte[256];
                output.AsSpan().Fill(0x55);
                var voices = new byte[255*32];
                for (int j = 0; j < (group is 2 or 4 ? 3 : 1); j++)
                {
                    var voice = voices.AsSpan(32*slots[j], 32);
                    int count = new[] { 1, frames, frames+1, 2*frames }[(i/3+j)%4];
                    int address = 0x50000+i+j*128;
                    if (group == 3)
                        count <<= (i%2)+(i%4>>1);
                    voice[0] = 1;
                    voice[1] = (byte)((i/4+j)%4);
                    WriteInt32LittleEndian(voice[2..], count+(group == 3 ? 8 : 5));
                    WriteInt32LittleEndian(voice[6..], address+1);
                    WriteInt32LittleEndian(voice[10..], count);
                    WriteInt32LittleEndian(voice[14..], address);
                    WriteInt32LittleEndian(voice[18..], 24+(i+7*j)%33);
                    WriteInt32LittleEndian(voice[22..], 24+(i/3+3*j)%33);
                    voice[26] = (byte)(128 | (group switch { 2 => j%2, 3 => 2, 4 => 3, _ => group }));
                    if (group == 3) WriteInt32LittleEndian(voice[22..], ((i%4)<<8) | ((i%2)+(i%4>>1)));
                    if (group == 4) WriteInt32LittleEndian(voice[27..], (i+3*j)%16);
                }
                byte[] ambient = Enumerable.Range(0, 32).Select(n => (byte)((i+n*13)%129)).ToArray();
                var mixer = new OriginalStereoMixer((byte)(i%2));
                foreach (int delta in new[] { i%3-1, 1, 0 })
                {
                    mixer.Fill(output, frames, (uint)(2*frames+delta), i/(group == 3 ? 4 : 2)%2 != 0,
                        voices, samples, 0x50000, 33, 33, ambient);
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
