; ARMY__04.WRK 411 bytes, linear sweep (capstone), offsets object-relative

; ==== 0: Volcano script: pause, countdown and eruption effects [ported] (army04-volcano-0)
     0  84e4                     test ah, ah
     2  7406                     je 0xa
     4  80fc01                   cmp ah, 1
     7  7415                     je 0x1e
     9  c3                       ret 
     A  6467ff160901             call dword ptr fs:[0x109]
    10  83e00f                   and eax, 0xf
    13  c1e00a                   shl eax, 0xa
    16  894722                   mov dword ptr [edi + 0x22], eax
    19  c6471500                 mov byte ptr [edi + 0x15], 0
    1D  c3                       ret 
    1E  807e1500                 cmp byte ptr [esi + 0x15], 0
    22  7518                     jne 0x3c
    24  ff4e22                   dec dword ptr [esi + 0x22]
    27  7576                     jne 0x9f
    29  6467ff160901             call dword ptr fs:[0x109]
    2F  83e00f                   and eax, 0xf
    32  c1e00a                   shl eax, 0xa
    35  894622                   mov dword ptr [esi + 0x22], eax
    38  c6461501                 mov byte ptr [esi + 0x15], 1
    3C  ff4e22                   dec dword ptr [esi + 0x22]
    3F  74c9                     je 0xa
    41  6467ff160d01             call dword ptr fs:[0x10d]
    47  a91f000000               test eax, 0x1f
    4C  7551                     jne 0x9f
    4E  f746221f000000           test dword ptr [esi + 0x22], 0x1f
    55  7518                     jne 0x6f
    57  8a06                     mov al, byte ptr [esi]
    59  b301                     mov bl, 1
    5B  b700                     mov bh, 0
    5D  8b4e04                   mov ecx, dword ptr [esi + 4]
    60  8b5608                   mov edx, dword ptr [esi + 8]
    63  83c21b                   add edx, 0x1b
    66  83c101                   add ecx, 1
    69  6467ff161900             call dword ptr fs:[0x19]
    6F  8a06                     mov al, byte ptr [esi]
    71  b300                     mov bl, 0
    73  b701                     mov bh, 1
    75  8b4e04                   mov ecx, dword ptr [esi + 4]
    78  8b5608                   mov edx, dword ptr [esi + 8]
    7B  83c103                   add ecx, 3
    7E  6467ff161900             call dword ptr fs:[0x19]
    84  b904000000               mov ecx, 4
    89  51                       push ecx
    8A  8a06                     mov al, byte ptr [esi]
    8C  b302                     mov bl, 2
    8E  b701                     mov bh, 1
    90  8b4e04                   mov ecx, dword ptr [esi + 4]
    93  8b5608                   mov edx, dword ptr [esi + 8]
    96  6467ff161900             call dword ptr fs:[0x19]
    9C  59                       pop ecx
    9D  e2ea                     loop 0x89
    9F  c3                       ret 

; ==== A0: VolcanoScript [ported] (cx-c61-a0)
    A0  80fc01                   cmp ah, 1
    A3  7418                     je 0xbd
    A5  66c747030100             mov word ptr [edi + 3], 1
    AB  c60700                   mov byte ptr [edi], 0
    AE  c6471602                 mov byte ptr [edi + 0x16], 2
    B2  c6471723                 mov byte ptr [edi + 0x17], 0x23
    B6  c6471100                 mov byte ptr [edi + 0x11], 0
    BA  8bf7                     mov esi, edi
    BC  c3                       ret 
    BD  fe4e16                   dec byte ptr [esi + 0x16]
    C0  7510                     jne 0xd2
    C2  c6461602                 mov byte ptr [esi + 0x16], 2
    C6  66ff4603                 inc word ptr [esi + 3]
    CA  fe4e17                   dec byte ptr [esi + 0x17]
    CD  7503                     jne 0xd2
    CF  c606ff                   mov byte ptr [esi], 0xff
    D2  c3                       ret 

; ==== D3: VolcanoScript [ported] (cx-c61-d3)
    D3  80fc01                   cmp ah, 1
    D6  7412                     je 0xea
    D8  66c747032400             mov word ptr [edi + 3], 0x24
    DE  c60701                   mov byte ptr [edi], 1
    E1  c6471603                 mov byte ptr [edi + 0x16], 3
    E5  c6471714                 mov byte ptr [edi + 0x17], 0x14
    E9  c3                       ret 
    EA  fe4e16                   dec byte ptr [esi + 0x16]
    ED  751a                     jne 0x109
    EF  c6461603                 mov byte ptr [esi + 0x16], 3
    F3  807e1705                 cmp byte ptr [esi + 0x17], 5
    F7  7704                     ja 0xfd
    F9  c64616dc                 mov byte ptr [esi + 0x16], 0xdc
    FD  66ff4603                 inc word ptr [esi + 3]
   101  fe4e17                   dec byte ptr [esi + 0x17]
   104  7503                     jne 0x109
   106  c606ff                   mov byte ptr [esi], 0xff
   109  c3                       ret 

; ==== 10A: VolcanoScript [ported] (cx-c61-10a)
   10A  80fc01                   cmp ah, 1
   10D  742e                     je 0x13d
   10F  6467ff160901             call dword ptr fs:[0x109]
   115  a801                     test al, 1
   117  b838000000               mov eax, 0x38
   11C  7505                     jne 0x123
   11E  b848000000               mov eax, 0x48
   123  66894703                 mov word ptr [edi + 3], ax
   127  c60702                   mov byte ptr [edi], 2
   12A  c6471600                 mov byte ptr [edi + 0x16], 0
   12E  c6471706                 mov byte ptr [edi + 0x17], 6
   132  b005                     mov al, 5
   134  b304                     mov bl, 4
   136  6467ff16ad00             call dword ptr fs:[0xad]
   13C  c3                       ret 
   13D  807e1600                 cmp byte ptr [esi + 0x16], 0
   141  7542                     jne 0x185
   143  6467f606100001           test byte ptr fs:[0x10], 1
   14A  7512                     jne 0x15e
   14C  66ff4603                 inc word ptr [esi + 3]
   150  fe4e17                   dec byte ptr [esi + 0x17]
   153  7509                     jne 0x15e
   155  66836e0306               sub word ptr [esi + 3], 6
   15A  c6461706                 mov byte ptr [esi + 0x17], 6
   15E  6467ff16a500             call dword ptr fs:[0xa5]
   164  7534                     jne 0x19a
   166  b00a                     mov al, 0xa
   168  b403                     mov ah, 3
   16A  6467ff16a900             call dword ptr fs:[0xa9]
   170  3c02                     cmp al, 2
   172  7423                     je 0x197
   174  c6461601                 mov byte ptr [esi + 0x16], 1
   178  0fb64617                 movzx eax, byte ptr [esi + 0x17]
   17C  66014603                 add word ptr [esi + 3], ax
   180  c646170a                 mov byte ptr [esi + 0x17], 0xa
   184  c3                       ret 
   185  6467f606100001           test byte ptr fs:[0x10], 1
   18C  750c                     jne 0x19a
   18E  66ff4603                 inc word ptr [esi + 3]
   192  fe4e17                   dec byte ptr [esi + 0x17]
   195  7503                     jne 0x19a
   197  c606ff                   mov byte ptr [esi], 0xff
   19A  c3                       ret 
