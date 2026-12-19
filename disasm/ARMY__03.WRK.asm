; ARMY__03.WRK 13412 bytes, linear sweep (capstone), offsets object-relative

; ==== 0: First mage (templates 0, 22, 23): init, voice and the plain step [ported] (army03-mage0-0)
     0  84e4                     test ah, ah
     2  7416                     je 0x1a
     4  80fc01                   cmp ah, 1
     7  7437                     je 0x40
     9  80fc02                   cmp ah, 2
     C  7401                     je 0xf
     E  c3                       ret 
     F  b031                     mov al, 0x31
    11  b490                     mov ah, 0x90
    13  6467ff161101             call dword ptr fs:[0x111]
    19  c3                       ret 
    1A  c64720ff                 mov byte ptr [edi + 0x20], 0xff
    1E  c647317f                 mov byte ptr [edi + 0x31], 0x7f
    22  c6473200                 mov byte ptr [edi + 0x32], 0
    26  c6470f0f                 mov byte ptr [edi + 0xf], 0xf
    2A  8bf7                     mov esi, edi
    2C  8ac3                     mov al, bl
    2E  6467ff164d00             call dword ptr fs:[0x4d]
    34  8bfe                     mov edi, esi
    36  6467ff160901             call dword ptr fs:[0x109]
    3C  88472e                   mov byte ptr [edi + 0x2e], al
    3F  c3                       ret 
    40  66836617e7               and word ptr [esi + 0x17], 0xffe7
    45  f6461480                 test byte ptr [esi + 0x14], 0x80
    49  740a                     je 0x55
    4B  8066147f                 and byte ptr [esi + 0x14], 0x7f
    4F  6467ff161d00             call dword ptr fs:[0x1d]
    55  6467ff16dd00             call dword ptr fs:[0xdd]
    5B  6467ff16e100             call dword ptr fs:[0xe1]

; ==== 61: FS:E1 relative action table [ported] (cx-c60-61)
    61  6b0000                   imul eax, dword ptr [eax], 0
    64  006500                   add byte ptr [ebp], ah
    67  0000                     add byte ptr [eax], al
    69  7100                     jno 0x6b
    6B  0000                     add byte ptr [eax], al
    6D  7700                     ja 0x6f
    6F  0000                     add byte ptr [eax], al
    71  6200                     bound eax, qword ptr [eax]
    73  0000                     add byte ptr [eax], al
    75  6200                     bound eax, qword ptr [eax]
    77  0000                     add byte ptr [eax], al

; ==== 79: Continuation of the first mage's update after the FS:E1 table (vanishing below a health threshold) [ported] (army__03-rest-79)
    79  807e3200                 cmp byte ptr [esi + 0x32], 0
    7D  751d                     jne 0x9c
    7F  807e310a                 cmp byte ptr [esi + 0x31], 0xa
    83  7206                     jb 0x8b
    85  807e191e                 cmp byte ptr [esi + 0x19], 0x1e
    89  722a                     jb 0xb5
    8B  f6462e7f                 test byte ptr [esi + 0x2e], 0x7f
    8F  7534                     jne 0xc5
    91  fe4631                   inc byte ptr [esi + 0x31]
    94  792f                     jns 0xc5
    96  c646317f                 mov byte ptr [esi + 0x31], 0x7f
    9A  eb29                     jmp 0xc5
    9C  c6462000                 mov byte ptr [esi + 0x20], 0
    A0  f6462e7f                 test byte ptr [esi + 0x2e], 0x7f
    A4  751f                     jne 0xc5
    A6  807e192d                 cmp byte ptr [esi + 0x19], 0x2d
    AA  7709                     ja 0xb5
    AC  fe4e31                   dec byte ptr [esi + 0x31]
    AF  7914                     jns 0xc5
    B1  c6463100                 mov byte ptr [esi + 0x31], 0
    B5  8a4614                   mov al, byte ptr [esi + 0x14]
    B8  2407                     and al, 7
    BA  3c03                     cmp al, 3
    BC  7407                     je 0xc5
    BE  0c58                     or al, 0x58
    C0  884614                   mov byte ptr [esi + 0x14], al
    C3  32c0                     xor al, al
    C5  c3                       ret 

; ==== C6: WRK unit step and action service bridges [ported] (cx-c60-c6)
    C6  6467ff26e900             jmp dword ptr fs:[0xe9]
    CC  6467ff26ed00             jmp dword ptr fs:[0xed]
    D2  6467ff26f100             jmp dword ptr fs:[0xf1]
    D8  8a4615                   mov al, byte ptr [esi + 0x15]
    DB  50                       push eax
    DC  6467ff160501             call dword ptr fs:[0x105]
    E2  58                       pop eax
    E3  c3                       ret 

; ==== E4: Jug script (E4): breaking animation, item visit AH=8, removal [ported] (wrk3-jug-e4)
    E4  84e4                     test ah, ah
    E6  740b                     je 0xf3
    E8  80fc01                   cmp ah, 1
    EB  7424                     je 0x111
    ED  80fc08                   cmp ah, 8
    F0  740a                     je 0xfc
    F2  c3                       ret 
    F3  c6473106                 mov byte ptr [edi + 0x31], 6
    F7  c6471964                 mov byte ptr [edi + 0x19], 0x64
    FB  c3                       ret 
    FC  8a4614                   mov al, byte ptr [esi + 0x14]
    FF  fec0                     inc al
   101  3c03                     cmp al, 3
   103  7561                     jne 0x166
   105  8a4631                   mov al, byte ptr [esi + 0x31]
   108  32e4                     xor ah, ah
   10A  886631                   mov byte ptr [esi + 0x31], ah
   10D  886619                   mov byte ptr [esi + 0x19], ah
   110  c3                       ret 
   111  807e1900                 cmp byte ptr [esi + 0x19], 0
   115  7e50                     jle 0x167
   117  f6461480                 test byte ptr [esi + 0x14], 0x80
   11B  740a                     je 0x127
   11D  c6461400                 mov byte ptr [esi + 0x14], 0
   121  6467ff161d00             call dword ptr fs:[0x1d]
   127  807e1400                 cmp byte ptr [esi + 0x14], 0
   12B  7512                     jne 0x13f
   12D  807e1964                 cmp byte ptr [esi + 0x19], 0x64
   131  7d33                     jge 0x166
   133  c6461401                 mov byte ptr [esi + 0x14], 1
   137  c6461500                 mov byte ptr [esi + 0x15], 0
   13B  66ff4601                 inc word ptr [esi + 1]
   13F  fe4615                   inc byte ptr [esi + 0x15]
   142  807e1502                 cmp byte ptr [esi + 0x15], 2
   146  7c1e                     jl 0x166
   148  c6461500                 mov byte ptr [esi + 0x15], 0
   14C  66ff4601                 inc word ptr [esi + 1]
   150  66817e011b01             cmp word ptr [esi + 1], 0x11b
   156  720e                     jb 0x166
   158  66c746011201             mov word ptr [esi + 1], 0x112
   15E  c64615ce                 mov byte ptr [esi + 0x15], 0xce
   162  c6461402                 mov byte ptr [esi + 0x14], 2
   166  c3                       ret 
   167  fe4e19                   dec byte ptr [esi + 0x19]
   16A  807e19fa                 cmp byte ptr [esi + 0x19], 0xfa
   16E  77f6                     ja 0x166
   170  8b4e04                   mov ecx, dword ptr [esi + 4]
   173  8b5608                   mov edx, dword ptr [esi + 8]
   176  8a06                     mov al, byte ptr [esi]
   178  b307                     mov bl, 7
   17A  b700                     mov bh, 0
   17C  6467ff161900             call dword ptr fs:[0x19]
   182  6467ff161500             call dword ptr fs:[0x15]
   188  c3                       ret 

; ==== 189: Rockfall trap (template 2) [ported] (army03-rockfall-189)
   189  84e4                     test ah, ah
   18B  7406                     je 0x193
   18D  80fc01                   cmp ah, 1
   190  7409                     je 0x19b
   192  c3                       ret 
   193  c74722bfffffff           mov dword ptr [edi + 0x22], 0xffffffbf
   19A  c3                       ret 
   19B  6467ff160d01             call dword ptr fs:[0x10d]
   1A1  a803                     test al, 3
   1A3  756c                     jne 0x211
   1A5  8b4e04                   mov ecx, dword ptr [esi + 4]
   1A8  8b4608                   mov eax, dword ptr [esi + 8]
   1AB  c1e905                   shr ecx, 5
   1AE  c1e805                   shr eax, 5
   1B1  8ae8                     mov ch, al
   1B3  80e902                   sub cl, 2
   1B6  ba04040000               mov edx, 0x404
   1BB  6467ff164b01             call dword ptr fs:[0x14b]
   1C1  85c0                     test eax, eax
   1C3  744c                     je 0x211
   1C5  b398                     mov bl, 0x98
   1C7  b701                     mov bh, 1
   1C9  6467ff160901             call dword ptr fs:[0x109]
   1CF  b460                     mov ah, 0x60
   1D1  f6e4                     mul ah
   1D3  0fb6c4                   movzx eax, ah
   1D6  8b4e04                   mov ecx, dword ptr [esi + 4]
   1D9  8d4c01d0                 lea ecx, [ecx + eax - 0x30]
   1DD  8b5608                   mov edx, dword ptr [esi + 8]
   1E0  6467ff160d01             call dword ptr fs:[0x10d]
   1E6  b460                     mov ah, 0x60
   1E8  f6e4                     mul ah
   1EA  0fb6c4                   movzx eax, ah
   1ED  8d440232                 lea eax, [edx + eax + 0x32]
   1F1  50                       push eax
   1F2  51                       push ecx
   1F3  56                       push esi
   1F4  6467ff161900             call dword ptr fs:[0x19]
   1FA  83c40c                   add esp, 0xc
   1FD  f746261f000000           test dword ptr [esi + 0x26], 0x1f
   204  750b                     jne 0x211
   206  b806000000               mov eax, 6
   20B  6467ff163100             call dword ptr fs:[0x31]
   211  c3                       ret 

; ==== 212: Phantom script: init (visible, life counter, appearing by the reversed vanishing action) and the life-counter continuation [ported] (wrk3-phantom-212)
   212  84e4                     test ah, ah
   214  7406                     je 0x21c
   216  80fc01                   cmp ah, 1
   219  742b                     je 0x246
   21B  c3                       ret 
   21C  c64720ff                 mov byte ptr [edi + 0x20], 0xff
   220  c647317f                 mov byte ptr [edi + 0x31], 0x7f
   224  c64732ff                 mov byte ptr [edi + 0x32], 0xff
   228  c6470f07                 mov byte ptr [edi + 0xf], 7
   22C  c64714d8                 mov byte ptr [edi + 0x14], 0xd8
   230  8bf7                     mov esi, edi
   232  8ac3                     mov al, bl
   234  6467ff164d00             call dword ptr fs:[0x4d]
   23A  8bfe                     mov edi, esi
   23C  6467ff160901             call dword ptr fs:[0x109]
   242  88472e                   mov byte ptr [edi + 0x2e], al
   245  c3                       ret 
   246  66836617e7               and word ptr [esi + 0x17], 0xffe7
   24B  f6461480                 test byte ptr [esi + 0x14], 0x80
   24F  740a                     je 0x25b
   251  8066147f                 and byte ptr [esi + 0x14], 0x7f
   255  6467ff161d00             call dword ptr fs:[0x1d]
   25B  6467ff16dd00             call dword ptr fs:[0xdd]
   261  6467ff16e100             call dword ptr fs:[0xe1]
   267  3a00                     cmp al, byte ptr [eax]
   269  0000                     add byte ptr [eax], al
   26B  3400                     xor al, 0
   26D  0000                     add byte ptr [eax], al
   26F  40                       inc eax
   270  0000                     add byte ptr [eax], al
   272  004600                   add byte ptr [esi], al
   275  0000                     add byte ptr [eax], al
   277  3100                     xor dword ptr [eax], eax
   279  0000                     add byte ptr [eax], al
   27B  3100                     xor dword ptr [eax], eax
   27D  0000                     add byte ptr [eax], al
   27F  807e1900                 cmp byte ptr [esi + 0x19], 0
   283  7e13                     jle 0x298
   285  807e3100                 cmp byte ptr [esi + 0x31], 0
   289  7504                     jne 0x28f
   28B  c6461900                 mov byte ptr [esi + 0x19], 0
   28F  f6462e07                 test byte ptr [esi + 0x2e], 7
   293  7505                     jne 0x29a
   295  fe4e31                   dec byte ptr [esi + 0x31]
   298  32c0                     xor al, al
   29A  c3                       ret 
   29B  6467ff26e900             jmp dword ptr fs:[0xe9]
   2A1  6467ff26ed00             jmp dword ptr fs:[0xed]
   2A7  6467ff26f100             jmp dword ptr fs:[0xf1]
   2AD  8a4615                   mov al, byte ptr [esi + 0x15]
   2B0  50                       push eax
   2B1  6467ff160501             call dword ptr fs:[0x105]
   2B7  58                       pop eax
   2B8  c3                       ret 

; ==== 2B9: Stone face (template 4) [ported] (army03-face-2b9)
   2B9  84e4                     test ah, ah
   2BB  7406                     je 0x2c3
   2BD  80fc01                   cmp ah, 1
   2C0  7415                     je 0x2d7
   2C2  c3                       ret 
   2C3  c74722bfffffff           mov dword ptr [edi + 0x22], 0xffffffbf
   2CA  c6471500                 mov byte ptr [edi + 0x15], 0
   2CE  83470810                 add dword ptr [edi + 8], 0x10
   2D2  83470404                 add dword ptr [edi + 4], 4
   2D6  c3                       ret 
   2D7  ff4626                   inc dword ptr [esi + 0x26]
   2DA  807e1500                 cmp byte ptr [esi + 0x15], 0
   2DE  0f8598000000             jne 0x37c
   2E4  6467ff160d01             call dword ptr fs:[0x10d]
   2EA  a803                     test al, 3
   2EC  0f8505010000             jne 0x3f7
   2F2  8b4e04                   mov ecx, dword ptr [esi + 4]
   2F5  8b4608                   mov eax, dword ptr [esi + 8]
   2F8  c1e905                   shr ecx, 5
   2FB  c1e805                   shr eax, 5
   2FE  8ae8                     mov ch, al
   300  80e902                   sub cl, 2
   303  ba04040000               mov edx, 0x404
   308  6467ff164b01             call dword ptr fs:[0x14b]
   30E  85db                     test ebx, ebx
   310  755c                     jne 0x36e
   312  85c0                     test eax, eax
   314  0f84dd000000             je 0x3f7
   31A  b398                     mov bl, 0x98
   31C  b701                     mov bh, 1
   31E  6467ff160901             call dword ptr fs:[0x109]
   324  b460                     mov ah, 0x60
   326  f6e4                     mul ah
   328  0fb6c4                   movzx eax, ah
   32B  8b4e04                   mov ecx, dword ptr [esi + 4]
   32E  8d4c01d0                 lea ecx, [ecx + eax - 0x30]
   332  8b5608                   mov edx, dword ptr [esi + 8]
   335  83ea20                   sub edx, 0x20
   338  6467ff160d01             call dword ptr fs:[0x10d]
   33E  b460                     mov ah, 0x60
   340  f6e4                     mul ah
   342  0fb6c4                   movzx eax, ah
   345  8d440246                 lea eax, [edx + eax + 0x46]
   349  50                       push eax
   34A  51                       push ecx
   34B  56                       push esi
   34C  6467ff161900             call dword ptr fs:[0x19]
   352  83c40c                   add esp, 0xc
   355  f746261f000000           test dword ptr [esi + 0x26], 0x1f
   35C  0f8595000000             jne 0x3f7
   362  b806000000               mov eax, 6
   367  6467ff163100             call dword ptr fs:[0x31]
   36D  c3                       ret 
   36E  c6461501                 mov byte ptr [esi + 0x15], 1
   372  c6462a00                 mov byte ptr [esi + 0x2a], 0
   376  66c746014001             mov word ptr [esi + 1], 0x140
   37C  f7462603000000           test dword ptr [esi + 0x26], 3
   383  7572                     jne 0x3f7
   385  807e1501                 cmp byte ptr [esi + 0x15], 1
   389  752c                     jne 0x3b7
   38B  66ff4601                 inc word ptr [esi + 1]
   38F  fe462a                   inc byte ptr [esi + 0x2a]
   392  807e2a0a                 cmp byte ptr [esi + 0x2a], 0xa
   396  750b                     jne 0x3a3
   398  b805000000               mov eax, 5
   39D  6467ff163100             call dword ptr fs:[0x31]
   3A3  807e2a15                 cmp byte ptr [esi + 0x2a], 0x15
   3A7  724e                     jb 0x3f7
   3A9  c6461502                 mov byte ptr [esi + 0x15], 2
   3AD  c6462a0b                 mov byte ptr [esi + 0x2a], 0xb
   3B1  66c746014b01             mov word ptr [esi + 1], 0x14b
   3B7  807e1502                 cmp byte ptr [esi + 0x15], 2
   3BB  750d                     jne 0x3ca
   3BD  66ff4e01                 dec word ptr [esi + 1]
   3C1  fe4e2a                   dec byte ptr [esi + 0x2a]
   3C4  7531                     jne 0x3f7
   3C6  c6461503                 mov byte ptr [esi + 0x15], 3
   3CA  f746261f000000           test dword ptr [esi + 0x26], 0x1f
   3D1  7524                     jne 0x3f7
   3D3  8b4e04                   mov ecx, dword ptr [esi + 4]
   3D6  8b4608                   mov eax, dword ptr [esi + 8]
   3D9  c1e905                   shr ecx, 5
   3DC  c1e805                   shr eax, 5
   3DF  8ae8                     mov ch, al
   3E1  80e902                   sub cl, 2
   3E4  ba04040000               mov edx, 0x404
   3E9  6467ff164b01             call dword ptr fs:[0x14b]
   3EF  85db                     test ebx, ebx
   3F1  7504                     jne 0x3f7
   3F3  c6461500                 mov byte ptr [esi + 0x15], 0
   3F7  c3                       ret 

; ==== 3F8: Stone wall (template 5) [ported] (army03-wall-3f8)
   3F8  84e4                     test ah, ah
   3FA  7406                     je 0x402
   3FC  80fc01                   cmp ah, 1
   3FF  7428                     je 0x429
   401  c3                       ret 
   402  c74722bfffffff           mov dword ptr [edi + 0x22], 0xffffffbf
   409  c6471500                 mov byte ptr [edi + 0x15], 0
   40D  6467ff160901             call dword ptr fs:[0x109]
   413  b403                     mov ah, 3
   415  f6e4                     mul ah
   417  b00b                     mov al, 0xb
   419  f6e4                     mul ah
   41B  055f010000               add eax, 0x15f
   420  66894701                 mov word ptr [edi + 1], ax
   424  c6472a0a                 mov byte ptr [edi + 0x2a], 0xa
   428  c3                       ret 
   429  f6461480                 test byte ptr [esi + 0x14], 0x80
   42D  7416                     je 0x445
   42F  8066147f                 and byte ptr [esi + 0x14], 0x7f
   433  6467ff161d00             call dword ptr fs:[0x1d]
   439  fe460d                   inc byte ptr [esi + 0xd]
   43C  6467ff161d00             call dword ptr fs:[0x1d]
   442  fe4e0d                   dec byte ptr [esi + 0xd]
   445  807e1500                 cmp byte ptr [esi + 0x15], 0
   449  7576                     jne 0x4c1
   44B  807e2a0a                 cmp byte ptr [esi + 0x2a], 0xa
   44F  743b                     je 0x48c
   451  6467f606100001           test byte ptr fs:[0x10], 1
   458  7532                     jne 0x48c
   45A  fe462a                   inc byte ptr [esi + 0x2a]
   45D  66ff4601                 inc word ptr [esi + 1]
   461  8bc6                     mov eax, esi
   463  64672b060800             sub eax, dword ptr fs:[8]
   469  33db                     xor ebx, ebx
   46B  b1ff                     mov cl, 0xff
   46D  b502                     mov ch, 2
   46F  fe460d                   inc byte ptr [esi + 0xd]
   472  6467ff165701             call dword ptr fs:[0x157]
   478  fe4e0d                   dec byte ptr [esi + 0xd]
   47B  85c0                     test eax, eax
   47D  740d                     je 0x48c
   47F  807e2a0a                 cmp byte ptr [esi + 0x2a], 0xa
   483  7207                     jb 0x48c
   485  fe4e2a                   dec byte ptr [esi + 0x2a]
   488  66ff4e01                 dec word ptr [esi + 1]
   48C  6467f60610001f           test byte ptr fs:[0x10], 0x1f
   493  0f8588000000             jne 0x521
   499  8b4e04                   mov ecx, dword ptr [esi + 4]
   49C  8b4608                   mov eax, dword ptr [esi + 8]
   49F  c1e905                   shr ecx, 5
   4A2  c1e805                   shr eax, 5
   4A5  8ae8                     mov ch, al
   4A7  80e903                   sub cl, 3
   4AA  80ed03                   sub ch, 3
   4AD  ba06060000               mov edx, 0x606
   4B2  6467ff164b01             call dword ptr fs:[0x14b]
   4B8  85db                     test ebx, ebx
   4BA  7465                     je 0x521
   4BC  c6461501                 mov byte ptr [esi + 0x15], 1
   4C0  c3                       ret 
   4C1  807e2a00                 cmp byte ptr [esi + 0x2a], 0
   4C5  742a                     je 0x4f1
   4C7  6467f606100001           test byte ptr fs:[0x10], 1
   4CE  7521                     jne 0x4f1
   4D0  66ff4e01                 dec word ptr [esi + 1]
   4D4  fe4e2a                   dec byte ptr [esi + 0x2a]
   4D7  7518                     jne 0x4f1
   4D9  8bde                     mov ebx, esi
   4DB  64672b1e0800             sub ebx, dword ptr fs:[8]
   4E1  33c0                     xor eax, eax
   4E3  33c9                     xor ecx, ecx
   4E5  fe460d                   inc byte ptr [esi + 0xd]
   4E8  6467ff165701             call dword ptr fs:[0x157]
   4EE  fe4e0d                   dec byte ptr [esi + 0xd]
   4F1  6467f60610001f           test byte ptr fs:[0x10], 0x1f
   4F8  7527                     jne 0x521
   4FA  8b4e04                   mov ecx, dword ptr [esi + 4]
   4FD  8b4608                   mov eax, dword ptr [esi + 8]
   500  c1e905                   shr ecx, 5
   503  c1e805                   shr eax, 5
   506  8ae8                     mov ch, al
   508  80e903                   sub cl, 3
   50B  80ed03                   sub ch, 3
   50E  ba06060000               mov edx, 0x606
   513  6467ff164b01             call dword ptr fs:[0x14b]
   519  85db                     test ebx, ebx
   51B  7504                     jne 0x521
   51D  c6461500                 mov byte ptr [esi + 0x15], 0
   521  c3                       ret 

; ==== 522: Knight's head (template 6) [ported] (army03-head-522)
   522  84e4                     test ah, ah
   524  7406                     je 0x52c
   526  80fc01                   cmp ah, 1
   529  7413                     je 0x53e
   52B  c3                       ret 
   52C  c74722bfffffff           mov dword ptr [edi + 0x22], 0xffffffbf
   533  c6472720                 mov byte ptr [edi + 0x27], 0x20
   537  66c747017e01             mov word ptr [edi + 1], 0x17e
   53D  c3                       ret 
   53E  f6461480                 test byte ptr [esi + 0x14], 0x80
   542  740a                     je 0x54e
   544  8066147f                 and byte ptr [esi + 0x14], 0x7f
   548  6467ff161d00             call dword ptr fs:[0x1d]
   54E  807e1900                 cmp byte ptr [esi + 0x19], 0
   552  0f8ebc000000             jle 0x614
   558  807e1500                 cmp byte ptr [esi + 0x15], 0
   55C  7550                     jne 0x5ae
   55E  6467f606100007           test byte ptr fs:[0x10], 7
   565  7571                     jne 0x5d8
   567  8b4e04                   mov ecx, dword ptr [esi + 4]
   56A  8b4608                   mov eax, dword ptr [esi + 8]
   56D  c1e905                   shr ecx, 5
   570  c1e805                   shr eax, 5
   573  8ae8                     mov ch, al
   575  80e904                   sub cl, 4
   578  ba08040000               mov edx, 0x408
   57D  6467ff164b01             call dword ptr fs:[0x14b]
   583  85ff                     test edi, edi
   585  7451                     je 0x5d8
   587  8b4704                   mov eax, dword ptr [edi + 4]
   58A  8b5f08                   mov ebx, dword ptr [edi + 8]
   58D  6467ff165b01             call dword ptr fs:[0x15b]
   593  3c03                     cmp al, 3
   595  7302                     jae 0x599
   597  b003                     mov al, 3
   599  3c05                     cmp al, 5
   59B  7602                     jbe 0x59f
   59D  b005                     mov al, 5
   59F  c0e003                   shl al, 3
   5A2  3a4627                   cmp al, byte ptr [esi + 0x27]
   5A5  7432                     je 0x5d9
   5A7  884628                   mov byte ptr [esi + 0x28], al
   5AA  c6461501                 mov byte ptr [esi + 0x15], 1
   5AE  807e1501                 cmp byte ptr [esi + 0x15], 1
   5B2  752d                     jne 0x5e1
   5B4  33c0                     xor eax, eax
   5B6  8a4627                   mov al, byte ptr [esi + 0x27]
   5B9  3a4628                   cmp al, byte ptr [esi + 0x28]
   5BC  7202                     jb 0x5c0
   5BE  2c02                     sub al, 2
   5C0  fec0                     inc al
   5C2  884627                   mov byte ptr [esi + 0x27], al
   5C5  8d985e010000             lea ebx, [eax + 0x15e]
   5CB  66895e01                 mov word ptr [esi + 1], bx
   5CF  3a4628                   cmp al, byte ptr [esi + 0x28]
   5D2  7504                     jne 0x5d8
   5D4  c6461500                 mov byte ptr [esi + 0x15], 0
   5D8  c3                       ret 
   5D9  c6461502                 mov byte ptr [esi + 0x15], 2
   5DD  c6462800                 mov byte ptr [esi + 0x28], 0
   5E1  6467f606100001           test byte ptr fs:[0x10], 1
   5E8  75ee                     jne 0x5d8
   5EA  b80c000000               mov eax, 0xc
   5EF  8a6627                   mov ah, byte ptr [esi + 0x27]
   5F2  c0ec03                   shr ah, 3
   5F5  80ec03                   sub ah, 3
   5F8  f6e4                     mul ah
   5FA  024628                   add al, byte ptr [esi + 0x28]
   5FD  0587010000               add eax, 0x187
   602  66894601                 mov word ptr [esi + 1], ax
   606  fe4628                   inc byte ptr [esi + 0x28]
   609  807e280c                 cmp byte ptr [esi + 0x28], 0xc
   60D  74c5                     je 0x5d4
   60F  807e280c                 cmp byte ptr [esi + 0x28], 0xc
   613  c3                       ret 
   614  fe4e19                   dec byte ptr [esi + 0x19]
   617  807e19fa                 cmp byte ptr [esi + 0x19], 0xfa
   61B  77bb                     ja 0x5d8
   61D  6467ff161500             call dword ptr fs:[0x15]
   623  c3                       ret 

; ==== 624: Living fir (template 7) [ported] (army03-tree-624)
   624  84e4                     test ah, ah
   626  7406                     je 0x62e
   628  80fc01                   cmp ah, 1
   62B  7409                     je 0x636
   62D  c3                       ret 
   62E  c74722bfffffff           mov dword ptr [edi + 0x22], 0xffffffbf
   635  c3                       ret 
   636  f6461480                 test byte ptr [esi + 0x14], 0x80
   63A  740a                     je 0x646
   63C  8066147f                 and byte ptr [esi + 0x14], 0x7f
   640  6467ff161d00             call dword ptr fs:[0x1d]
   646  807e1500                 cmp byte ptr [esi + 0x15], 0
   64A  7530                     jne 0x67c
   64C  6467f60610001f           test byte ptr fs:[0x10], 0x1f
   653  7564                     jne 0x6b9
   655  8b4e04                   mov ecx, dword ptr [esi + 4]
   658  8b4608                   mov eax, dword ptr [esi + 8]
   65B  c1e905                   shr ecx, 5
   65E  c1e805                   shr eax, 5
   661  8ae8                     mov ch, al
   663  80e903                   sub cl, 3
   666  80ed03                   sub ch, 3
   669  ba05050000               mov edx, 0x505
   66E  6467ff164b01             call dword ptr fs:[0x14b]
   674  85c0                     test eax, eax
   676  7441                     je 0x6b9
   678  c6461501                 mov byte ptr [esi + 0x15], 1
   67C  66ff4601                 inc word ptr [esi + 1]
   680  66817e01b301             cmp word ptr [esi + 1], 0x1b3
   686  751f                     jne 0x6a7
   688  8b4e04                   mov ecx, dword ptr [esi + 4]
   68B  8b4608                   mov eax, dword ptr [esi + 8]
   68E  c1e905                   shr ecx, 5
   691  c1e805                   shr eax, 5
   694  8ae8                     mov ch, al
   696  ba05050000               mov edx, 0x505
   69B  b008                     mov al, 8
   69D  b400                     mov ah, 0
   69F  b302                     mov bl, 2
   6A1  6467ff166900             call dword ptr fs:[0x69]
   6A7  66817e01b701             cmp word ptr [esi + 1], 0x1b7
   6AD  720a                     jb 0x6b9
   6AF  66c74601ab01             mov word ptr [esi + 1], 0x1ab
   6B5  c6461500                 mov byte ptr [esi + 0x15], 0
   6B9  c3                       ret 

; ==== 6BA: Raven (template 8): init and the standard step [ported] (army03-raven-6ba)
   6BA  84e4                     test ah, ah
   6BC  7406                     je 0x6c4
   6BE  80fc01                   cmp ah, 1
   6C1  740e                     je 0x6d1
   6C3  c3                       ret 
   6C4  c6470f07                 mov byte ptr [edi + 0xf], 7
   6C8  80672d0f                 and byte ptr [edi + 0x2d], 0xf
   6CC  804f2d60                 or byte ptr [edi + 0x2d], 0x60
   6D0  c3                       ret 
   6D1  f6461480                 test byte ptr [esi + 0x14], 0x80
   6D5  740a                     je 0x6e1
   6D7  8066147f                 and byte ptr [esi + 0x14], 0x7f
   6DB  6467ff161d00             call dword ptr fs:[0x1d]
   6E1  6467ff16dd00             call dword ptr fs:[0xdd]
   6E7  6467ff16e100             call dword ptr fs:[0xe1]

; ==== 6ED: FS:E1 relative action table [ported] (cx-c60-6ed)
   6ED  1b00                     sbb eax, dword ptr [eax]
   6EF  0000                     add byte ptr [eax], al
   6F1  2100                     and dword ptr [eax], eax
   6F3  0000                     add byte ptr [eax], al
   6F5  27                       daa 
   6F6  0000                     add byte ptr [eax], al
   6F8  0018                     add byte ptr [eax], bl
   6FA  0000                     add byte ptr [eax], al
   6FC  0018                     add byte ptr [eax], bl
   6FE  0000                     add byte ptr [eax], al
   700  0018                     add byte ptr [eax], bl
   702  0000                     add byte ptr [eax], al
   704  0032                     add byte ptr [edx], dh

; ==== 705: WRK unit step and action service bridges [ported] (cx-c60-705) (starts inside the previous instruction: the linear sweep is misaligned here)
   706  c0c364                   rol bl, 0x64

; ==== 708: JMP FS:[177] → LE:1 12B29 [partial] (cx-c76-03-708) (starts inside the previous instruction: the linear sweep is misaligned here)
   709  67ff267701               jmp dword ptr [0x177]
   70E  6467ff265f01             jmp dword ptr fs:[0x15f]
   714  6467ff267301             jmp dword ptr fs:[0x173]

; ==== 71A: Chest scripts (71A, 7CE, 7DF): opening, item visit AH=8, empty chest decay [ported] (wrk3-chest-71a)
   71A  84e4                     test ah, ah
   71C  740b                     je 0x729
   71E  80fc01                   cmp ah, 1
   721  742f                     je 0x752
   723  80fc08                   cmp ah, 8
   726  740a                     je 0x732
   728  c3                       ret 
   729  c6473106                 mov byte ptr [edi + 0x31], 6
   72D  c6471964                 mov byte ptr [edi + 0x19], 0x64
   731  c3                       ret 
   732  8a4614                   mov al, byte ptr [esi + 0x14]
   735  fec0                     inc al
   737  3c03                     cmp al, 3
   739  0f857e000000             jne 0x7bd
   73F  8a4631                   mov al, byte ptr [esi + 0x31]
   742  c6461403                 mov byte ptr [esi + 0x14], 3
   746  66c746012701             mov word ptr [esi + 1], 0x127
   74C  32e4                     xor ah, ah
   74E  886631                   mov byte ptr [esi + 0x31], ah
   751  c3                       ret 
   752  807e1900                 cmp byte ptr [esi + 0x19], 0
   756  7e66                     jle 0x7be
   758  f6461480                 test byte ptr [esi + 0x14], 0x80
   75C  740a                     je 0x768
   75E  c6461400                 mov byte ptr [esi + 0x14], 0
   762  6467ff161d00             call dword ptr fs:[0x1d]
   768  6467ff166d00             call dword ptr fs:[0x6d]
   76E  807e1400                 cmp byte ptr [esi + 0x14], 0
   772  750e                     jne 0x782
   774  807e1964                 cmp byte ptr [esi + 0x19], 0x64
   778  7d43                     jge 0x7bd
   77A  c6461401                 mov byte ptr [esi + 0x14], 1
   77E  c6461500                 mov byte ptr [esi + 0x15], 0
   782  807e1401                 cmp byte ptr [esi + 0x14], 1
   786  7523                     jne 0x7ab
   788  fe4615                   inc byte ptr [esi + 0x15]
   78B  807e1502                 cmp byte ptr [esi + 0x15], 2
   78F  7c2c                     jl 0x7bd
   791  c6461500                 mov byte ptr [esi + 0x15], 0
   795  66ff4601                 inc word ptr [esi + 1]
   799  668b4748                 mov ax, word ptr [edi + 0x48]
   79D  66050a00                 add ax, 0xa
   7A1  66394601                 cmp word ptr [esi + 1], ax
   7A5  7216                     jb 0x7bd
   7A7  c6461402                 mov byte ptr [esi + 0x14], 2
   7AB  807e1403                 cmp byte ptr [esi + 0x14], 3
   7AF  750c                     jne 0x7bd
   7B1  fe4e15                   dec byte ptr [esi + 0x15]
   7B4  7507                     jne 0x7bd
   7B6  fe4e19                   dec byte ptr [esi + 0x19]
   7B9  c6461532                 mov byte ptr [esi + 0x15], 0x32
   7BD  c3                       ret 
   7BE  fe4e19                   dec byte ptr [esi + 0x19]
   7C1  807e19fa                 cmp byte ptr [esi + 0x19], 0xfa
   7C5  77f6                     ja 0x7bd
   7C7  6467ff161500             call dword ptr fs:[0x15]
   7CD  c3                       ret 
   7CE  84e4                     test ah, ah
   7D0  0f8548ffffff             jne 0x71e
   7D6  c647310c                 mov byte ptr [edi + 0x31], 0xc
   7DA  c6471964                 mov byte ptr [edi + 0x19], 0x64
   7DE  c3                       ret 
   7DF  84e4                     test ah, ah
   7E1  0f8537ffffff             jne 0x71e
   7E7  c647310e                 mov byte ptr [edi + 0x31], 0xe
   7EB  c6471964                 mov byte ptr [edi + 0x19], 0x64
   7EF  c3                       ret 

; ==== 7F0: Pit trap (template 12): detect, open, crush, close [ported] (pit-trap-wrk-7f0)
   7F0  84e4                     test ah, ah
   7F2  7406                     je 0x7fa
   7F4  80fc01                   cmp ah, 1
   7F7  7413                     je 0x80c
   7F9  c3                       ret 
   7FA  c74722bfffffff           mov dword ptr [edi + 0x22], 0xffffffbf
   801  66c747018902             mov word ptr [edi + 1], 0x289
   807  c6472a00                 mov byte ptr [edi + 0x2a], 0
   80B  c3                       ret 
   80C  f6461480                 test byte ptr [esi + 0x14], 0x80
   810  740a                     je 0x81c
   812  8066147f                 and byte ptr [esi + 0x14], 0x7f
   816  6467ff161d00             call dword ptr fs:[0x1d]
   81C  807e1500                 cmp byte ptr [esi + 0x15], 0
   820  7540                     jne 0x862
   822  6467f60610001f           test byte ptr fs:[0x10], 0x1f
   829  0f85bc000000             jne 0x8eb
   82F  8b4e04                   mov ecx, dword ptr [esi + 4]
   832  8b4608                   mov eax, dword ptr [esi + 8]
   835  c1e905                   shr ecx, 5
   838  c1e805                   shr eax, 5
   83B  8ae8                     mov ch, al
   83D  81e901010000             sub ecx, 0x101
   843  ba02020000               mov edx, 0x202
   848  6467ff164b01             call dword ptr fs:[0x14b]
   84E  85c0                     test eax, eax
   850  0f8495000000             je 0x8eb
   856  85db                     test ebx, ebx
   858  0f858d000000             jne 0x8eb
   85E  c6461501                 mov byte ptr [esi + 0x15], 1
   862  807e1501                 cmp byte ptr [esi + 0x15], 1
   866  7542                     jne 0x8aa
   868  807e2a13                 cmp byte ptr [esi + 0x2a], 0x13
   86C  7410                     je 0x87e
   86E  6467f606100001           test byte ptr fs:[0x10], 1
   875  7507                     jne 0x87e
   877  66ff4601                 inc word ptr [esi + 1]
   87B  fe462a                   inc byte ptr [esi + 0x2a]
   87E  8bc6                     mov eax, esi
   880  64672b060800             sub eax, dword ptr fs:[8]
   886  33db                     xor ebx, ebx
   888  b1fe                     mov cl, 0xfe
   88A  b502                     mov ch, 2
   88C  fe460d                   inc byte ptr [esi + 0xd]
   88F  6467ff165701             call dword ptr fs:[0x157]
   895  fe4e0d                   dec byte ptr [esi + 0xd]
   898  85c0                     test eax, eax
   89A  754f                     jne 0x8eb
   89C  807e2a13                 cmp byte ptr [esi + 0x2a], 0x13
   8A0  7549                     jne 0x8eb
   8A2  c6461502                 mov byte ptr [esi + 0x15], 2
   8A6  807e2a13                 cmp byte ptr [esi + 0x2a], 0x13
   8AA  807e1502                 cmp byte ptr [esi + 0x15], 2
   8AE  750d                     jne 0x8bd
   8B0  6467f6061000ff           test byte ptr fs:[0x10], 0xff
   8B7  7532                     jne 0x8eb
   8B9  c6461503                 mov byte ptr [esi + 0x15], 3
   8BD  6467f606100001           test byte ptr fs:[0x10], 1
   8C4  7525                     jne 0x8eb
   8C6  66ff4e01                 dec word ptr [esi + 1]
   8CA  fe4e2a                   dec byte ptr [esi + 0x2a]
   8CD  751c                     jne 0x8eb
   8CF  8bde                     mov ebx, esi
   8D1  64672b1e0800             sub ebx, dword ptr fs:[8]
   8D7  33c0                     xor eax, eax
   8D9  33c9                     xor ecx, ecx
   8DB  fe460d                   inc byte ptr [esi + 0xd]
   8DE  6467ff165701             call dword ptr fs:[0x157]
   8E4  fe4e0d                   dec byte ptr [esi + 0xd]
   8E7  c6461500                 mov byte ptr [esi + 0x15], 0
   8EB  c3                       ret 

; ==== 8EC: Quest script of the mage Rufin: init, voice, the speeches to every participant and the answers in the queue, the territory scan [ported] (wrk3-rufin-8ec)
   8EC  84e4                     test ah, ah
   8EE  7416                     je 0x906
   8F0  80fc01                   cmp ah, 1
   8F3  7437                     je 0x92c
   8F5  80fc02                   cmp ah, 2
   8F8  7401                     je 0x8fb
   8FA  c3                       ret 
   8FB  b031                     mov al, 0x31
   8FD  b490                     mov ah, 0x90
   8FF  6467ff161101             call dword ptr fs:[0x111]
   905  c3                       ret 
   906  c64720ff                 mov byte ptr [edi + 0x20], 0xff
   90A  c647317f                 mov byte ptr [edi + 0x31], 0x7f
   90E  c6473200                 mov byte ptr [edi + 0x32], 0
   912  c6470f0f                 mov byte ptr [edi + 0xf], 0xf
   916  8bf7                     mov esi, edi
   918  8ac3                     mov al, bl
   91A  6467ff164d00             call dword ptr fs:[0x4d]
   920  8bfe                     mov edi, esi
   922  6467ff160901             call dword ptr fs:[0x109]
   928  88472e                   mov byte ptr [edi + 0x2e], al
   92B  c3                       ret 
   92C  66836617e7               and word ptr [esi + 0x17], 0xffe7
   931  f6461480                 test byte ptr [esi + 0x14], 0x80
   935  740a                     je 0x941
   937  8066147f                 and byte ptr [esi + 0x14], 0x7f
   93B  6467ff161d00             call dword ptr fs:[0x1d]
   941  807e1900                 cmp byte ptr [esi + 0x19], 0
   945  0f8ece030000             jle 0xd19
   94B  6467ff166d00             call dword ptr fs:[0x6d]
   951  33d2                     xor edx, edx
   953  51                       push ecx
   954  52                       push edx
   955  3a5603                   cmp dl, byte ptr [esi + 3]
   958  0f8452030000             je 0xcb0
   95E  80bc11b900000000         cmp byte ptr [ecx + edx + 0xb9], 0
   966  0f8444030000             je 0xcb0
   96C  6467f60610001f           test byte ptr fs:[0x10], 0x1f
   973  0f85f6010000             jne 0xb6f
   979  80bc11b900000002         cmp byte ptr [ecx + edx + 0xb9], 2
   981  0f8462010000             je 0xae9
   987  0fa3564b                 bt dword ptr [esi + 0x4b], edx
   98B  7313                     jae 0x9a0
   98D  0fa35645                 bt dword ptr [esi + 0x45], edx
   991  720d                     jb 0x9a0
   993  b028                     mov al, 0x28
   995  6467ff164301             call dword ptr fs:[0x143]
   99B  e9cf010000               jmp 0xb6f
   9A0  0fa35649                 bt dword ptr [esi + 0x49], edx
   9A4  0f82c5010000             jb 0xb6f
   9AA  b009                     mov al, 9
   9AC  6467ff164701             call dword ptr fs:[0x147]
   9B2  7417                     je 0x9cb
   9B4  0fab5649                 bts dword ptr [esi + 0x49], edx
   9B8  0f82b1010000             jb 0xb6f
   9BE  b02e                     mov al, 0x2e
   9C0  6467ff164301             call dword ptr fs:[0x143]
   9C6  e9a4010000               jmp 0xb6f
   9CB  b00b                     mov al, 0xb
   9CD  6467ff164701             call dword ptr fs:[0x147]
   9D3  7417                     je 0x9ec
   9D5  0fab5649                 bts dword ptr [esi + 0x49], edx
   9D9  0f8290010000             jb 0xb6f
   9DF  b03b                     mov al, 0x3b
   9E1  6467ff164301             call dword ptr fs:[0x143]
   9E7  e983010000               jmp 0xb6f
   9EC  b006                     mov al, 6
   9EE  8a5603                   mov dl, byte ptr [esi + 3]
   9F1  6467ff164701             call dword ptr fs:[0x147]
   9F7  8b1424                   mov edx, dword ptr [esp]
   9FA  7538                     jne 0xa34
   9FC  b006                     mov al, 6
   9FE  6467ff164701             call dword ptr fs:[0x147]
   A04  7517                     jne 0xa1d
   A06  0fab5635                 bts dword ptr [esi + 0x35], edx
   A0A  0f825f010000             jb 0xb6f
   A10  b021                     mov al, 0x21
   A12  6467ff164301             call dword ptr fs:[0x143]
   A18  e952010000               jmp 0xb6f
   A1D  0fab5633                 bts dword ptr [esi + 0x33], edx
   A21  0f8248010000             jb 0xb6f
   A27  b022                     mov al, 0x22
   A29  6467ff164301             call dword ptr fs:[0x143]
   A2F  e93b010000               jmp 0xb6f
   A34  b007                     mov al, 7
   A36  8a5603                   mov dl, byte ptr [esi + 3]
   A39  6467ff164701             call dword ptr fs:[0x147]
   A3F  8b1424                   mov edx, dword ptr [esp]
   A42  7538                     jne 0xa7c
   A44  b007                     mov al, 7
   A46  6467ff164701             call dword ptr fs:[0x147]
   A4C  7517                     jne 0xa65
   A4E  0fab5637                 bts dword ptr [esi + 0x37], edx
   A52  0f8217010000             jb 0xb6f
   A58  b029                     mov al, 0x29
   A5A  6467ff164301             call dword ptr fs:[0x143]
   A60  e90a010000               jmp 0xb6f
   A65  0fab5639                 bts dword ptr [esi + 0x39], edx
   A69  0f8200010000             jb 0xb6f
   A6F  b02a                     mov al, 0x2a
   A71  6467ff164301             call dword ptr fs:[0x143]
   A77  e9f3000000               jmp 0xb6f
   A7C  66837e4700               cmp word ptr [esi + 0x47], 0
   A81  0f85e8000000             jne 0xb6f
   A87  b008                     mov al, 8
   A89  6467ff164701             call dword ptr fs:[0x147]
   A8F  0f84da000000             je 0xb6f
   A95  b02d                     mov al, 0x2d
   A97  6467ff164301             call dword ptr fs:[0x143]
   A9D  0fab5647                 bts dword ptr [esi + 0x47], edx
   AA1  b002                     mov al, 2
   AA3  8a26                     mov ah, byte ptr [esi]
   AA5  8a5e03                   mov bl, byte ptr [esi + 3]
   AA8  32ff                     xor bh, bh
   AAA  6467ff164f01             call dword ptr fs:[0x14f]
   AB0  0f84fa010000             je 0xcb0
   AB6  0fb35722                 btr dword ptr [edi + 0x22], edx
   ABA  b018                     mov al, 0x18
   ABC  8a26                     mov ah, byte ptr [esi]
   ABE  8a5e03                   mov bl, byte ptr [esi + 3]
   AC1  32ff                     xor bh, bh
   AC3  6467ff164f01             call dword ptr fs:[0x14f]
   AC9  0f84e1010000             je 0xcb0
   ACF  0fab5728                 bts dword ptr [edi + 0x28], edx
   AD3  8b4704                   mov eax, dword ptr [edi + 4]
   AD6  8b5f08                   mov ebx, dword ptr [edi + 8]
   AD9  ba0a0a0000               mov edx, 0xa0a
   ADE  6467ff166701             call dword ptr fs:[0x167]
   AE4  e986000000               jmp 0xb6f
   AE9  0fa35649                 bt dword ptr [esi + 0x49], edx
   AED  7230                     jb 0xb1f
   AEF  0fa35645                 bt dword ptr [esi + 0x45], edx
   AF3  7206                     jb 0xafb
   AF5  0fa3564b                 bt dword ptr [esi + 0x4b], edx
   AF9  7208                     jb 0xb03
   AFB  b059                     mov al, 0x59
   AFD  6467ff164301             call dword ptr fs:[0x143]
   B03  b059                     mov al, 0x59
   B05  6467ff165301             call dword ptr fs:[0x153]
   B0B  7412                     je 0xb1f
   B0D  c607ff                   mov byte ptr [edi], 0xff
   B10  b05a                     mov al, 0x5a
   B12  6467ff164301             call dword ptr fs:[0x143]
   B18  e866010000               call 0xc83
   B1D  eb50                     jmp 0xb6f
   B1F  807e193c                 cmp byte ptr [esi + 0x19], 0x3c
   B23  774a                     ja 0xb6f
   B25  32c0                     xor al, al
   B27  51                       push ecx
   B28  52                       push edx
   B29  6467ff167b01             call dword ptr fs:[0x17b]
   B2F  5a                       pop edx
   B30  59                       pop ecx
   B31  743c                     je 0xb6f
   B33  3a5703                   cmp dl, byte ptr [edi + 3]
   B36  7537                     jne 0xb6f
   B38  0fa3563f                 bt dword ptr [esi + 0x3f], edx
   B3C  7216                     jb 0xb54
   B3E  0fab5643                 bts dword ptr [esi + 0x43], edx
   B42  722b                     jb 0xb6f
   B44  b038                     mov al, 0x38
   B46  6467ff164301             call dword ptr fs:[0x143]
   B4C  66814e170002             or word ptr [esi + 0x17], 0x200
   B52  eb1b                     jmp 0xb6f
   B54  66837e4700               cmp word ptr [esi + 0x47], 0
   B59  7514                     jne 0xb6f
   B5B  0fab5641                 bts dword ptr [esi + 0x41], edx
   B5F  720e                     jb 0xb6f
   B61  b025                     mov al, 0x25
   B63  6467ff164301             call dword ptr fs:[0x143]
   B69  66814e170002             or word ptr [esi + 0x17], 0x200
   B6F  b011                     mov al, 0x11
   B71  6467ff165301             call dword ptr fs:[0x153]
   B77  7418                     je 0xb91
   B79  c607ff                   mov byte ptr [edi], 0xff
   B7C  0fb35633                 btr dword ptr [esi + 0x33], edx
   B80  0fb35635                 btr dword ptr [esi + 0x35], edx
   B84  0fb35637                 btr dword ptr [esi + 0x37], edx
   B88  0fb35639                 btr dword ptr [esi + 0x39], edx
   B8C  e91f010000               jmp 0xcb0
   B91  b039                     mov al, 0x39
   B93  6467ff165301             call dword ptr fs:[0x153]
   B99  0f84a6000000             je 0xc45
   B9F  c607ff                   mov byte ptr [edi], 0xff
   BA2  e8dc000000               call 0xc83
   BA7  0fab563f                 bts dword ptr [esi + 0x3f], edx
   BAB  b00c                     mov al, 0xc
   BAD  8a26                     mov ah, byte ptr [esi]
   BAF  8a5e03                   mov bl, byte ptr [esi + 3]
   BB2  32ff                     xor bh, bh
   BB4  6467ff164f01             call dword ptr fs:[0x14f]
   BBA  0f84f0000000             je 0xcb0
   BC0  0fb35722                 btr dword ptr [edi + 0x22], edx
   BC4  b00c                     mov al, 0xc
   BC6  8a26                     mov ah, byte ptr [esi]
   BC8  8a5e03                   mov bl, byte ptr [esi + 3]
   BCB  b701                     mov bh, 1
   BCD  6467ff164f01             call dword ptr fs:[0x14f]
   BD3  0f84d7000000             je 0xcb0
   BD9  0fb35722                 btr dword ptr [edi + 0x22], edx
   BDD  b096                     mov al, 0x96
   BDF  57                       push edi
   BE0  6467ff164301             call dword ptr fs:[0x143]
   BE6  5f                       pop edi
   BE7  8b4704                   mov eax, dword ptr [edi + 4]
   BEA  8b5f08                   mov ebx, dword ptr [edi + 8]
   BED  ba0a0a0000               mov edx, 0xa0a
   BF2  6467ff166701             call dword ptr fs:[0x167]
   BF8  32c0                     xor al, al
   BFA  8a6603                   mov ah, byte ptr [esi + 3]
   BFD  b301                     mov bl, 1
   BFF  32ff                     xor bh, bh
   C01  33c9                     xor ecx, ecx
   C03  33d2                     xor edx, edx
   C05  6467ff164500             call dword ptr fs:[0x45]
   C0B  0f859f000000             jne 0xcb0
   C11  c647220c                 mov byte ptr [edi + 0x22], 0xc
   C15  c6472501                 mov byte ptr [edi + 0x25], 1
   C19  8a06                     mov al, byte ptr [esi]
   C1B  884723                   mov byte ptr [edi + 0x23], al
   C1E  8a4603                   mov al, byte ptr [esi + 3]
   C21  884724                   mov byte ptr [edi + 0x24], al
   C24  8b0424                   mov eax, dword ptr [esp]
   C27  884726                   mov byte ptr [edi + 0x26], al
   C2A  56                       push esi
   C2B  8bf7                     mov esi, edi
   C2D  33c0                     xor eax, eax
   C2F  33db                     xor ebx, ebx
   C31  b901000000               mov ecx, 1
   C36  6467ff168f01             call dword ptr fs:[0x18f]
   C3C  6467ff161500             call dword ptr fs:[0x15]
   C42  5e                       pop esi
   C43  eb6b                     jmp 0xcb0
   C45  b026                     mov al, 0x26
   C47  6467ff165301             call dword ptr fs:[0x153]
   C4D  740d                     je 0xc5c
   C4F  c607ff                   mov byte ptr [edi], 0xff
   C52  e82c000000               call 0xc83
   C57  e941feffff               jmp 0xa9d
   C5C  b023                     mov al, 0x23
   C5E  6467ff165301             call dword ptr fs:[0x153]
   C64  7409                     je 0xc6f
   C66  c607ff                   mov byte ptr [edi], 0xff
   C69  0fab5645                 bts dword ptr [esi + 0x45], edx
   C6D  eb41                     jmp 0xcb0
   C6F  b05a                     mov al, 0x5a
   C71  6467ff165301             call dword ptr fs:[0x153]
   C77  7437                     je 0xcb0
   C79  c607ff                   mov byte ptr [edi], 0xff
   C7C  e802000000               call 0xc83
   C81  eb2d                     jmp 0xcb0
   C83  0fa35645                 bt dword ptr [esi + 0x45], edx
   C87  721a                     jb 0xca3
   C89  0fb3564b                 btr dword ptr [esi + 0x4b], edx
   C8D  7314                     jae 0xca3
   C8F  b05d                     mov al, 0x5d
   C91  6467ff164301             call dword ptr fs:[0x143]
   C97  8ac2                     mov al, dl
   C99  51                       push ecx
   C9A  52                       push edx
   C9B  6467ff166f01             call dword ptr fs:[0x16f]
   CA1  5a                       pop edx
   CA2  59                       pop ecx
   CA3  0fb35633                 btr dword ptr [esi + 0x33], edx
   CA7  0fb35639                 btr dword ptr [esi + 0x39], edx
   CAB  c6461978                 mov byte ptr [esi + 0x19], 0x78
   CAF  c3                       ret 
   CB0  5a                       pop edx
   CB1  59                       pop ecx
   CB2  42                       inc edx
   CB3  8d4201                   lea eax, [edx + 1]
   CB6  64673a064201             cmp al, byte ptr fs:[0x142]
   CBC  0f8591fcffff             jne 0x953
   CC2  6467f6061000ff           test byte ptr fs:[0x10], 0xff
   CC9  754e                     jne 0xd19
   CCB  66c7464b0000             mov word ptr [esi + 0x4b], 0
   CD1  6467ff166d00             call dword ptr fs:[0x6d]
   CD7  56                       push esi
   CD8  51                       push ecx
   CD9  6467ff166301             call dword ptr fs:[0x163]
   CDF  59                       pop ecx
   CE0  8bf7                     mov esi, edi
   CE2  eb2e                     jmp 0xd12
   CE4  6467ff167100             call dword ptr fs:[0x71]
   CEA  f7424008000000           test dword ptr [edx + 0x40], 8
   CF1  741c                     je 0xd0f
   CF3  f7424020000000           test dword ptr [edx + 0x40], 0x20
   CFA  7513                     jne 0xd0f
   CFC  8a4246                   mov al, byte ptr [edx + 0x46]
   CFF  384719                   cmp byte ptr [edi + 0x19], al
   D02  7e0b                     jle 0xd0f
   D04  0fb64703                 movzx eax, byte ptr [edi + 3]
   D08  8b1c24                   mov ebx, dword ptr [esp]
   D0B  0fab434b                 bts dword ptr [ebx + 0x4b], eax
   D0F  83c604                   add esi, 4
   D12  8b3e                     mov edi, dword ptr [esi]
   D14  85ff                     test edi, edi
   D16  75cc                     jne 0xce4
   D18  5e                       pop esi

; ==== D19: WRK unit step and action service bridges [ported] (cx-c60-d19)
   D19  6467ff16dd00             call dword ptr fs:[0xdd]
   D1F  6467ff16e100             call dword ptr fs:[0xe1]

; ==== D25: FS:E1 relative action table [ported] (cx-c60-d25)
   D25  8800                     mov byte ptr [eax], al
   D27  0000                     add byte ptr [eax], al
   D29  820000                   add byte ptr [eax], 0
   D2C  008e00000094             add byte ptr [esi - 0x6c000000], cl
   D32  0000                     add byte ptr [eax], al
   D34  007f00                   add byte ptr [edi], bh
   D37  0000                     add byte ptr [eax], al
   D39  7f00                     jg 0xd3b
   D3B  0000                     add byte ptr [eax], al

; ==== D3D: Continuation of the mages' update: vanishing below a health threshold (first mage 79..C5, Rufin D3D..DA6), the dropped items of a dead Rufin [ported] (wrk3-mage-cloak)
   D3D  807e1900                 cmp byte ptr [esi + 0x19], 0
   D41  7f17                     jg 0xd5a
   D43  8b4608                   mov eax, dword ptr [esi + 8]
   D46  8b4e04                   mov ecx, dword ptr [esi + 4]
   D49  c1e805                   shr eax, 5
   D4C  c1e905                   shr ecx, 5
   D4F  8ae8                     mov ch, al
   D51  8a6603                   mov ah, byte ptr [esi + 3]
   D54  6467ff169701             call dword ptr fs:[0x197]
   D5A  807e3200                 cmp byte ptr [esi + 0x32], 0
   D5E  751d                     jne 0xd7d
   D60  807e310a                 cmp byte ptr [esi + 0x31], 0xa
   D64  7206                     jb 0xd6c
   D66  807e193c                 cmp byte ptr [esi + 0x19], 0x3c
   D6A  722a                     jb 0xd96
   D6C  f6462e7f                 test byte ptr [esi + 0x2e], 0x7f
   D70  7534                     jne 0xda6
   D72  fe4631                   inc byte ptr [esi + 0x31]
   D75  792f                     jns 0xda6
   D77  c646317f                 mov byte ptr [esi + 0x31], 0x7f
   D7B  eb29                     jmp 0xda6
   D7D  c6462000                 mov byte ptr [esi + 0x20], 0
   D81  f6462e7f                 test byte ptr [esi + 0x2e], 0x7f
   D85  751f                     jne 0xda6
   D87  807e195a                 cmp byte ptr [esi + 0x19], 0x5a
   D8B  7709                     ja 0xd96
   D8D  fe4e31                   dec byte ptr [esi + 0x31]
   D90  7914                     jns 0xda6
   D92  c6463100                 mov byte ptr [esi + 0x31], 0
   D96  8a4614                   mov al, byte ptr [esi + 0x14]
   D99  2407                     and al, 7
   D9B  3c03                     cmp al, 3
   D9D  7407                     je 0xda6
   D9F  0c58                     or al, 0x58
   DA1  884614                   mov byte ptr [esi + 0x14], al
   DA4  32c0                     xor al, al
   DA6  c3                       ret 

; ==== DA7: WRK unit step and action service bridges [ported] (cx-c60-da7)
   DA7  6467ff26e900             jmp dword ptr fs:[0xe9]
   DAD  6467ff26ed00             jmp dword ptr fs:[0xed]
   DB3  6467ff26f100             jmp dword ptr fs:[0xf1]
   DB9  6467ff260501             jmp dword ptr fs:[0x105]

; ==== DBF: Quest script of the hermit Onis (template 14): init, voice, speeches and answers, the territory scan [ported] (army03-onis-dbf)
   DBF  84e4                     test ah, ah
   DC1  7416                     je 0xdd9
   DC3  80fc01                   cmp ah, 1
   DC6  7437                     je 0xdff
   DC8  80fc02                   cmp ah, 2
   DCB  7401                     je 0xdce
   DCD  c3                       ret 
   DCE  b031                     mov al, 0x31
   DD0  b490                     mov ah, 0x90
   DD2  6467ff161101             call dword ptr fs:[0x111]
   DD8  c3                       ret 
   DD9  c64720ff                 mov byte ptr [edi + 0x20], 0xff
   DDD  c647317f                 mov byte ptr [edi + 0x31], 0x7f
   DE1  c6473200                 mov byte ptr [edi + 0x32], 0
   DE5  c6470f0f                 mov byte ptr [edi + 0xf], 0xf
   DE9  8bf7                     mov esi, edi
   DEB  8ac3                     mov al, bl
   DED  6467ff164d00             call dword ptr fs:[0x4d]
   DF3  8bfe                     mov edi, esi
   DF5  6467ff160901             call dword ptr fs:[0x109]
   DFB  88472e                   mov byte ptr [edi + 0x2e], al
   DFE  c3                       ret 
   DFF  66836617e7               and word ptr [esi + 0x17], 0xffe7
   E04  f6461480                 test byte ptr [esi + 0x14], 0x80
   E08  740a                     je 0xe14
   E0A  8066147f                 and byte ptr [esi + 0x14], 0x7f
   E0E  6467ff161d00             call dword ptr fs:[0x1d]
   E14  807e1900                 cmp byte ptr [esi + 0x19], 0
   E18  0f8ed3030000             jle 0x11f1
   E1E  6467ff166d00             call dword ptr fs:[0x6d]
   E24  33d2                     xor edx, edx
   E26  51                       push ecx
   E27  52                       push edx
   E28  3a5603                   cmp dl, byte ptr [esi + 3]
   E2B  0f8457030000             je 0x1188
   E31  80bc11b900000000         cmp byte ptr [ecx + edx + 0xb9], 0
   E39  0f8449030000             je 0x1188
   E3F  6467f60610001f           test byte ptr fs:[0x10], 0x1f
   E46  0f85e7010000             jne 0x1033
   E4C  80bc11b900000002         cmp byte ptr [ecx + edx + 0xb9], 2
   E54  0f845f010000             je 0xfb9
   E5A  0fa3564b                 bt dword ptr [esi + 0x4b], edx
   E5E  7313                     jae 0xe73
   E60  0fa35645                 bt dword ptr [esi + 0x45], edx
   E64  720d                     jb 0xe73
   E66  b028                     mov al, 0x28
   E68  6467ff164301             call dword ptr fs:[0x143]
   E6E  e9c0010000               jmp 0x1033
   E73  0fa35649                 bt dword ptr [esi + 0x49], edx
   E77  0f82b6010000             jb 0x1033
   E7D  b009                     mov al, 9
   E7F  6467ff164701             call dword ptr fs:[0x147]
   E85  7417                     je 0xe9e
   E87  0fab5649                 bts dword ptr [esi + 0x49], edx
   E8B  0f82a2010000             jb 0x1033
   E91  b02e                     mov al, 0x2e
   E93  6467ff164301             call dword ptr fs:[0x143]
   E99  e995010000               jmp 0x1033
   E9E  b00a                     mov al, 0xa
   EA0  6467ff164701             call dword ptr fs:[0x147]
   EA6  7417                     je 0xebf
   EA8  0fab5649                 bts dword ptr [esi + 0x49], edx
   EAC  0f8281010000             jb 0x1033
   EB2  b03d                     mov al, 0x3d
   EB4  6467ff164301             call dword ptr fs:[0x143]
   EBA  e974010000               jmp 0x1033
   EBF  b00c                     mov al, 0xc
   EC1  8a5603                   mov dl, byte ptr [esi + 3]
   EC4  6467ff164701             call dword ptr fs:[0x147]
   ECA  8b1424                   mov edx, dword ptr [esp]
   ECD  7538                     jne 0xf07
   ECF  b00c                     mov al, 0xc
   ED1  6467ff164701             call dword ptr fs:[0x147]
   ED7  7517                     jne 0xef0
   ED9  0fab5635                 bts dword ptr [esi + 0x35], edx
   EDD  0f8250010000             jb 0x1033
   EE3  b041                     mov al, 0x41
   EE5  6467ff164301             call dword ptr fs:[0x143]
   EEB  e943010000               jmp 0x1033
   EF0  0fab5633                 bts dword ptr [esi + 0x33], edx
   EF4  0f8239010000             jb 0x1033
   EFA  b042                     mov al, 0x42
   EFC  6467ff164301             call dword ptr fs:[0x143]
   F02  e92c010000               jmp 0x1033
   F07  b00d                     mov al, 0xd
   F09  8a5603                   mov dl, byte ptr [esi + 3]
   F0C  6467ff164701             call dword ptr fs:[0x147]
   F12  8b1424                   mov edx, dword ptr [esp]
   F15  7538                     jne 0xf4f
   F17  b00d                     mov al, 0xd
   F19  6467ff164701             call dword ptr fs:[0x147]
   F1F  7517                     jne 0xf38
   F21  0fab5637                 bts dword ptr [esi + 0x37], edx
   F25  0f8208010000             jb 0x1033
   F2B  b045                     mov al, 0x45
   F2D  6467ff164301             call dword ptr fs:[0x143]
   F33  e9fb000000               jmp 0x1033
   F38  0fab5639                 bts dword ptr [esi + 0x39], edx
   F3C  0f82f1000000             jb 0x1033
   F42  b046                     mov al, 0x46
   F44  6467ff164301             call dword ptr fs:[0x143]
   F4A  e9e4000000               jmp 0x1033
   F4F  66837e4700               cmp word ptr [esi + 0x47], 0
   F54  0f85d9000000             jne 0x1033
   F5A  b008                     mov al, 8
   F5C  6467ff164701             call dword ptr fs:[0x147]
   F62  0f84cb000000             je 0x1033
   F68  b02d                     mov al, 0x2d
   F6A  6467ff164301             call dword ptr fs:[0x143]
   F70  0fab5647                 bts dword ptr [esi + 0x47], edx
   F74  b002                     mov al, 2
   F76  8a26                     mov ah, byte ptr [esi]
   F78  8a5e03                   mov bl, byte ptr [esi + 3]
   F7B  32ff                     xor bh, bh
   F7D  6467ff164f01             call dword ptr fs:[0x14f]
   F83  0f84ff010000             je 0x1188
   F89  0fb35722                 btr dword ptr [edi + 0x22], edx
   F8D  b01a                     mov al, 0x1a
   F8F  8a26                     mov ah, byte ptr [esi]
   F91  8a5e03                   mov bl, byte ptr [esi + 3]
   F94  32ff                     xor bh, bh
   F96  6467ff164f01             call dword ptr fs:[0x14f]
   F9C  0f84e6010000             je 0x1188
   FA2  0fab5728                 bts dword ptr [edi + 0x28], edx
   FA6  8b4704                   mov eax, dword ptr [edi + 4]
   FA9  8b5f08                   mov ebx, dword ptr [edi + 8]
   FAC  ba0a0a0000               mov edx, 0xa0a
   FB1  6467ff166701             call dword ptr fs:[0x167]
   FB7  eb7a                     jmp 0x1033
   FB9  0fa35649                 bt dword ptr [esi + 0x49], edx
   FBD  7230                     jb 0xfef
   FBF  0fa35645                 bt dword ptr [esi + 0x45], edx
   FC3  7206                     jb 0xfcb
   FC5  0fa3564b                 bt dword ptr [esi + 0x4b], edx
   FC9  720a                     jb 0xfd5
   FCB  b059                     mov al, 0x59
   FCD  6467ff164301             call dword ptr fs:[0x143]
   FD3  b059                     mov al, 0x59
   FD5  6467ff165301             call dword ptr fs:[0x153]
   FDB  7412                     je 0xfef
   FDD  c607ff                   mov byte ptr [edi], 0xff
   FE0  b05a                     mov al, 0x5a
   FE2  6467ff164301             call dword ptr fs:[0x143]
   FE8  e86e010000               call 0x115b
   FED  eb44                     jmp 0x1033
   FEF  807e193c                 cmp byte ptr [esi + 0x19], 0x3c
   FF3  773e                     ja 0x1033
   FF5  32c0                     xor al, al
   FF7  51                       push ecx
   FF8  52                       push edx
   FF9  6467ff167b01             call dword ptr fs:[0x17b]
   FFF  5a                       pop edx
  1000  59                       pop ecx
  1001  7430                     je 0x1033
  1003  3a5703                   cmp dl, byte ptr [edi + 3]
  1006  752b                     jne 0x1033
  1008  0fa3563f                 bt dword ptr [esi + 0x3f], edx
  100C  7210                     jb 0x101e
  100E  0fab5643                 bts dword ptr [esi + 0x43], edx
  1012  721f                     jb 0x1033
  1014  b04f                     mov al, 0x4f
  1016  6467ff164301             call dword ptr fs:[0x143]
  101C  eb15                     jmp 0x1033
  101E  66837e4700               cmp word ptr [esi + 0x47], 0
  1023  750e                     jne 0x1033
  1025  0fab5641                 bts dword ptr [esi + 0x41], edx
  1029  7208                     jb 0x1033
  102B  b025                     mov al, 0x25
  102D  6467ff164301             call dword ptr fs:[0x143]
  1033  b011                     mov al, 0x11
  1035  6467ff165301             call dword ptr fs:[0x153]
  103B  7418                     je 0x1055
  103D  c607ff                   mov byte ptr [edi], 0xff
  1040  0fb35633                 btr dword ptr [esi + 0x33], edx
  1044  0fb35635                 btr dword ptr [esi + 0x35], edx
  1048  0fb35637                 btr dword ptr [esi + 0x37], edx
  104C  0fb35639                 btr dword ptr [esi + 0x39], edx
  1050  e933010000               jmp 0x1188
  1055  b050                     mov al, 0x50
  1057  6467ff165301             call dword ptr fs:[0x153]
  105D  0f8492000000             je 0x10f5
  1063  c607ff                   mov byte ptr [edi], 0xff
  1066  e8f0000000               call 0x115b
  106B  0fab563f                 bts dword ptr [esi + 0x3f], edx
  106F  b705                     mov bh, 5
  1071  b005                     mov al, 5
  1073  8a26                     mov ah, byte ptr [esi]
  1075  8a5e03                   mov bl, byte ptr [esi + 3]
  1078  53                       push ebx
  1079  6467ff164f01             call dword ptr fs:[0x14f]
  107F  5b                       pop ebx
  1080  7404                     je 0x1086
  1082  0fb35722                 btr dword ptr [edi + 0x22], edx
  1086  fecf                     dec bh
  1088  79e7                     jns 0x1071
  108A  b098                     mov al, 0x98
  108C  57                       push edi
  108D  6467ff164301             call dword ptr fs:[0x143]
  1093  5f                       pop edi
  1094  8b4704                   mov eax, dword ptr [edi + 4]
  1097  8b5f08                   mov ebx, dword ptr [edi + 8]
  109A  ba0a0a0000               mov edx, 0xa0a
  109F  6467ff166701             call dword ptr fs:[0x167]
  10A5  32c0                     xor al, al
  10A7  8a6603                   mov ah, byte ptr [esi + 3]
  10AA  b301                     mov bl, 1
  10AC  32ff                     xor bh, bh
  10AE  33c9                     xor ecx, ecx
  10B0  33d2                     xor edx, edx
  10B2  6467ff164500             call dword ptr fs:[0x45]
  10B8  0f85ca000000             jne 0x1188
  10BE  c6472205                 mov byte ptr [edi + 0x22], 5
  10C2  c6472505                 mov byte ptr [edi + 0x25], 5
  10C6  8a06                     mov al, byte ptr [esi]
  10C8  884723                   mov byte ptr [edi + 0x23], al
  10CB  8a4603                   mov al, byte ptr [esi + 3]
  10CE  884724                   mov byte ptr [edi + 0x24], al
  10D1  8b0424                   mov eax, dword ptr [esp]
  10D4  884726                   mov byte ptr [edi + 0x26], al
  10D7  56                       push esi
  10D8  8bf7                     mov esi, edi
  10DA  33c0                     xor eax, eax
  10DC  33db                     xor ebx, ebx
  10DE  b902010000               mov ecx, 0x102
  10E3  6467ff168f01             call dword ptr fs:[0x18f]
  10E9  6467ff161500             call dword ptr fs:[0x15]
  10EF  5e                       pop esi
  10F0  e993000000               jmp 0x1188
  10F5  b026                     mov al, 0x26
  10F7  6467ff165301             call dword ptr fs:[0x153]
  10FD  740d                     je 0x110c
  10FF  c607ff                   mov byte ptr [edi], 0xff
  1102  e854000000               call 0x115b
  1107  e964feffff               jmp 0xf70
  110C  b043                     mov al, 0x43
  110E  6467ff165301             call dword ptr fs:[0x153]
  1114  7409                     je 0x111f
  1116  c607ff                   mov byte ptr [edi], 0xff
  1119  0fab5645                 bts dword ptr [esi + 0x45], edx
  111D  eb69                     jmp 0x1188
  111F  b05a                     mov al, 0x5a
  1121  6467ff165301             call dword ptr fs:[0x153]
  1127  740a                     je 0x1133
  1129  c607ff                   mov byte ptr [edi], 0xff
  112C  e82a000000               call 0x115b
  1131  eb55                     jmp 0x1188
  1133  b04a                     mov al, 0x4a
  1135  6467ff165301             call dword ptr fs:[0x153]
  113B  740a                     je 0x1147
  113D  c607ff                   mov byte ptr [edi], 0xff
  1140  e816000000               call 0x115b
  1145  eb41                     jmp 0x1188
  1147  b04d                     mov al, 0x4d
  1149  6467ff165301             call dword ptr fs:[0x153]
  114F  7437                     je 0x1188
  1151  c607ff                   mov byte ptr [edi], 0xff
  1154  e802000000               call 0x115b
  1159  eb2d                     jmp 0x1188
  115B  0fa35645                 bt dword ptr [esi + 0x45], edx
  115F  721a                     jb 0x117b
  1161  0fb3564b                 btr dword ptr [esi + 0x4b], edx
  1165  7314                     jae 0x117b
  1167  b05d                     mov al, 0x5d
  1169  6467ff164301             call dword ptr fs:[0x143]
  116F  8ac2                     mov al, dl
  1171  51                       push ecx
  1172  52                       push edx
  1173  6467ff166f01             call dword ptr fs:[0x16f]
  1179  5a                       pop edx
  117A  59                       pop ecx
  117B  0fb35633                 btr dword ptr [esi + 0x33], edx
  117F  0fb35639                 btr dword ptr [esi + 0x39], edx
  1183  c6461978                 mov byte ptr [esi + 0x19], 0x78
  1187  c3                       ret 
  1188  5a                       pop edx
  1189  59                       pop ecx
  118A  42                       inc edx
  118B  8d4201                   lea eax, [edx + 1]
  118E  64673a064201             cmp al, byte ptr fs:[0x142]
  1194  0f858cfcffff             jne 0xe26
  119A  6467f6061000ff           test byte ptr fs:[0x10], 0xff
  11A1  754e                     jne 0x11f1
  11A3  66c7464b0000             mov word ptr [esi + 0x4b], 0
  11A9  6467ff166d00             call dword ptr fs:[0x6d]
  11AF  56                       push esi
  11B0  51                       push ecx
  11B1  6467ff166301             call dword ptr fs:[0x163]
  11B7  59                       pop ecx
  11B8  8bf7                     mov esi, edi
  11BA  eb2e                     jmp 0x11ea
  11BC  6467ff167100             call dword ptr fs:[0x71]
  11C2  f7424008000000           test dword ptr [edx + 0x40], 8
  11C9  741c                     je 0x11e7
  11CB  f7424020000000           test dword ptr [edx + 0x40], 0x20
  11D2  7513                     jne 0x11e7
  11D4  8a4246                   mov al, byte ptr [edx + 0x46]
  11D7  384719                   cmp byte ptr [edi + 0x19], al
  11DA  7e0b                     jle 0x11e7
  11DC  0fb64703                 movzx eax, byte ptr [edi + 3]
  11E0  8b1c24                   mov ebx, dword ptr [esp]
  11E3  0fab434b                 bts dword ptr [ebx + 0x4b], eax
  11E7  83c604                   add esi, 4
  11EA  8b3e                     mov edi, dword ptr [esi]
  11EC  85ff                     test edi, edi
  11EE  75cc                     jne 0x11bc
  11F0  5e                       pop esi
  11F1  6467ff16dd00             call dword ptr fs:[0xdd]
  11F7  6467ff16e100             call dword ptr fs:[0xe1]

; ==== 11FD: FS:E1 relative action table [ported] (cx-c60-11fd)
  11FD  8800                     mov byte ptr [eax], al
  11FF  0000                     add byte ptr [eax], al
  1201  820000                   add byte ptr [eax], 0
  1204  008e00000094             add byte ptr [esi - 0x6c000000], cl
  120A  0000                     add byte ptr [eax], al
  120C  007f00                   add byte ptr [edi], bh
  120F  0000                     add byte ptr [eax], al
  1211  7f00                     jg 0x1213
  1213  0000                     add byte ptr [eax], al

; ==== 1215: Continuation of a hermit's update after the FS:E1 table: dropped items, vanishing request [ported] (army03-cloak-hermits-1215)
  1215  807e1900                 cmp byte ptr [esi + 0x19], 0
  1219  7f17                     jg 0x1232
  121B  8b4608                   mov eax, dword ptr [esi + 8]
  121E  8b4e04                   mov ecx, dword ptr [esi + 4]
  1221  c1e805                   shr eax, 5
  1224  c1e905                   shr ecx, 5
  1227  8ae8                     mov ch, al
  1229  8a6603                   mov ah, byte ptr [esi + 3]
  122C  6467ff169701             call dword ptr fs:[0x197]
  1232  807e3200                 cmp byte ptr [esi + 0x32], 0
  1236  751d                     jne 0x1255
  1238  807e310a                 cmp byte ptr [esi + 0x31], 0xa
  123C  7206                     jb 0x1244
  123E  807e193c                 cmp byte ptr [esi + 0x19], 0x3c
  1242  722a                     jb 0x126e
  1244  f6462e7f                 test byte ptr [esi + 0x2e], 0x7f
  1248  7534                     jne 0x127e
  124A  fe4631                   inc byte ptr [esi + 0x31]
  124D  792f                     jns 0x127e
  124F  c646317f                 mov byte ptr [esi + 0x31], 0x7f
  1253  eb29                     jmp 0x127e
  1255  c6462000                 mov byte ptr [esi + 0x20], 0
  1259  f6462e7f                 test byte ptr [esi + 0x2e], 0x7f
  125D  751f                     jne 0x127e
  125F  807e195a                 cmp byte ptr [esi + 0x19], 0x5a
  1263  7709                     ja 0x126e
  1265  fe4e31                   dec byte ptr [esi + 0x31]
  1268  7914                     jns 0x127e
  126A  c6463100                 mov byte ptr [esi + 0x31], 0
  126E  8a4614                   mov al, byte ptr [esi + 0x14]
  1271  2407                     and al, 7
  1273  3c03                     cmp al, 3
  1275  7407                     je 0x127e
  1277  0c58                     or al, 0x58
  1279  884614                   mov byte ptr [esi + 0x14], al
  127C  32c0                     xor al, al
  127E  c3                       ret 

; ==== 127F: WRK unit step and action service bridges [ported] (cx-c60-127f)
  127F  6467ff26e900             jmp dword ptr fs:[0xe9]
  1285  6467ff26ed00             jmp dword ptr fs:[0xed]
  128B  6467ff26f100             jmp dword ptr fs:[0xf1]
  1291  6467ff260501             jmp dword ptr fs:[0x105]

; ==== 1297: Quest script of the hermit Irvil (template 15) [ported] (army03-irvil-1297)
  1297  84e4                     test ah, ah
  1299  7416                     je 0x12b1
  129B  80fc01                   cmp ah, 1
  129E  7437                     je 0x12d7
  12A0  80fc02                   cmp ah, 2
  12A3  7401                     je 0x12a6
  12A5  c3                       ret 
  12A6  b031                     mov al, 0x31
  12A8  b490                     mov ah, 0x90
  12AA  6467ff161101             call dword ptr fs:[0x111]
  12B0  c3                       ret 
  12B1  c64720ff                 mov byte ptr [edi + 0x20], 0xff
  12B5  c647317f                 mov byte ptr [edi + 0x31], 0x7f
  12B9  c6473200                 mov byte ptr [edi + 0x32], 0
  12BD  c6470f0f                 mov byte ptr [edi + 0xf], 0xf
  12C1  8bf7                     mov esi, edi
  12C3  8ac3                     mov al, bl
  12C5  6467ff164d00             call dword ptr fs:[0x4d]
  12CB  8bfe                     mov edi, esi
  12CD  6467ff160901             call dword ptr fs:[0x109]
  12D3  88472e                   mov byte ptr [edi + 0x2e], al
  12D6  c3                       ret 
  12D7  66836617e7               and word ptr [esi + 0x17], 0xffe7
  12DC  f6461480                 test byte ptr [esi + 0x14], 0x80
  12E0  740a                     je 0x12ec
  12E2  8066147f                 and byte ptr [esi + 0x14], 0x7f
  12E6  6467ff161d00             call dword ptr fs:[0x1d]
  12EC  807e1900                 cmp byte ptr [esi + 0x19], 0
  12F0  0f8e2c030000             jle 0x1622
  12F6  6467ff166d00             call dword ptr fs:[0x6d]
  12FC  33d2                     xor edx, edx
  12FE  51                       push ecx
  12FF  52                       push edx
  1300  3a5603                   cmp dl, byte ptr [esi + 3]
  1303  0f84b0020000             je 0x15b9
  1309  80bc11b900000000         cmp byte ptr [ecx + edx + 0xb9], 0
  1311  0f84a2020000             je 0x15b9
  1317  6467f60610001f           test byte ptr fs:[0x10], 0x1f
  131E  0f85f4010000             jne 0x1518
  1324  80bc11b900000002         cmp byte ptr [ecx + edx + 0xb9], 2
  132C  0f8462010000             je 0x1494
  1332  0fa3564b                 bt dword ptr [esi + 0x4b], edx
  1336  7313                     jae 0x134b
  1338  0fa35645                 bt dword ptr [esi + 0x45], edx
  133C  720d                     jb 0x134b
  133E  b028                     mov al, 0x28
  1340  6467ff164301             call dword ptr fs:[0x143]
  1346  e9cd010000               jmp 0x1518
  134B  0fa35649                 bt dword ptr [esi + 0x49], edx
  134F  0f82c3010000             jb 0x1518
  1355  b00b                     mov al, 0xb
  1357  6467ff164701             call dword ptr fs:[0x147]
  135D  7417                     je 0x1376
  135F  0fab5649                 bts dword ptr [esi + 0x49], edx
  1363  0f82af010000             jb 0x1518
  1369  b03b                     mov al, 0x3b
  136B  6467ff164301             call dword ptr fs:[0x143]
  1371  e9a2010000               jmp 0x1518
  1376  b00a                     mov al, 0xa
  1378  6467ff164701             call dword ptr fs:[0x147]
  137E  7417                     je 0x1397
  1380  0fab5649                 bts dword ptr [esi + 0x49], edx
  1384  0f828e010000             jb 0x1518
  138A  b03d                     mov al, 0x3d
  138C  6467ff164301             call dword ptr fs:[0x143]
  1392  e981010000               jmp 0x1518
  1397  b00e                     mov al, 0xe
  1399  8a5603                   mov dl, byte ptr [esi + 3]
  139C  6467ff164701             call dword ptr fs:[0x147]
  13A2  8b1424                   mov edx, dword ptr [esp]
  13A5  7538                     jne 0x13df
  13A7  b00e                     mov al, 0xe
  13A9  6467ff164701             call dword ptr fs:[0x147]
  13AF  7517                     jne 0x13c8
  13B1  0fab5635                 bts dword ptr [esi + 0x35], edx
  13B5  0f825d010000             jb 0x1518
  13BB  b052                     mov al, 0x52
  13BD  6467ff164301             call dword ptr fs:[0x143]
  13C3  e950010000               jmp 0x1518
  13C8  0fab5633                 bts dword ptr [esi + 0x33], edx
  13CC  0f8246010000             jb 0x1518
  13D2  b053                     mov al, 0x53
  13D4  6467ff164301             call dword ptr fs:[0x143]
  13DA  e939010000               jmp 0x1518
  13DF  b00d                     mov al, 0xd
  13E1  8a5603                   mov dl, byte ptr [esi + 3]
  13E4  6467ff164701             call dword ptr fs:[0x147]
  13EA  8b1424                   mov edx, dword ptr [esp]
  13ED  7538                     jne 0x1427
  13EF  b00d                     mov al, 0xd
  13F1  6467ff164701             call dword ptr fs:[0x147]
  13F7  7517                     jne 0x1410
  13F9  0fab5637                 bts dword ptr [esi + 0x37], edx
  13FD  0f8215010000             jb 0x1518
  1403  b045                     mov al, 0x45
  1405  6467ff164301             call dword ptr fs:[0x143]
  140B  e908010000               jmp 0x1518
  1410  0fab5639                 bts dword ptr [esi + 0x39], edx
  1414  0f82fe000000             jb 0x1518
  141A  b046                     mov al, 0x46
  141C  6467ff164301             call dword ptr fs:[0x143]
  1422  e9f1000000               jmp 0x1518
  1427  66837e4700               cmp word ptr [esi + 0x47], 0
  142C  0f85e6000000             jne 0x1518
  1432  b008                     mov al, 8
  1434  6467ff164701             call dword ptr fs:[0x147]
  143A  0f84d8000000             je 0x1518
  1440  b02d                     mov al, 0x2d
  1442  6467ff164301             call dword ptr fs:[0x143]
  1448  0fab5647                 bts dword ptr [esi + 0x47], edx
  144C  b002                     mov al, 2
  144E  8a26                     mov ah, byte ptr [esi]
  1450  8a5e03                   mov bl, byte ptr [esi + 3]
  1453  32ff                     xor bh, bh
  1455  6467ff164f01             call dword ptr fs:[0x14f]
  145B  0f8458010000             je 0x15b9
  1461  0fb35722                 btr dword ptr [edi + 0x22], edx
  1465  b019                     mov al, 0x19
  1467  8a26                     mov ah, byte ptr [esi]
  1469  8a5e03                   mov bl, byte ptr [esi + 3]
  146C  32ff                     xor bh, bh
  146E  6467ff164f01             call dword ptr fs:[0x14f]
  1474  0f843f010000             je 0x15b9
  147A  0fab5728                 bts dword ptr [edi + 0x28], edx
  147E  8b4704                   mov eax, dword ptr [edi + 4]
  1481  8b5f08                   mov ebx, dword ptr [edi + 8]
  1484  ba0a0a0000               mov edx, 0xa0a
  1489  6467ff166701             call dword ptr fs:[0x167]
  148F  e984000000               jmp 0x1518
  1494  0fa35649                 bt dword ptr [esi + 0x49], edx
  1498  7230                     jb 0x14ca
  149A  0fa35645                 bt dword ptr [esi + 0x45], edx
  149E  7206                     jb 0x14a6
  14A0  0fa3564b                 bt dword ptr [esi + 0x4b], edx
  14A4  720a                     jb 0x14b0
  14A6  b059                     mov al, 0x59
  14A8  6467ff164301             call dword ptr fs:[0x143]
  14AE  b059                     mov al, 0x59
  14B0  6467ff165301             call dword ptr fs:[0x153]
  14B6  7412                     je 0x14ca
  14B8  c607ff                   mov byte ptr [edi], 0xff
  14BB  b05a                     mov al, 0x5a
  14BD  6467ff164301             call dword ptr fs:[0x143]
  14C3  e8c4000000               call 0x158c
  14C8  eb4e                     jmp 0x1518
  14CA  807e193c                 cmp byte ptr [esi + 0x19], 0x3c
  14CE  7748                     ja 0x1518
  14D0  32c0                     xor al, al
  14D2  51                       push ecx
  14D3  52                       push edx
  14D4  6467ff167b01             call dword ptr fs:[0x17b]
  14DA  5a                       pop edx
  14DB  59                       pop ecx
  14DC  743a                     je 0x1518
  14DE  3a5703                   cmp dl, byte ptr [edi + 3]
  14E1  7535                     jne 0x1518
  14E3  b010                     mov al, 0x10
  14E5  8a5603                   mov dl, byte ptr [esi + 3]
  14E8  6467ff164701             call dword ptr fs:[0x147]
  14EE  8b1424                   mov edx, dword ptr [esp]
  14F1  7410                     je 0x1503
  14F3  0fab5643                 bts dword ptr [esi + 0x43], edx
  14F7  721f                     jb 0x1518
  14F9  b05f                     mov al, 0x5f
  14FB  6467ff164301             call dword ptr fs:[0x143]
  1501  eb15                     jmp 0x1518
  1503  66837e4700               cmp word ptr [esi + 0x47], 0
  1508  750e                     jne 0x1518
  150A  0fab5641                 bts dword ptr [esi + 0x41], edx
  150E  7208                     jb 0x1518
  1510  b025                     mov al, 0x25
  1512  6467ff164301             call dword ptr fs:[0x143]
  1518  b011                     mov al, 0x11
  151A  6467ff165301             call dword ptr fs:[0x153]
  1520  7418                     je 0x153a
  1522  c607ff                   mov byte ptr [edi], 0xff
  1525  0fb35633                 btr dword ptr [esi + 0x33], edx
  1529  0fb35635                 btr dword ptr [esi + 0x35], edx
  152D  0fb35637                 btr dword ptr [esi + 0x37], edx
  1531  0fb35639                 btr dword ptr [esi + 0x39], edx
  1535  e97f000000               jmp 0x15b9
  153A  b060                     mov al, 0x60
  153C  6467ff165301             call dword ptr fs:[0x153]
  1542  740a                     je 0x154e
  1544  c607ff                   mov byte ptr [edi], 0xff
  1547  e840000000               call 0x158c
  154C  eb6b                     jmp 0x15b9
  154E  b026                     mov al, 0x26
  1550  6467ff165301             call dword ptr fs:[0x153]
  1556  740d                     je 0x1565
  1558  c607ff                   mov byte ptr [edi], 0xff
  155B  e82c000000               call 0x158c
  1560  e9e3feffff               jmp 0x1448
  1565  b054                     mov al, 0x54
  1567  6467ff165301             call dword ptr fs:[0x153]
  156D  7409                     je 0x1578
  156F  c607ff                   mov byte ptr [edi], 0xff
  1572  0fab5645                 bts dword ptr [esi + 0x45], edx
  1576  eb41                     jmp 0x15b9
  1578  b05a                     mov al, 0x5a
  157A  6467ff165301             call dword ptr fs:[0x153]
  1580  7437                     je 0x15b9
  1582  c607ff                   mov byte ptr [edi], 0xff
  1585  e802000000               call 0x158c
  158A  eb2d                     jmp 0x15b9
  158C  0fa35645                 bt dword ptr [esi + 0x45], edx
  1590  721a                     jb 0x15ac
  1592  0fb3564b                 btr dword ptr [esi + 0x4b], edx
  1596  7314                     jae 0x15ac
  1598  b05d                     mov al, 0x5d
  159A  6467ff164301             call dword ptr fs:[0x143]
  15A0  8ac2                     mov al, dl
  15A2  51                       push ecx
  15A3  52                       push edx
  15A4  6467ff166f01             call dword ptr fs:[0x16f]
  15AA  5a                       pop edx
  15AB  59                       pop ecx
  15AC  0fb35633                 btr dword ptr [esi + 0x33], edx
  15B0  0fb35639                 btr dword ptr [esi + 0x39], edx
  15B4  c6461978                 mov byte ptr [esi + 0x19], 0x78
  15B8  c3                       ret 
  15B9  5a                       pop edx
  15BA  59                       pop ecx
  15BB  42                       inc edx
  15BC  8d4201                   lea eax, [edx + 1]
  15BF  64673a064201             cmp al, byte ptr fs:[0x142]
  15C5  0f8533fdffff             jne 0x12fe
  15CB  6467f6061000ff           test byte ptr fs:[0x10], 0xff
  15D2  754e                     jne 0x1622
  15D4  66c7464b0000             mov word ptr [esi + 0x4b], 0
  15DA  6467ff166d00             call dword ptr fs:[0x6d]
  15E0  56                       push esi
  15E1  51                       push ecx
  15E2  6467ff166301             call dword ptr fs:[0x163]
  15E8  59                       pop ecx
  15E9  8bf7                     mov esi, edi
  15EB  eb2e                     jmp 0x161b
  15ED  6467ff167100             call dword ptr fs:[0x71]
  15F3  f7424008000000           test dword ptr [edx + 0x40], 8
  15FA  741c                     je 0x1618
  15FC  f7424020000000           test dword ptr [edx + 0x40], 0x20
  1603  7513                     jne 0x1618
  1605  8a4246                   mov al, byte ptr [edx + 0x46]
  1608  384719                   cmp byte ptr [edi + 0x19], al
  160B  7e0b                     jle 0x1618
  160D  0fb64703                 movzx eax, byte ptr [edi + 3]
  1611  8b1c24                   mov ebx, dword ptr [esp]
  1614  0fab434b                 bts dword ptr [ebx + 0x4b], eax
  1618  83c604                   add esi, 4
  161B  8b3e                     mov edi, dword ptr [esi]
  161D  85ff                     test edi, edi
  161F  75cc                     jne 0x15ed
  1621  5e                       pop esi
  1622  6467ff16dd00             call dword ptr fs:[0xdd]
  1628  6467ff16e100             call dword ptr fs:[0xe1]
  162E  8800                     mov byte ptr [eax], al
  1630  0000                     add byte ptr [eax], al
  1632  820000                   add byte ptr [eax], 0
  1635  008e00000094             add byte ptr [esi - 0x6c000000], cl

; ==== 1636: FS:E1 relative action table [ported] (cx-c60-1636) (starts inside the previous instruction: the linear sweep is misaligned here)
  163B  0000                     add byte ptr [eax], al
  163D  007f00                   add byte ptr [edi], bh
  1640  0000                     add byte ptr [eax], al
  1642  7f00                     jg 0x1644
  1644  0000                     add byte ptr [eax], al

; ==== 1646: Continuation of a hermit's update after the FS:E1 table: dropped items, vanishing request [ported] (army03-cloak-hermits-1646)
  1646  807e1900                 cmp byte ptr [esi + 0x19], 0
  164A  7f17                     jg 0x1663
  164C  8b4608                   mov eax, dword ptr [esi + 8]
  164F  8b4e04                   mov ecx, dword ptr [esi + 4]
  1652  c1e805                   shr eax, 5
  1655  c1e905                   shr ecx, 5
  1658  8ae8                     mov ch, al
  165A  8a6603                   mov ah, byte ptr [esi + 3]
  165D  6467ff169701             call dword ptr fs:[0x197]
  1663  807e3200                 cmp byte ptr [esi + 0x32], 0
  1667  751d                     jne 0x1686
  1669  807e310a                 cmp byte ptr [esi + 0x31], 0xa
  166D  7206                     jb 0x1675
  166F  807e193c                 cmp byte ptr [esi + 0x19], 0x3c
  1673  722a                     jb 0x169f
  1675  f6462e7f                 test byte ptr [esi + 0x2e], 0x7f
  1679  7534                     jne 0x16af
  167B  fe4631                   inc byte ptr [esi + 0x31]
  167E  792f                     jns 0x16af
  1680  c646317f                 mov byte ptr [esi + 0x31], 0x7f
  1684  eb29                     jmp 0x16af
  1686  c6462000                 mov byte ptr [esi + 0x20], 0
  168A  f6462e7f                 test byte ptr [esi + 0x2e], 0x7f
  168E  751f                     jne 0x16af
  1690  807e195a                 cmp byte ptr [esi + 0x19], 0x5a
  1694  7709                     ja 0x169f
  1696  fe4e31                   dec byte ptr [esi + 0x31]
  1699  7914                     jns 0x16af
  169B  c6463100                 mov byte ptr [esi + 0x31], 0
  169F  8a4614                   mov al, byte ptr [esi + 0x14]
  16A2  2407                     and al, 7
  16A4  3c03                     cmp al, 3
  16A6  7407                     je 0x16af
  16A8  0c58                     or al, 0x58
  16AA  884614                   mov byte ptr [esi + 0x14], al
  16AD  32c0                     xor al, al
  16AF  c3                       ret 

; ==== 16B0: WRK unit step and action service bridges [ported] (cx-c60-16b0)
  16B0  6467ff26e900             jmp dword ptr fs:[0xe9]
  16B6  6467ff26ed00             jmp dword ptr fs:[0xed]
  16BC  6467ff26f100             jmp dword ptr fs:[0xf1]
  16C2  6467ff260501             jmp dword ptr fs:[0x105]

; ==== 16C8: Quest script of the hermit Miron (template 16): answers every update, grudge timer, threats, a phantom at a free spot once in 256 updates [ported] (army03-miron-16c8)
  16C8  84e4                     test ah, ah
  16CA  7416                     je 0x16e2
  16CC  80fc01                   cmp ah, 1
  16CF  7437                     je 0x1708
  16D1  80fc02                   cmp ah, 2
  16D4  7401                     je 0x16d7
  16D6  c3                       ret 
  16D7  b031                     mov al, 0x31
  16D9  b490                     mov ah, 0x90
  16DB  6467ff161101             call dword ptr fs:[0x111]
  16E1  c3                       ret 
  16E2  c64720ff                 mov byte ptr [edi + 0x20], 0xff
  16E6  c647317f                 mov byte ptr [edi + 0x31], 0x7f
  16EA  c6473200                 mov byte ptr [edi + 0x32], 0
  16EE  c6470f0f                 mov byte ptr [edi + 0xf], 0xf
  16F2  8bf7                     mov esi, edi
  16F4  8ac3                     mov al, bl
  16F6  6467ff164d00             call dword ptr fs:[0x4d]
  16FC  8bfe                     mov edi, esi
  16FE  6467ff160901             call dword ptr fs:[0x109]
  1704  88472e                   mov byte ptr [edi + 0x2e], al
  1707  c3                       ret 
  1708  66836617e7               and word ptr [esi + 0x17], 0xffe7
  170D  f6461480                 test byte ptr [esi + 0x14], 0x80
  1711  740a                     je 0x171d
  1713  8066147f                 and byte ptr [esi + 0x14], 0x7f
  1717  6467ff161d00             call dword ptr fs:[0x1d]
  171D  807e1900                 cmp byte ptr [esi + 0x19], 0
  1721  0f8ed5020000             jle 0x19fc
  1727  6467ff166d00             call dword ptr fs:[0x6d]
  172D  33d2                     xor edx, edx
  172F  51                       push ecx
  1730  52                       push edx
  1731  3a5603                   cmp dl, byte ptr [esi + 3]
  1734  0f8446020000             je 0x1980
  173A  80bc11b900000000         cmp byte ptr [ecx + edx + 0xb9], 0
  1742  0f8438020000             je 0x1980
  1748  b050                     mov al, 0x50
  174A  6467ff165301             call dword ptr fs:[0x153]
  1750  0f848e000000             je 0x17e4
  1756  c607ff                   mov byte ptr [edi], 0xff
  1759  0fab5647                 bts dword ptr [esi + 0x47], edx
  175D  b701                     mov bh, 1
  175F  b004                     mov al, 4
  1761  8a26                     mov ah, byte ptr [esi]
  1763  8a5e03                   mov bl, byte ptr [esi + 3]
  1766  53                       push ebx
  1767  6467ff164f01             call dword ptr fs:[0x14f]
  176D  5b                       pop ebx
  176E  0f84b3000000             je 0x1827
  1774  0fb35722                 btr dword ptr [edi + 0x22], edx
  1778  fecf                     dec bh
  177A  79e3                     jns 0x175f
  177C  b097                     mov al, 0x97
  177E  57                       push edi
  177F  6467ff164301             call dword ptr fs:[0x143]
  1785  5f                       pop edi
  1786  8b4704                   mov eax, dword ptr [edi + 4]
  1789  8b5f08                   mov ebx, dword ptr [edi + 8]
  178C  ba0a0a0000               mov edx, 0xa0a
  1791  6467ff166701             call dword ptr fs:[0x167]
  1797  32c0                     xor al, al
  1799  8a6603                   mov ah, byte ptr [esi + 3]
  179C  b301                     mov bl, 1
  179E  32ff                     xor bh, bh
  17A0  33c9                     xor ecx, ecx
  17A2  33d2                     xor edx, edx
  17A4  6467ff164500             call dword ptr fs:[0x45]
  17AA  0f85d0010000             jne 0x1980
  17B0  c6472204                 mov byte ptr [edi + 0x22], 4
  17B4  c6472501                 mov byte ptr [edi + 0x25], 1
  17B8  8a06                     mov al, byte ptr [esi]
  17BA  884723                   mov byte ptr [edi + 0x23], al
  17BD  8a4603                   mov al, byte ptr [esi + 3]
  17C0  884724                   mov byte ptr [edi + 0x24], al
  17C3  8b0424                   mov eax, dword ptr [esp]
  17C6  884726                   mov byte ptr [edi + 0x26], al
  17C9  56                       push esi
  17CA  8bf7                     mov esi, edi
  17CC  33c0                     xor eax, eax
  17CE  33db                     xor ebx, ebx
  17D0  b901010000               mov ecx, 0x101
  17D5  6467ff168f01             call dword ptr fs:[0x18f]
  17DB  6467ff161500             call dword ptr fs:[0x15]
  17E1  5e                       pop esi
  17E2  eb43                     jmp 0x1827
  17E4  b074                     mov al, 0x74
  17E6  6467ff165301             call dword ptr fs:[0x153]
  17EC  7411                     je 0x17ff
  17EE  c607ff                   mov byte ptr [edi], 0xff
  17F1  0fab5649                 bts dword ptr [esi + 0x49], edx
  17F5  b076                     mov al, 0x76
  17F7  6467ff164301             call dword ptr fs:[0x143]
  17FD  eb28                     jmp 0x1827
  17FF  b065                     mov al, 0x65
  1801  6467ff165301             call dword ptr fs:[0x153]
  1807  750a                     jne 0x1813
  1809  b06b                     mov al, 0x6b
  180B  6467ff165301             call dword ptr fs:[0x153]
  1811  7414                     je 0x1827
  1813  c607ff                   mov byte ptr [edi], 0xff
  1816  0fab5645                 bts dword ptr [esi + 0x45], edx
  181A  6467a17f01               mov eax, dword ptr fs:[0x17f]
  181F  0510270000               add eax, 0x2710
  1824  89464d                   mov dword ptr [esi + 0x4d], eax
  1827  6467f60610001f           test byte ptr fs:[0x10], 0x1f
  182E  0f854c010000             jne 0x1980
  1834  5a                       pop edx
  1835  59                       pop ecx
  1836  51                       push ecx
  1837  52                       push edx
  1838  80bc11b900000002         cmp byte ptr [ecx + edx + 0xb9], 2
  1840  0f85fe000000             jne 0x1944
  1846  b009                     mov al, 9
  1848  8a5603                   mov dl, byte ptr [esi + 3]
  184B  6467ff164701             call dword ptr fs:[0x147]
  1851  8b1424                   mov edx, dword ptr [esp]
  1854  7537                     jne 0x188d
  1856  b009                     mov al, 9
  1858  6467ff164701             call dword ptr fs:[0x147]
  185E  751d                     jne 0x187d
  1860  b059                     mov al, 0x59
  1862  6467ff165301             call dword ptr fs:[0x153]
  1868  746a                     je 0x18d4
  186A  0fab5633                 bts dword ptr [esi + 0x33], edx
  186E  7264                     jb 0x18d4
  1870  c607ff                   mov byte ptr [edi], 0xff
  1873  b064                     mov al, 0x64
  1875  6467ff164301             call dword ptr fs:[0x143]
  187B  eb57                     jmp 0x18d4
  187D  0fab563f                 bts dword ptr [esi + 0x3f], edx
  1881  7251                     jb 0x18d4
  1883  b067                     mov al, 0x67
  1885  6467ff164301             call dword ptr fs:[0x143]
  188B  eb47                     jmp 0x18d4
  188D  b00b                     mov al, 0xb
  188F  8a5603                   mov dl, byte ptr [esi + 3]
  1892  6467ff164701             call dword ptr fs:[0x147]
  1898  8b1424                   mov edx, dword ptr [esp]
  189B  7537                     jne 0x18d4
  189D  b00b                     mov al, 0xb
  189F  6467ff164701             call dword ptr fs:[0x147]
  18A5  751d                     jne 0x18c4
  18A7  b059                     mov al, 0x59
  18A9  6467ff165301             call dword ptr fs:[0x153]
  18AF  7423                     je 0x18d4
  18B1  0fab5635                 bts dword ptr [esi + 0x35], edx
  18B5  721d                     jb 0x18d4
  18B7  c607ff                   mov byte ptr [edi], 0xff
  18BA  b06a                     mov al, 0x6a
  18BC  6467ff164301             call dword ptr fs:[0x143]
  18C2  eb10                     jmp 0x18d4
  18C4  0fab5641                 bts dword ptr [esi + 0x41], edx
  18C8  720a                     jb 0x18d4
  18CA  b06d                     mov al, 0x6d
  18CC  6467ff164301             call dword ptr fs:[0x143]
  18D2  eb00                     jmp 0x18d4
  18D4  807e193c                 cmp byte ptr [esi + 0x19], 0x3c
  18D8  0f87a2000000             ja 0x1980
  18DE  32c0                     xor al, al
  18E0  51                       push ecx
  18E1  52                       push edx
  18E2  6467ff167b01             call dword ptr fs:[0x17b]
  18E8  5a                       pop edx
  18E9  59                       pop ecx
  18EA  0f8490000000             je 0x1980
  18F0  3a5703                   cmp dl, byte ptr [edi + 3]
  18F3  0f8587000000             jne 0x1980
  18F9  0fab5637                 bts dword ptr [esi + 0x37], edx
  18FD  721b                     jb 0x191a
  18FF  b092                     mov al, 0x92
  1901  6467ff164301             call dword ptr fs:[0x143]
  1907  c6461978                 mov byte ptr [esi + 0x19], 0x78
  190B  6467a17f01               mov eax, dword ptr fs:[0x17f]
  1910  05b80b0000               add eax, 0xbb8
  1915  89464d                   mov dword ptr [esi + 0x4d], eax
  1918  eb66                     jmp 0x1980
  191A  0fab5639                 bts dword ptr [esi + 0x39], edx
  191E  7204                     jb 0x1924
  1920  b070                     mov al, 0x70
  1922  ebdd                     jmp 0x1901
  1924  0fa35647                 bt dword ptr [esi + 0x47], edx
  1928  720a                     jb 0x1934
  192A  0fab563b                 bts dword ptr [esi + 0x3b], edx
  192E  7204                     jb 0x1934
  1930  b04f                     mov al, 0x4f
  1932  ebcd                     jmp 0x1901
  1934  0fa35649                 bt dword ptr [esi + 0x49], edx
  1938  7246                     jb 0x1980
  193A  0fab563d                 bts dword ptr [esi + 0x3d], edx
  193E  7240                     jb 0x1980
  1940  b073                     mov al, 0x73
  1942  ebbd                     jmp 0x1901
  1944  0fb3563f                 btr dword ptr [esi + 0x3f], edx
  1948  0fb35641                 btr dword ptr [esi + 0x41], edx
  194C  0fb35637                 btr dword ptr [esi + 0x37], edx
  1950  0fb3563b                 btr dword ptr [esi + 0x3b], edx
  1954  0fb3563d                 btr dword ptr [esi + 0x3d], edx
  1958  807e1978                 cmp byte ptr [esi + 0x19], 0x78
  195C  7222                     jb 0x1980
  195E  6467a17f01               mov eax, dword ptr fs:[0x17f]
  1963  3b464d                   cmp eax, dword ptr [esi + 0x4d]
  1966  7218                     jb 0x1980
  1968  0fb35645                 btr dword ptr [esi + 0x45], edx
  196C  730a                     jae 0x1978
  196E  b077                     mov al, 0x77
  1970  6467ff164301             call dword ptr fs:[0x143]
  1976  eb08                     jmp 0x1980
  1978  b078                     mov al, 0x78
  197A  6467ff164301             call dword ptr fs:[0x143]
  1980  5a                       pop edx
  1981  59                       pop ecx
  1982  42                       inc edx
  1983  8d4201                   lea eax, [edx + 1]
  1986  64673a064201             cmp al, byte ptr fs:[0x142]
  198C  0f859dfdffff             jne 0x172f
  1992  6467f6061000ff           test byte ptr fs:[0x10], 0xff
  1999  7561                     jne 0x19fc
  199B  64678b1e0400             mov ebx, dword ptr fs:[4]
  19A1  c1eb05                   shr ebx, 5
  19A4  6467ff160901             call dword ptr fs:[0x109]
  19AA  f6e3                     mul bl
  19AC  0fb6cc                   movzx ecx, ah
  19AF  c1e105                   shl ecx, 5
  19B2  64678b1e0000             mov ebx, dword ptr fs:[0]
  19B8  c1eb05                   shr ebx, 5
  19BB  6467ff160d01             call dword ptr fs:[0x10d]
  19C1  f6e3                     mul bl
  19C3  0fb6d4                   movzx edx, ah
  19C6  c1e205                   shl edx, 5
  19C9  b003                     mov al, 3
  19CB  8a26                     mov ah, byte ptr [esi]
  19CD  b301                     mov bl, 1
  19CF  6467ff168701             call dword ptr fs:[0x187]
  19D5  7525                     jne 0x19fc
  19D7  8a06                     mov al, byte ptr [esi]
  19D9  8a6603                   mov ah, byte ptr [esi + 3]
  19DC  bb03010000               mov ebx, 0x103
  19E1  6a04                     push 4
  19E3  6467ff164500             call dword ptr fs:[0x45]
  19E9  58                       pop eax
  19EA  56                       push esi
  19EB  8bf7                     mov esi, edi
  19ED  8bc6                     mov eax, esi
  19EF  64672b060800             sub eax, dword ptr fs:[8]
  19F5  6467ff169b01             call dword ptr fs:[0x19b]
  19FB  5e                       pop esi
  19FC  6467ff16dd00             call dword ptr fs:[0xdd]
  1A02  6467ff16e100             call dword ptr fs:[0xe1]

; ==== 1A08: FS:E1 relative action table [ported] (cx-c60-1a08)
  1A08  54                       push esp
  1A09  0000                     add byte ptr [eax], al
  1A0B  004e00                   add byte ptr [esi], cl
  1A0E  0000                     add byte ptr [eax], al
  1A10  5a                       pop edx
  1A11  0000                     add byte ptr [eax], al
  1A13  006000                   add byte ptr [eax], ah
  1A16  0000                     add byte ptr [eax], al
  1A18  4b                       dec ebx
  1A19  0000                     add byte ptr [eax], al
  1A1B  004b00                   add byte ptr [ebx], cl
  1A1E  0000                     add byte ptr [eax], al

; ==== 1A20: Continuation of a hermit's update after the FS:E1 table: dropped items, vanishing request [ported] (army03-cloak-hermits-1a20)
  1A20  807e1900                 cmp byte ptr [esi + 0x19], 0
  1A24  7f17                     jg 0x1a3d
  1A26  8b4608                   mov eax, dword ptr [esi + 8]
  1A29  8b4e04                   mov ecx, dword ptr [esi + 4]
  1A2C  c1e805                   shr eax, 5
  1A2F  c1e905                   shr ecx, 5
  1A32  8ae8                     mov ch, al
  1A34  8a6603                   mov ah, byte ptr [esi + 3]
  1A37  6467ff169701             call dword ptr fs:[0x197]
  1A3D  66f746170100             test word ptr [esi + 0x17], 1
  1A43  7410                     je 0x1a55
  1A45  8a4614                   mov al, byte ptr [esi + 0x14]
  1A48  2407                     and al, 7
  1A4A  3c03                     cmp al, 3
  1A4C  7407                     je 0x1a55
  1A4E  0c58                     or al, 0x58
  1A50  884614                   mov byte ptr [esi + 0x14], al
  1A53  32c0                     xor al, al
  1A55  c3                       ret 

; ==== 1A56: WRK unit step and action service bridges [ported] (cx-c60-1a56)
  1A56  6467ff26e900             jmp dword ptr fs:[0xe9]
  1A5C  6467ff26ed00             jmp dword ptr fs:[0xed]
  1A62  6467ff26f100             jmp dword ptr fs:[0xf1]
  1A68  6467ff268301             jmp dword ptr fs:[0x183]

; ==== 1A6E: Script of the hermit Magus (template 17) [ported] (army03-magus-1a6e)
  1A6E  84e4                     test ah, ah
  1A70  7416                     je 0x1a88
  1A72  80fc01                   cmp ah, 1
  1A75  7437                     je 0x1aae
  1A77  80fc02                   cmp ah, 2
  1A7A  7401                     je 0x1a7d
  1A7C  c3                       ret 
  1A7D  b031                     mov al, 0x31
  1A7F  b490                     mov ah, 0x90
  1A81  6467ff161101             call dword ptr fs:[0x111]
  1A87  c3                       ret 
  1A88  c64720ff                 mov byte ptr [edi + 0x20], 0xff
  1A8C  c647317f                 mov byte ptr [edi + 0x31], 0x7f
  1A90  c6473200                 mov byte ptr [edi + 0x32], 0
  1A94  c6470f0f                 mov byte ptr [edi + 0xf], 0xf
  1A98  8bf7                     mov esi, edi
  1A9A  8ac3                     mov al, bl
  1A9C  6467ff164d00             call dword ptr fs:[0x4d]
  1AA2  8bfe                     mov edi, esi
  1AA4  6467ff160901             call dword ptr fs:[0x109]
  1AAA  88472e                   mov byte ptr [edi + 0x2e], al
  1AAD  c3                       ret 
  1AAE  66836617e7               and word ptr [esi + 0x17], 0xffe7
  1AB3  f6461480                 test byte ptr [esi + 0x14], 0x80
  1AB7  740a                     je 0x1ac3
  1AB9  8066147f                 and byte ptr [esi + 0x14], 0x7f
  1ABD  6467ff161d00             call dword ptr fs:[0x1d]
  1AC3  807e1900                 cmp byte ptr [esi + 0x19], 0
  1AC7  0f8eff010000             jle 0x1ccc
  1ACD  6467ff166d00             call dword ptr fs:[0x6d]
  1AD3  33d2                     xor edx, edx
  1AD5  51                       push ecx
  1AD6  52                       push edx
  1AD7  3a5603                   cmp dl, byte ptr [esi + 3]
  1ADA  0f848a010000             je 0x1c6a
  1AE0  80bc11b900000000         cmp byte ptr [ecx + edx + 0xb9], 0
  1AE8  0f847c010000             je 0x1c6a
  1AEE  6467f60610001f           test byte ptr fs:[0x10], 0x1f
  1AF5  0f85b2000000             jne 0x1bad
  1AFB  0fa3564b                 bt dword ptr [esi + 0x4b], edx
  1AFF  722e                     jb 0x1b2f
  1B01  80bc11b900000002         cmp byte ptr [ecx + edx + 0xb9], 2
  1B09  7554                     jne 0x1b5f
  1B0B  b059                     mov al, 0x59
  1B0D  6467ff165301             call dword ptr fs:[0x153]
  1B13  7410                     je 0x1b25
  1B15  c607ff                   mov byte ptr [edi], 0xff
  1B18  b05a                     mov al, 0x5a
  1B1A  6467ff164301             call dword ptr fs:[0x143]
  1B20  e988000000               jmp 0x1bad
  1B25  b059                     mov al, 0x59
  1B27  6467ff164301             call dword ptr fs:[0x143]
  1B2D  eb30                     jmp 0x1b5f
  1B2F  6467ff168b01             call dword ptr fs:[0x18b]
  1B35  3c05                     cmp al, 5
  1B37  7314                     jae 0x1b4d
  1B39  80bc11b900000002         cmp byte ptr [ecx + edx + 0xb9], 2
  1B41  741c                     je 0x1b5f
  1B43  b079                     mov al, 0x79
  1B45  6467ff164301             call dword ptr fs:[0x143]
  1B4B  eb12                     jmp 0x1b5f
  1B4D  b059                     mov al, 0x59
  1B4F  52                       push edx
  1B50  8a5603                   mov dl, byte ptr [esi + 3]
  1B53  6467ff165301             call dword ptr fs:[0x153]
  1B59  5a                       pop edx
  1B5A  7403                     je 0x1b5f
  1B5C  c607ff                   mov byte ptr [edi], 0xff
  1B5F  b014                     mov al, 0x14
  1B61  8a5603                   mov dl, byte ptr [esi + 3]
  1B64  6467ff164701             call dword ptr fs:[0x147]
  1B6A  8b1424                   mov edx, dword ptr [esp]
  1B6D  753e                     jne 0x1bad
  1B6F  b014                     mov al, 0x14
  1B71  6467ff164701             call dword ptr fs:[0x147]
  1B77  7526                     jne 0x1b9f
  1B79  0fa3564b                 bt dword ptr [esi + 0x4b], edx
  1B7D  732e                     jae 0x1bad
  1B7F  0fab5633                 bts dword ptr [esi + 0x33], edx
  1B83  7228                     jb 0x1bad
  1B85  0fab5637                 bts dword ptr [esi + 0x37], edx
  1B89  7222                     jb 0x1bad
  1B8B  6467ff168b01             call dword ptr fs:[0x18b]
  1B91  3c07                     cmp al, 7
  1B93  7218                     jb 0x1bad
  1B95  b07a                     mov al, 0x7a
  1B97  6467ff164301             call dword ptr fs:[0x143]
  1B9D  eb0e                     jmp 0x1bad
  1B9F  0fab5635                 bts dword ptr [esi + 0x35], edx
  1BA3  7208                     jb 0x1bad
  1BA5  b080                     mov al, 0x80
  1BA7  6467ff164301             call dword ptr fs:[0x143]
  1BAD  b07b                     mov al, 0x7b
  1BAF  6467ff165301             call dword ptr fs:[0x153]
  1BB5  740c                     je 0x1bc3
  1BB7  c607ff                   mov byte ptr [edi], 0xff
  1BBA  0fab5637                 bts dword ptr [esi + 0x37], edx
  1BBE  e9a7000000               jmp 0x1c6a
  1BC3  b081                     mov al, 0x81
  1BC5  6467ff165301             call dword ptr fs:[0x153]
  1BCB  0f8482000000             je 0x1c53
  1BD1  c607ff                   mov byte ptr [edi], 0xff
  1BD4  b094                     mov al, 0x94
  1BD6  6467ff164301             call dword ptr fs:[0x143]
  1BDC  32c0                     xor al, al
  1BDE  8a6603                   mov ah, byte ptr [esi + 3]
  1BE1  b301                     mov bl, 1
  1BE3  32ff                     xor bh, bh
  1BE5  33c9                     xor ecx, ecx
  1BE7  33d2                     xor edx, edx
  1BE9  6467ff164500             call dword ptr fs:[0x45]
  1BEF  7579                     jne 0x1c6a
  1BF1  c6472205                 mov byte ptr [edi + 0x22], 5
  1BF5  c6472503                 mov byte ptr [edi + 0x25], 3
  1BF9  8a06                     mov al, byte ptr [esi]
  1BFB  884723                   mov byte ptr [edi + 0x23], al
  1BFE  8a4603                   mov al, byte ptr [esi + 3]
  1C01  884724                   mov byte ptr [edi + 0x24], al
  1C04  8b0424                   mov eax, dword ptr [esp]
  1C07  884726                   mov byte ptr [edi + 0x26], al
  1C0A  56                       push esi
  1C0B  8bf7                     mov esi, edi
  1C0D  33c0                     xor eax, eax
  1C0F  33db                     xor ebx, ebx
  1C11  b902000000               mov ecx, 2
  1C16  6467ff168f01             call dword ptr fs:[0x18f]
  1C1C  6467ff161500             call dword ptr fs:[0x15]
  1C22  5e                       pop esi
  1C23  32c0                     xor al, al
  1C25  8a6603                   mov ah, byte ptr [esi + 3]
  1C28  b317                     mov bl, 0x17
  1C2A  32ff                     xor bh, bh
  1C2C  33c9                     xor ecx, ecx
  1C2E  33d2                     xor edx, edx
  1C30  6467ff164500             call dword ptr fs:[0x45]
  1C36  7532                     jne 0x1c6a
  1C38  56                       push esi
  1C39  8bf7                     mov esi, edi
  1C3B  33c0                     xor eax, eax
  1C3D  33db                     xor ebx, ebx
  1C3F  b902000000               mov ecx, 2
  1C44  6467ff168f01             call dword ptr fs:[0x18f]
  1C4A  6467ff161500             call dword ptr fs:[0x15]
  1C50  5e                       pop esi
  1C51  eb17                     jmp 0x1c6a
  1C53  b05a                     mov al, 0x5a
  1C55  6467ff165301             call dword ptr fs:[0x153]
  1C5B  740d                     je 0x1c6a
  1C5D  c607ff                   mov byte ptr [edi], 0xff
  1C60  0fb35633                 btr dword ptr [esi + 0x33], edx
  1C64  0fb35635                 btr dword ptr [esi + 0x35], edx
  1C68  eb00                     jmp 0x1c6a
  1C6A  5a                       pop edx
  1C6B  59                       pop ecx
  1C6C  42                       inc edx
  1C6D  8d4201                   lea eax, [edx + 1]
  1C70  64673a064201             cmp al, byte ptr fs:[0x142]
  1C76  0f8559feffff             jne 0x1ad5
  1C7C  6467f6061000ff           test byte ptr fs:[0x10], 0xff
  1C83  7547                     jne 0x1ccc
  1C85  66c7464b0000             mov word ptr [esi + 0x4b], 0
  1C8B  6467ff166d00             call dword ptr fs:[0x6d]
  1C91  56                       push esi
  1C92  51                       push ecx
  1C93  6467ff166301             call dword ptr fs:[0x163]
  1C99  59                       pop ecx
  1C9A  8bf7                     mov esi, edi
  1C9C  eb27                     jmp 0x1cc5
  1C9E  6467ff167100             call dword ptr fs:[0x71]
  1CA4  8a4246                   mov al, byte ptr [edx + 0x46]
  1CA7  384719                   cmp byte ptr [edi + 0x19], al
  1CAA  7e16                     jle 0x1cc2
  1CAC  8b4240                   mov eax, dword ptr [edx + 0x40]
  1CAF  83e028                   and eax, 0x28
  1CB2  83f828                   cmp eax, 0x28
  1CB5  740b                     je 0x1cc2
  1CB7  0fb64703                 movzx eax, byte ptr [edi + 3]
  1CBB  8b1c24                   mov ebx, dword ptr [esp]
  1CBE  0fab434b                 bts dword ptr [ebx + 0x4b], eax
  1CC2  83c604                   add esi, 4
  1CC5  8b3e                     mov edi, dword ptr [esi]
  1CC7  85ff                     test edi, edi
  1CC9  75d3                     jne 0x1c9e
  1CCB  5e                       pop esi
  1CCC  6467ff16dd00             call dword ptr fs:[0xdd]
  1CD2  6467ff16e100             call dword ptr fs:[0xe1]

; ==== 1CD8: FS:E1 relative action table [ported] (cx-c60-1cd8)
  1CD8  8800                     mov byte ptr [eax], al
  1CDA  0000                     add byte ptr [eax], al
  1CDC  820000                   add byte ptr [eax], 0
  1CDF  008e00000094             add byte ptr [esi - 0x6c000000], cl
  1CE5  0000                     add byte ptr [eax], al
  1CE7  007f00                   add byte ptr [edi], bh
  1CEA  0000                     add byte ptr [eax], al
  1CEC  7f00                     jg 0x1cee
  1CEE  0000                     add byte ptr [eax], al

; ==== 1CF0: Continuation of a hermit's update after the FS:E1 table: dropped items, vanishing request [ported] (army03-cloak-hermits-1cf0)
  1CF0  807e1900                 cmp byte ptr [esi + 0x19], 0
  1CF4  7f17                     jg 0x1d0d
  1CF6  8b4608                   mov eax, dword ptr [esi + 8]
  1CF9  8b4e04                   mov ecx, dword ptr [esi + 4]
  1CFC  c1e805                   shr eax, 5
  1CFF  c1e905                   shr ecx, 5
  1D02  8ae8                     mov ch, al
  1D04  8a6603                   mov ah, byte ptr [esi + 3]
  1D07  6467ff169701             call dword ptr fs:[0x197]
  1D0D  807e3200                 cmp byte ptr [esi + 0x32], 0
  1D11  751d                     jne 0x1d30
  1D13  807e310a                 cmp byte ptr [esi + 0x31], 0xa
  1D17  7206                     jb 0x1d1f
  1D19  807e193c                 cmp byte ptr [esi + 0x19], 0x3c
  1D1D  722a                     jb 0x1d49
  1D1F  f6462e1f                 test byte ptr [esi + 0x2e], 0x1f
  1D23  7534                     jne 0x1d59
  1D25  fe4631                   inc byte ptr [esi + 0x31]
  1D28  792f                     jns 0x1d59
  1D2A  c646317f                 mov byte ptr [esi + 0x31], 0x7f
  1D2E  eb29                     jmp 0x1d59
  1D30  c6462000                 mov byte ptr [esi + 0x20], 0
  1D34  f6462e1f                 test byte ptr [esi + 0x2e], 0x1f
  1D38  751f                     jne 0x1d59
  1D3A  807e195a                 cmp byte ptr [esi + 0x19], 0x5a
  1D3E  7709                     ja 0x1d49
  1D40  fe4e31                   dec byte ptr [esi + 0x31]
  1D43  7914                     jns 0x1d59
  1D45  c6463100                 mov byte ptr [esi + 0x31], 0
  1D49  8a4614                   mov al, byte ptr [esi + 0x14]
  1D4C  2407                     and al, 7
  1D4E  3c03                     cmp al, 3
  1D50  7407                     je 0x1d59
  1D52  0c58                     or al, 0x58
  1D54  884614                   mov byte ptr [esi + 0x14], al
  1D57  32c0                     xor al, al
  1D59  c3                       ret 

; ==== 1D5A: WRK unit step and action service bridges [ported] (cx-c60-1d5a)
  1D5A  6467ff26e900             jmp dword ptr fs:[0xe9]
  1D60  6467ff26ed00             jmp dword ptr fs:[0xed]
  1D66  6467ff26f100             jmp dword ptr fs:[0xf1]
  1D6C  6467ff260501             jmp dword ptr fs:[0x105]

; ==== 1D72: Script of the hermit Kevin (template 18) [ported] (army03-kevin-1d72)
  1D72  84e4                     test ah, ah
  1D74  7416                     je 0x1d8c
  1D76  80fc01                   cmp ah, 1
  1D79  7437                     je 0x1db2
  1D7B  80fc02                   cmp ah, 2
  1D7E  7401                     je 0x1d81
  1D80  c3                       ret 
  1D81  b031                     mov al, 0x31
  1D83  b490                     mov ah, 0x90
  1D85  6467ff161101             call dword ptr fs:[0x111]
  1D8B  c3                       ret 
  1D8C  c64720ff                 mov byte ptr [edi + 0x20], 0xff
  1D90  c647317f                 mov byte ptr [edi + 0x31], 0x7f
  1D94  c6473200                 mov byte ptr [edi + 0x32], 0
  1D98  c6470f0f                 mov byte ptr [edi + 0xf], 0xf
  1D9C  8bf7                     mov esi, edi
  1D9E  8ac3                     mov al, bl
  1DA0  6467ff164d00             call dword ptr fs:[0x4d]
  1DA6  8bfe                     mov edi, esi
  1DA8  6467ff160901             call dword ptr fs:[0x109]
  1DAE  88472e                   mov byte ptr [edi + 0x2e], al
  1DB1  c3                       ret 
  1DB2  66836617e7               and word ptr [esi + 0x17], 0xffe7
  1DB7  f6461480                 test byte ptr [esi + 0x14], 0x80
  1DBB  740a                     je 0x1dc7
  1DBD  8066147f                 and byte ptr [esi + 0x14], 0x7f
  1DC1  6467ff161d00             call dword ptr fs:[0x1d]
  1DC7  807e1900                 cmp byte ptr [esi + 0x19], 0
  1DCB  0f8ef6000000             jle 0x1ec7
  1DD1  6467ff166d00             call dword ptr fs:[0x6d]
  1DD7  33d2                     xor edx, edx
  1DD9  51                       push ecx
  1DDA  52                       push edx
  1DDB  3a5603                   cmp dl, byte ptr [esi + 3]
  1DDE  0f8481000000             je 0x1e65
  1DE4  80bc11b900000000         cmp byte ptr [ecx + edx + 0xb9], 0
  1DEC  7477                     je 0x1e65
  1DEE  6467f60610001f           test byte ptr fs:[0x10], 0x1f
  1DF5  7559                     jne 0x1e50
  1DF7  80bc11b900000002         cmp byte ptr [ecx + edx + 0xb9], 2
  1DFF  741c                     je 0x1e1d
  1E01  0fa3564b                 bt dword ptr [esi + 0x4b], edx
  1E05  7206                     jb 0x1e0d
  1E07  0fb35633                 btr dword ptr [esi + 0x33], edx
  1E0B  eb0e                     jmp 0x1e1b
  1E0D  0fab5633                 bts dword ptr [esi + 0x33], edx
  1E11  7208                     jb 0x1e1b
  1E13  b083                     mov al, 0x83
  1E15  6467ff164301             call dword ptr fs:[0x143]
  1E1B  eb33                     jmp 0x1e50
  1E1D  b059                     mov al, 0x59
  1E1F  6467ff165301             call dword ptr fs:[0x153]
  1E25  740d                     je 0x1e34
  1E27  c607ff                   mov byte ptr [edi], 0xff
  1E2A  b05a                     mov al, 0x5a
  1E2C  6467ff164301             call dword ptr fs:[0x143]
  1E32  eb1c                     jmp 0x1e50
  1E34  b059                     mov al, 0x59
  1E36  6467ff164301             call dword ptr fs:[0x143]
  1E3C  eb12                     jmp 0x1e50
  1E3E  b059                     mov al, 0x59
  1E40  52                       push edx
  1E41  8a5603                   mov dl, byte ptr [esi + 3]
  1E44  6467ff165301             call dword ptr fs:[0x153]
  1E4A  5a                       pop edx
  1E4B  7403                     je 0x1e50
  1E4D  c607ff                   mov byte ptr [edi], 0xff
  1E50  b085                     mov al, 0x85
  1E52  6467ff165301             call dword ptr fs:[0x153]
  1E58  740b                     je 0x1e65
  1E5A  c607ff                   mov byte ptr [edi], 0xff
  1E5D  b086                     mov al, 0x86
  1E5F  6467ff164301             call dword ptr fs:[0x143]
  1E65  5a                       pop edx
  1E66  59                       pop ecx
  1E67  42                       inc edx
  1E68  8d4201                   lea eax, [edx + 1]
  1E6B  64673a064201             cmp al, byte ptr fs:[0x142]
  1E71  0f8562ffffff             jne 0x1dd9
  1E77  6467f6061000ff           test byte ptr fs:[0x10], 0xff
  1E7E  7547                     jne 0x1ec7
  1E80  66c7464b0000             mov word ptr [esi + 0x4b], 0
  1E86  6467ff166d00             call dword ptr fs:[0x6d]
  1E8C  56                       push esi
  1E8D  51                       push ecx
  1E8E  6467ff166301             call dword ptr fs:[0x163]
  1E94  59                       pop ecx
  1E95  8bf7                     mov esi, edi
  1E97  eb27                     jmp 0x1ec0
  1E99  6467ff167100             call dword ptr fs:[0x71]
  1E9F  8a4246                   mov al, byte ptr [edx + 0x46]
  1EA2  384719                   cmp byte ptr [edi + 0x19], al
  1EA5  7e16                     jle 0x1ebd
  1EA7  8b4240                   mov eax, dword ptr [edx + 0x40]
  1EAA  83e028                   and eax, 0x28
  1EAD  83f828                   cmp eax, 0x28
  1EB0  740b                     je 0x1ebd
  1EB2  0fb64703                 movzx eax, byte ptr [edi + 3]
  1EB6  8b1c24                   mov ebx, dword ptr [esp]
  1EB9  0fab434b                 bts dword ptr [ebx + 0x4b], eax
  1EBD  83c604                   add esi, 4
  1EC0  8b3e                     mov edi, dword ptr [esi]
  1EC2  85ff                     test edi, edi
  1EC4  75d3                     jne 0x1e99
  1EC6  5e                       pop esi
  1EC7  6467ff16dd00             call dword ptr fs:[0xdd]
  1ECD  6467ff16e100             call dword ptr fs:[0xe1]

; ==== 1ED3: FS:E1 relative action table [ported] (cx-c60-1ed3)
  1ED3  54                       push esp
  1ED4  0000                     add byte ptr [eax], al
  1ED6  004e00                   add byte ptr [esi], cl
  1ED9  0000                     add byte ptr [eax], al
  1EDB  5a                       pop edx
  1EDC  0000                     add byte ptr [eax], al
  1EDE  006000                   add byte ptr [eax], ah
  1EE1  0000                     add byte ptr [eax], al
  1EE3  4b                       dec ebx
  1EE4  0000                     add byte ptr [eax], al
  1EE6  004b00                   add byte ptr [ebx], cl
  1EE9  0000                     add byte ptr [eax], al

; ==== 1EEB: Continuation of a hermit's update after the FS:E1 table: dropped items, vanishing request [ported] (army03-cloak-hermits-1eeb)
  1EEB  807e1900                 cmp byte ptr [esi + 0x19], 0
  1EEF  7f17                     jg 0x1f08
  1EF1  8b4608                   mov eax, dword ptr [esi + 8]
  1EF4  8b4e04                   mov ecx, dword ptr [esi + 4]
  1EF7  c1e805                   shr eax, 5
  1EFA  c1e905                   shr ecx, 5
  1EFD  8ae8                     mov ch, al
  1EFF  8a6603                   mov ah, byte ptr [esi + 3]
  1F02  6467ff169701             call dword ptr fs:[0x197]
  1F08  66f746170100             test word ptr [esi + 0x17], 1
  1F0E  7410                     je 0x1f20
  1F10  8a4614                   mov al, byte ptr [esi + 0x14]
  1F13  2407                     and al, 7
  1F15  3c03                     cmp al, 3
  1F17  7407                     je 0x1f20
  1F19  0c58                     or al, 0x58
  1F1B  884614                   mov byte ptr [esi + 0x14], al
  1F1E  32c0                     xor al, al
  1F20  c3                       ret 

; ==== 1F21: WRK unit step and action service bridges [ported] (cx-c60-1f21)
  1F21  6467ff26e900             jmp dword ptr fs:[0xe9]
  1F27  6467ff26ed00             jmp dword ptr fs:[0xed]
  1F2D  6467ff26f100             jmp dword ptr fs:[0xf1]
  1F33  6467ff268301             jmp dword ptr fs:[0x183]

; ==== 1F39: Script of the hermit Garik (template 19) [ported] (army03-garik-1f39)
  1F39  84e4                     test ah, ah
  1F3B  7416                     je 0x1f53
  1F3D  80fc01                   cmp ah, 1
  1F40  7437                     je 0x1f79
  1F42  80fc02                   cmp ah, 2
  1F45  7401                     je 0x1f48
  1F47  c3                       ret 
  1F48  b031                     mov al, 0x31
  1F4A  b490                     mov ah, 0x90
  1F4C  6467ff161101             call dword ptr fs:[0x111]
  1F52  c3                       ret 
  1F53  c64720ff                 mov byte ptr [edi + 0x20], 0xff
  1F57  c647317f                 mov byte ptr [edi + 0x31], 0x7f
  1F5B  c6473200                 mov byte ptr [edi + 0x32], 0
  1F5F  c6470f0f                 mov byte ptr [edi + 0xf], 0xf
  1F63  8bf7                     mov esi, edi
  1F65  8ac3                     mov al, bl
  1F67  6467ff164d00             call dword ptr fs:[0x4d]
  1F6D  8bfe                     mov edi, esi
  1F6F  6467ff160901             call dword ptr fs:[0x109]
  1F75  88472e                   mov byte ptr [edi + 0x2e], al
  1F78  c3                       ret 
  1F79  66836617e7               and word ptr [esi + 0x17], 0xffe7
  1F7E  f6461480                 test byte ptr [esi + 0x14], 0x80
  1F82  740a                     je 0x1f8e
  1F84  8066147f                 and byte ptr [esi + 0x14], 0x7f
  1F88  6467ff161d00             call dword ptr fs:[0x1d]
  1F8E  807e1900                 cmp byte ptr [esi + 0x19], 0
  1F92  0f8ed3000000             jle 0x206b
  1F98  6467ff166d00             call dword ptr fs:[0x6d]
  1F9E  33d2                     xor edx, edx
  1FA0  51                       push ecx
  1FA1  52                       push edx
  1FA2  3a5603                   cmp dl, byte ptr [esi + 3]
  1FA5  7466                     je 0x200d
  1FA7  80bc11b900000000         cmp byte ptr [ecx + edx + 0xb9], 0
  1FAF  745c                     je 0x200d
  1FB1  6467f60610001f           test byte ptr fs:[0x10], 0x1f
  1FB8  7553                     jne 0x200d
  1FBA  80bc11b900000002         cmp byte ptr [ecx + edx + 0xb9], 2
  1FC2  7410                     je 0x1fd4
  1FC4  0fa3564b                 bt dword ptr [esi + 0x4b], edx
  1FC8  7308                     jae 0x1fd2
  1FCA  b079                     mov al, 0x79
  1FCC  6467ff164301             call dword ptr fs:[0x143]
  1FD2  eb39                     jmp 0x200d
  1FD4  0fa3564b                 bt dword ptr [esi + 0x4b], edx
  1FD8  7221                     jb 0x1ffb
  1FDA  b059                     mov al, 0x59
  1FDC  6467ff165301             call dword ptr fs:[0x153]
  1FE2  740d                     je 0x1ff1
  1FE4  c607ff                   mov byte ptr [edi], 0xff
  1FE7  b05a                     mov al, 0x5a
  1FE9  6467ff164301             call dword ptr fs:[0x143]
  1FEF  eb1c                     jmp 0x200d
  1FF1  b059                     mov al, 0x59
  1FF3  6467ff164301             call dword ptr fs:[0x143]
  1FF9  eb12                     jmp 0x200d
  1FFB  b059                     mov al, 0x59
  1FFD  52                       push edx
  1FFE  8a5603                   mov dl, byte ptr [esi + 3]
  2001  6467ff165301             call dword ptr fs:[0x153]
  2007  5a                       pop edx
  2008  7403                     je 0x200d
  200A  c607ff                   mov byte ptr [edi], 0xff
  200D  5a                       pop edx
  200E  59                       pop ecx
  200F  42                       inc edx
  2010  8d4201                   lea eax, [edx + 1]
  2013  64673a064201             cmp al, byte ptr fs:[0x142]
  2019  7585                     jne 0x1fa0
  201B  6467f6061000ff           test byte ptr fs:[0x10], 0xff
  2022  7547                     jne 0x206b
  2024  66c7464b0000             mov word ptr [esi + 0x4b], 0
  202A  6467ff166d00             call dword ptr fs:[0x6d]
  2030  56                       push esi
  2031  51                       push ecx
  2032  6467ff166301             call dword ptr fs:[0x163]
  2038  59                       pop ecx
  2039  8bf7                     mov esi, edi
  203B  eb27                     jmp 0x2064
  203D  6467ff167100             call dword ptr fs:[0x71]
  2043  8a4246                   mov al, byte ptr [edx + 0x46]
  2046  384719                   cmp byte ptr [edi + 0x19], al
  2049  7e16                     jle 0x2061
  204B  8b4240                   mov eax, dword ptr [edx + 0x40]
  204E  83e028                   and eax, 0x28
  2051  83f828                   cmp eax, 0x28
  2054  740b                     je 0x2061
  2056  0fb64703                 movzx eax, byte ptr [edi + 3]
  205A  8b1c24                   mov ebx, dword ptr [esp]
  205D  0fab434b                 bts dword ptr [ebx + 0x4b], eax
  2061  83c604                   add esi, 4
  2064  8b3e                     mov edi, dword ptr [esi]
  2066  85ff                     test edi, edi
  2068  75d3                     jne 0x203d
  206A  5e                       pop esi
  206B  6467ff16dd00             call dword ptr fs:[0xdd]
  2071  6467ff16e100             call dword ptr fs:[0xe1]

; ==== 2077: FS:E1 relative action table [ported] (cx-c60-2077)
  2077  8800                     mov byte ptr [eax], al
  2079  0000                     add byte ptr [eax], al
  207B  820000                   add byte ptr [eax], 0
  207E  008e00000094             add byte ptr [esi - 0x6c000000], cl
  2084  0000                     add byte ptr [eax], al
  2086  007f00                   add byte ptr [edi], bh
  2089  0000                     add byte ptr [eax], al
  208B  7f00                     jg 0x208d
  208D  0000                     add byte ptr [eax], al

; ==== 208F: Continuation of a hermit's update after the FS:E1 table: dropped items, vanishing request [ported] (army03-cloak-hermits-208f)
  208F  807e1900                 cmp byte ptr [esi + 0x19], 0
  2093  7f17                     jg 0x20ac
  2095  8b4608                   mov eax, dword ptr [esi + 8]
  2098  8b4e04                   mov ecx, dword ptr [esi + 4]
  209B  c1e805                   shr eax, 5
  209E  c1e905                   shr ecx, 5
  20A1  8ae8                     mov ch, al
  20A3  8a6603                   mov ah, byte ptr [esi + 3]
  20A6  6467ff169701             call dword ptr fs:[0x197]
  20AC  807e3200                 cmp byte ptr [esi + 0x32], 0
  20B0  751d                     jne 0x20cf
  20B2  807e310a                 cmp byte ptr [esi + 0x31], 0xa
  20B6  7206                     jb 0x20be
  20B8  807e193c                 cmp byte ptr [esi + 0x19], 0x3c
  20BC  722a                     jb 0x20e8
  20BE  f6462e7f                 test byte ptr [esi + 0x2e], 0x7f
  20C2  7534                     jne 0x20f8
  20C4  fe4631                   inc byte ptr [esi + 0x31]
  20C7  792f                     jns 0x20f8
  20C9  c646317f                 mov byte ptr [esi + 0x31], 0x7f
  20CD  eb29                     jmp 0x20f8
  20CF  c6462000                 mov byte ptr [esi + 0x20], 0
  20D3  f6462e7f                 test byte ptr [esi + 0x2e], 0x7f
  20D7  751f                     jne 0x20f8
  20D9  807e195a                 cmp byte ptr [esi + 0x19], 0x5a
  20DD  7709                     ja 0x20e8
  20DF  fe4e31                   dec byte ptr [esi + 0x31]
  20E2  7914                     jns 0x20f8
  20E4  c6463100                 mov byte ptr [esi + 0x31], 0
  20E8  8a4614                   mov al, byte ptr [esi + 0x14]
  20EB  2407                     and al, 7
  20ED  3c03                     cmp al, 3
  20EF  7407                     je 0x20f8
  20F1  0c58                     or al, 0x58
  20F3  884614                   mov byte ptr [esi + 0x14], al
  20F6  32c0                     xor al, al
  20F8  c3                       ret 

; ==== 20F9: WRK unit step and action service bridges [ported] (cx-c60-20f9)
  20F9  6467ff26e900             jmp dword ptr fs:[0xe9]
  20FF  6467ff26ed00             jmp dword ptr fs:[0xed]
  2105  6467ff26f100             jmp dword ptr fs:[0xf1]
  210B  6467ff260501             jmp dword ptr fs:[0x105]

; ==== 2111: Script of the hermit Efil (template 20) [ported] (army03-efil-2111)
  2111  84e4                     test ah, ah
  2113  7416                     je 0x212b
  2115  80fc01                   cmp ah, 1
  2118  7437                     je 0x2151
  211A  80fc02                   cmp ah, 2
  211D  7401                     je 0x2120
  211F  c3                       ret 
  2120  b031                     mov al, 0x31
  2122  b490                     mov ah, 0x90
  2124  6467ff161101             call dword ptr fs:[0x111]
  212A  c3                       ret 
  212B  c64720ff                 mov byte ptr [edi + 0x20], 0xff
  212F  c647317f                 mov byte ptr [edi + 0x31], 0x7f
  2133  c6473200                 mov byte ptr [edi + 0x32], 0
  2137  c6470f0f                 mov byte ptr [edi + 0xf], 0xf
  213B  8bf7                     mov esi, edi
  213D  8ac3                     mov al, bl
  213F  6467ff164d00             call dword ptr fs:[0x4d]
  2145  8bfe                     mov edi, esi
  2147  6467ff160901             call dword ptr fs:[0x109]
  214D  88472e                   mov byte ptr [edi + 0x2e], al
  2150  c3                       ret 
  2151  66836617e7               and word ptr [esi + 0x17], 0xffe7
  2156  f6461480                 test byte ptr [esi + 0x14], 0x80
  215A  740a                     je 0x2166
  215C  8066147f                 and byte ptr [esi + 0x14], 0x7f
  2160  6467ff161d00             call dword ptr fs:[0x1d]
  2166  807e1900                 cmp byte ptr [esi + 0x19], 0
  216A  0f8eb7020000             jle 0x2427
  2170  6467ff166d00             call dword ptr fs:[0x6d]
  2176  33d2                     xor edx, edx
  2178  51                       push ecx
  2179  52                       push edx
  217A  3a5603                   cmp dl, byte ptr [esi + 3]
  217D  0f8428020000             je 0x23ab
  2183  80bc11b900000000         cmp byte ptr [ecx + edx + 0xb9], 0
  218B  0f841a020000             je 0x23ab
  2191  b050                     mov al, 0x50
  2193  6467ff165301             call dword ptr fs:[0x153]
  2199  0f848e000000             je 0x222d
  219F  c607ff                   mov byte ptr [edi], 0xff
  21A2  0fab5647                 bts dword ptr [esi + 0x47], edx
  21A6  b707                     mov bh, 7
  21A8  b007                     mov al, 7
  21AA  8a26                     mov ah, byte ptr [esi]
  21AC  8a5e03                   mov bl, byte ptr [esi + 3]
  21AF  53                       push ebx
  21B0  6467ff164f01             call dword ptr fs:[0x14f]
  21B6  5b                       pop ebx
  21B7  0f8498000000             je 0x2255
  21BD  0fb35722                 btr dword ptr [edi + 0x22], edx
  21C1  fecf                     dec bh
  21C3  79e3                     jns 0x21a8
  21C5  b097                     mov al, 0x97
  21C7  57                       push edi
  21C8  6467ff164301             call dword ptr fs:[0x143]
  21CE  5f                       pop edi
  21CF  8b4704                   mov eax, dword ptr [edi + 4]
  21D2  8b5f08                   mov ebx, dword ptr [edi + 8]
  21D5  ba0a0a0000               mov edx, 0xa0a
  21DA  6467ff166701             call dword ptr fs:[0x167]
  21E0  32c0                     xor al, al
  21E2  8a6603                   mov ah, byte ptr [esi + 3]
  21E5  b301                     mov bl, 1
  21E7  32ff                     xor bh, bh
  21E9  33c9                     xor ecx, ecx
  21EB  33d2                     xor edx, edx
  21ED  6467ff164500             call dword ptr fs:[0x45]
  21F3  0f85b2010000             jne 0x23ab
  21F9  c6472207                 mov byte ptr [edi + 0x22], 7
  21FD  c6472507                 mov byte ptr [edi + 0x25], 7
  2201  8a06                     mov al, byte ptr [esi]
  2203  884723                   mov byte ptr [edi + 0x23], al
  2206  8a4603                   mov al, byte ptr [esi + 3]
  2209  884724                   mov byte ptr [edi + 0x24], al
  220C  8b0424                   mov eax, dword ptr [esp]
  220F  884726                   mov byte ptr [edi + 0x26], al
  2212  56                       push esi
  2213  8bf7                     mov esi, edi
  2215  33c0                     xor eax, eax
  2217  33db                     xor ebx, ebx
  2219  b901010000               mov ecx, 0x101
  221E  6467ff168f01             call dword ptr fs:[0x18f]
  2224  6467ff161500             call dword ptr fs:[0x15]
  222A  5e                       pop esi
  222B  eb28                     jmp 0x2255
  222D  b065                     mov al, 0x65
  222F  6467ff165301             call dword ptr fs:[0x153]
  2235  750a                     jne 0x2241
  2237  b06b                     mov al, 0x6b
  2239  6467ff165301             call dword ptr fs:[0x153]
  223F  7414                     je 0x2255
  2241  c607ff                   mov byte ptr [edi], 0xff
  2244  0fab5645                 bts dword ptr [esi + 0x45], edx
  2248  6467a17f01               mov eax, dword ptr fs:[0x17f]
  224D  0510270000               add eax, 0x2710
  2252  89464d                   mov dword ptr [esi + 0x4d], eax
  2255  5a                       pop edx
  2256  59                       pop ecx
  2257  51                       push ecx
  2258  52                       push edx
  2259  80bc11b900000002         cmp byte ptr [ecx + edx + 0xb9], 2
  2261  0f8508010000             jne 0x236f
  2267  b009                     mov al, 9
  2269  8a5603                   mov dl, byte ptr [esi + 3]
  226C  6467ff164701             call dword ptr fs:[0x147]
  2272  8b1424                   mov edx, dword ptr [esp]
  2275  7537                     jne 0x22ae
  2277  b009                     mov al, 9
  2279  6467ff164701             call dword ptr fs:[0x147]
  227F  751d                     jne 0x229e
  2281  b059                     mov al, 0x59
  2283  6467ff165301             call dword ptr fs:[0x153]
  2289  746a                     je 0x22f5
  228B  0fab5633                 bts dword ptr [esi + 0x33], edx
  228F  7264                     jb 0x22f5
  2291  c607ff                   mov byte ptr [edi], 0xff
  2294  b064                     mov al, 0x64
  2296  6467ff164301             call dword ptr fs:[0x143]
  229C  eb57                     jmp 0x22f5
  229E  0fab563f                 bts dword ptr [esi + 0x3f], edx
  22A2  7251                     jb 0x22f5
  22A4  b067                     mov al, 0x67
  22A6  6467ff164301             call dword ptr fs:[0x143]
  22AC  eb47                     jmp 0x22f5
  22AE  b00a                     mov al, 0xa
  22B0  8a5603                   mov dl, byte ptr [esi + 3]
  22B3  6467ff164701             call dword ptr fs:[0x147]
  22B9  8b1424                   mov edx, dword ptr [esp]
  22BC  7537                     jne 0x22f5
  22BE  b00a                     mov al, 0xa
  22C0  6467ff164701             call dword ptr fs:[0x147]
  22C6  751d                     jne 0x22e5
  22C8  b059                     mov al, 0x59
  22CA  6467ff165301             call dword ptr fs:[0x153]
  22D0  7423                     je 0x22f5
  22D2  0fab5635                 bts dword ptr [esi + 0x35], edx
  22D6  721d                     jb 0x22f5
  22D8  c607ff                   mov byte ptr [edi], 0xff
  22DB  b087                     mov al, 0x87
  22DD  6467ff164301             call dword ptr fs:[0x143]
  22E3  eb10                     jmp 0x22f5
  22E5  0fab5641                 bts dword ptr [esi + 0x41], edx
  22E9  720a                     jb 0x22f5
  22EB  b08a                     mov al, 0x8a
  22ED  6467ff164301             call dword ptr fs:[0x143]
  22F3  eb00                     jmp 0x22f5
  22F5  807e193c                 cmp byte ptr [esi + 0x19], 0x3c
  22F9  0f87ac000000             ja 0x23ab
  22FF  32c0                     xor al, al
  2301  51                       push ecx
  2302  52                       push edx
  2303  6467ff167b01             call dword ptr fs:[0x17b]
  2309  5a                       pop edx
  230A  59                       pop ecx
  230B  0f849a000000             je 0x23ab
  2311  3a5703                   cmp dl, byte ptr [edi + 3]
  2314  0f8591000000             jne 0x23ab
  231A  0fab5637                 bts dword ptr [esi + 0x37], edx
  231E  721b                     jb 0x233b
  2320  b092                     mov al, 0x92
  2322  6467ff164301             call dword ptr fs:[0x143]
  2328  c6461978                 mov byte ptr [esi + 0x19], 0x78
  232C  6467a17f01               mov eax, dword ptr fs:[0x17f]
  2331  05b80b0000               add eax, 0xbb8
  2336  89464d                   mov dword ptr [esi + 0x4d], eax
  2339  eb70                     jmp 0x23ab
  233B  0fab5639                 bts dword ptr [esi + 0x39], edx
  233F  7204                     jb 0x2345
  2341  b070                     mov al, 0x70
  2343  ebdd                     jmp 0x2322
  2345  0fa35647                 bt dword ptr [esi + 0x47], edx
  2349  720a                     jb 0x2355
  234B  0fab563b                 bts dword ptr [esi + 0x3b], edx
  234F  7204                     jb 0x2355
  2351  b04f                     mov al, 0x4f
  2353  ebcd                     jmp 0x2322
  2355  b013                     mov al, 0x13
  2357  8a5603                   mov dl, byte ptr [esi + 3]
  235A  6467ff164701             call dword ptr fs:[0x147]
  2360  8b1424                   mov edx, dword ptr [esp]
  2363  7446                     je 0x23ab
  2365  0fab563d                 bts dword ptr [esi + 0x3d], edx
  2369  7240                     jb 0x23ab
  236B  b08d                     mov al, 0x8d
  236D  ebb3                     jmp 0x2322
  236F  0fb3563f                 btr dword ptr [esi + 0x3f], edx
  2373  0fb35641                 btr dword ptr [esi + 0x41], edx
  2377  0fb35637                 btr dword ptr [esi + 0x37], edx
  237B  0fb3563b                 btr dword ptr [esi + 0x3b], edx
  237F  0fb3563d                 btr dword ptr [esi + 0x3d], edx
  2383  807e1978                 cmp byte ptr [esi + 0x19], 0x78
  2387  7222                     jb 0x23ab
  2389  6467a17f01               mov eax, dword ptr fs:[0x17f]
  238E  3b464d                   cmp eax, dword ptr [esi + 0x4d]
  2391  7218                     jb 0x23ab
  2393  0fb35645                 btr dword ptr [esi + 0x45], edx
  2397  730a                     jae 0x23a3
  2399  b077                     mov al, 0x77
  239B  6467ff164301             call dword ptr fs:[0x143]
  23A1  eb08                     jmp 0x23ab
  23A3  b078                     mov al, 0x78
  23A5  6467ff164301             call dword ptr fs:[0x143]
  23AB  5a                       pop edx
  23AC  59                       pop ecx
  23AD  42                       inc edx
  23AE  8d4201                   lea eax, [edx + 1]
  23B1  64673a064201             cmp al, byte ptr fs:[0x142]
  23B7  0f85bbfdffff             jne 0x2178
  23BD  6467f6061000ff           test byte ptr fs:[0x10], 0xff
  23C4  7561                     jne 0x2427
  23C6  64678b1e0400             mov ebx, dword ptr fs:[4]
  23CC  c1eb05                   shr ebx, 5
  23CF  6467ff160901             call dword ptr fs:[0x109]
  23D5  f6e3                     mul bl
  23D7  0fb6cc                   movzx ecx, ah
  23DA  c1e105                   shl ecx, 5
  23DD  64678b1e0000             mov ebx, dword ptr fs:[0]
  23E3  c1eb05                   shr ebx, 5
  23E6  6467ff160d01             call dword ptr fs:[0x10d]
  23EC  f6e3                     mul bl
  23EE  0fb6d4                   movzx edx, ah
  23F1  c1e205                   shl edx, 5
  23F4  b003                     mov al, 3
  23F6  8a26                     mov ah, byte ptr [esi]
  23F8  b301                     mov bl, 1
  23FA  6467ff168701             call dword ptr fs:[0x187]
  2400  7525                     jne 0x2427
  2402  8a06                     mov al, byte ptr [esi]
  2404  8a6603                   mov ah, byte ptr [esi + 3]
  2407  bb03010000               mov ebx, 0x103
  240C  6a04                     push 4
  240E  6467ff164500             call dword ptr fs:[0x45]
  2414  58                       pop eax
  2415  56                       push esi
  2416  8bf7                     mov esi, edi
  2418  8bc6                     mov eax, esi
  241A  64672b060800             sub eax, dword ptr fs:[8]
  2420  6467ff169b01             call dword ptr fs:[0x19b]
  2426  5e                       pop esi
  2427  6467ff16dd00             call dword ptr fs:[0xdd]
  242D  6467ff16e100             call dword ptr fs:[0xe1]

; ==== 2433: FS:E1 relative action table [ported] (cx-c60-2433)
  2433  54                       push esp
  2434  0000                     add byte ptr [eax], al
  2436  004e00                   add byte ptr [esi], cl
  2439  0000                     add byte ptr [eax], al
  243B  5a                       pop edx
  243C  0000                     add byte ptr [eax], al
  243E  006000                   add byte ptr [eax], ah
  2441  0000                     add byte ptr [eax], al
  2443  4b                       dec ebx
  2444  0000                     add byte ptr [eax], al
  2446  004b00                   add byte ptr [ebx], cl
  2449  0000                     add byte ptr [eax], al

; ==== 244B: Continuation of a hermit's update after the FS:E1 table: dropped items, vanishing request [ported] (army03-cloak-hermits-244b)
  244B  807e1900                 cmp byte ptr [esi + 0x19], 0
  244F  7f17                     jg 0x2468
  2451  8b4608                   mov eax, dword ptr [esi + 8]
  2454  8b4e04                   mov ecx, dword ptr [esi + 4]
  2457  c1e805                   shr eax, 5
  245A  c1e905                   shr ecx, 5
  245D  8ae8                     mov ch, al
  245F  8a6603                   mov ah, byte ptr [esi + 3]
  2462  6467ff169701             call dword ptr fs:[0x197]
  2468  66f746170100             test word ptr [esi + 0x17], 1
  246E  7410                     je 0x2480
  2470  8a4614                   mov al, byte ptr [esi + 0x14]
  2473  2407                     and al, 7
  2475  3c03                     cmp al, 3
  2477  7407                     je 0x2480
  2479  0c58                     or al, 0x58
  247B  884614                   mov byte ptr [esi + 0x14], al
  247E  32c0                     xor al, al
  2480  c3                       ret 

; ==== 2481: WRK unit step and action service bridges [ported] (cx-c60-2481)
  2481  6467ff26e900             jmp dword ptr fs:[0xe9]
  2487  6467ff26ed00             jmp dword ptr fs:[0xed]
  248D  6467ff26f100             jmp dword ptr fs:[0xf1]
  2493  6467ff268301             jmp dword ptr fs:[0x183]

; ==== 2499: Script of the hermit Kochet (template 21): thanks, the take-over of thirty units (FS:75, FS:193) [ported] (army03-kochet-2499)
  2499  84e4                     test ah, ah
  249B  7416                     je 0x24b3
  249D  80fc01                   cmp ah, 1
  24A0  7437                     je 0x24d9
  24A2  80fc02                   cmp ah, 2
  24A5  7401                     je 0x24a8
  24A7  c3                       ret 
  24A8  b031                     mov al, 0x31
  24AA  b490                     mov ah, 0x90
  24AC  6467ff161101             call dword ptr fs:[0x111]
  24B2  c3                       ret 
  24B3  c64720ff                 mov byte ptr [edi + 0x20], 0xff
  24B7  c647317f                 mov byte ptr [edi + 0x31], 0x7f
  24BB  c6473200                 mov byte ptr [edi + 0x32], 0
  24BF  c6470f0f                 mov byte ptr [edi + 0xf], 0xf
  24C3  8bf7                     mov esi, edi
  24C5  8ac3                     mov al, bl
  24C7  6467ff164d00             call dword ptr fs:[0x4d]
  24CD  8bfe                     mov edi, esi
  24CF  6467ff160901             call dword ptr fs:[0x109]
  24D5  88472e                   mov byte ptr [edi + 0x2e], al
  24D8  c3                       ret 
  24D9  66836617e7               and word ptr [esi + 0x17], 0xffe7
  24DE  f6461480                 test byte ptr [esi + 0x14], 0x80
  24E2  740a                     je 0x24ee
  24E4  8066147f                 and byte ptr [esi + 0x14], 0x7f
  24E8  6467ff161d00             call dword ptr fs:[0x1d]
  24EE  807e1900                 cmp byte ptr [esi + 0x19], 0
  24F2  0f8e72010000             jle 0x266a
  24F8  6467ff166d00             call dword ptr fs:[0x6d]
  24FE  33d2                     xor edx, edx
  2500  51                       push ecx
  2501  52                       push edx
  2502  3a5603                   cmp dl, byte ptr [esi + 3]
  2505  0f84fd000000             je 0x2608
  250B  80bc11b900000000         cmp byte ptr [ecx + edx + 0xb9], 0
  2513  0f84ef000000             je 0x2608
  2519  6467f60610001f           test byte ptr fs:[0x10], 0x1f
  2520  7573                     jne 0x2595
  2522  0fa3564b                 bt dword ptr [esi + 0x4b], edx
  2526  7229                     jb 0x2551
  2528  80bc11b900000002         cmp byte ptr [ecx + edx + 0xb9], 2
  2530  751f                     jne 0x2551
  2532  b059                     mov al, 0x59
  2534  6467ff164301             call dword ptr fs:[0x143]
  253A  b059                     mov al, 0x59
  253C  6467ff165301             call dword ptr fs:[0x153]
  2542  7451                     je 0x2595
  2544  c607ff                   mov byte ptr [edi], 0xff
  2547  b05a                     mov al, 0x5a
  2549  6467ff164301             call dword ptr fs:[0x143]
  254F  eb44                     jmp 0x2595
  2551  b014                     mov al, 0x14
  2553  8a5603                   mov dl, byte ptr [esi + 3]
  2556  6467ff164701             call dword ptr fs:[0x147]
  255C  8b1424                   mov edx, dword ptr [esp]
  255F  7534                     jne 0x2595
  2561  b014                     mov al, 0x14
  2563  6467ff164701             call dword ptr fs:[0x147]
  2569  751c                     jne 0x2587
  256B  0fa3564b                 bt dword ptr [esi + 0x4b], edx
  256F  7324                     jae 0x2595
  2571  0fab5633                 bts dword ptr [esi + 0x33], edx
  2575  721e                     jb 0x2595
  2577  0fab5637                 bts dword ptr [esi + 0x37], edx
  257B  7218                     jb 0x2595
  257D  b07a                     mov al, 0x7a
  257F  6467ff164301             call dword ptr fs:[0x143]
  2585  eb0e                     jmp 0x2595
  2587  0fab5635                 bts dword ptr [esi + 0x35], edx
  258B  7208                     jb 0x2595
  258D  b080                     mov al, 0x80
  258F  6467ff164301             call dword ptr fs:[0x143]
  2595  b07b                     mov al, 0x7b
  2597  6467ff165301             call dword ptr fs:[0x153]
  259D  7409                     je 0x25a8
  259F  c607ff                   mov byte ptr [edi], 0xff
  25A2  0fab5637                 bts dword ptr [esi + 0x37], edx
  25A6  eb60                     jmp 0x2608
  25A8  b081                     mov al, 0x81
  25AA  6467ff165301             call dword ptr fs:[0x153]
  25B0  743f                     je 0x25f1
  25B2  c607ff                   mov byte ptr [edi], 0xff
  25B5  b090                     mov al, 0x90
  25B7  6467ff164301             call dword ptr fs:[0x143]
  25BD  b11e                     mov cl, 0x1e
  25BF  8a4603                   mov al, byte ptr [esi + 3]
  25C2  885603                   mov byte ptr [esi + 3], dl
  25C5  51                       push ecx
  25C6  50                       push eax
  25C7  bb0c800400               mov ebx, 0x4800c
  25CC  b800000000               mov eax, 0
  25D1  6467ff167500             call dword ptr fs:[0x75]
  25D7  740d                     je 0x25e6
  25D9  8b0424                   mov eax, dword ptr [esp]
  25DC  56                       push esi
  25DD  8bf7                     mov esi, edi
  25DF  6467ff169301             call dword ptr fs:[0x193]
  25E5  5e                       pop esi
  25E6  58                       pop eax
  25E7  59                       pop ecx
  25E8  fec9                     dec cl
  25EA  75d9                     jne 0x25c5
  25EC  884603                   mov byte ptr [esi + 3], al
  25EF  eb17                     jmp 0x2608
  25F1  b05a                     mov al, 0x5a
  25F3  6467ff165301             call dword ptr fs:[0x153]
  25F9  740d                     je 0x2608
  25FB  c607ff                   mov byte ptr [edi], 0xff
  25FE  0fb35633                 btr dword ptr [esi + 0x33], edx
  2602  0fb35635                 btr dword ptr [esi + 0x35], edx
  2606  eb00                     jmp 0x2608
  2608  5a                       pop edx
  2609  59                       pop ecx
  260A  42                       inc edx
  260B  8d4201                   lea eax, [edx + 1]
  260E  64673a064201             cmp al, byte ptr fs:[0x142]
  2614  0f85e6feffff             jne 0x2500
  261A  6467f6061000ff           test byte ptr fs:[0x10], 0xff
  2621  7547                     jne 0x266a
  2623  66c7464b0000             mov word ptr [esi + 0x4b], 0
  2629  6467ff166d00             call dword ptr fs:[0x6d]
  262F  56                       push esi
  2630  51                       push ecx
  2631  6467ff166301             call dword ptr fs:[0x163]
  2637  59                       pop ecx
  2638  8bf7                     mov esi, edi
  263A  eb27                     jmp 0x2663
  263C  6467ff167100             call dword ptr fs:[0x71]
  2642  8a4246                   mov al, byte ptr [edx + 0x46]
  2645  384719                   cmp byte ptr [edi + 0x19], al
  2648  7e16                     jle 0x2660
  264A  8b4240                   mov eax, dword ptr [edx + 0x40]
  264D  83e028                   and eax, 0x28
  2650  83f828                   cmp eax, 0x28
  2653  740b                     je 0x2660
  2655  0fb64703                 movzx eax, byte ptr [edi + 3]
  2659  8b1c24                   mov ebx, dword ptr [esp]
  265C  0fab434b                 bts dword ptr [ebx + 0x4b], eax
  2660  83c604                   add esi, 4
  2663  8b3e                     mov edi, dword ptr [esi]
  2665  85ff                     test edi, edi
  2667  75d3                     jne 0x263c
  2669  5e                       pop esi
  266A  6467ff16dd00             call dword ptr fs:[0xdd]
  2670  6467ff16e100             call dword ptr fs:[0xe1]

; ==== 2676: FS:E1 relative action table [ported] (cx-c60-2676)
  2676  8800                     mov byte ptr [eax], al
  2678  0000                     add byte ptr [eax], al
  267A  820000                   add byte ptr [eax], 0
  267D  008e00000094             add byte ptr [esi - 0x6c000000], cl
  2683  0000                     add byte ptr [eax], al
  2685  007f00                   add byte ptr [edi], bh
  2688  0000                     add byte ptr [eax], al
  268A  7f00                     jg 0x268c
  268C  0000                     add byte ptr [eax], al

; ==== 268E: Continuation of a hermit's update after the FS:E1 table: dropped items, vanishing request [ported] (army03-cloak-hermits-268e)
  268E  807e1900                 cmp byte ptr [esi + 0x19], 0
  2692  7f17                     jg 0x26ab
  2694  8b4608                   mov eax, dword ptr [esi + 8]
  2697  8b4e04                   mov ecx, dword ptr [esi + 4]
  269A  c1e805                   shr eax, 5
  269D  c1e905                   shr ecx, 5
  26A0  8ae8                     mov ch, al
  26A2  8a6603                   mov ah, byte ptr [esi + 3]
  26A5  6467ff169701             call dword ptr fs:[0x197]
  26AB  807e3200                 cmp byte ptr [esi + 0x32], 0
  26AF  751d                     jne 0x26ce
  26B1  807e310a                 cmp byte ptr [esi + 0x31], 0xa
  26B5  7206                     jb 0x26bd
  26B7  807e193c                 cmp byte ptr [esi + 0x19], 0x3c
  26BB  722a                     jb 0x26e7
  26BD  f6462e7f                 test byte ptr [esi + 0x2e], 0x7f
  26C1  7534                     jne 0x26f7
  26C3  fe4631                   inc byte ptr [esi + 0x31]
  26C6  792f                     jns 0x26f7
  26C8  c646317f                 mov byte ptr [esi + 0x31], 0x7f
  26CC  eb29                     jmp 0x26f7
  26CE  c6462000                 mov byte ptr [esi + 0x20], 0
  26D2  f6462e7f                 test byte ptr [esi + 0x2e], 0x7f
  26D6  751f                     jne 0x26f7
  26D8  807e195a                 cmp byte ptr [esi + 0x19], 0x5a
  26DC  7709                     ja 0x26e7
  26DE  fe4e31                   dec byte ptr [esi + 0x31]
  26E1  7914                     jns 0x26f7
  26E3  c6463100                 mov byte ptr [esi + 0x31], 0
  26E7  8a4614                   mov al, byte ptr [esi + 0x14]
  26EA  2407                     and al, 7
  26EC  3c03                     cmp al, 3
  26EE  7407                     je 0x26f7
  26F0  0c58                     or al, 0x58
  26F2  884614                   mov byte ptr [esi + 0x14], al
  26F5  32c0                     xor al, al
  26F7  c3                       ret 

; ==== 26F8: WRK unit step and action service bridges [ported] (cx-c60-26f8)
  26F8  6467ff26e900             jmp dword ptr fs:[0xe9]
  26FE  6467ff26ed00             jmp dword ptr fs:[0xed]
  2704  6467ff26f100             jmp dword ptr fs:[0xf1]
  270A  6467ff260501             jmp dword ptr fs:[0x105]

; ==== 2710: Manuscripts 1..3 (templates 24..26): the item, the visit and the fade [ported] (army03-manuscripts-2710)
  2710  84e4                     test ah, ah
  2712  740b                     je 0x271f
  2714  80fc01                   cmp ah, 1
  2717  7440                     je 0x2759
  2719  80fc08                   cmp ah, 8
  271C  740a                     je 0x2728
  271E  c3                       ret 
  271F  c6473118                 mov byte ptr [edi + 0x31], 0x18
  2723  c6471964                 mov byte ptr [edi + 0x19], 0x64
  2727  c3                       ret 
  2728  8a4603                   mov al, byte ptr [esi + 3]
  272B  6467ff16b701             call dword ptr fs:[0x1b7]
  2731  81baf1190000cf070000     cmp dword ptr [edx + 0x19f1], 0x7cf
  273B  760a                     jbe 0x2747
  273D  0fb64703                 movzx eax, byte ptr [edi + 3]
  2741  0fa34628                 bt dword ptr [esi + 0x28], eax
  2745  730c                     jae 0x2753
  2747  8a4631                   mov al, byte ptr [esi + 0x31]
  274A  32e4                     xor ah, ah
  274C  886631                   mov byte ptr [esi + 0x31], ah
  274F  886619                   mov byte ptr [esi + 0x19], ah
  2752  c3                       ret 
  2753  32c0                     xor al, al
  2755  80ccff                   or ah, 0xff
  2758  c3                       ret 
  2759  807e1900                 cmp byte ptr [esi + 0x19], 0
  275D  7e11                     jle 0x2770
  275F  f6461480                 test byte ptr [esi + 0x14], 0x80
  2763  740a                     je 0x276f
  2765  c6461400                 mov byte ptr [esi + 0x14], 0
  2769  6467ff161d00             call dword ptr fs:[0x1d]
  276F  c3                       ret 
  2770  fe4e19                   dec byte ptr [esi + 0x19]
  2773  807e19fa                 cmp byte ptr [esi + 0x19], 0xfa
  2777  77f6                     ja 0x276f
  2779  6467ff161500             call dword ptr fs:[0x15]
  277F  c3                       ret 
  2780  84e4                     test ah, ah
  2782  7590                     jne 0x2714
  2784  c6473119                 mov byte ptr [edi + 0x31], 0x19
  2788  c6471964                 mov byte ptr [edi + 0x19], 0x64
  278C  c3                       ret 
  278D  84e4                     test ah, ah
  278F  7583                     jne 0x2714
  2791  c647311b                 mov byte ptr [edi + 0x31], 0x1b
  2795  c6471964                 mov byte ptr [edi + 0x19], 0x64
  2799  c3                       ret 

; ==== 279A: Dragon (template 27): wakes, breathes fire, falls and switches off the traps of its side [ported] (army03-dragon-279a)
  279A  84e4                     test ah, ah
  279C  7406                     je 0x27a4
  279E  80fc01                   cmp ah, 1
  27A1  7417                     je 0x27ba
  27A3  c3                       ret 
  27A4  c74722ffffffff           mov dword ptr [edi + 0x22], 0xffffffff
  27AB  66c74701e502             mov word ptr [edi + 1], 0x2e5
  27B1  836f0810                 sub dword ptr [edi + 8], 0x10
  27B5  83470410                 add dword ptr [edi + 4], 0x10
  27B9  c3                       ret 
  27BA  f6461480                 test byte ptr [esi + 0x14], 0x80
  27BE  7410                     je 0x27d0
  27C0  c6461400                 mov byte ptr [esi + 0x14], 0
  27C4  66814e178000             or word ptr [esi + 0x17], 0x80
  27CA  66c74601bd02             mov word ptr [esi + 1], 0x2bd
  27D0  807e1900                 cmp byte ptr [esi + 0x19], 0
  27D4  0f8ee0010000             jle 0x29ba
  27DA  807e1500                 cmp byte ptr [esi + 0x15], 0
  27DE  7545                     jne 0x2825
  27E0  6467f60610001f           test byte ptr fs:[0x10], 0x1f
  27E7  0f85cc010000             jne 0x29b9
  27ED  8b4e04                   mov ecx, dword ptr [esi + 4]
  27F0  8b4608                   mov eax, dword ptr [esi + 8]
  27F3  c1e905                   shr ecx, 5
  27F6  c1e805                   shr eax, 5
  27F9  8ae8                     mov ch, al
  27FB  80e904                   sub cl, 4
  27FE  ba05040000               mov edx, 0x405
  2803  6467ff164b01             call dword ptr fs:[0x14b]
  2809  85c0                     test eax, eax
  280B  0f84a8010000             je 0x29b9
  2811  fe4615                   inc byte ptr [esi + 0x15]
  2814  668166177fff             and word ptr [esi + 0x17], 0xff7f
  281A  b807000000               mov eax, 7
  281F  6467ff163100             call dword ptr fs:[0x31]
  2825  807e1501                 cmp byte ptr [esi + 0x15], 1
  2829  7540                     jne 0x286b
  282B  6467f606100001           test byte ptr fs:[0x10], 1
  2832  0f8481010000             je 0x29b9
  2838  66ff4601                 inc word ptr [esi + 1]
  283C  8bc6                     mov eax, esi
  283E  64672b060800             sub eax, dword ptr fs:[8]
  2844  33db                     xor ebx, ebx
  2846  b1ff                     mov cl, 0xff
  2848  b500                     mov ch, 0
  284A  6467ff165701             call dword ptr fs:[0x157]
  2850  66817e01e502             cmp word ptr [esi + 1], 0x2e5
  2856  0f825d010000             jb 0x29b9
  285C  66ff4e01                 dec word ptr [esi + 1]
  2860  85c0                     test eax, eax
  2862  0f8551010000             jne 0x29b9
  2868  fe4615                   inc byte ptr [esi + 0x15]
  286B  807e1502                 cmp byte ptr [esi + 0x15], 2
  286F  755a                     jne 0x28cb
  2871  807e190a                 cmp byte ptr [esi + 0x19], 0xa
  2875  0f86b0000000             jbe 0x292b
  287B  6467f606100001           test byte ptr fs:[0x10], 1
  2882  0f8431010000             je 0x29b9
  2888  66ff4601                 inc word ptr [esi + 1]
  288C  66817e010303             cmp word ptr [esi + 1], 0x303
  2892  0f8221010000             jb 0x29b9
  2898  66c74601e502             mov word ptr [esi + 1], 0x2e5
  289E  8b4e04                   mov ecx, dword ptr [esi + 4]
  28A1  8b4608                   mov eax, dword ptr [esi + 8]
  28A4  c1e905                   shr ecx, 5
  28A7  c1e805                   shr eax, 5
  28AA  8ae8                     mov ch, al
  28AC  80e909                   sub cl, 9
  28AF  ba0b0a0000               mov edx, 0xa0b
  28B4  6467ff164b01             call dword ptr fs:[0x14b]
  28BA  85c0                     test eax, eax
  28BC  0f84f7000000             je 0x29b9
  28C2  fe4615                   inc byte ptr [esi + 0x15]
  28C5  66c746010303             mov word ptr [esi + 1], 0x303
  28CB  807e1503                 cmp byte ptr [esi + 0x15], 3
  28CF  0f85ae000000             jne 0x2983
  28D5  6467f606100001           test byte ptr fs:[0x10], 1
  28DC  0f84d7000000             je 0x29b9
  28E2  66ff4601                 inc word ptr [esi + 1]
  28E6  66817e011703             cmp word ptr [esi + 1], 0x317
  28EC  7523                     jne 0x2911
  28EE  8a06                     mov al, byte ptr [esi]
  28F0  b310                     mov bl, 0x10
  28F2  b701                     mov bh, 1
  28F4  8b4e04                   mov ecx, dword ptr [esi + 4]
  28F7  8b5608                   mov edx, dword ptr [esi + 8]
  28FA  83e943                   sub ecx, 0x43
  28FD  83c24a                   add edx, 0x4a
  2900  6467ff161900             call dword ptr fs:[0x19]
  2906  b808000000               mov eax, 8
  290B  6467ff163100             call dword ptr fs:[0x31]
  2911  66817e012b03             cmp word ptr [esi + 1], 0x32b
  2917  0f829c000000             jb 0x29b9
  291D  66c746010303             mov word ptr [esi + 1], 0x303
  2923  fe4e15                   dec byte ptr [esi + 0x15]
  2926  e98e000000               jmp 0x29b9
  292B  c6461504                 mov byte ptr [esi + 0x15], 4
  292F  b807000000               mov eax, 7
  2934  6467ff163100             call dword ptr fs:[0x31]
  293A  6467ff166d00             call dword ptr fs:[0x6d]
  2940  c7411200000000           mov dword ptr [ecx + 0x12], 0
  2947  32ff                     xor bh, bh
  2949  b007                     mov al, 7
  294B  8a26                     mov ah, byte ptr [esi]
  294D  8a5e03                   mov bl, byte ptr [esi + 3]
  2950  53                       push ebx
  2951  6467ff164f01             call dword ptr fs:[0x14f]
  2957  5b                       pop ebx
  2958  740b                     je 0x2965
  295A  fec7                     inc bh
  295C  c7472200000000           mov dword ptr [edi + 0x22], 0
  2963  ebe4                     jmp 0x2949
  2965  32ff                     xor bh, bh
  2967  b00c                     mov al, 0xc
  2969  8a26                     mov ah, byte ptr [esi]
  296B  8a5e03                   mov bl, byte ptr [esi + 3]
  296E  53                       push ebx
  296F  6467ff164f01             call dword ptr fs:[0x14f]
  2975  5b                       pop ebx
  2976  7441                     je 0x29b9
  2978  fec7                     inc bh
  297A  c7472200000000           mov dword ptr [edi + 0x22], 0
  2981  ebe4                     jmp 0x2967
  2983  807e1504                 cmp byte ptr [esi + 0x15], 4
  2987  7530                     jne 0x29b9
  2989  6467f606100001           test byte ptr fs:[0x10], 1
  2990  7427                     je 0x29b9
  2992  66ff4e01                 dec word ptr [esi + 1]
  2996  66817e01bd02             cmp word ptr [esi + 1], 0x2bd
  299C  751b                     jne 0x29b9
  299E  66814e178002             or word ptr [esi + 0x17], 0x280
  29A4  fe4615                   inc byte ptr [esi + 0x15]
  29A7  8bde                     mov ebx, esi
  29A9  64672b1e0800             sub ebx, dword ptr fs:[8]
  29AF  33c0                     xor eax, eax
  29B1  32c9                     xor cl, cl
  29B3  6467ff165701             call dword ptr fs:[0x157]
  29B9  c3                       ret 
  29BA  fe4e19                   dec byte ptr [esi + 0x19]
  29BD  66c746012a03             mov word ptr [esi + 1], 0x32a
  29C3  807e19fa                 cmp byte ptr [esi + 0x19], 0xfa
  29C7  7ff0                     jg 0x29b9
  29C9  b809000000               mov eax, 9
  29CE  6467ff163100             call dword ptr fs:[0x31]
  29D4  8a06                     mov al, byte ptr [esi]
  29D6  b311                     mov bl, 0x11
  29D8  b701                     mov bh, 1
  29DA  8b4e04                   mov ecx, dword ptr [esi + 4]
  29DD  8b5608                   mov edx, dword ptr [esi + 8]
  29E0  6467ff161900             call dword ptr fs:[0x19]
  29E6  6467ff161500             call dword ptr fs:[0x15]
  29EC  e93affffff               jmp 0x292b

; ==== 29F1: Generator (template 28): creates ravens beside itself every 256 updates [ported] (army03-generator-29f1)
  29F1  84e4                     test ah, ah
  29F3  7406                     je 0x29fb
  29F5  80fc01                   cmp ah, 1
  29F8  7402                     je 0x29fc
  29FA  c3                       ret 
  29FB  c3                       ret 
  29FC  6467f6061000ff           test byte ptr fs:[0x10], 0xff
  2A03  7565                     jne 0x2a6a
  2A05  6467ff166d00             call dword ptr fs:[0x6d]
  2A0B  8b790e                   mov edi, dword ptr [ecx + 0xe]
  2A0E  6467033e0800             add edi, dword ptr fs:[8]
  2A14  8b6909                   mov ebp, dword ptr [ecx + 9]
  2A17  6467032e0800             add ebp, dword ptr fs:[8]
  2A1D  33c9                     xor ecx, ecx
  2A1F  33d2                     xor edx, edx
  2A21  eb11                     jmp 0x2a34
  2A23  807f0e08                 cmp byte ptr [edi + 0xe], 8
  2A27  7501                     jne 0x2a2a
  2A29  41                       inc ecx
  2A2A  807f0e1c                 cmp byte ptr [edi + 0xe], 0x1c
  2A2E  7501                     jne 0x2a31
  2A30  42                       inc edx
  2A31  037f10                   add edi, dword ptr [edi + 0x10]
  2A34  3bfd                     cmp edi, ebp
  2A36  75eb                     jne 0x2a23
  2A38  c1e202                   shl edx, 2
  2A3B  3bca                     cmp ecx, edx
  2A3D  732b                     jae 0x2a6a
  2A3F  b008                     mov al, 8
  2A41  8a26                     mov ah, byte ptr [esi]
  2A43  6467ff166b01             call dword ptr fs:[0x16b]
  2A49  741f                     je 0x2a6a
  2A4B  8afb                     mov bh, bl
  2A4D  8ad8                     mov bl, al
  2A4F  8ac4                     mov al, ah
  2A51  8a6603                   mov ah, byte ptr [esi + 3]
  2A54  6467ff164500             call dword ptr fs:[0x45]
  2A5A  8bf7                     mov esi, edi
  2A5C  8bc6                     mov eax, esi
  2A5E  64672b060800             sub eax, dword ptr fs:[8]
  2A64  6467ff169b01             call dword ptr fs:[0x19b]
  2A6A  c3                       ret 

; ==== 2A6B: Chest with the birds (template 29): opens and lets ten ravens fly up [ported] (army03-chest-2a6b)
  2A6B  84e4                     test ah, ah
  2A6D  7408                     je 0x2a77
  2A6F  80fc01                   cmp ah, 1
  2A72  740c                     je 0x2a80
  2A74  b001                     mov al, 1
  2A76  c3                       ret 
  2A77  c6471964                 mov byte ptr [edi + 0x19], 0x64
  2A7B  c6473122                 mov byte ptr [edi + 0x31], 0x22
  2A7F  c3                       ret 
  2A80  807e1900                 cmp byte ptr [esi + 0x19], 0
  2A84  0f8ec9000000             jle 0x2b53
  2A8A  f6461480                 test byte ptr [esi + 0x14], 0x80
  2A8E  740a                     je 0x2a9a
  2A90  c6461400                 mov byte ptr [esi + 0x14], 0
  2A94  6467ff161d00             call dword ptr fs:[0x1d]
  2A9A  6467ff166d00             call dword ptr fs:[0x6d]
  2AA0  807e1400                 cmp byte ptr [esi + 0x14], 0
  2AA4  7512                     jne 0x2ab8
  2AA6  807e1964                 cmp byte ptr [esi + 0x19], 0x64
  2AAA  0f8da2000000             jge 0x2b52
  2AB0  c6461401                 mov byte ptr [esi + 0x14], 1
  2AB4  c6461500                 mov byte ptr [esi + 0x15], 0
  2AB8  807e1401                 cmp byte ptr [esi + 0x14], 1
  2ABC  0f857e000000             jne 0x2b40
  2AC2  fe4615                   inc byte ptr [esi + 0x15]
  2AC5  807e1502                 cmp byte ptr [esi + 0x15], 2
  2AC9  0f8c83000000             jl 0x2b52
  2ACF  c6461500                 mov byte ptr [esi + 0x15], 0
  2AD3  66ff4601                 inc word ptr [esi + 1]
  2AD7  668b4748                 mov ax, word ptr [edi + 0x48]
  2ADB  66050a00                 add ax, 0xa
  2ADF  66394601                 cmp word ptr [esi + 1], ax
  2AE3  726d                     jb 0x2b52
  2AE5  ba05050000               mov edx, 0x505
  2AEA  6467ff16bf01             call dword ptr fs:[0x1bf]
  2AF0  7446                     je 0x2b38
  2AF2  8a4703                   mov al, byte ptr [edi + 3]
  2AF5  b90a000000               mov ecx, 0xa
  2AFA  50                       push eax
  2AFB  51                       push ecx
  2AFC  56                       push esi
  2AFD  8b4e04                   mov ecx, dword ptr [esi + 4]
  2B00  8b5608                   mov edx, dword ptr [esi + 8]
  2B03  b008                     mov al, 8
  2B05  8a26                     mov ah, byte ptr [esi]
  2B07  b302                     mov bl, 2
  2B09  6467ff168701             call dword ptr fs:[0x187]
  2B0F  7522                     jne 0x2b33
  2B11  8afb                     mov bh, bl
  2B13  8ad8                     mov bl, al
  2B15  8ac4                     mov al, ah
  2B17  8a642408                 mov ah, byte ptr [esp + 8]
  2B1B  6467ff164500             call dword ptr fs:[0x45]
  2B21  7510                     jne 0x2b33
  2B23  8bf7                     mov esi, edi
  2B25  8bc6                     mov eax, esi
  2B27  64672b060800             sub eax, dword ptr fs:[8]
  2B2D  6467ff169b01             call dword ptr fs:[0x19b]
  2B33  5e                       pop esi
  2B34  59                       pop ecx
  2B35  e2c4                     loop 0x2afb
  2B37  58                       pop eax
  2B38  c6461403                 mov byte ptr [esi + 0x14], 3
  2B3C  c6463100                 mov byte ptr [esi + 0x31], 0
  2B40  807e1403                 cmp byte ptr [esi + 0x14], 3
  2B44  750c                     jne 0x2b52
  2B46  fe4e15                   dec byte ptr [esi + 0x15]
  2B49  7507                     jne 0x2b52
  2B4B  fe4e19                   dec byte ptr [esi + 0x19]
  2B4E  c6461532                 mov byte ptr [esi + 0x15], 0x32
  2B52  c3                       ret 
  2B53  fe4e19                   dec byte ptr [esi + 0x19]
  2B56  807e19fa                 cmp byte ptr [esi + 0x19], 0xfa
  2B5A  77f6                     ja 0x2b52
  2B5C  6467ff161500             call dword ptr fs:[0x15]
  2B62  c3                       ret 

; ==== 2B63: Wrappers 2B63 and 2B74 of the jug and the pit trap [ported] (army__03-rest-2b63)
  2B63  84e4                     test ah, ah
  2B65  0f857dd5ffff             jne 0xe8
  2B6B  c6473122                 mov byte ptr [edi + 0x31], 0x22
  2B6F  c6471964                 mov byte ptr [edi + 0x19], 0x64
  2B73  c3                       ret 
  2B74  80fc01                   cmp ah, 1
  2B77  0f8573dcffff             jne 0x7f0
  2B7D  6467ff166d00             call dword ptr fs:[0x6d]
  2B83  8a4603                   mov al, byte ptr [esi + 3]
  2B86  6467ff16b701             call dword ptr fs:[0x1b7]
  2B8C  8b4112                   mov eax, dword ptr [ecx + 0x12]
  2B8F  81baf1190000cf070000     cmp dword ptr [edx + 0x19f1], 0x7cf
  2B99  7702                     ja 0x2b9d
  2B9B  33c0                     xor eax, eax
  2B9D  894622                   mov dword ptr [esi + 0x22], eax
  2BA0  b401                     mov ah, 1
  2BA2  e949dcffff               jmp 0x7f0

; ==== 2BA7: Phantom 32 (template 32): init and the standard step [ported] (army03-phantom32-2ba7)
  2BA7  84e4                     test ah, ah
  2BA9  7406                     je 0x2bb1
  2BAB  80fc01                   cmp ah, 1
  2BAE  742b                     je 0x2bdb
  2BB0  c3                       ret 
  2BB1  c64720ff                 mov byte ptr [edi + 0x20], 0xff
  2BB5  c647317f                 mov byte ptr [edi + 0x31], 0x7f
  2BB9  c64732ff                 mov byte ptr [edi + 0x32], 0xff
  2BBD  c6470f07                 mov byte ptr [edi + 0xf], 7
  2BC1  c64714d8                 mov byte ptr [edi + 0x14], 0xd8
  2BC5  8bf7                     mov esi, edi
  2BC7  b004                     mov al, 4
  2BC9  6467ff164d00             call dword ptr fs:[0x4d]
  2BCF  8bfe                     mov edi, esi
  2BD1  6467ff160901             call dword ptr fs:[0x109]
  2BD7  88472e                   mov byte ptr [edi + 0x2e], al
  2BDA  c3                       ret 
  2BDB  66836617e7               and word ptr [esi + 0x17], 0xffe7
  2BE0  f6461480                 test byte ptr [esi + 0x14], 0x80
  2BE4  740a                     je 0x2bf0
  2BE6  8066147f                 and byte ptr [esi + 0x14], 0x7f
  2BEA  6467ff161d00             call dword ptr fs:[0x1d]
  2BF0  6467ff16dd00             call dword ptr fs:[0xdd]
  2BF6  6467ff16e100             call dword ptr fs:[0xe1]

; ==== 2BFC: FS:E1 relative action table [ported] (cx-c60-2bfc)
  2BFC  2100                     and dword ptr [eax], eax
  2BFE  0000                     add byte ptr [eax], al
  2C00  1b00                     sbb eax, dword ptr [eax]
  2C02  0000                     add byte ptr [eax], al
  2C04  650000                   add byte ptr gs:[eax], al
  2C07  006b00                   add byte ptr [ebx], ch
  2C0A  0000                     add byte ptr [eax], al
  2C0C  1800                     sbb byte ptr [eax], al
  2C0E  0000                     add byte ptr [eax], al
  2C10  1800                     sbb byte ptr [eax], al
  2C12  0000                     add byte ptr [eax], al

; ==== 2C14: WRK unit step and action service bridges [ported] (cx-c60-2c14)
  2C14  32c0                     xor al, al
  2C16  c3                       ret 
  2C17  6467ff26e900             jmp dword ptr fs:[0xe9]

; ==== 2C1D: Phantom 32: idle handler (looks for an enemy every 8 updates) [ported] (army03-phantom32idle-2c1d)
  2C1D  f6462e07                 test byte ptr [esi + 0x2e], 7
  2C21  7538                     jne 0x2c5b
  2C23  6467ff166d00             call dword ptr fs:[0x6d]
  2C29  ff7112                   push dword ptr [ecx + 0x12]
  2C2C  c74112ffffffff           mov dword ptr [ecx + 0x12], 0xffffffff
  2C33  0fb64603                 movzx eax, byte ptr [esi + 3]
  2C37  0fb34112                 btr dword ptr [ecx + 0x12], eax
  2C3B  32c0                     xor al, al
  2C3D  51                       push ecx
  2C3E  6467ff167b01             call dword ptr fs:[0x17b]
  2C44  59                       pop ecx
  2C45  8f4112                   pop dword ptr [ecx + 0x12]
  2C48  7411                     je 0x2c5b
  2C4A  64672b3e0800             sub edi, dword ptr fs:[8]
  2C50  897e1c                   mov dword ptr [esi + 0x1c], edi
  2C53  80661407                 and byte ptr [esi + 0x14], 7
  2C57  804e1450                 or byte ptr [esi + 0x14], 0x50
  2C5B  6467ff26ed00             jmp dword ptr fs:[0xed]

; ==== 2C61: WRK unit step and action service bridges [ported] (cx-c60-2c61)
  2C61  6467ff26f100             jmp dword ptr fs:[0xf1]
  2C67  6467ff260501             jmp dword ptr fs:[0x105]

; ==== 2C6D: Jug with the phantom (template 33) [ported] (army03-jugphantom-2c6d)
  2C6D  84e4                     test ah, ah
  2C6F  7408                     je 0x2c79
  2C71  80fc01                   cmp ah, 1
  2C74  740c                     je 0x2c82
  2C76  b001                     mov al, 1
  2C78  c3                       ret 
  2C79  c6473122                 mov byte ptr [edi + 0x31], 0x22
  2C7D  c6471964                 mov byte ptr [edi + 0x19], 0x64
  2C81  c3                       ret 
  2C82  807e1900                 cmp byte ptr [esi + 0x19], 0
  2C86  7e11                     jle 0x2c99
  2C88  f6461480                 test byte ptr [esi + 0x14], 0x80
  2C8C  740a                     je 0x2c98
  2C8E  c6461400                 mov byte ptr [esi + 0x14], 0
  2C92  6467ff161d00             call dword ptr fs:[0x1d]
  2C98  c3                       ret 
  2C99  fe4e19                   dec byte ptr [esi + 0x19]
  2C9C  807e19fa                 cmp byte ptr [esi + 0x19], 0xfa
  2CA0  77f6                     ja 0x2c98
  2CA2  66814e178000             or word ptr [esi + 0x17], 0x80
  2CA8  33c0                     xor eax, eax
  2CAA  6467ff169b01             call dword ptr fs:[0x19b]
  2CB0  56                       push esi
  2CB1  8b4e04                   mov ecx, dword ptr [esi + 4]
  2CB4  8b5608                   mov edx, dword ptr [esi + 8]
  2CB7  b020                     mov al, 0x20
  2CB9  8a26                     mov ah, byte ptr [esi]
  2CBB  b301                     mov bl, 1
  2CBD  6467ff168701             call dword ptr fs:[0x187]
  2CC3  7529                     jne 0x2cee
  2CC5  8afb                     mov bh, bl
  2CC7  8ad8                     mov bl, al
  2CC9  8ac4                     mov al, ah
  2CCB  64678a264201             mov ah, byte ptr fs:[0x142]
  2CD1  fecc                     dec ah
  2CD3  6a04                     push 4
  2CD5  6467ff164500             call dword ptr fs:[0x45]
  2CDB  58                       pop eax
  2CDC  7510                     jne 0x2cee
  2CDE  8bf7                     mov esi, edi
  2CE0  8bc6                     mov eax, esi
  2CE2  64672b060800             sub eax, dword ptr fs:[8]
  2CE8  6467ff169b01             call dword ptr fs:[0x19b]
  2CEE  5e                       pop esi
  2CEF  8b4e04                   mov ecx, dword ptr [esi + 4]
  2CF2  8b5608                   mov edx, dword ptr [esi + 8]
  2CF5  8a06                     mov al, byte ptr [esi]
  2CF7  b307                     mov bl, 7
  2CF9  b700                     mov bh, 0
  2CFB  6467ff161900             call dword ptr fs:[0x19]
  2D01  6467ff161500             call dword ptr fs:[0x15]
  2D07  c3                       ret 

; ==== 2D08: Talking object: says its sound when somebody is near [ported] (army03-talking-2d08)
  2D08  80fc01                   cmp ah, 1
  2D0B  7401                     je 0x2d0e
  2D0D  c3                       ret 
  2D0E  6467f60610003f           test byte ptr fs:[0x10], 0x3f
  2D15  753a                     jne 0x2d51
  2D17  807e1500                 cmp byte ptr [esi + 0x15], 0
  2D1B  7523                     jne 0x2d40
  2D1D  ba05050000               mov edx, 0x505
  2D22  6467ff16bf01             call dword ptr fs:[0x1bf]
  2D28  7427                     je 0x2d51
  2D2A  c6461501                 mov byte ptr [esi + 0x15], 1
  2D2E  6467ff166d00             call dword ptr fs:[0x6d]
  2D34  8b87a3000000             mov eax, dword ptr [edi + 0xa3]
  2D3A  6467ff163100             call dword ptr fs:[0x31]
  2D40  ba05050000               mov edx, 0x505
  2D45  6467ff16bf01             call dword ptr fs:[0x1bf]
  2D4B  7504                     jne 0x2d51
  2D4D  c6461500                 mov byte ptr [esi + 0x15], 0
  2D51  c3                       ret 

; ==== 2D52: Second stone face (script 2D52) [ported] (army03-faceb-2d52)
  2D52  84e4                     test ah, ah
  2D54  7406                     je 0x2d5c
  2D56  80fc01                   cmp ah, 1
  2D59  740e                     je 0x2d69
  2D5B  c3                       ret 
  2D5C  c6471500                 mov byte ptr [edi + 0x15], 0
  2D60  83470810                 add dword ptr [edi + 8], 0x10
  2D64  83470404                 add dword ptr [edi + 4], 4
  2D68  c3                       ret 
  2D69  807e1500                 cmp byte ptr [esi + 0x15], 0
  2D6D  752c                     jne 0x2d9b
  2D6F  6467f60610003f           test byte ptr fs:[0x10], 0x3f
  2D76  0f859c000000             jne 0x2e18
  2D7C  ba05050000               mov edx, 0x505
  2D81  6467ff16bf01             call dword ptr fs:[0x1bf]
  2D87  0f848b000000             je 0x2e18
  2D8D  c6461501                 mov byte ptr [esi + 0x15], 1
  2D91  c6460f00                 mov byte ptr [esi + 0xf], 0
  2D95  66c746014001             mov word ptr [esi + 1], 0x140
  2D9B  6467f606100003           test byte ptr fs:[0x10], 3
  2DA2  7574                     jne 0x2e18
  2DA4  807e1501                 cmp byte ptr [esi + 0x15], 1
  2DA8  7541                     jne 0x2deb
  2DAA  66ff4601                 inc word ptr [esi + 1]
  2DAE  66817e015401             cmp word ptr [esi + 1], 0x154
  2DB4  7606                     jbe 0x2dbc
  2DB6  66c746014b01             mov word ptr [esi + 1], 0x14b
  2DBC  fe460f                   inc byte ptr [esi + 0xf]
  2DBF  807e0f0a                 cmp byte ptr [esi + 0xf], 0xa
  2DC3  7512                     jne 0x2dd7
  2DC5  6467ff166d00             call dword ptr fs:[0x6d]
  2DCB  8b87a3000000             mov eax, dword ptr [edi + 0xa3]
  2DD1  6467ff163100             call dword ptr fs:[0x31]
  2DD7  807e0f3c                 cmp byte ptr [esi + 0xf], 0x3c
  2DDB  723b                     jb 0x2e18
  2DDD  c6461502                 mov byte ptr [esi + 0x15], 2
  2DE1  c6460f0b                 mov byte ptr [esi + 0xf], 0xb
  2DE5  66c746014b01             mov word ptr [esi + 1], 0x14b
  2DEB  807e1502                 cmp byte ptr [esi + 0x15], 2
  2DEF  750d                     jne 0x2dfe
  2DF1  66ff4e01                 dec word ptr [esi + 1]
  2DF5  fe4e0f                   dec byte ptr [esi + 0xf]
  2DF8  751e                     jne 0x2e18
  2DFA  c6461503                 mov byte ptr [esi + 0x15], 3
  2DFE  6467f60610003f           test byte ptr fs:[0x10], 0x3f
  2E05  7511                     jne 0x2e18
  2E07  ba05050000               mov edx, 0x505
  2E0C  6467ff16bf01             call dword ptr fs:[0x1bf]
  2E12  7504                     jne 0x2e18
  2E14  c6461500                 mov byte ptr [esi + 0x15], 0
  2E18  c3                       ret 

; ==== 2E19: Rockfall of a participant's quest (the mask from +12 of the participant) [ported] (army03-rockfallq-2e19)
  2E19  80fc01                   cmp ah, 1
  2E1C  0f8567d3ffff             jne 0x189
  2E22  6467ff166d00             call dword ptr fs:[0x6d]
  2E28  8a4603                   mov al, byte ptr [esi + 3]
  2E2B  6467ff16b701             call dword ptr fs:[0x1b7]
  2E31  8b4112                   mov eax, dword ptr [ecx + 0x12]
  2E34  81baf1190000cf070000     cmp dword ptr [edx + 0x19f1], 0x7cf
  2E3E  7702                     ja 0x2e42
  2E40  33c0                     xor eax, eax
  2E42  894622                   mov dword ptr [esi + 0x22], eax
  2E45  b401                     mov ah, 1
  2E47  e93dd3ffff               jmp 0x189

; ==== 2E4C: Mage discharge, effect type 0 of ARMY__03: the flash and the choice of the following effect (blast, fire, phantom) [ported] (wrk3-mage-spell-flash)
  2E4C  80fc01                   cmp ah, 1
  2E4F  0f84e3000000             je 0x2f38
  2E55  8bf7                     mov esi, edi
  2E57  8a4325                   mov al, byte ptr [ebx + 0x25]
  2E5A  83e007                   and eax, 7
  2E5D  c1e002                   shl eax, 2
  2E60  05f0000000               add eax, 0xf0
  2E65  66894703                 mov word ptr [edi + 3], ax
  2E69  c60700                   mov byte ptr [edi], 0
  2E6C  c6471602                 mov byte ptr [edi + 0x16], 2
  2E70  c6471704                 mov byte ptr [edi + 0x17], 4
  2E74  53                       push ebx
  2E75  51                       push ecx
  2E76  52                       push edx
  2E77  57                       push edi
  2E78  8bf3                     mov esi, ebx
  2E7A  6467ff166d00             call dword ptr fs:[0x6d]
  2E80  33db                     xor ebx, ebx
  2E82  33c0                     xor eax, eax
  2E84  80bc01cd00000000         cmp byte ptr [ecx + eax + 0xcd], 0
  2E8C  7415                     je 0x2ea3
  2E8E  80bc01cd00000010         cmp byte ptr [ecx + eax + 0xcd], 0x10
  2E96  740b                     je 0x2ea3
  2E98  80bc01cd00000013         cmp byte ptr [ecx + eax + 0xcd], 0x13
  2EA0  7401                     je 0x2ea3
  2EA2  43                       inc ebx
  2EA3  40                       inc eax
  2EA4  83f814                   cmp eax, 0x14
  2EA7  72db                     jb 0x2e84
  2EA9  8bc3                     mov eax, ebx
  2EAB  807e0e16                 cmp byte ptr [esi + 0xe], 0x16
  2EAF  720d                     jb 0x2ebe
  2EB1  b393                     mov bl, 0x93
  2EB3  807e310a                 cmp byte ptr [esi + 0x31], 0xa
  2EB7  7663                     jbe 0x2f1c
  2EB9  b803000000               mov eax, 3
  2EBE  b393                     mov bl, 0x93
  2EC0  807e0e03                 cmp byte ptr [esi + 0xe], 3
  2EC4  7456                     je 0x2f1c
  2EC6  b393                     mov bl, 0x93
  2EC8  807e0e20                 cmp byte ptr [esi + 0xe], 0x20
  2ECC  744e                     je 0x2f1c
  2ECE  83f801                   cmp eax, 1
  2ED1  7449                     je 0x2f1c
  2ED3  b308                     mov bl, 8
  2ED5  83f802                   cmp eax, 2
  2ED8  7442                     je 0x2f1c
  2EDA  6467ff160901             call dword ptr fs:[0x109]
  2EE0  a907000000               test eax, 7
  2EE5  7535                     jne 0x2f1c
  2EE7  b003                     mov al, 3
  2EE9  8a26                     mov ah, byte ptr [esi]
  2EEB  6467ff166b01             call dword ptr fs:[0x16b]
  2EF1  7427                     je 0x2f1a
  2EF3  86df                     xchg bh, bl
  2EF5  80c304                   add bl, 4
  2EF8  80e307                   and bl, 7
  2EFB  53                       push ebx
  2EFC  8ad8                     mov bl, al
  2EFE  8ac4                     mov al, ah
  2F00  8a6603                   mov ah, byte ptr [esi + 3]
  2F03  6467ff164500             call dword ptr fs:[0x45]
  2F09  58                       pop eax
  2F0A  8bf7                     mov esi, edi
  2F0C  8bc6                     mov eax, esi
  2F0E  64672b060800             sub eax, dword ptr fs:[8]
  2F14  6467ff169b01             call dword ptr fs:[0x19b]
  2F1A  b393                     mov bl, 0x93
  2F1C  5e                       pop esi
  2F1D  5a                       pop edx
  2F1E  59                       pop ecx
  2F1F  8a4601                   mov al, byte ptr [esi + 1]
  2F22  8a7e05                   mov bh, byte ptr [esi + 5]
  2F25  6467ff161900             call dword ptr fs:[0x19]
  2F2B  5b                       pop ebx
  2F2C  b800000000               mov eax, 0
  2F31  6467ff163500             call dword ptr fs:[0x35]
  2F37  c3                       ret 
  2F38  fe4e16                   dec byte ptr [esi + 0x16]
  2F3B  7510                     jne 0x2f4d
  2F3D  c6461602                 mov byte ptr [esi + 0x16], 2
  2F41  66ff4603                 inc word ptr [esi + 3]
  2F45  fe4e17                   dec byte ptr [esi + 0x17]
  2F48  7503                     jne 0x2f4d
  2F4A  c606ff                   mov byte ptr [esi], 0xff
  2F4D  c3                       ret 

; ==== 2F4E: Mage effect script 2F4E [ported] (army03-m2f4e-2f4e)
  2F4E  80fc01                   cmp ah, 1
  2F51  7419                     je 0x2f6c
  2F53  668b4301                 mov ax, word ptr [ebx + 1]
  2F57  66894703                 mov word ptr [edi + 3], ax
  2F5B  8a4303                   mov al, byte ptr [ebx + 3]
  2F5E  884702                   mov byte ptr [edi + 2], al
  2F61  c74718e8030000           mov dword ptr [edi + 0x18], 0x3e8
  2F68  c60701                   mov byte ptr [edi], 1
  2F6B  c3                       ret 
  2F6C  ff4e18                   dec dword ptr [esi + 0x18]
  2F6F  7503                     jne 0x2f74
  2F71  c606ff                   mov byte ptr [esi], 0xff
  2F74  c3                       ret 

; ==== 2F75: Mage blasts 2F75, 2FA7, 2FD9: the object hit hears a message [ported] (army03-mblast-2f75)
  2F75  53                       push ebx
  2F76  c607ff                   mov byte ptr [edi], 0xff
  2F79  8a4325                   mov al, byte ptr [ebx + 0x25]
  2F7C  83e007                   and eax, 7
  2F7F  50                       push eax
  2F80  32c0                     xor al, al
  2F82  8a6303                   mov ah, byte ptr [ebx + 3]
  2F85  8b4b04                   mov ecx, dword ptr [ebx + 4]
  2F88  8b5308                   mov edx, dword ptr [ebx + 8]
  2F8B  b302                     mov bl, 2
  2F8D  b701                     mov bh, 1
  2F8F  58                       pop eax
  2F90  5e                       pop esi
  2F91  32c0                     xor al, al
  2F93  6467ff167b01             call dword ptr fs:[0x17b]
  2F99  740b                     je 0x2fa6
  2F9B  b05e                     mov al, 0x5e
  2F9D  8a5703                   mov dl, byte ptr [edi + 3]
  2FA0  6467ff164301             call dword ptr fs:[0x143]
  2FA6  c3                       ret 
  2FA7  53                       push ebx
  2FA8  c607ff                   mov byte ptr [edi], 0xff
  2FAB  8a4325                   mov al, byte ptr [ebx + 0x25]
  2FAE  83e007                   and eax, 7
  2FB1  50                       push eax
  2FB2  32c0                     xor al, al
  2FB4  8a6303                   mov ah, byte ptr [ebx + 3]
  2FB7  8b4b04                   mov ecx, dword ptr [ebx + 4]
  2FBA  8b5308                   mov edx, dword ptr [ebx + 8]
  2FBD  b303                     mov bl, 3
  2FBF  b701                     mov bh, 1
  2FC1  58                       pop eax
  2FC2  5e                       pop esi
  2FC3  32c0                     xor al, al
  2FC5  6467ff167b01             call dword ptr fs:[0x17b]
  2FCB  740b                     je 0x2fd8
  2FCD  b062                     mov al, 0x62
  2FCF  8a5703                   mov dl, byte ptr [edi + 3]
  2FD2  6467ff164301             call dword ptr fs:[0x143]
  2FD8  c3                       ret 
  2FD9  53                       push ebx
  2FDA  c607ff                   mov byte ptr [edi], 0xff
  2FDD  8a4325                   mov al, byte ptr [ebx + 0x25]
  2FE0  83e007                   and eax, 7
  2FE3  50                       push eax
  2FE4  32c0                     xor al, al
  2FE6  8a6303                   mov ah, byte ptr [ebx + 3]
  2FE9  8b4b04                   mov ecx, dword ptr [ebx + 4]
  2FEC  8b5308                   mov edx, dword ptr [ebx + 8]
  2FEF  b306                     mov bl, 6
  2FF1  b701                     mov bh, 1
  2FF3  58                       pop eax
  2FF4  5e                       pop esi
  2FF5  32c0                     xor al, al
  2FF7  6467ff167b01             call dword ptr fs:[0x17b]
  2FFD  740b                     je 0x300a
  2FFF  b063                     mov al, 0x63
  3001  8a5703                   mov dl, byte ptr [edi + 3]
  3004  6467ff164301             call dword ptr fs:[0x143]
  300A  c3                       ret 

; ==== 300B: Mage spray (300B) and its prelude 307F [ported] (army03-mspray-300b)
  300B  80fc01                   cmp ah, 1
  300E  7415                     je 0x3025
  3010  c60705                   mov byte ptr [edi], 5
  3013  c6471614                 mov byte ptr [edi + 0x16], 0x14
  3017  8b4304                   mov eax, dword ptr [ebx + 4]
  301A  894707                   mov dword ptr [edi + 7], eax
  301D  8b4308                   mov eax, dword ptr [ebx + 8]
  3020  89470c                   mov dword ptr [edi + 0xc], eax
  3023  8bf7                     mov esi, edi
  3025  6467f606100003           test byte ptr fs:[0x10], 3
  302C  7550                     jne 0x307e
  302E  6467ff160901             call dword ptr fs:[0x109]
  3034  0fbec0                   movsx eax, al
  3037  03c0                     add eax, eax
  3039  8b4e07                   mov ecx, dword ptr [esi + 7]
  303C  03c8                     add ecx, eax
  303E  64673b0e0400             cmp ecx, dword ptr fs:[4]
  3044  7330                     jae 0x3076
  3046  6467ff160d01             call dword ptr fs:[0x10d]
  304C  0fbec0                   movsx eax, al
  304F  03c0                     add eax, eax
  3051  8b560c                   mov edx, dword ptr [esi + 0xc]
  3054  03d0                     add edx, eax
  3056  64673b160000             cmp edx, dword ptr fs:[0]
  305C  7318                     jae 0x3076
  305E  6467ff160d01             call dword ptr fs:[0x10d]
  3064  2407                     and al, 7
  3066  50                       push eax
  3067  8a4601                   mov al, byte ptr [esi + 1]
  306A  bb14010000               mov ebx, 0x114
  306F  6467ff161900             call dword ptr fs:[0x19]
  3075  58                       pop eax
  3076  fe4e16                   dec byte ptr [esi + 0x16]
  3079  7503                     jne 0x307e
  307B  c606ff                   mov byte ptr [esi], 0xff
  307E  c3                       ret 
  307F  53                       push ebx
  3080  c607ff                   mov byte ptr [edi], 0xff
  3083  8a4325                   mov al, byte ptr [ebx + 0x25]
  3086  83e007                   and eax, 7
  3089  50                       push eax
  308A  32c0                     xor al, al
  308C  8a6303                   mov ah, byte ptr [ebx + 3]
  308F  8b4b04                   mov ecx, dword ptr [ebx + 4]
  3092  8b5308                   mov edx, dword ptr [ebx + 8]
  3095  b307                     mov bl, 7
  3097  b701                     mov bh, 1
  3099  58                       pop eax
  309A  5b                       pop ebx
  309B  e970ffffff               jmp 0x3010

; ==== 30A0: Mage effect script 30A0 [ported] (army03-m30a0-30a0)
  30A0  80fc01                   cmp ah, 1
  30A3  7423                     je 0x30c8
  30A5  8bf7                     mov esi, edi
  30A7  6467ff16a100             call dword ptr fs:[0xa1]
  30AD  8bfe                     mov edi, esi
  30AF  3c02                     cmp al, 2
  30B1  741a                     je 0x30cd
  30B3  3c01                     cmp al, 1
  30B5  7416                     je 0x30cd
  30B7  66c747031b01             mov word ptr [edi + 3], 0x11b
  30BD  c60707                   mov byte ptr [edi], 7
  30C0  c74718e8030000           mov dword ptr [edi + 0x18], 0x3e8
  30C7  c3                       ret 
  30C8  ff4e18                   dec dword ptr [esi + 0x18]
  30CB  7503                     jne 0x30d0
  30CD  c606ff                   mov byte ptr [esi], 0xff
  30D0  c3                       ret 

; ==== 30D1: Mage blast, effect type 8: BD0F around the point, side = distance in cells (1..3) [ported] (wrk3-mage-spell-blast)
  30D1  8b4f07                   mov ecx, dword ptr [edi + 7]
  30D4  8b570c                   mov edx, dword ptr [edi + 0xc]
  30D7  8b4304                   mov eax, dword ptr [ebx + 4]
  30DA  8b5b08                   mov ebx, dword ptr [ebx + 8]
  30DD  2bc1                     sub eax, ecx
  30DF  7902                     jns 0x30e3
  30E1  f7d8                     neg eax
  30E3  2bda                     sub ebx, edx
  30E5  7902                     jns 0x30e9
  30E7  f7db                     neg ebx
  30E9  3bc3                     cmp eax, ebx
  30EB  7702                     ja 0x30ef
  30ED  8bc3                     mov eax, ebx
  30EF  c1e805                   shr eax, 5
  30F2  7502                     jne 0x30f6
  30F4  fec0                     inc al
  30F6  3c03                     cmp al, 3
  30F8  7602                     jbe 0x30fc
  30FA  b003                     mov al, 3
  30FC  c1e905                   shr ecx, 5
  30FF  c1ea05                   shr edx, 5
  3102  8aea                     mov ch, dl
  3104  8ad0                     mov dl, al
  3106  8af0                     mov dh, al
  3108  c607ff                   mov byte ptr [edi], 0xff
  310B  b014                     mov al, 0x14
  310D  b402                     mov ah, 2
  310F  b307                     mov bl, 7
  3111  6467ff166900             call dword ptr fs:[0x69]
  3117  c3                       ret 

; ==== 3118: Mage spray preludes 3118, 3139, 315A, 317B [ported] (army03-mspray2-3118)
  3118  53                       push ebx
  3119  c607ff                   mov byte ptr [edi], 0xff
  311C  8a4325                   mov al, byte ptr [ebx + 0x25]
  311F  83e007                   and eax, 7
  3122  50                       push eax
  3123  32c0                     xor al, al
  3125  8a6303                   mov ah, byte ptr [ebx + 3]
  3128  8b4b04                   mov ecx, dword ptr [ebx + 4]
  312B  8b5308                   mov edx, dword ptr [ebx + 8]
  312E  b308                     mov bl, 8
  3130  b701                     mov bh, 1
  3132  58                       pop eax
  3133  5b                       pop ebx
  3134  e9d7feffff               jmp 0x3010
  3139  53                       push ebx
  313A  c607ff                   mov byte ptr [edi], 0xff
  313D  8a4325                   mov al, byte ptr [ebx + 0x25]
  3140  83e007                   and eax, 7
  3143  50                       push eax
  3144  32c0                     xor al, al
  3146  8a6303                   mov ah, byte ptr [ebx + 3]
  3149  8b4b04                   mov ecx, dword ptr [ebx + 4]
  314C  8b5308                   mov edx, dword ptr [ebx + 8]
  314F  b309                     mov bl, 9
  3151  b701                     mov bh, 1
  3153  58                       pop eax
  3154  5b                       pop ebx
  3155  e9b6feffff               jmp 0x3010
  315A  53                       push ebx
  315B  c607ff                   mov byte ptr [edi], 0xff
  315E  8a4325                   mov al, byte ptr [ebx + 0x25]
  3161  83e007                   and eax, 7
  3164  50                       push eax
  3165  32c0                     xor al, al
  3167  8a6303                   mov ah, byte ptr [ebx + 3]
  316A  8b4b04                   mov ecx, dword ptr [ebx + 4]
  316D  8b5308                   mov edx, dword ptr [ebx + 8]
  3170  b30a                     mov bl, 0xa
  3172  b701                     mov bh, 1
  3174  58                       pop eax
  3175  5b                       pop ebx
  3176  e995feffff               jmp 0x3010
  317B  53                       push ebx
  317C  c607ff                   mov byte ptr [edi], 0xff
  317F  8a4325                   mov al, byte ptr [ebx + 0x25]
  3182  83e007                   and eax, 7
  3185  50                       push eax
  3186  32c0                     xor al, al
  3188  8a6303                   mov ah, byte ptr [ebx + 3]
  318B  8b4b04                   mov ecx, dword ptr [ebx + 4]
  318E  8b5308                   mov edx, dword ptr [ebx + 8]
  3191  b305                     mov bl, 5
  3193  b701                     mov bh, 1
  3195  58                       pop eax
  3196  5b                       pop ebx
  3197  e974feffff               jmp 0x3010

; ==== 319C: Mage wall clearing (319C, 31D0) [ported] (army03-mclear-319c)
  319C  c607ff                   mov byte ptr [edi], 0xff
  319F  53                       push ebx
  31A0  b017                     mov al, 0x17
  31A2  8a23                     mov ah, byte ptr [ebx]
  31A4  8a5b03                   mov bl, byte ptr [ebx + 3]
  31A7  32ff                     xor bh, bh
  31A9  6467ff164f01             call dword ptr fs:[0x14f]
  31AF  5e                       pop esi
  31B0  751d                     jne 0x31cf
  31B2  b703                     mov bh, 3
  31B4  b005                     mov al, 5
  31B6  8a26                     mov ah, byte ptr [esi]
  31B8  b306                     mov bl, 6
  31BA  53                       push ebx
  31BB  6467ff164f01             call dword ptr fs:[0x14f]
  31C1  5b                       pop ebx
  31C2  7407                     je 0x31cb
  31C4  c7472200000000           mov dword ptr [edi + 0x22], 0
  31CB  fecf                     dec bh
  31CD  79e5                     jns 0x31b4
  31CF  c3                       ret 
  31D0  c607ff                   mov byte ptr [edi], 0xff
  31D3  53                       push ebx
  31D4  b016                     mov al, 0x16
  31D6  8a23                     mov ah, byte ptr [ebx]
  31D8  8a5b03                   mov bl, byte ptr [ebx + 3]
  31DB  32ff                     xor bh, bh
  31DD  6467ff164f01             call dword ptr fs:[0x14f]
  31E3  5e                       pop esi
  31E4  74cc                     je 0x31b2
  31E6  c3                       ret 

; ==== 31E7: Mage effect script 31E7 [ported] (army03-m31e7-31e7)
  31E7  80fc01                   cmp ah, 1
  31EA  7447                     je 0x3233
  31EC  53                       push ebx
  31ED  8bf7                     mov esi, edi
  31EF  6467ff16a100             call dword ptr fs:[0xa1]
  31F5  5b                       pop ebx
  31F6  7409                     je 0x3201
  31F8  f7424002000000           test dword ptr [edx + 0x40], 2
  31FF  7504                     jne 0x3205
  3201  3c02                     cmp al, 2
  3203  7443                     je 0x3248
  3205  8bfe                     mov edi, esi
  3207  66c747039d02             mov word ptr [edi + 3], 0x29d
  320D  8a4303                   mov al, byte ptr [ebx + 3]
  3210  884702                   mov byte ptr [edi + 2], al
  3213  8a4325                   mov al, byte ptr [ebx + 0x25]
  3216  83e006                   and eax, 6
  3219  8d04459d020000           lea eax, [eax*2 + 0x29d]
  3220  66894703                 mov word ptr [edi + 3], ax
  3224  c7471858020000           mov dword ptr [edi + 0x18], 0x258
  322B  c6070f                   mov byte ptr [edi], 0xf
  322E  c6471704                 mov byte ptr [edi + 0x17], 4
  3232  c3                       ret 
  3233  ff4e18                   dec dword ptr [esi + 0x18]
  3236  7513                     jne 0x324b
  3238  c7461858020000           mov dword ptr [esi + 0x18], 0x258
  323F  66ff4603                 inc word ptr [esi + 3]
  3243  fe4e17                   dec byte ptr [esi + 0x17]
  3246  7503                     jne 0x324b
  3248  c606ff                   mov byte ptr [esi], 0xff
  324B  c3                       ret 

; ==== 324C: Mage explosion 324C (kind 10h): fragments and the 6x6 field of strikes [ported] (army__03-rest-324c)
  324C  80fc01                   cmp ah, 1
  324F  740a                     je 0x325b
  3251  c60710                   mov byte ptr [edi], 0x10
  3254  66c747032b03             mov word ptr [edi + 3], 0x32b
  325A  c3                       ret 
  325B  6467f606100001           test byte ptr fs:[0x10], 1
  3262  0f85d1000000             jne 0x3339
  3268  66817e033003             cmp word ptr [esi + 3], 0x330
  326E  0f85b6000000             jne 0x332a
  3274  b00a                     mov al, 0xa
  3276  50                       push eax
  3277  8b4e07                   mov ecx, dword ptr [esi + 7]
  327A  81c1c8000000             add ecx, 0xc8
  3280  8b560c                   mov edx, dword ptr [esi + 0xc]
  3283  81eac8000000             sub edx, 0xc8
  3289  6467ff160901             call dword ptr fs:[0x109]
  328F  0580000000               add eax, 0x80
  3294  2bc8                     sub ecx, eax
  3296  6467ff160d01             call dword ptr fs:[0x10d]
  329C  0580000000               add eax, 0x80
  32A1  03d0                     add edx, eax
  32A3  52                       push edx
  32A4  51                       push ecx
  32A5  50                       push eax
  32A6  8a4601                   mov al, byte ptr [esi + 1]
  32A9  b312                     mov bl, 0x12
  32AB  b701                     mov bh, 1
  32AD  8b4e07                   mov ecx, dword ptr [esi + 7]
  32B0  83c120                   add ecx, 0x20
  32B3  8b560c                   mov edx, dword ptr [esi + 0xc]
  32B6  6467ff161900             call dword ptr fs:[0x19]
  32BC  58                       pop eax
  32BD  59                       pop ecx
  32BE  5a                       pop edx
  32BF  58                       pop eax
  32C0  fec8                     dec al
  32C2  75b2                     jne 0x3276
  32C4  b406                     mov ah, 6
  32C6  8b560c                   mov edx, dword ptr [esi + 0xc]
  32C9  83ea32                   sub edx, 0x32
  32CC  b006                     mov al, 6
  32CE  8b4e07                   mov ecx, dword ptr [esi + 7]
  32D1  83e93c                   sub ecx, 0x3c
  32D4  50                       push eax
  32D5  51                       push ecx
  32D6  52                       push edx
  32D7  80fc06                   cmp ah, 6
  32DA  7504                     jne 0x32e0
  32DC  3c04                     cmp al, 4
  32DE  7639                     jbe 0x3319
  32E0  b393                     mov bl, 0x93
  32E2  b701                     mov bh, 1
  32E4  6467ff161900             call dword ptr fs:[0x19]
  32EA  752d                     jne 0x3319
  32EC  803f13                   cmp byte ptr [edi], 0x13
  32EF  7428                     je 0x3319
  32F1  6467ff160901             call dword ptr fs:[0x109]
  32F7  a803                     test al, 3
  32F9  751e                     jne 0x3319
  32FB  6467ff160d01             call dword ptr fs:[0x10d]
  3301  83e01f                   and eax, 0x1f
  3304  284706                   sub byte ptr [edi + 6], al
  3307  c60713                   mov byte ptr [edi], 0x13
  330A  c64717ff                 mov byte ptr [edi + 0x17], 0xff
  330E  c6471eff                 mov byte ptr [edi + 0x1e], 0xff
  3312  c7471800000000           mov dword ptr [edi + 0x18], 0
  3319  5a                       pop edx
  331A  59                       pop ecx
  331B  58                       pop eax
  331C  83c120                   add ecx, 0x20
  331F  fec8                     dec al
  3321  75b1                     jne 0x32d4
  3323  83c220                   add edx, 0x20
  3326  fecc                     dec ah
  3328  75a2                     jne 0x32cc
  332A  66ff4603                 inc word ptr [esi + 3]
  332E  66817e033f03             cmp word ptr [esi + 3], 0x33f
  3334  7503                     jne 0x3339
  3336  c606ff                   mov byte ptr [esi], 0xff
  3339  c3                       ret 

; ==== 333A: Mage effect script 333A [ported] (army03-m333a-333a)
  333A  80fc01                   cmp ah, 1
  333D  7411                     je 0x3350
  333F  66c74703a303             mov word ptr [edi + 3], 0x3a3
  3345  c7471800040000           mov dword ptr [edi + 0x18], 0x400
  334C  c60711                   mov byte ptr [edi], 0x11
  334F  c3                       ret 
  3350  66817e03bc03             cmp word ptr [esi + 3], 0x3bc
  3356  740d                     je 0x3365
  3358  6467f606100003           test byte ptr fs:[0x10], 3
  335F  7504                     jne 0x3365
  3361  66ff4603                 inc word ptr [esi + 3]
  3365  ff4e18                   dec dword ptr [esi + 0x18]
  3368  7503                     jne 0x336d
  336A  c606ff                   mov byte ptr [esi], 0xff
  336D  c3                       ret 

; ==== 336E: Mage effect script 336E [ported] (army03-m336e-336e)
  336E  80fc01                   cmp ah, 1
  3371  7425                     je 0x3398
  3373  c60712                   mov byte ptr [edi], 0x12
  3376  66c74703ad02             mov word ptr [edi + 3], 0x2ad
  337C  6467ff160901             call dword ptr fs:[0x109]
  3382  83e007                   and eax, 7
  3385  66014703                 add word ptr [edi + 3], ax
  3389  b305                     mov bl, 5
  338B  6467ff162900             call dword ptr fs:[0x29]
  3391  66c747200000             mov word ptr [edi + 0x20], 0
  3397  c3                       ret 
  3398  8346180a                 add dword ptr [esi + 0x18], 0xa
  339C  7807                     js 0x33a5
  339E  c7461800000000           mov dword ptr [esi + 0x18], 0
  33A5  836e1c0a                 sub dword ptr [esi + 0x1c], 0xa
  33A9  7907                     jns 0x33b2
  33AB  c7461c00000000           mov dword ptr [esi + 0x1c], 0
  33B2  b808030000               mov eax, 0x308
  33B7  6467ff16a900             call dword ptr fs:[0xa9]
  33BD  751d                     jne 0x33dc
  33BF  6467ff16a500             call dword ptr fs:[0xa5]
  33C5  7415                     je 0x33dc
  33C7  6467f606100003           test byte ptr fs:[0x10], 3
  33CE  75c7                     jne 0x3397
  33D0  66ff4603                 inc word ptr [esi + 3]
  33D4  66817e03bc02             cmp word ptr [esi + 3], 0x2bc
  33DA  72bb                     jb 0x3397
  33DC  c606ff                   mov byte ptr [esi], 0xff
  33DF  c3                       ret 

; ==== 33E0: Mage effect script 33E0 [ported] (army03-m33e0-33e0)
  33E0  80fc01                   cmp ah, 1
  33E3  7414                     je 0x33f9
  33E5  887f16                   mov byte ptr [edi + 0x16], bh
  33E8  0fb6db                   movzx ebx, bl
  33EB  81c33f030000             add ebx, 0x33f
  33F1  66895f03                 mov word ptr [edi + 3], bx
  33F5  c60713                   mov byte ptr [edi], 0x13
  33F8  c3                       ret 
  33F9  6467f606100001           test byte ptr fs:[0x10], 1
  3400  750c                     jne 0x340e
  3402  66ff4603                 inc word ptr [esi + 3]
  3406  fe4e16                   dec byte ptr [esi + 0x16]
  3409  7503                     jne 0x340e
  340B  c606ff                   mov byte ptr [esi], 0xff
  340E  c3                       ret 

; ==== 340F: Mage effect script 340F [ported] (army03-m340f-340f)
  340F  80fc01                   cmp ah, 1
  3412  743a                     je 0x344e
  3414  8bf7                     mov esi, edi
  3416  8ac3                     mov al, bl
  3418  83e007                   and eax, 7
  341B  c1e002                   shl eax, 2
  341E  05f0000000               add eax, 0xf0
  3423  66894703                 mov word ptr [edi + 3], ax
  3427  c60714                   mov byte ptr [edi], 0x14
  342A  c6471602                 mov byte ptr [edi + 0x16], 2
  342E  c6471704                 mov byte ptr [edi + 0x17], 4
  3432  b393                     mov bl, 0x93
  3434  8a4701                   mov al, byte ptr [edi + 1]
  3437  8a7f05                   mov bh, byte ptr [edi + 5]
  343A  8bf7                     mov esi, edi
  343C  6467ff161900             call dword ptr fs:[0x19]
  3442  b800000000               mov eax, 0
  3447  6467ff163500             call dword ptr fs:[0x35]
  344D  c3                       ret 
  344E  fe4e16                   dec byte ptr [esi + 0x16]
  3451  7510                     jne 0x3463
  3453  c6461602                 mov byte ptr [esi + 0x16], 2
  3457  66ff4603                 inc word ptr [esi + 3]
  345B  fe4e17                   dec byte ptr [esi + 0x17]
  345E  7503                     jne 0x3463
  3460  c606ff                   mov byte ptr [esi], 0xff
  3463  c3                       ret 
