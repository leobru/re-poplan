#!/usr/bin/env python3
"""Survey original call placement and verify reviewed procedure extractions."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[1]
B = runpy.run_path(str(ROOT/'tools/bemsh-poplan.py'))


def survey():
    data = B['image'](ROOT/'build/poplan.bin')
    halves, _, _ = B['read_listing'](ROOT/'build/poplan.lst', data)
    spec = json.loads((ROOT/'bemsh/modules.json').read_text())

    def placement(module):
        left, padded = [], []
        for address in range(int(module['first'], 8), int(module['end'], 8)):
            if halves.get(address*2) == 'ПВЛ':
                left.append(f'{address:05o}')
            if (halves.get(address*2) == 'МОДА' and data[address] >> 24 == 0o2200000
                    and halves.get(address*2+1) == 'ПВ'):
                padded.append(f'{address:05o}')
        return dict(**module, left=left, padded_right=padded,
                    mixed=bool(left and padded))

    modules = [placement(m) for m in spec['modules'] if not m['archive']]
    baseline = [placement(m) for m in B['CALL_PROCEDURES']['baseline_modules']]
    mixed = {m['name'] for m in modules if m['mixed']}
    if mixed != set(B['CALL_PROCEDURES']['retained_mixed']):
        raise ValueError(f'unreviewed mixed modules: {sorted(mixed)}')
    for module in modules:
        B['check_module_boundary']((ROOT/'bemsh'/module['file']).read_text(), module['file'])
    for parent in baseline:
        first, end = int(parent['first'], 8), int(parent['end'], 8)
        parts = [m for m in modules if first <= int(m['first'], 8) < end]
        if (parts[0]['first'] != parent['first'] or parts[-1]['end'] != parent['end']
                or any(a['end'] != b['first'] for a, b in zip(parts, parts[1:]))):
            raise ValueError(f'{parent["name"]}: extracted procedures changed its extent')
        parent['parts'] = [m['name'] for m in parts]
        parent['resolved'] = not any(m['mixed'] for m in parts)
    paths = [B['CALL_PROCEDURES_SOURCE'], B['DATA_POOLS_SOURCE'], ROOT/'bemsh/modules.json',
             ROOT/'tools/bemsh-poplan.py', Path(__file__)]+[
                 ROOT/'bemsh'/m['file'] for m in modules]
    return dict(image_sha256=B['SHA'], baseline_revision=B['CALL_PROCEDURES']['baseline_revision'],
                baseline=baseline, modules=modules, mixed=sorted(mixed),
                source_hashes={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                               for p in paths})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', type=Path, default=ROOT/'docs/reports')
    args = parser.parse_args()
    result = survey()
    args.directory.mkdir(parents=True, exist_ok=True)
    (args.directory/'bemsh-call-layout.json').write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n')
    modules = {m['name']: m for m in result['modules']}
    lines = ['# Разбиение смешанных модулей по процедурам', '',
             f'Исходное состояние: {len(result["baseline"])} смешанных модулей, ревизия '
             f'`{result["baseline_revision"]}`. После разбиения смешанными остаются '
             f'{len(result["mixed"])} групп.', '',
             'Позиции вызовов измерены в исходном образе.',
             'Левый вызов — ПВ в левом полуслове; правый с заполнением —',
             'пара МОДА 0 слева и ПВ справа. Ведомость фиксирует эти признаки',
             'для уточнения происхождения отдельных процедур.', '',
             '| Исходный модуль | Процедурные файлы: левых / правых с заполнением |',
             '|---|---|']
    for parent in result['baseline']:
        parts = [modules[name] for name in parent['parts']]
        text = ', '.join(f'[{m["name"]}](../../bemsh/{m["file"]}) '
                         f'{len(m["left"])}/{len(m["padded_right"])}' for m in parts)
        lines.append(f'| {parent["name"]} | {text} |')
    lines += ['', '## Основания разрезов', '']
    for name, reason in B['CALL_PROCEDURES']['evidence'].items():
        lines.append(f'- `{name}`: {reason}')
    lines += ['', '## Оставшиеся смешанные группы', '']
    for name in result['mixed']:
        lines.append(f'- `{name}`: '+B['CALL_PROCEDURES']['retained_mixed'][name])
    lines += ['', 'В частности, 01023L и 01024R стоят последовательно в одном компиляторном',
              'пути. Поэтому смешение сохраняется и внутри отдельных процедур.', '',
              '17560..17562 — общая трёхсловная запись сохранённых значений. Две ссылки',
              'из 17175 обращаются к полям этой записи по М3, а не базируют чужой код.',
              'Запись экспортируется одним входом 17560; поля имеют смещения +1/+2.', '',
              'Предыдущие тела заканчиваются данными или безусловными передачами управления;',
              'разрез по 01120 отвергнут из-за проваливания из 01117. Общие настоящие',
              'координаты компиляторных и печатающих продолжений сохранены внутри групп.',
              'Новых команд нет; все исходные адреса сохранены.', '',
              'Полная ведомость позиций, границ и контрольных сумм: [bemsh-call-layout.json](bemsh-call-layout.json).', '']
    (args.directory/'bemsh-call-layout.md').write_text('\n'.join(lines))
    print(f'Call layout: {len(result["baseline"])} original mixed modules, '
          f'{len(result["mixed"])} retained; '
          f'{sum(len(m["left"]) for m in result["modules"])} left calls, '
          f'{sum(len(m["padded_right"]) for m in result["modules"])} padded right calls')


if __name__ == '__main__':
    main()
