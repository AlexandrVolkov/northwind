using Northwind;
using System.Security.Cryptography;

public partial class TestRunner
{
    private void SoundMixerChecks()
    {
        var expected = GameData.Read<Dictionary<string,string>>("res://tests/fixtures/sound-mixer.json");
        const uint start = 0x200000;
        foreach (var bank in OriginalSoundBank.Load().Banks)
        {
            var mixer = new OriginalSoundMixer();
            using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            void Capture(byte cursor)
            {
                hash.AppendData(new byte[] {cursor, mixer.LockDepth});
                hash.AppendData(BitConverter.GetBytes(mixer.LastSound));
                hash.AppendData(mixer.Voices);
            }
            OriginalSoundMixer.Admission Event(int id, byte cursor, bool ui = false)
            {
                byte Draw() => cursor++;
                var result = ui ? mixer.InterfaceEffect(bank, start, id, 31, 45, Draw)
                    : mixer.Play(bank, start, id, 0x100, 31, 45, Draw);
                Capture(cursor);
                return result;
            }
            mixer.Enabled = false;
            Event(0,255);
            mixer.Enabled = true;
            Event(bank.Sounds.Length,5);
            Event(0,7,true);
            Event(1,123,true);
            foreach (var sound in bank.Sounds)
            {
                int count = sound.Variants.Length;
                for (int k = 0; k < count; k++)
                {
                    byte cursor = (byte)((256*k+count-1)/count);
                    Event(sound.Sound,cursor);
                    Event(sound.Sound,cursor);
                    Check(Event(sound.Sound,cursor) == OriginalSoundMixer.Admission.Duplicate, "Third FX copy");
                }
            }
            mixer.StopAll();
            Capture(0);
            Array.Fill(mixer.Voices,(byte)1);
            Check(Event(0,255) == OriginalSoundMixer.Admission.Full, "Full voice table");
            mixer.Voices[254*32] = 0;
            Check(Event(0,255) == OriginalSoundMixer.Admission.Started, "Last voice accepted");
            Check(Convert.ToHexStringLower(hash.GetHashAndReset()) == expected[bank.Source], $"FX events {bank.Source}");
        }
        OriginalStereoMixerChecks();
    }
}
