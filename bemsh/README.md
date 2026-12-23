# Модульные исходные тексты ПОПЛАН 2.1 на БЕМШ

Эти исходные тексты восстановлены из дизассемблированного образа ПОПЛАНа
на томе `2148`. Комплект из 140 модулей ассемблируется историческим `*BEMSH` в
МС Дубна. Полученные стандартные массивы составляют библиотеку `*PERSO`;
из их содержимого также восстанавливается побайтово исходный образ. В обе
библиотеки добавляется пустой модуль Madlen
[PROGRAM](../src/bemsh-program.madlen), ссылающийся на `PSTART`.

Разбиение на модули выполнено в этом проекте. Оно опирается на установленные
границы подсистем, а для менее изученных участков оставляет нейтральные имена
`runtime*` и `resident*`. Это не утверждение о составе утраченных авторских
исходников. Названия подтверждённых процедур сохранены в комментариях;
подробная семантика приведена в [инвентаре процедур](../subroutines-from-trace.md)
и [описании реализации](../docs/original-implementation.md).

## Сборка и запуск

Нужны `dispak`, `besmtool`, установленные исходные тома `2048`, `2148`, `2099`, Python 3
и GNU Make с поддержкой групповых целей. Используется МОНИТОР-80 3.7 с тома
`2048`, ИПМ МАКРО-БЕМШ 06/78, АРАП 04/78 и загрузчик 12.78.

```sh
make bemsh
make bemsh-test
make bemsh-code-audit
python3 tools/bemsh-poplan.py run quine.pop2
python3 tools/bemsh-poplan.py run
```

Последняя команда даёт диалог с терминалом. Можно ввести `2+2=>`, затем `^`
для штатного завершения. Файл в команде `run` подаётся на терминальный ввод.
Карточный адаптер и экспериментальное исправление замыканий собираются
отдельными существующими целями `dubna-library` и `dubna-stack-closures-library`.

Для готовой сборки из БЕМШ-исходников с карточным вводом и возвратом в Монитор
есть [вариант МС Дубна](dubna/README.md): `make bemsh-dubna`. В нём изменения
внесены непосредственно в исходники; библиотека не требует последующих патчей.

`make bemsh` читает именно сохранённые здесь `.be`, выполняет отдельное
задание МС Дубна для каждого модуля и дополняет личную библиотеку командой
`*TO PERSO:670000`. Длинная общая колода превышала бы место, отведённое
Монитором на входном барабане. Запуск производится только через
`tools/run-dispak.sh`, с частными HOME и рабочим диском; исходные тома
проверяются на неизменность.

Перед каждым исходным текстом сборщик добавляет [macros.inc](macros.inc).
Макрос `&label ПВ &arg` раскрывается в `&label ПВО &arg` и `ПАМ 0`:
вызов занимает текущее полуслово, а следующая команда начинается с нового
слова. Поэтому и левые, и правые вызовы записаны как `ПВ`, без `ПВЛ`
и явных `КОНК В'02200000'`. Для выравнивания после безусловных переходов
используется `ПАМ 0`, если следующая метка сама не выравнивает слово.
Пакет системных макросов `М` и `Б` загружается прежним способом.
Генератор ограничивает строки групповых `ВНЕШ` и `ЭКВИВ` 63 символами:
64-я колонка служит макроредактору признаком продолжения карты.

Результаты сборки в `build/bemsh/`:

| Файл | Назначение |
|---|---|
| `assemble-ИМЯ.b6`, `.out`, `.trace` | Колода, листинг ассемблера и журнал задания |
| `poplan.perso.bin` | Библиотека настоящих объектных модулей МС Дубна |
| `poplan.bin` | Полный исходный образ, собранный из содержимого этих модулей |
| `verification.json` | Число слов, контрольные суммы и результаты сравнения |

Проверка намеренно требует точного совпадения с исходным образом; изменение
машинного кода требует отдельного варианта сборки и отдельного эталона.
Журналы исполнения и сравнения находятся в `artifacts/bemsh-tests/`,
диалоговых запусков — в `artifacts/bemsh/run-*/`.
Постоянный [отчёт о проверке](../docs/reports/bemsh-rebuild.md) хранится вне `build/`.

## Адреса и связывание

Резидентная часть занимает `01000..33063`, первое свободное слово — `33064`.
Монитор по умолчанию выбирает пустой модуль `PROGRAM`, который импортирует
`PSTART`. Карта `*MAIN` не требуется; `PROGRAM` не занимает слов, поэтому
`PSTART` сохраняет адрес `01000`. В начале списка внешних ссылок `PSTART`
перечислены все 137 остальных резидентных модулей в порядке размещения.
Монитор обрабатывает очередь внешних ссылок в ширину; полный список удерживает
исходное размещение при циклических вызовах и ссылках на данные.

Метки стоят непосредственно на командах и данных, например
`A01000 ПБ A01001`. Локальные ссылки ассемблируются как обычные ссылки БЕМШ;
их настраивает исторический загрузчик МС Дубна. Определений адресов через
арифметику счётчика размещения нет ни в исходниках, ни в генераторе.

Адреса упакованы также в словаре и других данных, поэтому размещение модулей
остаётся фиксированным. Все символические ссылки на другие модули оформлены
через системный макрос `ВНЕШ`, раскрывающийся в `ВНЕШН МОДУЛЬ.МЕТКА`;
владелец объявляет внутреннюю метку через
`ВХОДН`. Ссылка на начало модуля использует его неявный вход: например,
`PINIT ВНЕШ (PINIT,)` объявляет начало `PINIT` без дублирующего `ВХОДН`;
команда использует само имя `PINIT`. Именованные входы группируются, например
`PCALL ВНЕШ A03014,A03057,A03235`, без переименования меток.
Подтверждённые многословные записи данных экспортируют одно начало,
а внешние поля записаны со смещениями, например `A02020+1`.
Для CUCHOU, MAPLIS, MEANIN и ELSEIF это сократило таблицы входов на шесть имён.
Генератор и проверка ограничивают смещения размером подтверждённой структуры;
[ведомость структур](../docs/reports/bemsh-data-structures.md).
Подтверждённые числовые коды диагностики объявлены как `ЭКВИВ (E14410,'14410')`:
это номер ошибки, передаваемый в М16 обработчику 03014, а не ссылка на
совпадающий адрес. Настоящие ссылки на код с тем же адресом сохраняют
метки Axxxxx и обычные импорты. [Ведомость](../docs/reports/bemsh-runtime-interfaces.md).
Определений адресов других модулей через `ЭКВ` нет. Остальные
числовые определения ниже `01000` относятся к фиксированным значениям и
адресам резидента, который не входит в загружаемые модули ПОПЛАНа.

Конвертер БЕМШ допускает 20 входных имён на модуль, включая имя самого модуля.
Поэтому части с большим числом внешних точек входа разделены на меньшие
модули, каждый с не более чем 19 явными `ВХОДН`. Генератор учитывает новые
связи, возникающие при разбиении; проверка сопоставляет все экспортированные
имена и их смещения с реальной объектной библиотекой. Изменение длины модуля
по-прежнему требует пересмотра размещения и всех упакованных адресов.

`PMON` сохраняет слова файла `00000..00777`, а `PTAIL` — `33064..35777`.
Они ассемблируются и входят в проверку всего файла, но не включены в цепочку
загрузки: живой резидент МС Дубна и свободную область нельзя заменять снимком.
Эти архивные снимки записаны как данные `КОНД`, чтобы загрузчик не настраивал
их сохранённые слова как локальные адреса исполняемых модулей.
Ненулевое слово **файла** `00000` сохраняется и сравнивается наравне с остальными.
Для `PMON` используется допустимый ассемблеру начальный адрес `1`; логические
адреса его архивного содержимого начинаются с `0`.

## Представление кода и данных

В PDICT 01200..01377 — пары КОНК А(...) с символьными адресами голов
хеш-цепочек; нулевая голова — А(0). Поля имён записей
01400..02737 — 184 имени в кодировке Дубны с нулями справа. Все представлены явно: например,
КОНД М16Д'ATOM' и КОНД Д'CHAROU'. [Разбор данных](../docs/reports/bemsh-dictionary-data.md).
Слово 02664 — СЛУЖ, записанное как М16Д'СЛУЖ'. Остальные
полные слова PDICT разобраны на префиксы и содержимое; флаги свойств — на
девятибитовое поле и символьную связь. Цельных КОНД В'...' больше нет.
[Расшифровка значений и метаданных APPLY](../docs/reports/bemsh-dictionary-constants.md).


Обычные инструкции записаны мнемониками БЕМШ. Системные макросы `М` и `Б`
подключаются из тома `2099`, зона `0070`, картой `ЧТКОМП440070`.
Макрос `М` задаёт регистры; нулевой регистр записан числом `0`. Фиксированные
низкие адреса группируются через `ЭКВИВ`. `ДК` сохраняет поля нестандартных кодировок
и левых экстракодов: обычная запись экстракода в БЕМШ выравнивает его вправо.
`КОНК` сохраняет отдельные полусловные данные, `КОНД` — целые слова данных.
Заполнитель `КОНК В'02200000'` перед меткой не записывается: метка
выравнивает следующую команду или данные на начало слова, и БЕМШ сам
дополняет предыдущее слово командой `МОДА` (`02200000`).
Если база и цель — локальные метки, адреса оформлены через
`УПОТР БАЗА(Мрегистр)` и обычный операнд `СЧ МЕТКА`. Перед абсолютной
локальной ссылкой базирование отменяется директивой `ОТМЕН (Мрегистр)`.
Разности с внешней базой или целью остаются явными. См.
[проверку локального базирования](../docs/reports/bemsh-using.md).
Для строк и упакованных имён по возможности сохранены комментарии листинга.
Фиксированные обращения к данным дополнительно именованы разностями меток: 145 замен после анализа двух- и трёхзначных операндов. Построчная ведомость и основания находятся в [отчёте](../docs/reports/bemsh-data-differences.md).
Словарные записи заканчиваются в `02737`. Вспомогательная функция
`02745..02747` записана командами и включена в начало `PCALL`;
словарный модуль `PDICT` заканчивается на `02744`.

Классификация использует листинг `build/poplan.lst` и проверенный
каталог [data-pools.json](data-pools.json). В 42 диапазонах исправлены
355 слов, ошибочно представленных командами: рабочие ячейки, маски,
списки и упакованные таблицы. `make bemsh-data-audit` проверяет оформление
этих данных и сохранение настоящих команд, в том числе нулевого слова 15553.
[Ведомость данных и разбиения процедур](../docs/reports/bemsh-data-pools.md).
Дальнейшее разбиение смешанных по размещению вызовов групп задаётся
[call-procedures.json](call-procedures.json). `make bemsh-call-layout` обновляет
[ведомость вызовов](../docs/reports/bemsh-call-layout.md): 17 исходных смешанных
групп разделены на процедуры там, где позволяют границы и регистровые соглашения;
добавлены 22 файла. В десяти группах встречаются оба способа размещения вызовов.
17560..17562 экспортируется как общая трёхсловная запись сохранённых значений.
Для полной трассировки загрузчика отводится 240 секунд; остальные задания
сохраняют обычные ограничения времени.
 Проверка `make bemsh-code-audit` независимо проходит
входы из дескрипторов функций, прологи процедур и подтверждённые трассой
точки; она завершается ошибкой, если исполняемое слово осталось `КОНД`
в любом из двух вариантов исходников. [Отчёт](../docs/reports/bemsh-code-audit.md)
и [описание восстановления кода](../docs/reports/bemsh-code-recovery.md)
сохраняются вне `build/`. Точное совпадение машинных слов подтверждает сборку;
оно не доказывает семантическую расшифровку каждого ещё не изученного слова.
Стандартные массивы содержат команды, константы и штатные таблицы настройки
локальных ссылок. Резидентная часть для сравнения и восстановления файла
берётся из трассы реальной загрузки МС Дубна; архивные снимки — из секций
констант. Хост не выполняет собственную настройку адресов, не подставляет
эталонные слова и не исправляет результат.

Файл [modules.json](modules.json) фиксирует границы, имена, число слов и
происхождение исходников. Первоначальное восстановление можно повторить:

```sh
make bemsh-recover
```

Эта команда **перезаписывает** `.be` по образу и листингу. Обычная сборка
исходники не регенерирует, поэтому внесённые вручную комментарии и исправления
не пропадают.

До процедурного разбиения были выполнены два проверенных объединения:
`PRUN1 + PRUN2 + RUN202` → `PRUN1` (`07514..10051`, 17 входов),
`PCMP3 + PDATA2` → `PCMP3` (`25421..33063`, 12 входов).
Они сохраняют адреса и машинные слова. Генератор сначала воспроизводит эти группы, затем выделяет процедуры;
[исследование объединений](../docs/reports/bemsh-module-merges.md) хранит основания проверки.

Граница `DICT04/PCALL` перенесена с `02750` на `02745`.
Начало `PCALL` теперь совпадает с базой A02745; прежний вход оценщика
`02750` экспортируется явно как A02750. Вызовы сохраняют исторические адреса.

Граница PFILE/FILE02 проходит по `12036`: FILE02 начинается с A12036
и содержит связанную группу `12036..12117` (15 входов). Продолжение
`12120..12634` выделено в FILE03 (7 входов), поскольку единый модуль
`12036..12777` требовал бы 22 входа при пределе 19. PRUN4 начинается с 12635, чтобы тело процедуры не пересекало границу модуля.

Все модули заканчиваются группой данных или безусловным переходом.
Сквозные тела и прологи перенесены целиком; функция 14723..15033 выделена
в RUN504. Сборка отклоняет исполняемый хвост, который может провалиться
в следующий модуль. [Ведомость границ](../docs/reports/bemsh-boundaries.md).

## Состав модулей

Границы в таблице восьмеричные, обе включены. Помимо 140 модулей БЕМШ,
в `*PERSO` входит нулевой модуль `PROGRAM`, собираемый историческим `*ASSEM`
из трёх строк Madlen. Восстановленный образ его не содержит, поскольку
он не занимает памяти.

| Модуль | Файл | Адреса | Назначение |
|---|---|---|---|
| PMON | [monitor.be](monitor.be) | `00000..00777` | Frozen resident snapshot (archive only) |
| PSTART | [entry.be](entry.be) | `01000..01106` | Startup and word lookup |
| P01107 | [p01107.be](p01107.be) | `01107..01177` | Startup and word lookup |
| PDICT | [dictionary.be](dictionary.be) | `01200..02744` | Dictionary buckets and resident word records |
| PCALL | [calls.be](calls.be) | `02745..03013` | Callable dispatch, errors, bindings and stacks |
| P03014 | [p03014.be](p03014.be) | `03014..03205` | Callable dispatch, errors, bindings and stacks |
| P03206 | [p03206.be](p03206.be) | `03206..03274` | Callable dispatch, errors, bindings and stacks |
| CALL02 | [calls-02.be](calls-02.be) | `03275..03460` | Callable dispatch, errors, bindings and stacks |
| PCMP1 | [compiler1.be](compiler1.be) | `03461..03505` | Compiler and intermediate operations, part 1; Compiler and intermediate operations, part 2 |
| P03506 | [p03506.be](p03506.be) | `03506..03535` | Compiler and intermediate operations, part 1; Compiler and intermediate operations, part 2 |
| P03536 | [p03536.be](p03536.be) | `03536..05006` | Compiler and intermediate operations, part 1; Compiler and intermediate operations, part 2 |
| PCODE | [codegen.be](codegen.be) | `05007..05206` | Function finalization and code emission; Cold start and runtime initialization; Allocation, collection and runtime helpers |
| P05207 | [p05207.be](p05207.be) | `05207..05212` | Function finalization and code emission; Cold start and runtime initialization; Allocation, collection and runtime helpers |
| PCONS | [cons.be](cons.be) | `05213..05227` | Pair/list allocation and local tag constants |
| PCOD02 | [codegen-02.be](codegen-02.be) | `05230..05404` | Procedure group 05230..05404; Function finalization and code emission; Cold start and runtime initialization; Allocation, collection and runtime helpers |
| P05405 | [p05405.be](p05405.be) | `05405..05446` | Procedure group 05405..05446; Function finalization and code emission; Cold start and runtime initialization; Allocation, collection and runtime helpers |
| P05447 | [p05447.be](p05447.be) | `05447..05522` | Procedure group 05447..05522; Function finalization and code emission; Cold start and runtime initialization; Allocation, collection and runtime helpers |
| P05523 | [p05523.be](p05523.be) | `05523..06127` | Procedure group 05523..06127; Function finalization and code emission; Cold start and runtime initialization; Allocation, collection and runtime helpers |
| PREAD | [reader.be](reader.be) | `06130..06407` | Procedure group 06130..06407; Item reader and character/runtime helpers |
| P06410 | [p06410.be](p06410.be) | `06410..06423` | Procedure group 06410..06423; Item reader and character/runtime helpers |
| P06424 | [p06424.be](p06424.be) | `06424..06577` | Procedure group 06424..06577; Item reader and character/runtime helpers |
| P06600 | [p06600.be](p06600.be) | `06600..06670` | Procedure group 06600..06670; Item reader and character/runtime helpers |
| READ02 | [reader-02.be](reader-02.be) | `06671..06711` | Procedure group 06671..06711; Item reader and character/runtime helpers |
| P06712 | [p06712.be](p06712.be) | `06712..06756` | Procedure group 06712..06756; Item reader and character/runtime helpers |
| P06757 | [p06757.be](p06757.be) | `06757..07056` | Procedure group 06757..07056; Item reader and character/runtime helpers |
| P07057 | [p07057.be](p07057.be) | `07057..07072` | Procedure group 07057..07072; Item reader and character/runtime helpers |
| P07073 | [p07073.be](p07073.be) | `07073..07106` | Procedure group 07073..07106; Item reader and character/runtime helpers |
| PSEL | [selectors.be](selectors.be) | `07107..07141` | Checked selectors/updaters and local constants |
| READ03 | [reader-03.be](reader-03.be) | `07142..07425` | Procedure group 07142..07425; Item reader and character/runtime helpers |
| P07426 | [p07426.be](p07426.be) | `07426..07471` | Procedure group 07426..07471; Item reader and character/runtime helpers |
| P07472 | [p07472.be](p07472.be) | `07472..07513` | Procedure group 07472..07513; Item reader and character/runtime helpers |
| PRUN1 | [runtime1.be](runtime1.be) | `07514..10051` | Resident routines 07514..07777; Resident routines 10000..10777 |
| RUN203 | [runtime2-03.be](runtime2-03.be) | `10052..10304` | Procedure group 10052..10304; Resident routines 10000..10777; Resident routines 11000..11777 |
| P10305 | [p10305.be](p10305.be) | `10305..10347` | Procedure group 10305..10347; Resident routines 10000..10777; Resident routines 11000..11777 |
| P10350 | [p10350.be](p10350.be) | `10350..10364` | Procedure group 10350..10364; Resident routines 10000..10777; Resident routines 11000..11777 |
| P10365 | [p10365.be](p10365.be) | `10365..10401` | Procedure group 10365..10401; Resident routines 10000..10777; Resident routines 11000..11777 |
| P10402 | [p10402.be](p10402.be) | `10402..10415` | Procedure group 10402..10415; Resident routines 10000..10777; Resident routines 11000..11777 |
| P10416 | [p10416.be](p10416.be) | `10416..10420` | Procedure group 10416..10420; Resident routines 10000..10777; Resident routines 11000..11777 |
| P10421 | [p10421.be](p10421.be) | `10421..10455` | Procedure group 10421..10455; Resident routines 10000..10777; Resident routines 11000..11777 |
| P10456 | [p10456.be](p10456.be) | `10456..10526` | Procedure group 10456..10526; Resident routines 10000..10777; Resident routines 11000..11777 |
| P10527 | [p10527.be](p10527.be) | `10527..10724` | Procedure group 10527..10724; Resident routines 10000..10777; Resident routines 11000..11777 |
| P10725 | [p10725.be](p10725.be) | `10725..10736` | Procedure group 10725..10736; Resident routines 10000..10777; Resident routines 11000..11777 |
| P10737 | [p10737.be](p10737.be) | `10737..11026` | Procedure group 10737..11026; Resident routines 10000..10777; Resident routines 11000..11777 |
| P11027 | [p11027.be](p11027.be) | `11027..11052` | Procedure group 11027..11052; Resident routines 10000..10777; Resident routines 11000..11777 |
| P11053 | [p11053.be](p11053.be) | `11053..11101` | Procedure group 11053..11101; Resident routines 10000..10777; Resident routines 11000..11777 |
| P11102 | [p11102.be](p11102.be) | `11102..11777` | Procedure group 11102..11777; Resident routines 10000..10777; Resident routines 11000..11777 |
| PFILE | [files.be](files.be) | `12000..12035` | POPMESS and adjacent resident functions |
| FILE02 | [files-02.be](files-02.be) | `12036..12117` | POPMESS and adjacent resident functions |
| FILE03 | [files-03.be](files-03.be) | `12120..12163` | Procedure group 12120..12163; POPMESS and adjacent resident functions |
| P12164 | [p12164.be](p12164.be) | `12164..12245` | Procedure group 12164..12245; POPMESS and adjacent resident functions |
| P12246 | [p12246.be](p12246.be) | `12246..12303` | Procedure group 12246..12303; POPMESS and adjacent resident functions |
| P12304 | [p12304.be](p12304.be) | `12304..12627` | Procedure group 12304..12627; POPMESS and adjacent resident functions |
| P12630 | [p12630.be](p12630.be) | `12630..12634` | Procedure group 12630..12634; POPMESS and adjacent resident functions |
| PRUN4 | [runtime4.be](runtime4.be) | `12635..13361` | Procedure group 12635..13361; Resident routines 13000..13777 |
| P13362 | [p13362.be](p13362.be) | `13362..13453` | Procedure group 13362..13453; Resident routines 13000..13777 |
| P13454 | [p13454.be](p13454.be) | `13454..13525` | Procedure group 13454..13525; Resident routines 13000..13777 |
| P13526 | [p13526.be](p13526.be) | `13526..13777` | Procedure group 13526..13777; Resident routines 13000..13777 |
| PRUN5 | [runtime5.be](runtime5.be) | `14000..14220` | Resident routines 14000..14777 |
| RUN502 | [runtime5-02.be](runtime5-02.be) | `14221..14401` | Resident routines 14000..14777 |
| RUN503 | [runtime5-03.be](runtime5-03.be) | `14402..14722` | Resident routines 14000..14777 |
| RUN504 | [runtime5-04.be](runtime5-04.be) | `14723..15033` | Resident routines 14000..14777 |
| PRUN6 | [runtime6.be](runtime6.be) | `15034..15313` | Procedure group 15034..15313; Resident routines 15000..15777; Record shifting and runtime functions |
| P15314 | [p15314.be](p15314.be) | `15314..15353` | Procedure group 15314..15353; Resident routines 15000..15777; Record shifting and runtime functions |
| P15354 | [p15354.be](p15354.be) | `15354..15376` | Procedure group 15354..15376; Resident routines 15000..15777; Record shifting and runtime functions |
| P15377 | [p15377.be](p15377.be) | `15377..15666` | Procedure group 15377..15666; Resident routines 15000..15777; Record shifting and runtime functions |
| P15667 | [p15667.be](p15667.be) | `15667..15711` | Procedure group 15667..15711; Resident routines 15000..15777; Record shifting and runtime functions |
| P15712 | [p15712.be](p15712.be) | `15712..15764` | Procedure group 15712..15764; Resident routines 15000..15777; Record shifting and runtime functions |
| P15765 | [p15765.be](p15765.be) | `15765..16004` | Procedure group 15765..16004; Resident routines 15000..15777; Record shifting and runtime functions |
| P16005 | [p16005.be](p16005.be) | `16005..16253` | Procedure group 16005..16253; Resident routines 15000..15777; Record shifting and runtime functions |
| P16254 | [p16254.be](p16254.be) | `16254..16312` | Procedure group 16254..16312; Resident routines 15000..15777; Record shifting and runtime functions |
| P16313 | [p16313.be](p16313.be) | `16313..16340` | Procedure group 16313..16340; Resident routines 15000..15777; Record shifting and runtime functions |
| P16341 | [p16341.be](p16341.be) | `16341..16420` | Record processing with local virtual base and pool |
| P16421 | [p16421.be](p16421.be) | `16421..16456` | Record processing with local virtual base and pool |
| P16457 | [p16457.be](p16457.be) | `16457..16604` | Record processing with local virtual base and pool |
| P16605 | [p16605.be](p16605.be) | `16605..16615` | Record processing with local virtual base and pool |
| P16616 | [p16616.be](p16616.be) | `16616..16650` | Record processing with local virtual base and pool |
| P16651 | [p16651.be](p16651.be) | `16651..16741` | Record processing with local virtual base and pool |
| P16742 | [p16742.be](p16742.be) | `16742..16777` | Record processing with local virtual base and pool |
| PWORK | [work.be](work.be) | `17000..17076` | Compiler work stacks and continuations |
| WORK02 | [work-02.be](work-02.be) | `17077..17121` | Procedure group 17077..17121; Compiler work stacks and continuations |
| P17122 | [p17122.be](p17122.be) | `17122..17147` | Procedure group 17122..17147; Compiler work stacks and continuations |
| P17150 | [p17150.be](p17150.be) | `17150..17174` | Procedure group 17150..17174; Compiler work stacks and continuations |
| P17175 | [p17175.be](p17175.be) | `17175..17237` | Procedure group 17175..17237; Compiler work stacks and continuations |
| P17240 | [p17240.be](p17240.be) | `17240..17253` | Procedure group 17240..17253; Compiler work stacks and continuations |
| P17254 | [p17254.be](p17254.be) | `17254..17416` | Procedure group 17254..17416; Compiler work stacks and continuations |
| P17417 | [p17417.be](p17417.be) | `17417..17471` | Procedure group 17417..17471; Compiler work stacks and continuations |
| P17472 | [p17472.be](p17472.be) | `17472..17570` | Procedure group 17472..17570; Compiler work stacks and continuations |
| WORK03 | [work-03.be](work-03.be) | `17571..17623` | Procedure group 17571..17623; Compiler work stacks and continuations |
| P17624 | [p17624.be](p17624.be) | `17624..20072` | Procedure group 17624..20072; Compiler work stacks and continuations |
| PSUP | [supervisor.be](supervisor.be) | `20073..20107` | Procedure group 20073..20107; Supervisor, activation and console services |
| P20110 | [p20110.be](p20110.be) | `20110..20143` | Procedure group 20110..20143; Supervisor, activation and console services |
| P20144 | [p20144.be](p20144.be) | `20144..20167` | Procedure group 20144..20167; Supervisor, activation and console services |
| P20170 | [p20170.be](p20170.be) | `20170..20455` | Procedure group 20170..20455; Supervisor, activation and console services |
| P20456 | [p20456.be](p20456.be) | `20456..20563` | Procedure group 20456..20563; Supervisor, activation and console services |
| P20564 | [p20564.be](p20564.be) | `20564..20572` | Procedure group 20564..20572; Supervisor, activation and console services |
| P20573 | [p20573.be](p20573.be) | `20573..20657` | Procedure group 20573..20657; Supervisor, activation and console services |
| P20660 | [p20660.be](p20660.be) | `20660..20665` | Procedure group 20660..20665; Supervisor, activation and console services |
| P20666 | [p20666.be](p20666.be) | `20666..20673` | Procedure group 20666..20673; Supervisor, activation and console services |
| P20674 | [p20674.be](p20674.be) | `20674..20714` | Procedure group 20674..20714; Supervisor, activation and console services |
| SUPV02 | [supervisor-02.be](supervisor-02.be) | `20715..20723` | Procedure group 20715..20723; Supervisor, activation and console services |
| P20724 | [p20724.be](p20724.be) | `20724..21074` | Procedure group 20724..21074; Supervisor, activation and console services |
| P21075 | [p21075.be](p21075.be) | `21075..21140` | Procedure group 21075..21140; Supervisor, activation and console services |
| P21141 | [p21141.be](p21141.be) | `21141..21201` | Procedure group 21141..21201; Supervisor, activation and console services |
| P21202 | [p21202.be](p21202.be) | `21202..21215` | Procedure group 21202..21215; Supervisor, activation and console services |
| P21216 | [p21216.be](p21216.be) | `21216..21250` | Procedure group 21216..21250; Supervisor, activation and console services |
| PCHAR | [characters.be](characters.be) | `21251..21263` | Procedure group 21251..21263; Character conversion, tables and buffers; Resident helper code and associated data |
| P21264 | [p21264.be](p21264.be) | `21264..21430` | Procedure group 21264..21430; Character conversion, tables and buffers; Resident helper code and associated data |
| P21431 | [p21431.be](p21431.be) | `21431..21463` | Procedure group 21431..21463; Character conversion, tables and buffers; Resident helper code and associated data |
| P21464 | [p21464.be](p21464.be) | `21464..21535` | Procedure group 21464..21535; Character conversion, tables and buffers; Resident helper code and associated data |
| P21536 | [p21536.be](p21536.be) | `21536..21630` | Procedure group 21536..21630; Character conversion, tables and buffers; Resident helper code and associated data |
| P21631 | [p21631.be](p21631.be) | `21631..22245` | Procedure group 21631..22245; Character conversion, tables and buffers; Resident helper code and associated data |
| P22246 | [p22246.be](p22246.be) | `22246..22364` | Procedure group 22246..22364; Character conversion, tables and buffers; Resident helper code and associated data |
| P22365 | [p22365.be](p22365.be) | `22365..22445` | Procedure group 22365..22445; Character conversion, tables and buffers; Resident helper code and associated data |
| P22446 | [p22446.be](p22446.be) | `22446..23615` | Procedure group 22446..23615; Character conversion, tables and buffers; Resident helper code and associated data |
| P23616 | [p23616.be](p23616.be) | `23616..23665` | Procedure group 23616..23665; Character conversion, tables and buffers; Resident helper code and associated data |
| P23666 | [p23666.be](p23666.be) | `23666..23771` | Procedure group 23666..23771; Character conversion, tables and buffers; Resident helper code and associated data |
| PLIB | [library.be](library.be) | `23772..25230` | Procedure group 23772..25230; Library loading and associated storage |
| P25231 | [p25231.be](p25231.be) | `25231..25345` | Procedure group 25231..25345; Library loading and associated storage |
| P25346 | [p25346.be](p25346.be) | `25346..25420` | Procedure group 25346..25420; Library loading and associated storage |
| PCMP3 | [compiler3.be](compiler3.be) | `25421..25426` | Procedure group 25421..25426; Compiler continuation cluster; Remaining resident image, part 1; Remaining resident image, part 2; Remaining resident image, part 3 |
| P25427 | [p25427.be](p25427.be) | `25427..25531` | Procedure group 25427..25531; Compiler continuation cluster; Remaining resident image, part 1; Remaining resident image, part 2; Remaining resident image, part 3 |
| P25532 | [p25532.be](p25532.be) | `25532..25555` | Procedure group 25532..25555; Compiler continuation cluster; Remaining resident image, part 1; Remaining resident image, part 2; Remaining resident image, part 3 |
| P25556 | [p25556.be](p25556.be) | `25556..25637` | Procedure group 25556..25637; Compiler continuation cluster; Remaining resident image, part 1; Remaining resident image, part 2; Remaining resident image, part 3 |
| P25640 | [p25640.be](p25640.be) | `25640..25640` | Procedure group 25640..25640; Compiler continuation cluster; Remaining resident image, part 1; Remaining resident image, part 2; Remaining resident image, part 3 |
| P25641 | [p25641.be](p25641.be) | `25641..25674` | Procedure group 25641..25674; Compiler continuation cluster; Remaining resident image, part 1; Remaining resident image, part 2; Remaining resident image, part 3 |
| P25675 | [p25675.be](p25675.be) | `25675..25727` | Procedure group 25675..25727; Compiler continuation cluster; Remaining resident image, part 1; Remaining resident image, part 2; Remaining resident image, part 3 |
| P25730 | [p25730.be](p25730.be) | `25730..25754` | Procedure group 25730..25754; Compiler continuation cluster; Remaining resident image, part 1; Remaining resident image, part 2; Remaining resident image, part 3 |
| P25755 | [p25755.be](p25755.be) | `25755..26053` | Procedure group 25755..26053; Compiler continuation cluster; Remaining resident image, part 1; Remaining resident image, part 2; Remaining resident image, part 3 |
| P26054 | [p26054.be](p26054.be) | `26054..26124` | Procedure group 26054..26124; Compiler continuation cluster; Remaining resident image, part 1; Remaining resident image, part 2; Remaining resident image, part 3 |
| P26125 | [p26125.be](p26125.be) | `26125..26217` | Procedure group 26125..26217; Compiler continuation cluster; Remaining resident image, part 1; Remaining resident image, part 2; Remaining resident image, part 3 |
| P26220 | [p26220.be](p26220.be) | `26220..27026` | Procedure group 26220..27026; Compiler continuation cluster; Remaining resident image, part 1; Remaining resident image, part 2; Remaining resident image, part 3 |
| P27027 | [p27027.be](p27027.be) | `27027..27712` | Procedure group 27027..27712; Compiler continuation cluster; Remaining resident image, part 1; Remaining resident image, part 2; Remaining resident image, part 3 |
| P27713 | [p27713.be](p27713.be) | `27713..30360` | Procedure group 27713..30360; Compiler continuation cluster; Remaining resident image, part 1; Remaining resident image, part 2; Remaining resident image, part 3 |
| P30361 | [p30361.be](p30361.be) | `30361..31040` | Procedure group 30361..31040; Compiler continuation cluster; Remaining resident image, part 1; Remaining resident image, part 2; Remaining resident image, part 3 |
| P31041 | [p31041.be](p31041.be) | `31041..31056` | Procedure group 31041..31056; Compiler continuation cluster; Remaining resident image, part 1; Remaining resident image, part 2; Remaining resident image, part 3 |
| P31057 | [p31057.be](p31057.be) | `31057..32534` | Procedure group 31057..32534; Compiler continuation cluster; Remaining resident image, part 1; Remaining resident image, part 2; Remaining resident image, part 3 |
| P32535 | [p32535.be](p32535.be) | `32535..32552` | Procedure group 32535..32552; Compiler continuation cluster; Remaining resident image, part 1; Remaining resident image, part 2; Remaining resident image, part 3 |
| P32553 | [p32553.be](p32553.be) | `32553..32567` | Procedure group 32553..32567; Compiler continuation cluster; Remaining resident image, part 1; Remaining resident image, part 2; Remaining resident image, part 3 |
| P32570 | [p32570.be](p32570.be) | `32570..33063` | Procedure group 32570..33063; Compiler continuation cluster; Remaining resident image, part 1; Remaining resident image, part 2; Remaining resident image, part 3 |
| PTAIL | [snapshot.be](snapshot.be) | `33064..35777` | Trailing saved image (archive only) |

Системные имена Madlen `READ*`, `MONCARD*`, `STOP*` в адаптере сохраняют
локальные алиасы `RD`, `MC`, `ST` через `ВНЕШД`: звёздочка недопустима
в локальном выражении БЕМШ. Для обычных межмодульных входов алиасы не нужны.

Ссылки на код через внешнюю метку со смещением запрещены: целевое слово
должно иметь собственную метку `ВХОДН`, импортируемую по имени. Проверка
сборки отклоняет такую арифметику над именами из `ВНЕШ`, `ВНЕШН`, `ВНЕШД`;
ограниченные смещения подтверждённых полей данных разрешены.

Числовые операнды индексных переходов запрещены. Статическое смещение
записывается через метку целевого слова и метку базы, например
`ПЕ A02762` после `УПОТР A02745(М10)` при локальных метках.
При внешней базе используется явная разность, например
`ПЕ A04240-A03536(М2)`. Для таблицы с переменным индексом указывается
её метка, например `ПБ A16351(М15)`. Машинное полуслово сохраняется.

PDICT, DICT02, DICT03 и DICT04 объединены в dictionary.be, диапазон
01200..02744. A01400 экспортирует начало массива из 184 полных записей
01400..02737; поля доступны со смещениями 0..735. Хеш-таблица и все связи
коллизий используют локальные КОНК А(метка). PDICT как неявный вход
по-прежнему обозначает хеш-таблицу 01200. Пять служебных слов 02740..02744
сохранены после массива; PCALL начинается с 02745.

Связи коллизий в словах +2 всех 184 записей также оформлены через КОНК А(...).
Старшее полуслово сохраняет числовые флаги, младшее ссылается на следующую
запись; А(0) завершает цепочку. Все записи достижимы из 133 непустых голов.


Процедурные группы с собственным `УПОТР` выделены вместе с пулами данных:
PCONS 05213..05227 и PSEL 07107..07141. Продолжения прежних файлов —
PCOD02 и READ03. [Инвентаризация и проверка ФОРТРАН-ГДР](../docs/reports/bemsh-procedures.md).


Текущее процедурное разбиение добавляет 59 модулей Pxxxxx по адресам входов.
Пролог сохранения регистров остаётся перед собственной базой, константы и
рабочие слова — с использующими их процедурами. Входы с общим пулом остаются
группой. PCMP1 сохраняется целиком из-за ограничения на 19 явных входов.
[Полная ведомость границ и пулов](../docs/reports/bemsh-procedure-modules.md).
`make bemsh-dubna-recover` воспроизводит изменённые исходники Дубны и импорты
адаптера после `make bemsh-recover`.


При предыдущей перегруппировке PREAD включал 06130..06577;
P17624 сохраняет 17624..20072, PSUP начинается с 20073. Выделен P16341 с локальной
виртуальной базой RBASE=P16341+2000 (десятичное смещение). Исправлены базы
сравнений и ссылки возврата; отчёт содержит 0 групп внешнего базирования.
[Внедрение и проверка](../docs/reports/bemsh-external-base-review.md).
