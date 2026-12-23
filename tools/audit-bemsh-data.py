#!/usr/bin/env python3
"""Check reviewed data pools against BEMSH source layout and code entries."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[1]
P = runpy.run_path(str(ROOT/'tools/analyze-bemsh-procedures.py'))
B = P['B']


def audit():
    spec = json.loads((ROOT/'bemsh/modules.json').read_text())
    modules = [m for m in spec['modules'] if not m['archive']]
    rows = {r['slot']: r for m in modules for r in P['source_rows'](m)
            if r['op'] != 'УПОТР'}
    data = B['image'](ROOT/'build/poplan.bin')
    legacy, _, _ = B['read_listing'](ROOT/'build/poplan.lst', data,
                                    apply_reviewed_data=False)
    pools = []
    for pool in B['DATA_INVENTORY']['pools']:
        first, end = int(pool['first'], 8), int(pool['end'], 8)
        words = []
        for address in range(first, end):
            row = rows.get(address*2)
            if not row or row['op'] != 'КОНД':
                raise ValueError(f'{address:05o}: reviewed data still emitted as code')
            words.append(dict(address=f'{address:05o}', value=f'{data[address]:016o}',
                              source=f'{row["file"]}:{row["line"]}',
                              legacy_opcodes=[legacy.get(address*2+s) for s in (0, 1)]))
        pools.append(dict(**pool, words=words))
    retained = []
    for text in B['DATA_INVENTORY']['retained_code']:
        row = rows[int(text, 8)*2]
        if row['op'] in {'КОНД', 'КОНК', 'ПАМ'}:
            raise ValueError(f'{text}: established executable word was made data')
        retained.append(dict(address=text, source=f'{row["file"]}:{row["line"]}'))
    zero_code = sorted({r['slot']//2 for r in rows.values()
                        if r['op'] not in {'КОНД', 'КОНК', 'ПАМ'}
                        and data[r['slot']//2] == 0})
    if zero_code != [0o15553]:
        raise ValueError(f'unreviewed zero words emitted as code: {zero_code}')
    for module in modules:
        B['check_module_boundary']((ROOT/'bemsh'/module['file']).read_text(), module['file'])
    paths = [ROOT/'bemsh/modules.json', B['DATA_POOLS_SOURCE'], B['CALL_PROCEDURES_SOURCE'],
             ROOT/'tools/bemsh-poplan.py',
             Path(__file__)]+[ROOT/'bemsh'/m['file'] for m in modules]
    return dict(image_sha256=B['SHA'], pools=pools, retained_code=retained,
                executable_zero_words=[f'{a:05o}' for a in zero_code],
                source_hashes={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                               for p in paths})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', type=Path, default=ROOT/'docs/reports')
    args = parser.parse_args()
    result = audit()
    args.directory.mkdir(parents=True, exist_ok=True)
    (args.directory/'bemsh-data-pools.json').write_text(json.dumps(result, indent=2)+'\n')
    words = sum(len(p['words']) for p in result['pools'])
    converted = sum(any(op and op != 'КОНК' for op in w['legacy_opcodes'])
                    for p in result['pools'] for w in p['words'])
    lines = ['# Данные, ошибочно разобранные как команды', '',
             f'Проверено диапазонов: {len(result["pools"])}. Число слов: {words}; '
             f'из них {converted} прежде содержали мнемоники команд.', '',
             'Адреса восьмеричные, границы в таблице включены. Полная ведомость значений,',
             'прежних мнемоник, строк исходников и контрольных сумм — [bemsh-data-pools.json](bemsh-data-pools.json).', '',
             'Дизассемблер помечал часть слов одновременно W_CODE и W_DATA; предупреждение',
             '`next insn used as data` само по себе не доказывает, что слово является данными.',
             'Границы проверены по возвратам, следующим входам, чтению/записи ячеек',
             'и структуре таблиц. Каталог классификации — [bemsh/data-pools.json](../../bemsh/data-pools.json).', '',
             '| Данные | Назначение | Следующий вход |', '|---|---|---|']
    for pool in result['pools']:
        end = int(pool['end'], 8)-1
        lines.append(f'| {pool["first"]}..{end:05o} | {pool["role"]} | {pool["next_entry"] or "—"} |')
    lines += ['', 'В слове 15553 обе нулевые команды сохранены: оно лежит на исполняемом',
              'пути 15552 → 15554. Вход 20667 также сохранён; 20666 и 20670..20672 —',
              'заголовок и изменяемые значения кадра, а 20673 — настоящий возврат.',
              '04462, 06557, 07717, 07727, 07777 и другие прочитанные как данные команды',
              'остались кодом. Одного внешнего вида битов для классификации недостаточно.', '',
              '## Разбиение процедур', '',
              'Новые файлы начинаются на установленных входах; предыдущие заканчиваются',
              'пулом данных либо безусловной передачей управления. Общие действительные',
              'координаты регистров сохраняют связанные группы вместе:', '']
    for name, reason in B['DATA_INVENTORY']['retained_groups'].items():
        lines.append(f'- `{name}`: {reason}')
    lines += ['', 'Координата M1=22261 в модулях 16341..16777 выражена через начало',
              'каждого собственного модуля и десятичное смещение; ссылка на чужой код не требуется.',
              'Не добавлено ни одной команды. Полные слова проверяются исторической сборкой.', '']
    (args.directory/'bemsh-data-pools.md').write_text('\n'.join(lines))
    print(f'Data audit: {len(result["pools"])} pools, {words} words, '
          f'{converted} formerly decoded as instructions; executable zero word 15553 retained')


if __name__ == '__main__':
    main()
