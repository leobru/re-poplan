# BEMSH code/data audit

Image SHA-256: `98307635094cc68ed6e4a6e733de3fd5c32d363dfeb2b6ee179ed131f5d88ef9`.

Independently analyzed entries: 299.
Executable words still hidden as KOND: 0.

Roots are ordinary function descriptors, complete stack-frame/self-base prologues,
semantic dispatch entries and image-matching raw execution checkpoints.
Each selected root is disassembled separately so a previously visited block
cannot discard the register context established by its prologue.

| Entry | Evidence |
|---|---|
| `01032` | function descriptor at 02077 |
| `02745` | function descriptor at 02477 |
| `02771` | function descriptor at 02742 |
| `03051` | function descriptor at 01633 |
| `03145` | function descriptor at 03144 |
| `03235` | function descriptor at 01703 |
| `03277` | function descriptor at 01627 |
| `03310` | function descriptor at 01733 |
| `03316` | function descriptor at 02127 |
| `03325` | function descriptor at 01753 |
| `03337` | function descriptor at 01457, function descriptor at 01533 |
| `03350` | function descriptor at 01677 |
| `03357` | function descriptor at 02203 |
| `03361` | function descriptor at 03345 |
| `03365` | function descriptor at 03354 |
| `03371` | function descriptor at 02057 |
| `03374` | function descriptor at 01453 |
| `03403` | function descriptor at 01743 |
| `03407` | function descriptor at 02063 |
| `03424` | function descriptor at 01447 |
| `03442` | function descriptor at 01727 |
| `04134` | function descriptor at 04133 |
| `04142` | function descriptor at 04141 |
| `04437` | function descriptor at 04436 |
| `04520` | function descriptor at 04517 |
| `06132` | function descriptor at 01767 |
| `06410` | function descriptor at 02017 |
| `06451` | function descriptor at 02623 |
| `06453` | function descriptor at 06446 |
| `06457` | function descriptor at 02677 |
| `06476` | function descriptor at 02567 |
| `06600` | function descriptor at 01737 |
| `06605` | function descriptor at 01757 |
| `06611` | function descriptor at 01763 |
| `06620` | function descriptor at 01407 |
| `06626` | function descriptor at 01403 |
| `06634` | function descriptor at 01413 |
| `06642` | function descriptor at 01417 |
| `06672` | function descriptor at 01423 |
| `06676` | function descriptor at 01433 |
| `06702` | function descriptor at 01427 |
| `06706` | function descriptor at 01437 |
| `06757` | function descriptor at 02613 |
| `06761` | function descriptor at 02607 |
| `06763` | function descriptor at 02523 |
| `06765` | function descriptor at 02503 |
| `06767` | function descriptor at 02557 |
| `06771` | function descriptor at 02533 |
| `06773` | function descriptor at 02617 |
| `07022` | function descriptor at 01443 |
| `07064` | function descriptor at 01663 |
| `07067` | function descriptor at 07061 |
| `07100` | function descriptor at 01473 |
| `07103` | function descriptor at 07075 |
| `07125` | function descriptor at 01537 |
| `07131` | function descriptor at 02513 |
| `07134` | function descriptor at 01463 |
| `07142` | function descriptor at 01573 |
| `07165` | function descriptor at 02467 |
| `07170` | function descriptor at 01577 |
| `07337` | function descriptor at 02603 |
| `07361` | function descriptor at 01467 |
| `07367` | function descriptor at 02137 |
| `07410` | function descriptor at 01503 |
| `07421` | function descriptor at 01477 |
| `07433` | function descriptor at 01507 |
| `07472` | function descriptor at 01563, function descriptor at 05366 |
| `07475` | function descriptor at 01517, function descriptor at 05365 |
| `07503` | image-matching raw coverage trace |
| `07514` | function descriptor at 01567, function descriptor at 05370 |
| `07601` | function descriptor at 02053 |
| `07603` | function descriptor at 02153 |
| `07620` | function descriptor at 02573 |
| `07622` | function descriptor at 02577 |
| `07667` | function descriptor at 02103 |
| `07773` | function descriptor at 02123 |
| `10052` | function descriptor at 01623 |
| `10071` | function descriptor at 01523 |
| `10113` | function descriptor at 01547 |
| `10144` | function descriptor at 02027 |
| `10152` | function descriptor at 10141 |
| `10161` | function descriptor at 01707 |
| `10217` | function descriptor at 01527 |
| `10226` | function descriptor at 02673 |
| `10235` | function descriptor at 02507 |
| `10257` | function descriptor at 01553, function descriptor at 01617 |
| `10266` | function descriptor at 10254 |
| `10277` | function descriptor at 01543 |
| `10305` | function descriptor at 01557 |
| `10350` | function descriptor at 01747 |
| `10365` | function descriptor at 02147 |
| `10402` | function descriptor at 02517 |
| `10416` | function descriptor at 10445 |
| `10421` | function descriptor at 02537 |
| `10463` | function descriptor at 01603 |
| `10513` | function descriptor at 10460 |
| `10527` | function descriptor at 01607 |
| `10535` | function descriptor at 01613 |
| `10564` | function descriptor at 02217 |
| `10574` | function descriptor at 01647 |
| `10604` | function descriptor at 01643 |
| `10614` | function descriptor at 01667 |
| `10627` | function descriptor at 10561 |
| `10633` | function descriptor at 10571 |
| `10637` | function descriptor at 10601 |
| `10643` | function descriptor at 10611 |
| `10725` | function descriptor at 01653 |
| `10737` | function descriptor at 01657 |
| `11027` | function descriptor at 01673 |
| `11051` | function descriptor at 11040 |
| `11053` | function descriptor at 01713 |
| `11102` | function descriptor at 02133 |
| `11432` | function descriptor at 02543 |
| `11506` | function descriptor at 01717, function descriptor at 12244 |
| `11524` | function descriptor at 02167, function descriptor at 12245 |
| `11531` | function descriptor at 11521 |
| `11553` | function descriptor at 02163 |
| `11746` | function descriptor at 01723 |
| `11755` | function descriptor at 02173 |
| `11756` | function descriptor at 11752 |
| `12022` | function descriptor at 01773 |
| `12036` | function descriptor at 01777 |
| `12040` | function descriptor at 02007 |
| `12063` | function descriptor at 02003 |
| `12071` | function descriptor at 02013 |
| `12125` | function descriptor at 02023 |
| `12145` | function descriptor at 02473 |
| `12164` | function descriptor at 02033, function descriptor at 12241 |
| `12246` | function descriptor at 02067 |
| `12304` | function descriptor at 02073 |
| `12517` | function descriptor at 12546 |
| `12630` | function descriptor at 02107 |
| `12635` | function descriptor at 02113 |
| `13362` | function descriptor at 02143 |
| `13451` | function descriptor at 02157 |
| `13454` | function descriptor at 02307 |
| `13506` | function descriptor at 13505 |
| `13526` | function descriptor at 02527 |
| `14556` | function descriptor at 14555 |
| `14651` | function descriptor at 02547 |
| `15034` | function descriptor at 14224 |
| `15314` | function descriptor at 02553 |
| `15354` | function descriptor at 02563 |
| `15377` | function descriptor at 02667 |
| `15404` | reviewed 15377 computed-dispatch code |
| `15405` | reviewed 15377 computed-dispatch code |
| `15406` | reviewed 15377 computed-dispatch code |
| `15407` | reviewed 15377 computed-dispatch code |
| `15410` | reviewed 15377 computed-dispatch code |
| `15411` | reviewed 15377 computed-dispatch code |
| `15412` | reviewed 15377 computed-dispatch code |
| `15413` | reviewed 15377 computed-dispatch code |
| `15414` | reviewed 15377 computed-dispatch code |
| `15415` | reviewed 15377 computed-dispatch code |
| `15416` | reviewed 15377 computed-dispatch code |
| `15417` | reviewed 15377 computed-dispatch code |
| `15420` | reviewed 15377 computed-dispatch code |
| `15421` | reviewed 15377 computed-dispatch code |
| `15422` | reviewed 15377 computed-dispatch code |
| `15423` | reviewed 15377 computed-dispatch code |
| `15424` | reviewed 15377 computed-dispatch code |
| `15425` | reviewed 15377 computed-dispatch code |
| `15426` | reviewed 15377 computed-dispatch code |
| `15427` | reviewed 15377 computed-dispatch code |
| `15430` | reviewed 15377 computed-dispatch code |
| `15431` | reviewed 15377 computed-dispatch code |
| `15432` | reviewed 15377 computed-dispatch code |
| `15433` | reviewed 15377 computed-dispatch code |
| `15434` | reviewed 15377 computed-dispatch code |
| `15435` | reviewed 15377 computed-dispatch code |
| `15436` | reviewed 15377 computed-dispatch code |
| `15437` | reviewed 15377 computed-dispatch code |
| `15440` | reviewed 15377 computed-dispatch code |
| `15441` | reviewed 15377 computed-dispatch code |
| `15444` | reviewed 15377 computed-dispatch code |
| `15445` | reviewed 15377 computed-dispatch code |
| `15446` | reviewed 15377 computed-dispatch code |
| `15447` | reviewed 15377 computed-dispatch code |
| `15450` | reviewed 15377 computed-dispatch code |
| `15451` | reviewed 15377 computed-dispatch code |
| `15452` | reviewed 15377 computed-dispatch code |
| `15453` | reviewed 15377 computed-dispatch code |
| `15454` | reviewed 15377 computed-dispatch code |
| `15455` | reviewed 15377 computed-dispatch code |
| `15456` | reviewed 15377 computed-dispatch code |
| `15457` | reviewed 15377 computed-dispatch code |
| `15460` | reviewed 15377 computed-dispatch code |
| `15461` | reviewed 15377 computed-dispatch code |
| `15462` | reviewed 15377 computed-dispatch code |
| `15463` | reviewed 15377 computed-dispatch code |
| `15464` | reviewed 15377 computed-dispatch code |
| `15465` | reviewed 15377 computed-dispatch code |
| `15466` | reviewed 15377 computed-dispatch code |
| `15467` | reviewed 15377 computed-dispatch code |
| `15470` | reviewed 15377 computed-dispatch code |
| `15471` | reviewed 15377 computed-dispatch code |
| `15472` | reviewed 15377 computed-dispatch code |
| `15473` | reviewed 15377 computed-dispatch code |
| `15474` | reviewed 15377 computed-dispatch code |
| `15476` | function descriptor at 15475 |
| `15502` | reviewed 15377 computed-dispatch code |
| `15503` | reviewed 15377 computed-dispatch code |
| `15504` | reviewed 15377 computed-dispatch code |
| `15505` | reviewed 15377 computed-dispatch code |
| `15506` | reviewed 15377 computed-dispatch code |
| `15507` | reviewed 15377 computed-dispatch code |
| `15510` | reviewed 15377 computed-dispatch code |
| `15511` | reviewed 15377 computed-dispatch code |
| `15512` | reviewed 15377 computed-dispatch code |
| `15513` | reviewed 15377 computed-dispatch code |
| `15514` | reviewed 15377 computed-dispatch code |
| `15515` | reviewed 15377 computed-dispatch code |
| `15516` | reviewed 15377 computed-dispatch code |
| `15517` | reviewed 15377 computed-dispatch code |
| `15520` | reviewed 15377 computed-dispatch code |
| `15521` | reviewed 15377 computed-dispatch code |
| `15522` | reviewed 15377 computed-dispatch code |
| `15523` | reviewed 15377 computed-dispatch code |
| `15524` | reviewed 15377 computed-dispatch code |
| `15525` | reviewed 15377 computed-dispatch code |
| `15526` | reviewed 15377 computed-dispatch code |
| `15527` | reviewed 15377 computed-dispatch code |
| `15530` | reviewed 15377 computed-dispatch code |
| `15531` | reviewed 15377 computed-dispatch code |
| `15532` | reviewed 15377 computed-dispatch code |
| `15533` | reviewed 15377 computed-dispatch code |
| `15534` | reviewed 15377 computed-dispatch code |
| `15535` | reviewed 15377 computed-dispatch code |
| `15536` | reviewed 15377 computed-dispatch code |
| `15537` | reviewed 15377 computed-dispatch code |
| `15540` | reviewed 15377 computed-dispatch code |
| `15541` | reviewed 15377 computed-dispatch code |
| `15542` | reviewed 15377 computed-dispatch code |
| `15543` | reviewed 15377 computed-dispatch code |
| `15544` | reviewed 15377 computed-dispatch code |
| `15545` | reviewed 15377 computed-dispatch code |
| `15546` | reviewed 15377 computed-dispatch code |
| `15547` | reviewed 15377 computed-dispatch code |
| `15550` | reviewed 15377 computed-dispatch code |
| `15551` | reviewed 15377 computed-dispatch code |
| `15552` | reviewed 15377 computed-dispatch code |
| `15553` | reviewed 15377 computed-dispatch code |
| `15554` | reviewed 15377 computed-dispatch code |
| `15555` | reviewed 15377 computed-dispatch code |
| `15556` | reviewed 15377 computed-dispatch code |
| `15557` | reviewed 15377 computed-dispatch code |
| `15560` | reviewed 15377 computed-dispatch code |
| `15561` | reviewed 15377 computed-dispatch code |
| `15562` | reviewed 15377 computed-dispatch code |
| `15563` | reviewed 15377 computed-dispatch code |
| `15564` | reviewed 15377 computed-dispatch code |
| `15565` | reviewed 15377 computed-dispatch code |
| `15566` | reviewed 15377 computed-dispatch code |
| `15567` | reviewed 15377 computed-dispatch code |
| `15570` | reviewed 15377 computed-dispatch code |
| `15571` | reviewed 15377 computed-dispatch code |
| `15572` | reviewed 15377 computed-dispatch code |
| `15667` | function descriptor at 02717 |
| `15712` | function descriptor at 02733 |
| `15713` | function descriptor at 02737 |
| `15754` | function descriptor at 02723 |
| `15755` | function descriptor at 02727 |
| `20667` | function descriptor at 06131, function descriptor at 13445 |
| `21202` | function descriptor at 07430, function descriptor at 12230 |
| `21216` | function descriptor at 12226 |
| `21220` | function descriptor at 12227 |
| `21237` | image-matching raw coverage trace |
| `21240` | image-matching raw coverage trace |
| `22246` | stack-frame prologue; M14 base 22254 |
| `22365` | stack-frame prologue; M14 base 22372 |
| `22446` | stack-frame prologue; M14 base 22455 |
| `23067` | stack-frame prologue; M14 base 23073 |
| `23122` | stack-frame prologue; M14 base 23131 |
| `23616` | stack-frame prologue; M14 base 23624 |
| `23666` | stack-frame prologue; M14 base 23673 |
| `23772` | stack-frame prologue; M14 base 24001 |
| `24205` | stack-frame prologue; M14 base 24212 |
| `24754` | stack-frame prologue; M14 base 24760 |
| `26125` | stack-frame prologue; M14 base 26132 |
| `26220` | stack-frame prologue; M14 base 26225 |
| `26322` | stack-frame prologue; M14 base 26326 |
| `26425` | stack-frame prologue; M14 base 26432 |
| `26541` | stack-frame prologue; M14 base 26546 |
| `26710` | stack-frame prologue; M14 base 26714 |
| `26752` | stack-frame prologue; M14 base 26756 |
| `27027` | stack-frame prologue; M14 base 27034 |
| `27247` | stack-frame prologue; M14 base 27254 |
| `27347` | stack-frame prologue; M14 base 27355 |
| `27713` | stack-frame prologue; M14 base 27720 |
| `30124` | stack-frame prologue; M14 base 30130 |
| `30361` | stack-frame prologue; M14 base 30366 |
| `31041` | stack-frame prologue; M14 base 31046 |
| `31057` | stack-frame prologue; M14 base 31064 |
| `31161` | stack-frame prologue; M14 base 31165 |
| `31262` | stack-frame prologue; M14 base 31266 |
| `31330` | stack-frame prologue; M14 base 31334 |
| `31720` | stack-frame prologue; M14 base 31726 |
| `32273` | stack-frame prologue; M14 base 32300 |
| `32570` | stack-frame prologue; M14 base 32600 |

Full evidence and independent listings: `build/bemsh-code-audit/`.
Dictionary records, function metadata, constants and snapshots remain data.
Code generated or overwritten at runtime does not reclassify the original stored word.
