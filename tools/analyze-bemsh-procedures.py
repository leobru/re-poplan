#!/usr/bin/env python3
"""Inventory self-addressed BEMSH scopes and candidate left-call entries.

Usage: python3 tools/analyze-bemsh-procedures.py
These are candidates, not inferred procedure extents. Data pools and incoming
continuations must be reviewed before extracting a source file.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import runpy

ROOT = Path(__file__).resolve().parents[1]
B = runpy.run_path(str(ROOT/'tools/bemsh-poplan.py'))
META = {'СТАРТ', 'М', 'Б', 'ЭКВ', 'ЭКВИВ', 'ВХОДН', 'ВНЕШ', 'ВНЕШН',
        'ВНЕШД', 'ФИНИШ', 'ОТМЕН'}


def source_rows(module):
    slot = int(module['first'], 8)*2
    result = []
    for number, line in enumerate((ROOT/'bemsh'/module['file']).read_text().splitlines(), 1):
        if not line.strip() or line.startswith('*'):
            continue
        parts = line.split(None, 2)
        label = '' if line[0].isspace() else parts[0]
        op = parts[0] if not label else parts[1]
        arg = ' '.join(parts[1:]) if not label else parts[2] if len(parts)>2 else ''
        if op in META:
            continue
        if label or op in {'КОНД', 'ПАМ', 'ПВЛ', 'Э66'}:
            slot = (slot+1)//2*2
        if re.fullmatch(r'Э[0-7]{2}', op):
            slot |= 1
        result.append(dict(slot=slot, file='bemsh/'+module['file'], line=number,
                           module=module['name'], op=op, operand=arg, label=label))
        if op != 'УПОТР':
            slot += 2 if op == 'КОНД' else 2*int(arg) if op == 'ПАМ' else 1
            if op == 'ПВ':
                slot = (slot+1)//2*2  # ПВО followed by ПАМ 0
    if (slot+1)//2 != int(module['end'], 8):
        raise ValueError(f'{module["name"]}: source extent differs from manifest')
    return result


def analyze():
    spec = json.loads((ROOT/'bemsh/modules.json').read_text())
    modules = [m for m in spec['modules'] if not m['archive']]
    rows = [r for m in modules for r in source_rows(m)]
    code = {r['slot']: r for r in rows if r['op'] not in {'КОНД', 'КОНК', 'ПАМ', 'УПОТР'}}
    data = B['image'](ROOT/'build/poplan.bin')
    entries = defaultdict(set)
    for row in code.values():
        if row['label']:
            entries[row['slot']//2].add('source label')
        if row['op'] in {'ПВ', 'ПВЛ'}:
            raw = data[row['slot']//2] >> 24 if row['slot'] % 2 == 0 else data[row['slot']//2] & 0xffffff
            target = B['fields'](raw)[3]
            if target*2 in code:
                entries[target].add('call target; modifier context requires review')
    for address, word in enumerate(data):
        if word & 0o7700000000000000 == 0o6600000000000000:
            target = word & 0o77777
            if target*2 in code:
                entries[target].add('function-shaped word; provenance requires review')
    own = {}
    for row in rows:
        match = re.fullmatch(r'A([0-7]{5})\(М([0-7]+)\)', row['operand'])
        if row['op'] != 'УИА' or not match:
            continue
        base = int(match[1], 8)
        if not 0 <= row['slot']-base*2 <= 16 or base*2 not in code:
            continue
        uses = [r['line'] for r in rows if r['file'] == row['file'] and
                r['op'] == 'УПОТР' and r['operand'] == row['operand']]
        if not uses:
            continue
        item = own.setdefault(base, dict(base=f'{base:05o}', file=row['file'],
                              module=row['module'], loads=[], using_lines=uses))
        item['loads'].append(dict(line=row['line'], register=match[2],
                                 pc=f'{row["slot"]//2:05o}'))
    left = []
    for address, reasons in sorted(entries.items()):
        row = code.get(address*2)
        if row and row['op'] in {'ПВ', 'ПВЛ'}:
            left.append(dict(entry=f'{address:05o}', file=row['file'], line=row['line'],
                             call=row['operand'], reasons=sorted(reasons),
                             classification=('POPLAN POP_ACC' if row['operand']=='A03277(М15)'
                                             else 'callee/prologue review; language unassigned')))
    return modules, list(own.values()), left


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', type=Path, default=ROOT/'docs/reports')
    args = parser.parse_args()
    modules, own, left = analyze()
    paths = [ROOT/'bemsh/modules.json', ROOT/'bemsh/macros.inc', B['DATA_POOLS_SOURCE'],
             B['CALL_PROCEDURES_SOURCE'],
             ROOT/'tools/bemsh-poplan.py', Path(__file__)]+[
        ROOT/'bemsh'/m['file'] for m in modules]
    inventory = []
    for module in modules:
        rows = source_rows(module)
        code_words = {r['slot']//2 for r in rows
                      if r['op'] not in {'КОНД', 'КОНК', 'ПАМ', 'УПОТР'}}
        data_words = set()
        for row in rows:
            if row['op'] in {'КОНД', 'КОНК', 'ПАМ'}:
                count = int(row['operand']) if row['op'] == 'ПАМ' else 1
                data_words.update(range(row['slot']//2, row['slot']//2+count))
        pools = []
        for address in sorted(data_words-code_words):
            if pools and pools[-1][1] == address:
                pools[-1][1] += 1
            else:
                pools.append([address, address+1])
        using = {r['operand'] for r in rows if r['op'] == 'УПОТР'}
        data_bases = set()
        for row in rows:
            match = re.fullmatch(r'A([0-7]{5})\(М[0-7]+\)', row['operand'])
            if (row['op'] == 'УИА' and match and row['operand'] in using and
                    int(match[1], 8) in data_words-code_words):
                data_bases.add(match[1])
        source = (ROOT/'bemsh'/module['file']).read_text()
        virtual_bases = [dict(symbol=alias, anchor=module['first'],
                              bias_decimal=int(bias),
                              value=f'{int(module["first"], 8)+int(bias):05o}')
                         for alias, anchor, bias in re.findall(r'\((\w+),(\w+)\+([0-9]+)\)', source)
                         if anchor == module['name']]
        inventory.append(dict(name=module['name'], file='bemsh/'+module['file'],
                              first=module['first'], end=module['end'],
                              self_bases=[x['base'] for x in own if x['module']==module['name']],
                              data_bases=sorted(data_bases), virtual_bases=virtual_bases,
                              typed_data=[dict(first=f'{a:05o}', end=f'{b:05o}') for a, b in pools],
                              tail=B['check_module_boundary'](
                                  (ROOT/'bemsh'/module['file']).read_text(), module['file']),
                              exports=module['exports']))
    payload = dict(source_hashes={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                                  for p in paths}, self_bases=own, left_call_entries=left,
                   procedure_modules=inventory,
                   reviewed_partitions={name: dict(first=f'{first:05o}', end=f'{end:05o}',
                                                   cuts=[f'{a:05o}' for a in cuts])
                                        for name, (first, end, cuts) in B['PROCEDURE_PARTITIONS'].items()},
                   caveat='Self-addressed scopes and labeled/callable entries are not proven procedure boundaries.')
    args.directory.mkdir(parents=True, exist_ok=True)
    (args.directory/'bemsh-procedures.json').write_text(json.dumps(payload, ensure_ascii=False, indent=2)+'\n')
    report = [
        '# Процедурное разбиение резидента БЕМШ', '',
        'Генератор: tools/analyze-bemsh-procedures.py. Адреса восьмеричные; границы в таблице включены.', '',
        'Пролог сохранения регистров включён в файл процедуры. Взаимосвязанные входы с общим пулом',
        'остаются группой. Таблица перечисляет явно типизированные данные КОНД/ПАМ и полные',
        'слова КОНК; она не объявляет данными остальные слова по сходству их битов.',
        'У начальной части модуля могут быть дополнительные точки входа без собственной базы.', '',
        '| Модуль | Диапазон | Собственные базы | Типизированные пулы данных | Конец | Явных входов |',
        '|---|---|---|---|---|---:|',
    ]
    for item in inventory:
        pools = ', '.join(p['first'] if int(p['end'], 8)-int(p['first'], 8)==1 else
                          f'{p["first"]}..{int(p["end"], 8)-1:05o}' for p in item['typed_data'])
        tail = 'данные' if item['tail']=='data' else 'безусловный переход'
        bases = item['self_bases']+[a+' (данные)' for a in item['data_bases']]+[
            f'{v["symbol"]}={v["anchor"]}+{v["bias_decimal"]} дес.' for v in item['virtual_bases']]
        report.append(f'| [{item["name"]}](../../{item["file"]}) | '
                      f'{item["first"]}..{int(item["end"], 8)-1:05o} | '
                      f'{", ".join(bases) or "—"} | {pools or "—"} | '
                      f'{tail} | {len(item["exports"])} |')
    report += ['', 'Полная ведомость, проверенные разрезы и контрольные суммы — [bemsh-procedures.json](bemsh-procedures.json).', '']
    (args.directory/'bemsh-procedure-modules.md').write_text('\n'.join(report))
    print(f'{len(own)} self-addressed scopes; {len(left)} candidate entries beginning with a left-half call')


if __name__ == '__main__':
    main()
