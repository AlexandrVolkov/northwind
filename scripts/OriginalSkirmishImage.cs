using System;
using System.Buffers.Binary;

namespace Northwind;

/// <summary>The image of the data memory of the original for the state record 0x11 (<see cref="OriginalStateWriter"/>, docs/state-record.md), put together from the skirmish of the port: the header (the place, the size of the
/// map, the numbers of the segments, tables and participants), the pool of the objects (the shadow pool with the records of the actors, <see cref="Skirmish.SyncObjectPool"/>) and the places of the planes, the routes and the
/// participants at the addresses that the writer reads. Debt (zeros in the image): the cells [18EE], the routes, the 8000h bytes, the participants of 1A35h (the state of the AI is in them),
/// the tables of the armies, the cameras and the time; the numbers of the participants are those of the pool (8).</summary>
public sealed class OriginalSkirmishImage
{
    public const int Header = 0x10000, Segments = SkirmishObjectPool.Owners, Armies = 4, Participants = SkirmishObjectPool.Owners;
    public byte[] Ds { get; }
    public uint Fog, Cells, Planes, Pool, Routes, Block, Parts;
    public int Width, Height;

    public OriginalSkirmishImage(Skirmish battle, byte placeX, byte placeY, byte place, (uint X, uint Y) view = default)
    {
        battle.SyncObjectPool();
        Width = battle.Map.Width; Height = battle.Map.Height;
        uint cells = (uint)(Width * Width);
        Fog = Header + 0x1000; Cells = Fog + cells; Planes = Cells + 4 * cells; Pool = Planes + 12 * cells; Routes = Pool + (uint)Segments * 0x10000; Block = Routes + (uint)Segments * 0x2000; Parts = Block + 0x8000;
        uint tables = Parts + (uint)Participants * 0x1a35; var armyTables = new byte[Armies][]; uint end = tables;
        for (int a = 0; a < Armies; a++) { armyTables[a] = battle.ArmyTemplateTable(a); end += (uint)armyTables[a].Length; }
        end += 0x100;
        Ds = new byte[end];
        "save\\game_00 .sav\0"u8.CopyTo(Ds.AsSpan(OriginalSaveContainer.Name));
        P(0x696, Header); P(0x18da, Fog); P(0x18ee, Cells); P(0x18ce, Planes); P(0x6aa, Pool); P(0x6b6, Routes); P(0x6b2, Block); P(0x6ba, Parts);
        Ds[0x6c6] = Segments; Ds[0x6c7] = Armies; Ds[0x6c8] = Participants;
        P(0x18de, (uint)Width); P(0x18e2, (uint)Height); Ds[0x1ec5] = place; Ds[0x1cc7] = placeX; Ds[0x1cc8] = placeY;
        // The tables of the armies [6CA + 56h * army]: [+0x51] and [+4] point at the template table (0ABh bytes per template, 6885 takes the template at [+4] + 0ABh * index), [+0] is its end; the writer saves the bytes from [+0x51] up to [+0].
        uint cursor = tables;
        for (int a = 0; a < Armies; a++) { uint t = 0x6ca + (uint)a * 0x56; P(t + 0x51, cursor); P(t + 4, cursor); armyTables[a].CopyTo(Ds.AsSpan((int)cursor)); cursor += (uint)armyTables[a].Length; P(t, cursor); }
        battle.ObjectPool.Bytes.CopyTo(Ds.AsSpan((int)Pool));
        // The participants: the records at DS:97A (0F5h each, the writer takes 0F50h of them) and the blocks of the AI [6BA] (1A35h each; empty blocks of the slots that have no AI).
        for (int p = 0; p < Participants; p++)
        {
            battle.ParticipantRecord(p).CopyTo(Ds.AsSpan(0x97a + 0xf5 * p));
            battle.AiBlock(p).CopyTo(Ds.AsSpan((int)Parts + p * 0x1a35));
        }
        // The routes [6B6]: 2000h bytes per segment, the route pool of the port holds the same 8192 bytes per owner; the global tick [1CA9] counts the updates run.
        var routes = battle.RoutePool.Bytes; routes[..Math.Min(routes.Length, Segments * 0x2000)].CopyTo(Ds.AsSpan((int)Routes));
        P(0x1ca9, (uint)battle.UpdatesRun);
        P(0x1906, view.X); P(0x190e, view.X << 5); P(0x190a, view.Y); P(0x1912, view.Y << 5);   // the view corner (A320: [1906]/[190A] in cells, [190E]/[1912] in pixels = cells << 5)
        Ds[0x19e8] = (byte)battle.UpdatesRun; Ds[0x19e9] = (byte)battle.UpdatesRun;   // 9BF9: [19E8]++ every tick and [19E9]++ while the game runs (the skirmish always runs): both are the updates run, modulo 256
        // The table of the cells [18EE]: one dword per cell, the map word of the cell (the map of the skirmish, with the craters and the felled trees).
        var map = battle.Map.Cells; for (int i = 0; i < map.Length && i < cells; i++) P(Cells + 4 * (uint)i, map[i]);
        // The fog [18DA]: one byte per cell, bit n set while participant n has not seen the cell (all set until the first update of the fog).
        var fog = battle.FogMap; var fogBytes = Ds.AsSpan((int)Fog, (int)Math.Min(cells, (uint)(Ds.Length - Fog)));
        fogBytes.Fill(0xff); fog.AsSpan(0, Math.Min(fog.Length, fogBytes.Length)).CopyTo(fogBytes);
        // The planes of occupancy: three planes of u32 (the references of the objects, 0 = nothing). The reference of an object of the scenario is its address in the pool, the objects of the skirmish are replaced by theirs.
        var address = new System.Collections.Generic.Dictionary<uint, uint>();
        foreach (var actor in battle.Actors) if (actor.PoolRecord >= 0) address[actor.Id] = (uint)actor.PoolRecord;
        var cellsOfPlanes = battle.Occupancy.Cells;
        for (int i = 0; i < cellsOfPlanes.Length && (Planes + 4 * (i + 1)) <= Ds.Length; i++)
        {
            uint v = cellsOfPlanes[i]; if (v != 0 && address.TryGetValue(v, out var at)) v = at;
            P(Planes + 4 * (uint)i, v);
        }
    }
    private void P(uint at, uint v) => BinaryPrimitives.WriteUInt32LittleEndian(Ds.AsSpan((int)at), v);
}
