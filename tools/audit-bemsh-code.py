#!/usr/bin/env python3
"""Audit executable words hidden as KOND using independently seeded disassembly."""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
BEMSH = runpy.run_path(str(ROOT / 'tools/bemsh-poplan.py'))
# Image-matching raw CPU traces: coverage-expansion/nonword (07503) and
# baseline-language-coverage (21237, 21240). See bemsh-code-recovery.md.
OBSERVED = {0o7503, 0o21237, 0o21240}
# Computed dispatch at 15403R has no direct edge to its table/case bodies.
# 15475 is a function descriptor; the constant pool starts at 15573.
REVIEWED_DISPATCH_CODE = (range(0o15404, 0o15442),
                          range(0o15444, 0o15475),
                          range(0o15502, 0o15573))


def ranges(addresses):
    result = []
    for address in sorted(addresses):
        if not result or address != result[-1][-1]+1:
            result.append([])
        result[-1].append(address)
    return result


def source_constants(directory):
    """Locate full-word constants, checking the emitted BEMSH word layout."""
    spec = json.loads((directory/'modules.json').read_text())
    constants = defaultdict(list)
    for module in spec['modules']:
        if module.get('archive') or module['name'] == 'PBRIDG':
            continue
        path = directory/module['file']
        address, half = int(module['first'], 8), 0
        for number, line in enumerate(path.read_text().splitlines(), 1):
            if not line.strip() or line.startswith('*'):
                continue
            fields = line.split()
            op = fields[0] if line[0].isspace() else fields[1]
            if op in {'СТАРТ', 'ЭКВ', 'ВНЕШН', 'ВНЕШД', 'ВХОДН', 'ФИНИШ', 'М', 'Б', 'ВНЕШ', 'ЭКВИВ', 'УПОТР', 'ОТМЕН'}:
                continue
            if not line[0].isspace():
                address, half = address+half, 0
            if op == 'КОНД':
                address += half
                constants[address].append(f'{path.relative_to(ROOT)}:{number}')
                address, half = address+1, 0
                continue
            if op == 'ПАМ':
                address += half + int(fields[-1])
                half = 0
                continue
            if op in {'ПВЛ', 'Э66'}:
                address, half = address+half, 0
            elif re.fullmatch(r'Э[0-7]{2}', op):
                half = 1
            half += 1
            address, half = address+half//2, half % 2
            if op == 'ПВ':
                address, half = address+half, 0  # ПАМ 0 in the call macro
        if address+half != int(module['end'], 8):
            raise ValueError(f'{path}: parsed source extent differs from the manifest')
    return constants


def analyze(image, listing, directory):
    data = BEMSH['image'](image)
    halves, _, _ = BEMSH['read_listing'](listing, data)
    roots = defaultdict(list)
    for cell in range(0o1000, 0o33064):
        word = data[cell]
        if (halves.get(cell*2, 'КОНК') != 'КОНК' or
                word & 0o7700000000000000 != 0o6600000000000000):
            continue
        if word & 0o0040000000000000 or word >> 15 & 0o777:
            continue
        entry = word & 0o77777
        if 0o2740 <= entry < 0o33064 or 0o1000 <= entry < 0o1200:
            roots[entry].append(dict(kind='function descriptor', cell=f'{cell:05o}',
                                     word=f'{word:016o}'))

    fields = BEMSH['fields']
    for base in range(0o1000, 0o33064):
        left, right = fields(data[base] >> 24), fields(data[base] & 0xffffff)
        if (left != (True, 0o14, 0o24, base) or
                right[:3] != (True, 0o14, 0o30) or not 0 < right[3] < 0o20):
            continue
        # Require the complete stack-frame prefix, not just a word which
        # happens to decode as a self-addressing VTM.
        for start in range(max(0o1000, base-10), base-1):
            first = fields(data[start] >> 24), fields(data[start] & 0xffffff)
            second = fields(data[start+1] >> 24), fields(data[start+1] & 0xffffff)
            if (first[0][:3] != (False, 0o17, 0) or
                    first[1] != (False, 0, 0o42, 0o13) or
                    second[0] != (False, 0o17, 0o44, 0o13) or
                    second[1][:3] != (True, 0o17, 0o25)):
                continue
            prefix = [fields((data[a] >> 24) if side == 0 else data[a] & 0xffffff)
                      for a in range(start+2, base) for side in (0, 1)]
            allowed = {(False, 0, 0o43), (False, 0o17, 0), (True, 0, 0o22)}
            if not prefix or any(item[:3] not in allowed for item in prefix):
                continue
            if (start > 0o1000 and fields(data[start-1] >> 24) == (False, 0, 0o37, 3)
                    and fields(data[start-1] & 0xffffff) == (True, 0, 0o22, 0)):
                start -= 1
            roots[start].append(dict(kind='stack-frame prologue', base=f'{base:05o}',
                                      body=f'{base+right[3]:05o}', register='14'))
            break

    entries = {int(a, 8) for a in re.findall(r'case (0[0-7]{4,5}):',
                                            (ROOT/'src/machine_cpu.cpp').read_text())}
    for entry in entries:
        if 0o1000 <= entry < 0o33064 and entry*2 not in halves:
            roots[entry].append(dict(kind='semantic dispatch entry'))
    for entry in OBSERVED:
        roots[entry].append(dict(kind='image-matching raw coverage trace'))
    for span in REVIEWED_DISPATCH_CODE:
        for entry in span:
            roots[entry].append(dict(kind='reviewed 15377 computed-dispatch code'))

    # A data override must never hide an independently established entry.
    for entry in roots:
        if any(first <= entry < end for first, end in BEMSH['REVIEWED_DATA_POOLS']):
            raise ValueError(f'{entry:05o}: executable root was classified as data')

    directory.mkdir(parents=True, exist_ok=True)
    discovered = defaultdict(set)
    # Analyze each strong entry independently. A known first instruction
    # does not imply that its computed branches have all been discovered.
    selected = roots
    for pc in sorted(selected):
        path = directory / f'{pc:05o}.lst'
        with path.open('w') as out:
            subprocess.run(['disbesm6', '-a0', f'-e{pc:o}', str(image)],
                           stdout=out, check=True, timeout=30)
        decoded, _, _ = BEMSH['read_listing'](path, data)
        for slot, opcode in decoded.items():
            address = slot//2
            if 0o1000 <= address < 0o33064 and opcode != 'КОНК':
                discovered[address].add(pc)

    listing_gaps = sorted(a for a in discovered if a*2 not in halves)
    source_gaps = defaultdict(list)
    known_code = set(discovered) | {slot//2 for slot, opcode in halves.items()
                                    if slot % 2 == 0 and opcode != 'КОНК'}
    for source in [ROOT/'bemsh', ROOT/'bemsh/dubna']:
        for address, locations in source_constants(source).items():
            if address in known_code:
                source_gaps[address].extend(locations)
    missing = sorted(set(listing_gaps) | set(source_gaps))
    report = dict(image_sha256=BEMSH['SHA'], roots={f'{pc:05o}': why for pc, why in sorted(selected.items())},
                  missing_words=[f'{a:05o}' for a in missing],
                  source_gaps={f'{a:05o}': paths for a, paths in sorted(source_gaps.items())},
                  discoveries={f'{a:05o}': [f'{pc:05o}' for pc in sorted(roots)]
                               for a, roots in sorted(discovered.items())})
    (directory/'audit.json').write_text(json.dumps(report, indent=2)+'\n')
    (directory/'code.sym').write_text(''.join(f'{a:05o} C -\n' for a in listing_gaps))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image', type=Path, default=ROOT/'build/poplan.bin')
    parser.add_argument('--listing', type=Path, default=ROOT/'build/poplan.lst')
    parser.add_argument('--directory', type=Path, default=ROOT/'build/bemsh-code-audit')
    parser.add_argument('--report', type=Path)
    parser.add_argument('--check', action='store_true', help='fail if executable KOND words remain')
    args = parser.parse_args()
    result = analyze(args.image, args.listing, args.directory)
    lines = ['# BEMSH code/data audit', '',
             'Image SHA-256: `'+result['image_sha256']+'`.', '',
             f'Independently analyzed entries: {len(result["roots"])}.',
             f'Executable words still hidden as KOND: {len(result["missing_words"])}.', '',
             'Roots are ordinary function descriptors, complete stack-frame/self-base prologues,',
             'semantic dispatch entries and image-matching raw execution checkpoints.',
             'Each selected root is disassembled separately so a previously visited block',
             'cannot discard the register context established by its prologue.', '',
             '| Entry | Evidence |', '|---|---|']
    for entry, reasons in result['roots'].items():
        descriptions = [r['kind']+(' at '+r['cell'] if 'cell' in r else '')+
                        ('; M14 base '+r['base'] if 'base' in r else '') for r in reasons]
        lines.append(f'| `{entry}` | '+', '.join(descriptions)+' |')
    if result['missing_words']:
        lines += ['', '## Remaining code words', '']
        lines += [f'- `{group[0]:05o}..{group[-1]:05o}` ({len(group)} words)'
                  for group in ranges(map(lambda s:int(s,8),result['missing_words']))]
    lines += ['', 'Full evidence and independent listings: `build/bemsh-code-audit/`.',
              'Dictionary records, function metadata, constants and snapshots remain data.',
              'Code generated or overwritten at runtime does not reclassify the original stored word.', '']
    if args.report:
        args.report.write_text('\n'.join(lines))
    print(f'Code audit: {len(result["roots"])} entries, '
          f'{len(result["missing_words"])} executable KOND words')
    return int(args.check and bool(result['missing_words']))


if __name__ == '__main__':
    sys.exit(main())
