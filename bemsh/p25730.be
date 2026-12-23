* POPLAN 25730..25754: Procedure group 25730..25754; Compiler
* continuation cluster; Remaining resident image, part 1;
* Remaining resident image, part 2; Remaining resident image,
* part 3
* Labels mark the original words; module placement is fixed.
P25730 СТАРТ '25730'
 М
 Б
PDICT ВНЕШ A01400
PCALL ВНЕШ A02750
CALL02 ВНЕШ (CALL02,),A03277
P05207 ВНЕШ (P05207,),A05211
P11102 ВНЕШ A11464
A25730 СЧИМ М1
 СЧИМ М15
 СЧИМ М2
 СЧИМ М3
 ЗП (М17)
 УИА A25730(М1)
 СЧ -5(М17)
 ПВ CALL02(М15)
 МОДА A01400+611
 СЧ
 МОДА
 ПВ A02750(М15)
 МОДА
 ПВ A03277(М15)
 УИ М2
 СЧИ М2
 МОДА
 ПВ A11464(М15)
 УПОТР A25730(М1)
 ЗП A25754
 УИ М3
A25742 ПИО A25750(М2)
 СЛИА -1(М2)
 СЛИА '1'(М3)
 СЧ -5(М17)
 МОДА
 ПВ P05207(М15)
 ЗП (М3)
 СЧ -5(М17)
 МОДА
 ПВ A05211(М15)
 ЗП -5(М17)
 ПБ A25742
A25750 СЧ A25754
 ЗП -5(М17)
 СЧ (М17)
 УИМ М3
 УИМ М2
 УИМ М15
 УИМ М1
 ПБ (М15)
 ОТМЕН (М1)
A25754 КОНД В'0000000000000000'
 ФИНИШ
