; ARMY__01.WRK 4951 bytes, linear sweep (capstone), offsets object-relative

; ==== 0: Standard unit script (swordsman): init, step, voice [ported] (army__01-unit-script-0)
     0  84e4                     test ah, ah
     2  7412                     je 0x16
     4  80fc01                   cmp ah, 1
     7  7427                     je 0x30
     9  80fc02                   cmp ah, 2
     C  7401                     je 0xf
     E  c3                       ret 
     F  6467ff16d100             call dword ptr fs:[0xd1]
    15  c3                       ret 
    16  c6470f0f                 mov byte ptr [edi + 0xf], 0xf
    1A  8bf7                     mov esi, edi
    1C  8ac3                     mov al, bl
    1E  6467ff164d00             call dword ptr fs:[0x4d]
    24  8bfe                     mov edi, esi
    26  6467ff160901             call dword ptr fs:[0x109]
    2C  88472e                   mov byte ptr [edi + 0x2e], al
    2F  c3                       ret 
    30  f6461480                 test byte ptr [esi + 0x14], 0x80
    34  740a                     je 0x40
    36  8066147f                 and byte ptr [esi + 0x14], 0x7f
    3A  6467ff161d00             call dword ptr fs:[0x1d]
    40  6467ff16dd00             call dword ptr fs:[0xdd]
    46  6467ff16e100             call dword ptr fs:[0xe1]
    4C  2100                     and dword ptr [eax], eax
    4E  0000                     add byte ptr [eax], al
    50  1b00                     sbb eax, dword ptr [eax]
    52  0000                     add byte ptr [eax], al
    54  27                       daa 
    55  0000                     add byte ptr [eax], al
    57  002d00000018             add byte ptr [0x18000000], ch
    5D  0000                     add byte ptr [eax], al
    5F  0018                     add byte ptr [eax], bl
    61  0000                     add byte ptr [eax], al
    63  0032                     add byte ptr [edx], dh
    65  c0c364                   rol bl, 0x64

; ==== 67: JMP FS:[E9] → LE:1 8273 [partial] (cx-c76-01-67) (starts inside the previous instruction: the linear sweep is misaligned here)
    68  67ff26e900               jmp dword ptr [0xe9]
    6D  6467ff26ed00             jmp dword ptr fs:[0xed]
    73  6467ff26f100             jmp dword ptr fs:[0xf1]
    79  6467ff26f500             jmp dword ptr fs:[0xf5]

; ==== 7F: Standard unit script (archer): init, step, voice [ported] (army__01-unit-script-7f)
    7F  84e4                     test ah, ah
    81  7412                     je 0x95
    83  80fc01                   cmp ah, 1
    86  7427                     je 0xaf
    88  80fc02                   cmp ah, 2
    8B  7401                     je 0x8e
    8D  c3                       ret 
    8E  6467ff16d100             call dword ptr fs:[0xd1]
    94  c3                       ret 
    95  c6470f0f                 mov byte ptr [edi + 0xf], 0xf
    99  8bf7                     mov esi, edi
    9B  8ac3                     mov al, bl
    9D  6467ff164d00             call dword ptr fs:[0x4d]
    A3  8bfe                     mov edi, esi
    A5  6467ff160901             call dword ptr fs:[0x109]
    AB  88472e                   mov byte ptr [edi + 0x2e], al
    AE  c3                       ret 
    AF  f6461480                 test byte ptr [esi + 0x14], 0x80
    B3  740a                     je 0xbf
    B5  8066147f                 and byte ptr [esi + 0x14], 0x7f
    B9  6467ff161d00             call dword ptr fs:[0x1d]
    BF  6467ff16dd00             call dword ptr fs:[0xdd]
    C5  6467ff16e100             call dword ptr fs:[0xe1]
    CB  2100                     and dword ptr [eax], eax
    CD  0000                     add byte ptr [eax], al
    CF  1b00                     sbb eax, dword ptr [eax]
    D1  0000                     add byte ptr [eax], al
    D3  27                       daa 
    D4  0000                     add byte ptr [eax], al
    D6  002d00000018             add byte ptr [0x18000000], ch
    DC  0000                     add byte ptr [eax], al
    DE  0018                     add byte ptr [eax], bl
    E0  0000                     add byte ptr [eax], al
    E2  0032                     add byte ptr [edx], dh
    E4  c0c364                   rol bl, 0x64

; ==== E6: JMP FS:[E9] → LE:1 8273 [partial] (cx-c76-01-e6) (starts inside the previous instruction: the linear sweep is misaligned here)
    E7  67ff26e900               jmp dword ptr [0xe9]
    EC  6467ff26ed00             jmp dword ptr fs:[0xed]
    F2  6467ff26f100             jmp dword ptr fs:[0xf1]
    F8  6467ff26f500             jmp dword ptr fs:[0xf5]

; ==== FE: Building A: init, step, voice, visitor test, table AH=6, six state handlers [ported] (army__01-building-fe)
    FE  84e4                     test ah, ah
   100  7415                     je 0x117
   102  80fc01                   cmp ah, 1
   105  7450                     je 0x157
   107  80fc02                   cmp ah, 2
   10A  741a                     je 0x126
   10C  80fc05                   cmp ah, 5
   10F  742a                     je 0x13b
   111  80fc06                   cmp ah, 6
   114  7417                     je 0x12d
   116  c3                       ret 
   117  b8ffffffff               mov eax, 0xffffffff
   11C  884727                   mov byte ptr [edi + 0x27], al
   11F  894722                   mov dword ptr [edi + 0x22], eax
   122  884726                   mov byte ptr [edi + 0x26], al
   125  c3                       ret 
   126  6467ff16cd00             call dword ptr fs:[0xcd]
   12C  c3                       ret 
   12D  bae4000000               mov edx, 0xe4
   132  e800000000               call 0x137
   137  58                       pop eax
   138  03d0                     add edx, eax
   13A  c3                       ret 
   13B  8a4203                   mov al, byte ptr [edx + 3]
   13E  3a4603                   cmp al, byte ptr [esi + 3]
   141  7511                     jne 0x154
   143  8bfa                     mov edi, edx
   145  6467ff167100             call dword ptr fs:[0x71]
   14B  f7424000000200           test dword ptr [edx + 0x40], 0x20000
   152  755e                     jne 0x1b2
   154  0cff                     or al, 0xff
   156  c3                       ret 
   157  f6461480                 test byte ptr [esi + 0x14], 0x80
   15B  7410                     je 0x16d
   15D  8066147f                 and byte ptr [esi + 0x14], 0x7f
   161  6467ff161d00             call dword ptr fs:[0x1d]
   167  6467ff168500             call dword ptr fs:[0x85]
   16D  6467ff162101             call dword ptr fs:[0x121]
   173  6467ff164100             call dword ptr fs:[0x41]
   179  7600                     jbe 0x17b
   17B  0000                     add byte ptr [eax], al
   17D  3c00                     cmp al, 0
   17F  0000                     add byte ptr [eax], al
   181  3900                     cmp dword ptr [eax], eax
   183  0000                     add byte ptr [eax], al
   185  8a00                     mov al, byte ptr [eax]
   187  0000                     add byte ptr [eax], al
   189  c20000                   ret 0
   18C  00ce                     add dh, cl
   18E  0000                     add byte ptr [eax], al
   190  007521                   add byte ptr [ebp + 0x21], dh
   193  8b4608                   mov eax, dword ptr [esi + 8]
   196  8b4e04                   mov ecx, dword ptr [esi + 4]
   199  c1e805                   shr eax, 5
   19C  c1e905                   shr ecx, 5
   19F  8ae8                     mov ch, al
   1A1  8a6603                   mov ah, byte ptr [esi + 3]
   1A4  6467ff169701             call dword ptr fs:[0x197]
   1AA  c64622ff                 mov byte ptr [esi + 0x22], 0xff
   1AE  c64627ff                 mov byte ptr [esi + 0x27], 0xff
   1B2  32c0                     xor al, al
   1B4  c3                       ret 
   1B5  6467ff163d00             call dword ptr fs:[0x3d]
   1BB  75f7                     jne 0x1b4
   1BD  c6460f24                 mov byte ptr [esi + 0xf], 0x24
   1C1  84db                     test bl, bl
   1C3  75ed                     jne 0x1b2
   1C5  66f746170001             test word ptr [esi + 0x17], 0x100
   1CB  75e5                     jne 0x1b2
   1CD  8a06                     mov al, byte ptr [esi]
   1CF  b31d                     mov bl, 0x1d
   1D1  b701                     mov bh, 1
   1D3  8b4e04                   mov ecx, dword ptr [esi + 4]
   1D6  8b5608                   mov edx, dword ptr [esi + 8]
   1D9  83e905                   sub ecx, 5
   1DC  83ea4a                   sub edx, 0x4a
   1DF  56                       push esi
   1E0  6467ff161900             call dword ptr fs:[0x19]
   1E6  5e                       pop esi
   1E7  66814e170001             or word ptr [esi + 0x17], 0x100
   1ED  ebc3                     jmp 0x1b2
   1EF  804e0f10                 or byte ptr [esi + 0xf], 0x10
   1F3  807e22ff                 cmp byte ptr [esi + 0x22], 0xff
   1F7  7504                     jne 0x1fd
   1F9  80660fef                 and byte ptr [esi + 0xf], 0xef
   1FD  f6d3                     not bl
   1FF  f6c340                   test bl, 0x40
   202  c3                       ret 
   203  ba0d000000               mov edx, 0xd
   208  6467ff165100             call dword ptr fs:[0x51]
   20E  c74622ffffffff           mov dword ptr [esi + 0x22], 0xffffffff
   215  c64626ff                 mov byte ptr [esi + 0x26], 0xff
   219  eb97                     jmp 0x1b2
   21B  0000                     add byte ptr [eax], al
   21D  0000                     add byte ptr [eax], al
   21F  0000                     add byte ptr [eax], al
   221  800369                   add byte ptr [ebx], 0x69
   224  030a                     add ecx, dword ptr [edx]
   226  0d0f060a04               or eax, 0x40a060f
   22B  8403                     test byte ptr [ebx], al
   22D  0a06                     or al, byte ptr [esi]
   22F  96                       xchg esi, eax
   230  03140e                   add edx, dword ptr [esi + ecx]
   233  2a06                     sub al, byte ptr [esi]
   235  140f                     adc al, 0xf
   237  3c06                     cmp al, 6
   239  0aff                     or bh, bh
   23B  bad5ffffff               mov edx, 0xffffffd5
   240  6467ff164900             call dword ptr fs:[0x49]
   246  c3                       ret 
   247  6467ff262d01             jmp dword ptr fs:[0x12d]

; ==== 24D: Building B: init, step, voice, table AH=6, six state handlers [ported] (army__01-building-24d)
   24D  84e4                     test ah, ah
   24F  7410                     je 0x261
   251  80fc01                   cmp ah, 1
   254  742f                     je 0x285
   256  80fc02                   cmp ah, 2
   259  7415                     je 0x270
   25B  80fc06                   cmp ah, 6
   25E  7417                     je 0x277
   260  c3                       ret 
   261  b8ffffffff               mov eax, 0xffffffff
   266  884727                   mov byte ptr [edi + 0x27], al
   269  894722                   mov dword ptr [edi + 0x22], eax
   26C  884726                   mov byte ptr [edi + 0x26], al
   26F  c3                       ret 
   270  6467ff16cd00             call dword ptr fs:[0xcd]
   276  c3                       ret 
   277  bab5000000               mov edx, 0xb5
   27C  e800000000               call 0x281
   281  58                       pop eax
   282  03d0                     add edx, eax
   284  c3                       ret 
   285  f6461480                 test byte ptr [esi + 0x14], 0x80
   289  7410                     je 0x29b
   28B  8066147f                 and byte ptr [esi + 0x14], 0x7f
   28F  6467ff161d00             call dword ptr fs:[0x1d]
   295  6467ff168500             call dword ptr fs:[0x85]
   29B  6467ff164100             call dword ptr fs:[0x41]
   2A1  7500                     jne 0x2a3
   2A3  0000                     add byte ptr [eax], al
   2A5  2500000022               and eax, 0x22000000
   2AA  0000                     add byte ptr [eax], al
   2AC  0022                     add byte ptr [edx], ah
   2AE  0000                     add byte ptr [eax], al
   2B0  0089000000ad             add byte ptr [ecx - 0x53000000], cl
   2B6  0000                     add byte ptr [eax], al
   2B8  00750a                   add byte ptr [ebp + 0xa], dh
   2BB  c64622ff                 mov byte ptr [esi + 0x22], 0xff
   2BF  c64627ff                 mov byte ptr [esi + 0x27], 0xff
   2C3  32c0                     xor al, al
   2C5  c3                       ret 
   2C6  6467ff163d00             call dword ptr fs:[0x3d]
   2CC  75f7                     jne 0x2c5
   2CE  c6460f24                 mov byte ptr [esi + 0xf], 0x24
   2D2  84db                     test bl, bl
   2D4  75ed                     jne 0x2c3
   2D6  66f746170001             test word ptr [esi + 0x17], 0x100
   2DC  75e5                     jne 0x2c3
   2DE  8a06                     mov al, byte ptr [esi]
   2E0  b31d                     mov bl, 0x1d
   2E2  b701                     mov bh, 1
   2E4  8b4e04                   mov ecx, dword ptr [esi + 4]
   2E7  8b5608                   mov edx, dword ptr [esi + 8]
   2EA  83e903                   sub ecx, 3
   2ED  83ea14                   sub edx, 0x14
   2F0  50                       push eax
   2F1  53                       push ebx
   2F2  51                       push ecx
   2F3  52                       push edx
   2F4  56                       push esi
   2F5  6467ff161900             call dword ptr fs:[0x19]
   2FB  5e                       pop esi
   2FC  5a                       pop edx
   2FD  59                       pop ecx
   2FE  5b                       pop ebx
   2FF  58                       pop eax
   300  83c123                   add ecx, 0x23
   303  83ea0b                   sub edx, 0xb
   306  56                       push esi
   307  6467ff161900             call dword ptr fs:[0x19]
   30D  5e                       pop esi
   30E  66814e170001             or word ptr [esi + 0x17], 0x100
   314  ebad                     jmp 0x2c3
   316  804e0f10                 or byte ptr [esi + 0xf], 0x10
   31A  807e22ff                 cmp byte ptr [esi + 0x22], 0xff
   31E  7504                     jne 0x324
   320  80660fef                 and byte ptr [esi + 0xf], 0xef
   324  f6d3                     not bl
   326  f6c340                   test bl, 0x40
   329  c3                       ret 
   32A  ba01000000               mov edx, 1
   32F  6467ff164900             call dword ptr fs:[0x49]
   335  c3                       ret 
   336  0000                     add byte ptr [eax], al
   338  0000                     add byte ptr [eax], al
   33A  0000                     add byte ptr [eax], al
   33C  80013a                   add byte ptr [ecx], 0x3a
   33F  020a                     add cl, byte ptr [edx]
   341  0000                     add byte ptr [eax], al
   343  000a                     add byte ptr [edx], cl
   345  051d010a0c               add eax, 0xc0a011d
   34A  3a02                     cmp al, byte ptr [edx]
   34C  0aff                     or bh, bh
   34E  6467ff262d01             jmp dword ptr fs:[0x12d]

; ==== 354: Building C: step with the participant counter, six state handlers [ported] (army__01-building-354)
   354  84e4                     test ah, ah
   356  7406                     je 0x35e
   358  80fc01                   cmp ah, 1
   35B  7402                     je 0x35f
   35D  c3                       ret 
   35E  c3                       ret 
   35F  f6461480                 test byte ptr [esi + 0x14], 0x80
   363  7416                     je 0x37b
   365  8066147f                 and byte ptr [esi + 0x14], 0x7f
   369  6467ff161d00             call dword ptr fs:[0x1d]
   36F  6467ff166d00             call dword ptr fs:[0x6d]
   375  8b4778                   mov eax, dword ptr [edi + 0x78]
   378  01412c                   add dword ptr [ecx + 0x2c], eax
   37B  6467ff164100             call dword ptr fs:[0x41]
   381  40                       inc eax
   382  0000                     add byte ptr [eax], al
   384  003a                     add byte ptr [edx], bh
   386  0000                     add byte ptr [eax], al
   388  0037                     add byte ptr [edi], dh
   38A  0000                     add byte ptr [eax], al
   38C  0037                     add byte ptr [edi], dh
   38E  0000                     add byte ptr [eax], al
   390  0037                     add byte ptr [edi], dh
   392  0000                     add byte ptr [eax], al
   394  006600                   add byte ptr [esi], ah
   397  0000                     add byte ptr [eax], al
   399  751f                     jne 0x3ba
   39B  6467ff166d00             call dword ptr fs:[0x6d]
   3A1  8a4746                   mov al, byte ptr [edi + 0x46]
   3A4  38461a                   cmp byte ptr [esi + 0x1a], al
   3A7  7e0f                     jle 0x3b8
   3A9  8b4778                   mov eax, dword ptr [edi + 0x78]
   3AC  29412c                   sub dword ptr [ecx + 0x2c], eax
   3AF  7307                     jae 0x3b8
   3B1  c7412c00000000           mov dword ptr [ecx + 0x2c], 0
   3B8  32c0                     xor al, al
   3BA  c3                       ret 
   3BB  6467ff263d00             jmp dword ptr fs:[0x3d]
   3C1  53                       push ebx
   3C2  b805000000               mov eax, 5
   3C7  bb1f030000               mov ebx, 0x31f
   3CC  6467ff162901             call dword ptr fs:[0x129]
   3D2  b30b                     mov bl, 0xb
   3D4  b70f                     mov bh, 0xf
   3D6  b903000000               mov ecx, 3
   3DB  bae4ffffff               mov edx, 0xffffffe4
   3E0  5b                       pop ebx
   3E1  f6d3                     not bl
   3E3  f6c340                   test bl, 0x40
   3E6  c3                       ret 
   3E7  6467ff262d01             jmp dword ptr fs:[0x12d]

; ==== 3ED: Building D: init, step, voice, table AH=6, six state handlers [ported] (army__01-building-3ed)
   3ED  84e4                     test ah, ah
   3EF  7410                     je 0x401
   3F1  80fc01                   cmp ah, 1
   3F4  742f                     je 0x425
   3F6  80fc02                   cmp ah, 2
   3F9  7415                     je 0x410
   3FB  80fc06                   cmp ah, 6
   3FE  7417                     je 0x417
   400  c3                       ret 
   401  b8ffffffff               mov eax, 0xffffffff
   406  884727                   mov byte ptr [edi + 0x27], al
   409  894722                   mov dword ptr [edi + 0x22], eax
   40C  884726                   mov byte ptr [edi + 0x26], al
   40F  c3                       ret 
   410  6467ff16cd00             call dword ptr fs:[0xcd]
   416  c3                       ret 
   417  baa5000000               mov edx, 0xa5
   41C  e800000000               call 0x421
   421  58                       pop eax
   422  03d0                     add edx, eax
   424  c3                       ret 
   425  f6461480                 test byte ptr [esi + 0x14], 0x80
   429  7410                     je 0x43b
   42B  8066147f                 and byte ptr [esi + 0x14], 0x7f
   42F  6467ff161d00             call dword ptr fs:[0x1d]
   435  6467ff168500             call dword ptr fs:[0x85]
   43B  6467ff164100             call dword ptr fs:[0x41]
   441  3300                     xor eax, dword ptr [eax]
   443  0000                     add byte ptr [eax], al
   445  2500000022               and eax, 0x22000000
   44A  0000                     add byte ptr [eax], al
   44C  006d00                   add byte ptr [ebp], ch
   44F  0000                     add byte ptr [eax], al
   451  9d                       popfd 
   452  0000                     add byte ptr [eax], al
   454  00a900000075             add byte ptr [ecx + 0x75000000], ch
   45A  0ac6                     or al, dh
   45C  46                       inc esi
   45D  22ff                     and bh, bh
   45F  c64627ff                 mov byte ptr [esi + 0x27], 0xff
   463  32c0                     xor al, al
   465  c3                       ret 
   466  6467ff163d00             call dword ptr fs:[0x3d]
   46C  75f7                     jne 0x465
   46E  c6460f24                 mov byte ptr [esi + 0xf], 0x24
   472  ebef                     jmp 0x463
   474  53                       push ebx
   475  b806000000               mov eax, 6
   47A  bb1f010000               mov ebx, 0x11f
   47F  6467ff162901             call dword ptr fs:[0x129]
   485  b38b                     mov bl, 0x8b
   487  b70f                     mov bh, 0xf
   489  b920000000               mov ecx, 0x20
   48E  baceffffff               mov edx, 0xffffffce
   493  6467ff169900             call dword ptr fs:[0x99]
   499  5b                       pop ebx
   49A  804e0f10                 or byte ptr [esi + 0xf], 0x10
   49E  807e22ff                 cmp byte ptr [esi + 0x22], 0xff
   4A2  7504                     jne 0x4a8
   4A4  80660fef                 and byte ptr [esi + 0xf], 0xef
   4A8  f6d3                     not bl
   4AA  f6c340                   test bl, 0x40
   4AD  c3                       ret 
   4AE  ba0d000000               mov edx, 0xd
   4B3  6467ff165100             call dword ptr fs:[0x51]
   4B9  c74622ffffffff           mov dword ptr [esi + 0x22], 0xffffffff
   4C0  c64626ff                 mov byte ptr [esi + 0x26], 0xff
   4C4  eb9d                     jmp 0x463
   4C6  0000                     add byte ptr [eax], al
   4C8  0000                     add byte ptr [eax], al
   4CA  0000                     add byte ptr [eax], al
   4CC  800842                   or byte ptr [eax], 0x42
   4CF  0501098905               add eax, 0x5890901
   4D4  010a                     add dword ptr [edx], ecx
   4D6  f305140b0306             add eax, 0x6030b14
   4DC  01ff                     add edi, edi
   4DE  baddffffff               mov edx, 0xffffffdd
   4E3  6467ff164900             call dword ptr fs:[0x49]
   4E9  c3                       ret 
   4EA  6467ff262d01             jmp dword ptr fs:[0x12d]

; ==== 4F0: Standard unit script (horseman): init, step, voice [ported] (army__01-unit-script-4f0)
   4F0  84e4                     test ah, ah
   4F2  7412                     je 0x506
   4F4  80fc01                   cmp ah, 1
   4F7  7427                     je 0x520
   4F9  80fc02                   cmp ah, 2
   4FC  7401                     je 0x4ff
   4FE  c3                       ret 
   4FF  6467ff16d100             call dword ptr fs:[0xd1]
   505  c3                       ret 
   506  c6470f07                 mov byte ptr [edi + 0xf], 7
   50A  8bf7                     mov esi, edi
   50C  8ac3                     mov al, bl
   50E  6467ff164d00             call dword ptr fs:[0x4d]
   514  8bfe                     mov edi, esi
   516  6467ff160901             call dword ptr fs:[0x109]
   51C  88472e                   mov byte ptr [edi + 0x2e], al
   51F  c3                       ret 
   520  f6461480                 test byte ptr [esi + 0x14], 0x80
   524  740a                     je 0x530
   526  8066147f                 and byte ptr [esi + 0x14], 0x7f
   52A  6467ff161d00             call dword ptr fs:[0x1d]
   530  6467ff16dd00             call dword ptr fs:[0xdd]
   536  6467ff16e100             call dword ptr fs:[0xe1]
   53C  2100                     and dword ptr [eax], eax
   53E  0000                     add byte ptr [eax], al
   540  1b00                     sbb eax, dword ptr [eax]
   542  0000                     add byte ptr [eax], al
   544  27                       daa 
   545  0000                     add byte ptr [eax], al
   547  0018                     add byte ptr [eax], bl
   549  0000                     add byte ptr [eax], al
   54B  0018                     add byte ptr [eax], bl
   54D  0000                     add byte ptr [eax], al
   54F  0018                     add byte ptr [eax], bl
   551  0000                     add byte ptr [eax], al
   553  0032                     add byte ptr [edx], dh
   555  c0c364                   rol bl, 0x64

; ==== 557: JMP FS:[E9] → LE:1 8273 [partial] (cx-c76-01-557) (starts inside the previous instruction: the linear sweep is misaligned here)
   558  67ff26e900               jmp dword ptr [0xe9]
   55D  6467ff26ed00             jmp dword ptr fs:[0xed]
   563  6467ff26f100             jmp dword ptr fs:[0xf1]

; ==== 569: Fence (569) and bridge (61E) sections: init, step, action table [ported] (army__01-fenceA-569)
   569  84e4                     test ah, ah
   56B  7406                     je 0x573
   56D  80fc01                   cmp ah, 1
   570  7473                     je 0x5e5
   572  c3                       ret 
   573  8bf7                     mov esi, edi
   575  6467ff161d00             call dword ptr fs:[0x1d]
   57B  ba03000000               mov edx, 3
   580  32c0                     xor al, al
   582  b4ff                     mov ah, 0xff
   584  6467ff165500             call dword ptr fs:[0x55]
   58A  8bfe                     mov edi, esi
   58C  c3                       ret 
   58D  0000                     add byte ptr [eax], al
   58F  00440040                 add byte ptr [eax + eax + 0x40], al
   593  000401                   add byte ptr [ecx + eax], al
   596  d001                     rol byte ptr [ecx], 1
   598  50                       push eax
   599  026102                   add ah, byte ptr [ecx + 2]
   59C  41                       inc ecx
   59D  030d03050416             add ecx, dword ptr [0x16040503]
   5A3  0414                     add al, 0x14
   5A5  0511051005               add eax, 0x5100511
   5AA  010581059105             add dword ptr [0x5910581], eax
   5B0  30053105b105             xor byte ptr [0x5b10531], al
   5B6  180519050305             sbb byte ptr [0x5030519], al
   5BC  13051b059905             adc eax, dword ptr [0x599051b]
   5C2  3306                     xor eax, dword ptr [esi]
   5C4  3406                     xor al, 6
   5C6  3606                     push es
   5C8  7606                     jbe 0x5d0
   5CA  3c07                     cmp al, 7
   5CC  58                       pop eax
   5CD  07                       pop es
   5CE  d807                     fadd dword ptr [edi]
   5D0  dc07                     fadd qword ptr [edi]
   5D2  7808                     js 0x5dc
   5D4  43                       inc ebx
   5D5  086308                   or byte ptr [ebx + 8], ah
   5D8  c3                       ret 
   5D9  086709                   or byte ptr [edi + 9], ah
   5DC  8509                     test dword ptr [ecx], ecx
   5DE  8d09                     lea ecx, [ecx]
   5E0  8709                     xchg dword ptr [ecx], ecx
   5E2  cdff                     int 0xff
   5E4  fff6                     push esi
   5E6  46                       inc esi
   5E7  1480                     adc al, 0x80
   5E9  740a                     je 0x5f5
   5EB  8066147f                 and byte ptr [esi + 0x14], 0x7f
   5EF  6467ff161d00             call dword ptr fs:[0x1d]
   5F5  6467ff164100             call dword ptr fs:[0x41]
   5FB  1a00                     sbb al, byte ptr [eax]
   5FD  0000                     add byte ptr [eax], al
   5FF  1d0000001a               sbb eax, 0x1a000000
   604  0000                     add byte ptr [eax], al
   606  001a                     add byte ptr [edx], bl
   608  0000                     add byte ptr [eax], al
   60A  001a                     add byte ptr [edx], bl
   60C  0000                     add byte ptr [eax], al
   60E  001a                     add byte ptr [edx], bl
   610  0000                     add byte ptr [eax], al
   612  007502                   add byte ptr [ebp + 2], dh
   615  32c0                     xor al, al
   617  c3                       ret 
   618  6467ff263d00             jmp dword ptr fs:[0x3d]
   61E  84e4                     test ah, ah
   620  7406                     je 0x628
   622  80fc01                   cmp ah, 1
   625  7442                     je 0x669
   627  c3                       ret 
   628  8bf7                     mov esi, edi
   62A  6467ff161d00             call dword ptr fs:[0x1d]
   630  ba03000000               mov edx, 3
   635  32c0                     xor al, al
   637  b455                     mov ah, 0x55
   639  6467ff165500             call dword ptr fs:[0x55]
   63F  8bfe                     mov edi, esi
   641  c3                       ret 
   642  0000                     add byte ptr [eax], al
   644  0011                     add byte ptr [ecx], dl
   646  0110                     add dword ptr [eax], edx
   648  0201                     add al, byte ptr [ecx]
   64A  034004                   add eax, dword ptr [eax + 4]
   64D  0405                     add al, 5
   64F  44                       inc esp
   650  06                       push es
   651  55                       push ebp
   652  06                       push es
   653  54                       push esp
   654  06                       push es
   655  51                       push ecx
   656  06                       push es
   657  45                       inc ebp
   658  06                       push es
   659  1506500644               adc eax, 0x44065006
   65E  06                       push es
   65F  1406                     adc al, 6
   661  41                       inc ecx
   662  06                       push es
   663  1106                     adc dword ptr [esi], eax
   665  05ffffc3f6               add eax, 0xf6c3ffff
   66A  46                       inc esi
   66B  1480                     adc al, 0x80
   66D  740a                     je 0x679
   66F  8066147f                 and byte ptr [esi + 0x14], 0x7f
   673  6467ff161d00             call dword ptr fs:[0x1d]
   679  6467ff164100             call dword ptr fs:[0x41]
   67F  2300                     and eax, dword ptr [eax]
   681  0000                     add byte ptr [eax], al
   683  1d0000001a               sbb eax, 0x1a000000
   688  0000                     add byte ptr [eax], al
   68A  001a                     add byte ptr [edx], bl
   68C  0000                     add byte ptr [eax], al
   68E  001a                     add byte ptr [edx], bl
   690  0000                     add byte ptr [eax], al
   692  001a                     add byte ptr [edx], bl
   694  0000                     add byte ptr [eax], al
   696  007502                   add byte ptr [ebp + 2], dh
   699  32c0                     xor al, al
   69B  c3                       ret 
   69C  6467ff263d00             jmp dword ptr fs:[0x3d]
   6A2  8a461a                   mov al, byte ptr [esi + 0x1a]
   6A5  3a4746                   cmp al, byte ptr [edi + 0x46]
   6A8  7eef                     jle 0x699
   6AA  8a4619                   mov al, byte ptr [esi + 0x19]
   6AD  3a4746                   cmp al, byte ptr [edi + 0x46]
   6B0  7fe7                     jg 0x699
   6B2  8b4e04                   mov ecx, dword ptr [esi + 4]
   6B5  c1e905                   shr ecx, 5
   6B8  8b4608                   mov eax, dword ptr [esi + 8]
   6BB  c1e805                   shr eax, 5
   6BE  8ae8                     mov ch, al
   6C0  ba02020000               mov edx, 0x202
   6C5  b8ff000000               mov eax, 0xff
   6CA  b302                     mov bl, 2
   6CC  6467ff166900             call dword ptr fs:[0x69]
   6D2  ebc5                     jmp 0x699

; ==== 6D4: Tower script: init, step with FS:9D (ranged attack), visitor test, state handlers [ported] (army__01-building-6d4)
   6D4  84e4                     test ah, ah
   6D6  7429                     je 0x701
   6D8  80fc01                   cmp ah, 1
   6DB  7425                     je 0x702
   6DD  80fc05                   cmp ah, 5
   6E0  7401                     je 0x6e3
   6E2  c3                       ret 
   6E3  b800100000               mov eax, 0x1000
   6E8  807e1923                 cmp byte ptr [esi + 0x19], 0x23
   6EC  770d                     ja 0x6fb
   6EE  8bfa                     mov edi, edx
   6F0  6467ff167100             call dword ptr fs:[0x71]
   6F6  8b4240                   mov eax, dword ptr [edx + 0x40]
   6F9  f7d0                     not eax
   6FB  a900100000               test eax, 0x1000
   700  c3                       ret 
   701  c3                       ret 
   702  f6461480                 test byte ptr [esi + 0x14], 0x80
   706  740a                     je 0x712
   708  8066147f                 and byte ptr [esi + 0x14], 0x7f
   70C  6467ff161d00             call dword ptr fs:[0x1d]
   712  6467ff16bd00             call dword ptr fs:[0xbd]
   718  6467ff164100             call dword ptr fs:[0x41]
   71E  53                       push ebx
   71F  0000                     add byte ptr [eax], al
   721  001d0000001a             add byte ptr [0x1a000000], bl
   727  0000                     add byte ptr [eax], al
   729  001a                     add byte ptr [edx], bl
   72B  0000                     add byte ptr [eax], al
   72D  001a                     add byte ptr [edx], bl
   72F  0000                     add byte ptr [eax], al
   731  007c0000                 add byte ptr [eax + eax], bh
   735  007502                   add byte ptr [ebp + 2], dh
   738  32c0                     xor al, al
   73A  c3                       ret 
   73B  6467ff163d00             call dword ptr fs:[0x3d]
   741  75f7                     jne 0x73a
   743  84db                     test bl, bl
   745  75f1                     jne 0x738
   747  66f746170001             test word ptr [esi + 0x17], 0x100
   74D  75e9                     jne 0x738
   74F  8a06                     mov al, byte ptr [esi]
   751  b31d                     mov bl, 0x1d
   753  b701                     mov bh, 1
   755  8b4e04                   mov ecx, dword ptr [esi + 4]
   758  8b5608                   mov edx, dword ptr [esi + 8]
   75B  83e906                   sub ecx, 6
   75E  83ea2f                   sub edx, 0x2f
   761  56                       push esi
   762  6467ff161900             call dword ptr fs:[0x19]
   768  5e                       pop esi
   769  66814e170001             or word ptr [esi + 0x17], 0x100
   76F  ebc7                     jmp 0x738
   771  f6c340                   test bl, 0x40
   774  75c2                     jne 0x738
   776  6467ff169d00             call dword ptr fs:[0x9d]
   77C  0cff                     or al, 0xff
   77E  c3                       ret 

; ==== 77F: TowerTail [ported] (cx-c62-77f)
   77F  f6c340                   test bl, 0x40
   782  74b4                     je 0x738
   784  66816617fffe             and word ptr [esi + 0x17], 0xfeff
   78A  f6460f02                 test byte ptr [esi + 0xf], 2
   78E  74a8                     je 0x738
   790  806614c7                 and byte ptr [esi + 0x14], 0xc7
   794  804e1448                 or byte ptr [esi + 0x14], 0x48
   798  eb9e                     jmp 0x738

; ==== 79A: Tower script: tail call of the state 5 handler [ported] (army__01-building-79a)
   79A  6467ff262d01             jmp dword ptr fs:[0x12d]

; ==== 7A0: Countdown script 7A0: init, step with the 80h redraw effects and the state machine on +14 [ported] (army__01-building-7a0)
   7A0  84e4                     test ah, ah
   7A2  7406                     je 0x7aa
   7A4  80fc01                   cmp ah, 1
   7A7  740e                     je 0x7b7
   7A9  c3                       ret 
   7AA  c6470f04                 mov byte ptr [edi + 0xf], 4
   7AE  c6470c0a                 mov byte ptr [edi + 0xc], 0xa
   7B2  c6471404                 mov byte ptr [edi + 0x14], 4
   7B6  c3                       ret 
   7B7  807e1900                 cmp byte ptr [esi + 0x19], 0
   7BB  0f8ead000000             jle 0x86e
   7C1  f6461480                 test byte ptr [esi + 0x14], 0x80
   7C5  7539                     jne 0x800
   7C7  807e1919                 cmp byte ptr [esi + 0x19], 0x19
   7CB  7f11                     jg 0x7de
   7CD  807e0f00                 cmp byte ptr [esi + 0xf], 0
   7D1  740b                     je 0x7de
   7D3  c6460f00                 mov byte ptr [esi + 0xf], 0
   7D7  b003                     mov al, 3
   7D9  e9a8000000               jmp 0x886
   7DE  6467ff168d00             call dword ptr fs:[0x8d]
   7E4  8a4614                   mov al, byte ptr [esi + 0x14]
   7E7  a840                     test al, 0x40
   7E9  0f858f000000             jne 0x87e
   7EF  2407                     and al, 7
   7F1  7449                     je 0x83c
   7F3  3c02                     cmp al, 2
   7F5  7446                     je 0x83d
   7F7  3c03                     cmp al, 3
   7F9  7454                     je 0x84f
   7FB  3c04                     cmp al, 4
   7FD  7468                     je 0x867
   7FF  c3                       ret 
   800  c6461404                 mov byte ptr [esi + 0x14], 4
   804  c6461932                 mov byte ptr [esi + 0x19], 0x32
   808  6467ff161d00             call dword ptr fs:[0x1d]
   80E  b30a                     mov bl, 0xa
   810  b701                     mov bh, 1
   812  8a06                     mov al, byte ptr [esi]
   814  8b4e04                   mov ecx, dword ptr [esi + 4]
   817  8b5608                   mov edx, dword ptr [esi + 8]
   81A  83e923                   sub ecx, 0x23
   81D  83c208                   add edx, 8
   820  50                       push eax
   821  53                       push ebx
   822  51                       push ecx
   823  52                       push edx
   824  56                       push esi
   825  6467ff161900             call dword ptr fs:[0x19]
   82B  5e                       pop esi
   82C  5a                       pop edx
   82D  59                       pop ecx
   82E  5b                       pop ebx
   82F  58                       pop eax
   830  83c142                   add ecx, 0x42
   833  56                       push esi
   834  6467ff161900             call dword ptr fs:[0x19]
   83A  5e                       pop esi
   83B  c3                       ret 
   83C  c3                       ret 
   83D  c6460f18                 mov byte ptr [esi + 0xf], 0x18
   841  6467ff169100             call dword ptr fs:[0x91]
   847  b000                     mov al, 0
   849  f6c340                   test bl, 0x40
   84C  7538                     jne 0x886
   84E  c3                       ret 
   84F  807e0f00                 cmp byte ptr [esi + 0xf], 0
   853  7404                     je 0x859
   855  c6460f14                 mov byte ptr [esi + 0xf], 0x14
   859  6467ff169500             call dword ptr fs:[0x95]
   85F  b000                     mov al, 0
   861  f6c340                   test bl, 0x40
   864  7520                     jne 0x886
   866  c3                       ret 
   867  6467ff16c100             call dword ptr fs:[0xc1]
   86D  c3                       ret 
   86E  fe4e19                   dec byte ptr [esi + 0x19]
   871  807e19fa                 cmp byte ptr [esi + 0x19], 0xfa
   875  77c5                     ja 0x83c
   877  6467ff161500             call dword ptr fs:[0x15]
   87D  c3                       ret 
   87E  8a4614                   mov al, byte ptr [esi + 0x14]
   881  c0e803                   shr al, 3
   884  2407                     and al, 7
   886  884614                   mov byte ptr [esi + 0x14], al
   889  32e4                     xor ah, ah
   88B  886615                   mov byte ptr [esi + 0x15], ah
   88E  886623                   mov byte ptr [esi + 0x23], ah
   891  e948ffffff               jmp 0x7de

; ==== 896: Building script 896: step, visitor test, state handlers with the waiting handler FS:79 [ported] (army__01-building-896)
   896  84e4                     test ah, ah
   898  742b                     je 0x8c5
   89A  80fc01                   cmp ah, 1
   89D  742b                     je 0x8ca
   89F  80fc05                   cmp ah, 5
   8A2  7401                     je 0x8a5
   8A4  c3                       ret 
   8A5  8bfa                     mov edi, edx
   8A7  6467ff167100             call dword ptr fs:[0x71]
   8AD  8b4240                   mov eax, dword ptr [edx + 0x40]
   8B0  a900100000               test eax, 0x1000
   8B5  7403                     je 0x8ba
   8B7  32c0                     xor al, al
   8B9  c3                       ret 
   8BA  25000f0000               and eax, 0xf00
   8BF  3d00030000               cmp eax, 0x300
   8C4  c3                       ret 
   8C5  c6472364                 mov byte ptr [edi + 0x23], 0x64
   8C9  c3                       ret 
   8CA  f6461480                 test byte ptr [esi + 0x14], 0x80
   8CE  740a                     je 0x8da
   8D0  8066147f                 and byte ptr [esi + 0x14], 0x7f
   8D4  6467ff161d00             call dword ptr fs:[0x1d]
   8DA  6467ff16bd00             call dword ptr fs:[0xbd]
   8E0  6467ff164100             call dword ptr fs:[0x41]
   8E6  2300                     and eax, dword ptr [eax]
   8E8  0000                     add byte ptr [eax], al
   8EA  1d0000001a               sbb eax, 0x1a000000
   8EF  0000                     add byte ptr [eax], al
   8F1  001a                     add byte ptr [edx], bl
   8F3  0000                     add byte ptr [eax], al
   8F5  001a                     add byte ptr [edx], bl
   8F7  0000                     add byte ptr [eax], al
   8F9  009a00000075             add byte ptr [edx + 0x75000000], bl
   8FF  0232                     add dh, byte ptr [edx]
   901  c0c364                   rol bl, 0x64
   904  67ff263d00               jmp dword ptr [0x3d]
   909  f6c340                   test bl, 0x40
   90C  75f2                     jne 0x900
   90E  8a4746                   mov al, byte ptr [edi + 0x46]
   911  384619                   cmp byte ptr [esi + 0x19], al
   914  7e67                     jle 0x97d
   916  b800000000               mov eax, 0
   91B  bb0f000000               mov ebx, 0xf
   920  6467ff162901             call dword ptr fs:[0x129]
   926  807e2400                 cmp byte ptr [esi + 0x24], 0
   92A  7418                     je 0x944
   92C  fe4e23                   dec byte ptr [esi + 0x23]
   92F  7513                     jne 0x944
   931  8a4779                   mov al, byte ptr [edi + 0x79]
   934  884623                   mov byte ptr [esi + 0x23], al
   937  fe4e24                   dec byte ptr [esi + 0x24]
   93A  6467ff166d00             call dword ptr fs:[0x6d]
   940  83411c0a                 add dword ptr [ecx + 0x1c], 0xa
   944  57                       push edi
   945  6467ff167900             call dword ptr fs:[0x79]
   94B  59                       pop ecx
   94C  742f                     je 0x97d
   94E  66f746174000             test word ptr [esi + 0x17], 0x40
   954  741d                     je 0x973
   956  f7424000000200           test dword ptr [edx + 0x40], 0x20000
   95D  7414                     je 0x973
   95F  807f3103                 cmp byte ptr [edi + 0x31], 3
   963  750e                     jne 0x973
   965  66836717bf               and word ptr [edi + 0x17], 0xffbf
   96A  c6473100                 mov byte ptr [edi + 0x31], 0
   96E  fe4624                   inc byte ptr [esi + 0x24]
   971  eb05                     jmp 0x978
   973  66834f1720               or word ptr [edi + 0x17], 0x20
   978  66836617bf               and word ptr [esi + 0x17], 0xffbf
   97D  0cff                     or al, 0xff
   97F  c3                       ret 
   980  6467ff262d01             jmp dword ptr fs:[0x12d]

; ==== 986: Building script 986: init, step, voice, table AH=6, six state handlers [ported] (army__01-building-986)
   986  84e4                     test ah, ah
   988  7410                     je 0x99a
   98A  80fc01                   cmp ah, 1
   98D  742f                     je 0x9be
   98F  80fc02                   cmp ah, 2
   992  7415                     je 0x9a9
   994  80fc06                   cmp ah, 6
   997  7417                     je 0x9b0
   999  c3                       ret 
   99A  b8ffffffff               mov eax, 0xffffffff
   99F  884727                   mov byte ptr [edi + 0x27], al
   9A2  894722                   mov dword ptr [edi + 0x22], eax
   9A5  884726                   mov byte ptr [edi + 0x26], al
   9A8  c3                       ret 
   9A9  6467ff16cd00             call dword ptr fs:[0xcd]
   9AF  c3                       ret 
   9B0  baab000000               mov edx, 0xab
   9B5  e800000000               call 0x9ba
   9BA  58                       pop eax
   9BB  03d0                     add edx, eax
   9BD  c3                       ret 
   9BE  f6461480                 test byte ptr [esi + 0x14], 0x80
   9C2  740a                     je 0x9ce
   9C4  8066147f                 and byte ptr [esi + 0x14], 0x7f
   9C8  6467ff161d00             call dword ptr fs:[0x1d]
   9CE  6467ff164100             call dword ptr fs:[0x41]
   9D4  5f                       pop edi
   9D5  0000                     add byte ptr [eax], al
   9D7  002500000022             add byte ptr [0x22000000], ah
   9DD  0000                     add byte ptr [eax], al
   9DF  0022                     add byte ptr [edx], ah
   9E1  0000                     add byte ptr [eax], al
   9E3  00850000009d             add byte ptr [ebp - 0x63000000], al
   9E9  0000                     add byte ptr [eax], al
   9EB  00750a                   add byte ptr [ebp + 0xa], dh
   9EE  c64622ff                 mov byte ptr [esi + 0x22], 0xff
   9F2  c64627ff                 mov byte ptr [esi + 0x27], 0xff
   9F6  32c0                     xor al, al
   9F8  c3                       ret 
   9F9  6467ff163d00             call dword ptr fs:[0x3d]
   9FF  75f7                     jne 0x9f8
   A01  c6460f24                 mov byte ptr [esi + 0xf], 0x24
   A05  84db                     test bl, bl
   A07  75ed                     jne 0x9f6
   A09  66f746170001             test word ptr [esi + 0x17], 0x100
   A0F  75e5                     jne 0x9f6
   A11  8a06                     mov al, byte ptr [esi]
   A13  b31d                     mov bl, 0x1d
   A15  b701                     mov bh, 1
   A17  8b4e04                   mov ecx, dword ptr [esi + 4]
   A1A  8b5608                   mov edx, dword ptr [esi + 8]
   A1D  83c102                   add ecx, 2
   A20  83ea0a                   sub edx, 0xa
   A23  56                       push esi
   A24  6467ff161900             call dword ptr fs:[0x19]
   A2A  5e                       pop esi
   A2B  66814e170001             or word ptr [esi + 0x17], 0x100
   A31  ebc3                     jmp 0x9f6
   A33  53                       push ebx
   A34  b807000000               mov eax, 7
   A39  bb1f010000               mov ebx, 0x11f
   A3E  6467ff162901             call dword ptr fs:[0x129]
   A44  5b                       pop ebx
   A45  804e0f10                 or byte ptr [esi + 0xf], 0x10
   A49  807e22ff                 cmp byte ptr [esi + 0x22], 0xff
   A4D  7504                     jne 0xa53
   A4F  80660fef                 and byte ptr [esi + 0xf], 0xef
   A53  f6d3                     not bl
   A55  f6c340                   test bl, 0x40
   A58  c3                       ret 
   A59  ba01000000               mov edx, 1
   A5E  6467ff164900             call dword ptr fs:[0x49]
   A64  c3                       ret 
   A65  0000                     add byte ptr [eax], al
   A67  0000                     add byte ptr [eax], al
   A69  0000                     add byte ptr [eax], al
   A6B  8007b1                   add byte ptr [edi], 0xb1
   A6E  0314ff                   add edx, dword ptr [edi + edi*8]
   A71  6467ff262d01             jmp dword ptr fs:[0x12d]

; ==== A77: Worker (peasant): init, step, voice, AH=7 takes the cargo [ported] (army__01-worker-a77)
   A77  84e4                     test ah, ah
   A79  7417                     je 0xa92
   A7B  80fc01                   cmp ah, 1
   A7E  744a                     je 0xaca
   A80  80fc02                   cmp ah, 2
   A83  7406                     je 0xa8b
   A85  80fc07                   cmp ah, 7
   A88  7426                     je 0xab0
   A8A  c3                       ret 
   A8B  6467ff16d100             call dword ptr fs:[0xd1]
   A91  c3                       ret 
   A92  c64720ff                 mov byte ptr [edi + 0x20], 0xff
   A96  c6470f1f                 mov byte ptr [edi + 0xf], 0x1f
   A9A  8bf7                     mov esi, edi
   A9C  8ac3                     mov al, bl
   A9E  6467ff164d00             call dword ptr fs:[0x4d]
   AA4  8bfe                     mov edi, esi
   AA6  6467ff160901             call dword ptr fs:[0x109]
   AAC  88472e                   mov byte ptr [edi + 0x2e], al
   AAF  c3                       ret 
   AB0  807e3100                 cmp byte ptr [esi + 0x31], 0
   AB4  754a                     jne 0xb00
   AB6  884631                   mov byte ptr [esi + 0x31], al
   AB9  3c03                     cmp al, 3
   ABB  745c                     je 0xb19
   ABD  3c01                     cmp al, 1
   ABF  7474                     je 0xb35
   AC1  3c02                     cmp al, 2
   AC3  7470                     je 0xb35
   AC5  c6463100                 mov byte ptr [esi + 0x31], 0
   AC9  c3                       ret 
   ACA  f6461480                 test byte ptr [esi + 0x14], 0x80
   ACE  740a                     je 0xada
   AD0  8066147f                 and byte ptr [esi + 0x14], 0x7f
   AD4  6467ff161d00             call dword ptr fs:[0x1d]
   ADA  6467ff16dd00             call dword ptr fs:[0xdd]
   AE0  6467ff16e100             call dword ptr fs:[0xe1]
   AE6  2100                     and dword ptr [eax], eax
   AE8  0000                     add byte ptr [eax], al
   AEA  1b00                     sbb eax, dword ptr [eax]
   AEC  0000                     add byte ptr [eax], al
   AEE  27                       daa 
   AEF  0000                     add byte ptr [eax], al
   AF1  002d00000063             add byte ptr [0x63000000], ch
   AF7  0000                     add byte ptr [eax], al
   AF9  0018                     add byte ptr [eax], bl
   AFB  0000                     add byte ptr [eax], al
   AFD  0032                     add byte ptr [edx], dh
   AFF  c0c364                   rol bl, 0x64

; ==== B01: JMP FS:[E9] → LE:1 8273 [partial] (cx-c76-01-b01) (starts inside the previous instruction: the linear sweep is misaligned here)
   B02  67ff26e900               jmp dword ptr [0xe9]
   B07  6467ff26ed00             jmp dword ptr fs:[0xed]
   B0D  6467ff26f100             jmp dword ptr fs:[0xf1]
   B13  6467ff26f900             jmp dword ptr fs:[0xf9]
   B19  c6460e10                 mov byte ptr [esi + 0xe], 0x10
   B1D  56                       push esi
   B1E  8bfe                     mov edi, esi
   B20  32e4                     xor ah, ah
   B22  8a5e25                   mov bl, byte ptr [esi + 0x25]
   B25  e825000000               call 0xb4f
   B2A  5e                       pop esi
   B2B  80661407                 and byte ptr [esi + 0x14], 7
   B2F  804e1460                 or byte ptr [esi + 0x14], 0x60
   B33  ebc9                     jmp 0xafe
   B35  c6460e11                 mov byte ptr [esi + 0xe], 0x11
   B39  56                       push esi
   B3A  8bfe                     mov edi, esi
   B3C  32e4                     xor ah, ah
   B3E  8a5e25                   mov bl, byte ptr [esi + 0x25]
   B41  e8d6000000               call 0xc1c
   B46  5e                       pop esi
   B47  ebb5                     jmp 0xafe
   B49  6467ff261d01             jmp dword ptr fs:[0x11d]

; ==== B4F: Worker carrying cargo 3: init, step, effect 1Bh [ported] (army__01-worker-b4f)
   B4F  84e4                     test ah, ah
   B51  7412                     je 0xb65
   B53  80fc01                   cmp ah, 1
   B56  742b                     je 0xb83
   B58  80fc02                   cmp ah, 2
   B5B  7401                     je 0xb5e
   B5D  c3                       ret 
   B5E  6467ff16d100             call dword ptr fs:[0xd1]
   B64  c3                       ret 
   B65  c64720ff                 mov byte ptr [edi + 0x20], 0xff
   B69  c6470f13                 mov byte ptr [edi + 0xf], 0x13
   B6D  8bf7                     mov esi, edi
   B6F  8ac3                     mov al, bl
   B71  6467ff164d00             call dword ptr fs:[0x4d]
   B77  8bfe                     mov edi, esi
   B79  6467ff160901             call dword ptr fs:[0x109]
   B7F  88472e                   mov byte ptr [edi + 0x2e], al
   B82  c3                       ret 
   B83  f6461480                 test byte ptr [esi + 0x14], 0x80
   B87  740a                     je 0xb93
   B89  8066147f                 and byte ptr [esi + 0x14], 0x7f
   B8D  6467ff161d00             call dword ptr fs:[0x1d]
   B93  807e1900                 cmp byte ptr [esi + 0x19], 0
   B97  7e06                     jle 0xb9f
   B99  807e3100                 cmp byte ptr [esi + 0x31], 0
   B9D  7505                     jne 0xba4
   B9F  e845000000               call 0xbe9
   BA4  6467ff16dd00             call dword ptr fs:[0xdd]
   BAA  6467ff16e100             call dword ptr fs:[0xe1]
   BB0  2100                     and dword ptr [eax], eax
   BB2  0000                     add byte ptr [eax], al
   BB4  1b00                     sbb eax, dword ptr [eax]
   BB6  0000                     add byte ptr [eax], al
   BB8  2d00000018               sub eax, 0x18000000
   BBD  0000                     add byte ptr [eax], al
   BBF  0033                     add byte ptr [ebx], dh
   BC1  0000                     add byte ptr [eax], al
   BC3  0018                     add byte ptr [eax], bl
   BC5  0000                     add byte ptr [eax], al
   BC7  0032                     add byte ptr [edx], dh
   BC9  c0c364                   rol bl, 0x64

; ==== BCB: JMP FS:[E9] → LE:1 8273 [partial] (cx-c76-01-bcb) (starts inside the previous instruction: the linear sweep is misaligned here)
   BCC  67ff26e900               jmp dword ptr [0xe9]
   BD1  66f746170100             test word ptr [esi + 0x17], 1
   BD7  7510                     jne 0xbe9
   BD9  80fb40                   cmp bl, 0x40
   BDC  c3                       ret 
   BDD  6467ff26f100             jmp dword ptr fs:[0xf1]
   BE3  6467ff26fd00             jmp dword ptr fs:[0xfd]
   BE9  c6460e0f                 mov byte ptr [esi + 0xe], 0xf
   BED  56                       push esi
   BEE  8bfe                     mov edi, esi
   BF0  32e4                     xor ah, ah
   BF2  8a5e25                   mov bl, byte ptr [esi + 0x25]
   BF5  e87dfeffff               call 0xa77
   BFA  5e                       pop esi
   BFB  807e3100                 cmp byte ptr [esi + 0x31], 0
   BFF  74c7                     je 0xbc8
   C01  c6463100                 mov byte ptr [esi + 0x31], 0
   C05  8a06                     mov al, byte ptr [esi]
   C07  b31b                     mov bl, 0x1b
   C09  b701                     mov bh, 1
   C0B  8b4e04                   mov ecx, dword ptr [esi + 4]
   C0E  8b5608                   mov edx, dword ptr [esi + 8]
   C11  56                       push esi
   C12  6467ff161900             call dword ptr fs:[0x19]
   C18  5e                       pop esi
   C19  32c0                     xor al, al
   C1B  c3                       ret 

; ==== C1C: Worker carrying cargo 1/2: init, step, effect 1Ch [ported] (army__01-worker-c1c)
   C1C  84e4                     test ah, ah
   C1E  7412                     je 0xc32
   C20  80fc01                   cmp ah, 1
   C23  742b                     je 0xc50
   C25  80fc02                   cmp ah, 2
   C28  7401                     je 0xc2b
   C2A  c3                       ret 
   C2B  6467ff16d100             call dword ptr fs:[0xd1]
   C31  c3                       ret 
   C32  c64720ff                 mov byte ptr [edi + 0x20], 0xff
   C36  c6470f13                 mov byte ptr [edi + 0xf], 0x13
   C3A  8bf7                     mov esi, edi
   C3C  8ac3                     mov al, bl
   C3E  6467ff164d00             call dword ptr fs:[0x4d]
   C44  8bfe                     mov edi, esi
   C46  6467ff160901             call dword ptr fs:[0x109]
   C4C  88472e                   mov byte ptr [edi + 0x2e], al
   C4F  c3                       ret 
   C50  f6461480                 test byte ptr [esi + 0x14], 0x80
   C54  740a                     je 0xc60
   C56  8066147f                 and byte ptr [esi + 0x14], 0x7f
   C5A  6467ff161d00             call dword ptr fs:[0x1d]
   C60  807e1900                 cmp byte ptr [esi + 0x19], 0
   C64  7e06                     jle 0xc6c
   C66  807e3100                 cmp byte ptr [esi + 0x31], 0
   C6A  7505                     jne 0xc71
   C6C  e83f000000               call 0xcb0
   C71  6467ff16dd00             call dword ptr fs:[0xdd]
   C77  6467ff16e100             call dword ptr fs:[0xe1]
   C7D  2100                     and dword ptr [eax], eax
   C7F  0000                     add byte ptr [eax], al
   C81  1b00                     sbb eax, dword ptr [eax]
   C83  0000                     add byte ptr [eax], al
   C85  1800                     sbb byte ptr [eax], al
   C87  0000                     add byte ptr [eax], al
   C89  1800                     sbb byte ptr [eax], al
   C8B  0000                     add byte ptr [eax], al
   C8D  2d00000018               sub eax, 0x18000000
   C92  0000                     add byte ptr [eax], al
   C94  0032                     add byte ptr [edx], dh
   C96  c0c364                   rol bl, 0x64

; ==== C98: JMP FS:[E9] → LE:1 8273 [partial] (cx-c76-01-c98) (starts inside the previous instruction: the linear sweep is misaligned here)
   C99  67ff26e900               jmp dword ptr [0xe9]
   C9E  66f746170100             test word ptr [esi + 0x17], 1
   CA4  750a                     jne 0xcb0
   CA6  80fb40                   cmp bl, 0x40
   CA9  c3                       ret 
   CAA  6467ff261d01             jmp dword ptr fs:[0x11d]
   CB0  c6460e0f                 mov byte ptr [esi + 0xe], 0xf
   CB4  56                       push esi
   CB5  8bfe                     mov edi, esi
   CB7  32e4                     xor ah, ah
   CB9  8a5e25                   mov bl, byte ptr [esi + 0x25]
   CBC  e8b6fdffff               call 0xa77
   CC1  5e                       pop esi
   CC2  807e3100                 cmp byte ptr [esi + 0x31], 0
   CC6  74cd                     je 0xc95
   CC8  c6463100                 mov byte ptr [esi + 0x31], 0
   CCC  8a06                     mov al, byte ptr [esi]
   CCE  b31c                     mov bl, 0x1c
   CD0  b701                     mov bh, 1
   CD2  8b4e04                   mov ecx, dword ptr [esi + 4]
   CD5  8b5608                   mov edx, dword ptr [esi + 8]
   CD8  56                       push esi
   CD9  6467ff161900             call dword ptr fs:[0x19]
   CDF  5e                       pop esi
   CE0  32c0                     xor al, al
   CE2  c3                       ret 

; ==== CE3: Building script CE3: init, step, voice, table AH=6, six state handlers [ported] (army__01-building-ce3)
   CE3  84e4                     test ah, ah
   CE5  7410                     je 0xcf7
   CE7  80fc01                   cmp ah, 1
   CEA  742f                     je 0xd1b
   CEC  80fc02                   cmp ah, 2
   CEF  7415                     je 0xd06
   CF1  80fc06                   cmp ah, 6
   CF4  7417                     je 0xd0d
   CF6  c3                       ret 
   CF7  b8ffffffff               mov eax, 0xffffffff
   CFC  884727                   mov byte ptr [edi + 0x27], al
   CFF  894722                   mov dword ptr [edi + 0x22], eax
   D02  884726                   mov byte ptr [edi + 0x26], al
   D05  c3                       ret 
   D06  6467ff16cd00             call dword ptr fs:[0xcd]
   D0C  c3                       ret 
   D0D  bab6000000               mov edx, 0xb6
   D12  e800000000               call 0xd17
   D17  58                       pop eax
   D18  03d0                     add edx, eax
   D1A  c3                       ret 
   D1B  f6461480                 test byte ptr [esi + 0x14], 0x80
   D1F  7410                     je 0xd31
   D21  8066147f                 and byte ptr [esi + 0x14], 0x7f
   D25  6467ff161d00             call dword ptr fs:[0x1d]
   D2B  6467ff168500             call dword ptr fs:[0x85]
   D31  6467ff164100             call dword ptr fs:[0x41]
   D37  7600                     jbe 0xd39
   D39  0000                     add byte ptr [eax], al
   D3B  3c00                     cmp al, 0
   D3D  0000                     add byte ptr [eax], al
   D3F  3900                     cmp dword ptr [eax], eax
   D41  0000                     add byte ptr [eax], al
   D43  3900                     cmp dword ptr [eax], eax
   D45  0000                     add byte ptr [eax], al
   D47  8a00                     mov al, byte ptr [eax]
   D49  0000                     add byte ptr [eax], al
   D4B  b200                     mov dl, 0
   D4D  0000                     add byte ptr [eax], al
   D4F  7521                     jne 0xd72
   D51  c64622ff                 mov byte ptr [esi + 0x22], 0xff
   D55  c64627ff                 mov byte ptr [esi + 0x27], 0xff
   D59  8b4608                   mov eax, dword ptr [esi + 8]
   D5C  8b4e04                   mov ecx, dword ptr [esi + 4]
   D5F  c1e805                   shr eax, 5
   D62  c1e905                   shr ecx, 5
   D65  8ae8                     mov ch, al
   D67  8a6603                   mov ah, byte ptr [esi + 3]
   D6A  6467ff169701             call dword ptr fs:[0x197]
   D70  32c0                     xor al, al
   D72  c3                       ret 
   D73  6467ff163d00             call dword ptr fs:[0x3d]
   D79  75f7                     jne 0xd72
   D7B  c6460f24                 mov byte ptr [esi + 0xf], 0x24
   D7F  84db                     test bl, bl
   D81  75ed                     jne 0xd70
   D83  66f746170001             test word ptr [esi + 0x17], 0x100
   D89  75e5                     jne 0xd70
   D8B  8a06                     mov al, byte ptr [esi]
   D8D  b31d                     mov bl, 0x1d
   D8F  b701                     mov bh, 1
   D91  8b4e04                   mov ecx, dword ptr [esi + 4]
   D94  8b5608                   mov edx, dword ptr [esi + 8]
   D97  83e902                   sub ecx, 2
   D9A  83ea43                   sub edx, 0x43
   D9D  56                       push esi
   D9E  6467ff161900             call dword ptr fs:[0x19]
   DA4  5e                       pop esi
   DA5  66814e170001             or word ptr [esi + 0x17], 0x100
   DAB  ebc3                     jmp 0xd70
   DAD  804e0f10                 or byte ptr [esi + 0xf], 0x10
   DB1  807e22ff                 cmp byte ptr [esi + 0x22], 0xff
   DB5  7504                     jne 0xdbb
   DB7  80660fef                 and byte ptr [esi + 0xf], 0xef
   DBB  f6d3                     not bl
   DBD  f6c340                   test bl, 0x40
   DC0  c3                       ret 
   DC1  ba01000000               mov edx, 1
   DC6  6467ff164900             call dword ptr fs:[0x49]
   DCC  c3                       ret 
   DCD  0000                     add byte ptr [eax], al
   DCF  0000                     add byte ptr [eax], al
   DD1  0000                     add byte ptr [eax], al
   DD3  80013a                   add byte ptr [ecx], 0x3a
   DD6  0201                     add al, byte ptr [ecx]
   DD8  0000                     add byte ptr [eax], al
   DDA  0001                     add byte ptr [ecx], al
   DDC  051d01010c               add eax, 0xc01011d
   DE1  3a02                     cmp al, byte ptr [edx]
   DE3  0107                     add dword ptr [edi], eax
   DE5  b103                     mov cl, 3
   DE7  01ff                     add edi, edi
   DE9  6467ff262d01             jmp dword ptr fs:[0x12d]

; ==== DEF: Creature spawner DEF and the breeders F64, FD1 (up to FD1+5C): init, step, creation FS:187/FS:45/FS:19B, hand-over FS:75 [ported] (army__01-spawner-def)
   DEF  84e4                     test ah, ah
   DF1  7406                     je 0xdf9
   DF3  80fc01                   cmp ah, 1
   DF6  741f                     je 0xe17
   DF8  c3                       ret 
   DF9  c6473201                 mov byte ptr [edi + 0x32], 1
   DFD  c6470f07                 mov byte ptr [edi + 0xf], 7
   E01  8bf7                     mov esi, edi
   E03  8ac3                     mov al, bl
   E05  6467ff164d00             call dword ptr fs:[0x4d]
   E0B  8bfe                     mov edi, esi
   E0D  6467ff160901             call dword ptr fs:[0x109]
   E13  88472e                   mov byte ptr [edi + 0x2e], al
   E16  c3                       ret 
   E17  f6461480                 test byte ptr [esi + 0x14], 0x80
   E1B  740a                     je 0xe27
   E1D  8066147f                 and byte ptr [esi + 0x14], 0x7f
   E21  6467ff161d00             call dword ptr fs:[0x1d]
   E27  807e3200                 cmp byte ptr [esi + 0x32], 0
   E2B  752b                     jne 0xe58
   E2D  6467f6061000ff           test byte ptr fs:[0x10], 0xff
   E34  0f85eb000000             jne 0xf25
   E3A  8a4631                   mov al, byte ptr [esi + 0x31]
   E3D  84c0                     test al, al
   E3F  0f84e0000000             je 0xf25
   E45  8a5603                   mov dl, byte ptr [esi + 3]
   E48  6467ff164701             call dword ptr fs:[0x147]
   E4E  0f85d1000000             jne 0xf25
   E54  c6463201                 mov byte ptr [esi + 0x32], 1
   E58  807e1900                 cmp byte ptr [esi + 0x19], 0
   E5C  7e0b                     jle 0xe69
   E5E  c6461964                 mov byte ptr [esi + 0x19], 0x64
   E62  66836617f8               and word ptr [esi + 0x17], 0xfff8
   E67  eb4a                     jmp 0xeb3
   E69  c6463200                 mov byte ptr [esi + 0x32], 0
   E6D  8b4e04                   mov ecx, dword ptr [esi + 4]
   E70  8b5608                   mov edx, dword ptr [esi + 8]
   E73  8a460e                   mov al, byte ptr [esi + 0xe]
   E76  8a26                     mov ah, byte ptr [esi]
   E78  b301                     mov bl, 1
   E7A  56                       push esi
   E7B  6467ff168701             call dword ptr fs:[0x187]
   E81  5e                       pop esi
   E82  0f85c7000000             jne 0xf4f
   E88  8afb                     mov bh, bl
   E8A  8ad8                     mov bl, al
   E8C  8ac4                     mov al, ah
   E8E  8a6603                   mov ah, byte ptr [esi + 3]
   E91  6467ff164500             call dword ptr fs:[0x45]
   E97  0f85b2000000             jne 0xf4f
   E9D  8a4631                   mov al, byte ptr [esi + 0x31]
   EA0  884731                   mov byte ptr [edi + 0x31], al
   EA3  8bf7                     mov esi, edi
   EA5  8bc6                     mov eax, esi
   EA7  64672b060800             sub eax, dword ptr fs:[8]
   EAD  6467ff169b01             call dword ptr fs:[0x19b]
   EB3  807e1b00                 cmp byte ptr [esi + 0x1b], 0
   EB7  7509                     jne 0xec2
   EB9  6467f6061000ff           test byte ptr fs:[0x10], 0xff
   EC0  7563                     jne 0xf25
   EC2  8a4631                   mov al, byte ptr [esi + 0x31]
   EC5  84c0                     test al, al
   EC7  745c                     je 0xf25
   EC9  8a5603                   mov dl, byte ptr [esi + 3]
   ECC  6467ff164701             call dword ptr fs:[0x147]
   ED2  7406                     je 0xeda
   ED4  c6463200                 mov byte ptr [esi + 0x32], 0
   ED8  eb4b                     jmp 0xf25
   EDA  32d2                     xor dl, dl
   EDC  8a4631                   mov al, byte ptr [esi + 0x31]
   EDF  6467ff164701             call dword ptr fs:[0x147]
   EE5  750c                     jne 0xef3
   EE7  fec2                     inc dl
   EE9  64673a164201             cmp dl, byte ptr fs:[0x142]
   EEF  75eb                     jne 0xedc
   EF1  eb32                     jmp 0xf25
   EF3  8a7603                   mov dh, byte ptr [esi + 3]
   EF6  52                       push edx
   EF7  885603                   mov byte ptr [esi + 3], dl
   EFA  bb24801400               mov ebx, 0x148024
   EFF  b800000000               mov eax, 0
   F04  6467ff167500             call dword ptr fs:[0x75]
   F0A  5a                       pop edx
   F0B  887603                   mov byte ptr [esi + 3], dh
   F0E  7415                     je 0xf25
   F10  c6461b00                 mov byte ptr [esi + 0x1b], 0
   F14  64672b3e0800             sub edi, dword ptr fs:[8]
   F1A  897e1c                   mov dword ptr [esi + 0x1c], edi
   F1D  80661407                 and byte ptr [esi + 0x14], 7
   F21  804e1450                 or byte ptr [esi + 0x14], 0x50
   F25  6467ff16dd00             call dword ptr fs:[0xdd]
   F2B  6467ff16e100             call dword ptr fs:[0xe1]
   F31  27                       daa 
   F32  0000                     add byte ptr [eax], al
   F34  0021                     add byte ptr [ecx], ah
   F36  0000                     add byte ptr [eax], al
   F38  002d0000001e             add byte ptr [0x1e000000], ch
   F3E  0000                     add byte ptr [eax], al
   F40  001e                     add byte ptr [esi], bl
   F42  0000                     add byte ptr [eax], al
   F44  001e                     add byte ptr [esi], bl
   F46  0000                     add byte ptr [eax], al
   F48  00807e19007f             add byte ptr [eax + 0x7f00197e], al
   F4E  0032                     add byte ptr [edx], dh
   F50  c0c364                   rol bl, 0x64

; ==== F52: JMP FS:[E9] → LE:1 8273 [partial] (cx-c76-01-f52) (starts inside the previous instruction: the linear sweep is misaligned here)
   F53  67ff26e900               jmp dword ptr [0xe9]
   F58  6467ff26ed00             jmp dword ptr fs:[0xed]
   F5E  6467ff26f100             jmp dword ptr fs:[0xf1]

; ==== F64: Shackled warrior (template 20): frames and liberation of a warrior [ported] (army__01-shackled-f64)
   F64  84e4                     test ah, ah
   F66  7406                     je 0xf6e
   F68  80fc01                   cmp ah, 1
   F6B  7408                     je 0xf75
   F6D  c3                       ret 
   F6E  66c747010709             mov word ptr [edi + 1], 0x907
   F74  c3                       ret 
   F75  f6461480                 test byte ptr [esi + 0x14], 0x80
   F79  740a                     je 0xf85
   F7B  8066147f                 and byte ptr [esi + 0x14], 0x7f
   F7F  6467ff161d00             call dword ptr fs:[0x1d]
   F85  6467f606100003           test byte ptr fs:[0x10], 3
   F8C  7512                     jne 0xfa0
   F8E  66ff4601                 inc word ptr [esi + 1]
   F92  66817e011209             cmp word ptr [esi + 1], 0x912
   F98  7206                     jb 0xfa0
   F9A  66c746010709             mov word ptr [esi + 1], 0x907
   FA0  807e1900                 cmp byte ptr [esi + 0x19], 0
   FA4  7f2a                     jg 0xfd0
   FA6  fe4e19                   dec byte ptr [esi + 0x19]
   FA9  807e19fa                 cmp byte ptr [esi + 0x19], 0xfa
   FAD  7721                     ja 0xfd0
   FAF  6467ff161500             call dword ptr fs:[0x15]
   FB5  8b4e04                   mov ecx, dword ptr [esi + 4]
   FB8  8b5608                   mov edx, dword ptr [esi + 8]
   FBB  8a06                     mov al, byte ptr [esi]
   FBD  b404                     mov ah, 4
   FBF  bb13010000               mov ebx, 0x113
   FC4  6467ff164500             call dword ptr fs:[0x45]
   FCA  7504                     jne 0xfd0
   FCC  c6473108                 mov byte ptr [edi + 0x31], 8
   FD0  c3                       ret 
   FD1  84e4                     test ah, ah
   FD3  7406                     je 0xfdb
   FD5  80fc01                   cmp ah, 1
   FD8  7408                     je 0xfe2
   FDA  c3                       ret 
   FDB  66c747011209             mov word ptr [edi + 1], 0x912
   FE1  c3                       ret 
   FE2  f6461480                 test byte ptr [esi + 0x14], 0x80
   FE6  740e                     je 0xff6
   FE8  c6461400                 mov byte ptr [esi + 0x14], 0
   FEC  c6461914                 mov byte ptr [esi + 0x19], 0x14
   FF0  6467ff161d00             call dword ptr fs:[0x1d]
   FF6  6467ff168d00             call dword ptr fs:[0x8d]
   FFC  807e1900                 cmp byte ptr [esi + 0x19], 0
  1000  7f2a                     jg 0x102c
  1002  fe4e19                   dec byte ptr [esi + 0x19]
  1005  807e19fa                 cmp byte ptr [esi + 0x19], 0xfa
  1009  7721                     ja 0x102c
  100B  6467ff161500             call dword ptr fs:[0x15]
  1011  8b4e04                   mov ecx, dword ptr [esi + 4]
  1014  8b5608                   mov edx, dword ptr [esi + 8]
  1017  8a06                     mov al, byte ptr [esi]
  1019  b404                     mov ah, 4
  101B  bb13010000               mov ebx, 0x113
  1020  6467ff164500             call dword ptr fs:[0x45]
  1026  7504                     jne 0x102c
  1028  c6473114                 mov byte ptr [edi + 0x31], 0x14
  102C  c3                       ret 

; ==== 102D: Debris effect 102D (frame 221h) [ported] (army__01-script-102d)
  102D  80fc01                   cmp ah, 1
  1030  0f8484000000             je 0x10ba
  1036  53                       push ebx
  1037  8bf7                     mov esi, edi
  1039  6467ff16a100             call dword ptr fs:[0xa1]
  103F  5b                       pop ebx
  1040  7409                     je 0x104b
  1042  f7424002000000           test dword ptr [edx + 0x40], 2
  1049  7508                     jne 0x1053
  104B  3c02                     cmp al, 2
  104D  0f8496000000             je 0x10e9
  1053  8bfe                     mov edi, esi
  1055  668b4301                 mov ax, word ptr [ebx + 1]
  1059  66894703                 mov word ptr [edi + 3], ax
  105D  8a4303                   mov al, byte ptr [ebx + 3]
  1060  884702                   mov byte ptr [edi + 2], al
  1063  668b4317                 mov ax, word ptr [ebx + 0x17]
  1067  8ac8                     mov cl, al
  1069  c0e802                   shr al, 2
  106C  2404                     and al, 4
  106E  8a6325                   mov ah, byte ptr [ebx + 0x25]
  1071  80e407                   and ah, 7
  1074  d0ec                     shr ah, 1
  1076  02c4                     add al, ah
  1078  884706                   mov byte ptr [edi + 6], al
  107B  c7471858020000           mov dword ptr [edi + 0x18], 0x258
  1082  c60701                   mov byte ptr [edi], 1
  1085  c6471704                 mov byte ptr [edi + 0x17], 4
  1089  80e118                   and cl, 0x18
  108C  80f918                   cmp cl, 0x18
  108F  745b                     je 0x10ec
  1091  6467ff160901             call dword ptr fs:[0x109]
  1097  8bc8                     mov ecx, eax
  1099  8bd1                     mov edx, ecx
  109B  c0ea04                   shr dl, 4
  109E  80e10f                   and cl, 0xf
  10A1  83ea07                   sub edx, 7
  10A4  83e907                   sub ecx, 7
  10A7  8a03                     mov al, byte ptr [ebx]
  10A9  b383                     mov bl, 0x83
  10AB  32ff                     xor bh, bh
  10AD  034f07                   add ecx, dword ptr [edi + 7]
  10B0  03570c                   add edx, dword ptr [edi + 0xc]
  10B3  6467ff161900             call dword ptr fs:[0x19]
  10B9  c3                       ret 
  10BA  ff4e18                   dec dword ptr [esi + 0x18]
  10BD  752d                     jne 0x10ec
  10BF  c7461858020000           mov dword ptr [esi + 0x18], 0x258
  10C6  807e1704                 cmp byte ptr [esi + 0x17], 4
  10CA  7514                     jne 0x10e0
  10CC  33c0                     xor eax, eax
  10CE  8a4606                   mov al, byte ptr [esi + 6]
  10D1  8bd8                     mov ebx, eax
  10D3  03c0                     add eax, eax
  10D5  03c3                     add eax, ebx
  10D7  0521020000               add eax, 0x221
  10DC  66894603                 mov word ptr [esi + 3], ax
  10E0  66ff4603                 inc word ptr [esi + 3]
  10E4  fe4e17                   dec byte ptr [esi + 0x17]
  10E7  7503                     jne 0x10ec
  10E9  c606ff                   mov byte ptr [esi], 0xff
  10EC  c3                       ret 

; ==== 10ED: Effect scripts: fragments 9/0Ah/16h..1Ah, animations 1Bh/1Ch, mark 1Dh, spark 1Eh [ported] (army__01-effects-10ed)
  10ED  80fc01                   cmp ah, 1
  10F0  7434                     je 0x1126
  10F2  668b4301                 mov ax, word ptr [ebx + 1]
  10F6  66894703                 mov word ptr [edi + 3], ax
  10FA  8a4303                   mov al, byte ptr [ebx + 3]
  10FD  884702                   mov byte ptr [edi + 2], al
  1100  8a4325                   mov al, byte ptr [ebx + 0x25]
  1103  83e007                   and eax, 7
  1106  d0e8                     shr al, 1
  1108  8d048500000000           lea eax, [eax*4]
  110F  0531050000               add eax, 0x531
  1114  89471c                   mov dword ptr [edi + 0x1c], eax
  1117  c7471858020000           mov dword ptr [edi + 0x18], 0x258
  111E  c60709                   mov byte ptr [edi], 9
  1121  c6471705                 mov byte ptr [edi + 0x17], 5
  1125  c3                       ret 
  1126  ff4e18                   dec dword ptr [esi + 0x18]
  1129  7520                     jne 0x114b
  112B  c7461858020000           mov dword ptr [esi + 0x18], 0x258
  1132  807e1705                 cmp byte ptr [esi + 0x17], 5
  1136  7507                     jne 0x113f
  1138  8b461c                   mov eax, dword ptr [esi + 0x1c]
  113B  66894603                 mov word ptr [esi + 3], ax
  113F  66ff4603                 inc word ptr [esi + 3]
  1143  fe4e17                   dec byte ptr [esi + 0x17]
  1146  7503                     jne 0x114b
  1148  c606ff                   mov byte ptr [esi], 0xff
  114B  c3                       ret 
  114C  80fc01                   cmp ah, 1
  114F  7417                     je 0x1168
  1151  66c747030e06             mov word ptr [edi + 3], 0x60e
  1157  c6070a                   mov byte ptr [edi], 0xa
  115A  64672b1e0800             sub ebx, dword ptr fs:[8]
  1160  895f12                   mov dword ptr [edi + 0x12], ebx
  1163  c6471118                 mov byte ptr [edi + 0x11], 0x18
  1167  c3                       ret 
  1168  8b4612                   mov eax, dword ptr [esi + 0x12]
  116B  646703060800             add eax, dword ptr fs:[8]
  1171  80781900                 cmp byte ptr [eax + 0x19], 0
  1175  7f03                     jg 0x117a
  1177  c606ff                   mov byte ptr [esi], 0xff
  117A  c3                       ret 
  117B  80fc01                   cmp ah, 1
  117E  7419                     je 0x1199
  1180  c60716                   mov byte ptr [edi], 0x16
  1183  668b4301                 mov ax, word ptr [ebx + 1]
  1187  66894703                 mov word ptr [edi + 3], ax
  118B  8a4303                   mov al, byte ptr [ebx + 3]
  118E  884702                   mov byte ptr [edi + 2], al
  1191  c7471888130000           mov dword ptr [edi + 0x18], 0x1388
  1198  c3                       ret 
  1199  ff4e18                   dec dword ptr [esi + 0x18]
  119C  7503                     jne 0x11a1
  119E  c606ff                   mov byte ptr [esi], 0xff
  11A1  c3                       ret 
  11A2  80fc01                   cmp ah, 1
  11A5  74f2                     je 0x1199
  11A7  c60717                   mov byte ptr [edi], 0x17
  11AA  ebd7                     jmp 0x1183
  11AC  80fc01                   cmp ah, 1
  11AF  74e8                     je 0x1199
  11B1  c60718                   mov byte ptr [edi], 0x18
  11B4  ebcd                     jmp 0x1183
  11B6  80fc01                   cmp ah, 1
  11B9  74de                     je 0x1199
  11BB  c60719                   mov byte ptr [edi], 0x19
  11BE  ebc3                     jmp 0x1183
  11C0  80fc01                   cmp ah, 1
  11C3  74d4                     je 0x1199
  11C5  c6071a                   mov byte ptr [edi], 0x1a
  11C8  ebb9                     jmp 0x1183
  11CA  80fc01                   cmp ah, 1
  11CD  741e                     je 0x11ed
  11CF  8a4325                   mov al, byte ptr [ebx + 0x25]
  11D2  83e007                   and eax, 7
  11D5  c0e003                   shl al, 3
  11D8  050b080000               add eax, 0x80b
  11DD  66894703                 mov word ptr [edi + 3], ax
  11E1  c6071b                   mov byte ptr [edi], 0x1b
  11E4  c6471602                 mov byte ptr [edi + 0x16], 2
  11E8  c6471707                 mov byte ptr [edi + 0x17], 7
  11EC  c3                       ret 
  11ED  807e1700                 cmp byte ptr [esi + 0x17], 0
  11F1  7412                     je 0x1205
  11F3  fe4e16                   dec byte ptr [esi + 0x16]
  11F6  7515                     jne 0x120d
  11F8  c6461602                 mov byte ptr [esi + 0x16], 2
  11FC  66ff4603                 inc word ptr [esi + 3]
  1200  fe4e17                   dec byte ptr [esi + 0x17]
  1203  eb08                     jmp 0x120d
  1205  fe4616                   inc byte ptr [esi + 0x16]
  1208  7503                     jne 0x120d
  120A  c606ff                   mov byte ptr [esi], 0xff
  120D  c3                       ret 
  120E  80fc01                   cmp ah, 1
  1211  7424                     je 0x1237
  1213  8a4325                   mov al, byte ptr [ebx + 0x25]
  1216  83e007                   and eax, 7
  1219  8d1c4500000000           lea ebx, [eax*2]
  1220  8d84c34b080000           lea eax, [ebx + eax*8 + 0x84b]
  1227  66894703                 mov word ptr [edi + 3], ax
  122B  c6071c                   mov byte ptr [edi], 0x1c
  122E  c6471602                 mov byte ptr [edi + 0x16], 2
  1232  c6471709                 mov byte ptr [edi + 0x17], 9
  1236  c3                       ret 
  1237  807e1700                 cmp byte ptr [esi + 0x17], 0
  123B  7412                     je 0x124f
  123D  fe4e16                   dec byte ptr [esi + 0x16]
  1240  7515                     jne 0x1257
  1242  c6461602                 mov byte ptr [esi + 0x16], 2
  1246  66ff4603                 inc word ptr [esi + 3]
  124A  fe4e17                   dec byte ptr [esi + 0x17]
  124D  eb08                     jmp 0x1257
  124F  fe4616                   inc byte ptr [esi + 0x16]
  1252  7503                     jne 0x1257
  1254  c606ff                   mov byte ptr [esi], 0xff
  1257  c3                       ret 
  1258  80fc01                   cmp ah, 1
  125B  7416                     je 0x1273
  125D  8a4303                   mov al, byte ptr [ebx + 3]
  1260  884702                   mov byte ptr [edi + 2], al
  1263  64672b1e0800             sub ebx, dword ptr fs:[8]
  1269  895f12                   mov dword ptr [edi + 0x12], ebx
  126C  c6071d                   mov byte ptr [edi], 0x1d
  126F  8bf7                     mov esi, edi
  1271  eb12                     jmp 0x1285
  1273  fe4e17                   dec byte ptr [esi + 0x17]
  1276  f6461701                 test byte ptr [esi + 0x17], 1
  127A  750d                     jne 0x1289
  127C  fe4616                   inc byte ptr [esi + 0x16]
  127F  807e160a                 cmp byte ptr [esi + 0x16], 0xa
  1283  7204                     jb 0x1289
  1285  c6461600                 mov byte ptr [esi + 0x16], 0
  1289  6467a10c00               mov eax, dword ptr fs:[0xc]
  128E  0fb64008                 movzx eax, byte ptr [eax + 8]
  1292  0408                     add al, 8
  1294  240e                     and al, 0xe
  1296  8d0480                   lea eax, [eax + eax*4]
  1299  024616                   add al, byte ptr [esi + 0x16]
  129C  059b080000               add eax, 0x89b
  12A1  66894603                 mov word ptr [esi + 3], ax
  12A5  8b7e12                   mov edi, dword ptr [esi + 0x12]
  12A8  6467033e0800             add edi, dword ptr fs:[8]
  12AE  66f747178000             test word ptr [edi + 0x17], 0x80
  12B4  751f                     jne 0x12d5
  12B6  807f1900                 cmp byte ptr [edi + 0x19], 0
  12BA  7e25                     jle 0x12e1
  12BC  6467ff167100             call dword ptr fs:[0x71]
  12C2  0fb6424a                 movzx eax, byte ptr [edx + 0x4a]
  12C6  02424b                   add al, byte ptr [edx + 0x4b]
  12C9  0401                     add al, 1
  12CB  66034248                 add ax, word ptr [edx + 0x48]
  12CF  66394701                 cmp word ptr [edi + 1], ax
  12D3  760f                     jbe 0x12e4
  12D5  66816717fffe             and word ptr [edi + 0x17], 0xfeff
  12DB  8bfe                     mov edi, esi
  12DD  32e4                     xor ah, ah
  12DF  eb04                     jmp 0x12e5
  12E1  c606ff                   mov byte ptr [esi], 0xff
  12E4  c3                       ret 
  12E5  80fc01                   cmp ah, 1
  12E8  7418                     je 0x1302
  12EA  66c74703eb08             mov word ptr [edi + 3], 0x8eb
  12F0  c6071e                   mov byte ptr [edi], 0x1e
  12F3  c6471600                 mov byte ptr [edi + 0x16], 0
  12F7  b004                     mov al, 4
  12F9  b304                     mov bl, 4
  12FB  6467ff16ad00             call dword ptr fs:[0xad]
  1301  c3                       ret 
  1302  fe4617                   inc byte ptr [esi + 0x17]
  1305  807e1600                 cmp byte ptr [esi + 0x16], 0
  1309  7543                     jne 0x134e
  130B  f6461701                 test byte ptr [esi + 0x17], 1
  130F  7512                     jne 0x1323
  1311  66ff4603                 inc word ptr [esi + 3]
  1315  66817e03f508             cmp word ptr [esi + 3], 0x8f5
  131B  7506                     jne 0x1323
  131D  66c74603eb08             mov word ptr [esi + 3], 0x8eb
  1323  6467ff16a500             call dword ptr fs:[0xa5]
  1329  752b                     jne 0x1356
  132B  b002                     mov al, 2
  132D  32e4                     xor ah, ah
  132F  6467ff16a900             call dword ptr fs:[0xa9]
  1335  fec8                     dec al
  1337  741a                     je 0x1353
  1339  fec8                     dec al
  133B  740f                     je 0x134c
  133D  fe4e16                   dec byte ptr [esi + 0x16]
  1340  c6460500                 mov byte ptr [esi + 5], 0
  1344  c7461200020000           mov dword ptr [esi + 0x12], 0x200
  134B  c3                       ret 
  134C  eb05                     jmp 0x1353
  134E  ff4e12                   dec dword ptr [esi + 0x12]
  1351  7503                     jne 0x1356
  1353  c606ff                   mov byte ptr [esi], 0xff
  1356  c3                       ret 
