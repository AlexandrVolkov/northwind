; ARMY__02.WRK 6930 bytes, linear sweep (capstone), offsets object-relative

; ==== 0: Standard unit script (militiaman): init, step, voice [ported] (army__02-unit-script-0)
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

; ==== 67: JMP FS:[E9] → LE:1 8273 [partial] (cx-c76-02-67) (starts inside the previous instruction: the linear sweep is misaligned here)
    68  67ff26e900               jmp dword ptr [0xe9]
    6D  6467ff26ed00             jmp dword ptr fs:[0xed]
    73  6467ff26f100             jmp dword ptr fs:[0xf1]
    79  6467ff26f500             jmp dword ptr fs:[0xf5]

; ==== 7F: Standard unit script (archer): init, step, voice [ported] (army__02-unit-script-7f)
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

; ==== E6: JMP FS:[E9] → LE:1 8273 [partial] (cx-c76-02-e6) (starts inside the previous instruction: the linear sweep is misaligned here)
    E7  67ff26e900               jmp dword ptr [0xe9]
    EC  6467ff26ed00             jmp dword ptr fs:[0xed]
    F2  6467ff26f100             jmp dword ptr fs:[0xf1]
    F8  6467ff26f500             jmp dword ptr fs:[0xf5]

; ==== FE: Building P: init, step, voice, visitor test, table AH=6, six state handlers [ported] (army__02-building-fe)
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
   12D  baea000000               mov edx, 0xea
   132  e800000000               call 0x137
   137  58                       pop eax
   138  03d0                     add edx, eax
   13A  c3                       ret 

; ==== 13B: Castle AH=5 visitor validator [ported] (castle-visitor-check)
   13B  8a4203                   mov al, byte ptr [edx + 3]
   13E  3a4603                   cmp al, byte ptr [esi + 3]
   141  7511                     jne 0x154
   143  8bfa                     mov edi, edx
   145  6467ff167100             call dword ptr fs:[0x71]
   14B  f7424000000200           test dword ptr [edx + 0x40], 0x20000
   152  7564                     jne 0x1b8
   154  0cff                     or al, 0xff
   156  c3                       ret 
   157  f6461480                 test byte ptr [esi + 0x14], 0x80
   15B  7416                     je 0x173
   15D  8066147f                 and byte ptr [esi + 0x14], 0x7f
   161  6467ff161d00             call dword ptr fs:[0x1d]
   167  6467ff168500             call dword ptr fs:[0x85]
   16D  6467ff169f01             call dword ptr fs:[0x19f]
   173  6467ff162101             call dword ptr fs:[0x121]
   179  6467ff164100             call dword ptr fs:[0x41]
   17F  7600                     jbe 0x181
   181  0000                     add byte ptr [eax], al
   183  3c00                     cmp al, 0
   185  0000                     add byte ptr [eax], al
   187  3900                     cmp dword ptr [eax], eax
   189  0000                     add byte ptr [eax], al
   18B  8a00                     mov al, byte ptr [eax]
   18D  0000                     add byte ptr [eax], al
   18F  d200                     rol byte ptr [eax], cl
   191  0000                     add byte ptr [eax], al
   193  de00                     fiadd word ptr [eax]
   195  0000                     add byte ptr [eax], al
   197  7521                     jne 0x1ba
   199  c64622ff                 mov byte ptr [esi + 0x22], 0xff
   19D  c64627ff                 mov byte ptr [esi + 0x27], 0xff
   1A1  8b4608                   mov eax, dword ptr [esi + 8]
   1A4  8b4e04                   mov ecx, dword ptr [esi + 4]
   1A7  c1e805                   shr eax, 5
   1AA  c1e905                   shr ecx, 5
   1AD  8ae8                     mov ch, al
   1AF  8a6603                   mov ah, byte ptr [esi + 3]
   1B2  6467ff169701             call dword ptr fs:[0x197]
   1B8  32c0                     xor al, al
   1BA  c3                       ret 
   1BB  6467ff163d00             call dword ptr fs:[0x3d]
   1C1  75f7                     jne 0x1ba
   1C3  c6460f24                 mov byte ptr [esi + 0xf], 0x24
   1C7  84db                     test bl, bl
   1C9  75ed                     jne 0x1b8
   1CB  66f746170001             test word ptr [esi + 0x17], 0x100
   1D1  75e5                     jne 0x1b8
   1D3  8a06                     mov al, byte ptr [esi]
   1D5  b31c                     mov bl, 0x1c
   1D7  b701                     mov bh, 1
   1D9  8b4e04                   mov ecx, dword ptr [esi + 4]
   1DC  8b5608                   mov edx, dword ptr [esi + 8]
   1DF  83e928                   sub ecx, 0x28
   1E2  83ea33                   sub edx, 0x33
   1E5  56                       push esi
   1E6  6467ff161900             call dword ptr fs:[0x19]
   1EC  5e                       pop esi
   1ED  66814e170001             or word ptr [esi + 0x17], 0x100
   1F3  ebc3                     jmp 0x1b8
   1F5  804e0f10                 or byte ptr [esi + 0xf], 0x10
   1F9  807e22ff                 cmp byte ptr [esi + 0x22], 0xff
   1FD  7504                     jne 0x203
   1FF  80660fef                 and byte ptr [esi + 0xf], 0xef
   203  f6d3                     not bl
   205  f6c340                   test bl, 0x40
   208  c3                       ret 
   209  ba0d000000               mov edx, 0xd
   20E  6467ff165100             call dword ptr fs:[0x51]
   214  c74622ffffffff           mov dword ptr [esi + 0x22], 0xffffffff
   21B  c64626ff                 mov byte ptr [esi + 0x26], 0xff
   21F  eb97                     jmp 0x1b8

; ==== 221: Castle seven-byte header and production rows [partial] (castle-production-table)
   221  0000                     add byte ptr [eax], al
   223  0000                     add byte ptr [eax], al
   225  0000                     add byte ptr [eax], al
   227  80037d                   add byte ptr [ebx], 0x7d
   22A  031404                   add edx, dword ptr [esp + eax]
   22D  98                       cwde 
   22E  030a                     add ecx, dword ptr [edx]
   230  06                       push es
   231  fa                       cli 
   232  031409                   add edx, dword ptr [ecx + ecx]
   235  7f04                     jg 0x23b
   237  0a0c7f                   or cl, byte ptr [edi + edi*2]
   23A  06                       push es
   23B  140f                     adc al, 0xf
   23D  6406                     push es
   23F  1416                     adc al, 0x16
   241  dd0a                     fisttp qword ptr [edx]
   243  1e                       push ds
   244  17                       pop ss
   245  ed                       in eax, dx
   246  0a1418                   or dl, byte ptr [eax + ebx]
   249  080b                     or byte ptr [ebx], cl
   24B  280a                     sub byte ptr [edx], cl
   24D  91                       xchg ecx, eax
   24E  041e                     add al, 0x1e
   250  ff                       .byte 0xff
   251  bac5ffffff               mov edx, 0xffffffc5
   256  6467ff164900             call dword ptr fs:[0x49]
   25C  c3                       ret 
   25D  6467ff262d01             jmp dword ptr fs:[0x12d]

; ==== 263: Building Q: init, step, voice, table AH=6, six state handlers [ported] (army__02-building-263)
   263  84e4                     test ah, ah
   265  7410                     je 0x277
   267  80fc01                   cmp ah, 1
   26A  742f                     je 0x29b
   26C  80fc02                   cmp ah, 2
   26F  7415                     je 0x286
   271  80fc06                   cmp ah, 6
   274  7417                     je 0x28d
   276  c3                       ret 
   277  b8ffffffff               mov eax, 0xffffffff
   27C  884727                   mov byte ptr [edi + 0x27], al
   27F  894722                   mov dword ptr [edi + 0x22], eax
   282  884726                   mov byte ptr [edi + 0x26], al
   285  c3                       ret 
   286  6467ff16cd00             call dword ptr fs:[0xcd]
   28C  c3                       ret 
   28D  ba9f000000               mov edx, 0x9f
   292  e800000000               call 0x297
   297  58                       pop eax
   298  03d0                     add edx, eax
   29A  c3                       ret 
   29B  f6461480                 test byte ptr [esi + 0x14], 0x80
   29F  7410                     je 0x2b1
   2A1  8066147f                 and byte ptr [esi + 0x14], 0x7f
   2A5  6467ff161d00             call dword ptr fs:[0x1d]
   2AB  6467ff168500             call dword ptr fs:[0x85]
   2B1  6467ff164100             call dword ptr fs:[0x41]
   2B7  5f                       pop edi
   2B8  0000                     add byte ptr [eax], al
   2BA  002500000022             add byte ptr [0x22000000], ah
   2C0  0000                     add byte ptr [eax], al
   2C2  0022                     add byte ptr [edx], ah
   2C4  0000                     add byte ptr [eax], al
   2C6  007300                   add byte ptr [ebx], dh
   2C9  0000                     add byte ptr [eax], al
   2CB  97                       xchg edi, eax
   2CC  0000                     add byte ptr [eax], al
   2CE  00750a                   add byte ptr [ebp + 0xa], dh
   2D1  c64622ff                 mov byte ptr [esi + 0x22], 0xff
   2D5  c64627ff                 mov byte ptr [esi + 0x27], 0xff
   2D9  32c0                     xor al, al
   2DB  c3                       ret 
   2DC  6467ff163d00             call dword ptr fs:[0x3d]
   2E2  75f7                     jne 0x2db
   2E4  c6460f24                 mov byte ptr [esi + 0xf], 0x24
   2E8  84db                     test bl, bl
   2EA  75ed                     jne 0x2d9
   2EC  66f746170001             test word ptr [esi + 0x17], 0x100
   2F2  75e5                     jne 0x2d9
   2F4  8a06                     mov al, byte ptr [esi]
   2F6  b31c                     mov bl, 0x1c
   2F8  b701                     mov bh, 1
   2FA  8b4e04                   mov ecx, dword ptr [esi + 4]
   2FD  8b5608                   mov edx, dword ptr [esi + 8]
   300  83e90c                   sub ecx, 0xc
   303  83ea0d                   sub edx, 0xd
   306  56                       push esi
   307  6467ff161900             call dword ptr fs:[0x19]
   30D  5e                       pop esi
   30E  66814e170001             or word ptr [esi + 0x17], 0x100
   314  ebc3                     jmp 0x2d9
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

; ==== 336: Barracks seven-byte header and production rows [partial] (barracks-production-table)
   336  0000                     add byte ptr [eax], al
   338  0000                     add byte ptr [eax], al
   33A  0000                     add byte ptr [eax], al
   33C  80014e                   add byte ptr [ecx], 0x4e
   33F  0228                     add ch, byte ptr [eax]
   341  0000                     add byte ptr [eax], al
   343  0028                     add byte ptr [eax], ch
   345  1130                     adc dword ptr [eax], esi
   347  0b28                     or ebp, dword ptr [eax]
   349  121d0128ff64             adc bl, byte ptr [0x64ff2801]
   34F  67ff262d01               jmp dword ptr [0x12d]

; ==== 354: Building R: init, step, visitor test, state handlers with the waiting handler and FS:1B7 [ported] (army__02-building-354)
   354  84e4                     test ah, ah
   356  742b                     je 0x383
   358  80fc01                   cmp ah, 1
   35B  742b                     je 0x388
   35D  80fc05                   cmp ah, 5
   360  7401                     je 0x363
   362  c3                       ret 

; ==== 363: Validate lumbermill visitor [ported] (lumbermill-visitor-validator)
   363  8bfa                     mov edi, edx
   365  6467ff167100             call dword ptr fs:[0x71]
   36B  8b4240                   mov eax, dword ptr [edx + 0x40]
   36E  a900100000               test eax, 0x1000
   373  7403                     je 0x378
   375  32c0                     xor al, al
   377  c3                       ret 
   378  25000f0000               and eax, 0xf00
   37D  3d00030000               cmp eax, 0x300
   382  c3                       ret 
   383  c6472364                 mov byte ptr [edi + 0x23], 0x64
   387  c3                       ret 
   388  f6461480                 test byte ptr [esi + 0x14], 0x80
   38C  740a                     je 0x398
   38E  8066147f                 and byte ptr [esi + 0x14], 0x7f
   392  6467ff161d00             call dword ptr fs:[0x1d]
   398  6467ff16bd00             call dword ptr fs:[0xbd]
   39E  6467ff164100             call dword ptr fs:[0x41]
   3A4  2300                     and eax, dword ptr [eax]
   3A6  0000                     add byte ptr [eax], al
   3A8  1d0000001a               sbb eax, 0x1a000000
   3AD  0000                     add byte ptr [eax], al
   3AF  001a                     add byte ptr [edx], bl
   3B1  0000                     add byte ptr [eax], al
   3B3  001a                     add byte ptr [edx], bl
   3B5  0000                     add byte ptr [eax], al
   3B7  00aa00000075             add byte ptr [edx + 0x75000000], ch
   3BD  0232                     add dh, byte ptr [edx]
   3BF  c0c364                   rol bl, 0x64
   3C2  67ff263d00               jmp dword ptr [0x3d]
   3C7  f6c340                   test bl, 0x40
   3CA  75f2                     jne 0x3be
   3CC  8a4746                   mov al, byte ptr [edi + 0x46]
   3CF  384619                   cmp byte ptr [esi + 0x19], al
   3D2  7e77                     jle 0x44b
   3D4  b80a000000               mov eax, 0xa
   3D9  bb0f000000               mov ebx, 0xf
   3DE  6467ff162901             call dword ptr fs:[0x129]

; ==== 3E4: Process queued timber load [ported] (lumbermill-process)
   3E4  807e2400                 cmp byte ptr [esi + 0x24], 0
   3E8  7428                     je 0x412
   3EA  fe4e23                   dec byte ptr [esi + 0x23]
   3ED  7523                     jne 0x412
   3EF  8a4779                   mov al, byte ptr [edi + 0x79]
   3F2  884623                   mov byte ptr [esi + 0x23], al
   3F5  fe4e24                   dec byte ptr [esi + 0x24]
   3F8  6467ff166d00             call dword ptr fs:[0x6d]
   3FE  8a4603                   mov al, byte ptr [esi + 3]
   401  6467ff16b701             call dword ptr fs:[0x1b7]
   407  83411c0a                 add dword ptr [ecx + 0x1c], 0xa
   40B  8382101a00000a           add dword ptr [edx + 0x1a10], 0xa
   412  57                       push edi
   413  6467ff167900             call dword ptr fs:[0x79]
   419  59                       pop ecx
   41A  742f                     je 0x44b

; ==== 41C: Accept timber from prepared waiting worker [ported] (lumbermill-receive)
   41C  66f746174000             test word ptr [esi + 0x17], 0x40
   422  741d                     je 0x441
   424  f7424000000200           test dword ptr [edx + 0x40], 0x20000
   42B  7414                     je 0x441
   42D  807f3103                 cmp byte ptr [edi + 0x31], 3
   431  750e                     jne 0x441
   433  66836717bf               and word ptr [edi + 0x17], 0xffbf
   438  c6473100                 mov byte ptr [edi + 0x31], 0
   43C  fe4624                   inc byte ptr [esi + 0x24]
   43F  eb05                     jmp 0x446
   441  66834f1720               or word ptr [edi + 0x17], 0x20
   446  66836617bf               and word ptr [esi + 0x17], 0xffbf
   44B  0cff                     or al, 0xff
   44D  c3                       ret 
   44E  6467ff262d01             jmp dword ptr fs:[0x12d]

; ==== 454: Fence (template 5): init, step, shape table [ported] (army__02-fenceB1-454)
   454  84e4                     test ah, ah
   456  740f                     je 0x467
   458  80fc01                   cmp ah, 1
   45B  0f848a000000             je 0x4eb
   461  80fc09                   cmp ah, 9
   464  7473                     je 0x4d9
   466  c3                       ret 
   467  8bf7                     mov esi, edi
   469  6467ff161d00             call dword ptr fs:[0x1d]
   46F  ba03000000               mov edx, 3
   474  32c0                     xor al, al
   476  b455                     mov ah, 0x55
   478  6467ff165500             call dword ptr fs:[0x55]
   47E  8bfe                     mov edi, esi
   480  c3                       ret 
   481  0000                     add byte ptr [eax], al
   483  00440040                 add byte ptr [eax + eax + 0x40], al
   487  000401                   add byte ptr [ecx + eax], al
   48A  d001                     rol byte ptr [ecx], 1
   48C  50                       push eax
   48D  026102                   add ah, byte ptr [ecx + 2]
   490  41                       inc ecx
   491  030d03050416             add ecx, dword ptr [0x16040503]
   497  0414                     add al, 0x14
   499  0511051005               add eax, 0x5100511
   49E  010581059105             add dword ptr [0x5910581], eax
   4A4  30053105b105             xor byte ptr [0x5b10531], al
   4AA  180519050305             sbb byte ptr [0x5030519], al
   4B0  13051b059905             adc eax, dword ptr [0x599051b]
   4B6  3306                     xor eax, dword ptr [esi]
   4B8  3406                     xor al, 6
   4BA  3606                     push es
   4BC  7606                     jbe 0x4c4
   4BE  3c07                     cmp al, 7
   4C0  58                       pop eax
   4C1  07                       pop es
   4C2  d807                     fadd dword ptr [edi]
   4C4  dc07                     fadd qword ptr [edi]
   4C6  7808                     js 0x4d0
   4C8  43                       inc ebx
   4C9  086308                   or byte ptr [ebx + 8], ah
   4CC  c3                       ret 
   4CD  086709                   or byte ptr [edi + 9], ah
   4D0  8509                     test dword ptr [ecx], ecx
   4D2  8d09                     lea ecx, [ecx]
   4D4  8709                     xchg dword ptr [ecx], ecx
   4D6  cdff                     int 0xff
   4D8  ff                       .byte 0xff
   4D9  ba9effffff               mov edx, 0xffffff9e
   4DE  e800000000               call 0x4e3
   4E3  58                       pop eax
   4E4  03d0                     add edx, eax
   4E6  b4ff                     mov ah, 0xff
   4E8  b455                     mov ah, 0x55
   4EA  c3                       ret 
   4EB  f6461480                 test byte ptr [esi + 0x14], 0x80
   4EF  740a                     je 0x4fb
   4F1  8066147f                 and byte ptr [esi + 0x14], 0x7f
   4F5  6467ff161d00             call dword ptr fs:[0x1d]
   4FB  6467ff164100             call dword ptr fs:[0x41]
   501  1a00                     sbb al, byte ptr [eax]
   503  0000                     add byte ptr [eax], al
   505  1d0000001a               sbb eax, 0x1a000000
   50A  0000                     add byte ptr [eax], al
   50C  001a                     add byte ptr [edx], bl
   50E  0000                     add byte ptr [eax], al
   510  001a                     add byte ptr [edx], bl
   512  0000                     add byte ptr [eax], al
   514  001a                     add byte ptr [edx], bl
   516  0000                     add byte ptr [eax], al
   518  007502                   add byte ptr [ebp + 2], dh
   51B  32c0                     xor al, al
   51D  c3                       ret 
   51E  6467ff263d00             jmp dword ptr fs:[0x3d]

; ==== 524: Mine event header [ported] (mine-event-dispatch)

; ==== 524: Building script 524: setup AH=2, count AH=4 (FS:59), visitor test, step, state handlers [ported] (army__02-building-524)
   524  84e4                     test ah, ah
   526  7419                     je 0x541
   528  80fc01                   cmp ah, 1
   52B  0f84a5000000             je 0x5d6
   531  80fc02                   cmp ah, 2
   534  740c                     je 0x542
   536  80fc04                   cmp ah, 4
   539  7478                     je 0x5b3
   53B  80fc05                   cmp ah, 5
   53E  7453                     je 0x593
   540  c3                       ret 
   541  c3                       ret 
   542  6467ff16d900             call dword ptr fs:[0xd9]
   548  c7470444020000           mov dword ptr [edi + 4], 0x244
   54F  c7470800010000           mov dword ptr [edi + 8], 0x100
   556  c6471404                 mov byte ptr [edi + 0x14], 4
   55A  8d4624                   lea eax, [esi + 0x24]
   55D  894715                   mov dword ptr [edi + 0x15], eax
   560  ba01000000               mov edx, 1
   565  807e2301                 cmp byte ptr [esi + 0x23], 1
   569  7405                     je 0x570
   56B  ba0f000000               mov edx, 0xf
   570  6467ff165d00             call dword ptr fs:[0x5d]
   576  c3                       ret 
   577  f4                       hlt 
   578  0100                     add dword ptr [eax], eax
   57A  0187aeabaee2             add dword ptr [edi - 0x1d515452], eax
   580  a03affffff               mov al, byte ptr [0xffffff3a]
   585  f4                       hlt 
   586  0100                     add dword ptr [eax], eax
   588  0186a5aba5a7             add dword ptr [esi - 0x585a545b], eax
   58E  a03affffff               mov al, byte ptr [0xffffff3a]

; ==== 593: Mine AH=5 visitor validator [ported] (mine-visitor-check)
   593  8bfa                     mov edi, edx
   595  6467ff167100             call dword ptr fs:[0x71]
   59B  8b4240                   mov eax, dword ptr [edx + 0x40]
   59E  a900100000               test eax, 0x1000
   5A3  7403                     je 0x5a8
   5A5  32c0                     xor al, al
   5A7  c3                       ret 
   5A8  25000f0000               and eax, 0xf00
   5AD  3d00030000               cmp eax, 0x300
   5B2  c3                       ret 
   5B3  b001                     mov al, 1
   5B5  b401                     mov ah, 1
   5B7  51                       push ecx
   5B8  52                       push edx
   5B9  6467ff165900             call dword ptr fs:[0x59]
   5BF  5a                       pop edx
   5C0  59                       pop ecx
   5C1  85c0                     test eax, eax
   5C3  0f857d000000             jne 0x646
   5C9  b002                     mov al, 2
   5CB  b401                     mov ah, 1
   5CD  6467ff165900             call dword ptr fs:[0x59]
   5D3  85c0                     test eax, eax
   5D5  c3                       ret 

; ==== 5D6: Mine first-update ore selection and reserve [ported] (mine-deposit-initialization)
   5D6  f6461480                 test byte ptr [esi + 0x14], 0x80
   5DA  7442                     je 0x61e
   5DC  8066147f                 and byte ptr [esi + 0x14], 0x7f
   5E0  6467ff161d00             call dword ptr fs:[0x1d]
   5E6  8b4e04                   mov ecx, dword ptr [esi + 4]
   5E9  8b5608                   mov edx, dword ptr [esi + 8]
   5EC  b001                     mov al, 1
   5EE  b401                     mov ah, 1
   5F0  884623                   mov byte ptr [esi + 0x23], al
   5F3  6467ff165900             call dword ptr fs:[0x59]
   5F9  c1e00b                   shl eax, 0xb
   5FC  894624                   mov dword ptr [esi + 0x24], eax
   5FF  8b4e04                   mov ecx, dword ptr [esi + 4]
   602  8b5608                   mov edx, dword ptr [esi + 8]
   605  b002                     mov al, 2
   607  b401                     mov ah, 1
   609  6467ff165900             call dword ptr fs:[0x59]
   60F  c1e00b                   shl eax, 0xb
   612  394624                   cmp dword ptr [esi + 0x24], eax
   615  7307                     jae 0x61e
   617  894624                   mov dword ptr [esi + 0x24], eax
   61A  c6462302                 mov byte ptr [esi + 0x23], 2
   61E  6467ff16bd00             call dword ptr fs:[0xbd]
   624  6467ff164100             call dword ptr fs:[0x41]
   62A  53                       push ebx
   62B  0000                     add byte ptr [eax], al
   62D  001d0000001a             add byte ptr [0x1a000000], bl
   633  0000                     add byte ptr [eax], al
   635  001a                     add byte ptr [edx], bl
   637  0000                     add byte ptr [eax], al
   639  001a                     add byte ptr [edx], bl
   63B  0000                     add byte ptr [eax], al
   63D  007100                   add byte ptr [ecx], dh
   640  0000                     add byte ptr [eax], al
   642  7502                     jne 0x646
   644  32c0                     xor al, al
   646  c3                       ret 
   647  6467ff163d00             call dword ptr fs:[0x3d]
   64D  75f7                     jne 0x646
   64F  84db                     test bl, bl
   651  75f1                     jne 0x644
   653  66f746170001             test word ptr [esi + 0x17], 0x100
   659  75e9                     jne 0x644
   65B  8a06                     mov al, byte ptr [esi]
   65D  b31c                     mov bl, 0x1c
   65F  b701                     mov bh, 1
   661  8b4e04                   mov ecx, dword ptr [esi + 4]
   664  8b5608                   mov edx, dword ptr [esi + 8]
   667  83e928                   sub ecx, 0x28
   66A  83ea2c                   sub edx, 0x2c
   66D  56                       push esi
   66E  6467ff161900             call dword ptr fs:[0x19]
   674  5e                       pop esi
   675  66814e170001             or word ptr [esi + 0x17], 0x100
   67B  ebc7                     jmp 0x644
   67D  f6c340                   test bl, 0x40
   680  75c2                     jne 0x644
   682  6467ff166500             call dword ptr fs:[0x65]
   688  b809000000               mov eax, 9
   68D  bb0f000000               mov ebx, 0xf
   692  6467ff162901             call dword ptr fs:[0x129]
   698  0cff                     or al, 0xff
   69A  c3                       ret 
   69B  6467ff262d01             jmp dword ptr fs:[0x12d]

; ==== 6A1: Bridge (template 7): init, step, shape table [ported] (army__02-fenceB2-6a1)
   6A1  84e4                     test ah, ah
   6A3  740b                     je 0x6b0
   6A5  80fc01                   cmp ah, 1
   6A8  7441                     je 0x6eb
   6AA  80fc09                   cmp ah, 9
   6AD  742c                     je 0x6db
   6AF  c3                       ret 
   6B0  8bf7                     mov esi, edi
   6B2  6467ff161d00             call dword ptr fs:[0x1d]
   6B8  ba03000000               mov edx, 3
   6BD  32c0                     xor al, al
   6BF  b455                     mov ah, 0x55
   6C1  6467ff165500             call dword ptr fs:[0x55]
   6C7  8bfe                     mov edi, esi
   6C9  c3                       ret 
   6CA  0000                     add byte ptr [eax], al
   6CC  0011                     add byte ptr [ecx], dl
   6CE  0110                     add dword ptr [eax], edx
   6D0  0201                     add al, byte ptr [ecx]
   6D2  034004                   add eax, dword ptr [eax + 4]
   6D5  0405                     add al, 5
   6D7  44                       inc esp
   6D8  ff                       .byte 0xff
   6D9  ffc3                     inc ebx
   6DB  bae5ffffff               mov edx, 0xffffffe5
   6E0  e800000000               call 0x6e5
   6E5  58                       pop eax
   6E6  03d0                     add edx, eax
   6E8  b455                     mov ah, 0x55
   6EA  c3                       ret 
   6EB  f6461480                 test byte ptr [esi + 0x14], 0x80
   6EF  740a                     je 0x6fb
   6F1  8066147f                 and byte ptr [esi + 0x14], 0x7f
   6F5  6467ff161d00             call dword ptr fs:[0x1d]
   6FB  6467ff164100             call dword ptr fs:[0x41]
   701  2300                     and eax, dword ptr [eax]
   703  0000                     add byte ptr [eax], al
   705  1d0000001a               sbb eax, 0x1a000000
   70A  0000                     add byte ptr [eax], al
   70C  001a                     add byte ptr [edx], bl
   70E  0000                     add byte ptr [eax], al
   710  001a                     add byte ptr [edx], bl
   712  0000                     add byte ptr [eax], al
   714  001a                     add byte ptr [edx], bl
   716  0000                     add byte ptr [eax], al
   718  007502                   add byte ptr [ebp + 2], dh
   71B  32c0                     xor al, al
   71D  c3                       ret 
   71E  6467ff263d00             jmp dword ptr fs:[0x3d]
   724  8a461a                   mov al, byte ptr [esi + 0x1a]
   727  3a4746                   cmp al, byte ptr [edi + 0x46]
   72A  7eef                     jle 0x71b
   72C  8a4619                   mov al, byte ptr [esi + 0x19]
   72F  3a4746                   cmp al, byte ptr [edi + 0x46]
   732  7fe7                     jg 0x71b
   734  8b4e04                   mov ecx, dword ptr [esi + 4]
   737  c1e905                   shr ecx, 5
   73A  8b4608                   mov eax, dword ptr [esi + 8]
   73D  c1e805                   shr eax, 5
   740  8ae8                     mov ch, al
   742  ba02020000               mov edx, 0x202
   747  b8ff000000               mov eax, 0xff
   74C  b302                     mov bl, 2
   74E  6467ff166900             call dword ptr fs:[0x69]
   754  ebc5                     jmp 0x71b

; ==== 756: Farm update prefix and owner support increment [ported] (farm-event-and-counter)

; ==== 756: Building script 756: step with the participant counter, state handlers with FS:99 [ported] (army__02-building-756)
   756  84e4                     test ah, ah
   758  7406                     je 0x760
   75A  80fc01                   cmp ah, 1
   75D  7402                     je 0x761
   75F  c3                       ret 
   760  c3                       ret 
   761  f6461480                 test byte ptr [esi + 0x14], 0x80
   765  7416                     je 0x77d
   767  8066147f                 and byte ptr [esi + 0x14], 0x7f
   76B  6467ff161d00             call dword ptr fs:[0x1d]
   771  6467ff166d00             call dword ptr fs:[0x6d]
   777  8b4778                   mov eax, dword ptr [edi + 0x78]
   77A  01412c                   add dword ptr [ecx + 0x2c], eax
   77D  6467ff164100             call dword ptr fs:[0x41]
   783  40                       inc eax
   784  0000                     add byte ptr [eax], al
   786  003a                     add byte ptr [edx], bh
   788  0000                     add byte ptr [eax], al
   78A  0037                     add byte ptr [edi], dh
   78C  0000                     add byte ptr [eax], al
   78E  0037                     add byte ptr [edi], dh
   790  0000                     add byte ptr [eax], al
   792  0037                     add byte ptr [edi], dh
   794  0000                     add byte ptr [eax], al
   796  006c0000                 add byte ptr [eax + eax], ch
   79A  00751f                   add byte ptr [ebp + 0x1f], dh

; ==== 79D: Farm owner support decrement branch [ported] (farm-counter-decrement)
   79D  6467ff166d00             call dword ptr fs:[0x6d]
   7A3  8a4746                   mov al, byte ptr [edi + 0x46]
   7A6  38461a                   cmp byte ptr [esi + 0x1a], al
   7A9  7e0f                     jle 0x7ba
   7AB  8b4778                   mov eax, dword ptr [edi + 0x78]
   7AE  29412c                   sub dword ptr [ecx + 0x2c], eax
   7B1  7307                     jae 0x7ba
   7B3  c7412c00000000           mov dword ptr [ecx + 0x2c], 0
   7BA  32c0                     xor al, al
   7BC  c3                       ret 
   7BD  6467ff263d00             jmp dword ptr fs:[0x3d]
   7C3  53                       push ebx
   7C4  b80b000000               mov eax, 0xb
   7C9  bb1f030000               mov ebx, 0x31f
   7CE  6467ff162901             call dword ptr fs:[0x129]
   7D4  b38b                     mov bl, 0x8b
   7D6  b70f                     mov bh, 0xf
   7D8  b903000000               mov ecx, 3
   7DD  bae4ffffff               mov edx, 0xffffffe4
   7E2  6467ff169900             call dword ptr fs:[0x99]
   7E8  5b                       pop ebx
   7E9  f6d3                     not bl
   7EB  f6c340                   test bl, 0x40
   7EE  c3                       ret 
   7EF  6467ff262d01             jmp dword ptr fs:[0x12d]

; ==== 7F5: Worker (peasant): init, step, voice, table AH=6, AH=7 takes the cargo [ported] (army__02-worker-7f5)
   7F5  84e4                     test ah, ah
   7F7  741c                     je 0x815
   7F9  80fc01                   cmp ah, 1
   7FC  7475                     je 0x873
   7FE  80fc02                   cmp ah, 2
   801  740b                     je 0x80e
   803  80fc06                   cmp ah, 6
   806  742b                     je 0x833
   808  80fc07                   cmp ah, 7
   80B  7444                     je 0x851
   80D  c3                       ret 
   80E  6467ff16d100             call dword ptr fs:[0xd1]
   814  c3                       ret 
   815  c64720ff                 mov byte ptr [edi + 0x20], 0xff
   819  c6470f3f                 mov byte ptr [edi + 0xf], 0x3f
   81D  8bf7                     mov esi, edi
   81F  8ac3                     mov al, bl
   821  6467ff164d00             call dword ptr fs:[0x4d]
   827  8bfe                     mov edi, esi
   829  6467ff160901             call dword ptr fs:[0x109]
   82F  88472e                   mov byte ptr [edi + 0x2e], al
   832  c3                       ret 
   833  ba04000000               mov edx, 4
   838  e800000000               call 0x83d
   83D  58                       pop eax
   83E  03d0                     add edx, eax
   840  c3                       ret 
   841  0000                     add byte ptr [eax], al
   843  0000                     add byte ptr [eax], al
   845  0000                     add byte ptr [eax], al
   847  80137d                   adc byte ptr [ebx], 0x7d
   84A  0301                     add eax, dword ptr [ecx]
   84C  137d03                   adc edi, dword ptr [ebp + 3]
   84F  01ff                     add edi, edi

; ==== 851: Worker callback timber branch [ported] (worker-wrk-grant)

; ==== 851: Empty worker AH=7 cargo selection [ported] (worker-ore-grant)
   851  807e3100                 cmp byte ptr [esi + 0x31], 0
   855  7552                     jne 0x8a9
   857  884631                   mov byte ptr [esi + 0x31], al
   85A  3c03                     cmp al, 3
   85C  7470                     je 0x8ce
   85E  3c01                     cmp al, 1
   860  0f8484000000             je 0x8ea
   866  3c02                     cmp al, 2
   868  0f847c000000             je 0x8ea
   86E  c6463100                 mov byte ptr [esi + 0x31], 0
   872  c3                       ret 
   873  f6461480                 test byte ptr [esi + 0x14], 0x80
   877  740a                     je 0x883
   879  8066147f                 and byte ptr [esi + 0x14], 0x7f
   87D  6467ff161d00             call dword ptr fs:[0x1d]
   883  6467ff16dd00             call dword ptr fs:[0xdd]
   889  6467ff16e100             call dword ptr fs:[0xe1]
   88F  2100                     and dword ptr [eax], eax
   891  0000                     add byte ptr [eax], al
   893  1b00                     sbb eax, dword ptr [eax]
   895  0000                     add byte ptr [eax], al
   897  27                       daa 
   898  0000                     add byte ptr [eax], al
   89A  002d00000033             add byte ptr [0x33000000], ch
   8A0  0000                     add byte ptr [eax], al
   8A2  0039                     add byte ptr [ecx], bh
   8A4  0000                     add byte ptr [eax], al
   8A6  0032                     add byte ptr [edx], dh
   8A8  c0c364                   rol bl, 0x64
   8AB  67ff26e900               jmp dword ptr [0xe9]
   8B0  6467ff26ed00             jmp dword ptr fs:[0xed]
   8B6  6467ff26f100             jmp dword ptr fs:[0xf1]
   8BC  6467ff26f900             jmp dword ptr fs:[0xf9]
   8C2  6467ff261d01             jmp dword ptr fs:[0x11d]
   8C8  6467ff260101             jmp dword ptr fs:[0x101]
   8CE  c6460e0b                 mov byte ptr [esi + 0xe], 0xb
   8D2  56                       push esi
   8D3  8bfe                     mov edi, esi
   8D5  32e4                     xor ah, ah
   8D7  8a5e25                   mov bl, byte ptr [esi + 0x25]
   8DA  e81f000000               call 0x8fe
   8DF  5e                       pop esi
   8E0  80661407                 and byte ptr [esi + 0x14], 7
   8E4  804e1460                 or byte ptr [esi + 0x14], 0x60
   8E8  ebbd                     jmp 0x8a7
   8EA  c6460e08                 mov byte ptr [esi + 0xe], 8
   8EE  56                       push esi
   8EF  8bfe                     mov edi, esi
   8F1  32e4                     xor ah, ah
   8F3  8a5e25                   mov bl, byte ptr [esi + 0x25]
   8F6  e8f2000000               call 0x9ed
   8FB  5e                       pop esi
   8FC  eba9                     jmp 0x8a7

; ==== 8FE: Worker carrying cargo 3: init, step, effect 1Ah [ported] (army__02-worker-8fe)
   8FE  84e4                     test ah, ah
   900  7418                     je 0x91a
   902  80fc01                   cmp ah, 1
   905  7431                     je 0x938
   907  80fc02                   cmp ah, 2
   90A  7401                     je 0x90d
   90C  c3                       ret 
   90D  6467ff16bb01             call dword ptr fs:[0x1bb]
   913  6467ff16d100             call dword ptr fs:[0xd1]
   919  c3                       ret 
   91A  c64720ff                 mov byte ptr [edi + 0x20], 0xff
   91E  c6470f13                 mov byte ptr [edi + 0xf], 0x13
   922  8bf7                     mov esi, edi
   924  8ac3                     mov al, bl
   926  6467ff164d00             call dword ptr fs:[0x4d]
   92C  8bfe                     mov edi, esi
   92E  6467ff160901             call dword ptr fs:[0x109]
   934  88472e                   mov byte ptr [edi + 0x2e], al
   937  c3                       ret 
   938  f6461480                 test byte ptr [esi + 0x14], 0x80
   93C  740a                     je 0x948
   93E  8066147f                 and byte ptr [esi + 0x14], 0x7f
   942  6467ff161d00             call dword ptr fs:[0x1d]
   948  807e1900                 cmp byte ptr [esi + 0x19], 0
   94C  7e06                     jle 0x954
   94E  807e3100                 cmp byte ptr [esi + 0x31], 0
   952  7505                     jne 0x959
   954  e859000000               call 0x9b2
   959  6467ff16dd00             call dword ptr fs:[0xdd]
   95F  6467ff16e100             call dword ptr fs:[0xe1]
   965  2100                     and dword ptr [eax], eax
   967  0000                     add byte ptr [eax], al
   969  1b00                     sbb eax, dword ptr [eax]
   96B  0000                     add byte ptr [eax], al
   96D  41                       inc ecx
   96E  0000                     add byte ptr [eax], al
   970  0018                     add byte ptr [eax], bl
   972  0000                     add byte ptr [eax], al
   974  004700                   add byte ptr [edi], al
   977  0000                     add byte ptr [eax], al
   979  1800                     sbb byte ptr [eax], al
   97B  0000                     add byte ptr [eax], al
   97D  32c0                     xor al, al
   97F  c3                       ret 
   980  6467ff26e900             jmp dword ptr fs:[0xe9]
   986  66f746170100             test word ptr [esi + 0x17], 1
   98C  7524                     jne 0x9b2
   98E  807e3100                 cmp byte ptr [esi + 0x31], 0
   992  740e                     je 0x9a2
   994  f6462eff                 test byte ptr [esi + 0x2e], 0xff
   998  7508                     jne 0x9a2
   99A  80661407                 and byte ptr [esi + 0x14], 7
   99E  804e1460                 or byte ptr [esi + 0x14], 0x60
   9A2  80fb40                   cmp bl, 0x40
   9A5  c3                       ret 
   9A6  6467ff26f100             jmp dword ptr fs:[0xf1]
   9AC  6467ff26fd00             jmp dword ptr fs:[0xfd]

; ==== 9B2: Return loaded worker to empty template [ported] (worker-wrk-return)
   9B2  c6460e0a                 mov byte ptr [esi + 0xe], 0xa
   9B6  56                       push esi
   9B7  8bfe                     mov edi, esi
   9B9  32e4                     xor ah, ah
   9BB  8a5e25                   mov bl, byte ptr [esi + 0x25]
   9BE  e832feffff               call 0x7f5
   9C3  5e                       pop esi
   9C4  c6461458                 mov byte ptr [esi + 0x14], 0x58
   9C8  c6461500                 mov byte ptr [esi + 0x15], 0
   9CC  807e3100                 cmp byte ptr [esi + 0x31], 0
   9D0  74ab                     je 0x97d
   9D2  c6463100                 mov byte ptr [esi + 0x31], 0
   9D6  8a06                     mov al, byte ptr [esi]
   9D8  b31a                     mov bl, 0x1a
   9DA  b701                     mov bh, 1
   9DC  8b4e04                   mov ecx, dword ptr [esi + 4]
   9DF  8b5608                   mov edx, dword ptr [esi + 8]
   9E2  56                       push esi
   9E3  6467ff161900             call dword ptr fs:[0x19]
   9E9  5e                       pop esi
   9EA  32c0                     xor al, al
   9EC  c3                       ret 

; ==== 9ED: Ore worker handler header, init and action table [ported] (ore-worker-dispatch)

; ==== 9ED: Worker carrying cargo 1/2: init, step, effect 26h [ported] (army__02-worker-9ed)
   9ED  84e4                     test ah, ah
   9EF  7418                     je 0xa09
   9F1  80fc01                   cmp ah, 1
   9F4  7431                     je 0xa27
   9F6  80fc02                   cmp ah, 2
   9F9  7401                     je 0x9fc
   9FB  c3                       ret 
   9FC  6467ff16bb01             call dword ptr fs:[0x1bb]
   A02  6467ff16d100             call dword ptr fs:[0xd1]
   A08  c3                       ret 
   A09  c64720ff                 mov byte ptr [edi + 0x20], 0xff
   A0D  c6470f13                 mov byte ptr [edi + 0xf], 0x13
   A11  8bf7                     mov esi, edi
   A13  8ac3                     mov al, bl
   A15  6467ff164d00             call dword ptr fs:[0x4d]
   A1B  8bfe                     mov edi, esi
   A1D  6467ff160901             call dword ptr fs:[0x109]
   A23  88472e                   mov byte ptr [edi + 0x2e], al
   A26  c3                       ret 
   A27  f6461480                 test byte ptr [esi + 0x14], 0x80
   A2B  740a                     je 0xa37
   A2D  8066147f                 and byte ptr [esi + 0x14], 0x7f
   A31  6467ff161d00             call dword ptr fs:[0x1d]
   A37  807e1900                 cmp byte ptr [esi + 0x19], 0
   A3B  7e06                     jle 0xa43
   A3D  807e3100                 cmp byte ptr [esi + 0x31], 0
   A41  7505                     jne 0xa48
   A43  e853000000               call 0xa9b
   A48  6467ff16dd00             call dword ptr fs:[0xdd]
   A4E  6467ff16e100             call dword ptr fs:[0xe1]
   A54  2100                     and dword ptr [eax], eax
   A56  0000                     add byte ptr [eax], al
   A58  1b00                     sbb eax, dword ptr [eax]
   A5A  0000                     add byte ptr [eax], al
   A5C  1800                     sbb byte ptr [eax], al
   A5E  0000                     add byte ptr [eax], al
   A60  1800                     sbb byte ptr [eax], al
   A62  0000                     add byte ptr [eax], al
   A64  41                       inc ecx
   A65  0000                     add byte ptr [eax], al
   A67  0018                     add byte ptr [eax], bl
   A69  0000                     add byte ptr [eax], al
   A6B  0032                     add byte ptr [edx], dh
   A6D  c0c364                   rol bl, 0x64
   A70  67ff26e900               jmp dword ptr [0xe9]
   A75  66f746170100             test word ptr [esi + 0x17], 1
   A7B  751e                     jne 0xa9b
   A7D  807e3100                 cmp byte ptr [esi + 0x31], 0
   A81  740e                     je 0xa91
   A83  f6462eff                 test byte ptr [esi + 0x2e], 0xff
   A87  7508                     jne 0xa91
   A89  80661407                 and byte ptr [esi + 0x14], 7
   A8D  804e1460                 or byte ptr [esi + 0x14], 0x60
   A91  80fb40                   cmp bl, 0x40
   A94  c3                       ret 
   A95  6467ff261d01             jmp dword ptr fs:[0x11d]

; ==== A9B: Empty ore worker becomes template 10 [ported] (ore-worker-return-empty)
   A9B  c6460e0a                 mov byte ptr [esi + 0xe], 0xa
   A9F  56                       push esi
   AA0  8bfe                     mov edi, esi
   AA2  32e4                     xor ah, ah
   AA4  8a5e25                   mov bl, byte ptr [esi + 0x25]
   AA7  e849fdffff               call 0x7f5
   AAC  5e                       pop esi
   AAD  807e3100                 cmp byte ptr [esi + 0x31], 0
   AB1  74b9                     je 0xa6c
   AB3  c6463100                 mov byte ptr [esi + 0x31], 0
   AB7  8a06                     mov al, byte ptr [esi]
   AB9  b326                     mov bl, 0x26
   ABB  b701                     mov bh, 1
   ABD  8b4e04                   mov ecx, dword ptr [esi + 4]
   AC0  8b5608                   mov edx, dword ptr [esi + 8]
   AC3  56                       push esi
   AC4  6467ff161900             call dword ptr fs:[0x19]
   ACA  5e                       pop esi
   ACB  32c0                     xor al, al
   ACD  c3                       ret 

; ==== ACE: Laboratory script ACE: AH=0 rate +22/+23, AH=6 table B51, step (FS:1D, FS:85, dispatcher FS:41: research FS:81 and FS:99, FS:3D with +0F = 24h, FS:12D), data table [ported] (wrk2-lab-ace)
   ACE  84e4                     test ah, ah
   AD0  7414                     je 0xae6
   AD2  80fc01                   cmp ah, 1
   AD5  0f846f010000             je 0xc4a
   ADB  80fc02                   cmp ah, 2
   ADE  740f                     je 0xaef
   AE0  80fc06                   cmp ah, 6
   AE3  745e                     je 0xb43
   AE5  c3                       ret 
   AE6  c6472201                 mov byte ptr [edi + 0x22], 1
   AEA  c6472301                 mov byte ptr [edi + 0x23], 1
   AEE  c3                       ret 
   AEF  c3                       ret 
   AF0  b023                     mov al, 0x23
   AF2  b492                     mov ah, 0x92
   AF4  b3ff                     mov bl, 0xff
   AF6  6467ff162501             call dword ptr fs:[0x125]
   AFC  c74608fa000000           mov dword ptr [esi + 8], 0xfa
   B03  b022                     mov al, 0x22
   B05  b492                     mov ah, 0x92
   B07  b3ff                     mov bl, 0xff
   B09  6467ff162501             call dword ptr fs:[0x125]
   B0F  c7460818010000           mov dword ptr [esi + 8], 0x118
   B16  ba01000000               mov edx, 1
   B1B  6467ff165d00             call dword ptr fs:[0x5d]
   B21  c3                       ret 
   B22  f4                       hlt 
   B23  01e6                     add esi, esp
   B25  007e34                   add byte ptr [esi + 0x34], bh
   B28  877e30                   xchg dword ptr [esi + 0x30], edi
   B2B  ae                       scasb al, byte ptr es:[edi]
   B2C  ab                       stosd dword ptr es:[edi], eax
   B2D  ae                       scasb al, byte ptr es:[edi]
   B2E  e2ae                     loop 0xade
   B30  fff4                     push esp
   B32  010401                   add dword ptr [ecx + eax], eax
   B35  7e34                     jle 0xb6b
   B37  93                       xchg ebx, eax
   B38  7e30                     jle 0xb6a
   B3A  e7a5                     out 0xa5, eax
   B3C  ad                       lodsd eax, dword ptr [esi]
   B3D  eba5                     jmp 0xae4
   B3F  ff                       .byte 0xff
   B40  ff                       .byte 0xff
   B41  ffc3                     inc ebx
   B43  ba04000000               mov edx, 4
   B48  e800000000               call 0xb4d
   B4D  58                       pop eax
   B4E  03d0                     add edx, eax
   B50  c3                       ret 
   B51  0000                     add byte ptr [eax], al
   B53  59                       pop ecx
   B54  0b00                     or eax, dword ptr [eax]
   B56  0000                     add byte ptr [eax], al
   B58  ff5a00                   call ptr [edx]
   B5B  0000                     add byte ptr [eax], al
   B5D  bc0b000032               mov esp, 0x3200000b
   B62  803201                   xor byte ptr [edx], 1
   B65  0006                     add byte ptr [esi], al
   B67  0100                     add dword ptr [eax], eax
   B69  002d010000bd             add byte ptr [0xbd000001], ch
   B6F  0b00                     or eax, dword ptr [eax]
   B71  0008                     add byte ptr [eax], cl
   B73  085600                   or byte ptr [esi], dl
   B76  3900                     cmp dword ptr [eax], eax
   B78  009b06009b06             add byte ptr [ebx + 0x69b0006], bl
   B7E  0a00                     or al, byte ptr [eax]
   B80  803202                   xor byte ptr [edx], 2
   B83  007501                   add byte ptr [ebp + 1], dh
   B86  0000                     add byte ptr [eax], al
   B88  07                       pop es
   B89  0100                     add dword ptr [eax], eax
   B8B  00e5                     add ch, ah
   B8D  0b00                     or eax, dword ptr [eax]
   B8F  0008                     add byte ptr [eax], cl
   B91  085800                   or byte ptr [eax], bl
   B94  5e                       pop esi
   B95  0000                     add byte ptr [eax], al
   B97  a5                       movsd dword ptr es:[edi], dword ptr [esi]
   B98  06                       push es
   B99  00a5060e0080             add byte ptr [ebp - 0x7ffff1fa], ah
   B9F  3203                     xor al, byte ptr [ebx]
   BA1  00f2                     add dl, dh
   BA3  0000                     add byte ptr [eax], al
   BA5  0010                     add byte ptr [eax], dl
   BA7  0000                     add byte ptr [eax], al
   BA9  002e                     add byte ptr [esi], ch
   BAB  0c00                     or al, 0
   BAD  0008                     add byte ptr [eax], cl
   BAF  083d006a0000             or byte ptr [0x6a00], bh
   BB5  b306                     mov bl, 6
   BB7  0000                     add byte ptr [eax], al
   BB9  0000                     add byte ptr [eax], al
   BBB  00c3                     add bl, al

; ==== BBD: Laboratory screen «Вход» (tool 9 = 54B4, block 0B59 of the table B51): widget callbacks BBD (slider of the rate +23, frames 69Ah+, FS:135/FS:139), BE5 (slider of the staff +22 up to 0Eh against the participant +24, FS:6D, frames 6A4h+), C2E (animation 6B3h..6D0h by FS:13D) [ported] (wrk2-lab-screen-widgets)
   BBD  64678b3e3501             mov edi, dword ptr fs:[0x135]
   BC3  8b3f                     mov edi, dword ptr [edi]
   BC5  0fb64723                 movzx eax, byte ptr [edi + 0x23]
   BC9  059a060000               add eax, 0x69a
   BCE  66894617                 mov word ptr [esi + 0x17], ax
   BD2  6467ff163901             call dword ptr fs:[0x139]
   BD8  668b4617                 mov ax, word ptr [esi + 0x17]
   BDC  2d9a060000               sub eax, 0x69a
   BE1  884723                   mov byte ptr [edi + 0x23], al
   BE4  c3                       ret 
   BE5  56                       push esi
   BE6  64678b363501             mov esi, dword ptr fs:[0x135]
   BEC  8b36                     mov esi, dword ptr [esi]
   BEE  6467ff166d00             call dword ptr fs:[0x6d]
   BF4  8bfe                     mov edi, esi
   BF6  5e                       pop esi
   BF7  0fb64722                 movzx eax, byte ptr [edi + 0x22]
   BFB  8d98a4060000             lea ebx, [eax + 0x6a4]
   C01  66895e17                 mov word ptr [esi + 0x17], bx
   C05  50                       push eax
   C06  51                       push ecx
   C07  034124                   add eax, dword ptr [ecx + 0x24]
   C0A  83f80e                   cmp eax, 0xe
   C0D  7602                     jbe 0xc11
   C0F  b00e                     mov al, 0xe
   C11  88461c                   mov byte ptr [esi + 0x1c], al
   C14  6467ff163901             call dword ptr fs:[0x139]
   C1A  0fb74617                 movzx eax, word ptr [esi + 0x17]
   C1E  2da4060000               sub eax, 0x6a4
   C23  884722                   mov byte ptr [edi + 0x22], al
   C26  59                       pop ecx
   C27  5b                       pop ebx
   C28  2bc3                     sub eax, ebx
   C2A  294124                   sub dword ptr [ecx + 0x24], eax
   C2D  c3                       ret 
   C2E  6467f6063d0101           test byte ptr fs:[0x13d], 1
   C35  744b                     je 0xc82
   C37  66ff4617                 inc word ptr [esi + 0x17]
   C3B  66817e17d106             cmp word ptr [esi + 0x17], 0x6d1
   C41  723f                     jb 0xc82
   C43  66c74617b306             mov word ptr [esi + 0x17], 0x6b3
   C49  c3                       ret 
   C4A  f6461480                 test byte ptr [esi + 0x14], 0x80
   C4E  7410                     je 0xc60
   C50  8066147f                 and byte ptr [esi + 0x14], 0x7f
   C54  6467ff161d00             call dword ptr fs:[0x1d]
   C5A  6467ff168500             call dword ptr fs:[0x85]
   C60  6467ff164100             call dword ptr fs:[0x41]
   C66  2b00                     sub eax, dword ptr [eax]
   C68  0000                     add byte ptr [eax], al
   C6A  1d0000001a               sbb eax, 0x1a000000
   C6F  0000                     add byte ptr [eax], al
   C71  001a                     add byte ptr [edx], bl
   C73  0000                     add byte ptr [eax], al
   C75  001a                     add byte ptr [edx], bl
   C77  0000                     add byte ptr [eax], al
   C79  004d00                   add byte ptr [ebp], cl
   C7C  0000                     add byte ptr [eax], al
   C7E  7502                     jne 0xc82
   C80  32c0                     xor al, al
   C82  c3                       ret 
   C83  6467ff163d00             call dword ptr fs:[0x3d]
   C89  75f7                     jne 0xc82
   C8B  c6460f24                 mov byte ptr [esi + 0xf], 0x24
   C8F  ebef                     jmp 0xc80
   C91  53                       push ebx
   C92  6467ff168100             call dword ptr fs:[0x81]
   C98  b38b                     mov bl, 0x8b
   C9A  b70f                     mov bh, 0xf
   C9C  b9d5ffffff               mov ecx, 0xffffffd5
   CA1  baecffffff               mov edx, 0xffffffec
   CA6  6467ff169900             call dword ptr fs:[0x99]
   CAC  5b                       pop ebx
   CAD  f6d3                     not bl
   CAF  f6c340                   test bl, 0x40
   CB2  c3                       ret 
   CB3  6467ff262d01             jmp dword ptr fs:[0x12d]

; ==== CB9: Tower script CB9: step with FS:9D, visitor test, state handlers [ported] (army__02-building-cb9)
   CB9  84e4                     test ah, ah
   CBB  7429                     je 0xce6
   CBD  80fc01                   cmp ah, 1
   CC0  7425                     je 0xce7
   CC2  80fc05                   cmp ah, 5
   CC5  7401                     je 0xcc8
   CC7  c3                       ret 
   CC8  b800100000               mov eax, 0x1000
   CCD  807e1923                 cmp byte ptr [esi + 0x19], 0x23
   CD1  770d                     ja 0xce0
   CD3  8bfa                     mov edi, edx
   CD5  6467ff167100             call dword ptr fs:[0x71]
   CDB  8b4240                   mov eax, dword ptr [edx + 0x40]
   CDE  f7d0                     not eax
   CE0  a900100000               test eax, 0x1000
   CE5  c3                       ret 
   CE6  c3                       ret 
   CE7  f6461480                 test byte ptr [esi + 0x14], 0x80
   CEB  740a                     je 0xcf7
   CED  8066147f                 and byte ptr [esi + 0x14], 0x7f
   CF1  6467ff161d00             call dword ptr fs:[0x1d]
   CF7  6467ff16bd00             call dword ptr fs:[0xbd]
   CFD  6467ff164100             call dword ptr fs:[0x41]
   D03  53                       push ebx
   D04  0000                     add byte ptr [eax], al
   D06  001d0000001a             add byte ptr [0x1a000000], bl
   D0C  0000                     add byte ptr [eax], al
   D0E  001a                     add byte ptr [edx], bl
   D10  0000                     add byte ptr [eax], al
   D12  001a                     add byte ptr [edx], bl
   D14  0000                     add byte ptr [eax], al
   D16  007c0000                 add byte ptr [eax + eax], bh
   D1A  007502                   add byte ptr [ebp + 2], dh
   D1D  32c0                     xor al, al
   D1F  c3                       ret 
   D20  6467ff163d00             call dword ptr fs:[0x3d]
   D26  75f7                     jne 0xd1f
   D28  84db                     test bl, bl
   D2A  75f1                     jne 0xd1d
   D2C  66f746170001             test word ptr [esi + 0x17], 0x100
   D32  75e9                     jne 0xd1d
   D34  8a06                     mov al, byte ptr [esi]
   D36  b31c                     mov bl, 0x1c
   D38  b701                     mov bh, 1
   D3A  8b4e04                   mov ecx, dword ptr [esi + 4]
   D3D  8b5608                   mov edx, dword ptr [esi + 8]
   D40  83e906                   sub ecx, 6
   D43  83ea2f                   sub edx, 0x2f
   D46  56                       push esi
   D47  6467ff161900             call dword ptr fs:[0x19]
   D4D  5e                       pop esi
   D4E  66814e170001             or word ptr [esi + 0x17], 0x100
   D54  ebc7                     jmp 0xd1d
   D56  f6c340                   test bl, 0x40
   D59  75c2                     jne 0xd1d
   D5B  6467ff169d00             call dword ptr fs:[0x9d]
   D61  0cff                     or al, 0xff
   D63  c3                       ret 

; ==== D64: TowerTail [ported] (cx-c62-d64)
   D64  f6c340                   test bl, 0x40
   D67  74b4                     je 0xd1d
   D69  66816617fffe             and word ptr [esi + 0x17], 0xfeff
   D6F  f6460f02                 test byte ptr [esi + 0xf], 2
   D73  74a8                     je 0xd1d
   D75  806614c7                 and byte ptr [esi + 0x14], 0xc7
   D79  804e1448                 or byte ptr [esi + 0x14], 0x48
   D7D  eb9e                     jmp 0xd1d

; ==== D7F: Tower script CB9: tail call of the state 5 handler [ported] (army__02-building-d7f)
   D7F  6467ff262d01             jmp dword ptr fs:[0x12d]

; ==== D85: Gate script (D85): command states 2/3/4, completion in automatic mode, half-damage closing [ported] (wrk2-gate-d85)

; ==== D85: Countdown script D85 (variant of ARMY__01 7A0) [ported] (army__02-building-d85)
   D85  84e4                     test ah, ah
   D87  7406                     je 0xd8f
   D89  80fc01                   cmp ah, 1
   D8C  740e                     je 0xd9c
   D8E  c3                       ret 
   D8F  c6470f04                 mov byte ptr [edi + 0xf], 4
   D93  c6470c0a                 mov byte ptr [edi + 0xc], 0xa
   D97  c6471484                 mov byte ptr [edi + 0x14], 0x84
   D9B  c3                       ret 
   D9C  807e1900                 cmp byte ptr [esi + 0x19], 0
   DA0  0f8ead000000             jle 0xe53
   DA6  f6461480                 test byte ptr [esi + 0x14], 0x80
   DAA  7539                     jne 0xde5
   DAC  807e1919                 cmp byte ptr [esi + 0x19], 0x19
   DB0  7f11                     jg 0xdc3
   DB2  807e0f00                 cmp byte ptr [esi + 0xf], 0
   DB6  740b                     je 0xdc3
   DB8  c6460f00                 mov byte ptr [esi + 0xf], 0
   DBC  b003                     mov al, 3
   DBE  e9a8000000               jmp 0xe6b
   DC3  6467ff168d00             call dword ptr fs:[0x8d]
   DC9  8a4614                   mov al, byte ptr [esi + 0x14]
   DCC  a840                     test al, 0x40
   DCE  0f858f000000             jne 0xe63
   DD4  2407                     and al, 7
   DD6  7449                     je 0xe21
   DD8  3c02                     cmp al, 2
   DDA  7446                     je 0xe22
   DDC  3c03                     cmp al, 3
   DDE  7454                     je 0xe34
   DE0  3c04                     cmp al, 4
   DE2  7468                     je 0xe4c
   DE4  c3                       ret 
   DE5  c6461404                 mov byte ptr [esi + 0x14], 4
   DE9  c6461932                 mov byte ptr [esi + 0x19], 0x32
   DED  6467ff161d00             call dword ptr fs:[0x1d]
   DF3  b307                     mov bl, 7
   DF5  b701                     mov bh, 1
   DF7  8a06                     mov al, byte ptr [esi]
   DF9  8b4e04                   mov ecx, dword ptr [esi + 4]
   DFC  8b5608                   mov edx, dword ptr [esi + 8]
   DFF  83e923                   sub ecx, 0x23
   E02  83c208                   add edx, 8
   E05  50                       push eax
   E06  53                       push ebx
   E07  51                       push ecx
   E08  52                       push edx
   E09  56                       push esi
   E0A  6467ff161900             call dword ptr fs:[0x19]
   E10  5e                       pop esi
   E11  5a                       pop edx
   E12  59                       pop ecx
   E13  5b                       pop ebx
   E14  58                       pop eax
   E15  83c142                   add ecx, 0x42
   E18  56                       push esi
   E19  6467ff161900             call dword ptr fs:[0x19]
   E1F  5e                       pop esi
   E20  c3                       ret 
   E21  c3                       ret 
   E22  c6460f18                 mov byte ptr [esi + 0xf], 0x18
   E26  6467ff169100             call dword ptr fs:[0x91]
   E2C  b000                     mov al, 0
   E2E  f6c340                   test bl, 0x40
   E31  7538                     jne 0xe6b
   E33  c3                       ret 
   E34  807e0f00                 cmp byte ptr [esi + 0xf], 0
   E38  7404                     je 0xe3e
   E3A  c6460f14                 mov byte ptr [esi + 0xf], 0x14
   E3E  6467ff169500             call dword ptr fs:[0x95]
   E44  b000                     mov al, 0
   E46  f6c340                   test bl, 0x40
   E49  7520                     jne 0xe6b
   E4B  c3                       ret 
   E4C  6467ff16c100             call dword ptr fs:[0xc1]
   E52  c3                       ret 
   E53  fe4e19                   dec byte ptr [esi + 0x19]
   E56  807e19fa                 cmp byte ptr [esi + 0x19], 0xfa
   E5A  77c5                     ja 0xe21
   E5C  6467ff161500             call dword ptr fs:[0x15]
   E62  c3                       ret 
   E63  8a4614                   mov al, byte ptr [esi + 0x14]
   E66  c0e803                   shr al, 3
   E69  2407                     and al, 7
   E6B  884614                   mov byte ptr [esi + 0x14], al
   E6E  32e4                     xor ah, ah
   E70  886615                   mov byte ptr [esi + 0x15], ah
   E73  886623                   mov byte ptr [esi + 0x23], ah
   E76  e948ffffff               jmp 0xdc3

; ==== E7B: Building script E7B: init, step, voice, table AH=6, six state handlers [ported] (army__02-building-e7b)
   E7B  84e4                     test ah, ah
   E7D  7410                     je 0xe8f
   E7F  80fc01                   cmp ah, 1
   E82  742f                     je 0xeb3
   E84  80fc02                   cmp ah, 2
   E87  7415                     je 0xe9e
   E89  80fc06                   cmp ah, 6
   E8C  7417                     je 0xea5
   E8E  c3                       ret 
   E8F  b8ffffffff               mov eax, 0xffffffff
   E94  884727                   mov byte ptr [edi + 0x27], al
   E97  894722                   mov dword ptr [edi + 0x22], eax
   E9A  884726                   mov byte ptr [edi + 0x26], al
   E9D  c3                       ret 
   E9E  6467ff16cd00             call dword ptr fs:[0xcd]
   EA4  c3                       ret 
   EA5  baa5000000               mov edx, 0xa5
   EAA  e800000000               call 0xeaf
   EAF  58                       pop eax
   EB0  03d0                     add edx, eax
   EB2  c3                       ret 
   EB3  f6461480                 test byte ptr [esi + 0x14], 0x80
   EB7  7410                     je 0xec9
   EB9  8066147f                 and byte ptr [esi + 0x14], 0x7f
   EBD  6467ff161d00             call dword ptr fs:[0x1d]
   EC3  6467ff168500             call dword ptr fs:[0x85]
   EC9  6467ff164100             call dword ptr fs:[0x41]
   ECF  3300                     xor eax, dword ptr [eax]
   ED1  0000                     add byte ptr [eax], al
   ED3  2500000022               and eax, 0x22000000
   ED8  0000                     add byte ptr [eax], al
   EDA  006d00                   add byte ptr [ebp], ch
   EDD  0000                     add byte ptr [eax], al
   EDF  a5                       movsd dword ptr es:[edi], dword ptr [esi]
   EE0  0000                     add byte ptr [eax], al
   EE2  00b100000075             add byte ptr [ecx + 0x75000000], dh
   EE8  0ac6                     or al, dh
   EEA  46                       inc esi
   EEB  22ff                     and bh, bh
   EED  c64627ff                 mov byte ptr [esi + 0x27], 0xff
   EF1  32c0                     xor al, al
   EF3  c3                       ret 
   EF4  6467ff163d00             call dword ptr fs:[0x3d]
   EFA  75f7                     jne 0xef3
   EFC  c6460f24                 mov byte ptr [esi + 0xf], 0x24
   F00  ebef                     jmp 0xef1
   F02  53                       push ebx
   F03  b80c000000               mov eax, 0xc
   F08  bb1f010000               mov ebx, 0x11f
   F0D  6467ff162901             call dword ptr fs:[0x129]
   F13  b38b                     mov bl, 0x8b
   F15  b70f                     mov bh, 0xf
   F17  b920000000               mov ecx, 0x20
   F1C  baeeffffff               mov edx, 0xffffffee
   F21  6467ff169900             call dword ptr fs:[0x99]
   F27  5b                       pop ebx
   F28  804e0f10                 or byte ptr [esi + 0xf], 0x10
   F2C  807e22ff                 cmp byte ptr [esi + 0x22], 0xff
   F30  7504                     jne 0xf36
   F32  80660fef                 and byte ptr [esi + 0xf], 0xef
   F36  f6d3                     not bl
   F38  f6c340                   test bl, 0x40
   F3B  c3                       ret 
   F3C  ba0d000000               mov edx, 0xd
   F41  6467ff165100             call dword ptr fs:[0x51]
   F47  c74622ffffffff           mov dword ptr [esi + 0x22], 0xffffffff
   F4E  c64626ff                 mov byte ptr [esi + 0x26], 0xff
   F52  eb9d                     jmp 0xef1
   F54  0000                     add byte ptr [eax], al
   F56  0000                     add byte ptr [eax], al
   F58  0000                     add byte ptr [eax], al
   F5A  8005b303010e58           add byte ptr [0xe0103b3], 0x58
   F61  06                       push es
   F62  0107                     add dword ptr [edi], eax
   F64  1504010d48               adc eax, 0x480d0104
   F69  06                       push es
   F6A  0810                     or byte ptr [eax], dl
   F6C  d106                     rol dword ptr [esi], 1
   F6E  5a                       pop edx
   F6F  1a33                     sbb dh, byte ptr [ebx]
   F71  0b5aff                   or ebx, dword ptr [edx - 1]
   F74  bad5ffffff               mov edx, 0xffffffd5
   F79  6467ff164900             call dword ptr fs:[0x49]
   F7F  c3                       ret 
   F80  6467ff262d01             jmp dword ptr fs:[0x12d]

; ==== F86: Catapult (template 16): init, debris, step, voice, loading check [ported] (army02-catapult-f86)

; ==== F86: Unit script F86: init, voice, visitor test, death effects 16h..18h, step [ported] (army__02-unit-f86)
   F86  84e4                     test ah, ah
   F88  7430                     je 0xfba
   F8A  80fc01                   cmp ah, 1
   F8D  744a                     je 0xfd9
   F8F  80fc02                   cmp ah, 2
   F92  7406                     je 0xf9a
   F94  80fc05                   cmp ah, 5
   F97  7408                     je 0xfa1
   F99  c3                       ret 
   F9A  6467ff16d100             call dword ptr fs:[0xd1]
   FA0  c3                       ret 
   FA1  807e31ff                 cmp byte ptr [esi + 0x31], 0xff
   FA5  7512                     jne 0xfb9
   FA7  8bfa                     mov edi, edx
   FA9  6467ff167100             call dword ptr fs:[0x71]
   FAF  8b4240                   mov eax, dword ptr [edx + 0x40]
   FB2  f7d0                     not eax
   FB4  a900100000               test eax, 0x1000
   FB9  c3                       ret 
   FBA  c6470f07                 mov byte ptr [edi + 0xf], 7
   FBE  8bf7                     mov esi, edi
   FC0  8ac3                     mov al, bl
   FC2  6467ff164d00             call dword ptr fs:[0x4d]
   FC8  8bfe                     mov edi, esi
   FCA  6467ff160901             call dword ptr fs:[0x109]
   FD0  88472e                   mov byte ptr [edi + 0x2e], al
   FD3  8a07                     mov al, byte ptr [edi]
   FD5  884732                   mov byte ptr [edi + 0x32], al
   FD8  c3                       ret 
   FD9  807e1900                 cmp byte ptr [esi + 0x19], 0
   FDD  7540                     jne 0x101f
   FDF  668b4617                 mov ax, word ptr [esi + 0x17]
   FE3  2418                     and al, 0x18
   FE5  3c10                     cmp al, 0x10
   FE7  7536                     jne 0x101f
   FE9  8a06                     mov al, byte ptr [esi]
   FEB  b316                     mov bl, 0x16
   FED  b701                     mov bh, 1
   FEF  8b4e04                   mov ecx, dword ptr [esi + 4]
   FF2  8b5608                   mov edx, dword ptr [esi + 8]
   FF5  6467ff161900             call dword ptr fs:[0x19]
   FFB  8a06                     mov al, byte ptr [esi]
   FFD  b317                     mov bl, 0x17
   FFF  b701                     mov bh, 1
  1001  8b4e04                   mov ecx, dword ptr [esi + 4]
  1004  8b5608                   mov edx, dword ptr [esi + 8]
  1007  6467ff161900             call dword ptr fs:[0x19]
  100D  8a06                     mov al, byte ptr [esi]
  100F  b318                     mov bl, 0x18
  1011  b701                     mov bh, 1
  1013  8b4e04                   mov ecx, dword ptr [esi + 4]
  1016  8b5608                   mov edx, dword ptr [esi + 8]
  1019  6467ff161900             call dword ptr fs:[0x19]
  101F  f6461480                 test byte ptr [esi + 0x14], 0x80
  1023  740a                     je 0x102f
  1025  8066147f                 and byte ptr [esi + 0x14], 0x7f
  1029  6467ff161d00             call dword ptr fs:[0x1d]
  102F  6467ff16dd00             call dword ptr fs:[0xdd]
  1035  6467ff161501             call dword ptr fs:[0x115]
  103B  807e31ff                 cmp byte ptr [esi + 0x31], 0xff
  103F  7422                     je 0x1063
  1041  c6460f07                 mov byte ptr [esi + 0xf], 7
  1045  6467ff16e100             call dword ptr fs:[0xe1]
  104B  2100                     and dword ptr [eax], eax
  104D  0000                     add byte ptr [eax], al
  104F  1b00                     sbb eax, dword ptr [eax]
  1051  0000                     add byte ptr [eax], al
  1053  27                       daa 
  1054  0000                     add byte ptr [eax], al
  1056  0018                     add byte ptr [eax], bl
  1058  0000                     add byte ptr [eax], al
  105A  0018                     add byte ptr [eax], bl
  105C  0000                     add byte ptr [eax], al
  105E  0018                     add byte ptr [eax], bl
  1060  0000                     add byte ptr [eax], al
  1062  0032                     add byte ptr [edx], dh
  1064  c0c364                   rol bl, 0x64

; ==== 1066: JMP FS:[E9] → LE:1 8273 [partial] (cx-c76-02-1066) (starts inside the previous instruction: the linear sweep is misaligned here)
  1067  67ff26e900               jmp dword ptr [0xe9]
  106C  6467ff26ed00             jmp dword ptr fs:[0xed]
  1072  6467ff26f100             jmp dword ptr fs:[0xf1]

; ==== 1078: Script 1078: init, FS:D5 tail call, step with the FS:C5 frame offset [ported] (army__02-unit-1078)
  1078  84e4                     test ah, ah
  107A  740b                     je 0x1087
  107C  80fc01                   cmp ah, 1
  107F  7416                     je 0x1097
  1081  80fc04                   cmp ah, 4
  1084  7406                     je 0x108c
  1086  c3                       ret 
  1087  c64720ff                 mov byte ptr [edi + 0x20], 0xff
  108B  c3                       ret 
  108C  bb04040000               mov ebx, 0x404
  1091  6467ff26d500             jmp dword ptr fs:[0xd5]
  1097  f6461480                 test byte ptr [esi + 0x14], 0x80
  109B  7421                     je 0x10be
  109D  8066147f                 and byte ptr [esi + 0x14], 0x7f
  10A1  6467ff161d00             call dword ptr fs:[0x1d]
  10A7  2407                     and al, 7
  10A9  c6462320                 mov byte ptr [esi + 0x23], 0x20
  10AD  3c03                     cmp al, 3
  10AF  742f                     je 0x10e0
  10B1  c6462310                 mov byte ptr [esi + 0x23], 0x10
  10B5  3c04                     cmp al, 4
  10B7  7427                     je 0x10e0
  10B9  c6462300                 mov byte ptr [esi + 0x23], 0
  10BD  c3                       ret 
  10BE  ff7748                   push dword ptr [edi + 0x48]
  10C1  57                       push edi
  10C2  0fb64623                 movzx eax, byte ptr [esi + 0x23]
  10C6  66014748                 add word ptr [edi + 0x48], ax
  10CA  6467ff16c500             call dword ptr fs:[0xc5]
  10D0  5f                       pop edi
  10D1  8f4748                   pop dword ptr [edi + 0x48]
  10D4  807e1504                 cmp byte ptr [esi + 0x15], 4
  10D8  7506                     jne 0x10e0
  10DA  807e1900                 cmp byte ptr [esi + 0x19], 0
  10DE  7e01                     jle 0x10e1
  10E0  c3                       ret 
  10E1  fe4e19                   dec byte ptr [esi + 0x19]
  10E4  807e19fa                 cmp byte ptr [esi + 0x19], 0xfa
  10E8  77f6                     ja 0x10e0
  10EA  6467ff161500             call dword ptr fs:[0x15]
  10F0  c3                       ret 

; ==== 10F1: Leader (template 20): init, step with FS:13E, voice, table, continuation [ported] (army__02-leader-10f1)
  10F1  84e4                     test ah, ah
  10F3  7425                     je 0x111a
  10F5  80fc01                   cmp ah, 1
  10F8  743a                     je 0x1134
  10FA  80fc02                   cmp ah, 2
  10FD  7406                     je 0x1105
  10FF  80fc06                   cmp ah, 6
  1102  7408                     je 0x110c
  1104  c3                       ret 
  1105  6467ff16d100             call dword ptr fs:[0xd1]
  110B  c3                       ret 
  110C  ba92000000               mov edx, 0x92
  1111  e800000000               call 0x1116
  1116  58                       pop eax
  1117  03d0                     add edx, eax
  1119  c3                       ret 
  111A  c6470f07                 mov byte ptr [edi + 0xf], 7
  111E  8bf7                     mov esi, edi
  1120  8ac3                     mov al, bl
  1122  6467ff164d00             call dword ptr fs:[0x4d]
  1128  8bfe                     mov edi, esi
  112A  6467ff160901             call dword ptr fs:[0x109]
  1130  88472e                   mov byte ptr [edi + 0x2e], al
  1133  c3                       ret 
  1134  f6461480                 test byte ptr [esi + 0x14], 0x80
  1138  740a                     je 0x1144
  113A  8066147f                 and byte ptr [esi + 0x14], 0x7f
  113E  6467ff161d00             call dword ptr fs:[0x1d]
  1144  6467ff16dd00             call dword ptr fs:[0xdd]
  114A  6467ff163e01             call dword ptr fs:[0x13e]
  1150  6467ff16e100             call dword ptr fs:[0xe1]
  1156  350000002f               xor eax, 0x2f000000
  115B  0000                     add byte ptr [eax], al
  115D  003b                     add byte ptr [ebx], bh
  115F  0000                     add byte ptr [eax], al
  1161  002c00                   add byte ptr [eax + eax], ch
  1164  0000                     add byte ptr [eax], al
  1166  41                       inc ecx
  1167  0000                     add byte ptr [eax], al
  1169  002c00                   add byte ptr [eax + eax], ch
  116C  0000                     add byte ptr [eax], al
  116E  807e1900                 cmp byte ptr [esi + 0x19], 0
  1172  7f0e                     jg 0x1182
  1174  66f746178000             test word ptr [esi + 0x17], 0x80
  117A  7506                     jne 0x1182
  117C  6467ff16af01             call dword ptr fs:[0x1af]
  1182  32c0                     xor al, al
  1184  c3                       ret 
  1185  6467ff26e900             jmp dword ptr fs:[0xe9]
  118B  6467ff26ed00             jmp dword ptr fs:[0xed]
  1191  6467ff26f100             jmp dword ptr fs:[0xf1]
  1197  ba06000000               mov edx, 6
  119C  6467ff165100             call dword ptr fs:[0x51]
  11A2  80660fef                 and byte ptr [esi + 0xf], 0xef
  11A6  ebda                     jmp 0x1182
  11A8  0000                     add byte ptr [eax], al
  11AA  0000                     add byte ptr [eax], al
  11AC  0000                     add byte ptr [eax], al
  11AE  800267                   add byte ptr [edx], 0x67
  11B1  0301                     add eax, dword ptr [ecx]
  11B3  ff84e4741280fc           inc dword ptr [esp - 0x37fed8c]

; ==== 11B4: Standard unit script (horseman): init, step, voice [ported] (army__02-unit-script-11b4) (starts inside the previous instruction: the linear sweep is misaligned here)
  11BA  01742780                 add dword ptr [edi - 0x80], esi
  11BE  fc                       cld 
  11BF  027401c3                 add dh, byte ptr [ecx + eax - 0x3d]
  11C3  6467ff16d100             call dword ptr fs:[0xd1]
  11C9  c3                       ret 
  11CA  c6470f07                 mov byte ptr [edi + 0xf], 7
  11CE  8bf7                     mov esi, edi
  11D0  8ac3                     mov al, bl
  11D2  6467ff164d00             call dword ptr fs:[0x4d]
  11D8  8bfe                     mov edi, esi
  11DA  6467ff160901             call dword ptr fs:[0x109]
  11E0  88472e                   mov byte ptr [edi + 0x2e], al
  11E3  c3                       ret 
  11E4  f6461480                 test byte ptr [esi + 0x14], 0x80
  11E8  740a                     je 0x11f4
  11EA  8066147f                 and byte ptr [esi + 0x14], 0x7f
  11EE  6467ff161d00             call dword ptr fs:[0x1d]
  11F4  6467ff16dd00             call dword ptr fs:[0xdd]
  11FA  6467ff16e100             call dword ptr fs:[0xe1]
  1200  2100                     and dword ptr [eax], eax
  1202  0000                     add byte ptr [eax], al
  1204  1b00                     sbb eax, dword ptr [eax]
  1206  0000                     add byte ptr [eax], al
  1208  27                       daa 
  1209  0000                     add byte ptr [eax], al
  120B  0018                     add byte ptr [eax], bl
  120D  0000                     add byte ptr [eax], al
  120F  0018                     add byte ptr [eax], bl
  1211  0000                     add byte ptr [eax], al
  1213  0018                     add byte ptr [eax], bl
  1215  0000                     add byte ptr [eax], al
  1217  0032                     add byte ptr [edx], dh
  1219  c0c364                   rol bl, 0x64

; ==== 121B: JMP FS:[E9] → LE:1 8273 [partial] (cx-c76-02-121b) (starts inside the previous instruction: the linear sweep is misaligned here)
  121C  67ff26e900               jmp dword ptr [0xe9]
  1221  6467ff26ed00             jmp dword ptr fs:[0xed]
  1227  6467ff26f100             jmp dword ptr fs:[0xf1]

; ==== 122D: Building script 122D: init, step, voice, table AH=6, six state handlers [ported] (army__02-building-122d)
  122D  84e4                     test ah, ah
  122F  7410                     je 0x1241
  1231  80fc01                   cmp ah, 1
  1234  742f                     je 0x1265
  1236  80fc02                   cmp ah, 2
  1239  7415                     je 0x1250
  123B  80fc06                   cmp ah, 6
  123E  7417                     je 0x1257
  1240  c3                       ret 
  1241  b8ffffffff               mov eax, 0xffffffff
  1246  884727                   mov byte ptr [edi + 0x27], al
  1249  894722                   mov dword ptr [edi + 0x22], eax
  124C  884726                   mov byte ptr [edi + 0x26], al
  124F  c3                       ret 
  1250  6467ff16cd00             call dword ptr fs:[0xcd]
  1256  c3                       ret 
  1257  baab000000               mov edx, 0xab
  125C  e800000000               call 0x1261
  1261  58                       pop eax
  1262  03d0                     add edx, eax
  1264  c3                       ret 
  1265  f6461480                 test byte ptr [esi + 0x14], 0x80
  1269  740a                     je 0x1275
  126B  8066147f                 and byte ptr [esi + 0x14], 0x7f
  126F  6467ff161d00             call dword ptr fs:[0x1d]
  1275  6467ff164100             call dword ptr fs:[0x41]
  127B  5f                       pop edi
  127C  0000                     add byte ptr [eax], al
  127E  002500000022             add byte ptr [0x22000000], ah
  1284  0000                     add byte ptr [eax], al
  1286  0022                     add byte ptr [edx], ah
  1288  0000                     add byte ptr [eax], al
  128A  00850000009d             add byte ptr [ebp - 0x63000000], al
  1290  0000                     add byte ptr [eax], al
  1292  00750a                   add byte ptr [ebp + 0xa], dh
  1295  c64622ff                 mov byte ptr [esi + 0x22], 0xff
  1299  c64627ff                 mov byte ptr [esi + 0x27], 0xff
  129D  32c0                     xor al, al
  129F  c3                       ret 
  12A0  6467ff163d00             call dword ptr fs:[0x3d]
  12A6  75f7                     jne 0x129f
  12A8  c6460f24                 mov byte ptr [esi + 0xf], 0x24
  12AC  84db                     test bl, bl
  12AE  75ed                     jne 0x129d
  12B0  66f746170001             test word ptr [esi + 0x17], 0x100
  12B6  75e5                     jne 0x129d
  12B8  8a06                     mov al, byte ptr [esi]
  12BA  b31c                     mov bl, 0x1c
  12BC  b701                     mov bh, 1
  12BE  8b4e04                   mov ecx, dword ptr [esi + 4]
  12C1  8b5608                   mov edx, dword ptr [esi + 8]
  12C4  83c102                   add ecx, 2
  12C7  83ea0a                   sub edx, 0xa
  12CA  56                       push esi
  12CB  6467ff161900             call dword ptr fs:[0x19]
  12D1  5e                       pop esi
  12D2  66814e170001             or word ptr [esi + 0x17], 0x100
  12D8  ebc3                     jmp 0x129d
  12DA  53                       push ebx
  12DB  b80d000000               mov eax, 0xd
  12E0  bb1f070000               mov ebx, 0x71f
  12E5  6467ff162901             call dword ptr fs:[0x129]
  12EB  5b                       pop ebx
  12EC  804e0f10                 or byte ptr [esi + 0xf], 0x10
  12F0  807e22ff                 cmp byte ptr [esi + 0x22], 0xff
  12F4  7504                     jne 0x12fa
  12F6  80660fef                 and byte ptr [esi + 0xf], 0xef
  12FA  f6d3                     not bl
  12FC  f6c340                   test bl, 0x40
  12FF  c3                       ret 
  1300  ba01000000               mov edx, 1
  1305  6467ff164900             call dword ptr fs:[0x49]
  130B  c3                       ret 
  130C  0000                     add byte ptr [eax], al
  130E  0000                     add byte ptr [eax], al
  1310  0000                     add byte ptr [eax], al
  1312  8015a4083cff64           adc byte ptr [0xff3c08a4], 0x64
  1319  67ff262d01               jmp dword ptr [0x12d]

; ==== 131E: Building scripts 131E and 137A: step, state handlers [ported] (army__02-building-131e)
  131E  84e4                     test ah, ah
  1320  7406                     je 0x1328
  1322  80fc01                   cmp ah, 1
  1325  7402                     je 0x1329
  1327  c3                       ret 
  1328  c3                       ret 
  1329  f6461480                 test byte ptr [esi + 0x14], 0x80
  132D  740a                     je 0x1339
  132F  8066147f                 and byte ptr [esi + 0x14], 0x7f
  1333  6467ff161d00             call dword ptr fs:[0x1d]
  1339  6467ff164100             call dword ptr fs:[0x41]
  133F  1d0000002f               sbb eax, 0x2f000000
  1344  0000                     add byte ptr [eax], al
  1346  001a                     add byte ptr [edx], bl
  1348  0000                     add byte ptr [eax], al
  134A  001a                     add byte ptr [edx], bl
  134C  0000                     add byte ptr [eax], al
  134E  001a                     add byte ptr [edx], bl
  1350  0000                     add byte ptr [eax], al
  1352  003500000075             add byte ptr [0x75000000], dh
  1358  0232                     add dh, byte ptr [edx]
  135A  c0c3b8                   rol bl, 0xb8
  135D  0400                     add al, 0
  135F  0000                     add byte ptr [eax], al
  1361  bb0f000000               mov ebx, 0xf
  1366  6467ff162901             call dword ptr fs:[0x129]
  136C  ebeb                     jmp 0x1359
  136E  6467ff263d00             jmp dword ptr fs:[0x3d]
  1374  6467ff262d01             jmp dword ptr fs:[0x12d]
  137A  84e4                     test ah, ah
  137C  7406                     je 0x1384
  137E  80fc01                   cmp ah, 1
  1381  7402                     je 0x1385
  1383  c3                       ret 
  1384  c3                       ret 
  1385  f6461480                 test byte ptr [esi + 0x14], 0x80
  1389  740a                     je 0x1395
  138B  8066147f                 and byte ptr [esi + 0x14], 0x7f
  138F  6467ff161d00             call dword ptr fs:[0x1d]
  1395  6467ff164100             call dword ptr fs:[0x41]
  139B  1d0000002f               sbb eax, 0x2f000000
  13A0  0000                     add byte ptr [eax], al
  13A2  001a                     add byte ptr [edx], bl
  13A4  0000                     add byte ptr [eax], al
  13A6  001a                     add byte ptr [edx], bl
  13A8  0000                     add byte ptr [eax], al
  13AA  001a                     add byte ptr [edx], bl
  13AC  0000                     add byte ptr [eax], al
  13AE  003500000075             add byte ptr [0x75000000], dh
  13B4  0232                     add dh, byte ptr [edx]
  13B6  c0c3b8                   rol bl, 0xb8
  13B9  0e                       push cs
  13BA  0000                     add byte ptr [eax], al
  13BC  00bbff000000             add byte ptr [ebx + 0xff], bh
  13C2  6467ff162901             call dword ptr fs:[0x129]
  13C8  ebeb                     jmp 0x13b5
  13CA  6467ff263d00             jmp dword ptr fs:[0x3d]
  13D0  6467ff262d01             jmp dword ptr fs:[0x12d]

; ==== 13D6: Fence (template 25): init, step, shape table [ported] (army__02-fenceB3-13d6)
  13D6  84e4                     test ah, ah
  13D8  740b                     je 0x13e5
  13DA  80fc01                   cmp ah, 1
  13DD  744a                     je 0x1429
  13DF  80fc09                   cmp ah, 9
  13E2  7435                     je 0x1419
  13E4  c3                       ret 
  13E5  8bf7                     mov esi, edi
  13E7  6467ff161d00             call dword ptr fs:[0x1d]
  13ED  ba03000000               mov edx, 3
  13F2  32c0                     xor al, al
  13F4  b455                     mov ah, 0x55
  13F6  6467ff165500             call dword ptr fs:[0x55]
  13FC  8bfe                     mov edi, esi
  13FE  c3                       ret 
  13FF  0000                     add byte ptr [eax], al
  1401  0001                     add byte ptr [ecx], al
  1403  0010                     add byte ptr [eax], dl
  1405  0011                     add byte ptr [ecx], dl
  1407  010401                   add dword ptr [ecx + eax], eax
  140A  40                       inc eax
  140B  01440205                 add dword ptr [edx + eax + 5], eax
  140F  031404                   add edx, dword ptr [esp + eax]
  1412  41                       inc ecx
  1413  05500655ff               add eax, 0xff550650
  1418  ff                       .byte 0xff
  1419  badcffffff               mov edx, 0xffffffdc
  141E  e800000000               call 0x1423
  1423  58                       pop eax
  1424  03d0                     add edx, eax
  1426  b455                     mov ah, 0x55
  1428  c3                       ret 
  1429  f6461480                 test byte ptr [esi + 0x14], 0x80
  142D  740a                     je 0x1439
  142F  8066147f                 and byte ptr [esi + 0x14], 0x7f
  1433  6467ff161d00             call dword ptr fs:[0x1d]
  1439  6467ff164100             call dword ptr fs:[0x41]
  143F  1a00                     sbb al, byte ptr [eax]
  1441  0000                     add byte ptr [eax], al
  1443  1d0000001a               sbb eax, 0x1a000000
  1448  0000                     add byte ptr [eax], al
  144A  001a                     add byte ptr [edx], bl
  144C  0000                     add byte ptr [eax], al
  144E  001a                     add byte ptr [edx], bl
  1450  0000                     add byte ptr [eax], al
  1452  001a                     add byte ptr [edx], bl
  1454  0000                     add byte ptr [eax], al
  1456  007502                   add byte ptr [ebp + 2], dh
  1459  32c0                     xor al, al
  145B  c3                       ret 
  145C  6467ff263d00             jmp dword ptr fs:[0x3d]

; ==== 1462: Ballista (template 26): as the catapult with two kinds of debris [ported] (army02-ballista-1462)

; ==== 1462: Unit script 1462: death effects 16h and 18h (the call of the effect 17h is missing in the original) [ported] (army__02-unit-1462)
  1462  84e4                     test ah, ah
  1464  7430                     je 0x1496
  1466  80fc01                   cmp ah, 1
  1469  744a                     je 0x14b5
  146B  80fc02                   cmp ah, 2
  146E  7406                     je 0x1476
  1470  80fc05                   cmp ah, 5
  1473  7408                     je 0x147d
  1475  c3                       ret 
  1476  6467ff16d100             call dword ptr fs:[0xd1]
  147C  c3                       ret 
  147D  807e31ff                 cmp byte ptr [esi + 0x31], 0xff
  1481  7512                     jne 0x1495
  1483  8bfa                     mov edi, edx
  1485  6467ff167100             call dword ptr fs:[0x71]
  148B  8b4240                   mov eax, dword ptr [edx + 0x40]
  148E  f7d0                     not eax
  1490  a900100000               test eax, 0x1000
  1495  c3                       ret 
  1496  c6470f07                 mov byte ptr [edi + 0xf], 7
  149A  8bf7                     mov esi, edi
  149C  8ac3                     mov al, bl
  149E  6467ff164d00             call dword ptr fs:[0x4d]
  14A4  8bfe                     mov edi, esi
  14A6  6467ff160901             call dword ptr fs:[0x109]
  14AC  88472e                   mov byte ptr [edi + 0x2e], al
  14AF  8a07                     mov al, byte ptr [edi]
  14B1  884732                   mov byte ptr [edi + 0x32], al
  14B4  c3                       ret 
  14B5  807e1900                 cmp byte ptr [esi + 0x19], 0
  14B9  753a                     jne 0x14f5
  14BB  668b4617                 mov ax, word ptr [esi + 0x17]
  14BF  2418                     and al, 0x18
  14C1  3c10                     cmp al, 0x10
  14C3  7530                     jne 0x14f5
  14C5  8a06                     mov al, byte ptr [esi]
  14C7  b316                     mov bl, 0x16
  14C9  b701                     mov bh, 1
  14CB  8b4e04                   mov ecx, dword ptr [esi + 4]
  14CE  8b5608                   mov edx, dword ptr [esi + 8]
  14D1  6467ff161900             call dword ptr fs:[0x19]
  14D7  8a06                     mov al, byte ptr [esi]
  14D9  b317                     mov bl, 0x17
  14DB  b701                     mov bh, 1
  14DD  8b4e04                   mov ecx, dword ptr [esi + 4]
  14E0  8b5608                   mov edx, dword ptr [esi + 8]
  14E3  8a06                     mov al, byte ptr [esi]
  14E5  b318                     mov bl, 0x18
  14E7  b701                     mov bh, 1
  14E9  8b4e04                   mov ecx, dword ptr [esi + 4]
  14EC  8b5608                   mov edx, dword ptr [esi + 8]
  14EF  6467ff161900             call dword ptr fs:[0x19]
  14F5  f6461480                 test byte ptr [esi + 0x14], 0x80
  14F9  740a                     je 0x1505
  14FB  8066147f                 and byte ptr [esi + 0x14], 0x7f
  14FF  6467ff161d00             call dword ptr fs:[0x1d]
  1505  6467ff16dd00             call dword ptr fs:[0xdd]
  150B  6467ff161501             call dword ptr fs:[0x115]
  1511  807e31ff                 cmp byte ptr [esi + 0x31], 0xff
  1515  7422                     je 0x1539
  1517  c6460f07                 mov byte ptr [esi + 0xf], 7
  151B  6467ff16e100             call dword ptr fs:[0xe1]
  1521  2100                     and dword ptr [eax], eax
  1523  0000                     add byte ptr [eax], al
  1525  1b00                     sbb eax, dword ptr [eax]
  1527  0000                     add byte ptr [eax], al
  1529  27                       daa 
  152A  0000                     add byte ptr [eax], al
  152C  0018                     add byte ptr [eax], bl
  152E  0000                     add byte ptr [eax], al
  1530  0018                     add byte ptr [eax], bl
  1532  0000                     add byte ptr [eax], al
  1534  0018                     add byte ptr [eax], bl
  1536  0000                     add byte ptr [eax], al
  1538  0032                     add byte ptr [edx], dh
  153A  c0c364                   rol bl, 0x64

; ==== 153C: JMP FS:[E9] → LE:1 8273 [partial] (cx-c76-02-153c) (starts inside the previous instruction: the linear sweep is misaligned here)
  153D  67ff26e900               jmp dword ptr [0xe9]
  1542  6467ff26ed00             jmp dword ptr fs:[0xed]
  1548  6467ff26f100             jmp dword ptr fs:[0xf1]

; ==== 154E: Unit script 154E: participant scan for kinds 5/0Ah/0Bh/10h, effect 8Bh [ported] (army__02-script-154e)
  154E  84e4                     test ah, ah
  1550  7412                     je 0x1564
  1552  80fc01                   cmp ah, 1
  1555  7427                     je 0x157e
  1557  80fc02                   cmp ah, 2
  155A  7401                     je 0x155d
  155C  c3                       ret 
  155D  6467ff16d100             call dword ptr fs:[0xd1]
  1563  c3                       ret 
  1564  c6470f07                 mov byte ptr [edi + 0xf], 7
  1568  8bf7                     mov esi, edi
  156A  8ac3                     mov al, bl
  156C  6467ff164d00             call dword ptr fs:[0x4d]
  1572  8bfe                     mov edi, esi
  1574  6467ff160901             call dword ptr fs:[0x109]
  157A  88472e                   mov byte ptr [edi + 0x2e], al
  157D  c3                       ret 
  157E  f6461480                 test byte ptr [esi + 0x14], 0x80
  1582  740a                     je 0x158e
  1584  8066147f                 and byte ptr [esi + 0x14], 0x7f
  1588  6467ff161d00             call dword ptr fs:[0x1d]
  158E  807e1900                 cmp byte ptr [esi + 0x19], 0
  1592  7e04                     jle 0x1598
  1594  c6461964                 mov byte ptr [esi + 0x19], 0x64
  1598  f6462e1f                 test byte ptr [esi + 0x2e], 0x1f
  159C  752a                     jne 0x15c8
  159E  6467ff166d00             call dword ptr fs:[0x6d]
  15A4  8d7934                   lea edi, [ecx + 0x34]
  15A7  b108                     mov cl, 8
  15A9  8a07                     mov al, byte ptr [edi]
  15AB  3c05                     cmp al, 5
  15AD  7415                     je 0x15c4
  15AF  3c0a                     cmp al, 0xa
  15B1  7411                     je 0x15c4
  15B3  3c0b                     cmp al, 0xb
  15B5  740d                     je 0x15c4
  15B7  3c10                     cmp al, 0x10
  15B9  7409                     je 0x15c4
  15BB  83c70e                   add edi, 0xe
  15BE  fec9                     dec cl
  15C0  75e7                     jne 0x15a9
  15C2  eb04                     jmp 0x15c8
  15C4  c6461900                 mov byte ptr [esi + 0x19], 0
  15C8  807e1900                 cmp byte ptr [esi + 0x19], 0
  15CC  7516                     jne 0x15e4
  15CE  c6462000                 mov byte ptr [esi + 0x20], 0
  15D2  b38b                     mov bl, 0x8b
  15D4  b701                     mov bh, 1
  15D6  8b4e04                   mov ecx, dword ptr [esi + 4]
  15D9  8b5608                   mov edx, dword ptr [esi + 8]
  15DC  56                       push esi
  15DD  6467ff161900             call dword ptr fs:[0x19]
  15E3  5e                       pop esi
  15E4  6467ff16dd00             call dword ptr fs:[0xdd]
  15EA  6467ff16e100             call dword ptr fs:[0xe1]
  15F0  2100                     and dword ptr [eax], eax
  15F2  0000                     add byte ptr [eax], al
  15F4  1b00                     sbb eax, dword ptr [eax]
  15F6  0000                     add byte ptr [eax], al
  15F8  27                       daa 
  15F9  0000                     add byte ptr [eax], al
  15FB  0018                     add byte ptr [eax], bl
  15FD  0000                     add byte ptr [eax], al
  15FF  0018                     add byte ptr [eax], bl
  1601  0000                     add byte ptr [eax], al
  1603  0018                     add byte ptr [eax], bl
  1605  0000                     add byte ptr [eax], al
  1607  0032                     add byte ptr [edx], dh
  1609  c0c364                   rol bl, 0x64

; ==== 160B: JMP FS:[E9] → LE:1 8273 [partial] (cx-c76-02-160b) (starts inside the previous instruction: the linear sweep is misaligned here)
  160C  67ff26e900               jmp dword ptr [0xe9]
  1611  6467ff26ed00             jmp dword ptr fs:[0xed]
  1617  6467ff26f100             jmp dword ptr fs:[0xf1]

; ==== 161D: Unit corpse effect (type 1) [ported] (unit-corpse)

; ==== 161D: Debris effect 161D (frame 235h) [ported] (army__02-script-161d)
  161D  80fc01                   cmp ah, 1
  1620  0f8484000000             je 0x16aa
  1626  53                       push ebx
  1627  8bf7                     mov esi, edi
  1629  6467ff16a100             call dword ptr fs:[0xa1]
  162F  5b                       pop ebx
  1630  7409                     je 0x163b
  1632  f7424002000000           test dword ptr [edx + 0x40], 2
  1639  7508                     jne 0x1643
  163B  3c02                     cmp al, 2
  163D  0f8496000000             je 0x16d9
  1643  8bfe                     mov edi, esi
  1645  668b4301                 mov ax, word ptr [ebx + 1]
  1649  66894703                 mov word ptr [edi + 3], ax
  164D  8a4303                   mov al, byte ptr [ebx + 3]
  1650  884702                   mov byte ptr [edi + 2], al
  1653  668b4317                 mov ax, word ptr [ebx + 0x17]
  1657  8ac8                     mov cl, al
  1659  c0e802                   shr al, 2
  165C  2404                     and al, 4
  165E  8a6325                   mov ah, byte ptr [ebx + 0x25]
  1661  80e407                   and ah, 7
  1664  d0ec                     shr ah, 1
  1666  02c4                     add al, ah
  1668  884706                   mov byte ptr [edi + 6], al
  166B  c7471858020000           mov dword ptr [edi + 0x18], 0x258
  1672  c60701                   mov byte ptr [edi], 1
  1675  c6471704                 mov byte ptr [edi + 0x17], 4
  1679  80e118                   and cl, 0x18
  167C  80f918                   cmp cl, 0x18
  167F  745b                     je 0x16dc
  1681  6467ff160901             call dword ptr fs:[0x109]
  1687  8bc8                     mov ecx, eax
  1689  8bd1                     mov edx, ecx
  168B  c0ea04                   shr dl, 4
  168E  80e10f                   and cl, 0xf
  1691  83ea07                   sub edx, 7
  1694  83e907                   sub ecx, 7
  1697  8a03                     mov al, byte ptr [ebx]
  1699  b383                     mov bl, 0x83
  169B  32ff                     xor bh, bh
  169D  034f07                   add ecx, dword ptr [edi + 7]
  16A0  03570c                   add edx, dword ptr [edi + 0xc]
  16A3  6467ff161900             call dword ptr fs:[0x19]
  16A9  c3                       ret 
  16AA  ff4e18                   dec dword ptr [esi + 0x18]
  16AD  752d                     jne 0x16dc
  16AF  c7461858020000           mov dword ptr [esi + 0x18], 0x258
  16B6  807e1704                 cmp byte ptr [esi + 0x17], 4
  16BA  7514                     jne 0x16d0
  16BC  33c0                     xor eax, eax
  16BE  8a4606                   mov al, byte ptr [esi + 6]
  16C1  8bd8                     mov ebx, eax
  16C3  03c0                     add eax, eax
  16C5  03c3                     add eax, ebx
  16C7  0535020000               add eax, 0x235
  16CC  66894603                 mov word ptr [esi + 3], ax
  16D0  66ff4603                 inc word ptr [esi + 3]
  16D4  fe4e17                   dec byte ptr [esi + 0x17]
  16D7  7503                     jne 0x16dc
  16D9  c606ff                   mov byte ptr [esi], 0xff
  16DC  c3                       ret 

; ==== 16DD: Effect scripts 16DD..end: kinds 7, 9, 16h..18h, 1Ah, 1Ch, 1Dh, 20h..28h [ported] (army__02-effects-16dd)
  16DD  80fc01                   cmp ah, 1
  16E0  7417                     je 0x16f9
  16E2  66c747036306             mov word ptr [edi + 3], 0x663
  16E8  c60707                   mov byte ptr [edi], 7
  16EB  64672b1e0800             sub ebx, dword ptr fs:[8]
  16F1  895f12                   mov dword ptr [edi + 0x12], ebx
  16F4  c6471118                 mov byte ptr [edi + 0x11], 0x18
  16F8  c3                       ret 
  16F9  8b4612                   mov eax, dword ptr [esi + 0x12]
  16FC  646703060800             add eax, dword ptr fs:[8]
  1702  80781900                 cmp byte ptr [eax + 0x19], 0
  1706  7f03                     jg 0x170b
  1708  c606ff                   mov byte ptr [esi], 0xff
  170B  c3                       ret 
  170C  80fc01                   cmp ah, 1
  170F  743e                     je 0x174f
  1711  668b4301                 mov ax, word ptr [ebx + 1]
  1715  66894703                 mov word ptr [edi + 3], ax
  1719  8a4303                   mov al, byte ptr [ebx + 3]
  171C  884702                   mov byte ptr [edi + 2], al
  171F  8a4317                   mov al, byte ptr [ebx + 0x17]
  1722  d0e8                     shr al, 1
  1724  83e00c                   and eax, 0xc
  1727  7402                     je 0x172b
  1729  2c04                     sub al, 4
  172B  8a4b25                   mov cl, byte ptr [ebx + 0x25]
  172E  80e107                   and cl, 7
  1731  d0e9                     shr cl, 1
  1733  02c1                     add al, cl
  1735  8d0440                   lea eax, [eax + eax*2]
  1738  05cd070000               add eax, 0x7cd
  173D  89471c                   mov dword ptr [edi + 0x1c], eax
  1740  c7471858020000           mov dword ptr [edi + 0x18], 0x258
  1747  c60709                   mov byte ptr [edi], 9
  174A  c6471704                 mov byte ptr [edi + 0x17], 4
  174E  c3                       ret 
  174F  ff4e18                   dec dword ptr [esi + 0x18]
  1752  7520                     jne 0x1774
  1754  c7461858020000           mov dword ptr [esi + 0x18], 0x258
  175B  807e1704                 cmp byte ptr [esi + 0x17], 4
  175F  7507                     jne 0x1768
  1761  8b461c                   mov eax, dword ptr [esi + 0x1c]
  1764  66894603                 mov word ptr [esi + 3], ax
  1768  66ff4603                 inc word ptr [esi + 3]
  176C  fe4e17                   dec byte ptr [esi + 0x17]
  176F  7503                     jne 0x1774
  1771  c606ff                   mov byte ptr [esi], 0xff
  1774  c3                       ret 
  1775  80fc01                   cmp ah, 1
  1778  740e                     je 0x1788
  177A  66c747030608             mov word ptr [edi + 3], 0x806
  1780  c60716                   mov byte ptr [edi], 0x16
  1783  c6471714                 mov byte ptr [edi + 0x17], 0x14
  1787  c3                       ret 
  1788  66ff4603                 inc word ptr [esi + 3]
  178C  fe4e17                   dec byte ptr [esi + 0x17]
  178F  7503                     jne 0x1794
  1791  c606ff                   mov byte ptr [esi], 0xff
  1794  c3                       ret 
  1795  80fc01                   cmp ah, 1
  1798  7418                     je 0x17b2
  179A  66c74703f207             mov word ptr [edi + 3], 0x7f2
  17A0  c60717                   mov byte ptr [edi], 0x17
  17A3  c6471602                 mov byte ptr [edi + 0x16], 2
  17A7  b005                     mov al, 5
  17A9  b304                     mov bl, 4
  17AB  6467ff16ad00             call dword ptr fs:[0xad]
  17B1  c3                       ret 
  17B2  807e0500                 cmp byte ptr [esi + 5], 0
  17B6  7467                     je 0x181f
  17B8  fe4617                   inc byte ptr [esi + 0x17]
  17BB  f6461701                 test byte ptr [esi + 0x17], 1
  17BF  7512                     jne 0x17d3
  17C1  66ff4603                 inc word ptr [esi + 3]
  17C5  66817e03fc07             cmp word ptr [esi + 3], 0x7fc
  17CB  7506                     jne 0x17d3
  17CD  66c74603f207             mov word ptr [esi + 3], 0x7f2
  17D3  6467ff16a500             call dword ptr fs:[0xa5]
  17D9  754c                     jne 0x1827
  17DB  fe4e16                   dec byte ptr [esi + 0x16]
  17DE  b808000000               mov eax, 8
  17E3  6467ff163500             call dword ptr fs:[0x35]
  17E9  b005                     mov al, 5
  17EB  32e4                     xor ah, ah
  17ED  6467ff16a900             call dword ptr fs:[0xa9]
  17F3  fec8                     dec al
  17F5  742d                     je 0x1824
  17F7  fec8                     dec al
  17F9  7417                     je 0x1812
  17FB  fe4e16                   dec byte ptr [esi + 0x16]
  17FE  740d                     je 0x180d
  1800  8bfe                     mov edi, esi
  1802  b001                     mov al, 1
  1804  b302                     mov bl, 2
  1806  6467ff16ad00             call dword ptr fs:[0xad]
  180C  c3                       ret 
  180D  c6460500                 mov byte ptr [esi + 5], 0
  1811  c3                       ret 
  1812  b807000000               mov eax, 7
  1817  6467ff163500             call dword ptr fs:[0x35]
  181D  eb05                     jmp 0x1824
  181F  fe4e16                   dec byte ptr [esi + 0x16]
  1822  7503                     jne 0x1827
  1824  c606ff                   mov byte ptr [esi], 0xff
  1827  c3                       ret 
  1828  80fc01                   cmp ah, 1
  182B  7418                     je 0x1845
  182D  66c74703fc07             mov word ptr [edi + 3], 0x7fc
  1833  c60718                   mov byte ptr [edi], 0x18
  1836  c6471602                 mov byte ptr [edi + 0x16], 2
  183A  b004                     mov al, 4
  183C  b304                     mov bl, 4
  183E  6467ff16ad00             call dword ptr fs:[0xad]
  1844  c3                       ret 
  1845  807e0500                 cmp byte ptr [esi + 5], 0
  1849  7464                     je 0x18af
  184B  fe4617                   inc byte ptr [esi + 0x17]
  184E  f6461701                 test byte ptr [esi + 0x17], 1
  1852  7512                     jne 0x1866
  1854  66ff4603                 inc word ptr [esi + 3]
  1858  66817e030608             cmp word ptr [esi + 3], 0x806
  185E  7506                     jne 0x1866
  1860  66c74603fc07             mov word ptr [esi + 3], 0x7fc
  1866  6467ff16a500             call dword ptr fs:[0xa5]
  186C  7549                     jne 0x18b7
  186E  b808000000               mov eax, 8
  1873  6467ff163500             call dword ptr fs:[0x35]
  1879  b006                     mov al, 6
  187B  32e4                     xor ah, ah
  187D  6467ff16a900             call dword ptr fs:[0xa9]
  1883  fec8                     dec al
  1885  742d                     je 0x18b4
  1887  fec8                     dec al
  1889  7417                     je 0x18a2
  188B  fe4e16                   dec byte ptr [esi + 0x16]
  188E  740d                     je 0x189d
  1890  8bfe                     mov edi, esi
  1892  b001                     mov al, 1
  1894  b302                     mov bl, 2
  1896  6467ff16ad00             call dword ptr fs:[0xad]
  189C  c3                       ret 
  189D  c6460500                 mov byte ptr [esi + 5], 0
  18A1  c3                       ret 
  18A2  b807000000               mov eax, 7
  18A7  6467ff163500             call dword ptr fs:[0x35]
  18AD  eb05                     jmp 0x18b4
  18AF  fe4e16                   dec byte ptr [esi + 0x16]
  18B2  7503                     jne 0x18b7
  18B4  c606ff                   mov byte ptr [esi], 0xff
  18B7  c3                       ret 
  18B8  80fc01                   cmp ah, 1
  18BB  741e                     je 0x18db
  18BD  8a4325                   mov al, byte ptr [ebx + 0x25]
  18C0  83e007                   and eax, 7
  18C3  c0e003                   shl al, 3
  18C6  0508060000               add eax, 0x608
  18CB  66894703                 mov word ptr [edi + 3], ax
  18CF  c6071a                   mov byte ptr [edi], 0x1a
  18D2  c6471602                 mov byte ptr [edi + 0x16], 2
  18D6  c6471707                 mov byte ptr [edi + 0x17], 7
  18DA  c3                       ret 
  18DB  807e1700                 cmp byte ptr [esi + 0x17], 0
  18DF  7412                     je 0x18f3
  18E1  fe4e16                   dec byte ptr [esi + 0x16]
  18E4  7515                     jne 0x18fb
  18E6  c6461602                 mov byte ptr [esi + 0x16], 2
  18EA  66ff4603                 inc word ptr [esi + 3]
  18EE  fe4e17                   dec byte ptr [esi + 0x17]
  18F1  eb08                     jmp 0x18fb
  18F3  fe4616                   inc byte ptr [esi + 0x16]
  18F6  7503                     jne 0x18fb
  18F8  c606ff                   mov byte ptr [esi], 0xff
  18FB  c3                       ret 
  18FC  80fc01                   cmp ah, 1
  18FF  7416                     je 0x1917
  1901  8a4303                   mov al, byte ptr [ebx + 3]
  1904  884702                   mov byte ptr [edi + 2], al
  1907  64672b1e0800             sub ebx, dword ptr fs:[8]
  190D  895f12                   mov dword ptr [edi + 0x12], ebx
  1910  c6071c                   mov byte ptr [edi], 0x1c
  1913  8bf7                     mov esi, edi
  1915  eb12                     jmp 0x1929
  1917  fe4e17                   dec byte ptr [esi + 0x17]
  191A  f6461701                 test byte ptr [esi + 0x17], 1
  191E  750d                     jne 0x192d
  1920  fe4616                   inc byte ptr [esi + 0x16]
  1923  807e160a                 cmp byte ptr [esi + 0x16], 0xa
  1927  7204                     jb 0x192d
  1929  c6461600                 mov byte ptr [esi + 0x16], 0
  192D  6467a10c00               mov eax, dword ptr fs:[0xc]
  1932  0fb64008                 movzx eax, byte ptr [eax + 8]
  1936  0408                     add al, 8
  1938  240e                     and al, 0xe
  193A  8d0480                   lea eax, [eax + eax*4]
  193D  024616                   add al, byte ptr [esi + 0x16]
  1940  051a080000               add eax, 0x81a
  1945  66894603                 mov word ptr [esi + 3], ax
  1949  8b7e12                   mov edi, dword ptr [esi + 0x12]
  194C  6467033e0800             add edi, dword ptr fs:[8]
  1952  66f747178000             test word ptr [edi + 0x17], 0x80
  1958  751f                     jne 0x1979
  195A  807f1900                 cmp byte ptr [edi + 0x19], 0
  195E  7e25                     jle 0x1985
  1960  6467ff167100             call dword ptr fs:[0x71]
  1966  0fb6424a                 movzx eax, byte ptr [edx + 0x4a]
  196A  02424b                   add al, byte ptr [edx + 0x4b]
  196D  0401                     add al, 1
  196F  66034248                 add ax, word ptr [edx + 0x48]
  1973  66394701                 cmp word ptr [edi + 1], ax
  1977  760f                     jbe 0x1988
  1979  66816717fffe             and word ptr [edi + 0x17], 0xfeff
  197F  8bfe                     mov edi, esi
  1981  32e4                     xor ah, ah
  1983  eb04                     jmp 0x1989
  1985  c606ff                   mov byte ptr [esi], 0xff
  1988  c3                       ret 
  1989  80fc01                   cmp ah, 1
  198C  7418                     je 0x19a6
  198E  66c747036a08             mov word ptr [edi + 3], 0x86a
  1994  c6071d                   mov byte ptr [edi], 0x1d
  1997  c6471600                 mov byte ptr [edi + 0x16], 0
  199B  b004                     mov al, 4
  199D  b304                     mov bl, 4
  199F  6467ff16ad00             call dword ptr fs:[0xad]
  19A5  c3                       ret 
  19A6  fe4617                   inc byte ptr [esi + 0x17]
  19A9  807e1600                 cmp byte ptr [esi + 0x16], 0
  19AD  754e                     jne 0x19fd
  19AF  f6461701                 test byte ptr [esi + 0x17], 1
  19B3  7512                     jne 0x19c7
  19B5  66ff4603                 inc word ptr [esi + 3]
  19B9  66817e037408             cmp word ptr [esi + 3], 0x874
  19BF  7506                     jne 0x19c7
  19C1  66c746036a08             mov word ptr [esi + 3], 0x86a
  19C7  6467ff16a500             call dword ptr fs:[0xa5]
  19CD  7536                     jne 0x1a05
  19CF  b002                     mov al, 2
  19D1  32e4                     xor ah, ah
  19D3  6467ff16a900             call dword ptr fs:[0xa9]
  19D9  fec8                     dec al
  19DB  7425                     je 0x1a02
  19DD  fec8                     dec al
  19DF  740f                     je 0x19f0
  19E1  fe4e16                   dec byte ptr [esi + 0x16]
  19E4  c6460500                 mov byte ptr [esi + 5], 0
  19E8  c7461200020000           mov dword ptr [esi + 0x12], 0x200
  19EF  c3                       ret 
  19F0  b807000000               mov eax, 7
  19F5  6467ff163500             call dword ptr fs:[0x35]
  19FB  eb05                     jmp 0x1a02
  19FD  ff4e12                   dec dword ptr [esi + 0x12]
  1A00  7503                     jne 0x1a05
  1A02  c606ff                   mov byte ptr [esi], 0xff
  1A05  c3                       ret 
  1A06  80fc01                   cmp ah, 1
  1A09  7434                     je 0x1a3f
  1A0B  668b4301                 mov ax, word ptr [ebx + 1]
  1A0F  66894703                 mov word ptr [edi + 3], ax
  1A13  8a4303                   mov al, byte ptr [ebx + 3]
  1A16  884702                   mov byte ptr [edi + 2], al
  1A19  8a4325                   mov al, byte ptr [ebx + 0x25]
  1A1C  83e007                   and eax, 7
  1A1F  d0e8                     shr al, 1
  1A21  8d048500000000           lea eax, [eax*4]
  1A28  05240a0000               add eax, 0xa24
  1A2D  89471c                   mov dword ptr [edi + 0x1c], eax
  1A30  c7471858020000           mov dword ptr [edi + 0x18], 0x258
  1A37  c60720                   mov byte ptr [edi], 0x20
  1A3A  c6471705                 mov byte ptr [edi + 0x17], 5
  1A3E  c3                       ret 
  1A3F  ff4e18                   dec dword ptr [esi + 0x18]
  1A42  7520                     jne 0x1a64
  1A44  c7461858020000           mov dword ptr [esi + 0x18], 0x258
  1A4B  807e1705                 cmp byte ptr [esi + 0x17], 5
  1A4F  7507                     jne 0x1a58
  1A51  8b461c                   mov eax, dword ptr [esi + 0x1c]
  1A54  66894603                 mov word ptr [esi + 3], ax
  1A58  66ff4603                 inc word ptr [esi + 3]
  1A5C  fe4e17                   dec byte ptr [esi + 0x17]
  1A5F  7503                     jne 0x1a64
  1A61  c606ff                   mov byte ptr [esi], 0xff
  1A64  c3                       ret 
  1A65  80fc01                   cmp ah, 1
  1A68  7419                     je 0x1a83
  1A6A  c60721                   mov byte ptr [edi], 0x21
  1A6D  668b4301                 mov ax, word ptr [ebx + 1]
  1A71  66894703                 mov word ptr [edi + 3], ax
  1A75  8a4303                   mov al, byte ptr [ebx + 3]
  1A78  884702                   mov byte ptr [edi + 2], al
  1A7B  c7471888130000           mov dword ptr [edi + 0x18], 0x1388
  1A82  c3                       ret 
  1A83  ff4e18                   dec dword ptr [esi + 0x18]
  1A86  7503                     jne 0x1a8b
  1A88  c606ff                   mov byte ptr [esi], 0xff
  1A8B  c3                       ret 
  1A8C  80fc01                   cmp ah, 1
  1A8F  74f2                     je 0x1a83
  1A91  c60722                   mov byte ptr [edi], 0x22
  1A94  ebd7                     jmp 0x1a6d
  1A96  80fc01                   cmp ah, 1
  1A99  74e8                     je 0x1a83
  1A9B  c60723                   mov byte ptr [edi], 0x23
  1A9E  ebcd                     jmp 0x1a6d
  1AA0  80fc01                   cmp ah, 1
  1AA3  74de                     je 0x1a83
  1AA5  c60724                   mov byte ptr [edi], 0x24
  1AA8  ebc3                     jmp 0x1a6d
  1AAA  80fc01                   cmp ah, 1
  1AAD  74d4                     je 0x1a83
  1AAF  c60725                   mov byte ptr [edi], 0x25
  1AB2  ebb9                     jmp 0x1a6d
  1AB4  80fc01                   cmp ah, 1
  1AB7  74ca                     je 0x1a83
  1AB9  c60727                   mov byte ptr [edi], 0x27
  1ABC  ebaf                     jmp 0x1a6d
  1ABE  80fc01                   cmp ah, 1
  1AC1  74c0                     je 0x1a83
  1AC3  c60728                   mov byte ptr [edi], 0x28
  1AC6  eba5                     jmp 0x1a6d
  1AC8  80fc01                   cmp ah, 1
  1ACB  7424                     je 0x1af1
  1ACD  8a4325                   mov al, byte ptr [ebx + 0x25]
  1AD0  83e007                   and eax, 7
  1AD3  8d1c4500000000           lea ebx, [eax*2]
  1ADA  8d84c38d0a0000           lea eax, [ebx + eax*8 + 0xa8d]
  1AE1  66894703                 mov word ptr [edi + 3], ax
  1AE5  c60726                   mov byte ptr [edi], 0x26
  1AE8  c6471602                 mov byte ptr [edi + 0x16], 2
  1AEC  c6471709                 mov byte ptr [edi + 0x17], 9
  1AF0  c3                       ret 
  1AF1  807e1700                 cmp byte ptr [esi + 0x17], 0
  1AF5  7412                     je 0x1b09
  1AF7  fe4e16                   dec byte ptr [esi + 0x16]
  1AFA  7515                     jne 0x1b11
  1AFC  c6461602                 mov byte ptr [esi + 0x16], 2
  1B00  66ff4603                 inc word ptr [esi + 3]
  1B04  fe4e17                   dec byte ptr [esi + 0x17]
  1B07  eb08                     jmp 0x1b11
  1B09  fe4616                   inc byte ptr [esi + 0x16]
  1B0C  7503                     jne 0x1b11
  1B0E  c606ff                   mov byte ptr [esi], 0xff
  1B11  c3                       ret 
