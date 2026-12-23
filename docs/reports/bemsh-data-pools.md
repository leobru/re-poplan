# Данные, ошибочно разобранные как команды

Проверено диапазонов: 42. Число слов: 371; из них 355 прежде содержали мнемоники команд.

Адреса восьмеричные, границы в таблице включены. Полная ведомость значений,
прежних мнемоник, строк исходников и контрольных сумм — [bemsh-data-pools.json](bemsh-data-pools.json).

Дизассемблер помечал часть слов одновременно W_CODE и W_DATA; предупреждение
`next insn used as data` само по себе не доказывает, что слово является данными.
Границы проверены по возвратам, следующим входам, чтению/записи ячеек
и структуре таблиц. Каталог классификации — [bemsh/data-pools.json](../../bemsh/data-pools.json).

| Данные | Назначение | Следующий вход |
|---|---|---|
| 03013..03013 | Callable-dispatch scratch after the descriptor pool | 03014 |
| 03175..03205 | Error-formatting saved registers and scratch | 03206 |
| 03451..03455 | Numeric-update saved operand, exponent mask, tag masks | 03461 |
| 03504..03505 | Compiler IR head and append state | 03506 |
| 03637..03672 | Compiler state and dictionary VALOF-address table after nonreturning ERROR_DISPATCH | 03673 |
| 04362..04376 | Compiler state, code-emission masks and scratch | 04426 |
| 04463..04464 | Compiler IR chain head and append location; 04462 is executable | — |
| 04505..04506 | Compiler temporary values following terminal transfer | 04507 |
| 04617..04622 | Compiler scratch following nonreturning ERROR_DISPATCH | 04623 |
| 05204..05206 | Code-builder state after constant pool | 05207 |
| 05371..05373 | Cold-start callback descriptors and zero state | 05405 |
| 05376..05404 | Cold-start state and saved values | 05405 |
| 05502..05522 | COREUSED/heap bounds and size-indexed free-list heads | 05523 |
| 06405..06407 | Reader saved value and tagged word values 06406/06407 | 06410 |
| 06503..06525 | Reader tagged list links and word values, including NIL-valued elements | 06526 |
| 07757..07760 | Packed-string printer saved values | 07761 |
| 11421..11431 | List-constructor state, masks, limits and saved registers | 11432 |
| 13450..13450 | Runtime temporary after function descriptors | 13451 |
| 16237..16253 | Record/array builder saved values and scratch | 16254 |
| 16310..16312 | Number traversal scratch after numeric constants | 16313 |
| 16435..16456 | Saved tagged byte and byte-indexed character classification table | 16457 |
| 16555..16604 | Mutable record descriptor, buffer and descriptor-advance sentinel | 16605 |
| 17174..17174 | Numeric/stack helper temporary after numeric constants | 17175 |
| 17234..17237 | Function-finalization saved registers and result | 17240 |
| 17354..17416 | Stack state and 32-word work array | 17417 |
| 17560..17570 | Work-stack state, message and continuation state; data cross the old module cut | 17571 |
| 17577..17601 | Mutable work-stack descriptor and saved value | 17602 |
| 20141..20143 | Activation-end scratch, 077777 count mask and increment 1 | 20144 |
| 20362..20455 | Console readiness/state and packed input/output buffers | 20456 |
| 20531..20535 | Startup/farewell output storage and packed-string descriptor | 20564 |
| 20562..20563 | Saved clock values | 20564 |
| 20571..20572 | E67 control words read by 20564/20566; not REG instructions | 20573 |
| 20647..20657 | Compiler frame formatter work buffer and saved value | 20660 |
| 20666..20666 | Current callable header; overwritten at startup, before executable 20667 | 20667 |
| 20670..20672 | Mutable generated-frame values; 20667 and 20673 remain executable | 20673 |
| 21124..21124 | Packed descriptor link and base after tag/stride constants | 21125 |
| 21263..21263 | Character-wrapper saved link following register return | 21264 |
| 21430..21430 | Character-converter saved input following conversion tables | 21431 |
| 21533..21535 | Buffered-character and descriptor-advance saved values | 21536 |
| 25530..25531 | Compiler chain scanner saved state | 25532 |
| 25574..25637 | Compiler state and packed two-word operation table; 25640 remains executable | 25640 |
| 25673..25674 | Decimal formatting numeric scratch | 25675 |

В слове 15553 обе нулевые команды сохранены: оно лежит на исполняемом
пути 15552 → 15554. Вход 20667 также сохранён; 20666 и 20670..20672 —
заголовок и изменяемые значения кадра, а 20673 — настоящий возврат.
04462, 06557, 07717, 07727, 07777 и другие прочитанные как данные команды
остались кодом. Одного внешнего вида битов для классификации недостаточно.

## Разбиение процедур

Новые файлы начинаются на установленных входах; предыдущие заканчиваются
пулом данных либо безусловной передачей управления. Общие действительные
координаты регистров сохраняют связанные группы вместе:

- `PCMP1`: Compiler continuations share actual register coordinates 03536/04426 and state across interleaved pools.
- `PREAD`: 06134 and reader 06343 use the same hash workspace coordinate M5=06143.
- `P06424`: The pointer walker and symbol scanner 06526 share M10=06444 and mutable list values.
- `P11102`: Later helpers inherit the actual M1=11102 activation and return through its continuations.
- `P17175`: Finalization and work-stack helpers share saved arguments based at 17560.
- `WORK03`: 17571 and updater 17602 share the mutable descriptor at 17577.

Координата M1=22261 в модулях 16341..16777 выражена через начало
каждого собственного модуля и десятичное смещение; ссылка на чужой код не требуется.
Не добавлено ни одной команды. Полные слова проверяются исторической сборкой.
