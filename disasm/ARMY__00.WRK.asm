; ARMY__00.WRK 5403 bytes, linear sweep (capstone), offsets object-relative

; ==== 0: Camp (template 0): the direction from the middle of the map and a random time [ported] (army00-camp-0)
     0  84e4                     test ah, ah
     2  7406                     je 0xa
     4  80fc01                   cmp ah, 1
     7  7443                     je 0x4c
     9  c3                       ret 
     A  33c9                     xor ecx, ecx
     C  8b4704                   mov eax, dword ptr [edi + 4]
     F  8b5f08                   mov ebx, dword ptr [edi + 8]
    12  2d00080000               sub eax, 0x800
    17  7904                     jns 0x1d
    19  f7d8                     neg eax
    1B  b104                     mov cl, 4
    1D  81eb00080000             sub ebx, 0x800
    23  7904                     jns 0x29
    25  f7db                     neg ebx
    27  b504                     mov ch, 4
    29  b202                     mov dl, 2
    2B  3bc3                     cmp eax, ebx
    2D  7706                     ja 0x35
    2F  b204                     mov dl, 4
    31  02d5                     add dl, ch
    33  eb02                     jmp 0x37
    35  02d1                     add dl, cl
    37  80e207                   and dl, 7
    3A  885722                   mov byte ptr [edi + 0x22], dl
    3D  6467ff160901             call dword ptr fs:[0x109]
    43  0510270000               add eax, 0x2710
    48  894723                   mov dword ptr [edi + 0x23], eax
    4B  c3                       ret 
    4C  6467ff263101             jmp dword ptr fs:[0x131]

; ==== 52: Switch object (template 1): opens a way for a participant (clears his bit in the masks of the traps) [ported] (army00-switch-52)
    52  80fc01                   cmp ah, 1
    55  7401                     je 0x58
    57  c3                       ret 
    58  8a4622                   mov al, byte ptr [esi + 0x22]
    5B  8a6623                   mov ah, byte ptr [esi + 0x23]
    5E  8a5e24                   mov bl, byte ptr [esi + 0x24]
    61  8a7e25                   mov bh, byte ptr [esi + 0x25]
    64  6467ff164f01             call dword ptr fs:[0x14f]
    6A  7408                     je 0x74
    6C  0fb64626                 movzx eax, byte ptr [esi + 0x26]
    70  0fb34722                 btr dword ptr [edi + 0x22], eax
    74  fe4e25                   dec byte ptr [esi + 0x25]
    77  79df                     jns 0x58
    79  66814e178000             or word ptr [esi + 0x17], 0x80
    7F  6467ff161500             call dword ptr fs:[0x15]
    85  c3                       ret 

; ==== 86: Item objects: staffs of the hermits, stones, crystal ball, disease, manuscripts (init, visit, claim, animation, fade) [ported] (army00-staffs-stones-ball-disease-manuscripts-86)
    86  84e4                     test ah, ah
    88  740b                     je 0x95
    8A  80fc01                   cmp ah, 1
    8D  7424                     je 0xb3
    8F  80fc08                   cmp ah, 8
    92  7413                     je 0xa7
    94  c3                       ret 
    95  c647310a                 mov byte ptr [edi + 0x31], 0xa
    99  83e307                   and ebx, 7
    9C  d1eb                     shr ebx, 1
    9E  66015f01                 add word ptr [edi + 1], bx
    A2  c6471964                 mov byte ptr [edi + 0x19], 0x64
    A6  c3                       ret 
    A7  8a4631                   mov al, byte ptr [esi + 0x31]
    AA  32e4                     xor ah, ah
    AC  886631                   mov byte ptr [esi + 0x31], ah
    AF  886619                   mov byte ptr [esi + 0x19], ah
    B2  c3                       ret 
    B3  f6461480                 test byte ptr [esi + 0x14], 0x80
    B7  7422                     je 0xdb
    B9  c6462000                 mov byte ptr [esi + 0x20], 0
    BD  8bc6                     mov eax, esi
    BF  64672b060800             sub eax, dword ptr fs:[8]
    C5  33db                     xor ebx, ebx
    C7  32c9                     xor cl, cl
    C9  6467ff165701             call dword ptr fs:[0x157]
    CF  85c0                     test eax, eax
    D1  751d                     jne 0xf0
    D3  c6461400                 mov byte ptr [esi + 0x14], 0
    D7  c64620ff                 mov byte ptr [esi + 0x20], 0xff
    DB  807e1900                 cmp byte ptr [esi + 0x19], 0
    DF  7f0f                     jg 0xf0
    E1  fe4e19                   dec byte ptr [esi + 0x19]
    E4  807e19fa                 cmp byte ptr [esi + 0x19], 0xfa
    E8  7706                     ja 0xf0
    EA  6467ff161500             call dword ptr fs:[0x15]
    F0  c3                       ret 
    F1  84e4                     test ah, ah
    F3  7595                     jne 0x8a
    F5  c647310b                 mov byte ptr [edi + 0x31], 0xb
    F9  eb9e                     jmp 0x99
    FB  84e4                     test ah, ah
    FD  758b                     jne 0x8a
    FF  c6473107                 mov byte ptr [edi + 0x31], 7
   103  eb94                     jmp 0x99
   105  84e4                     test ah, ah
   107  7581                     jne 0x8a
   109  c6473108                 mov byte ptr [edi + 0x31], 8
   10D  eb8a                     jmp 0x99
   10F  84e4                     test ah, ah
   111  0f8573ffffff             jne 0x8a
   117  c6473109                 mov byte ptr [edi + 0x31], 9
   11B  e979ffffff               jmp 0x99
   120  84e4                     test ah, ah
   122  0f8562ffffff             jne 0x8a
   128  c6473115                 mov byte ptr [edi + 0x31], 0x15
   12C  e968ffffff               jmp 0x99
   131  84e4                     test ah, ah
   133  0f8551ffffff             jne 0x8a
   139  c6473116                 mov byte ptr [edi + 0x31], 0x16
   13D  e957ffffff               jmp 0x99
   142  84e4                     test ah, ah
   144  0f8540ffffff             jne 0x8a
   14A  c6473117                 mov byte ptr [edi + 0x31], 0x17
   14E  e946ffffff               jmp 0x99
   153  84e4                     test ah, ah
   155  0f852fffffff             jne 0x8a
   15B  c647310d                 mov byte ptr [edi + 0x31], 0xd
   15F  e935ffffff               jmp 0x99
   164  84e4                     test ah, ah
   166  740b                     je 0x173
   168  80fc01                   cmp ah, 1
   16B  741b                     je 0x188
   16D  80fc08                   cmp ah, 8
   170  740a                     je 0x17c
   172  c3                       ret 
   173  c6473114                 mov byte ptr [edi + 0x31], 0x14
   177  c6471964                 mov byte ptr [edi + 0x19], 0x64
   17B  c3                       ret 
   17C  8a4631                   mov al, byte ptr [esi + 0x31]
   17F  32e4                     xor ah, ah
   181  886631                   mov byte ptr [esi + 0x31], ah
   184  886619                   mov byte ptr [esi + 0x19], ah
   187  c3                       ret 
   188  f6461480                 test byte ptr [esi + 0x14], 0x80
   18C  741a                     je 0x1a8
   18E  8bc6                     mov eax, esi
   190  64672b060800             sub eax, dword ptr fs:[8]
   196  33db                     xor ebx, ebx
   198  32c9                     xor cl, cl
   19A  6467ff165701             call dword ptr fs:[0x157]
   1A0  85c0                     test eax, eax
   1A2  754d                     jne 0x1f1
   1A4  c6461400                 mov byte ptr [esi + 0x14], 0
   1A8  807e1900                 cmp byte ptr [esi + 0x19], 0
   1AC  7e34                     jle 0x1e2
   1AE  6467ff166d00             call dword ptr fs:[0x6d]
   1B4  668b5f48                 mov bx, word ptr [edi + 0x48]
   1B8  66395e01                 cmp word ptr [esi + 1], bx
   1BC  7509                     jne 0x1c7
   1BE  6467f60610007f           test byte ptr fs:[0x10], 0x7f
   1C5  752a                     jne 0x1f1
   1C7  6467f606100001           test byte ptr fs:[0x10], 1
   1CE  7521                     jne 0x1f1
   1D0  66ff4601                 inc word ptr [esi + 1]
   1D4  8d4306                   lea eax, [ebx + 6]
   1D7  66394601                 cmp word ptr [esi + 1], ax
   1DB  7514                     jne 0x1f1
   1DD  66895e01                 mov word ptr [esi + 1], bx
   1E1  c3                       ret 
   1E2  fe4e19                   dec byte ptr [esi + 0x19]
   1E5  807e19fa                 cmp byte ptr [esi + 0x19], 0xfa
   1E9  7706                     ja 0x1f1
   1EB  6467ff161500             call dword ptr fs:[0x15]
   1F1  c3                       ret 
   1F2  84e4                     test ah, ah
   1F4  0f856effffff             jne 0x168
   1FA  c6473106                 mov byte ptr [edi + 0x31], 6
   1FE  e974ffffff               jmp 0x177
   203  84e4                     test ah, ah
   205  0f855dffffff             jne 0x168
   20B  c647310c                 mov byte ptr [edi + 0x31], 0xc
   20F  e963ffffff               jmp 0x177
   214  84e4                     test ah, ah
   216  740b                     je 0x223
   218  80fc01                   cmp ah, 1
   21B  741b                     je 0x238
   21D  80fc08                   cmp ah, 8
   220  740a                     je 0x22c
   222  c3                       ret 
   223  c647310e                 mov byte ptr [edi + 0x31], 0xe
   227  c6471964                 mov byte ptr [edi + 0x19], 0x64
   22B  c3                       ret 
   22C  8a4631                   mov al, byte ptr [esi + 0x31]
   22F  32e4                     xor ah, ah
   231  886631                   mov byte ptr [esi + 0x31], ah
   234  886619                   mov byte ptr [esi + 0x19], ah
   237  c3                       ret 
   238  f6461480                 test byte ptr [esi + 0x14], 0x80
   23C  741a                     je 0x258
   23E  8bc6                     mov eax, esi
   240  64672b060800             sub eax, dword ptr fs:[8]
   246  33db                     xor ebx, ebx
   248  32c9                     xor cl, cl
   24A  6467ff165701             call dword ptr fs:[0x157]
   250  85c0                     test eax, eax
   252  7546                     jne 0x29a
   254  c6461400                 mov byte ptr [esi + 0x14], 0
   258  807e1900                 cmp byte ptr [esi + 0x19], 0
   25C  7e2d                     jle 0x28b
   25E  66817e01bb01             cmp word ptr [esi + 1], 0x1bb
   264  7509                     jne 0x26f
   266  6467f60610007f           test byte ptr fs:[0x10], 0x7f
   26D  752b                     jne 0x29a
   26F  6467f606100001           test byte ptr fs:[0x10], 1
   276  7522                     jne 0x29a
   278  66ff4601                 inc word ptr [esi + 1]
   27C  66817e01c001             cmp word ptr [esi + 1], 0x1c0
   282  7516                     jne 0x29a
   284  66c74601bb01             mov word ptr [esi + 1], 0x1bb
   28A  c3                       ret 
   28B  fe4e19                   dec byte ptr [esi + 0x19]
   28E  807e19fa                 cmp byte ptr [esi + 0x19], 0xfa
   292  7706                     ja 0x29a
   294  6467ff161500             call dword ptr fs:[0x15]
   29A  c3                       ret 
   29B  84e4                     test ah, ah
   29D  740b                     je 0x2aa
   29F  80fc01                   cmp ah, 1
   2A2  741b                     je 0x2bf
   2A4  80fc08                   cmp ah, 8
   2A7  740a                     je 0x2b3
   2A9  c3                       ret 
   2AA  c6473113                 mov byte ptr [edi + 0x31], 0x13
   2AE  c6471964                 mov byte ptr [edi + 0x19], 0x64
   2B2  c3                       ret 
   2B3  8a4631                   mov al, byte ptr [esi + 0x31]
   2B6  32e4                     xor ah, ah
   2B8  886631                   mov byte ptr [esi + 0x31], ah
   2BB  886619                   mov byte ptr [esi + 0x19], ah
   2BE  c3                       ret 
   2BF  f6461480                 test byte ptr [esi + 0x14], 0x80
   2C3  741a                     je 0x2df
   2C5  8bc6                     mov eax, esi
   2C7  64672b060800             sub eax, dword ptr fs:[8]
   2CD  33db                     xor ebx, ebx
   2CF  32c9                     xor cl, cl
   2D1  6467ff165701             call dword ptr fs:[0x157]
   2D7  85c0                     test eax, eax
   2D9  7535                     jne 0x310
   2DB  c6461400                 mov byte ptr [esi + 0x14], 0
   2DF  807e1900                 cmp byte ptr [esi + 0x19], 0
   2E3  7e1c                     jle 0x301
   2E5  6467f606100001           test byte ptr fs:[0x10], 1
   2EC  7522                     jne 0x310
   2EE  66ff4601                 inc word ptr [esi + 1]
   2F2  66817e01c501             cmp word ptr [esi + 1], 0x1c5
   2F8  7516                     jne 0x310
   2FA  66c74601c001             mov word ptr [esi + 1], 0x1c0
   300  c3                       ret 
   301  fe4e19                   dec byte ptr [esi + 0x19]
   304  807e19fa                 cmp byte ptr [esi + 0x19], 0xfa
   308  7706                     ja 0x310
   30A  6467ff161500             call dword ptr fs:[0x15]
   310  c3                       ret 
   311  84e4                     test ah, ah
   313  740b                     je 0x320
   315  80fc01                   cmp ah, 1
   318  7421                     je 0x33b
   31A  80fc08                   cmp ah, 8
   31D  7410                     je 0x32f
   31F  c3                       ret 
   320  8a470e                   mov al, byte ptr [edi + 0xe]
   323  2c10                     sub al, 0x10
   325  0418                     add al, 0x18
   327  884731                   mov byte ptr [edi + 0x31], al
   32A  c6471964                 mov byte ptr [edi + 0x19], 0x64
   32E  c3                       ret 
   32F  8a4631                   mov al, byte ptr [esi + 0x31]
   332  32e4                     xor ah, ah
   334  886631                   mov byte ptr [esi + 0x31], ah
   337  886619                   mov byte ptr [esi + 0x19], ah
   33A  c3                       ret 
   33B  f6461480                 test byte ptr [esi + 0x14], 0x80
   33F  741a                     je 0x35b
   341  8bc6                     mov eax, esi
   343  64672b060800             sub eax, dword ptr fs:[8]
   349  33db                     xor ebx, ebx
   34B  32c9                     xor cl, cl
   34D  6467ff165701             call dword ptr fs:[0x157]
   353  85c0                     test eax, eax
   355  7519                     jne 0x370
   357  c6461400                 mov byte ptr [esi + 0x14], 0
   35B  807e1900                 cmp byte ptr [esi + 0x19], 0
   35F  7f0f                     jg 0x370
   361  fe4e19                   dec byte ptr [esi + 0x19]
   364  807e19fa                 cmp byte ptr [esi + 0x19], 0xfa
   368  7706                     ja 0x370
   36A  6467ff161500             call dword ptr fs:[0x15]
   370  c3                       ret 

; ==== 371: Second switch (template 23): blanks +31 of the objects 16h and 17h [ported] (army00-switch2-371)
   371  80fc01                   cmp ah, 1
   374  7401                     je 0x377
   376  c3                       ret 
   377  6467f60610001f           test byte ptr fs:[0x10], 0x1f
   37E  7528                     jne 0x3a8
   380  b016                     mov al, 0x16
   382  b403                     mov ah, 3
   384  b304                     mov bl, 4
   386  32ff                     xor bh, bh
   388  6467ff164f01             call dword ptr fs:[0x14f]
   38E  7404                     je 0x394
   390  c6473100                 mov byte ptr [edi + 0x31], 0
   394  b017                     mov al, 0x17
   396  b403                     mov ah, 3
   398  b304                     mov bl, 4
   39A  32ff                     xor bh, bh
   39C  6467ff164f01             call dword ptr fs:[0x14f]
   3A2  7404                     je 0x3a8
   3A4  c6473100                 mov byte ptr [edi + 0x31], 0
   3A8  c3                       ret 

; ==== 3A9: Exit (template 24): ends the level when somebody stands near [ported] (army00-exit-3a9)
   3A9  84e4                     test ah, ah
   3AB  7406                     je 0x3b3
   3AD  80fc01                   cmp ah, 1
   3B0  7409                     je 0x3bb
   3B2  c3                       ret 
   3B3  c7472207000000           mov dword ptr [edi + 0x22], 7
   3BA  c3                       ret 
   3BB  6467f60610003f           test byte ptr fs:[0x10], 0x3f
   3C2  752b                     jne 0x3ef
   3C4  8b4e04                   mov ecx, dword ptr [esi + 4]
   3C7  8b4608                   mov eax, dword ptr [esi + 8]
   3CA  c1e905                   shr ecx, 5
   3CD  c1e805                   shr eax, 5
   3D0  8ae8                     mov ch, al
   3D2  81e907070000             sub ecx, 0x707
   3D8  ba0e0e0000               mov edx, 0xe0e
   3DD  6467ff164b01             call dword ptr fs:[0x14b]
   3E3  85c0                     test eax, eax
   3E5  7408                     je 0x3ef
   3E7  b003                     mov al, 3
   3E9  6467ff16a301             call dword ptr fs:[0x1a3]
   3EF  c3                       ret 

; ==== 3F0: Item objects: lightnings, ball of foresight, jug of the phantom [ported] (army00-lightnings-vision-ball-jug-3f0)
   3F0  84e4                     test ah, ah
   3F2  740b                     je 0x3ff
   3F4  80fc01                   cmp ah, 1
   3F7  741b                     je 0x414
   3F9  80fc08                   cmp ah, 8
   3FC  740a                     je 0x408
   3FE  c3                       ret 
   3FF  c647311f                 mov byte ptr [edi + 0x31], 0x1f
   403  c6471964                 mov byte ptr [edi + 0x19], 0x64
   407  c3                       ret 
   408  8a4631                   mov al, byte ptr [esi + 0x31]
   40B  32e4                     xor ah, ah
   40D  886631                   mov byte ptr [esi + 0x31], ah
   410  886619                   mov byte ptr [esi + 0x19], ah
   413  c3                       ret 
   414  f6461480                 test byte ptr [esi + 0x14], 0x80
   418  741a                     je 0x434
   41A  8bc6                     mov eax, esi
   41C  64672b060800             sub eax, dword ptr fs:[8]
   422  33db                     xor ebx, ebx
   424  32c9                     xor cl, cl
   426  6467ff165701             call dword ptr fs:[0x157]
   42C  85c0                     test eax, eax
   42E  7539                     jne 0x469
   430  c6461400                 mov byte ptr [esi + 0x14], 0
   434  807e1900                 cmp byte ptr [esi + 0x19], 0
   438  7e20                     jle 0x45a
   43A  6467f606100001           test byte ptr fs:[0x10], 1
   441  7526                     jne 0x469
   443  66ff4601                 inc word ptr [esi + 1]
   447  fe4615                   inc byte ptr [esi + 0x15]
   44A  807e1508                 cmp byte ptr [esi + 0x15], 8
   44E  7519                     jne 0x469
   450  c6461500                 mov byte ptr [esi + 0x15], 0
   454  66836e0108               sub word ptr [esi + 1], 8
   459  c3                       ret 
   45A  fe4e19                   dec byte ptr [esi + 0x19]
   45D  807e19fa                 cmp byte ptr [esi + 0x19], 0xfa
   461  7706                     ja 0x469
   463  6467ff161500             call dword ptr fs:[0x15]
   469  c3                       ret 
   46A  84e4                     test ah, ah
   46C  7582                     jne 0x3f0
   46E  c6473120                 mov byte ptr [edi + 0x31], 0x20
   472  c6471964                 mov byte ptr [edi + 0x19], 0x64
   476  c3                       ret 
   477  84e4                     test ah, ah
   479  0f8571ffffff             jne 0x3f0
   47F  c6473121                 mov byte ptr [edi + 0x31], 0x21
   483  c6471964                 mov byte ptr [edi + 0x19], 0x64
   487  c3                       ret 
   488  84e4                     test ah, ah
   48A  0f8588fdffff             jne 0x218
   490  c6473110                 mov byte ptr [edi + 0x31], 0x10
   494  c6471964                 mov byte ptr [edi + 0x19], 0x64
   498  c3                       ret 
   499  84e4                     test ah, ah
   49B  740b                     je 0x4a8
   49D  80fc01                   cmp ah, 1
   4A0  741b                     je 0x4bd
   4A2  80fc08                   cmp ah, 8
   4A5  740a                     je 0x4b1
   4A7  c3                       ret 
   4A8  c6473123                 mov byte ptr [edi + 0x31], 0x23
   4AC  c6471964                 mov byte ptr [edi + 0x19], 0x64
   4B0  c3                       ret 
   4B1  8a4631                   mov al, byte ptr [esi + 0x31]
   4B4  32e4                     xor ah, ah
   4B6  886631                   mov byte ptr [esi + 0x31], ah
   4B9  886619                   mov byte ptr [esi + 0x19], ah
   4BC  c3                       ret 
   4BD  f6461480                 test byte ptr [esi + 0x14], 0x80
   4C1  741a                     je 0x4dd
   4C3  8bc6                     mov eax, esi
   4C5  64672b060800             sub eax, dword ptr fs:[8]
   4CB  33db                     xor ebx, ebx
   4CD  32c9                     xor cl, cl
   4CF  6467ff165701             call dword ptr fs:[0x157]
   4D5  85c0                     test eax, eax
   4D7  7519                     jne 0x4f2
   4D9  c6461400                 mov byte ptr [esi + 0x14], 0
   4DD  807e1900                 cmp byte ptr [esi + 0x19], 0
   4E1  7f0f                     jg 0x4f2
   4E3  fe4e19                   dec byte ptr [esi + 0x19]
   4E6  807e19fa                 cmp byte ptr [esi + 0x19], 0xfa
   4EA  7706                     ja 0x4f2
   4EC  6467ff161500             call dword ptr fs:[0x15]
   4F2  c3                       ret 

; ==== 4F3: Melee strike effect: experience attack, lookup, hit, sound [ported] (melee-strike-effect)
   4F3  8bf7                     mov esi, edi
   4F5  8a4316                   mov al, byte ptr [ebx + 0x16]
   4F8  fec0                     inc al
   4FA  c0e806                   shr al, 6
   4FD  0405                     add al, 5
   4FF  50                       push eax
   500  6467ff16a100             call dword ptr fs:[0xa1]
   506  58                       pop eax
   507  743b                     je 0x544
   509  32e4                     xor ah, ah
   50B  6467ff161901             call dword ptr fs:[0x119]
   511  7431                     je 0x544
   513  f7424010000000           test dword ptr [edx + 0x40], 0x10
   51A  7514                     jne 0x530
   51C  b800000000               mov eax, 0
   521  6467ff163500             call dword ptr fs:[0x35]
   527  8bfe                     mov edi, esi
   529  32e4                     xor ah, ah
   52B  e9ce010000               jmp 0x6fe
   530  b801000000               mov eax, 1
   535  6467ff163500             call dword ptr fs:[0x35]
   53B  8bfe                     mov edi, esi
   53D  32e4                     xor ah, ah
   53F  e9f1010000               jmp 0x735
   544  c606ff                   mov byte ptr [esi], 0xff
   547  8bfe                     mov edi, esi
   549  c3                       ret 

; ==== 54A: Effect kind 1: a flame at its creator [ported] (army00-fx54a-54a)
   54A  80fc01                   cmp ah, 1
   54D  743b                     je 0x58a
   54F  8a4325                   mov al, byte ptr [ebx + 0x25]
   552  83e007                   and eax, 7
   555  83c009                   add eax, 9
   558  66894703                 mov word ptr [edi + 3], ax
   55C  c74712bc020000           mov dword ptr [edi + 0x12], 0x2bc
   563  c60701                   mov byte ptr [edi], 1
   566  83470700                 add dword ptr [edi + 7], 0
   56A  83470c00                 add dword ptr [edi + 0xc], 0
   56E  8bf7                     mov esi, edi
   570  b810000000               mov eax, 0x10
   575  6467ff163500             call dword ptr fs:[0x35]
   57B  6467ff161100             call dword ptr fs:[0x11]
   581  8bfe                     mov edi, esi
   583  750a                     jne 0x58f
   585  3c04                     cmp al, 4
   587  7506                     jne 0x58f
   589  c3                       ret 
   58A  ff4e12                   dec dword ptr [esi + 0x12]
   58D  7503                     jne 0x592
   58F  c606ff                   mov byte ptr [esi], 0xff
   592  c3                       ret 

; ==== 593: Arrow effect: launch, flight, early and arrival hits [ported] (arrow-593)
   593  80fc01                   cmp ah, 1
   596  7442                     je 0x5da
   598  8a4303                   mov al, byte ptr [ebx + 3]
   59B  884702                   mov byte ptr [edi + 2], al
   59E  c60702                   mov byte ptr [edi], 2
   5A1  c6471600                 mov byte ptr [edi + 0x16], 0
   5A5  8bf3                     mov esi, ebx
   5A7  b308                     mov bl, 8
   5A9  6467ff162500             call dword ptr fs:[0x25]
   5AF  b30f                     mov bl, 0xf
   5B1  6467ff162900             call dword ptr fs:[0x29]
   5B7  66c747031900             mov word ptr [edi + 3], 0x19
   5BD  6467ff163900             call dword ptr fs:[0x39]
   5C3  66014703                 add word ptr [edi + 3], ax
   5C7  02c0                     add al, al
   5C9  884717                   mov byte ptr [edi + 0x17], al
   5CC  b802000000               mov eax, 2
   5D1  8bf7                     mov esi, edi
   5D3  6467ff163500             call dword ptr fs:[0x35]
   5D9  c3                       ret 
   5DA  837e1210                 cmp dword ptr [esi + 0x12], 0x10
   5DE  7e33                     jle 0x613
   5E0  6467ff16a100             call dword ptr fs:[0xa1]
   5E6  8bda                     mov ebx, edx
   5E8  0f849b000000             je 0x689
   5EE  f7434008000000           test dword ptr [ebx + 0x40], 8
   5F5  0f848e000000             je 0x689
   5FB  8a4602                   mov al, byte ptr [esi + 2]
   5FE  3a4703                   cmp al, byte ptr [edi + 3]
   601  0f8482000000             je 0x689
   607  6467ff160901             call dword ptr fs:[0x109]
   60D  a801                     test al, 1
   60F  7478                     je 0x689
   611  eb0c                     jmp 0x61f
   613  6467ff16a100             call dword ptr fs:[0xa1]
   619  8bda                     mov ebx, edx
   61B  b008                     mov al, 8
   61D  7454                     je 0x673
   61F  8a6719                   mov ah, byte ptr [edi + 0x19]
   622  80fc00                   cmp ah, 0
   625  7e26                     jle 0x64d
   627  66b90900                 mov cx, 9
   62B  b004                     mov al, 4
   62D  2a4344                   sub al, byte ptr [ebx + 0x44]
   630  760c                     jbe 0x63e
   632  80c902                   or cl, 2
   635  2ae0                     sub ah, al
   637  7902                     jns 0x63b
   639  32e4                     xor ah, ah
   63B  886719                   mov byte ptr [edi + 0x19], ah
   63E  66816717e0ff             and word ptr [edi + 0x17], 0xffe0
   644  66094f17                 or word ptr [edi + 0x17], cx
   648  f6c102                   test cl, 2
   64B  7423                     je 0x670
   64D  53                       push ebx
   64E  b803000000               mov eax, 3
   653  6467ff163500             call dword ptr fs:[0x35]
   659  5b                       pop ebx
   65A  8bfe                     mov edi, esi
   65C  32e4                     xor ah, ah
   65E  f7434010000000           test dword ptr [ebx + 0x40], 0x10
   665  0f8493000000             je 0x6fe
   66B  e9c5000000               jmp 0x735
   670  8b4340                   mov eax, dword ptr [ebx + 0x40]
   673  8bfe                     mov edi, esi
   675  8a5e17                   mov bl, byte ptr [esi + 0x17]
   678  d0eb                     shr bl, 1
   67A  32e4                     xor ah, ah
   67C  a808                     test al, 8
   67E  0f847a010000             je 0x7fe
   684  e962040000               jmp 0xaeb
   689  8b4618                   mov eax, dword ptr [esi + 0x18]
   68C  014606                   add dword ptr [esi + 6], eax
   68F  7302                     jae 0x693
   691  f7d8                     neg eax
   693  8b5e1c                   mov ebx, dword ptr [esi + 0x1c]
   696  015e0b                   add dword ptr [esi + 0xb], ebx
   699  7302                     jae 0x69d
   69B  f7db                     neg ebx
   69D  3bc3                     cmp eax, ebx
   69F  7302                     jae 0x6a3
   6A1  8bc3                     mov eax, ebx
   6A3  c1e808                   shr eax, 8
   6A6  294612                   sub dword ptr [esi + 0x12], eax
   6A9  8b4607                   mov eax, dword ptr [esi + 7]
   6AC  64673b060400             cmp eax, dword ptr fs:[4]
   6B2  730f                     jae 0x6c3
   6B4  8b460c                   mov eax, dword ptr [esi + 0xc]
   6B7  64673b060000             cmp eax, dword ptr fs:[0]
   6BD  0f8216ffffff             jb 0x5d9
   6C3  c606ff                   mov byte ptr [esi], 0xff
   6C6  c3                       ret 

; ==== 6C7: Blood splash effect (type 3) [ported] (blood-splash)
   6C7  80fc01                   cmp ah, 1
   6CA  7412                     je 0x6de
   6CC  66c747037200             mov word ptr [edi + 3], 0x72
   6D2  c6471605                 mov byte ptr [edi + 0x16], 5
   6D6  c60703                   mov byte ptr [edi], 3
   6D9  c647170b                 mov byte ptr [edi + 0x17], 0xb
   6DD  c3                       ret 
   6DE  fe4e16                   dec byte ptr [esi + 0x16]
   6E1  751a                     jne 0x6fd
   6E3  c6461605                 mov byte ptr [esi + 0x16], 5
   6E7  807e1706                 cmp byte ptr [esi + 0x17], 6
   6EB  7704                     ja 0x6f1
   6ED  c64616dc                 mov byte ptr [esi + 0x16], 0xdc
   6F1  66ff4603                 inc word ptr [esi + 3]
   6F5  fe4e17                   dec byte ptr [esi + 0x17]
   6F8  7503                     jne 0x6fd
   6FA  c606ff                   mov byte ptr [esi], 0xff
   6FD  c3                       ret 

; ==== 6FE: Spark effect types 4/5 creation and countdown [ported] (strike-spark-effects)

; ==== 6FE: Effect kind 4: a spark (8 frames) [ported] (army00-fx6fe-6fe)
   6FE  80fc01                   cmp ah, 1
   701  741c                     je 0x71f
   703  6467ff160901             call dword ptr fs:[0x109]
   709  2408                     and al, 8
   70B  66056200                 add ax, 0x62
   70F  66894703                 mov word ptr [edi + 3], ax
   713  c60704                   mov byte ptr [edi], 4
   716  c6471602                 mov byte ptr [edi + 0x16], 2
   71A  c6471708                 mov byte ptr [edi + 0x17], 8
   71E  c3                       ret 
   71F  fe4e16                   dec byte ptr [esi + 0x16]
   722  7510                     jne 0x734
   724  c6461602                 mov byte ptr [esi + 0x16], 2
   728  66ff4603                 inc word ptr [esi + 3]
   72C  fe4e17                   dec byte ptr [esi + 0x17]
   72F  7503                     jne 0x734
   731  c606ff                   mov byte ptr [esi], 0xff
   734  c3                       ret 

; ==== 735: Effect kind 5: a hard spark (8 frames) [ported] (army00-fx735-735)
   735  80fc01                   cmp ah, 1
   738  7412                     je 0x74c
   73A  66c747037d00             mov word ptr [edi + 3], 0x7d
   740  c60705                   mov byte ptr [edi], 5
   743  c6471602                 mov byte ptr [edi + 0x16], 2
   747  c6471708                 mov byte ptr [edi + 0x17], 8
   74B  c3                       ret 
   74C  fe4e16                   dec byte ptr [esi + 0x16]
   74F  7510                     jne 0x761
   751  c6461602                 mov byte ptr [esi + 0x16], 2
   755  66ff4603                 inc word ptr [esi + 3]
   759  fe4e17                   dec byte ptr [esi + 0x17]
   75C  7503                     jne 0x761
   75E  c606ff                   mov byte ptr [esi], 0xff
   761  c3                       ret 

; ==== 762: Effect type 6: hit on the object in the cell of the point (attack from experience) [ported] (cell-hit-762)
   762  8bf7                     mov esi, edi
   764  8a4316                   mov al, byte ptr [ebx + 0x16]
   767  fec0                     inc al
   769  c0e806                   shr al, 6
   76C  0405                     add al, 5
   76E  8a6314                   mov ah, byte ptr [ebx + 0x14]
   771  80e407                   and ah, 7
   774  50                       push eax
   775  ff7607                   push dword ptr [esi + 7]
   778  ff760c                   push dword ptr [esi + 0xc]
   77B  894e07                   mov dword ptr [esi + 7], ecx
   77E  89560c                   mov dword ptr [esi + 0xc], edx
   781  6467ff161100             call dword ptr fs:[0x11]
   787  8f460c                   pop dword ptr [esi + 0xc]
   78A  8f4607                   pop dword ptr [esi + 7]
   78D  8ac8                     mov cl, al
   78F  58                       pop eax
   790  744f                     je 0x7e1
   792  80fc03                   cmp ah, 3
   795  744a                     je 0x7e1
   797  8a6719                   mov ah, byte ptr [edi + 0x19]
   79A  80fc00                   cmp ah, 0
   79D  7e42                     jle 0x7e1
   79F  66b90100                 mov cx, 1
   7A3  2a4344                   sub al, byte ptr [ebx + 0x44]
   7A6  760c                     jbe 0x7b4
   7A8  80c902                   or cl, 2
   7AB  2ae0                     sub ah, al
   7AD  7902                     jns 0x7b1
   7AF  32e4                     xor ah, ah
   7B1  886719                   mov byte ptr [edi + 0x19], ah
   7B4  66816717e0ff             and word ptr [edi + 0x17], 0xffe0
   7BA  66094f17                 or word ptr [edi + 0x17], cx
   7BE  53                       push ebx
   7BF  b80c000000               mov eax, 0xc
   7C4  6467ff163500             call dword ptr fs:[0x35]
   7CA  5b                       pop ebx
   7CB  8bfe                     mov edi, esi
   7CD  32e4                     xor ah, ah
   7CF  f7434010000000           test dword ptr [ebx + 0x40], 0x10
   7D6  0f8559ffffff             jne 0x735
   7DC  e91dffffff               jmp 0x6fe
   7E1  80f901                   cmp cl, 1
   7E4  7514                     jne 0x7fa
   7E6  b80d000000               mov eax, 0xd
   7EB  6467ff163500             call dword ptr fs:[0x35]
   7F1  8bfe                     mov edi, esi
   7F3  32e4                     xor ah, ah
   7F5  e93bffffff               jmp 0x735
   7FA  c606ff                   mov byte ptr [esi], 0xff
   7FD  c3                       ret 

; ==== 7FE: Effect kind 7: smoke [ported] (army00-fx7fe-7fe)
   7FE  80fc01                   cmp ah, 1
   801  7421                     je 0x824
   803  83e30f                   and ebx, 0xf
   806  83c339                   add ebx, 0x39
   809  66895f03                 mov word ptr [edi + 3], bx
   80D  c60707                   mov byte ptr [edi], 7
   810  6467ff160901             call dword ptr fs:[0x109]
   816  884716                   mov byte ptr [edi + 0x16], al
   819  b003                     mov al, 3
   81B  b30e                     mov bl, 0xe
   81D  6467ff16ad00             call dword ptr fs:[0xad]
   823  c3                       ret 
   824  f6461601                 test byte ptr [esi + 0x16], 1
   828  7513                     jne 0x83d
   82A  66ff4603                 inc word ptr [esi + 3]
   82E  66837e0349               cmp word ptr [esi + 3], 0x49
   833  7519                     jne 0x84e
   835  66c746033900             mov word ptr [esi + 3], 0x39
   83B  eb11                     jmp 0x84e
   83D  66ff4e03                 dec word ptr [esi + 3]
   841  66837e0338               cmp word ptr [esi + 3], 0x38
   846  7506                     jne 0x84e
   848  66c746034800             mov word ptr [esi + 3], 0x48
   84E  6467ff16a500             call dword ptr fs:[0xa5]
   854  7503                     jne 0x859
   856  c606ff                   mov byte ptr [esi], 0xff
   859  c3                       ret 

; ==== 85A: Catapult stone effect (type 8) [ported] (catapult-stone)
   85A  80fc01                   cmp ah, 1
   85D  742f                     je 0x88e
   85F  8a4303                   mov al, byte ptr [ebx + 3]
   862  884702                   mov byte ptr [edi + 2], al
   865  c60708                   mov byte ptr [edi], 8
   868  66c74703bb00             mov word ptr [edi + 3], 0xbb
   86E  8bf3                     mov esi, ebx
   870  b301                     mov bl, 1
   872  6467ff162500             call dword ptr fs:[0x25]
   878  b309                     mov bl, 9
   87A  6467ff162900             call dword ptr fs:[0x29]
   880  8bf7                     mov esi, edi
   882  b806000000               mov eax, 6
   887  6467ff163500             call dword ptr fs:[0x35]
   88D  c3                       ret 
   88E  6467ff16a500             call dword ptr fs:[0xa5]
   894  75f7                     jne 0x88d
   896  8b4e07                   mov ecx, dword ptr [esi + 7]
   899  8b460c                   mov eax, dword ptr [esi + 0xc]
   89C  c1e905                   shr ecx, 5
   89F  c1e805                   shr eax, 5
   8A2  8ae8                     mov ch, al
   8A4  66ba0101                 mov dx, 0x101
   8A8  b00a                     mov al, 0xa
   8AA  b402                     mov ah, 2
   8AC  b303                     mov bl, 3
   8AE  6467ff166900             call dword ptr fs:[0x69]
   8B4  8b460c                   mov eax, dword ptr [esi + 0xc]
   8B7  8b5607                   mov edx, dword ptr [esi + 7]
   8BA  c1e805                   shr eax, 5
   8BD  c1ea05                   shr edx, 5
   8C0  8af0                     mov dh, al
   8C2  32c0                     xor al, al
   8C4  b403                     mov ah, 3
   8C6  b901010000               mov ecx, 0x101
   8CB  6467ff16b900             call dword ptr fs:[0xb9]
   8D1  8bfe                     mov edi, esi
   8D3  32e4                     xor ah, ah
   8D5  e9ac000000               jmp 0x986

; ==== 8DA: Effect kind 9: a flame that plays 9 frames and goes out [ported] (army00-fx8da-8da)
   8DA  80fc01                   cmp ah, 1
   8DD  742e                     je 0x90d
   8DF  6467ff160901             call dword ptr fs:[0x109]
   8E5  a801                     test al, 1
   8E7  b87a010000               mov eax, 0x17a
   8EC  7505                     jne 0x8f3
   8EE  b883010000               mov eax, 0x183
   8F3  66894703                 mov word ptr [edi + 3], ax
   8F7  c60709                   mov byte ptr [edi], 9
   8FA  c6471609                 mov byte ptr [edi + 0x16], 9
   8FE  c6471701                 mov byte ptr [edi + 0x17], 1
   902  b005                     mov al, 5
   904  b304                     mov bl, 4
   906  6467ff16ad00             call dword ptr fs:[0xad]
   90C  c3                       ret 
   90D  807e0500                 cmp byte ptr [esi + 5], 0
   911  746a                     je 0x97d
   913  80461780                 add byte ptr [esi + 0x17], 0x80
   917  7912                     jns 0x92b
   919  66ff4603                 inc word ptr [esi + 3]
   91D  fe4e16                   dec byte ptr [esi + 0x16]
   920  7509                     jne 0x92b
   922  66836e0309               sub word ptr [esi + 3], 9
   927  c6461609                 mov byte ptr [esi + 0x16], 9
   92B  6467ff16a500             call dword ptr fs:[0xa5]
   931  7552                     jne 0x985
   933  b813000000               mov eax, 0x13
   938  6467ff163500             call dword ptr fs:[0x35]
   93E  b004                     mov al, 4
   940  32e4                     xor ah, ah
   942  6467ff16a900             call dword ptr fs:[0xa9]
   948  fec8                     dec al
   94A  7436                     je 0x982
   94C  fec8                     dec al
   94E  750d                     jne 0x95d
   950  b812000000               mov eax, 0x12
   955  6467ff163500             call dword ptr fs:[0x35]
   95B  eb25                     jmp 0x982
   95D  f6461701                 test byte ptr [esi + 0x17], 1
   961  7411                     je 0x974
   963  806617fe                 and byte ptr [esi + 0x17], 0xfe
   967  8bfe                     mov edi, esi
   969  b001                     mov al, 1
   96B  b302                     mov bl, 2
   96D  6467ff16ad00             call dword ptr fs:[0xad]
   973  c3                       ret 
   974  32c0                     xor al, al
   976  884616                   mov byte ptr [esi + 0x16], al
   979  884605                   mov byte ptr [esi + 5], al
   97C  c3                       ret 
   97D  fe4e16                   dec byte ptr [esi + 0x16]
   980  7503                     jne 0x985
   982  c606ff                   mov byte ptr [esi], 0xff
   985  c3                       ret 

; ==== 986: Explosion effect (type 10) [ported] (explosion-effect)
   986  80fc01                   cmp ah, 1
   989  7423                     je 0x9ae
   98B  66c74703bc00             mov word ptr [edi + 3], 0xbc
   991  c6070a                   mov byte ptr [edi], 0xa
   994  c6471602                 mov byte ptr [edi + 0x16], 2
   998  c6471712                 mov byte ptr [edi + 0x17], 0x12
   99C  c6471120                 mov byte ptr [edi + 0x11], 0x20
   9A0  8bf7                     mov esi, edi
   9A2  b807000000               mov eax, 7
   9A7  6467ff163500             call dword ptr fs:[0x35]
   9AD  c3                       ret 
   9AE  64678b160c00             mov edx, dword ptr fs:[0xc]
   9B4  8b02                     mov eax, dword ptr [edx]
   9B6  014606                   add dword ptr [esi + 6], eax
   9B9  8b4204                   mov eax, dword ptr [edx + 4]
   9BC  01460b                   add dword ptr [esi + 0xb], eax
   9BF  fe4e16                   dec byte ptr [esi + 0x16]
   9C2  7510                     jne 0x9d4
   9C4  c6461602                 mov byte ptr [esi + 0x16], 2
   9C8  66ff4603                 inc word ptr [esi + 3]
   9CC  fe4e17                   dec byte ptr [esi + 0x17]
   9CF  7503                     jne 0x9d4
   9D1  c606ff                   mov byte ptr [esi], 0xff
   9D4  c3                       ret 

; ==== 9D5: Smoke column effect (type 0Bh) [ported] (smoke-column)
   9D5  80fc01                   cmp ah, 1
   9D8  7418                     je 0x9f2
   9DA  66c747035400             mov word ptr [edi + 3], 0x54
   9E0  c6070b                   mov byte ptr [edi], 0xb
   9E3  c6471602                 mov byte ptr [edi + 0x16], 2
   9E7  c647170e                 mov byte ptr [edi + 0x17], 0xe
   9EB  66c747200003             mov word ptr [edi + 0x20], 0x300
   9F1  c3                       ret 
   9F2  668b4620                 mov ax, word ptr [esi + 0x20]
   9F6  66014610                 add word ptr [esi + 0x10], ax
   9FA  66836e2030               sub word ptr [esi + 0x20], 0x30
   9FF  7306                     jae 0xa07
   A01  66c746200000             mov word ptr [esi + 0x20], 0
   A07  64678b160c00             mov edx, dword ptr fs:[0xc]
   A0D  8b02                     mov eax, dword ptr [edx]
   A0F  014606                   add dword ptr [esi + 6], eax
   A12  8b4204                   mov eax, dword ptr [edx + 4]
   A15  01460b                   add dword ptr [esi + 0xb], eax
   A18  8b4607                   mov eax, dword ptr [esi + 7]
   A1B  64673b060400             cmp eax, dword ptr fs:[4]
   A21  731d                     jae 0xa40
   A23  8b460c                   mov eax, dword ptr [esi + 0xc]
   A26  64673b060000             cmp eax, dword ptr fs:[0]
   A2C  7312                     jae 0xa40
   A2E  fe4e16                   dec byte ptr [esi + 0x16]
   A31  7510                     jne 0xa43
   A33  c6461602                 mov byte ptr [esi + 0x16], 2
   A37  66ff4603                 inc word ptr [esi + 3]
   A3B  fe4e17                   dec byte ptr [esi + 0x17]
   A3E  7503                     jne 0xa43
   A40  c606ff                   mov byte ptr [esi], 0xff
   A43  c3                       ret 

; ==== A44: Big explosion effect (type 0Ch) [ported] (big-explosion)
   A44  80fc01                   cmp ah, 1
   A47  0f8488000000             je 0xad5
   A4D  66c747038500             mov word ptr [edi + 3], 0x85
   A53  c6070c                   mov byte ptr [edi], 0xc
   A56  c6471602                 mov byte ptr [edi + 0x16], 2
   A5A  c6471712                 mov byte ptr [edi + 0x17], 0x12
   A5E  8bf7                     mov esi, edi
   A60  b809000000               mov eax, 9
   A65  6467ff163500             call dword ptr fs:[0x35]
   A6B  c3                       ret 

; ==== A6C: Effect kind 0Dh: an explosion with 3 fragments [ported] (army00-fxa6c-a6c)
   A6C  80fc01                   cmp ah, 1
   A6F  7464                     je 0xad5
   A71  66c747039700             mov word ptr [edi + 3], 0x97
   A77  c6070d                   mov byte ptr [edi], 0xd
   A7A  8bf7                     mov esi, edi
   A7C  b80a000000               mov eax, 0xa
   A81  53                       push ebx
   A82  6467ff163500             call dword ptr fs:[0x35]
   A88  5b                       pop ebx
   A89  b003                     mov al, 3
   A8B  c6471602                 mov byte ptr [edi + 0x16], 2
   A8F  c6471712                 mov byte ptr [edi + 0x17], 0x12
   A93  80fb04                   cmp bl, 4
   A96  7252                     jb 0xaea
   A98  50                       push eax
   A99  8a4701                   mov al, byte ptr [edi + 1]
   A9C  b309                     mov bl, 9
   A9E  b701                     mov bh, 1
   AA0  8b4f07                   mov ecx, dword ptr [edi + 7]
   AA3  8b570c                   mov edx, dword ptr [edi + 0xc]
   AA6  57                       push edi
   AA7  6467ff161900             call dword ptr fs:[0x19]
   AAD  5f                       pop edi
   AAE  58                       pop eax
   AAF  fec8                     dec al
   AB1  75e5                     jne 0xa98
   AB3  c3                       ret 

; ==== AB4: Effect kind 0Eh: a large explosion with 5 fragments [ported] (army00-fxab4-ab4)
   AB4  80fc01                   cmp ah, 1
   AB7  741c                     je 0xad5
   AB9  66c74703a900             mov word ptr [edi + 3], 0xa9
   ABF  c6070e                   mov byte ptr [edi], 0xe
   AC2  8bf7                     mov esi, edi
   AC4  b80b000000               mov eax, 0xb
   AC9  53                       push ebx
   ACA  6467ff163500             call dword ptr fs:[0x35]
   AD0  5b                       pop ebx
   AD1  b005                     mov al, 5
   AD3  ebb6                     jmp 0xa8b

; ==== AD5: Two-tick frame loop of explosions [ported] (frame-loop-2)
   AD5  fe4e16                   dec byte ptr [esi + 0x16]
   AD8  7510                     jne 0xaea
   ADA  c6461602                 mov byte ptr [esi + 0x16], 2
   ADE  66ff4603                 inc word ptr [esi + 3]
   AE2  fe4e17                   dec byte ptr [esi + 0x17]
   AE5  7503                     jne 0xaea
   AE7  c606ff                   mov byte ptr [esi], 0xff
   AEA  c3                       ret 

; ==== AEB: Effect kind 0Fh: a mark that follows an object (FS:A1) [ported] (army00-fxaeb-aeb)
   AEB  80fc01                   cmp ah, 1
   AEE  7447                     je 0xb37
   AF0  83e30f                   and ebx, 0xf
   AF3  83c339                   add ebx, 0x39
   AF6  66895f03                 mov word ptr [edi + 3], bx
   AFA  c6070f                   mov byte ptr [edi], 0xf
   AFD  33c0                     xor eax, eax
   AFF  884716                   mov byte ptr [edi + 0x16], al
   B02  894718                   mov dword ptr [edi + 0x18], eax
   B05  8bf7                     mov esi, edi
   B07  6467ff16a100             call dword ptr fs:[0xa1]
   B0D  8bdf                     mov ebx, edi
   B0F  8bfe                     mov edi, esi
   B11  7417                     je 0xb2a
   B13  0fb74301                 movzx eax, word ptr [ebx + 1]
   B17  89471c                   mov dword ptr [edi + 0x1c], eax
   B1A  8a4319                   mov al, byte ptr [ebx + 0x19]
   B1D  884717                   mov byte ptr [edi + 0x17], al
   B20  64672b1e0800             sub ebx, dword ptr fs:[8]
   B26  895f18                   mov dword ptr [edi + 0x18], ebx
   B29  c3                       ret 
   B2A  3c01                     cmp al, 1
   B2C  7430                     je 0xb5e
   B2E  3c02                     cmp al, 2
   B30  742c                     je 0xb5e
   B32  c6470501                 mov byte ptr [edi + 5], 1
   B36  c3                       ret 
   B37  8b7e18                   mov edi, dword ptr [esi + 0x18]
   B3A  85ff                     test edi, edi
   B3C  741b                     je 0xb59
   B3E  6467033e0800             add edi, dword ptr fs:[8]
   B44  8a4719                   mov al, byte ptr [edi + 0x19]
   B47  3c00                     cmp al, 0
   B49  7e13                     jle 0xb5e
   B4B  3a4617                   cmp al, byte ptr [esi + 0x17]
   B4E  7409                     je 0xb59
   B50  0fb74701                 movzx eax, word ptr [edi + 1]
   B54  3b461c                   cmp eax, dword ptr [esi + 0x1c]
   B57  7505                     jne 0xb5e
   B59  fe4e16                   dec byte ptr [esi + 0x16]
   B5C  7503                     jne 0xb61
   B5E  c606ff                   mov byte ptr [esi], 0xff
   B61  c3                       ret 

; ==== B62: Effect kind 10h: a flame at its creator [ported] (army00-fxb62-b62)
   B62  80fc01                   cmp ah, 1
   B65  743b                     je 0xba2
   B67  8a4325                   mov al, byte ptr [ebx + 0x25]
   B6A  83e007                   and eax, 7
   B6D  83c001                   add eax, 1
   B70  66894703                 mov word ptr [edi + 3], ax
   B74  c74712bc020000           mov dword ptr [edi + 0x12], 0x2bc
   B7B  c60710                   mov byte ptr [edi], 0x10
   B7E  83470701                 add dword ptr [edi + 7], 1
   B82  83470c0b                 add dword ptr [edi + 0xc], 0xb
   B86  8bf7                     mov esi, edi
   B88  b80f000000               mov eax, 0xf
   B8D  6467ff163500             call dword ptr fs:[0x35]
   B93  6467ff161100             call dword ptr fs:[0x11]
   B99  8bfe                     mov edi, esi
   B9B  750a                     jne 0xba7
   B9D  3c04                     cmp al, 4
   B9F  7506                     jne 0xba7
   BA1  c3                       ret 
   BA2  ff4e12                   dec dword ptr [esi + 0x12]
   BA5  7503                     jne 0xbaa
   BA7  c606ff                   mov byte ptr [esi], 0xff
   BAA  c3                       ret 

; ==== BAB: Fire shot effect (type 11h) [ported] (fire-shot)
   BAB  80fc01                   cmp ah, 1
   BAE  743d                     je 0xbed
   BB0  c60711                   mov byte ptr [edi], 0x11
   BB3  66c747031900             mov word ptr [edi + 3], 0x19
   BB9  8bf3                     mov esi, ebx
   BBB  85f6                     test esi, esi
   BBD  740e                     je 0xbcd
   BBF  8a4603                   mov al, byte ptr [esi + 3]
   BC2  884702                   mov byte ptr [edi + 2], al
   BC5  b302                     mov bl, 2
   BC7  6467ff162500             call dword ptr fs:[0x25]
   BCD  b30f                     mov bl, 0xf
   BCF  6467ff162900             call dword ptr fs:[0x29]
   BD5  6467ff163900             call dword ptr fs:[0x39]
   BDB  66014703                 add word ptr [edi + 3], ax
   BDF  b804000000               mov eax, 4
   BE4  8bf7                     mov esi, edi
   BE6  6467ff163500             call dword ptr fs:[0x35]
   BEC  c3                       ret 
   BED  8a4601                   mov al, byte ptr [esi + 1]
   BF0  b312                     mov bl, 0x12
   BF2  b701                     mov bh, 1
   BF4  8b4e07                   mov ecx, dword ptr [esi + 7]
   BF7  8b560c                   mov edx, dword ptr [esi + 0xc]
   BFA  6467ff161900             call dword ptr fs:[0x19]
   C00  6467ff16a100             call dword ptr fs:[0xa1]
   C06  741b                     je 0xc23
   C08  f7424008000000           test dword ptr [edx + 0x40], 8
   C0F  7412                     je 0xc23
   C11  8a4602                   mov al, byte ptr [esi + 2]
   C14  3a4703                   cmp al, byte ptr [edi + 3]
   C17  740a                     je 0xc23
   C19  6467ff160901             call dword ptr fs:[0x109]
   C1F  a801                     test al, 1
   C21  754e                     jne 0xc71
   C23  6467ff16a500             call dword ptr fs:[0xa5]
   C29  75c1                     jne 0xbec
   C2B  6467ff16a100             call dword ptr fs:[0xa1]
   C31  744f                     je 0xc82
   C33  8a6719                   mov ah, byte ptr [edi + 0x19]
   C36  80fc00                   cmp ah, 0
   C39  7e21                     jle 0xc5c
   C3B  66b90900                 mov cx, 9
   C3F  b004                     mov al, 4
   C41  2a4244                   sub al, byte ptr [edx + 0x44]
   C44  760c                     jbe 0xc52
   C46  80c902                   or cl, 2
   C49  2ae0                     sub ah, al
   C4B  7902                     jns 0xc4f
   C4D  32e4                     xor ah, ah
   C4F  886719                   mov byte ptr [edi + 0x19], ah
   C52  66816717e0ff             and word ptr [edi + 0x17], 0xffe0
   C58  66094f17                 or word ptr [edi + 0x17], cx
   C5C  6467ff160901             call dword ptr fs:[0x109]
   C62  f66244                   mul byte ptr [edx + 0x44]
   C65  8bfe                     mov edi, esi
   C67  84e4                     test ah, ah
   C69  b400                     mov ah, 0
   C6B  0f8533030000             jne 0xfa4
   C71  b805000000               mov eax, 5
   C76  6467ff163500             call dword ptr fs:[0x35]
   C7C  8bfe                     mov edi, esi
   C7E  32e4                     xor ah, ah
   C80  eb61                     jmp 0xce3
   C82  fec8                     dec al
   C84  74eb                     je 0xc71
   C86  c606ff                   mov byte ptr [esi], 0xff
   C89  c3                       ret 

; ==== C8A: Smoke trail effect (type 12h) [ported] (smoke-trail)
   C8A  80fc01                   cmp ah, 1
   C8D  7418                     je 0xca7
   C8F  66c747034900             mov word ptr [edi + 3], 0x49
   C95  c60712                   mov byte ptr [edi], 0x12
   C98  c6471603                 mov byte ptr [edi + 0x16], 3
   C9C  c647170b                 mov byte ptr [edi + 0x17], 0xb
   CA0  66c74720f401             mov word ptr [edi + 0x20], 0x1f4
   CA6  c3                       ret 
   CA7  668b4620                 mov ax, word ptr [esi + 0x20]
   CAB  66014610                 add word ptr [esi + 0x10], ax
   CAF  66836e2030               sub word ptr [esi + 0x20], 0x30
   CB4  7306                     jae 0xcbc
   CB6  66c746200000             mov word ptr [esi + 0x20], 0
   CBC  64678b160c00             mov edx, dword ptr fs:[0xc]
   CC2  8b02                     mov eax, dword ptr [edx]
   CC4  014606                   add dword ptr [esi + 6], eax
   CC7  8b4204                   mov eax, dword ptr [edx + 4]
   CCA  01460b                   add dword ptr [esi + 0xb], eax
   CCD  fe4e16                   dec byte ptr [esi + 0x16]
   CD0  7510                     jne 0xce2
   CD2  c6461603                 mov byte ptr [esi + 0x16], 3
   CD6  66ff4603                 inc word ptr [esi + 3]
   CDA  fe4e17                   dec byte ptr [esi + 0x17]
   CDD  7503                     jne 0xce2
   CDF  c606ff                   mov byte ptr [esi], 0xff
   CE2  c3                       ret 

; ==== CE3: Fire effect (types 13h..15h) [ported] (fire-burn)
   CE3  80fc01                   cmp ah, 1
   CE6  0f8492000000             je 0xd7e
   CEC  66c74703ce00             mov word ptr [edi + 3], 0xce
   CF2  c60713                   mov byte ptr [edi], 0x13
   CF5  c6471600                 mov byte ptr [edi + 0x16], 0
   CF9  c647065a                 mov byte ptr [edi + 6], 0x5a
   CFD  c6470b36                 mov byte ptr [edi + 0xb], 0x36
   D01  c6471105                 mov byte ptr [edi + 0x11], 5
   D05  8bf7                     mov esi, edi
   D07  6467ff16a100             call dword ptr fs:[0xa1]
   D0D  8bcf                     mov ecx, edi
   D0F  8bfe                     mov edi, esi
   D11  7452                     je 0xd65
   D13  f7424000400000           test dword ptr [edx + 0x40], 0x4000
   D1A  7549                     jne 0xd65
   D1C  8bc1                     mov eax, ecx
   D1E  64672b060800             sub eax, dword ptr fs:[8]
   D24  894718                   mov dword ptr [edi + 0x18], eax
   D27  8b4240                   mov eax, dword ptr [edx + 0x40]
   D2A  83e008                   and eax, 8
   D2D  c0e802                   shr al, 2
   D30  884717                   mov byte ptr [edi + 0x17], al
   D33  7415                     je 0xd4a
   D35  8b5908                   mov ebx, dword ptr [ecx + 8]
   D38  8a4202                   mov al, byte ptr [edx + 2]
   D3B  03c3                     add eax, ebx
   D3D  2b470c                   sub eax, dword ptr [edi + 0xc]
   D40  d1e8                     shr eax, 1
   D42  01470c                   add dword ptr [edi + 0xc], eax
   D45  004711                   add byte ptr [edi + 0x11], al
   D48  eb0d                     jmp 0xd57
   D4A  8b4104                   mov eax, dword ptr [ecx + 4]
   D4D  894707                   mov dword ptr [edi + 7], eax
   D50  8b4108                   mov eax, dword ptr [ecx + 8]
   D53  40                       inc eax
   D54  89470c                   mov dword ptr [edi + 0xc], eax
   D57  8bf7                     mov esi, edi
   D59  b808000000               mov eax, 8
   D5E  6467ff163500             call dword ptr fs:[0x35]
   D64  c3                       ret 
   D65  3c01                     cmp al, 1
   D67  0f8533020000             jne 0xfa0
   D6D  c64717ff                 mov byte ptr [edi + 0x17], 0xff
   D71  c6471eff                 mov byte ptr [edi + 0x1e], 0xff
   D75  c7471800000000           mov dword ptr [edi + 0x18], 0
   D7C  ebd9                     jmp 0xd57
   D7E  8b7e18                   mov edi, dword ptr [esi + 0x18]
   D81  85ff                     test edi, edi
   D83  7429                     je 0xdae
   D85  6467033e0800             add edi, dword ptr fs:[8]
   D8B  66834f171f               or word ptr [edi + 0x17], 0x1f
   D90  807e1700                 cmp byte ptr [esi + 0x17], 0
   D94  750d                     jne 0xda3
   D96  8b4704                   mov eax, dword ptr [edi + 4]
   D99  894607                   mov dword ptr [esi + 7], eax
   D9C  8b4708                   mov eax, dword ptr [edi + 8]
   D9F  40                       inc eax
   DA0  89460c                   mov dword ptr [esi + 0xc], eax
   DA3  807f1900                 cmp byte ptr [edi + 0x19], 0
   DA7  7f05                     jg 0xdae
   DA9  33ff                     xor edi, edi
   DAB  897e18                   mov dword ptr [esi + 0x18], edi
   DAE  807e1600                 cmp byte ptr [esi + 0x16], 0
   DB2  7531                     jne 0xde5
   DB4  66ff4603                 inc word ptr [esi + 3]
   DB8  fe4e0b                   dec byte ptr [esi + 0xb]
   DBB  807e0b19                 cmp byte ptr [esi + 0xb], 0x19
   DBF  0f87de010000             ja 0xfa3
   DC5  807e17ff                 cmp byte ptr [esi + 0x17], 0xff
   DC9  7416                     je 0xde1
   DCB  85ff                     test edi, edi
   DCD  0f84b5010000             je 0xf88
   DD3  8a4719                   mov al, byte ptr [edi + 0x19]
   DD6  88461e                   mov byte ptr [esi + 0x1e], al
   DD9  668b4701                 mov ax, word ptr [edi + 1]
   DDD  6689461c                 mov word ptr [esi + 0x1c], ax
   DE1  fe4616                   inc byte ptr [esi + 0x16]
   DE4  c3                       ret 
   DE5  66ff4603                 inc word ptr [esi + 3]
   DE9  fe4e0b                   dec byte ptr [esi + 0xb]
   DEC  7509                     jne 0xdf7
   DEE  66836e0319               sub word ptr [esi + 3], 0x19
   DF3  c6460b19                 mov byte ptr [esi + 0xb], 0x19
   DF7  f646060f                 test byte ptr [esi + 6], 0xf
   DFB  750b                     jne 0xe08
   DFD  b808000000               mov eax, 8
   E02  6467ff163500             call dword ptr fs:[0x35]
   E08  803e13                   cmp byte ptr [esi], 0x13
   E0B  7625                     jbe 0xe32
   E0D  f646060f                 test byte ptr [esi + 6], 0xf
   E11  751f                     jne 0xe32
   E13  8a4601                   mov al, byte ptr [esi + 1]
   E16  b316                     mov bl, 0x16
   E18  8a7e05                   mov bh, byte ptr [esi + 5]
   E1B  8b4e07                   mov ecx, dword ptr [esi + 7]
   E1E  8b560c                   mov edx, dword ptr [esi + 0xc]
   E21  83c20f                   add edx, 0xf
   E24  57                       push edi
   E25  6467ff161900             call dword ptr fs:[0x19]
   E2B  8a4611                   mov al, byte ptr [esi + 0x11]
   E2E  884711                   mov byte ptr [edi + 0x11], al
   E31  5f                       pop edi
   E32  807e17ff                 cmp byte ptr [esi + 0x17], 0xff
   E36  0f84fa000000             je 0xf36
   E3C  85ff                     test edi, edi
   E3E  0f8444010000             je 0xf88
   E44  8a4719                   mov al, byte ptr [edi + 0x19]
   E47  3a461e                   cmp al, byte ptr [esi + 0x1e]
   E4A  88461e                   mov byte ptr [esi + 0x1e], al
   E4D  0f8735010000             ja 0xf88
   E53  b115                     mov cl, 0x15
   E55  2a0e                     sub cl, byte ptr [esi]
   E57  024e17                   add cl, byte ptr [esi + 0x17]
   E5A  b001                     mov al, 1
   E5C  d2e0                     shl al, cl
   E5E  fec8                     dec al
   E60  844606                   test byte ptr [esi + 6], al
   E63  7509                     jne 0xe6e
   E65  fe4f19                   dec byte ptr [edi + 0x19]
   E68  7904                     jns 0xe6e
   E6A  c6471900                 mov byte ptr [edi + 0x19], 0
   E6E  807e1700                 cmp byte ptr [esi + 0x17], 0
   E72  7433                     je 0xea7
   E74  f646060f                 test byte ptr [esi + 6], 0xf
   E78  752d                     jne 0xea7
   E7A  668b4701                 mov ax, word ptr [edi + 1]
   E7E  663b461c                 cmp ax, word ptr [esi + 0x1c]
   E82  7423                     je 0xea7
   E84  6467ff167100             call dword ptr fs:[0x71]
   E8A  0fb6424a                 movzx eax, byte ptr [edx + 0x4a]
   E8E  02424b                   add al, byte ptr [edx + 0x4b]
   E91  66034248                 add ax, word ptr [edx + 0x48]
   E95  66394701                 cmp word ptr [edi + 1], ax
   E99  720c                     jb 0xea7
   E9B  806e1103                 sub byte ptr [esi + 0x11], 3
   E9F  7360                     jae 0xf01
   EA1  c6461100                 mov byte ptr [esi + 0x11], 0
   EA5  eb5a                     jmp 0xf01
   EA7  fe4e06                   dec byte ptr [esi + 6]
   EAA  0f85f3000000             jne 0xfa3
   EB0  803e14                   cmp byte ptr [esi], 0x14
   EB3  0f87ea000000             ja 0xfa3
   EB9  7240                     jb 0xefb
   EBB  64678b3e0c00             mov edi, dword ptr fs:[0xc]
   EC1  8b0f                     mov ecx, dword ptr [edi]
   EC3  c1f904                   sar ecx, 4
   EC6  8bc1                     mov eax, ecx
   EC8  7902                     jns 0xecc
   ECA  f7d8                     neg eax
   ECC  8b5704                   mov edx, dword ptr [edi + 4]
   ECF  c1fa04                   sar edx, 4
   ED2  8bda                     mov ebx, edx
   ED4  7902                     jns 0xed8
   ED6  f7db                     neg ebx
   ED8  3bc3                     cmp eax, ebx
   EDA  7302                     jae 0xede
   EDC  8bc3                     mov eax, ebx
   EDE  83f820                   cmp eax, 0x20
   EE1  0f82bc000000             jb 0xfa3
   EE7  034e07                   add ecx, dword ptr [esi + 7]
   EEA  03560c                   add edx, dword ptr [esi + 0xc]
   EED  8a4601                   mov al, byte ptr [esi + 1]
   EF0  b313                     mov bl, 0x13
   EF2  8a7e05                   mov bh, byte ptr [esi + 5]
   EF5  6467ff161900             call dword ptr fs:[0x19]
   EFB  fe06                     inc byte ptr [esi]
   EFD  8046110a                 add byte ptr [esi + 0x11], 0xa
   F01  b8ce000000               mov eax, 0xce
   F06  803e13                   cmp byte ptr [esi], 0x13
   F09  740f                     je 0xf1a
   F0B  b804010000               mov eax, 0x104
   F10  803e14                   cmp byte ptr [esi], 0x14
   F13  7405                     je 0xf1a
   F15  b83a010000               mov eax, 0x13a
   F1A  66894603                 mov word ptr [esi + 3], ax
   F1E  c6461600                 mov byte ptr [esi + 0x16], 0
   F22  c646065a                 mov byte ptr [esi + 6], 0x5a
   F26  c6460b36                 mov byte ptr [esi + 0xb], 0x36
   F2A  b808000000               mov eax, 8
   F2F  6467ff163500             call dword ptr fs:[0x35]
   F35  c3                       ret 
   F36  f6461e0f                 test byte ptr [esi + 0x1e], 0xf
   F3A  7521                     jne 0xf5d
   F3C  6467ff161100             call dword ptr fs:[0x11]
   F42  7415                     je 0xf59
   F44  66834f171f               or word ptr [edi + 0x17], 0x1f
   F49  807f1900                 cmp byte ptr [edi + 0x19], 0
   F4D  7e0a                     jle 0xf59
   F4F  806f1905                 sub byte ptr [edi + 0x19], 5
   F53  7904                     jns 0xf59
   F55  c6471900                 mov byte ptr [edi + 0x19], 0
   F59  3c01                     cmp al, 1
   F5B  752b                     jne 0xf88
   F5D  fe4e1e                   dec byte ptr [esi + 0x1e]
   F60  0f8541ffffff             jne 0xea7
   F66  8b460c                   mov eax, dword ptr [esi + 0xc]
   F69  8b5607                   mov edx, dword ptr [esi + 7]
   F6C  c1e805                   shr eax, 5
   F6F  c1ea05                   shr edx, 5
   F72  8af0                     mov dh, al
   F74  b801010000               mov eax, 0x101
   F79  b901010000               mov ecx, 0x101
   F7E  6467ff16b900             call dword ptr fs:[0xb9]
   F84  c6461e01                 mov byte ptr [esi + 0x1e], 1
   F88  32e4                     xor ah, ah
   F8A  8bfe                     mov edi, esi
   F8C  803e13                   cmp byte ptr [esi], 0x13
   F8F  0f8440faffff             je 0x9d5
   F95  fe0e                     dec byte ptr [esi]
   F97  806e110a                 sub byte ptr [esi + 0x11], 0xa
   F9B  e961ffffff               jmp 0xf01
   FA0  c606ff                   mov byte ptr [esi], 0xff
   FA3  c3                       ret 

; ==== FA4: Embers effect (type 16h) [ported] (embers)
   FA4  80fc01                   cmp ah, 1
   FA7  7412                     je 0xfbb
   FA9  66c747037001             mov word ptr [edi + 3], 0x170
   FAF  c60716                   mov byte ptr [edi], 0x16
   FB2  c6471603                 mov byte ptr [edi + 0x16], 3
   FB6  c647170a                 mov byte ptr [edi + 0x17], 0xa
   FBA  c3                       ret 
   FBB  fe4e16                   dec byte ptr [esi + 0x16]
   FBE  7510                     jne 0xfd0
   FC0  c6461603                 mov byte ptr [esi + 0x16], 3
   FC4  66ff4603                 inc word ptr [esi + 3]
   FC8  fe4e17                   dec byte ptr [esi + 0x17]
   FCB  7503                     jne 0xfd0
   FCD  c606ff                   mov byte ptr [esi], 0xff
   FD0  c3                       ret 

; ==== FD1: Effect kind 17h: a flame at its creator [ported] (army00-fxfd1-fd1)
   FD1  80fc01                   cmp ah, 1
   FD4  7433                     je 0x1009
   FD6  8a4325                   mov al, byte ptr [ebx + 0x25]
   FD9  83e007                   and eax, 7
   FDC  83c011                   add eax, 0x11
   FDF  66894703                 mov word ptr [edi + 3], ax
   FE3  c74712bc020000           mov dword ptr [edi + 0x12], 0x2bc
   FEA  c60717                   mov byte ptr [edi], 0x17
   FED  8bf7                     mov esi, edi
   FEF  b811000000               mov eax, 0x11
   FF4  6467ff163500             call dword ptr fs:[0x35]
   FFA  6467ff161100             call dword ptr fs:[0x11]
  1000  8bfe                     mov edi, esi
  1002  750a                     jne 0x100e
  1004  3c04                     cmp al, 4
  1006  7506                     jne 0x100e
  1008  c3                       ret 
  1009  ff4e12                   dec dword ptr [esi + 0x12]
  100C  7503                     jne 0x1011
  100E  c606ff                   mov byte ptr [esi], 0xff
  1011  c3                       ret 

; ==== 1012: Effect kind 18h: a burst of 5 frames [ported] (army00-fx1012-1012)
  1012  80fc01                   cmp ah, 1
  1015  7435                     je 0x104c
  1017  6467ff160901             call dword ptr fs:[0x109]
  101D  b405                     mov ah, 5
  101F  f6e4                     mul ah
  1021  b005                     mov al, 5
  1023  f6e4                     mul ah
  1025  058c010000               add eax, 0x18c
  102A  66894703                 mov word ptr [edi + 3], ax
  102E  c60718                   mov byte ptr [edi], 0x18
  1031  c6471603                 mov byte ptr [edi + 0x16], 3
  1035  c6471705                 mov byte ptr [edi + 0x17], 5
  1039  8bf3                     mov esi, ebx
  103B  b300                     mov bl, 0
  103D  6467ff162500             call dword ptr fs:[0x25]
  1043  b308                     mov bl, 8
  1045  6467ff162900             call dword ptr fs:[0x29]
  104B  c3                       ret 
  104C  807e160a                 cmp byte ptr [esi + 0x16], 0xa
  1050  7358                     jae 0x10aa
  1052  6467f606100001           test byte ptr fs:[0x10], 1
  1059  7512                     jne 0x106d
  105B  66ff4603                 inc word ptr [esi + 3]
  105F  fe4e17                   dec byte ptr [esi + 0x17]
  1062  7509                     jne 0x106d
  1064  66836e0305               sub word ptr [esi + 3], 5
  1069  c6461705                 mov byte ptr [esi + 0x17], 5
  106D  6467ff16a500             call dword ptr fs:[0xa5]
  1073  753d                     jne 0x10b2
  1075  b00a                     mov al, 0xa
  1077  b401                     mov ah, 1
  1079  6467ff16a900             call dword ptr fs:[0xa9]
  107F  3c01                     cmp al, 1
  1081  742c                     je 0x10af
  1083  3c02                     cmp al, 2
  1085  7428                     je 0x10af
  1087  b813000000               mov eax, 0x13
  108C  fe4e16                   dec byte ptr [esi + 0x16]
  108F  740d                     je 0x109e
  1091  8bfe                     mov edi, esi
  1093  b001                     mov al, 1
  1095  b302                     mov bl, 2
  1097  6467ff16ad00             call dword ptr fs:[0xad]
  109D  c3                       ret 
  109E  c646160a                 mov byte ptr [esi + 0x16], 0xa
  10A2  c6461700                 mov byte ptr [esi + 0x17], 0
  10A6  c6460500                 mov byte ptr [esi + 5], 0
  10AA  fe4e17                   dec byte ptr [esi + 0x17]
  10AD  7503                     jne 0x10b2
  10AF  c606ff                   mov byte ptr [esi], 0xff
  10B2  c3                       ret 

; ==== 10B3: Effect creation: the spark of a hit (kind 4 or 5 by the target's template flag) [ported] (army00-fx10b3-10b3)
  10B3  8bf7                     mov esi, edi
  10B5  8b7b1c                   mov edi, dword ptr [ebx + 0x1c]
  10B8  85ff                     test edi, edi
  10BA  7443                     je 0x10ff
  10BC  6467033e0800             add edi, dword ptr fs:[8]
  10C2  32e4                     xor ah, ah
  10C4  b003                     mov al, 3
  10C6  6467ff161901             call dword ptr fs:[0x119]
  10CC  7431                     je 0x10ff
  10CE  f7424010000000           test dword ptr [edx + 0x40], 0x10
  10D5  7514                     jne 0x10eb
  10D7  b817000000               mov eax, 0x17
  10DC  6467ff163500             call dword ptr fs:[0x35]
  10E2  8bfe                     mov edi, esi
  10E4  32e4                     xor ah, ah
  10E6  e913f6ffff               jmp 0x6fe
  10EB  b817000000               mov eax, 0x17
  10F0  6467ff163500             call dword ptr fs:[0x35]
  10F6  8bfe                     mov edi, esi
  10F8  32e4                     xor ah, ah
  10FA  e936f6ffff               jmp 0x735
  10FF  c606ff                   mov byte ptr [esi], 0xff
  1102  8bfe                     mov edi, esi
  1104  c3                       ret 

; ==== 1105: Wandering charm: follows a target and makes it wander (with the table of eight steps) [ported] (army00-fx1105-1105)
  1105  80fc01                   cmp ah, 1
  1108  7411                     je 0x111b
  110A  64672b1e0800             sub ebx, dword ptr fs:[8]
  1110  895f12                   mov dword ptr [edi + 0x12], ebx
  1113  c7471888130000           mov dword ptr [edi + 0x18], 0x1388
  111A  c3                       ret 
  111B  6467f606100007           test byte ptr fs:[0x10], 7
  1122  7568                     jne 0x118c
  1124  baf9000000               mov edx, 0xf9
  1129  e800000000               call 0x112e
  112E  5b                       pop ebx
  112F  03d3                     add edx, ebx
  1131  6467ff160901             call dword ptr fs:[0x109]
  1137  83e007                   and eax, 7
  113A  8b5cc204                 mov ebx, dword ptr [edx + eax*8 + 4]
  113E  8b04c2                   mov eax, dword ptr [edx + eax*8]
  1141  034607                   add eax, dword ptr [esi + 7]
  1144  035e0c                   add ebx, dword ptr [esi + 0xc]
  1147  64673b060400             cmp eax, dword ptr fs:[4]
  114D  733d                     jae 0x118c
  114F  64673b1e0000             cmp ebx, dword ptr fs:[0]
  1155  7335                     jae 0x118c
  1157  894607                   mov dword ptr [esi + 7], eax
  115A  895e0c                   mov dword ptr [esi + 0xc], ebx
  115D  6467ff161100             call dword ptr fs:[0x11]
  1163  7427                     je 0x118c
  1165  f7434018000000           test dword ptr [ebx + 0x40], 0x18
  116C  751e                     jne 0x118c
  116E  66f747170001             test word ptr [edi + 0x17], 0x100
  1174  7516                     jne 0x118c
  1176  8b4f04                   mov ecx, dword ptr [edi + 4]
  1179  8b5708                   mov edx, dword ptr [edi + 8]
  117C  8a7f0d                   mov bh, byte ptr [edi + 0xd]
  117F  80e703                   and bh, 3
  1182  b39a                     mov bl, 0x9a
  1184  57                       push edi
  1185  6467ff161900             call dword ptr fs:[0x19]
  118B  58                       pop eax
  118C  8b7e12                   mov edi, dword ptr [esi + 0x12]
  118F  6467033e0800             add edi, dword ptr fs:[8]
  1195  807f1900                 cmp byte ptr [edi + 0x19], 0
  1199  0f8e84000000             jle 0x1223
  119F  66814f170001             or word ptr [edi + 0x17], 0x100
  11A5  8b4704                   mov eax, dword ptr [edi + 4]
  11A8  894607                   mov dword ptr [esi + 7], eax
  11AB  8b4708                   mov eax, dword ptr [edi + 8]
  11AE  89460c                   mov dword ptr [esi + 0xc], eax
  11B1  6467f60610001f           test byte ptr fs:[0x10], 0x1f
  11B8  7560                     jne 0x121a
  11BA  6467ff160d01             call dword ptr fs:[0x10d]
  11C0  a803                     test al, 3
  11C2  7556                     jne 0x121a
  11C4  8a472d                   mov al, byte ptr [edi + 0x2d]
  11C7  240f                     and al, 0xf
  11C9  3c00                     cmp al, 0
  11CB  740a                     je 0x11d7
  11CD  80672d0f                 and byte ptr [edi + 0x2d], 0xf
  11D1  804f2d00                 or byte ptr [edi + 0x2d], 0
  11D5  eb43                     jmp 0x121a
  11D7  6467ff160901             call dword ptr fs:[0x109]
  11DD  a803                     test al, 3
  11DF  7520                     jne 0x1201
  11E1  6467ff160901             call dword ptr fs:[0x109]
  11E7  247f                     and al, 0x7f
  11E9  884722                   mov byte ptr [edi + 0x22], al
  11EC  6467ff160d01             call dword ptr fs:[0x10d]
  11F2  247f                     and al, 0x7f
  11F4  884723                   mov byte ptr [edi + 0x23], al
  11F7  80671407                 and byte ptr [edi + 0x14], 7
  11FB  804f1448                 or byte ptr [edi + 0x14], 0x48
  11FF  eb19                     jmp 0x121a
  1201  8a4725                   mov al, byte ptr [edi + 0x25]
  1204  0404                     add al, 4
  1206  2407                     and al, 7
  1208  c0e003                   shl al, 3
  120B  80672507                 and byte ptr [edi + 0x25], 7
  120F  084725                   or byte ptr [edi + 0x25], al
  1212  80672d0f                 and byte ptr [edi + 0x2d], 0xf
  1216  804f2d10                 or byte ptr [edi + 0x2d], 0x10
  121A  ff4e18                   dec dword ptr [esi + 0x18]
  121D  7507                     jne 0x1226
  121F  c6471900                 mov byte ptr [edi + 0x19], 0
  1223  c606ff                   mov byte ptr [esi], 0xff
  1226  c3                       ret 
  1227  0000                     add byte ptr [eax], al
  1229  0000                     add byte ptr [eax], al
  122B  e0ff                     loopne 0x122c
  122D  ff                       .byte 0xff
  122E  ff20                     jmp dword ptr [eax]
  1230  0000                     add byte ptr [eax], al
  1232  00e0                     add al, ah
  1234  ff                       .byte 0xff
  1235  ff                       .byte 0xff
  1236  ff20                     jmp dword ptr [eax]
  1238  0000                     add byte ptr [eax], al
  123A  0000                     add byte ptr [eax], al
  123C  0000                     add byte ptr [eax], al
  123E  0020                     add byte ptr [eax], ah
  1240  0000                     add byte ptr [eax], al
  1242  0020                     add byte ptr [eax], ah
  1244  0000                     add byte ptr [eax], al
  1246  0000                     add byte ptr [eax], al
  1248  0000                     add byte ptr [eax], al
  124A  0020                     add byte ptr [eax], ah
  124C  0000                     add byte ptr [eax], al
  124E  00e0                     add al, ah
  1250  ff                       .byte 0xff
  1251  ff                       .byte 0xff
  1252  ff20                     jmp dword ptr [eax]
  1254  0000                     add byte ptr [eax], al
  1256  00e0                     add al, ah
  1258  ff                       .byte 0xff
  1259  ff                       .byte 0xff
  125A  ff00                     inc dword ptr [eax]
  125C  0000                     add byte ptr [eax], al
  125E  00e0                     add al, ah
  1260  ff                       .byte 0xff
  1261  ff                       .byte 0xff
  1262  ffe0                     jmp eax
  1264  ff                       .byte 0xff
  1265  ff                       .byte 0xff
  1266  ff80fc017411             inc dword ptr [eax + 0x117401fc]

; ==== 1267: Effect scripts 1267..end: guardian 1Bh, impacts 129D/1481/14CE, fragment fountain 12EC, animations 1Eh..20h [ported] (army__00-effects-1267) (starts inside the previous instruction: the linear sweep is misaligned here)
  126C  8a4303                   mov al, byte ptr [ebx + 3]
  126F  64672b1e0800             sub ebx, dword ptr fs:[8]
  1275  895f12                   mov dword ptr [edi + 0x12], ebx
  1278  c6071b                   mov byte ptr [edi], 0x1b
  127B  8bf7                     mov esi, edi
  127D  8b7e12                   mov edi, dword ptr [esi + 0x12]
  1280  6467033e0800             add edi, dword ptr fs:[8]
  1286  807f1900                 cmp byte ptr [edi + 0x19], 0
  128A  7e0d                     jle 0x1299
  128C  6467ff167100             call dword ptr fs:[0x71]
  1292  8a4245                   mov al, byte ptr [edx + 0x45]
  1295  884719                   mov byte ptr [edi + 0x19], al
  1298  c3                       ret 
  1299  c606ff                   mov byte ptr [esi], 0xff
  129C  c3                       ret 
  129D  8bf7                     mov esi, edi
  129F  b00a                     mov al, 0xa
  12A1  50                       push eax
  12A2  6467ff16a100             call dword ptr fs:[0xa1]
  12A8  58                       pop eax
  12A9  743b                     je 0x12e6
  12AB  32e4                     xor ah, ah
  12AD  6467ff161901             call dword ptr fs:[0x119]
  12B3  7431                     je 0x12e6
  12B5  f7424010000000           test dword ptr [edx + 0x40], 0x10
  12BC  7514                     jne 0x12d2
  12BE  b800000000               mov eax, 0
  12C3  6467ff163500             call dword ptr fs:[0x35]
  12C9  8bfe                     mov edi, esi
  12CB  32e4                     xor ah, ah
  12CD  e92cf4ffff               jmp 0x6fe
  12D2  b801000000               mov eax, 1
  12D7  6467ff163500             call dword ptr fs:[0x35]
  12DD  8bfe                     mov edi, esi
  12DF  32e4                     xor ah, ah
  12E1  e94ff4ffff               jmp 0x735
  12E6  c606ff                   mov byte ptr [esi], 0xff
  12E9  8bfe                     mov edi, esi
  12EB  c3                       ret 

; ==== 12EC: Ballista bolt effect (type 1Dh) [ported] (ballista-bolt)
  12EC  80fc01                   cmp ah, 1
  12EF  7428                     je 0x1319
  12F1  8a4303                   mov al, byte ptr [ebx + 3]
  12F4  884702                   mov byte ptr [edi + 2], al
  12F7  c6071d                   mov byte ptr [edi], 0x1d
  12FA  66c747032602             mov word ptr [edi + 3], 0x226
  1300  8bf3                     mov esi, ebx
  1302  b300                     mov bl, 0
  1304  6467ff162500             call dword ptr fs:[0x25]
  130A  b30c                     mov bl, 0xc
  130C  6467ff162900             call dword ptr fs:[0x29]
  1312  6467ff163900             call dword ptr fs:[0x39]
  1318  c3                       ret 
  1319  6467ff16a500             call dword ptr fs:[0xa5]
  131F  0f857d000000             jne 0x13a2
  1325  b005                     mov al, 5
  1327  50                       push eax
  1328  6467ff160d01             call dword ptr fs:[0x10d]
  132E  0fbec0                   movsx eax, al
  1331  d1f8                     sar eax, 1
  1333  03460c                   add eax, dword ptr [esi + 0xc]
  1336  64673b060000             cmp eax, dword ptr fs:[0]
  133C  7738                     ja 0x1376
  133E  8bd8                     mov ebx, eax
  1340  6467ff160901             call dword ptr fs:[0x109]
  1346  0fbec0                   movsx eax, al
  1349  d1f8                     sar eax, 1
  134B  034607                   add eax, dword ptr [esi + 7]
  134E  64673b060400             cmp eax, dword ptr fs:[4]
  1354  7720                     ja 0x1376
  1356  53                       push ebx
  1357  50                       push eax
  1358  bb91010000               mov ebx, 0x191
  135D  8b4e07                   mov ecx, dword ptr [esi + 7]
  1360  8b560c                   mov edx, dword ptr [esi + 0xc]
  1363  6a00                     push 0
  1365  6467ff161900             call dword ptr fs:[0x19]
  136B  58                       pop eax
  136C  58                       pop eax
  136D  58                       pop eax
  136E  7506                     jne 0x1376
  1370  8a4602                   mov al, byte ptr [esi + 2]
  1373  884702                   mov byte ptr [edi + 2], al
  1376  58                       pop eax
  1377  fec8                     dec al
  1379  75ac                     jne 0x1327
  137B  8b4e07                   mov ecx, dword ptr [esi + 7]
  137E  8b460c                   mov eax, dword ptr [esi + 0xc]
  1381  c1e905                   shr ecx, 5
  1384  c1e805                   shr eax, 5
  1387  8ae8                     mov ch, al
  1389  66ba0101                 mov dx, 0x101
  138D  b00a                     mov al, 0xa
  138F  b403                     mov ah, 3
  1391  b303                     mov bl, 3
  1393  6467ff166900             call dword ptr fs:[0x69]
  1399  32e4                     xor ah, ah
  139B  8bfe                     mov edi, esi
  139D  e9a2f6ffff               jmp 0xa44
  13A2  c3                       ret 
  13A3  80fc01                   cmp ah, 1
  13A6  743b                     je 0x13e3
  13A8  8bf7                     mov esi, edi
  13AA  83e307                   and ebx, 7
  13AD  c1e302                   shl ebx, 2
  13B0  81c3c6010000             add ebx, 0x1c6
  13B6  66895f03                 mov word ptr [edi + 3], bx
  13BA  c6071e                   mov byte ptr [edi], 0x1e
  13BD  c6471602                 mov byte ptr [edi + 0x16], 2
  13C1  c6471704                 mov byte ptr [edi + 0x17], 4
  13C5  b814000000               mov eax, 0x14
  13CA  6467ff163500             call dword ptr fs:[0x35]
  13D0  6467ff16a100             call dword ptr fs:[0xa1]
  13D6  7420                     je 0x13f8
  13D8  807f190a                 cmp byte ptr [edi + 0x19], 0xa
  13DC  7e1a                     jle 0x13f8
  13DE  c647190a                 mov byte ptr [edi + 0x19], 0xa
  13E2  c3                       ret 
  13E3  fe4e16                   dec byte ptr [esi + 0x16]
  13E6  7510                     jne 0x13f8
  13E8  c6461602                 mov byte ptr [esi + 0x16], 2
  13EC  66ff4603                 inc word ptr [esi + 3]
  13F0  fe4e17                   dec byte ptr [esi + 0x17]
  13F3  7503                     jne 0x13f8
  13F5  c606ff                   mov byte ptr [esi], 0xff
  13F8  c3                       ret 
  13F9  80fc01                   cmp ah, 1
  13FC  7429                     je 0x1427
  13FE  8bf7                     mov esi, edi
  1400  83e307                   and ebx, 7
  1403  c1e302                   shl ebx, 2
  1406  81c3e6010000             add ebx, 0x1e6
  140C  66895f03                 mov word ptr [edi + 3], bx
  1410  c6071f                   mov byte ptr [edi], 0x1f
  1413  c6471602                 mov byte ptr [edi + 0x16], 2
  1417  c6471704                 mov byte ptr [edi + 0x17], 4
  141B  b814000000               mov eax, 0x14
  1420  6467ff163500             call dword ptr fs:[0x35]
  1426  c3                       ret 
  1427  fe4e16                   dec byte ptr [esi + 0x16]
  142A  7510                     jne 0x143c
  142C  c6461602                 mov byte ptr [esi + 0x16], 2
  1430  66ff4603                 inc word ptr [esi + 3]
  1434  fe4e17                   dec byte ptr [esi + 0x17]
  1437  7503                     jne 0x143c
  1439  c606ff                   mov byte ptr [esi], 0xff
  143C  c3                       ret 
  143D  80fc01                   cmp ah, 1
  1440  7429                     je 0x146b
  1442  8bf7                     mov esi, edi
  1444  83e307                   and ebx, 7
  1447  c1e302                   shl ebx, 2
  144A  81c306020000             add ebx, 0x206
  1450  66895f03                 mov word ptr [edi + 3], bx
  1454  c60720                   mov byte ptr [edi], 0x20
  1457  c6471602                 mov byte ptr [edi + 0x16], 2
  145B  c6471704                 mov byte ptr [edi + 0x17], 4
  145F  b814000000               mov eax, 0x14
  1464  6467ff163500             call dword ptr fs:[0x35]
  146A  c3                       ret 
  146B  fe4e16                   dec byte ptr [esi + 0x16]
  146E  7510                     jne 0x1480
  1470  c6461602                 mov byte ptr [esi + 0x16], 2
  1474  66ff4603                 inc word ptr [esi + 3]
  1478  fe4e17                   dec byte ptr [esi + 0x17]
  147B  7503                     jne 0x1480
  147D  c606ff                   mov byte ptr [esi], 0xff
  1480  c3                       ret 
  1481  8bf7                     mov esi, edi
  1483  6467ff16a100             call dword ptr fs:[0xa1]
  1489  743d                     je 0x14c8
  148B  b005                     mov al, 5
  148D  32e4                     xor ah, ah
  148F  6467ff161901             call dword ptr fs:[0x119]
  1495  7431                     je 0x14c8
  1497  f7424010000000           test dword ptr [edx + 0x40], 0x10
  149E  7514                     jne 0x14b4
  14A0  b816000000               mov eax, 0x16
  14A5  6467ff163500             call dword ptr fs:[0x35]
  14AB  8bfe                     mov edi, esi
  14AD  32e4                     xor ah, ah
  14AF  e94af2ffff               jmp 0x6fe
  14B4  b816000000               mov eax, 0x16
  14B9  6467ff163500             call dword ptr fs:[0x35]
  14BF  8bfe                     mov edi, esi
  14C1  32e4                     xor ah, ah
  14C3  e96df2ffff               jmp 0x735
  14C8  c606ff                   mov byte ptr [esi], 0xff
  14CB  8bfe                     mov edi, esi
  14CD  c3                       ret 
  14CE  8bf7                     mov esi, edi
  14D0  6467ff16a100             call dword ptr fs:[0xa1]
  14D6  743d                     je 0x1515
  14D8  b005                     mov al, 5
  14DA  32e4                     xor ah, ah
  14DC  6467ff161901             call dword ptr fs:[0x119]
  14E2  7431                     je 0x1515
  14E4  f7424010000000           test dword ptr [edx + 0x40], 0x10
  14EB  7514                     jne 0x1501
  14ED  b815000000               mov eax, 0x15
  14F2  6467ff163500             call dword ptr fs:[0x35]
  14F8  8bfe                     mov edi, esi
  14FA  32e4                     xor ah, ah
  14FC  e9fdf1ffff               jmp 0x6fe
  1501  b815000000               mov eax, 0x15
  1506  6467ff163500             call dword ptr fs:[0x35]
  150C  8bfe                     mov edi, esi
  150E  32e4                     xor ah, ah
  1510  e920f2ffff               jmp 0x735
  1515  c606ff                   mov byte ptr [esi], 0xff
  1518  8bfe                     mov edi, esi
  151A  c3                       ret 
