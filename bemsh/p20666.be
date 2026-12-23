* POPLAN 20666..20673: Procedure group 20666..20673; Supervisor,
* activation and console services
* Labels mark the original words; module placement is fixed.
P20666 СТАРТ '20666'
 М
 Б
P16341 ВНЕШ (P16341,)
 ВХОДН A20673
A20666 КОНД В'6500000000000000'
 ПВ P16341(М15)
A20670 КОНД В'6400000000000012'
A20671 КОНД В'6400000000000012'
A20672 КОНД В'6400000000000012'
* 20673 RETURN
A20673 ПБ (М15)
 ПАМ 0
 ФИНИШ
