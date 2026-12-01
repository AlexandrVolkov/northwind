using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void OriginalStringBoundsChecks()
    {
        using var document = GameData.Read<JsonDocument>("res://tests/fixtures/c27-strings.json");
        var fixture = document.RootElement;
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        Span<byte> resultBytes = stackalloc byte[4];
        foreach (var entry in fixture.GetProperty("cases").EnumerateArray())
        {
            uint[] values = entry.EnumerateArray().Select(value => value.GetUInt32()).ToArray();
            int width = (int)values[0], length = (int)values[1]; uint limit = values[2];
            var source = new byte[(length + 2) * width];
            for (int i = 0; i < length; i++)
            {
                if (width == 1) source[i] = (byte)(i % 254 + 1);
                else BinaryPrimitives.WriteUInt16LittleEndian(source.AsSpan(i * 2), (ushort)(i % 65534 + 1));
            }
            uint result = width == 1 ? OriginalStringBounds.Length8(source, limit)
                                     : OriginalStringBounds.Length16(source, limit);
            BinaryPrimitives.WriteUInt32LittleEndian(resultBytes, result);
            digest.AppendData(resultBytes);
        }
        Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == fixture.GetProperty("output_sha256").GetString(),
            "LE:1 B94/BB8 bounded string lengths match original x86");

        using var hexDocument = GameData.Read<JsonDocument>("res://tests/fixtures/c27-hex-format.json");
        var hexFixture = hexDocument.RootElement;
        using var hexDigest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        foreach (var entry in hexFixture.GetProperty("cases").EnumerateArray())
        {
            uint[] values = entry.EnumerateArray().Select(value => value.GetUInt32()).ToArray();
            hexDigest.AppendData(OriginalHexPad.Format(values[0], (int)values[1]));
        }
        Check(Convert.ToHexStringLower(hexDigest.GetHashAndReset()) == hexFixture.GetProperty("output_sha256").GetString(),
            "LE:1 BDB hexadecimal padding matches original x86 including narrow widths");

        using var fixedDocument = GameData.Read<JsonDocument>("res://tests/fixtures/c27-fixed-format.json");
        var fixedFixture = fixedDocument.RootElement;
        using var fixedDigest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        foreach (var entry in fixedFixture.GetProperty("cases").EnumerateArray())
        {
            var values = entry.EnumerateArray().ToArray();
            var result = OriginalFixedFormat.Format(unchecked((int)values[0].GetUInt32()), values[1].GetInt32());
            Check(result.Precision == values[2].GetInt32(), "C3C updates default precision to four digits");
            fixedDigest.AppendData(result.Text);
        }
        Check(Convert.ToHexStringLower(fixedDigest.GetHashAndReset()) == fixedFixture.GetProperty("output_sha256").GetString(),
            "LE:1 C3C signed 16.16 decimal formatting matches original x86");

        using var caseDocument = GameData.Read<JsonDocument>("res://tests/fixtures/c27-ascii-case.json");
        var caseFixture = caseDocument.RootElement;
        using var caseDigest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        foreach (var entry in caseFixture.GetProperty("cases").EnumerateArray())
        {
            byte[] raw = Convert.FromHexString(entry.GetString()!);
            var text = new byte[raw.Length + 1];
            raw.CopyTo(text, 0);
            OriginalAsciiCase.Uppercase(text);
            caseDigest.AppendData(text);
        }
        Check(Convert.ToHexStringLower(caseDigest.GetHashAndReset()) == caseFixture.GetProperty("output_sha256").GetString(),
            "LE:1 1167 uppercase scan preserves non-ASCII bytes");

        using var byteDocument = GameData.Read<JsonDocument>("res://tests/fixtures/c27-ascii-byte.json");
        var byteFixture = byteDocument.RootElement;
        var byteResults = Enumerable.Range(0, 256).Select(value => OriginalAsciiCase.UppercaseByte((byte)value)).ToArray();
        Check(Convert.ToHexStringLower(SHA256.HashData(byteResults)) == byteFixture.GetProperty("output_sha256").GetString(),
            "LE:1 15D0 uppercase helper matches all 256 original byte inputs");

        using var charDocument = GameData.Read<JsonDocument>("res://tests/fixtures/c27-format-char.json");
        var charFixture = charDocument.RootElement;
        using var charDigest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        Span<byte> pointer = stackalloc byte[4];
        foreach (var entry in charFixture.GetProperty("cases").EnumerateArray())
        {
            int[] values = entry.EnumerateArray().Select(value => value.GetInt32()).ToArray();
            var descriptor = new byte[32];
            BinaryPrimitives.WriteInt32LittleEndian(descriptor.AsSpan(4), values[1]);
            BinaryPrimitives.WriteInt32LittleEndian(descriptor.AsSpan(8), values[2]);
            descriptor[0x14] = (byte)values[3]; descriptor[0x15] = (byte)'c'; descriptor[0x16] = (byte)values[4];
            charDigest.AppendData(OriginalFormatChar.Format(descriptor, (byte)values[0]));
            charDigest.AppendData(descriptor.AsSpan(0, 28));
            BinaryPrimitives.WriteUInt32LittleEndian(pointer, 0x4104);
            charDigest.AppendData(pointer);
            BinaryPrimitives.WriteUInt32LittleEndian(pointer, 0x2000);
            charDigest.AppendData(pointer);
        }
        Check(Convert.ToHexStringLower(charDigest.GetHashAndReset()) == charFixture.GetProperty("output_sha256").GetString(),
            "LE:1 D1E character format branch matches original x86");

        using var literalDocument = GameData.Read<JsonDocument>("res://tests/fixtures/c27-format-literal.json");
        var literalFixture = literalDocument.RootElement;
        using var literalDigest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        foreach (var entry in literalFixture.GetProperty("cases").EnumerateArray())
        {
            int[] values = entry.EnumerateArray().Select(value => value.GetInt32()).ToArray();
            var descriptor = new byte[32];
            BinaryPrimitives.WriteInt32LittleEndian(descriptor.AsSpan(4), values[1]);
            BinaryPrimitives.WriteInt32LittleEndian(descriptor.AsSpan(8), values[2]);
            descriptor[0x14] = (byte)values[3]; descriptor[0x15] = (byte)values[0]; descriptor[0x16] = (byte)values[4];
            literalDigest.AppendData(OriginalFormatChar.FormatLiteral(descriptor));
            literalDigest.AppendData(descriptor.AsSpan(0, 28));
            BinaryPrimitives.WriteUInt32LittleEndian(pointer, 0x4100);
            literalDigest.AppendData(pointer);
            BinaryPrimitives.WriteUInt32LittleEndian(pointer, 0x2000);
            literalDigest.AppendData(pointer);
        }
        Check(Convert.ToHexStringLower(literalDigest.GetHashAndReset()) == literalFixture.GetProperty("output_sha256").GetString(),
            "LE:1 D1E literal fallback matches original x86");

        using var radixDocument = GameData.Read<JsonDocument>("res://tests/fixtures/c27-radix.json");
        var radixFixture = radixDocument.RootElement;
        using var radixDigest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        foreach (var entry in radixFixture.GetProperty("cases").EnumerateArray())
        {
            var values = entry.EnumerateArray().ToArray();
            radixDigest.AppendData(OriginalRadixFormat.Format(values[0].GetUInt32(), values[1].GetInt32()));
        }
        Check(Convert.ToHexStringLower(radixDigest.GetHashAndReset()) == radixFixture.GetProperty("output_sha256").GetString(),
            "LE:1 156C unsigned radix formatter matches original x86 for every base 2..36");

        using var signedDocument = GameData.Read<JsonDocument>("res://tests/fixtures/c27-signed-radix.json");
        var signedFixture = signedDocument.RootElement;
        using var signedDigest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        foreach (var entry in signedFixture.GetProperty("cases").EnumerateArray())
        {
            var values = entry.EnumerateArray().ToArray();
            signedDigest.AppendData(OriginalRadixFormat.FormatSigned(values[0].GetUInt32(), values[1].GetInt32()));
            BinaryPrimitives.WriteUInt32LittleEndian(pointer, 0x2000);
            signedDigest.AppendData(pointer);
        }
        Check(Convert.ToHexStringLower(signedDigest.GetHashAndReset()) == signedFixture.GetProperty("output_sha256").GetString(),
            "LE:1 15B5 signed decimal wrapper matches original x86 including int32 minimum");

        using var legacyDocument = GameData.Read<JsonDocument>("res://tests/fixtures/c27-legacy-radix.json");
        var legacyFixture = legacyDocument.RootElement;
        using var legacyUnsignedDigest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        using var legacySignedDigest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        foreach (var entry in legacyFixture.GetProperty("cases").EnumerateArray())
        {
            var values = entry.EnumerateArray().ToArray();
            uint value = values[0].GetUInt32();
            int radix = values[1].GetInt32();
            legacyUnsignedDigest.AppendData(OriginalRadixFormat.Format(value, radix));
            legacySignedDigest.AppendData(OriginalRadixFormat.FormatSigned(value, radix));
            BinaryPrimitives.WriteUInt32LittleEndian(pointer, 0x2000);
            legacyUnsignedDigest.AppendData(pointer);
            legacySignedDigest.AppendData(pointer);
        }
        var legacyHashes = legacyFixture.GetProperty("output_sha256");
        Check(Convert.ToHexStringLower(legacyUnsignedDigest.GetHashAndReset()) == legacyHashes.GetProperty("unsigned").GetString(),
            "LE:1 14D0 older unsigned radix formatter matches the shared C# implementation");
        Check(Convert.ToHexStringLower(legacySignedDigest.GetHashAndReset()) == legacyHashes.GetProperty("signed").GetString(),
            "LE:1 151A older signed radix formatter matches the shared C# implementation");

        using var stringDocument = GameData.Read<JsonDocument>("res://tests/fixtures/c27-format-string.json");
        var stringFixture = stringDocument.RootElement;
        using var stringDigest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        byte[] emptyStringOutput = new byte[2];
        foreach (var entry in stringFixture.GetProperty("cases").EnumerateArray())
        {
            var values = entry.EnumerateArray().ToArray();
            byte specifier = (byte)values[0].GetString()![0];
            bool nullPointer = values[1].GetInt32() != 0;
            byte first = (byte)values[2].GetInt32();
            int flags = values[5].GetInt32();
            var descriptor = new byte[32];
            BinaryPrimitives.WriteInt32LittleEndian(descriptor.AsSpan(4), values[3].GetInt32());
            BinaryPrimitives.WriteInt32LittleEndian(descriptor.AsSpan(8), values[4].GetInt32());
            descriptor[0x14] = (byte)flags; descriptor[0x15] = specifier; descriptor[0x16] = (byte)values[6].GetInt32();
            byte[] source = (flags & 0x20) != 0 ? [first, 0, 66, 0, 67, 0, 0, 0] : [first, 66, 67, 0];
            byte[] fallback = [(byte)'N', 0, 0, 0, 0, 0, 0, 0];
            var result = OriginalFormatString.Format(descriptor, source, 0x2200, fallback, 0x2100, nullPointer, 0x4100);
            stringDigest.AppendData(emptyStringOutput);
            stringDigest.AppendData(descriptor.AsSpan(0, 28));
            BinaryPrimitives.WriteUInt32LittleEndian(pointer, result.ArgumentCursor);
            stringDigest.AppendData(pointer);
            BinaryPrimitives.WriteUInt32LittleEndian(pointer, result.ReturnPointer);
            stringDigest.AppendData(pointer);
        }
        Check(Convert.ToHexStringLower(stringDigest.GetHashAndReset()) == stringFixture.GetProperty("output_sha256").GetString(),
            "LE:1 D1E s/S string branches match original x86 including wide and null pointers");

        using var decimalDocument = GameData.Read<JsonDocument>("res://tests/fixtures/c27-format-decimal.json");
        var decimalFixture = decimalDocument.RootElement;
        using var decimalDigest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        foreach (var entry in decimalFixture.GetProperty("cases").EnumerateArray())
        {
            var values = entry.EnumerateArray().ToArray();
            var descriptor = new byte[32];
            BinaryPrimitives.WriteInt32LittleEndian(descriptor.AsSpan(4), values[2].GetInt32());
            BinaryPrimitives.WriteInt32LittleEndian(descriptor.AsSpan(8), values[3].GetInt32());
            descriptor[0x14] = (byte)values[4].GetInt32();
            descriptor[0x15] = (byte)values[0].GetString()![0];
            descriptor[0x16] = (byte)values[5].GetInt32();
            var result = OriginalFormatDecimal.Format(descriptor, values[1].GetUInt32());
            var output = new byte[24];
            result.Text.CopyTo(output, 0);
            decimalDigest.AppendData(output);
            decimalDigest.AppendData(descriptor.AsSpan(0, 28));
            BinaryPrimitives.WriteUInt32LittleEndian(pointer, 0x4104);
            decimalDigest.AppendData(pointer);
            BinaryPrimitives.WriteUInt32LittleEndian(pointer, 0x2000 + result.ReturnOffset);
            decimalDigest.AppendData(pointer);
        }
        Check(Convert.ToHexStringLower(decimalDigest.GetHashAndReset()) == decimalFixture.GetProperty("output_sha256").GetString(),
            "LE:1 D1E d/i decimal branches match original x86 including sign and precision");

        using var unsignedDocument = GameData.Read<JsonDocument>("res://tests/fixtures/c27-format-unsigned.json");
        var unsignedFixture = unsignedDocument.RootElement;
        using var unsignedDigest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        foreach (var entry in unsignedFixture.GetProperty("cases").EnumerateArray())
        {
            var values = entry.EnumerateArray().ToArray();
            var descriptor = new byte[32];
            BinaryPrimitives.WriteInt32LittleEndian(descriptor.AsSpan(4), values[2].GetInt32());
            BinaryPrimitives.WriteInt32LittleEndian(descriptor.AsSpan(8), values[3].GetInt32());
            descriptor[0x14] = (byte)values[4].GetInt32();
            descriptor[0x15] = (byte)'u';
            descriptor[0x16] = (byte)values[5].GetInt32();
            var result = OriginalFormatDecimal.Format(descriptor, values[1].GetUInt32());
            var output = new byte[24];
            result.Text.CopyTo(output, 0);
            unsignedDigest.AppendData(output);
            unsignedDigest.AppendData(descriptor.AsSpan(0, 28));
            BinaryPrimitives.WriteUInt32LittleEndian(pointer, 0x4104);
            unsignedDigest.AppendData(pointer);
            BinaryPrimitives.WriteUInt32LittleEndian(pointer, 0x2000 + result.ReturnOffset);
            unsignedDigest.AppendData(pointer);
        }
        Check(Convert.ToHexStringLower(unsignedDigest.GetHashAndReset()) == unsignedFixture.GetProperty("output_sha256").GetString(),
            "LE:1 D1E u branch matches original unsigned x86 formatting");

        using var hexBranchDocument = GameData.Read<JsonDocument>("res://tests/fixtures/c27-format-hex.json");
        var hexBranchFixture = hexBranchDocument.RootElement;
        using var hexBranchDigest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        foreach (var entry in hexBranchFixture.GetProperty("cases").EnumerateArray())
        {
            var values = entry.EnumerateArray().ToArray();
            var descriptor = new byte[32];
            BinaryPrimitives.WriteInt32LittleEndian(descriptor.AsSpan(4), values[2].GetInt32());
            BinaryPrimitives.WriteInt32LittleEndian(descriptor.AsSpan(8), values[3].GetInt32());
            descriptor[0x14] = (byte)values[4].GetInt32();
            descriptor[0x15] = (byte)values[0].GetString()![0];
            descriptor[0x16] = (byte)values[5].GetInt32();
            var result = OriginalFormatDecimal.Format(descriptor, values[1].GetUInt32());
            var output = new byte[24];
            result.Text.CopyTo(output, 0);
            hexBranchDigest.AppendData(output);
            hexBranchDigest.AppendData(descriptor.AsSpan(0, 28));
            BinaryPrimitives.WriteUInt32LittleEndian(pointer, 0x4104);
            hexBranchDigest.AppendData(pointer);
            BinaryPrimitives.WriteUInt32LittleEndian(pointer, 0x2000 + result.ReturnOffset);
            hexBranchDigest.AppendData(pointer);
        }
        Check(Convert.ToHexStringLower(hexBranchDigest.GetHashAndReset()) == hexBranchFixture.GetProperty("output_sha256").GetString(),
            "LE:1 D1E x/X branches match original x86 including alternate prefix and case");

        using var octalDocument = GameData.Read<JsonDocument>("res://tests/fixtures/c27-format-octal.json");
        var octalFixture = octalDocument.RootElement;
        using var octalDigest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        foreach (var entry in octalFixture.GetProperty("cases").EnumerateArray())
        {
            var values = entry.EnumerateArray().ToArray();
            var descriptor = new byte[32];
            BinaryPrimitives.WriteInt32LittleEndian(descriptor.AsSpan(4), values[2].GetInt32());
            BinaryPrimitives.WriteInt32LittleEndian(descriptor.AsSpan(8), values[3].GetInt32());
            descriptor[0x14] = (byte)values[4].GetInt32();
            descriptor[0x15] = (byte)'o';
            descriptor[0x16] = (byte)values[5].GetInt32();
            var result = OriginalFormatDecimal.Format(descriptor, values[1].GetUInt32());
            var output = new byte[24];
            result.Text.CopyTo(output, 0);
            octalDigest.AppendData(output);
            octalDigest.AppendData(descriptor.AsSpan(0, 28));
            BinaryPrimitives.WriteUInt32LittleEndian(pointer, 0x4104);
            octalDigest.AppendData(pointer);
            BinaryPrimitives.WriteUInt32LittleEndian(pointer, 0x2000 + result.ReturnOffset);
            octalDigest.AppendData(pointer);
        }
        Check(Convert.ToHexStringLower(octalDigest.GetHashAndReset()) == octalFixture.GetProperty("output_sha256").GetString(),
            "LE:1 D1E o branch matches original x86 including in-buffer alternate prefix");

        using var pointerDocument = GameData.Read<JsonDocument>("res://tests/fixtures/c27-format-pointer.json");
        var pointerFixture = pointerDocument.RootElement;
        using var pointerDigest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        foreach (var entry in pointerFixture.GetProperty("cases").EnumerateArray())
        {
            var values = entry.EnumerateArray().ToArray();
            var descriptor = new byte[32];
            BinaryPrimitives.WriteInt32LittleEndian(descriptor.AsSpan(4), values[4].GetInt32());
            BinaryPrimitives.WriteInt32LittleEndian(descriptor.AsSpan(8), values[5].GetInt32());
            descriptor[0x14] = (byte)values[1].GetInt32();
            descriptor[0x15] = (byte)values[0].GetString()![0];
            descriptor[0x16] = (byte)values[6].GetInt32();
            var result = OriginalFormatPointer.Format(descriptor, values[2].GetUInt32(), values[3].GetUInt32());
            var output = new byte[20];
            result.Text.CopyTo(output, 0);
            pointerDigest.AppendData(output);
            pointerDigest.AppendData(descriptor.AsSpan(0, 28));
            BinaryPrimitives.WriteUInt32LittleEndian(pointer, 0x4100 + result.ArgumentBytes);
            pointerDigest.AppendData(pointer);
            BinaryPrimitives.WriteUInt32LittleEndian(pointer, 0x2000);
            pointerDigest.AppendData(pointer);
        }
        Check(Convert.ToHexStringLower(pointerDigest.GetHashAndReset()) == pointerFixture.GetProperty("output_sha256").GetString(),
            "LE:1 D1E p/P pointer branches match original x86 including far pointers");
    }
}
