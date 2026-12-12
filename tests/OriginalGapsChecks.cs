using Northwind;

public partial class TestRunner
{
    // Replay of seeds_screen in tools/xlate_x86.py, including the VESA bank boundary.
    private static void SeedScreen(X86State s, uint address, uint k)
    {
        const uint b = 0x30010000;
        switch (address)
        {
            case 0x1743:
            case 0x177c:
            case 0x179a:
                uint head = k % 4 == 0 ? 0 : b;
                s.M.Seed(0x2de4, 4, head);
                s.M.Seed(0x2de0, 4, address == 0x177c ? head : 0);
                s.M.Seed(b, 4, b+32);
                s.M.Seed(b+4, 4, b+64);
                s.M.Seed(b+32, 4, 0);
                s.M.Seed(b+36, 4, b+96);
                s.R[0] = b+64+32*(k%3);
                break;
            case 0x3e77:
                s.M.Seed(0x68e, 4, b);
                s.R[1] = 4*(1+k%8);
                s.R[2] = 1+k%4;
                s.R[7] = k%2 == 1 ? 0xfff8 : k*640;
                break;
            case 0x136d7:
                s.M.Seed(b+14, 4, b+0x1000);
                s.R[6] = b;
                break;
            case 0x1405b:
                s.M.Seed(b, 2, 1);
                s.M.Seed(b+2, 4, 28);
                s.M.Seed(b+32, 2, k%3);
                s.M.Seed(b+34, 4, 32);
                s.M.Seed(b+38, 4, 64);
                s.R[6] = b;
                break;
            case 0x14cfa:
            case 0x1cca6:
                s.M.Seed(0x68e, 4, b);
                s.M.Seed(0xa06f, 4, b+0x50000);
                break;
            case 0x14fba:
                const uint source = b+0x1000;
                byte[] pixels = (k % 4) switch
                {
                    0 => [1, 0xc3, (byte)k], 1 => [2, 3, 4, 5], 2 => [0xc2], _ => [(byte)k, 99]
                };
                s.M.Seed(0x696, 4, b);
                s.M.Seed(0x9185, 4, b);
                s.M.Seed(0x9191, 4, b+2);
                s.M.Seed(0x9189, 4, b+0x2000);
                s.M.Seed(0x918d, 4, k);
                s.M.Seed(0x9195, 4, source+(uint)pixels.Length);
                s.M.Seed(0x91a9, 1, k%4 == 3 ? 2u : 0u);
                for (uint j = 0; j < pixels.Length; j++) s.M.Seed(source+j, 1, pixels[j]);
                s.R[6] = source;
                break;
            case 0x1647c:
                s.M.Seed(0x9b32, 4, b);
                s.M.Seed(0x9b3a, 4, k+1);
                s.M.Seed(0x9b36, 1, k%9);
                s.M.Seed(b, 4, 0x10000);
                s.M.Seed(b+4, 4, 1);
                s.M.Seed(b+8, 4, 2);
                s.R[2] = b;
                s.R[7] = b+0x1000;
                break;
            case 0x15637:
                s.M.Seed(0x9112, 4, k+1);
                s.M.Seed(0x9116, 4, b);
                s.M.Seed(b+k/2, 1, k);
                s.R[0] = 0x8000+k;
                break;
            case 0x1d82b:
                s.R[1] = 1+k;
                s.R[2] = k/2;
                s.R[6] = k%2 == 1 ? 1 : uint.MaxValue;
                s.R[7] = b;
                break;
            default: throw new ArgumentOutOfRangeException(nameof(address));
        }
    }

    private void OriginalGapsChecks()
    {
        BlockPortCheck("C35x123E", "res://tests/fixtures/block-c35x123e.json", OriginalBlockC35x123E.Run, OriginalBlockC35x123E.Addresses);
        BlockPortCheck("C35x1743", "res://tests/fixtures/block-c35x1743.json", OriginalBlockC35x1743.Run, OriginalBlockC35x1743.Addresses);
        BlockPortCheck("C35x3D39", "res://tests/fixtures/block-c35x3d39.json", OriginalBlockC35x3D39.Run, OriginalBlockC35x3D39.Addresses);
        BlockPortCheck("C35x3E77", "res://tests/fixtures/block-c35x3e77.json", OriginalBlockC35x3E77.Run, OriginalBlockC35x3E77.Addresses);
        BlockPortCheck("C35x11D2E", "res://tests/fixtures/block-c35x11d2e.json", OriginalBlockC35x11D2E.Run, OriginalBlockC35x11D2E.Addresses);
        BlockPortCheck("C35x136D7", "res://tests/fixtures/block-c35x136d7.json", OriginalBlockC35x136D7.Run, OriginalBlockC35x136D7.Addresses);
        BlockPortCheck("C35x1405B", "res://tests/fixtures/block-c35x1405b.json", OriginalBlockC35x1405B.Run, OriginalBlockC35x1405B.Addresses);
        BlockPortCheck("C35x14CFA", "res://tests/fixtures/block-c35x14cfa.json", OriginalBlockC35x14CFA.Run, OriginalBlockC35x14CFA.Addresses);
        BlockPortCheck("C35x15637", "res://tests/fixtures/block-c35x15637.json", OriginalBlockC35x15637.Run, OriginalBlockC35x15637.Addresses);
        BlockPortCheck("C35x159DC", "res://tests/fixtures/block-c35x159dc.json", OriginalBlockC35x159DC.Run, OriginalBlockC35x159DC.Addresses);
        BlockPortCheck("C35x1CCA6", "res://tests/fixtures/block-c35x1cca6.json", OriginalBlockC35x1CCA6.Run, OriginalBlockC35x1CCA6.Addresses);
        BlockPortCheck("C35x1D82B", "res://tests/fixtures/block-c35x1d82b.json", OriginalBlockC35x1D82B.Run, OriginalBlockC35x1D82B.Addresses);

        BlockPortCheck("C35x14FBA", "res://tests/fixtures/block-c35x14fba.json", OriginalBlockC35x14FBA.Run, OriginalBlockC35x14FBA.Addresses);
        BlockPortCheck("C35x1647C", "res://tests/fixtures/block-c35x1647c.json", OriginalBlockC35x1647C.Run, OriginalBlockC35x1647C.Addresses);
        BlockPortCheck("C35x15FFA", "res://tests/fixtures/block-c35x15ffa.json", OriginalBlockC35x15FFA.Run, OriginalBlockC35x15FFA.Addresses);
    }
}
