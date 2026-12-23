#!/usr/bin/env python3
"""Inventory quoted indexed operands without rewriting BEMSH.

Static base candidates are suggestions, not register invariants. Optional
historical traces provide observations only for the supplied workloads.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import re
import runpy

ROOT = Path(__file__).resolve().parents[1]
BEMSH = runpy.run_path(str(ROOT/'tools/bemsh-poplan.py'))
MNEMONIC = dict(zip(
    'СЧ ЗП И НТЖ МОДА МОД СЧМ СЛИА ВЧ СЛЦ УИА РЗБ УМН СЛ ВЧОБ ЗПМ ИЛИ СД Э71 Э72 Э64 УИИ СЛИ Э75 Э67 Э70'.split(),
    'xta atx aax aex utc wtc xts utm a-x arx vtm aux a*x a+x x-a stx aox asx *71 *72 *64 mtj j+m *75 *67 *70'.split()))
SKIP = {'СТАРТ', 'ЭКВ', 'ВНЕШН', 'ВНЕШД', 'ВХОДН', 'ФИНИШ', 'М', 'Б', 'ВНЕШ', 'ЭКВИВ', 'УПОТР', 'ОТМЕН'}


def inventory(data, digits=3):
    """Reconstruct assembler halfword locations; check every decoded operand."""
    pattern = re.compile(r"'" + '.'*digits + r"'\(")
    operand = re.compile(r"'([0-7]{" + str(digits) + r"})'\(М([0-7]+)\)")
    spec = json.loads((ROOT/'bemsh/modules.json').read_text())
    rows, owners, exports = [], {}, set()
    for module in spec['modules']:
        first, end = int(module['first'], 8), int(module['end'], 8)
        owners.update({a: module['name'] for a in range(first, end)})
        exports.update(module['exports'])
        # Default first-word module entries do not consume explicit entry slots.
        exports.add(f'A{first:05o}')
        address, half = first, 0
        path = ROOT/'bemsh'/module['file']
        for number, line in enumerate(path.read_text().splitlines(), 1):
            if not line.strip() or line.startswith('*'):
                continue
            tokens = line.split()
            op = tokens[0] if line[0].isspace() else tokens[1]
            if op in SKIP:
                continue
            if not line[0].isspace():
                address, half = address+half, 0
            if op == 'КОНД':
                address, half = address+half+1, 0
                continue
            if op == 'ПАМ':
                address, half = address+half+int(tokens[-1]), 0
                continue
            if op in {'ПВЛ', 'Э66'}:
                address, half = address+half, 0
            elif re.fullmatch(r'Э[0-7]{2}', op):
                half = 1
            if pattern.search(line):
                match = operand.search(line)
                row = dict(file=str(path.relative_to(ROOT)), line=number,
                           pc=f'{address:05o}', half='R' if half else 'L',
                           op=op, source=line.strip(), module=module['name'],
                           slot=address*2+half)
                if match:
                    offset, reg = (int(x, 8) for x in match.groups())
                    raw = data[address] >> 24 if not half else data[address] & 0xffffff
                    _, actual_reg, _, actual_offset = BEMSH['fields'](raw)
                    assert (reg, offset) == (actual_reg, actual_offset), row
                    row.update(register=f'{reg:o}', offset=f'{offset:0{digits}o}')
                    row['kind'] = ('immediate' if op in {'УИА', 'СЛИА'} else
                                   'register-operation' if op in {'УИИ', 'СЛИ'} else
                                   'service' if op.startswith('Э') else
                                   'modifier' if op == 'МОДА' else 'memory')
                else:
                    row.update(register='', offset='', kind='pattern-only')
                rows.append(row)
            half += 1
            if op == 'ПВ' and half % 2:
                half += 1  # ПАМ 0 in the call macro
            address, half = address+half//2, half % 2
        assert address+half == end, (module['file'], oct(address), half, oct(end))
    # This is a line inventory, just like grep, not a count of substrings.
    actual = sum(bool(pattern.search(line)) for path in (ROOT/'bemsh').glob('*.be')
                 for line in path.read_text().splitlines())
    assert len(rows) == actual, (len(rows), actual)
    return rows, owners, exports


def observations(rows, paths, data):
    wanted = defaultdict(list)
    for row in rows:
        if row['kind'] != 'pattern-only':
            wanted[(int(row['pc'], 8), MNEMONIC[row['op']],
                    int(row['offset'], 8), int(row['register'], 8))].append(row)
    instruction = re.compile(r'^([0-7]{5}): (\S+)\s*(?:([0-7]+))?(?:\(([0-7]+)\))?\s+.*?acc=([0-7]{16})(?: r\[([0-7]+)\]=([0-7]+))?')
    store = re.compile(r'^\s+([0-7]{5}): store ([0-7]{16})')
    evidence = defaultdict(lambda: defaultdict(Counter))
    trace_info = []
    for path in paths:
        dirty, executed = set(), 0
        for line in path.open():
            write = store.match(line)
            if write:
                address, value = (int(x, 8) for x in write.groups())
                if address < len(data) and value != data[address]:
                    dirty.add(address)
                else:
                    dirty.discard(address)
                continue
            match = instruction.match(line)
            if not match:
                continue
            pc, op, offset, reg, acc, printed_reg, base = match.groups()
            pc, offset, reg = int(pc, 8), int(offset or '0', 8), int(reg or '0', 8)
            # *75 writes generated code as well; discard any subsequently
            # modified source instruction even if its mnemonic still matches.
            if op == '*75':
                address = (offset+int(base or '0', 8)) & 0o77777
                if address and address < len(data):
                    if int(acc, 8) != data[address]:
                        dirty.add(address)
                    else:
                        dirty.discard(address)
            if pc in dirty:
                continue
            hits = wanted.get((pc, op, offset, reg), ())
            if hits and printed_reg is not None and int(printed_reg, 8) == reg:
                for row in hits:
                    evidence[row['slot']][str(path.relative_to(ROOT))][int(base, 8)] += 1
                executed += 1
        trace_info.append(dict(path=str(path.relative_to(ROOT)), bytes=path.stat().st_size,
                               matched_instructions=executed))
    return evidence, trace_info


def analyze(paths, digits=3):
    data = BEMSH['image'](ROOT/'build/poplan.bin')
    halves, _, _ = BEMSH['read_listing'](ROOT/'build/poplan.lst', data)
    rows, owners, exports = inventory(data, digits)
    candidates = BEMSH['based_branches'](
        data, halves, [('ALL', 'all', 0o1000, 0o33064, 'analysis only')])
    evidence, traces = observations(rows, paths, data)
    for row in rows:
        slot = row['slot']
        observed = Counter()
        for counts in evidence[slot].values():
            observed.update(counts)
        row['observed_bases'] = ','.join(f'{base:05o}:{count}' for base, count in sorted(observed.items()))
        row['trace_cases'] = ','.join(evidence[slot])
        row['candidate_base'] = row['candidate_target'] = row['target_module'] = ''
        row['expression'] = row['new_exports'] = ''
        previous = slot-1
        modified = False
        if previous in halves and halves[previous] != 'КОНК':
            raw = data[previous//2] >> 24 if previous % 2 == 0 else data[previous//2] & 0xffffff
            long, reg, op, offset = BEMSH['fields'](raw)
            modified = long and op in {0o22, 0o23} and bool(reg or offset)
        if row['kind'] != 'memory':
            row['resolution'] = row['kind']
        elif modified:
            row['resolution'] = 'preceded-by-modifier'
        elif row['register'] == '17':
            row['resolution'] = 'hardware-stack'
        elif slot in candidates:
            base, target = candidates[slot]
            row.update(candidate_base=f'{base:05o}', candidate_target=f'{target:05o}',
                       target_module=owners.get(target, ''),
                       expression=f'A{target:05o}-A{base:05o}(М{row["register"]})')
            needed = [f'A{a:05o}' for a in (base, target)
                      if owners.get(a) != row['module'] and f'A{a:05o}' not in exports]
            row['new_exports'] = ','.join(dict.fromkeys(needed))
            row['resolution'] = ('candidate-unobserved' if not observed else
                                 'candidate-agrees' if set(observed) == {base} else
                                 'candidate-conflicts')
        elif len(observed) > 1:
            row['resolution'] = 'multiple-observed-bases'
        elif observed:
            row['resolution'] = 'one-observed-base'
        else:
            row['resolution'] = 'unobserved'
    return rows, traces


def two_digit_notes(rows):
    kinds = Counter(r['kind'] for r in rows)
    counts = Counter(r['resolution'] for r in rows)
    frame_copies = sum(r['op'] == 'УИИ' and r['register'] == '17'
                       and r['offset'] == '13' for r in rows)
    missing = {name for r in rows if r['resolution'] == 'candidate-agrees'
               for name in r['new_exports'].split(',') if name}
    lines = ['## Смысл двухзначных операндов', '',
             f'УИИ и СЛИ дают {kinds["register-operation"]} совпадений. '
             'В `УИИ 13(М17)` число 13 выбирает М13, а М17 является источником; '
             'это копирование указателя стека в регистр кадра при нулевом модификаторе. '
             f'Таких копирований в выборке {frame_copies}. '
             'В `СЛИ 11(М12)` число 11 выбирает М11, к которому прибавляется М12. '
             'Входящий модификатор может изменить номер назначения; '
             'его требуется учитывать при оформлении команды. '
             'Их следует оформлять как операции над именованными регистрами, '
             'а не разности адресных меток.', '',
             f'УИА/СЛИА дают ещё {kinds["immediate"]} совпадений. '
             'Это начальные значения, размеры резервирования, шаги указателей; '
             'для них уместны имена величин после установления назначения.', '',
             'Из 668 обращений к памяти 356 используют М13, 178 — М16, 108 — М1, '
             '11 — М10, 7 — М3, 5 — М2, 2 — М11, 1 — М4. '
             'М13 в телах с кадровым прологом задаёт базу активации. '
             'Но в читателе 06600 и процедуре 12036 он является постоянной базой кода/данных: '
             'назначение регистра нужно определять для каждой процедуры. '
             'Например, в 26132 М16 получается через `МОД 5(М13); УИА (М16)`; '
             'последующие поля 14/15(М16) относятся к извлечённому указателю, '
             'а не к постоянным адресам.', '',
             f'Число разных отсутствующих внешних имён для наблюдавшихся автоматических '
             f'кандидатов: {len(missing)}. `new_exports` учитывает оба слова '
             'предлагаемой разности, но не проверяет наличие локальной метки; '
             'это оценка интерфейса, а не готовая замена. '
             'Действуют ограничения 19 явных входов на модуль и каталога PERSO.', '',
             'Группы кандидатов на фиксированную базу:', '',
             '| База | Регистр | Совпало с трассами | Не наблюдалось | Противоречие |',
             '|---|---|---:|---:|---:|']
    groups = defaultdict(Counter)
    for row in rows:
        if row['candidate_base']:
            groups[row['candidate_base'], row['register']][row['resolution']] += 1
    for (base, reg), group in sorted(groups.items()):
        lines.append(f'| {base} | М{reg} | {group["candidate-agrees"]} | '
                     f'{group["candidate-unobserved"]} | {group["candidate-conflicts"]} |')
    lines += ['', '## Дополнительные фиксированные источники МОД', '',
              'Общий анализатор кандидатов не рассматривает длинную команду МОД (WTC) '
              'как чтение данных. Для 17 строк со статусом `one-observed-base` '
              'база дополнительно установлена разбором прологов 03206, 03461, 04426, '
              '12164, 13362, 21141, 21464 и 21536. Трассы согласуются с этими базами. '
              'Именовать можно ячейку, из которой МОД читает модификатор; '
              'его содержимое и конечный адрес следующей команды остаются вычисляемыми.', '',
              '| Команда | База | Ячейка модификатора |', '|---|---|---|']
    for row in rows:
        if row['resolution'] == 'one-observed-base' and row['op'] == 'МОД':
            base = int(row['observed_bases'].split(':')[0], 8)
            target = (base+int(row['offset'], 8)) & 0o77777
            lines.append(f'| {row["pc"]}{row["half"]}: {row["source"]} | '
                         f'{base:05o} | A{target:05o} |')
    lines += ['', 'Итого 9 автоматических кандидатов, согласованных с трассами, '
              'и эти 17 разобранных источников МОД дают 26 обращений для следующего '
              'этапа именования. У остальных трёх строк с единственной наблюдаемой базой '
              '(04711, 04713 и 05271) статическое обоснование ещё не завершено.', '',
              '## Динамические объекты и недостаток покрытия', '',
              'Шесть мест с несколькими базами — 11066 (поле 10 через М11), '
              '11123 (поле 10 через М3), 11127/11133/11142 (поле 11 через М3), '
              '11576 (поле 10 через М3). В 11053 и 11102 видны вызовы аллокатора '
              '05430 и копирование возвращённого М16 в М11/М3. '
              'Например, М3 в группе 11123..11142 принимал 64773, 65150, 65200 и 65652. '
              'Здесь уместны имена полей выделяемого объекта, а не абсолютные метки.', '',
              'Три обращения зависят от непосредственно предыдущего модификатора: '
              '13146 ЗП 13(М16), 13224 СЧМ 52(М16), 17277 ЗП 20(М11).', '',
              'Из 99 ненаблюдавшихся кандидатов 97 используют М1=15117; '
              'они дополняют аналогичную группу трёхзначных смещений. '
              'Остальные два используют М10=17472. '
              'У 531 обращения нет ни наблюдений, ни однозначного автоматического кандидата. '
              'Они сосредоточены в compiler3.be, characters.be, library.be, resident2.be '
              'и runtime5-02.be. Отсутствие исполнения не доказывает динамический характер.', '']
    lines += ['', 'Случаи, где трассы опровергли предложенную постоянную базу:', '',
              '| Место | Команда | Кандидат базы | Наблюдавшиеся базы:число |',
              '|---|---|---|---|']
    for row in rows:
        if row['resolution'] == 'candidate-conflicts':
            lines.append(f'| {row["file"]}:{row["line"]} ({row["pc"]}{row["half"]}) | '
                         f'{row["source"]} | {row["candidate_base"]} | '
                         f'{row["observed_bases"]} |')
    if not counts['candidate-conflicts']:
        lines.append('| В этом корпусе не обнаружены | | | |')
    return lines+['']


def analysis_notes(rows, digits):
    if digits == 3:
        return ['## Где продолжать именование', '',
              'В первую очередь стоит проверить рабочую область компилятора: М2=03536, '
              'смещения 0624/0627/0630 и соседние. Ранее именованные обращения 0626 ведут в 04364. '
              'Остальные числовые поля этой области нельзя автоматически объявить динамическими.', '',
              'В `library.be` и резидентных процедурах много обращений через М13. '
              'Полный пролог 23772 копирует М17 в М13 и резервирует кадр; '
              'операнды таких тел обозначают поля активации. Для них нужны имена полей/разности '
              'меток структуры, а не метки по единственному абсолютному адресу из трассы. '
              'Номер М13 сам по себе не доказывает кадровое назначение во всех местах.', '',
              'В `work-03.be` процедура 17624 явно устанавливает М1=17624. '
              'Из 88 совпадений здесь 83 получили такой статический кандидат: '
              '75 согласованы с трассами, 8 не наблюдались. Ещё 3 наблюдались с единственной '
              'базой без статического кандидата; 2 команды СД зависят от МОД. '
              'Копирование М16 в М1 в предыдущей процедуре 17602 относится к другому '
              'соглашению и не определяет базу тела 17624.', '',
              'У `runtime5-03.be` все 41 совпадение — кандидаты относительно 15117. '
              'Установки этой базы видны, например, в процедуре 14471; эти ветви '
              'не исполнены выбранными тестами. Нужны отдельные входные примеры.', '',
              'У 282 обращений нет ни наблюдений, ни однозначного кандидата: '
              '83 через М13 (все в library.be), 138 через М14 '
              '(73 library.be, 48 resident2.be, 16 compiler3.be, 1 compiler2.be), '
              '29 через М1, 28 через М4, по 2 через М2 и М10. '
              'Это прежде всего пробел в доказательствах. М14 часто служит собственной базой '
              'резидентной процедуры, но после восстановления и вычисляемых входов '
              'его значение надо подтверждать отдельно.', '',
              'Шесть обращений непосредственно зависят от модификатора: '
              '03022 ЗП 164(М1), 13160 ЗПМ 506(М1), 13204 СЧ 507(М1), '
              '16146 ЗП 233(М10), 17702 СД 206(М1), 17704 СД 210(М1). '
              'Именование смещения возможно только после разбора источника модификатора.', '',
              '`new_exports` перечисляет отсутствующие внешние имена для предложенной разности '
              '(без проверки наличия локальной метки на целевом слове). '
              'Это нижняя оценка изменений интерфейса, не готовый патч. '
              'Для 314 наблюдавшихся кандидатов ведомость насчитала 99 разных отсутствующих '
              'внешних имён. В PCMP2 уже 19 явных входов. '
              'При реализации действует предел 19 явных входов на модуль и общий предел '
              'каталога PERSO; понадобится продуманное размещение данных/границ модулей.', '',
        ]
    return two_digit_notes(rows)


def write_report(rows, traces, directory, digits=3):
    directory.mkdir(parents=True, exist_ok=True)
    stem = 'remaining-indexed-operands' + ('-2digit' if digits == 2 else '')
    table = directory/(stem+'.tsv')
    columns = [k for k in rows[0] if k != 'slot']
    with table.open('w') as out:
        writer = csv.DictWriter(out, fieldnames=columns, delimiter='\t', lineterminator='\n', extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)
    counts = Counter(row['resolution'] for row in rows)
    lines = ['# Оставшиеся числовые операнды БЕМШ', '',
             f'Выборка: `grep "\x27{"."*digits}\x27(" bemsh/*.be`. '
             f'Всего {len(rows)} строк. Каждая строка сопоставлена с полусловом исходного образа; '
             'номер регистра и смещение проверены по двоичному коду. Исходники не изменялись.', '',
             f'Полная построчная ведомость: [{stem}.tsv]({stem}.tsv).', '',
             '## Классификация', '', '| Назначение | Строк |', '|---|---:|']
    kinds = Counter(row['kind'] for row in rows)
    lines += [f'| {kind} | {count} |' for kind, count in sorted(kinds.items())]
    lines += ['', '`immediate`: УИА/СЛИА задают или изменяют регистр, а не читают память. '
              '`register-operation`: УИИ/СЛИ копируют или складывают регистры; '
              'число в адресном поле выбирает регистр назначения и не является смещением памяти. '
              '`service`: аргументы экстракодов требуют разбора их контрактов. '
              '`modifier`: МОДА формирует модификатор следующей команды. '
              '`memory` включает МОД, читающую модификатор из памяти. '
              '`pattern-only`: совпадение регулярного выражения без числового операнда.', '',
              '| Результат проверки | Строк |', '|---|---:|']
    lines += [f'| {kind} | {count} |' for kind, count in sorted(counts.items())]
    lines += ['', '## Как читать результаты', '',
              '- `candidate-agrees`: статический анализ предложил базу; во всех наблюдениях она совпала. '
              'Это основание для следующей проверки, а не доказательство для всех вызывающих процедур.',
              '- `candidate-unobserved`: предложена база, но эти тесты не исполнили обращение.',
              '- `candidate-conflicts`: трасса показала другую базу хотя бы один раз. '
              'Нельзя объявлять предложенную цель постоянным адресом данных.',
              '- `preceded-by-modifier`: непосредственно перед командой стоит ненулевой МОДА/МОД. '
              'Простая сумма базы и смещения не определяет конечный адрес.',
              '- `multiple-observed-bases`: без статического кандидата; встречались разные базы. '
              'Это может быть указатель на объект, кадр или общее подпрограммное соглашение.',
              '- `one-observed-base`: одно наблюдаемое значение без независимого статического обоснования.',
              '- `unobserved`: нет наблюдений и однозначного статического кандидата.', '',
              'Кандидаты получены существующим анализатором `based_branches` с одной общей областью '
              'владения для всего кода: так видны ссылки через границы модулей. '
              'Его лексические допущения не доказывают сохранность регистра при вызовах. '
              'Таблица явно отделяет предложения от наблюдений. '
              'Статус модификатора проверяет только непосредственно предшествующее полуслово; '
              'вычисляемые входы и цепочки модификаторов требуют отдельного разбора.', '',
    ]
    lines += analysis_notes(rows, digits)
    lines += ['Примеры согласованных с трассами кандидатов:', '',
              '| Исходник | Команда | Предлагаемая разность | Новые внешние имена |', '|---|---|---|---|']
    examples = [r for r in rows if r['resolution'] == 'candidate-agrees']
    for row in examples[:16]:
        lines.append(f'| {row["file"]}:{row["line"]} ({row["pc"]}{row["half"]}) | '
                     f'{row["op"]} {row["offset"]}(М{row["register"]}) | '
                     f'{row["expression"]} | {row["new_exports"] or "—"} |')
    lines += ['', '## По файлам', '', '| Файл | Все совпадения | Кандидат совпал с трассами | '
              'Кандидат противоречит трассам | Без наблюдений и кандидата |', '|---|---:|---:|---:|---:|']
    for file in sorted({row['file'] for row in rows}):
        subset = [r for r in rows if r['file'] == file]
        count = Counter(r['resolution'] for r in subset)
        lines.append(f'| {file} | {len(subset)} | {count["candidate-agrees"]} | '
                     f'{count["candidate-conflicts"]} | {count["unobserved"]} |')
    lines += ['', '## Доказательства и воспроизведение', '',
              f'Исходный образ SHA-256: `{BEMSH["SHA"]}`. '
              'Трассы сняты историческим ПОПЛАНом через `tools/run-dispak.sh --bootstrap -t -t poplan.b6`. '
              'Все три дополнительных прогона завершились с кодом 0; '
              'статусы сохранены в `artifacts/bemsh-operand-analysis/status.json`. '
              'В каждой трассе учитываются только совпадающие адрес, мнемоника, смещение и регистр; '
              'слова, изменённые относительно исходного образа, исключаются. '
              'Наблюдения ограничены указанным корпусом.', '',
              '| Трасса | Байт | Совпавших исполнений |', '|---|---:|---:|']
    for trace in traces:
        lines.append(f'| {trace["path"]} | {trace["bytes"]} | {trace["matched_instructions"]} |')
    lines += ['', '```sh', f'python3 tools/analyze-bemsh-operands.py --digits {digits} \\',
              '  --trace build/trace.quine \\',
              '  --trace artifacts/bemsh-operand-analysis/language/historical.trace \\',
              '  --trace artifacts/bemsh-operand-analysis/standard/historical.trace \\',
              '  --trace artifacts/bemsh-operand-analysis/zone1224/historical.trace', '```', '',
              'Обычная сборка и команда анализа исходники БЕМШ не переписывают. '
              'Повторная генерация отчёта после изменения исходников изменит номера строк и статистику.', '']
    (directory/(stem+'.md')).write_text('\n'.join(lines))
    snapshot = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in [ROOT/'bemsh/macros.inc']+sorted((ROOT/'bemsh').glob('*.be'))}
    (directory/(stem+'-sources.json')).write_text(
        json.dumps(snapshot, indent=2)+'\n')
    print(json.dumps(dict(total=len(rows), kinds=kinds, resolutions=counts), indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--digits', type=int, choices=(2, 3), default=3)
    parser.add_argument('--trace', action='append', type=Path, default=[])
    parser.add_argument('--directory', type=Path, default=ROOT/'docs/reports')
    args = parser.parse_args()
    rows, traces = analyze([path.resolve() for path in args.trace], args.digits)
    write_report(rows, traces, args.directory, args.digits)


if __name__ == '__main__':
    main()
