* POPLAN 12630..12634: Procedure group 12630..12634; POPMESS and
* adjacent resident functions
* Labels mark the original words; module placement is fixed.
P12630 СТАРТ '12630'
 М
 Б
PCALL ВНЕШ A02764
P03206 ВНЕШ A03235
CALL02 ВНЕШ (CALL02,),A03277
PRUN1 ВНЕШ A07667
A12630 ПВ A03277(М15)
 ПВ CALL02(М15)
 ПВ CALL02(М15)
 УИА A07667(М16)
 УИА A03235(М15)
 ПБ A02764
 ПАМ 0
 ФИНИШ
