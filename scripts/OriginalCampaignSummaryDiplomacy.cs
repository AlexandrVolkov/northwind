namespace Northwind;

/// <summary>The 91h message descriptors used by the original panel loop at E939.</summary>
public sealed record DiplomacyText(int Offset, string Text);
public sealed record DiplomacyOffer(byte Flags, int[] Replies, DiplomacyText[] Variants);
public sealed record DiplomacyCatalog(DiplomacyOffer[] Types);
public sealed record DiplomacyContact(byte Portrait, byte[] Relations, uint Score, byte Category,
    DiplomacyMessage[] Queue);

/// <summary>LE:1 E65B..EBD7. The host resolves participant names and supplies text metrics and RNG.</summary>
public sealed class OriginalDiplomacyWindow(DiplomacyCatalog catalog, DiplomacyContact[] players,
    byte local, Func<byte> random, Func<int, int> width, Func<int, int> height)
{
    public readonly record struct Widget(int Template, int X, int Y, int Callback, int Group = 0,
        int Sprite = 0, int Text = 0, int Subject = 0, int Sender = 0, int Recipient = 0, int Selected = 0);
    public sealed record Panel(int Group, bool Closed, List<Widget> Widgets);

    private void Portrait(Panel panel, byte id, int x, int y, int callback)
    {
        var player = players[id];
        int relation = player.Relations[local];
        int name = 0x97a + 245*id + 0xa4;
        panel.Widgets.Add(new(0x3c1f, x, y+35, 0xecc8, panel.Group, 195+player.Portrait));
        panel.Widgets.Add(new(0x3c01, x+16, y, callback, panel.Group,
            358+Math.Max(1, relation), Subject: id));
        panel.Widgets.Add(new(0x3c3d, x+48-width(name)/2, y+116, callback, panel.Group,
            Text: name, Subject: id));
    }

    // EBD8 scans all 16 relation slots, unlike E65B, which excludes the local participant.
    public static bool OpenRequested(ReadOnlySpan<byte> relations, Func<int, uint> score,
        byte group, ushort scan, Func<int, bool> pressed)
    {
        for (int id = 15; id >= 0; id--)
            if (relations[id] != 0 && score(id) > 1999)
                return (group == 0 && scan == 0x3a) || pressed(0xe4);
        return false;
    }

    public Panel Contacts()
    {
        var panel = new Panel(1, false, []);
        var ids = new List<byte>();
        for (int i = 0; i < players.Length; i++)
            if (i != local && players[local].Relations[i] != 0 && players[i].Score > 1999)
                ids.Add((byte)i);
        int first = ids.Count > 4 ? (ids.Count+1)/2 : ids.Count;
        for (int i = 0; i < ids.Count; i++)
        {
            bool second = i >= first;
            int count = second ? ids.Count-first : first;
            int column = second ? i-first : i;
            Portrait(panel, ids[i], 240-56*count+112*column, second ? 280 : 130, 0xec38);
        }
        return panel;
    }

    private int Pick(int type)
    {
        var variants = catalog.Types[type].Variants;
        return variants[(random()*variants.Length) >> 8].Offset;
    }

    private void Add(Panel panel, byte selected, int type, int template, int callback, ref int y)
    {
        int text = Pick(type);
        bool incoming = panel.Group == 2;
        panel.Widgets.Add(new(template, 240-width(text)/2, y, callback,
            Text: text, Subject: type, Sender: incoming ? local : selected,
            Recipient: incoming ? selected : local, Selected: selected));
        y += height(text)+15;
    }

    public Panel Incoming(byte selected)
    {
        var panel = new Panel(2, false, []);
        Portrait(panel, selected, 40, 60, 0xec82);
        int y = 220;
        foreach (var message in players[selected].Queue.Take(8))
        {
            if (message.Type == 255 || message.Other != local) continue;
            var offer = catalog.Types[message.Type];
            if ((offer.Flags & 0x40) != 0) continue;
            Add(panel, selected, message.Type, 0x3c5b, offer.Replies[0] == offer.Replies[1] ? 0xed01 : 0xecd8, ref y);
        }
        return panel;
    }

    public Panel Outgoing(byte selected)
    {
        var panel = new Panel(3, false, []);
        Portrait(panel, selected, 40, 60, 0xec61);
        int y = 220;
        byte filter = (byte)(players[local].Relations[selected] | players[selected].Category << 3);
        var sent = new HashSet<int>();
        foreach (var message in players[local].Queue.Take(8))
        {
            if (message.Type == 255 || message.Other != selected) continue;
            sent.Add(message.Type);
            if (catalog.Types[message.Type].Flags == filter)
                Add(panel, selected, message.Type, 0x3c79, 0xed32, ref y);
        }
        for (int type = 0; type < 0x91; type++)
        {
            var offer = catalog.Types[type];
            if (offer.Flags == filter && !sent.Contains(type) && offer.Variants.Length != 0)
                Add(panel, selected, type, 0x3c97, 0xed64, ref y);
        }
        return panel;
    }

    public Panel Reply(byte selected, byte type)
    {
        if (players[selected].Score <= 1999) return new(0, true, []);
        var panel = new Panel(5, false, []);
        int y = 220;
        _ = Pick(type); // EA3A consumes a random variant before both answer choices.
        foreach (int answer in catalog.Types[type].Replies)
            Add(panel, selected, answer, 0x3cb3, 0xed93, ref y);
        return panel;
    }
}
