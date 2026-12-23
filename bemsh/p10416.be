* POPLAN 10416..10420: Procedure group 10416..10420; Resident
* routines 10000..10777; Resident routines 11000..11777
* Labels mark the original words; module placement is fixed.
P10416 СТАРТ '10416'
 М
 Б
PDICT ВНЕШ A01400
PCALL ВНЕШ A02767
P03206 ВНЕШ A03235
A10416 УИА A01400+471(М16)
 ПВ A02767(М15)
 УИА A01400+475(М16)
 УИА A03235(М15)
 ПБ A02767
 ПАМ 0
 ФИНИШ
