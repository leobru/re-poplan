* POPLAN 15765..16004: Procedure group 15765..16004; Resident
* routines 15000..15777; Record shifting and runtime functions
* Labels mark the original words; module placement is fixed.
P15765 СТАРТ '15765'
 М
 Б
 ЭКВИВ (A00003,'3'),(A00004,'4')
PCALL ВНЕШ A02750
P03206 ВНЕШ A03272,A03273
CALL02 ВНЕШ (CALL02,)
* 15765 SPECIAL_FUNCTION_DISPATCH
A15765 СЧИМ М1
 СЧИМ М3
 СЧИМ М4
 СЧИМ М15
 УИА A15765(М1)
 МОДА A03272
 СЧМ
 УПОТР A15765(М1)
 ЗП A16004
 МОД A03273
 СЧ A00004
 УИ М3
 ПИО A15777(М3)
 СЧ (М3)
 УИ М4
A15774 СЛИА -1(М4)
 ПИО A15777(М4)
 СЛИА '1'(М3)
 СЧ (М3)
 УИА A15774(М15)
 ПБ CALL02
A15777 СЧ
 ЗПМ A16004
 УИМ М15
 УИМ М4
 УИМ М3
 УИМ М1
 МОД A03273
 СЧ A00003
 ПБ A02750
 ОТМЕН (М1)
A16004 КОНД В'0000000000000000'
 ФИНИШ
