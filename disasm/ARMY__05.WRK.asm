; ARMY__05.WRK 882 bytes, linear sweep (capstone), offsets object-relative

; ==== 0: Bird script: init, step with the wound effect and the unit step table [ported] (army05-bird-0)
     0  84e4                     test ah, ah
     2  7406                     je 0xa
     4  80fc01                   cmp ah, 1
     7  740e                     je 0x17
     9  c3                       ret 
     A  c6470f07                 mov byte ptr [edi + 0xf], 7
     E  80672d0f                 and byte ptr [edi + 0x2d], 0xf
    12  804f2d60                 or byte ptr [edi + 0x2d], 0x60
    16  c3                       ret 
    17  f6461480                 test byte ptr [esi + 0x14], 0x80
    1B  740a                     je 0x27
    1D  8066147f                 and byte ptr [esi + 0x14], 0x7f
    21  6467ff161d00             call dword ptr fs:[0x1d]
    27  b800000000               mov eax, 0
    2C  bbff070000               mov ebx, 0x7ff
    31  6467ff162901             call dword ptr fs:[0x129]
    37  6467ff16dd00             call dword ptr fs:[0xdd]
    3D  6467ff16e100             call dword ptr fs:[0xe1]
    43  1b00                     sbb eax, dword ptr [eax]
    45  0000                     add byte ptr [eax], al
    47  2100                     and dword ptr [eax], eax
    49  0000                     add byte ptr [eax], al
    4B  27                       daa 
    4C  0000                     add byte ptr [eax], al
    4E  0018                     add byte ptr [eax], bl
    50  0000                     add byte ptr [eax], al
    52  0018                     add byte ptr [eax], bl
    54  0000                     add byte ptr [eax], al
    56  0018                     add byte ptr [eax], bl
    58  0000                     add byte ptr [eax], al
    5A  0032                     add byte ptr [edx], dh
    5C  c0c364                   rol bl, 0x64

; ==== 5E: JMP FS:[177] → LE:1 12B29 [partial] (cx-c76-05-5e) (starts inside the previous instruction: the linear sweep is misaligned here)
    5F  67ff267701               jmp dword ptr [0x177]
    64  6467ff265f01             jmp dword ptr fs:[0x15f]
    6A  6467ff267301             jmp dword ptr fs:[0x173]

; ==== 70: Bird generator: a bird while fewer than four per generator [ported] (army05-generator-70)
    70  84e4                     test ah, ah
    72  7406                     je 0x7a
    74  80fc01                   cmp ah, 1
    77  7402                     je 0x7b
    79  c3                       ret 
    7A  c3                       ret 
    7B  6467f6061000ff           test byte ptr fs:[0x10], 0xff
    82  7565                     jne 0xe9
    84  6467ff166d00             call dword ptr fs:[0x6d]
    8A  8b790e                   mov edi, dword ptr [ecx + 0xe]
    8D  6467033e0800             add edi, dword ptr fs:[8]
    93  8b6909                   mov ebp, dword ptr [ecx + 9]
    96  6467032e0800             add ebp, dword ptr fs:[8]
    9C  33c9                     xor ecx, ecx
    9E  33d2                     xor edx, edx
    A0  eb11                     jmp 0xb3
    A2  807f0e00                 cmp byte ptr [edi + 0xe], 0
    A6  7501                     jne 0xa9
    A8  41                       inc ecx
    A9  807f0e01                 cmp byte ptr [edi + 0xe], 1
    AD  7501                     jne 0xb0
    AF  42                       inc edx
    B0  037f10                   add edi, dword ptr [edi + 0x10]
    B3  3bfd                     cmp edi, ebp
    B5  75eb                     jne 0xa2
    B7  c1e202                   shl edx, 2
    BA  3bca                     cmp ecx, edx
    BC  732b                     jae 0xe9
    BE  b000                     mov al, 0
    C0  8a26                     mov ah, byte ptr [esi]
    C2  6467ff166b01             call dword ptr fs:[0x16b]
    C8  741f                     je 0xe9
    CA  8afb                     mov bh, bl
    CC  8ad8                     mov bl, al
    CE  8ac4                     mov al, ah
    D0  8a6603                   mov ah, byte ptr [esi + 3]
    D3  6467ff164500             call dword ptr fs:[0x45]
    D9  8bf7                     mov esi, edi
    DB  8bc6                     mov eax, esi
    DD  64672b060800             sub eax, dword ptr fs:[8]
    E3  6467ff169b01             call dword ptr fs:[0x19b]
    E9  c3                       ret 

; ==== EA: Wolf script with the hunting handler 13F [ported] (army05-wolf-ea)
    EA  84e4                     test ah, ah
    EC  7406                     je 0xf4
    EE  80fc01                   cmp ah, 1
    F1  740f                     je 0x102
    F3  c3                       ret 
    F4  c6470f07                 mov byte ptr [edi + 0xf], 7
    F8  6467ff160901             call dword ptr fs:[0x109]
    FE  88472e                   mov byte ptr [edi + 0x2e], al
   101  c3                       ret 
   102  f6461480                 test byte ptr [esi + 0x14], 0x80
   106  740a                     je 0x112
   108  8066147f                 and byte ptr [esi + 0x14], 0x7f
   10C  6467ff161d00             call dword ptr fs:[0x1d]
   112  6467ff16dd00             call dword ptr fs:[0xdd]
   118  6467ff16e100             call dword ptr fs:[0xe1]
   11E  2100                     and dword ptr [eax], eax
   120  0000                     add byte ptr [eax], al
   122  1b00                     sbb eax, dword ptr [eax]
   124  0000                     add byte ptr [eax], al
   126  8400                     test byte ptr [eax], al
   128  0000                     add byte ptr [eax], al
   12A  1800                     sbb byte ptr [eax], al
   12C  0000                     add byte ptr [eax], al
   12E  1800                     sbb byte ptr [eax], al
   130  0000                     add byte ptr [eax], al
   132  1800                     sbb byte ptr [eax], al
   134  0000                     add byte ptr [eax], al
   136  32c0                     xor al, al
   138  c3                       ret 
   139  6467ff26e900             jmp dword ptr fs:[0xe9]
   13F  b802000000               mov eax, 2
   144  bbff070000               mov ebx, 0x7ff
   149  6467ff162901             call dword ptr fs:[0x129]
   14F  f6462e07                 test byte ptr [esi + 0x2e], 7
   153  7547                     jne 0x19c
   155  6467ff166d00             call dword ptr fs:[0x6d]
   15B  ff7112                   push dword ptr [ecx + 0x12]
   15E  c74112ffffffff           mov dword ptr [ecx + 0x12], 0xffffffff
   165  0fb64603                 movzx eax, byte ptr [esi + 3]
   169  0fb34112                 btr dword ptr [ecx + 0x12], eax
   16D  32c0                     xor al, al
   16F  51                       push ecx
   170  6467ff167b01             call dword ptr fs:[0x17b]
   176  59                       pop ecx
   177  8f4112                   pop dword ptr [ecx + 0x12]
   17A  7420                     je 0x19c
   17C  6467ff167100             call dword ptr fs:[0x71]
   182  f7424008000000           test dword ptr [edx + 0x40], 8
   189  7511                     jne 0x19c
   18B  64672b3e0800             sub edi, dword ptr fs:[8]
   191  897e1c                   mov dword ptr [esi + 0x1c], edi
   194  80661407                 and byte ptr [esi + 0x14], 7
   198  804e1450                 or byte ptr [esi + 0x14], 0x50
   19C  6467ff26ed00             jmp dword ptr fs:[0xed]
   1A2  6467ff26f100             jmp dword ptr fs:[0xf1]

; ==== 1A8: Bear script: death sound of the killer, hunting handler 239 [ported] (army05-bear-1a8)
   1A8  84e4                     test ah, ah
   1AA  7406                     je 0x1b2
   1AC  80fc01                   cmp ah, 1
   1AF  740f                     je 0x1c0
   1B1  c3                       ret 
   1B2  c6470f07                 mov byte ptr [edi + 0xf], 7
   1B6  6467ff160901             call dword ptr fs:[0x109]
   1BC  88472e                   mov byte ptr [edi + 0x2e], al
   1BF  c3                       ret 
   1C0  f6461480                 test byte ptr [esi + 0x14], 0x80
   1C4  740a                     je 0x1d0
   1C6  8066147f                 and byte ptr [esi + 0x14], 0x7f
   1CA  6467ff161d00             call dword ptr fs:[0x1d]
   1D0  807e1900                 cmp byte ptr [esi + 0x19], 0
   1D4  7536                     jne 0x20c
   1D6  6467ff166d00             call dword ptr fs:[0x6d]
   1DC  ff7112                   push dword ptr [ecx + 0x12]
   1DF  c74112ffffffff           mov dword ptr [ecx + 0x12], 0xffffffff
   1E6  0fb64603                 movzx eax, byte ptr [esi + 3]
   1EA  0fb34112                 btr dword ptr [ecx + 0x12], eax
   1EE  32c0                     xor al, al
   1F0  51                       push ecx
   1F1  6467ff167b01             call dword ptr fs:[0x17b]
   1F7  59                       pop ecx
   1F8  8f4112                   pop dword ptr [ecx + 0x12]
   1FB  740f                     je 0x20c
   1FD  56                       push esi
   1FE  8bf7                     mov esi, edi
   200  b8c8030000               mov eax, 0x3c8
   205  6467ff16b301             call dword ptr fs:[0x1b3]
   20B  5e                       pop esi
   20C  6467ff16dd00             call dword ptr fs:[0xdd]
   212  6467ff16e100             call dword ptr fs:[0xe1]
   218  2100                     and dword ptr [eax], eax
   21A  0000                     add byte ptr [eax], al
   21C  1b00                     sbb eax, dword ptr [eax]
   21E  0000                     add byte ptr [eax], al
   220  8400                     test byte ptr [eax], al
   222  0000                     add byte ptr [eax], al
   224  1800                     sbb byte ptr [eax], al
   226  0000                     add byte ptr [eax], al
   228  1800                     sbb byte ptr [eax], al
   22A  0000                     add byte ptr [eax], al
   22C  1800                     sbb byte ptr [eax], al
   22E  0000                     add byte ptr [eax], al
   230  32c0                     xor al, al
   232  c3                       ret 
   233  6467ff26e900             jmp dword ptr fs:[0xe9]
   239  b802000000               mov eax, 2
   23E  bbff070000               mov ebx, 0x7ff
   243  6467ff162901             call dword ptr fs:[0x129]
   249  f6462e07                 test byte ptr [esi + 0x2e], 7
   24D  7547                     jne 0x296
   24F  6467ff166d00             call dword ptr fs:[0x6d]
   255  ff7112                   push dword ptr [ecx + 0x12]
   258  c74112ffffffff           mov dword ptr [ecx + 0x12], 0xffffffff
   25F  0fb64603                 movzx eax, byte ptr [esi + 3]
   263  0fb34112                 btr dword ptr [ecx + 0x12], eax
   267  32c0                     xor al, al
   269  51                       push ecx
   26A  6467ff167b01             call dword ptr fs:[0x17b]
   270  59                       pop ecx
   271  8f4112                   pop dword ptr [ecx + 0x12]
   274  7420                     je 0x296
   276  6467ff167100             call dword ptr fs:[0x71]
   27C  f7424008000000           test dword ptr [edx + 0x40], 8
   283  7511                     jne 0x296
   285  64672b3e0800             sub edi, dword ptr fs:[8]
   28B  897e1c                   mov dword ptr [esi + 0x1c], edi
   28E  80661407                 and byte ptr [esi + 0x14], 7
   292  804e1450                 or byte ptr [esi + 0x14], 0x50
   296  6467ff26ed00             jmp dword ptr fs:[0xed]
   29C  6467ff26f100             jmp dword ptr fs:[0xf1]

; ==== 2A2: Second wolf: wound effect handler 2F7 [ported] (army05-wolf-2a2)
   2A2  84e4                     test ah, ah
   2A4  7406                     je 0x2ac
   2A6  80fc01                   cmp ah, 1
   2A9  740f                     je 0x2ba
   2AB  c3                       ret 
   2AC  c6470f07                 mov byte ptr [edi + 0xf], 7
   2B0  6467ff160901             call dword ptr fs:[0x109]
   2B6  88472e                   mov byte ptr [edi + 0x2e], al
   2B9  c3                       ret 
   2BA  f6461480                 test byte ptr [esi + 0x14], 0x80
   2BE  740a                     je 0x2ca
   2C0  8066147f                 and byte ptr [esi + 0x14], 0x7f
   2C4  6467ff161d00             call dword ptr fs:[0x1d]
   2CA  6467ff16dd00             call dword ptr fs:[0xdd]
   2D0  6467ff16e100             call dword ptr fs:[0xe1]
   2D6  2100                     and dword ptr [eax], eax
   2D8  0000                     add byte ptr [eax], al
   2DA  1b00                     sbb eax, dword ptr [eax]
   2DC  0000                     add byte ptr [eax], al
   2DE  37                       aaa 
   2DF  0000                     add byte ptr [eax], al
   2E1  0018                     add byte ptr [eax], bl
   2E3  0000                     add byte ptr [eax], al
   2E5  0018                     add byte ptr [eax], bl
   2E7  0000                     add byte ptr [eax], al
   2E9  0018                     add byte ptr [eax], bl
   2EB  0000                     add byte ptr [eax], al
   2ED  0032                     add byte ptr [edx], dh
   2EF  c0c364                   rol bl, 0x64

; ==== 2F1: JMP FS:[E9] → LE:1 8273 [partial] (cx-c76-05-2f1) (starts inside the previous instruction: the linear sweep is misaligned here)
   2F2  67ff26e900               jmp dword ptr [0xe9]
   2F7  b802000000               mov eax, 2
   2FC  bbff070000               mov ebx, 0x7ff
   301  6467ff162901             call dword ptr fs:[0x129]
   307  6467ff26ed00             jmp dword ptr fs:[0xed]
   30D  6467ff26f100             jmp dword ptr fs:[0xf1]

; ==== 313: Remains of a creature: frame by the heading, countdown 258h, 4 stages [ported] (army05-remains-313)
   313  80fc01                   cmp ah, 1
   316  7441                     je 0x359
   318  53                       push ebx
   319  8bf7                     mov esi, edi
   31B  6467ff16a100             call dword ptr fs:[0xa1]
   321  5b                       pop ebx
   322  7409                     je 0x32d
   324  f7424002000000           test dword ptr [edx + 0x40], 2
   32B  7504                     jne 0x331
   32D  3c02                     cmp al, 2
   32F  743d                     je 0x36e
   331  8bfe                     mov edi, esi
   333  8a4303                   mov al, byte ptr [ebx + 3]
   336  884702                   mov byte ptr [edi + 2], al
   339  8a4325                   mov al, byte ptr [ebx + 0x25]
   33C  83e006                   and eax, 6
   33F  8d0445d4000000           lea eax, [eax*2 + 0xd4]
   346  66894703                 mov word ptr [edi + 3], ax
   34A  c7471858020000           mov dword ptr [edi + 0x18], 0x258
   351  c60700                   mov byte ptr [edi], 0
   354  c6471704                 mov byte ptr [edi + 0x17], 4
   358  c3                       ret 
   359  ff4e18                   dec dword ptr [esi + 0x18]
   35C  7513                     jne 0x371
   35E  c7461858020000           mov dword ptr [esi + 0x18], 0x258
   365  66ff4603                 inc word ptr [esi + 3]
   369  fe4e17                   dec byte ptr [esi + 0x17]
   36C  7503                     jne 0x371
   36E  c606ff                   mov byte ptr [esi], 0xff
   371  c3                       ret 
