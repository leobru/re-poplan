* POPLAN / MONITOR-80 3.7 bridge. Registers are octal.
* Fixed entries: 33064 startup, 33065 card input, 33066 exit.
* MONCARD* is resolved by the Monitor linker, never by address.
PBRIDG СТАРТ '33064'
 М
 Б
PSTART ВНЕШ A01002
PDICT ВНЕШ A01400
PCOD02 ВНЕШ (PCOD02,)
P07472 ВНЕШ A07473
P12304 ВНЕШ A12553
P20170 ВНЕШ A20377
P20666 ВНЕШ (P20666,)
RD ВНЕШД READ*
MC ВНЕШД MONCARD*
ST ВНЕШД STOP*
 ВХОДН PLST
 ВХОДН PLREAD
 ВХОДН PLXIT
PLST ПБ START
 МОДА
PLREAD ПБ CARD
 МОДА
PLXIT ПБ PLEXIT
 МОДА
START МОДА CSTACK
 СЧ
 МОДА MONSP
 ЗП
 МОДА
 ПВ PCOD02(М15)
* Initialize CI/CUCHIN; batch also selects it as CHARIN.
 УИА CARD(М16)
 СЧИ М16
 МОДА TAG
 ИЛИ
 МОДА CARDVL
 ЗП
 МОДА A01400+115
 ЗП
 МОДА A20377
 СЧ
 ПЕ TELE
 МОДА CARDVL
 СЧ
 МОДА A01400+75
 ЗП
TELE ПАМ 0
 МОДА A01400+75
 СЧ
 МОДА P20666
 ЗП
 МОДА CARDVL
 СЧ
 МОДА MASK
 И
 СДА 64-24
 МОДА A12553
 ЗП
 ПБ A01002
* Keep all 15 POP registers while using Monitor's hardware
* stack.
CARD ПАМ 0
 СЧИ М1
 МОДА REGS+0
 ЗП
 СЧИ М2
 МОДА REGS+1
 ЗП
 СЧИ М3
 МОДА REGS+2
 ЗП
 СЧИ М4
 МОДА REGS+3
 ЗП
 СЧИ М5
 МОДА REGS+4
 ЗП
 СЧИ М6
 МОДА REGS+5
 ЗП
 СЧИ М7
 МОДА REGS+6
 ЗП
 СЧИ М10
 МОДА REGS+7
 ЗП
 СЧИ М11
 МОДА REGS+8
 ЗП
 СЧИ М12
 МОДА REGS+9
 ЗП
 СЧИ М13
 МОДА REGS+10
 ЗП
 СЧИ М14
 МОДА REGS+11
 ЗП
 СЧИ М15
 МОДА REGS+12
 ЗП
 СЧИ М16
 МОДА REGS+13
 ЗП
 СЧИ М17
 МОДА REGS+14
 ЗП
 МОДА PTR
 СЧ
 ПЕ HAVE
 МОДА MC
 СЧ
 МОДА ENDFIL
 НТЖ
 ПО EOF
 МОДА MC
 СЧ
 МОДА NEWNAM
 НТЖ
 ПО EOF
 МОДА MONSP
 СЧ
 УИ М17
 УИА BUFFER(М14)
 СЧИ М14
 ПВ RD(М15)
 СЧИ М17
 МОДА MONSP
 ЗП
* Search columns 80..1 backwards; preserve internal spaces.
 УИА BUFFER+13(М16)
 УИА 32(М14)
 УИА 80(М13)
TRIM СЧ (М16)
 СДА 64(М14)
 МОДА BYTE
 И
 МОДА SPACE
 НТЖ
 ПЕ TRMEND
 СЛИА -1(М13)
 ПИО TRMEND(М13)
 СЛИА 8(М14)
 СЧИ М14
 МОДА C48
 НТЖ
 ПЕ TRIM
 СЛИА -1(М16)
 УИА 0(М14)
 ПБ TRIM
TRMEND СЧИ М13
 МОДА LEFT
 ЗП
 УИА BUFFER(М16)
 СЧИ М16
 МОДА PTR
 ЗП
 МОДА C40
 СЧ
 МОДА SHIFT
 ЗП
HAVE ПАМ 0
 МОДА LEFT
 СЧ
 ПО LINEND
 УИ М13
 СЛИА -1(М13)
 СЧИ М13
 МОДА LEFT
 ЗП
 МОДА PTR
 СЧ
 УИ М16
 МОДА SHIFT
 СЧ
 УИ М14
 СЧ (М16)
 СДА 64(М14)
 МОДА BYTE
 И
 МОДА CHAR
 ЗП
 МОДА NL
 НТЖ
 ПО NEWLIN
 СЛИА -8(М14)
 ПИО ZEROSH(М14)
 СЧИ М14
 МОДА MASK
 И
 МОДА MINUS8
 НТЖ
 ПО NXTWRD
ZEROSH СЧИ М14
 МОДА SHIFT
 ЗП
 ПБ RETUR
NXTWRD СЛИА 1(М16)
 СЧИ М16
 МОДА PTR
 ЗП
 МОДА C40
 СЧ
 МОДА SHIFT
 ЗП
 ПБ RETUR
LINEND МОДА NL
 СЧ
 МОДА CHAR
 ЗП
NEWLIN СЧ
 МОДА PTR
 ЗП
 ПБ RETUR
EOF МОДА ENDCHR
 СЧ
 МОДА CHAR
 ЗП
* Resume the original CUCHIN return path with one ISO character.
RETUR ПАМ 0
 МОДА REGS+0
 СЧ
 УИ М1
 МОДА REGS+1
 СЧ
 УИ М2
 МОДА REGS+2
 СЧ
 УИ М3
 МОДА REGS+3
 СЧ
 УИ М4
 МОДА REGS+4
 СЧ
 УИ М5
 МОДА REGS+5
 СЧ
 УИ М6
 МОДА REGS+6
 СЧ
 УИ М7
 МОДА REGS+7
 СЧ
 УИ М10
 МОДА REGS+8
 СЧ
 УИ М11
 МОДА REGS+9
 СЧ
 УИ М12
 МОДА REGS+10
 СЧ
 УИ М13
 МОДА REGS+11
 СЧ
 УИ М14
 МОДА REGS+12
 СЧ
 УИ М15
 МОДА REGS+13
 СЧ
 УИ М16
 МОДА REGS+14
 СЧ
 УИ М17
 РЖ 3
 МОДА CHAR
 СЧ
 ПБ A07473
PLEXIT ПАМ 0
* Restore the Monitor stack and return via its normal STOP*.
 МОДА CSTACK
 СЧ
 УИ М17
 ПВ ST(М15)
* ISO *END F
ENDFIL КОНД В'1244251621020106'
* ISO *NAME (followed by a space)
NEWNAM КОНД В'1244710123242440'
ENDCHR КОНД В'136'
CSTACK КОНД В'73000'
TAG КОНД В'6600000000000000'
MASK КОНД В'77777'
BYTE КОНД В'377'
MINUS8 КОНД В'77770'
NL КОНД В'12'
C40 КОНД В'50'
C48 КОНД В'60'
SPACE КОНД В'40'
MONSP ПАМ 1
CARDVL ПАМ 1
PTR ПАМ 1
SHIFT ПАМ 1
CHAR ПАМ 1
LEFT ПАМ 1
REGS ПАМ 15
BUFFER ПАМ 25
 ФИНИШ
