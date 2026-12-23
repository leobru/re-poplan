* POPLAN 20564..20572: Procedure group 20564..20572; Supervisor,
* activation and console services
* Labels mark the original words; module placement is fixed.
P20564 СТАРТ '20564'
 М
 Б
P20144 ВНЕШ A20150
 ВХОДН A20571
 ВХОДН A20572
* 20564 SUPERVISOR_TRANSFER
A20564 УИА A20564(М10)
 Э67 '5'(М10)
 ПБ A20150
 ПАМ 0
 МОДА
 Э67 '6'(М10)
 ПБ A20150
 ПАМ 0
 ПБ (М15)
A20571 КОНД В'0002056644000000'
A20572 КОНД В'0002057040000000'
 ФИНИШ
