using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private sealed class ContactQueueWorld : StubActionWorld
    {
        public override byte[] Ds { get; } = new byte[0x10000];
        private readonly byte[][] _parts;
        public override byte[] PartOf(byte owner) => _parts[owner];
        public ContactQueueWorld(DiplomacyState state, byte tick) : base("C113 EE69/EEBB")
        {
            Ds[0x6c6] = (byte)state.Count; Ds[0x19e9] = tick; Put32(Ds, 0x1ca9, state.Time);
            _parts = Enumerable.Range(0, state.Count).Select(_ => new byte[0xf5]).ToArray();
            for (int p = 0; p < state.Count; p++) for (int s = 0; s < 8; s++) state.Queue[p, s].Encode().CopyTo(_parts[p], 0x34 + s * 14);
        }
        public void CopyTypesTo(DiplomacyState state)
        {
            for (int p = 0; p < state.Count; p++) for (int s = 0; s < 8; s++) state.Queue[p, s].Type = _parts[p][0x34 + s * 14];
        }
    }

    private void ContactQueueChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/contact-queue.json");
        var data = GameData.Read<OriginalDiplomacyData>("res://data/original_diplomacy.json");
        Check(data.Types[3].Handler == 0xf250 && data.Types[3].Duration == fixture.RootElement.GetProperty("message3_ttl").GetUInt32(), "C113 native first-contact handler and lifetime");
        int sequences = 0, frames = 0, firstMismatch = -1;
        static byte[] Snapshot(DiplomacyState state)
        {
            var bytes = new List<byte>();
            for (int p = 0; p < state.Count; p++)
            {
                for (int q = 0; q < 16; q++) bytes.Add(state.Relations[p, q]);
                for (int s = 0; s < 8; s++) bytes.AddRange(state.Queue[p, s].Encode());
            }
            return bytes.ToArray();
        }
        foreach (var row in fixture.RootElement.GetProperty("cases").EnumerateArray())
        {
            var c = row.GetProperty("case");
            var state = new DiplomacyState(4) { Time = c.GetProperty("clock").GetUInt32() };
            foreach (var entry in row.GetProperty("queued").EnumerateArray())
                state.Queue[entry[0].GetInt32(), entry[1].GetInt32()] = new DiplomacyMessage {
                    Type = entry[2].GetByte(), Other = entry[3].GetByte(), Time = entry[4].GetUInt32(),
                    Deadline = entry[5].GetUInt32(), Parameter = entry[6].GetUInt32() };
            byte owner = c.GetProperty("owner").GetByte(), target = c.GetProperty("target").GetByte();
            var query = new ActionRegs { Eax = (uint)(3 | owner << 8), Ebx = owner };
            OriginalUnitActions.FEE69(new ContactQueueWorld(state, 0), query);
            byte found = query.Zf ? (byte)0 : (byte)1;
            var rules = new OriginalDiplomacyRules(data);
            bool sent = rules.Send(state, 3, owner, owner, target, c.GetProperty("parameter").GetUInt32());
            Verify([.. Snapshot(state), found, sent ? (byte)0 : (byte)255], 0);
            state.Time = c.GetProperty("expiry_clock").GetUInt32();
            var expiration = new ContactQueueWorld(state, c.GetProperty("tick").GetByte());
            OriginalUnitActions.FEEBB(expiration, new ActionRegs()); expiration.CopyTypesTo(state);
            Verify(Snapshot(state), 1);
            sent = rules.Send(state, 3, owner, owner, c.GetProperty("third").GetByte(), c.GetProperty("parameter").GetUInt32() + 1);
            Verify([.. Snapshot(state), sent ? (byte)0 : (byte)255], 2);
            sequences++;
            void Verify(byte[] output, int step)
            {
                if (Convert.ToHexStringLower(SHA256.HashData(output)) != row.GetProperty("frames")[step].GetString() && firstMismatch < 0) firstMismatch = frames;
                frames++;
            }
        }
        Check(sequences == 384 && frames == 1152 && firstMismatch == -1,
            $"C113 duplicate/full/expired contact queues match x86: {sequences} sequences, {frames} snapshots; first mismatch {firstMismatch}");
    }
}
