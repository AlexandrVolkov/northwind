namespace Northwind;

/// <summary>Watcom 45F, 482, 4A1, 4A6 and D17. The host owns DOS services and finalizers.</summary>
public static class OriginalRuntimeExit
{
    public interface IServices
    {
        ushort OpenForWrite(ReadOnlySpan<byte> name);
        void Write(ushort handle, ReadOnlySpan<byte> message);
        void FinalizeRange(byte first, byte last);
        void Terminate(byte code);
        void Break(uint messageAddress, ushort selector);
    }

    public static void Exit(IServices host, uint code)
    {
        host.FinalizeRange(0, 255);
        host.Terminate(unchecked((byte)code));
    }

    public static void PrintAndExit(IServices host, ReadOnlySpan<byte> message, uint code)
    {
        int end = message.IndexOf((byte)0);
        if (end < 0) throw new ArgumentException("Expected a terminated DOS message");
        ushort handle = host.OpenForWrite("con\0"u8);
        host.Write(handle, message[..end]);
        Exit(host, code);
    }

    // A resumed INT 3 returns 1. Otherwise DOS terminates before 4C0.
    public static bool Error(IServices host, bool debugger, uint address, ushort selector,
        ReadOnlySpan<byte> message, uint code)
    {
        if (debugger)
        {
            host.Break(address, selector);
            return true;
        }
        PrintAndExit(host, message, code);
        return false;
    }

    public static bool UnsupportedFloat(IServices host, bool debugger, ushort selector) =>
        Error(host, debugger, 0x128, selector, "Floating-point support not loaded\r\n\0"u8, 1);
}
