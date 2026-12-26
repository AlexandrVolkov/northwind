using Northwind;
using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;

public partial class TestRunner
{
    /// <summary>10BD4 and, every 1024th time, 110C8 over the table of a campaign: the two procedures nothing in the original calls (docs/campaign-endings.md). True when the state has just become 3.</summary>
    private static bool RegionsStep(CampaignState campaign, int updates, byte player)
    {
        bool won = false; const int regions = CampaignState.Columns * CampaignState.Rows;
        for (int i = 0; i < updates; i++)
        {
            OriginalCampaignRegions.Tick(campaign.Regions, regions, campaign.Participants, ref campaign.Counter, true);
            if ((campaign.Counter & 0x3ff) != 0 || campaign.State == 3) continue;
            campaign.State = OriginalCampaignRegions.End(campaign.Regions, regions, campaign.Participants, player, campaign.State); won = campaign.State == 3;
        }
        return won;
    }

    private static byte[] EndingRegions(string profile, byte player)
    {
        const int region = OriginalCampaignRegions.Region, record = OriginalCampaignRegions.Record;
        var b = new byte[12 * region];
        int active = profile == "six" ? 6 : profile == "eight" ? 8 : 7;
        for (int r = 0; r < active; r++)
        {
            b[r * region] = 1;
            for (int a = 0; a < 8; a++) b[r * region + 1 + a * record] = (byte)a;
        }
        void Put(int at, uint value) => BinaryPrimitives.WriteUInt32LittleEndian(b.AsSpan(at), value);
        int at = 1 + ((player + 1) % 8) * record;
        if (new[] { "enemy", "allied3", "allied4", "neutral5", "settled", "self", "enemy1999", "war" }.Contains(profile))
        {
            Put(at + 0x11, 10000); Put(at + 0x17, profile == "enemy1999" ? 1999u : 2000u);
            b[at + 1 + player] = profile switch { "allied3" => 3, "allied4" => 4, "neutral5" => 5, _ => 2 };
            if (profile == "settled") b[at + 0x59] = 1;
            if (profile == "self") b[at] = player;
            if (profile == "war")
            {
                b[at + 0x57] = b[at + 0x58] = 1;
                int other = 1 + player * record;
                Put(other + 0x11, 50000); Put(other + 0x17, 5000);
                b[other + 1 + ((player + 1) % 8)] = 2;
            }
        }
        Put(2 * region + 1 + 0x17, profile == "third2000" ? 2000u : 1999u);
        if (profile == "thirdAbsent") b[2 * region] = 0;
        return b;
    }

    private sealed class EndingExitWorld : StubObjectScriptWorld
    {
        public EndingExitWorld() : base("C119 exit") { }
        public byte Phase, State;
        public uint Count;
        public readonly List<byte> Log = [];
        public override byte Tick => Phase;
        public override (uint Count, uint Hostile, byte[]? Object) Area(uint corner, uint size)
        {
            Log.Add((byte)'A'); Log.AddRange(BitConverter.GetBytes(corner)); Log.AddRange(BitConverter.GetBytes(size));
            return (Count, 0, null);
        }
        public override void LevelExit(byte mode) => State = mode;
    }

    private void CampaignEndingChecks()
    {
        using var doc = GameData.Read<JsonDocument>("res://tests/fixtures/campaign-endings.json");
        var root = doc.RootElement;
        int frames = 0, first = -1, batches = 0;
        foreach (var row in root.GetProperty("regions").EnumerateArray())
        {
            string profile = row.GetProperty("profile").GetString()!;
            byte player = row.GetProperty("player").GetByte();
            uint counter = row.GetProperty("counter").GetUInt32();
            byte state = profile == "prior2" ? (byte)2 : profile == "prior3" ? (byte)3 : (byte)0;
            var campaign = new CampaignState { Counter = counter, State = state };
            byte[] initial = EndingRegions(profile, player); initial.CopyTo(campaign.Regions, 0);
            foreach (var expected in row.GetProperty("frames").EnumerateArray())
            {
                RegionsStep(campaign, 1, player);
                byte[] output = [.. campaign.Regions, .. BitConverter.GetBytes(campaign.Counter), campaign.State];
                if (Convert.ToHexStringLower(SHA256.HashData(output)) != expected.GetString() && first < 0) first = frames;
                frames++;
            }
            var batch = new CampaignState { Counter = counter, State = state }; initial.CopyTo(batch.Regions, 0);
            bool won = RegionsStep(batch, row.GetProperty("updates").GetInt32(), player);
            if (won != row.GetProperty("won").GetBoolean() || batch.State != row.GetProperty("state").GetByte()
                || batch.Counter != campaign.Counter || !batch.Regions.SequenceEqual(campaign.Regions)) batches++;
        }
        Check(frames == 405 && first == -1 && batches == 0,
            $"C119 10BD4 and 110C8: 405 native snapshots and 135 batches, first mismatch {first}, batch mismatches {batches}");
        int leaderCases = 0, leaderMismatch = 0;
        foreach (var row in root.GetProperty("leaders").EnumerateArray())
        {
            byte player = row.GetProperty("player").GetByte(); var hp = row.GetProperty("hp");
            var rules = new OriginalMissionRules(player, hp.ValueKind != JsonValueKind.Null, row.GetProperty("timer").GetInt32(), 0, 0);
            int frame = 0;
            foreach (var e in row.GetProperty("frames").EnumerateArray())
            {
                rules = rules.CheckLeader(hp.ValueKind == JsonValueKind.Null ? (byte)0 : hp.GetByte(),
                    unchecked((byte)(row.GetProperty("phase").GetInt32() + frame++)));
                if (rules.HasLeader != e[0].GetBoolean() || rules.Timer != e[1].GetInt32() || rules.State != e[2].GetByte()
                    || ((rules.Lost >> player & 1) != 0) != e[3].GetBoolean()) leaderMismatch++;
            }
            leaderCases++;
        }
        Check(leaderCases == 216 && leaderMismatch == 0, $"C119 leader death and settlement independence: 864 snapshots, mismatches {leaderMismatch}");
        var sources = new List<byte[]>();
        var scenario = GameData.Read<ScenarioData>("res://assets/imported/maps/10/scenario.json");
        foreach (var source in root.GetProperty("exit_sources").EnumerateArray())
        {
            var slot = scenario.Slots.Single(s => s.SlotIndex == source.GetProperty("slot").GetInt32());
            var obj = slot.Objects[source.GetProperty("index").GetInt32()]; byte[] raw = Convert.FromHexString(obj.RawRecordHex);
            Check(Convert.ToHexStringLower(SHA256.HashData(raw)) == source.GetProperty("sha256").GetString(), "C119 original map-10 exit source hash");
            sources.Add([.. raw, .. new byte[80 - raw.Length]]);
        }
        int exits = 0, exitMismatch = 0;
        foreach (var row in root.GetProperty("exits").EnumerateArray())
        {
            var world = new EndingExitWorld { Phase = row.GetProperty("phase").GetByte(), Count = row.GetProperty("area").GetUInt32(), State = row.GetProperty("prior").GetByte() };
            var record = (byte[])sources[row.GetProperty("source").GetInt32()].Clone();
            OriginalObjectScripts.Exit(world, record, 0); OriginalObjectScripts.Exit(world, record, 1);
            byte[] output = [.. record, world.State, .. world.Log];
            if (world.State != row.GetProperty("state").GetByte() || Convert.ToHexStringLower(SHA256.HashData(output)) != row.GetProperty("sha256").GetString()) exitMismatch++;
            exits++;
        }
        Check(exits == 144 && exitMismatch == 0, $"C119 map-10 exits and real state setter: 144 cases, mismatches {exitMismatch}");
        for (byte player = 0; player < 3; player++)
        {
            var campaign = new CampaignState(); var before = (byte[])campaign.Episode.Clone(); campaign.LeaderLost(player);
            before[6 + 22 * player] = 255;
            Check(campaign.IsLost(player) && campaign.Episode.SequenceEqual(before), $"C119 hero {player}: exact lost-marker offset in episode");
        }
    }
}
