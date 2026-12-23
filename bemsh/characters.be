* POPLAN 21251..21263: Procedure group 21251..21263; Character
* conversion, tables and buffers; Resident helper code and
* associated data
* Labels mark the original words; module placement is fixed.
PCHAR СТАРТ '21251'
 М
 Б
P21264 ВНЕШ A21274,A21275
P25346 ВНЕШ (P25346,),A25370
 ВХОДН A21255
* 21251 CHAR_EXTRACT
A21251 СЧИ М15
 ЗП (М17)
 МОДА
 ПВ A25370(М15)
 СЧМ -2(М17)
 УИМ М15
 СЛИА -1(М17)
 ПБ A21274
* 21255 CHAR_INPUT
A21255 УИА A21251(М10)
 УПОТР A21251(М10)
 ЗП A21263
 СЧИ М15
 ЗП (М17)
 СЧ A21263
 ПВ A21275(М15)
* 21260 CHAR_FORWARD
A21260 МОДА
 ПВ P25346(М15)
* 21261 CHAR_RETURN
A21261 СЧ (М17)
 УИ М15
 ПБ (М15)
 ОТМЕН (М10)
A21263 КОНД В'0'
 ФИНИШ
