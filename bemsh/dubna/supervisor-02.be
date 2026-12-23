* POPLAN 20715..20723: Procedure group 20715..20723; Supervisor,
* activation and console services
* Labels mark the original words; module placement is fixed.
SUPV02 СТАРТ '20715'
 М
 Б
PBRIDG ВНЕШ PLXIT
PRUN1 ВНЕШ A07533
PWORK ВНЕШ A17010
P20170 ВНЕШ A20376
P20456 ВНЕШ A20475
PLIB ВНЕШ A25223
P25346 ВНЕШ A25356
A20715 МОД A17010
 УИА '1'(М17)
 МОДА
 ПВ A07533(М15)
 МОДА A20376
 СЧ 1
 ПО A20721
 ПВ A25356(М15)
A20721 МОДА
 ПВ A25223(М15)
 МОДА
 ПВ A20475(М15)
 ПБ PLXIT
 МОДА
 ФИНИШ
