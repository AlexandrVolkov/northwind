using System;
using System.Collections.Generic;
using System.Text;

namespace Northwind;

/// <summary>Host services shared by map-loading stages. The allocator reserves a DS range without clearing it.</summary>
public interface IScenarioObjectWorld
{
    byte[]? ReadFile(string name);
    ScenarioAllocation? Allocate(uint bytes);
}

public readonly record struct ScenarioAllocation(uint Address, uint Handle);

/// <summary>DPMI 0600: the host may keep a loaded sound range resident.</summary>
public interface IScenarioMemoryLock
{
    bool LockMemory(uint address, uint bytes);
}

/// <summary>Runs the existing instruction translation of 2DF8 with real file reads and 36F0.
/// DS must contain the original filename buffers, header pointer and army tree destinations.
/// This is the object-loading stage of 2D9E, not the full map loader.</summary>
public static class OriginalScenarioObjects
{
    public readonly record struct Result(uint Error, bool Carry);

    public static Result Load(byte[] ds, IScenarioObjectWorld world)
        => Execute(ds, world, OriginalBlockG2DF8.F2DF8);

    internal static Result Execute(byte[] ds, IScenarioObjectWorld world, Action<X86State> entry)
    {
        var bridge = new Bridge(ds, world);
        var s = new X86State { W = bridge, M = new X86Memory(ds) };
        s.R[4] = X86Memory.StackHigh - 256;
        s.Push(0);
        try
        {
            entry(s);
            return new(s.R[0], s.Cf);
        }
        finally
        {
            // Bulk DOS reads already copied their bytes; use final memory values so later
            // reads/writes to an overlapping range retain the original execution order.
            var log = s.M.Log;
            for (int i = 0; i < log.Count; i += 9)
            {
                uint at = (uint)(log[i] | log[i + 1] << 8 | log[i + 2] << 16 | log[i + 3] << 24);
                for (uint j = 0; j < log[i + 4]; j++)
                    ds[checked((int)(at + j))] = s.M.Read8(at + j);
            }
        }
    }

    private sealed class Bridge(byte[] ds, IScenarioObjectWorld world) : IX86World
    {
        private readonly Dictionary<uint, (byte[] Data, int Position)> _open = [];
        private uint _next = 5;

        public void Call(uint target, X86State s)
        {
            s.Push(0);
            switch (target)
            {
                case 0x36f0: OriginalBlockLoad.F36F0(s); break;
                case 0x14cd7: OriginalBlockG14CB5.F14CD7(s); break;
                case 0x14ade: OriginalBlockG14ADE.F14ADE(s); break;
                case 0x15501: OriginalBlockG15450.F15501(s); break;
                default: throw new InvalidOperationException($"Scenario call {target:X}");
            }
        }

        public void Int(byte number, X86State s)
        {
            if (number == 0x31 && s.G16(0) == 0x600)
            {
                if (world is not IScenarioMemoryLock memory) throw new InvalidOperationException("Scenario memory locking service missing");
                s.Cf = !memory.LockMemory((s.G16(3) << 16) | s.G16(1), (s.G16(6) << 16) | s.G16(7));
                return;
            }
            if (number == 0x31 && s.G16(0) == 0x501)
            {
                uint length = (s.G16(3) << 16) | s.G16(1);
                var allocation = world.Allocate(length);
                s.Cf = allocation == null;
                if (allocation is { } a)
                {
                    _ = ds.AsSpan(checked((int)a.Address), checked((int)length));
                    s.R[3] = a.Address >> 16; s.R[1] = a.Address & 0xffff;
                    s.R[6] = a.Handle >> 16; s.R[7] = a.Handle & 0xffff;
                }
                return;
            }
            if (number != 0x21) throw new InvalidOperationException($"Scenario interrupt {number:X}");
            uint handle = s.R[3];
            s.Cf = false;
            switch (s.G8h(0))
            {
                case 0x3d:
                    var name = new List<byte>();
                    for (uint p = s.R[2]; s.M.Read8(p) != 0; p++)
                    {
                        if (name.Count == 260) throw new InvalidOperationException("Unterminated scenario filename");
                        name.Add(s.M.Read8(p));
                    }
                    var data = world.ReadFile(Encoding.ASCII.GetString(name.ToArray()));
                    if (data == null) { s.R[0] = 2; s.Cf = true; return; }
                    s.R[0] = _next++;
                    _open.Add(s.R[0], (data, 0));
                    return;
                case 0x3f:
                    if (!_open.TryGetValue(handle, out var file)) { BadHandle(s); return; }
                    int count = checked((int)Math.Min(s.R[1], (uint)Math.Max(0, file.Data.Length - file.Position)));
                    var bytes = file.Data.AsSpan(Math.Min(file.Position, file.Data.Length), count);
                    bytes.CopyTo(ds.AsSpan(checked((int)s.R[2]), count));
                    for (uint i = 0; i < count; i++) s.M.Seed(s.R[2] + i, 1, bytes[(int)i]);
                    _open[handle] = (file.Data, file.Position + count);
                    s.R[0] = (uint)count;
                    return;
                case 0x42:
                    if (!_open.TryGetValue(handle, out file)) { BadHandle(s); return; }
                    int offset = unchecked((int)((s.G16(1) << 16) | s.G16(2)));
                    int origin = s.G8(0) switch { 0 => 0, 1 => file.Position, 2 => file.Data.Length,
                        _ => throw new InvalidOperationException("Scenario seek origin") };
                    int position = checked(origin + offset);
                    if (position < 0) { s.R[0] = 1; s.Cf = true; return; }
                    _open[handle] = (file.Data, position);
                    s.S16(0, (uint)position); s.S16(2, (uint)position >> 16);
                    return;
                case 0x3e:
                    if (!_open.Remove(handle)) BadHandle(s);
                    return;
                default: throw new InvalidOperationException($"Scenario DOS function {s.G8h(0):X}");
            }
        }

        private static void BadHandle(X86State s) { s.R[0] = 6; s.Cf = true; }
        public uint In(ushort port, int size, X86State s) => throw new InvalidOperationException("Scenario IN");
        public void Out(ushort port, int size, uint value, X86State s) => throw new InvalidOperationException("Scenario OUT");
    }
}
