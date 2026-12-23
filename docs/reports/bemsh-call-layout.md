# Разбиение смешанных модулей по процедурам

Исходное состояние: 17 смешанных модулей, ревизия `c869cd1`. После разбиения смешанными остаются 10 групп.

Позиции вызовов измерены в исходном образе.
Левый вызов — ПВ в левом полуслове; правый с заполнением —
пара МОДА 0 слева и ПВ справа. Ведомость фиксирует эти признаки
для уточнения происхождения отдельных процедур.

| Исходный модуль | Процедурные файлы: левых / правых с заполнением |
|---|---|
| PSTART | [PSTART](../../bemsh/entry.be) 2/6, [P01107](../../bemsh/p01107.be) 0/1 |
| PCMP1 | [PCMP1](../../bemsh/compiler1.be) 0/1, [P03506](../../bemsh/p03506.be) 2/0, [P03536](../../bemsh/p03536.be) 16/64 |
| P05523 | [P05523](../../bemsh/p05523.be) 2/2 |
| PREAD | [PREAD](../../bemsh/reader.be) 4/1 |
| P06757 | [P06757](../../bemsh/p06757.be) 2/0, [P07057](../../bemsh/p07057.be) 0/2, [P07073](../../bemsh/p07073.be) 0/2 |
| READ03 | [READ03](../../bemsh/reader-03.be) 9/0, [P07426](../../bemsh/p07426.be) 0/2 |
| PRUN1 | [PRUN1](../../bemsh/runtime1.be) 2/9 |
| RUN203 | [RUN203](../../bemsh/runtime2-03.be) 4/10 |
| P10305 | [P10305](../../bemsh/p10305.be) 0/0, [P10350](../../bemsh/p10350.be) 2/0, [P10365](../../bemsh/p10365.be) 1/0, [P10402](../../bemsh/p10402.be) 0/0, [P10416](../../bemsh/p10416.be) 0/0, [P10421](../../bemsh/p10421.be) 1/0, [P10456](../../bemsh/p10456.be) 0/2 |
| P10737 | [P10737](../../bemsh/p10737.be) 0/1, [P11027](../../bemsh/p11027.be) 4/0 |
| P11102 | [P11102](../../bemsh/p11102.be) 6/17 |
| P12304 | [P12304](../../bemsh/p12304.be) 0/8, [P12630](../../bemsh/p12630.be) 3/0 |
| P13454 | [P13454](../../bemsh/p13454.be) 0/1, [P13526](../../bemsh/p13526.be) 7/0 |
| P15314 | [P15314](../../bemsh/p15314.be) 1/1 |
| P16341 | [P16341](../../bemsh/p16341.be) 2/1 |
| P16605 | [P16605](../../bemsh/p16605.be) 0/1, [P16616](../../bemsh/p16616.be) 2/1, [P16651](../../bemsh/p16651.be) 11/0, [P16742](../../bemsh/p16742.be) 2/0 |
| P17175 | [P17175](../../bemsh/p17175.be) 0/2, [P17240](../../bemsh/p17240.be) 0/0, [P17254](../../bemsh/p17254.be) 0/2, [P17417](../../bemsh/p17417.be) 1/0, [P17472](../../bemsh/p17472.be) 0/3 |

## Основания разрезов

- `PSTART`: 01107 starts a separate hash/interner entry after 01066..01106 constants; 01117 falls through into 01120, so those entries stay together.
- `PCMP1`: 03506..03535 is the independent heap/list-field helper family; the compiler activation at 03536 retains the coupled compiler continuations and pools.
- `P06757`: 07057 and 07073 start complete five-word function metadata blocks followed by getters/updaters 07064/07067 and 07100/07103.
- `READ03`: 07426 begins the function metadata for 07433, which establishes its own M1=07426 and owns constants 07465..07471.
- `P10305`: 10350 and 10365 establish independent M10 coordinates; 10402, 10416 and 10421 have separate terminal transfers. 10456 begins shared getter/updater metadata for 10463/10513.
- `P10737`: 11027 begins a complete stack-manipulation function after the tagged list ending at 11026; 11040..11050 metadata and 11051 continuation stay with it.
- `P12304`: 12630 is an independent stack-function adapter after the strip constructor pool ending at 12627.
- `P13454`: 13526 begins the independent dictionary-driven reader helper; it does not use the M1=13454 activation of preceding procedures.
- `P16605`: 16616 and 16651 begin complete record operations after data 16615 and 16647..16650. 16742 begins lookup wrappers after 16736..16741. Each file retains a local representation of M1=22261.
- `P17175`: Separate finalizer 17175, selector 17242, segmented-stack helpers 17254, constructor 17417 and work-stack operation 17472. 17560..17562 is a shared three-word saved-state record, not a code base.

## Оставшиеся смешанные группы

- `P03536`: Compiler continuations share the M2=03536 activation and M13=04426 state; e.g. 04120L is in the same compiler subsystem as 04114R.
- `P05523`: The collector continues the M4=05523 supervisor activation into 05543 and its mark/traversal helpers; M4-relative constants lie at 06102..06127.
- `P11102`: Later list-constructor helpers inherit M1=11102 and return through its continuations, including code at 11506 and beyond.
- `P15314`: 15324L and 15335R belong to the same parameter-reading loop and its M5=15314 state.
- `P16341`: 16346L and 16405R are cases within one saved compiler frame with the restoration at 16376.
- `P16616`: 16616R and 16630L are in one record-comparison operation using the same incoming saved frame.
- `PREAD`: 06132L and 06140R occur in the same reader/interner wrapper, and the reader shares its hash workspace M5=06143.
- `PRUN1`: Printer helpers share M5=07514 and packed state across the whole scope; 07514L and 07526R occur within one printing procedure.
- `PSTART`: 01023L and 01024R are successive calls within the same top-level compiler path.
- `RUN203`: Stack primitives and their type/error continuations share M14=10052; 10152L and 10156R belong to one type-dispatch path.

В частности, 01023L и 01024R стоят последовательно в одном компиляторном
пути. Поэтому смешение сохраняется и внутри отдельных процедур.

17560..17562 — общая трёхсловная запись сохранённых значений. Две ссылки
из 17175 обращаются к полям этой записи по М3, а не базируют чужой код.
Запись экспортируется одним входом 17560; поля имеют смещения +1/+2.

Предыдущие тела заканчиваются данными или безусловными передачами управления;
разрез по 01120 отвергнут из-за проваливания из 01117. Общие настоящие
координаты компиляторных и печатающих продолжений сохранены внутри групп.
Новых команд нет; все исходные адреса сохранены.

Полная ведомость позиций, границ и контрольных сумм: [bemsh-call-layout.json](bemsh-call-layout.json).
