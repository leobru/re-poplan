* POPLAN 32535..32552: Procedure group 32535..32552; Compiler
* continuation cluster; Remaining resident image, part 1;
* Remaining resident image, part 2; Remaining resident image,
* part 3
* Labels mark the original words; module placement is fixed.
P32535 СТАРТ '32535'
 М
 Б
PCMP1 ВНЕШ A03637
PWORK ВНЕШ A17070
WORK03 ВНЕШ (WORK03,)
P25427 ВНЕШ (P25427,)
A32535 УИА A32535(М10)
 СЧИ М15
 УПОТР A32535(М10)
 СЧМ A32550
 МОДА WORK03
 ЗП
 ПВ P25427(М15)
 УИА A32535(М10)
 МОДА A03637
 СЧ
 НТЖ A32552
 ПЕ A32546
 СЧ A32551
 МОДА WORK03
 ЗП
 МОДА
 ПВ A17070(М15)
 МОДА
 ПВ P25427(М15)
A32546 СЧ (М17)
 УИ М15
 ПБ (М15)
* конд п'2000'
 ОТМЕН (М10)
A32550 КОНД В'0000000200000000'
* конд п'1000'
A32551 КОНД В'0000000100000000'
A32552 КОНД В'6440000000002304'
 ФИНИШ
