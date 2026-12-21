#!/usr/bin/env python3
"""Recover modular BEMSH sources and assemble them under historical Dubna."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
import textwrap

ROOT = Path(__file__).resolve().parents[1]
HOST = runpy.run_path(str(ROOT / 'tools/poplan-dubna.py'))
SOURCE = ROOT / 'bemsh'
BUILD = ROOT / 'build/bemsh'
PROGRAM_SOURCE = ROOT / 'src/bemsh-program.madlen'
SHA = HOST['SOURCE_SHA256']
LATIN = HOST['LATIN']

# Interfaces used by the separately assembled Monitor bridge.
MONITOR_REFERENCES = {0o1002, 0o1513, 0o1563, 0o5230, 0o7473,
                      0o12553, 0o20377, 0o20666}
PART_NAMES = ['MONI', 'ENTR', 'DICT', 'CALL', 'CMP1', 'CMP2', 'CODE',
              'INIT', 'HEAP', 'READ', 'RUN1', 'RUN2', 'RUN3', 'FILE',
              'RUN4', 'RUN5', 'RUN6', 'RECS', 'WORK', 'SUPV', 'CHAR',
              'DIAG', 'LIBR', 'CMP3', 'DAT1', 'DAT2', 'DAT3', 'TAIL']

# Editing units follow established subsystem anchors. They do not assert
# that the lost historical source had these exact module boundaries.
UNITS = [
    ('PMON', 'monitor', 0, 0o1000, 'Frozen resident snapshot (archive only)'),
    ('PSTART', 'entry', 0o1000, 0o1200, 'Startup and word lookup'),
    ('PDICT', 'dictionary', 0o1200, 0o2750, 'Dictionary buckets and resident word records'),
    ('PCALL', 'calls', 0o2750, 0o3461, 'Callable dispatch, errors, bindings and stacks'),
    ('PCMP1', 'compiler1', 0o3461, 0o4214, 'Compiler and intermediate operations, part 1'),
    ('PCMP2', 'compiler2', 0o4214, 0o5007, 'Compiler and intermediate operations, part 2'),
    ('PCODE', 'codegen', 0o5007, 0o5230, 'Function finalization and code emission'),
    ('PINIT', 'initialize', 0o5230, 0o5430, 'Cold start and runtime initialization'),
    ('PHEAP', 'heap', 0o5430, 0o6343, 'Allocation, collection and runtime helpers'),
    ('PREAD', 'reader', 0o6343, 0o7514, 'Item reader and character/runtime helpers'),
    ('PRUN1', 'runtime1', 0o7514, 0o10000, 'Resident routines 07514..07777'),
    ('PRUN2', 'runtime2', 0o10000, 0o11000, 'Resident routines 10000..10777'),
    ('PRUN3', 'runtime3', 0o11000, 0o12000, 'Resident routines 11000..11777'),
    ('PFILE', 'files', 0o12000, 0o13000, 'POPMESS and adjacent resident functions'),
    ('PRUN4', 'runtime4', 0o13000, 0o14000, 'Resident routines 13000..13777'),
    ('PRUN5', 'runtime5', 0o14000, 0o15000, 'Resident routines 14000..14777'),
    ('PRUN6', 'runtime6', 0o15000, 0o16000, 'Resident routines 15000..15777'),
    ('PRECS', 'records', 0o16000, 0o17000, 'Record shifting and runtime functions'),
    ('PWORK', 'work', 0o17000, 0o17775, 'Compiler work stacks and continuations'),
    ('PSUP', 'supervisor', 0o17775, 0o21260, 'Supervisor, activation and console services'),
    ('PCHAR', 'characters', 0o21260, 0o22000, 'Character conversion, tables and buffers'),
    ('PDIAG', 'diagnostics', 0o22000, 0o24000, 'Resident helper code and associated data'),
    ('PLIB', 'library', 0o24000, 0o25421, 'Library loading and associated storage'),
    ('PCMP3', 'compiler3', 0o25421, 0o26400, 'Compiler continuation cluster'),
    ('PDATA1', 'resident1', 0o26400, 0o30000, 'Remaining resident image, part 1'),
    ('PDATA2', 'resident2', 0o30000, 0o32000, 'Remaining resident image, part 2'),
    ('PDATA3', 'resident3', 0o32000, 0o33064, 'Remaining resident image, part 3'),
    ('PTAIL', 'snapshot', 0o33064, 0o36000, 'Trailing saved image (archive only)'),
]


# Reviewed fixed data bases; see docs/reports/bemsh-data-differences.md.
# Slots identify source halfwords, never instruction-word patterns.
REVIEWED_DATA_BASES = {
    0o01200: (
        '01041R 01046L 01055L 03071L 03075L 03075R '
        '03105L 03123L 03130L 03131R 03135L 03136L '
        '03136R 03140L 05277L 05277R 05300R 05301L '
        '05411R 05417R 06531L 06532R 06534R 06560L '
        '06563L 06564L 07030R 07034R 07233L 07305R '
        '07340R 07412R 07414L 07417R 07423R 10220R '
        '10410L 10414L 11032R 12127L 13367L 13370L '
        '13370R 13371L 13404L 13411L 13460L 13463L '
        '13464L 13476L 13501L 13511L 13513L 13515L '
        '13520L 13556L 15333R 15355L '
    ),
    0o03206: (
        '03210R 03233R 03264L '
    ),
    0o03461: (
        '03470R '
    ),
    0o03536: (
        '04216R 04220L 04231L 04240L 04243L 04247L '
        '04257R 04261L 04265L 04272L 04274L 04300R '
        '04312L 04323L 04326L '
    ),
    0o04426: (
        '04455R 04513R '
    ),
    0o06600: (
        '06651R 06655L '
    ),
    0o07514: (
        '07656R 07763L 07770L 10021L '
    ),
    0o11102: (
        '11150L 11153L 11170L 11175R 11213L 11217R '
        '11270L 11556R 11557R 11573R 11600L 11601R '
    ),
    0o11432: (
        '11441R '
    ),
    0o11506: (
        '11510L 11541L 11544R 11652R 11656L 11656R '
        '11664L 11704L 11706L 11706R 11712L 11724L '
        '11727L 11732L 11732R '
    ),
    0o12036: (
        '12044L 12044R '
    ),
    0o12164: (
        '12175L 12201R 12213L '
    ),
    0o12635: (
        '12641L 12642L 12651R 12653L 12655L 12657R '
        '12661R 12663L 12667L 12671R '
    ),
    0o13362: (
        '13430R '
    ),
    0o15117: (
        '14706L 14712R '
    ),
    0o17472: (
        '17510R 17512L 17532L 17533L 17537L '
    ),
    0o21141: (
        '21164L '
    ),
    0o21251: (
        '21255R 21257L '
    ),
    0o21464: (
        '21505R 21510L 21521R '
    ),
    0o21536: (
        '21554L 21555L 21573R '
    ),
}


def image(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA:
        raise ValueError('reviewed original POPLAN image required')
    return HOST['words'](raw)


def read_listing(path, data):
    halves, comments, labels = {}, {}, {}
    address = None
    for line in path.read_text().splitlines():
        fields = line.split('\t')
        if len(fields) < 3:
            continue
        head, label, op = fields[:3]
        operand = fields[3].strip() if len(fields) > 3 else ''
        left = re.match(r'^\s*([0-7]+)[: ]([0-7]{2} [0-7]{2,3} [0-7]{4,5})\s*$', head)
        compact_left = re.match(r'^\s*([0-7]+)[: ]([0-7]{8})\s*$', head)
        word = re.match(r'^\s*([0-7]+)\s+([0-7]{16})\s*$', head)
        reserve = re.match(r'^\s*([0-7]+)\s*$', head)
        right = re.match(r'^\s+([0-7]{2} [0-7]{2,3} [0-7]{4,5}|[0-7]{8})\s*$', head)
        if left or compact_left:
            left = left or compact_left
            address = int(left[1], 8)
            slot = address * 2
            raw = left[2]
        elif word:
            address = int(word[1], 8)
            if int(word[2], 8) != data[address]:
                raise ValueError(f'listing/image mismatch at {address:05o}')
            comments[address] = op.strip() + ' ' + operand
            slot, raw = None, None
        elif reserve and op.strip().upper() == 'ПАМ':
            address = int(reserve[1], 8)
            count = int(operand)
            if any(data[address:address+count]):
                raise ValueError(f'nonzero reservation at {address:05o}')
            comments[address] = f'ПАМ {count}; explicit zero initialization retained'
            slot, raw = None, None
        elif right and address is not None:
            slot, raw = address * 2 + 1, right[1]
        else:
            continue
        if label.strip():
            labels[address] = label.strip()
        if raw is not None:
            pieces = raw.split()
            if len(pieces) == 1:
                value = int(raw, 8)
            else:
                reg, opcode, offset = map(lambda s: int(s, 8), pieces)
                value = (reg << 20) | offset
                value |= opcode << 15 if len(pieces[1]) == 2 else ((opcode & 0o77) << 12)
                if len(pieces[1]) == 3 and opcode & 0o100:
                    value |= 1 << 18
            expected = (data[address] >> 24) if slot % 2 == 0 else (data[address] & 0xffffff)
            if value != expected:
                raise ValueError(f'listing half mismatch at {address:05o}/{slot%2}')
            halves[slot] = op.strip().upper()
    # Buckets and four-word dictionary records. The auxiliary function
    # beginning at 02745 is executable and is outside the record area.
    for address in range(0o1200, 0o2740):
        halves.pop(address*2, None)
        halves.pop(address*2+1, None)
    # The compiler continuation scratch, POPMESS descriptors and farewell
    # message buffers are data, even
    # where saved GOST bytes happen to decode as branches.
    for first, end in [(0o4364, 0o4365), (0o12553, 0o12564), (0o20536, 0o20554)]:
        for address in range(first, end):
            halves.pop(address*2, None)
            halves.pop(address*2+1, None)
    return halves, comments, labels


def fields(half):
    reg = half >> 20
    if half & (1 << 19):
        return True, reg, (half >> 15) & 0o37, half & 0o77777
    return False, reg, (half >> 12) & 0o77, (half & 0o7777) | (0o70000 if half & (1 << 18) else 0)


def address_operand(half):
    long, reg, op, addr = fields(half)
    if not 0 < addr < 0o36000:
        return False
    if long:
        return (op in (0o31, 0o34, 0o35, 0o37) or
                (reg == 0 and op in (0o22, 0o23) or
                 op in (0o26, 0o27, 0o30) and (reg == 0 or addr >= 0o1000)) or
                (op == 0o24 and addr >= 0o1000))
    return reg == 0 and (op <= 0o27 and op != 2 or op in (0o64, 0o70, 0o71, 0o75))


def literal(n):
    return str(n-0o100000) if n >= 0o77700 else f"'{n:o}'"


def instruction(half, op, side, based=None):
    long, reg, code, addr = fields(half)
    if op == 'КОНК':
        return f" КОНК В'{half:08o}'"
    # Preserve left-half extracodes and unassigned/privileged encodings with
    # BEMSH's field constructor; ordinary extracode mnemonics align right.
    if op == 'КК' or (not long and (code in (2, 0o32, 0o33, 0o46, 0o47) or
                                   code >= 0o50 and side == 0)):
        packed_addr = half & 0o77777
        return f" ДК '{(half >> 15) & 0o37:o}',{literal(packed_addr)}" + (f'(М{reg:o})' if reg else '')
    operand = f'A{addr:05o}' if address_operand(half) else (literal(addr) if addr else '')
    if not long and 0o40 <= code <= 0o45 and reg == 0 and addr < 0o20:
        operand = f'М{addr:o}'
    if not long and code == 0o36 and 0 <= addr < 128:
        operand = '64' + (f'+{addr-64}' if addr > 64 else f'-{64-addr}' if addr < 64 else '')
    if reg:
        operand += f'(М{reg:o})'
    if based:
        base, target = based
        operand = f'A{target:05o}-A{base:05o}(М{reg:o})'
    return ' ' + op + (' ' + operand if operand else '')


def comment(text):
    return ['* ' + line for line in textwrap.wrap(text, width=62, break_long_words=True)]


def based_branches(data, halves, units):
    """Name fixed-base code/data operands while retaining encoded offsets."""
    owners = {a: name for name, _, first, end, _ in units
              if 0o1000 <= first < 0o33064 for a in range(first, end)}
    candidates = defaultdict(set)
    for first, end in [(0o1000, 0o33064)]:
        def decode(slot):
            half = data[slot//2] >> 24 if slot % 2 == 0 else data[slot//2] & 0xffffff
            return fields(half)
        for slot, op in halves.items():
            if not first*2 <= slot < end*2 or op == 'КОНК':
                continue
            long, register, code, base = decode(slot)
            if not (long and code == 0o24 and register and
                    base in owners):
                continue
            pending, visited = [(slot+1, False)], set()
            while pending:
                pc, modified = pending.pop()
                if (pc, modified) in visited or not first*2 <= pc < end*2 :
                    continue
                if pc not in halves:
                    if pc % 2 and decode(pc) == (True, 0, 0o22, 0):
                        pending.append((pc+1, False))
                    continue
                visited.add((pc, modified))
                long, reg, code, offset = decode(pc)
                if halves[pc] != 'КОНК' and not modified and not long and code <= 0o27 and code != 2 and reg == register:
                    target = (base+offset) & 0o77777
                    if target in owners and owners[target] == owners[pc//2]:
                        candidates[pc].add((base, target))
                if halves[pc] == 'КОНК':
                    pending.append((pc+1, False))
                    continue
                if long and code in (0o24, 0o25, 0o31, 0o37) and reg == register:
                    continue
                if not long and code in (0o40, 0o41, 0o44, 0o45) and offset & 0o17 == register:
                    continue
                if not long and code >= 0o50:
                    if register != 0o16:
                        pending.append(((pc//2+1)*2, False))
                    continue
                if long and code == 0o31:
                    if not modified:
                        pending.append((offset*2, False))
                    pending.append(((pc//2+1)*2, False))
                    continue
                if long and code in (0o26, 0o27, 0o30):
                    target = (base+offset) & 0o77777 if reg == register else offset if reg == 0 else None
                    if not modified and reg == register and offset and target in owners :
                        candidates[pc].add((base, target))
                    if target is not None and not modified:
                        pending.append((target*2, False))
                    if code != 0o30:
                        pending.append((pc+1, False))
                    continue
                if long and code in (0o34, 0o35, 0o37):
                    pending.append((offset*2, False))
                if long and code in (0o22, 0o23) and (offset or reg):
                    pending.append((pc+1, True))
                    continue
                pending.append((pc+1, False))
    # Computed continuations also share the lexical base established by
    # their enclosing resident routine. Keep its symbolic assembly scope
    # across inline constants and return trampolines; register writes end it.
    registers = {}
    modified = False
    for pc in sorted(halves):
        long, reg, code, offset = fields(data[pc//2] >> 24 if pc % 2 == 0 else data[pc//2] & 0xffffff)
        if not 0o1000 <= pc//2 < 0o33064 or halves[pc] == 'КОНК':
            continue
        if reg in registers and not modified:
            base = registers[reg]
            target = (base+offset) & 0o77777
            memory = not long and code <= 0o27 and code != 2
            branch = long and code in (0o26, 0o27, 0o30)
            if (memory or branch) and target in owners and owners[target] == owners[pc//2]:
                if pc not in candidates:
                    candidates[pc].add((base, target))
        if long and code == 0o24:
            if offset in owners:
                registers[reg] = offset
            else:
                registers.pop(reg, None)
        elif long and code in (0o25, 0o31, 0o37):
            registers.pop(reg, None)
        elif not long and code in (0o40, 0o41, 0o44, 0o45):
            registers.pop(offset & 0o17, None)
        if not long and code >= 0o50:
            registers.pop(0o16, None)
        modified = long and code in (0o22, 0o23) and bool(offset or reg)
    # A restored index may re-enter a computed continuation after its
    # lexical prologue. Express that continuation in the routine's declared
    # address coordinate system, without changing the encoded displacement.
    anchors = {}
    for pc in sorted(halves):
        if not 0o1000 <= pc//2 < 0o33064 or halves[pc] == 'КОНК':
            continue
        long, reg, code, offset = fields(data[pc//2] >> 24 if pc % 2 == 0 else data[pc//2] & 0xffffff)
        if long and code == 0o24 and offset in owners:
            anchors[reg] = offset
        if long and code in (0o26, 0o27, 0o30) and reg in anchors and reg not in (0o15, 0o16, 0o17):
            base = anchors[reg]
            target = (base+offset) & 0o77777
            if (offset and target in owners and
                    len(candidates.get(pc, ())) != 1):
                candidates[pc] = {(base, target)}
    # Resident workspaces also remain live across computed continuations.
    # Their prologues establish these bases (03536, 05523); retain
    # field offsets for frames and dynamic pointers outside those scopes.
    data_scopes = [(0o3536, 0o4214, 0o2, 0o3536, {0o626}),
                   (0o5543, 0o6047, 0o4, 0o5523, set(range(0o360, 0o400)))]
    for pc in sorted(halves):
        if halves[pc] == 'КОНК' or len(candidates.get(pc, ())) == 1:
            continue
        long, reg, code, offset = fields(data[pc//2] >> 24 if pc % 2 == 0 else data[pc//2] & 0xffffff)
        if long or code > 0o27 or code == 2:
            continue
        if pc-1 in halves:
            previous = fields(data[(pc-1)//2] >> 24 if (pc-1) % 2 == 0 else data[(pc-1)//2] & 0xffffff)
            if previous[0] and previous[2] in (0o22, 0o23) and (previous[1] or previous[3]):
                continue
        for first, end, index, base, offsets in data_scopes:
            if not first <= pc//2 < end or reg != index or offset not in offsets:
                continue
            target = (base+offset) & 0o77777
            if target in owners:
                candidates[pc] = {(base, target)}
    result = {slot: next(iter(values)) for slot, values in candidates.items()
              if len(values) == 1}
    for base, slots in REVIEWED_DATA_BASES.items():
        for location in slots.split():
            slot = int(location[:-1], 8)*2 + (location[-1] == 'R')
            raw = data[slot//2] >> 24 if slot % 2 == 0 else data[slot//2] & 0xffffff
            long, register, code, offset = fields(raw)
            if not register or not ((not long and code <= 0o27 and code != 2) or
                                    (long and code == 0o23)):
                raise ValueError(f'{location}: reviewed data operand changed kind')
            result[slot] = (base, (base+offset) & 0o77777)
    return result


def linked_units(data, halves):
    """Partition resident modules to fit BEMSH's 19 explicit-entry slots."""
    refs = defaultdict(set)
    for slot, op in halves.items():
        address = slot//2
        if not 0o1000 <= address < 0o33064:
            continue
        half = (data[address] >> 24) if slot % 2 == 0 else data[address] & 0xffffff
        refs[address].update(int(s, 8) for s in
                             re.findall(r'A([0-7]{5})', instruction(half, op, slot % 2)))
    based = based_branches(data, halves, UNITS)
    for slot, (base, target) in based.items():
        refs[slot//2].update([base, target])
    spans = [(i, u[2], u[3]) for i, u in enumerate(UNITS) if 0o1000 <= u[2] < 0o33064]

    def interfaces(parts):
        owners = {a: i for i, (_, first, end) in enumerate(parts) for a in range(first, end)}
        exports = defaultdict(set)
        for source, targets in refs.items():
            for target in targets:
                if target in owners and owners[source] != owners[target]:
                    exports[owners[target]].add(target)
        for target in MONITOR_REFERENCES:
            exports[owners[target]].add(target)
        return exports

    # Cutting a routine cluster can introduce new cross-part references.
    # Recompute until every part fits, then coalesce adjacent small parts.
    while True:
        exports, updated = interfaces(spans), []
        for i, (group, first, end) in enumerate(spans):
            names = sorted(exports[i] - {first})
            count = (len(names)+18)//19
            starts = [first]+[names[len(names)*j//count] for j in range(1, count)]
            updated += [(group, a, b) for a, b in zip(starts, starts[1:]+[end])]
        if updated == spans:
            break
        spans = updated
    while True:
        for i in range(len(spans)-1):
            group, first, end = spans[i]
            next_group, _, next_end = spans[i+1]
            if group != next_group and next_end-first > 0o4000:
                continue
            candidate = spans[:i]+[(group, first, next_end)]+spans[i+2:]
            if len(interfaces(candidate)[i] - {first}) <= 19:
                spans = candidate
                break
        else:
            break

    # Choose nearby cuts with fewer cross-part names. Catalog space is
    # limited as well as the number of entries in each standard array.
    while True:
        current = interfaces(spans)
        score = sum(len(current[i] - {part[1]}) for i, part in enumerate(spans))
        best, best_score = None, score
        for i in range(len(spans)-1):
            group, first, cut = spans[i]
            next_group, _, end = spans[i+1]
            if group != next_group:
                continue
            targets = set().union(*(refs[a] for a in range(first, end)))
            for candidate_cut in sorted(targets):
                if not max(first+1, cut-0o200) <= candidate_cut < min(end, cut+0o200):
                    continue
                candidate = spans[:i]+[(group, first, candidate_cut),
                                      (next_group, candidate_cut, end)]+spans[i+2:]
                exports = interfaces(candidate)
                sizes = [len(exports[j]-{part[1]}) for j, part in enumerate(candidate)]
                if max(sizes, default=0) <= 19 and sum(sizes) < best_score:
                    best, best_score = candidate, sum(sizes)
        if best is None:
            break
        spans = best

    exported, counts, units, entry_sets = interfaces(spans), Counter(), [], {}
    for i, (group, first, end) in enumerate(spans):
        name, filename, _, _, purpose = UNITS[group]
        purposes = [u[4] for u in UNITS if first < u[3] and end > u[2]]
        purpose = '; '.join(dict.fromkeys(purposes))
        counts[group] += 1
        part = counts[group]
        if part > 1:
            name, filename = f'{PART_NAMES[group]}{part:02d}', f'{filename}-{part:02d}'
        units.append((name, filename, first, end, purpose))
        # The module name already exports its first word. Do not consume a
        # second Monitor catalog slot for an alias of the same entry.
        entry_sets[name] = exported[i] - {first}
    units = [UNITS[0]]+units+[UNITS[-1]]
    owners = {a: name for name, _, first, end, _ in units
              if 0o1000 <= first < 0o33064 for a in range(first, end)}
    return merge_based_units(data, halves, units, entry_sets)


def merge_based_units(data, halves, units, entry_sets):
    """Keep the two historically verified local-base clusters together."""
    ranges = [(0o7514, 0o10052), (0o25421, 0o33064)]
    boundaries = {u[2] for u in units} | {u[3] for u in units}
    if any(a not in boundaries or b not in boundaries for a, b in ranges):
        raise ValueError('reviewed local-base merge boundaries changed')
    merged, combined = [], set()
    for unit in units:
        name, filename, first, end, purpose = unit
        span = next(((a, b) for a, b in ranges if a <= first < b), None)
        if span is None:
            merged.append(unit)
            continue
        a, b = span
        if first != a:
            continue
        parts = [u for u in units if a <= u[2] < b]
        if (parts[-1][3] != b or any(u[3] > b for u in parts) or
                any(left[3] != right[2] for left, right in zip(parts, parts[1:]))):
            raise ValueError(f'{name}: reviewed merge no longer follows module boundaries')
        purpose = '; '.join(dict.fromkeys(u[4] for u in parts))
        merged.append((name, filename, first, b, purpose))
        combined.add(name)
    owners = {a: name for name, _, first, end, _ in merged
              if 0o1000 <= first < 0o33064 for a in range(first, end)}
    based = based_branches(data, halves, merged)
    required = defaultdict(set)
    for slot, op in halves.items():
        if slot//2 not in owners:
            continue
        raw = data[slot//2] >> 24 if slot % 2 == 0 else data[slot//2] & 0xffffff
        line = instruction(raw, op, slot % 2, based.get(slot))
        for symbol in re.findall(r'A([0-7]{5})', line):
            target = int(symbol, 8)
            if target in owners and owners[target] != owners[slot//2]:
                required[owners[target]].add(target)
    for address in MONITOR_REFERENCES:
        required[owners[address]].add(address)
    exported = {}
    for name, _, first, _, _ in merged:
        names = required[name]
        # Preserve the interfaces of every module outside the two merges.
        if name not in combined:
            names = names | entry_sets.get(name, set())
        exported[name] = names - {first}
        if len(exported[name]) > 19:
            raise ValueError(f'{name}: merged layout needs {len(exported[name])} entries')
    return merged, owners, exported


def system_macros(lines):
    """Use the resident macro package and retain external names when possible."""
    renames = {}
    local = {line.split()[0] for line in lines if line and not line[0].isspace()
             and not line.startswith('*') and ' ВНЕШН ' not in line}
    for line in lines:
        match = re.fullmatch(r'(\w+) ВНЕШН (\w+)\.(\w*)', line)
        if match:
            alias, owner, entry = match.groups()
            target = entry or owner
            if alias != target and target not in local:
                renames[alias] = target
    result, imports, equivalents = [], [], []
    declared = set()
    def flush():
        if equivalents:
            result.extend(pack(' ЭКВИВ ', equivalents))
            equivalents.clear()
        if imports:
            owner = imports[0][0]
            result.extend(pack(owner+' ВНЕШ ', [entry for _, entry in imports]))
            imports.clear()
    def pack(prefix, values):
        rows, current = [], prefix
        for value in values:
            extra = (',' if current != prefix else '')+value
            if len(current+extra) > 64:
                rows.append(current)
                current = prefix+value
            else:
                current += extra
        return rows+[current]
    for original in lines:
        if re.fullmatch(r"М[0-7]+ ЭКВ '[0-7]+'", original):
            continue
        match = re.fullmatch(r"(\w+) ЭКВ (.+)", original)
        if match:
            if imports: flush()
            equivalents.append('('+match[1]+','+match[2]+')')
            continue
        line = re.sub(r'\b(?:'+ '|'.join(map(re.escape, renames)) +r')\b',
                      lambda m: renames[m[0]], original) if renames else original
        match = re.fullmatch(r'(\w+) ВНЕШН (\w+)\.(\w*)', line)
        if match:
            alias, owner, entry = match.groups()
            if alias in declared:
                continue
            declared.add(alias)
            item = entry if alias == entry else '('+alias+','+entry+')'
            if equivalents or imports and imports[0][0] != owner: flush()
            if (owner,item) not in imports:
                imports.append((owner,item))
            continue
        flush()
        result.append(line)
        if ' СТАРТ ' in line:
            result.extend([' М', ' Б'])
    flush()
    # Placement imports already supply the implicit entry of these modules.
    seen, unique = set(), []
    for line in result:
        if ' ВНЕШ ' in line:
            if line in seen: continue
            seen.add(line)
        unique.append(line)
    return [re.sub(r'\bМ0\b', '0', line) for line in unique]


def local_using(lines):
    """Use one local assembler base at a time, preserving absolute operands.

    Explicit register operands and external label differences retain their
    original meaning. USING never supplies a runtime register assignment.
    """
    metadata = {'СТАРТ', 'ЭКВ', 'ЭКВИВ', 'ВНЕШ', 'ВНЕШН', 'ВНЕШД',
                'ВХОДН', 'М', 'Б', 'УПОТР', 'ОТМЕН', 'ФИНИШ'}
    address_ops = {'СЧ', 'ЗП', 'СЧМ', 'ЗПМ', 'И', 'НТЖ', 'ИЛИ', 'СЛ',
                   'СЛЦ', 'ВЧ', 'ВЧОБ', 'ВЧАБ', 'ЗНАК', 'УМН', 'ДЕЛ',
                   'СБР', 'РЗБ', 'ЧЕД', 'НЕД', 'СЛП', 'ВЧП', 'СД', 'РЖ',
                   'МОД', 'МОДА', 'ПБ', 'ПО', 'ПЕ'}

    def parse(line):
        if not line.strip() or line.startswith('*'):
            return '', '', ''
        parts = line.split(None, 2)
        if line[0].isspace():
            return '', parts[0], ' '.join(parts[1:])
        return parts[0], parts[1], parts[2] if len(parts) > 2 else ''

    # Applying the formatter twice must not reinterpret its bare operands.
    if any(parse(line)[1] == 'УПОТР' for line in lines):
        return lines
    local = {label for line in lines for label, op, _ in [parse(line)]
             if label and op not in metadata}
    result, active = [], None

    def cancel():
        nonlocal active
        if active:
            result.append(f' ОТМЕН (М{active[1]})')
            active = None

    for line in lines:
        label, op, operand = parse(line)
        relative = re.fullmatch(r'(\w+)-(\w+)\(М([0-7]+)\)', operand)
        if (op in address_ops and relative and
                relative[1] in local and relative[2] in local):
            target, base, register = relative.groups()
            if active != (base, register):
                cancel()
                result.append(f' УПОТР {base}(М{register})')
                active = base, register
            result.append((label+' ' if label else ' ')+op+' '+target)
            continue
        # A bare local address is absolute in the original source. Do not
        # let the current assembler base silently change its encoded word.
        if (op in {'КОНД', 'КОНК', 'ДК', 'ПАМ', 'ФИНИШ'} or
                (op not in metadata and '(М' not in operand and
                 any(name in local for name in re.findall(r'\b\w+\b', operand)))):
            cancel()
        result.append(line)
    cancel()
    return result


def recover(args):
    data = image(args.image)
    halves, notes, labels = read_listing(args.listing, data)
    units, owners, exported = linked_units(data, halves)
    based = based_branches(data, halves, units)
    destinations = (set(labels) | MONITOR_REFERENCES |
                    {target for _, target in based.values()} |
                    set().union(*exported.values()))
    for slot, op in halves.items():
        half = (data[slot//2] >> 24) if slot % 2 == 0 else (data[slot//2] & 0xffffff)
        if op != 'КОНК' and address_operand(half):
            destinations.add(fields(half)[3])
    args.sources.mkdir(parents=True, exist_ok=True)
    core = [u[0] for u in units if 0o1000 <= u[2] < 0o33064]
    first_words = {name: first for name, _, first, _, _ in units}
    manifest = dict(source_sha256=SHA, image_words=len(data),
                    listing_sha256=HOST['sha'](args.listing),
                    symbols_sha256=HOST['sha'](ROOT / 'poplan.sym'), modules=[])
    for name, filename, first, end, purpose in units:
        origin = max(1, first)
        archive = first < 0o1000 or first >= 0o33064
        deps, registers, body = set(), set(), []
        body += [f"{name} СТАРТ '{origin:o}'"]
        for address in range(first, end):
            if address in labels:
                body += comment(f'{address:05o} {labels[address]}')
            elif address % 0o20 == 0:
                body += [f'* {address:05o}']
            word_lines = []
            if not archive and address*2 in halves:
                for side in (0, 1):
                    half = (data[address] >> 24) if side == 0 else (data[address] & 0xffffff)
                    op = halves.get(address*2+side, 'КОНК')
                    if (side == 1 and op == 'КОНК' and half == 0o2200000 and
                            address+1 < end and address+1 in destinations):
                        # A label starts a word; BEMSH supplies UTC 0 padding.
                        continue
                    line = instruction(half, op, side, based.get(address*2+side))
                    word_lines.append(line)
                    deps.update(int(s, 8) for s in re.findall(r'A([0-7]{5})', line))
                    registers.update(re.findall(r'М([0-7]+)', line))
            else:
                note = notes.get(address, '')
                if "п'" in note or "д'" in note:
                    body += comment(note)
                word_lines += [f" КОНД В'{data[address]:016o}'"]
            if address in destinations or address == first:
                word_lines[0] = f'A{address:05o}' + word_lines[0]
            body += word_lines
        header = comment(f'POPLAN {first:05o}..{end-1:05o}: {purpose}')
        header += ['* Labels mark the original words; module placement is fixed.']
        definitions = [f"М{r} ЭКВ '{r}'" for r in sorted(registers, key=lambda x: int(x, 8))]
        # Monitor queues imports breadth first. Queue the complete placement
        # order in the main module before any symbol imports can add modules.
        if name == 'PSTART':
            definitions += [f'L{i:05d} ВНЕШН {target}.' for i, target in enumerate(core[1:], 1)]
        for target in sorted(deps):
            if first <= target < end:
                continue
            if target in owners:
                owner = owners[target]
                entry = '' if target == first_words[owner] else f'A{target:05o}'
                definitions += [f'A{target:05o} ВНЕШН {owner}.{entry}']
            else:
                definitions += [f"A{target:05o} ЭКВ '{target:o}'"]
        definitions += [f' ВХОДН A{target:05o}' for target in sorted(exported.get(name, set()))]
        lines = local_using(system_macros(
            header + body[:1] + definitions + body[1:] + [' ФИНИШ']))
        symbols = len(registers) + len(deps - set(range(first, end))) + sum(
            first <= a < end for a in destinations | {first}) + 1
        if name == 'PSTART':
            symbols += len(core)-1
        if symbols >= 1000:
            raise ValueError(f'{name}: split this unit ({symbols} symbols)')
        path = args.sources / (filename + '.be')
        for n, line in enumerate(lines, 1):
            if len(line) > 64:
                raise ValueError(f'{path}:{n}: card exceeds 64 columns')
        path.write_text('\n'.join(lines)+'\n')
        manifest['modules'].append(dict(name=name, file=path.name, first=f'{first:05o}',
                                      end=f'{end:05o}', origin=f'{origin:05o}', words=end-first,
                                      symbols=symbols, archive=first < 0o1000 or first >= 0o33064,
                                      exports=[f'A{a:05o}' for a in sorted(exported.get(name, set()))],
                                      purpose=purpose))
    (args.sources / 'modules.json').write_text(json.dumps(manifest, indent=2)+'\n')
    print(f'Recovered {len(units)} BEMSH modules, {len(data)} words; native external links')


def block(source):
    return '*bemsh\nВВД$$$\n' + source + 'КВЧ$$$\nТРН$$$\nЧТКОМП440070\n0-0\nКНЦ$$$\n'


def check_external_offsets(source, filename):
    """Require named entries instead of arithmetic on imported symbols."""
    external = set()
    rows = []
    for number, line in enumerate(source.splitlines(), 1):
        if not line.strip() or line.startswith('*'):
            continue
        parts = line.split(None, 2)
        if line[0].isspace():
            op, operand = parts[0], ' '.join(parts[1:])
            label = ''
        else:
            label, op = parts[:2]
            operand = parts[2] if len(parts) > 2 else ''
        if op in {'ВНЕШН', 'ВНЕШД'}:
            external.add(label)
        elif op == 'ВНЕШ':
            for item in re.findall(r'\([^)]*\)|[^,]+', operand):
                external.add(item.strip().lstrip('(').split(',')[0].strip())
        else:
            rows.append((number, op, operand))
    for name in external:
        if not name:
            continue
        pattern = (r'(?<![\w*])'+re.escape(name)+r'\s*[+-]|'
                   r'[+-]\s*'+re.escape(name)+r'(?![\w*])')
        for number, op, operand in rows:
            expression = re.sub(r'\b[A-Za-zА-Яа-я_][\w]*-[A-Za-zА-Яа-я_][\w]*(?=\(М[0-7]+\))', '', operand)
            if re.search(pattern, expression):
                raise ValueError(f'{filename}:{number}: use a named external entry '
                                 f'instead of an offset from {name}')

    based = set()
    for number, op, operand in rows:
        indexed = re.fullmatch(r'(.*?)\(М([0-7]+)\)', operand)
        if op == 'УИА' and indexed:
            if indexed[1] in external:
                based.add(indexed[2])
            else:
                based.discard(indexed[2])
        elif op in {'ПБ', 'ПО', 'ПЕ'} and indexed:
            if re.fullmatch(r"'[0-7]+'|-?[0-9]+", indexed[1]):
                kind = 'external register base' if indexed[2] in based else 'indexed target'
                raise ValueError(f'{filename}:{number}: use a named target for an {kind}')
        elif op in {'УИ', 'УИМ'}:
            based.discard(operand.removeprefix('М'))
        elif op in {'ПВ', 'ПВЛ'} and indexed:
            based.discard(indexed[2])
        elif re.fullmatch(r'Э[0-7]{2}', op):
            based.discard('16')



def assemble(args, spec):
    if spec['source_sha256'] != SHA:
        raise ValueError('wrong source manifest')
    session = HOST['Session'](args.directory)
    session.volumes.update(HOST['source_volumes'](['2099']))
    session.initial_hashes['2099'] = HOST['sha'](session.volumes['2099'])
    if spec.get('variant') == 'bemsh-dubna' and session.initial_hashes['2048'] != HOST['MONITOR_SHA256']:
        raise ValueError('unverified Monitor volume')
    for filename in ['verification.json', 'poplan.perso.json']:
        (session.directory / filename).unlink(missing_ok=True)
    session.empty_perso()
    listing = ''
    for index, module in enumerate(spec['modules']):
        source = (args.sources / module['file']).read_text()
        check_external_offsets(source, module['file'])
        for n, line in enumerate(source.splitlines(), 1):
            if len(line) > 64:
                raise ValueError(f'{module["file"]}:{n}: card exceeds 64 columns')
            if re.search(r'\bЭКВ\s+.*\*', line):
                raise ValueError(f'{module["file"]}:{n}: use a label on the instruction/data')
            alias = re.fullmatch(r"A([0-7]{5}) ЭКВ '[0-7]+'", line)
            if alias and 0o1000 <= int(alias[1], 8) < 0o33064:
                raise ValueError(f'{module["file"]}:{n}: use a native external reference')
        if len(re.findall(r'(?m)^\s*ВХОДН\s+', source)) > 19:
            raise ValueError(f'{module["name"]}: more than 19 explicit BEMSH entries')
        # Keep each card file below Monitor's drum allocation. TO PERSO
        # appends the new object to the existing personal library natively.
        # BEMSH's Monitor entry relocates its own input buffer; FICMEMORY
        # beforehand conflicts with that setup (NONText CARD).
        body = '*name PLBEMSH\n'
        if index:
            body += '*perso:670000\n'
        body += block(source)
        body += '*to perso:670000\n' + HOST['END_JOB']
        listing = session.captured_job('assemble-' + module['name'], body, writable=True)
        folded = listing.translate(LATIN)
        errors = re.findall(r'ЧИСЛО ОШИБОК\s*=\s*([0-9]+)'.translate(LATIN), folded)
        if errors != ['0000']:
            raise ValueError(f'{module["name"]}: BEMSH errors {errors}; see saved listing')
        HOST['check_monitor'](listing.replace('ЧИСЛО ОШИБОК', 'COUNTS'))
        print(f'{module["name"]}: assembled, zero errors', flush=True)
    # A zero-length Madlen main imports PSTART. Monitor's default PROGRAM
    # then loads the original first word at 01000 without an extra jump.
    body = ('*name PLPROGRAM\n*perso:670000\n*assem\n'
            + PROGRAM_SOURCE.read_text() + '*to perso:670000\n' + HOST['END_JOB'])
    listing = session.captured_job('assemble-PROGRAM', body, writable=True)
    HOST['check_monitor'](listing)
    folded = listing.translate(LATIN)
    errors = re.findall(r'ЧИСЛО ОШИБ\. ОПЕРАТОРОВ\s+([0-9]+)'.translate(LATIN), folded)
    if len(errors) != 1 or int(errors[0]) != 0:
        raise ValueError(f'PROGRAM: Madlen errors {errors}; see saved listing')
    print('PROGRAM: assembled, zero errors', flush=True)
    match = re.search(r'ДЛИНА LIBRARY\s+([0-7]+)\s+ЗОН'.translate(LATIN), folded)
    if not match:
        raise ValueError('PERSO length absent')
    output = session.directory / 'poplan.perso.bin'
    output.unlink(missing_ok=True)
    session.disk('dump', '3776', '--start=0', f'--length={match[1]}', f'--to-file={output}')
    raw = output.read_bytes()
    objects = {m['name']: m for m in HOST['catalog'](raw)}
    if set(objects) != {m['name'] for m in spec['modules']} | {'PROGRAM'}:
        raise ValueError('unexpected BEMSH PERSO modules')
    program = objects['PROGRAM']
    header = HOST['words'](raw)[program['start']+2]
    if program['code'] or header or program['entries']:
        raise ValueError('PROGRAM must have no code, constants, BSS or explicit entries')
    for module in spec['modules']:
        obj = objects[module['name']]
        if set(obj['entries']) != set(module['exports']):
            raise ValueError(f'{module["name"]}: compiled exports differ from source manifest')
        for name, offset in obj['entries'].items():
            if re.fullmatch(r'A[0-7]{5}', name) and offset != int(name[1:], 8)-int(module['first'], 8):
                raise ValueError(f'{module["name"]}.{name}: compiled entry moved')
    return session, output, raw


def load_bemsh(session, spec, *, monitor):
    """Let the historical Monitor resolve local labels and read its result."""
    body = '*name PLBEMLOAD\n*perso:670000\n*call ficmemory:64000\n*execute\n'
    body += ('2+2=>\n' if monitor else '') + HOST['END_JOB']
    text = session.captured_job('load-audit', body, tele=not monitor,
                                 terminal='' if monitor else '2+2=>\n^\n', trace=True,
                                 printer=True)
    HOST['check_monitor'](text)
    if not re.search(r'\*\*\s+4\s*$', text, re.MULTILINE) or 'ВСЕГО ВАМ ДОБРОГО' not in text:
        raise ValueError('BEMSH/Monitor arithmetic smoke or farewell missing')
    entry = int(spec['entries']['PLSTART'], 8) if monitor else 0o1001
    memory = HOST['loaded_memory'](session.directory / 'load-audit.trace', entry)
    folded = text.translate(LATIN)
    if re.findall(r'\bPROGRAM\s+([0-7]{5})', folded) != ['01000']:
        raise ValueError('default PROGRAM entry did not preserve address 01000')
    for module in spec['modules']:
        if module.get('archive'):
            continue
        matches = re.findall(r'\b'+module['name']+r'\s+([0-7]{5})', folded)
        if matches != [module['first']]:
            raise ValueError(f'{module["name"]}: unexpected loaded position {matches}')
    return memory, text


def build(args):
    data = image(args.image)
    spec = json.loads((args.sources / 'modules.json').read_text())
    session, output, raw = assemble(args, spec)
    array = HOST['words'](raw)
    objects = {m['name']: m for m in HOST['catalog'](raw)}
    memory, _ = load_bemsh(session, spec, monitor=False)
    result, status = [], []
    for module in spec['modules']:
        first, end = int(module['first'], 8), int(module['end'], 8)
        if module['archive']:
            # Frozen snapshots are data, outside the live Monitor load chain.
            start = objects[module['name']]['start']
            a, b, c = array[start:start+3]
            if c & 0o77777 or (b >> 15) & 0o77777 or b & 0o77777:
                raise ValueError(f'{module["name"]}: snapshot must contain data only')
            actual = array[start+3:start+3+(c >> 30)]
        else:
            actual = memory[first:end]
        if actual != data[first:end]:
            diffs = [(f'{first+i:05o}', f'{expected:016o}',
                      f'{got:016o}' if got is not None else 'unobserved')
                     for i, (expected, got) in enumerate(zip(data[first:end], actual))
                     if expected != got]
            raise ValueError(f'{module["name"]}: {len(actual)}/{end-first} words, differences {diffs[:12]}')
        result += actual
        status.append(dict(name=module['name'], words=len(actual), differences=0))
    blob = b''.join(w.to_bytes(6, 'big') for w in result)
    if hashlib.sha256(blob).hexdigest() != SHA:
        raise ValueError('full reconstructed image differs')
    (session.directory / 'poplan.bin').write_bytes(blob)
    session.check_sources()
    report = dict(source_sha256=SHA, rebuilt_sha256=hashlib.sha256(blob).hexdigest(),
                  library_sha256=HOST['sha'](output), words=len(result), bytes=len(blob),
                  program=dict(name='PROGRAM', entry='PSTART', words=0,
                               source=str(PROGRAM_SOURCE.relative_to(ROOT)),
                               source_sha256=HOST['sha'](PROGRAM_SOURCE)),
                  modules=status, source_volumes=session.initial_hashes,
                  loaded_audit=HOST['audit_load'](session.directory / 'load-audit.trace',
                                                  data, {}, monitor_bridge=False))
    (session.directory / 'verification.json').write_text(json.dumps(report, indent=2)+'\n')
    print(f'BEMSH: {len(status)} modules, zero errors, {len(result)} words / {len(blob)} bytes identical')


def build_dubna(args):
    reference = image(args.image)
    spec = json.loads((args.sources / 'modules.json').read_text())
    if spec.get('variant') != 'bemsh-dubna':
        raise ValueError('Monitor BEMSH source manifest required')
    session, library, raw = assemble(args, spec)
    array = HOST['words'](raw)
    objects = {m['name']: m for m in HOST['catalog'](raw)}
    # These words come from the BEMSH object arrays, never from the reference
    # image. The real Monitor resolves their ordinary local labels.
    memory, smoke = load_bemsh(session, spec, monitor=True)
    core, differences, status = [], [], []
    for module in spec['modules'][:-1]:
        first, end = int(module['first'], 8), int(module['end'], 8)
        actual = memory[first:end]
        if first != 0o1000+len(core) or len(actual) != end-first:
            raise ValueError(f'{module["name"]}: resident span differs')
        differences += [first+i for i, value in enumerate(actual)
                        if value != reference[first+i]]
        core += actual
        status.append(dict(name=module['name'], words=len(actual)))
    if differences != [0o1000, 0o20723] or len(core) != 0o33064-0o1000:
        raise ValueError(f'unexpected resident changes: {differences}')
    # Check the source-level interface instructions as fields. This only
    # validates assembler output; it does not change the image or library.
    entry, exit = core[0], core[0o20723-0o1000]
    if (fields(entry >> 24) != (True, 0, 0o30, 0o33064) or
            entry & 0xffffff != reference[0o1000] & 0xffffff or
            fields(exit >> 24) != (True, 0, 0o30, 0o33066) or
            fields(exit & 0xffffff) != (True, 0, 0o22, 0)):
        raise ValueError('Monitor entry/exit interface differs')
    bridge = objects['PBRIDG']
    a, b, c = array[bridge['start']:bridge['start']+3]
    status.append(dict(name='PBRIDG', code_words=len(bridge['code']),
                       constants=c >> 30, bss_words=(c >> 15) & 0o77777))
    for name, offset in [('PLST', 0), ('PLREAD', 1), ('PLXIT', 2)]:
        if bridge['entries'].get(name) != offset:
            raise ValueError(f'{name}: fixed bridge entry moved')
    audit = HOST['audit_load'](session.directory / 'load-audit.trace', reference,
                                {name: int(value, 8) for name, value in spec['entries'].items()})
    free = re.search(r'СВОБОД\s+([0-7]+)', smoke)
    if not free:
        raise ValueError('Monitor free-memory boundary missing')
    report = dict(variant='bemsh-dubna', source_sha256=SHA,
                  library_sha256=HOST['sha'](library), resident_end='33064',
                  program=dict(name='PROGRAM', entry='PSTART', words=0,
                               source=str(PROGRAM_SOURCE.relative_to(ROOT)),
                               source_sha256=HOST['sha'](PROGRAM_SOURCE)),
                  source_volumes=session.initial_hashes, modules=status,
                  entries=spec['entries'], first_free=free[1],
                  source_interface_words=[f'{a:05o}' for a in differences],
                  loaded_audit=audit,
                  source_manifest_sha256=HOST['sha'](args.sources/'modules.json'),
                  sources={m['file']: HOST['sha'](args.sources/m['file'])
                           for m in spec['modules']})
    library.with_suffix('.json').write_text(json.dumps(report, indent=2)+'\n')
    session.check_sources()
    print(f'BEMSH/Dubna: {len(spec["modules"])} BEMSH modules plus PROGRAM, '
          'batch smoke and resident load verified; '
          'no image or object patches')


def runtime_deck(session):
    # The byte-identical original core uses its terminal supplier. The
    # Monitor/card bridge belongs to the separate dubna-library target.
    return session.deck('*name PLBEMRUN\n*perso:670000\n'
                        '*call ficmemory:64000\n*execute\n'+HOST['END_JOB'], tele=True)


def runtime_session(directory, library):
    session = HOST['Session'](directory)
    report = json.loads(library.with_name('verification.json').read_text())
    if HOST['sha'](library) != report['library_sha256']:
        raise ValueError('BEMSH PERSO differs from its verification record')
    session.install(library)
    deck = session.directory / 'run.b6'
    deck.write_text(runtime_deck(session))
    return session, deck


def run(args):
    parent = ROOT / 'artifacts/bemsh'
    parent.mkdir(parents=True, exist_ok=True)
    directory = args.session_dir or Path(tempfile.mkdtemp(prefix='run-', dir=parent))
    session, deck = runtime_session(directory, args.directory / 'poplan.perso.bin')
    source = args.input.open('rb') if args.input else None
    try:
        with (session.directory / 'run.stderr').open('w') as err:
            result = subprocess.run(session.command(deck), stdin=source, stderr=err,
                                    cwd=ROOT, env=session.env)
    finally:
        if source:
            source.close()
    session.check_sources()
    return result.returncode


def test(args):
    normalize = runpy.run_path(str(ROOT / 'tests/dubna.py'))['program_output']
    output = ROOT / 'artifacts/bemsh-tests'
    output.mkdir(parents=True, exist_ok=True)
    (output / 'status.json').unlink(missing_ok=True)
    library = args.directory / 'poplan.perso.bin'
    cases = [('trivial', '2+2=>\n', '** 4\n'),
             ('quine', (ROOT / 'quine.pop2').read_text(), None)]
    for name in ['primitives', 'language-coverage', 'standard-functions-coverage']:
        cases.append((name, (ROOT / f'tests/inputs/{name}.pop2').read_text(), None))
    for name in ['zone1222', 'zone1223', 'zone1224']:
        cases.append((name, (ROOT / (name+'.pop2')).read_text(), None))
    game = (ROOT / 'ttt.pop2').read_text().replace('INTOF(100*POPTIM())->RANSEED', '1->RANSEED')
    cases.append(('game', game+'\nFOURS;\nYES YES\n0 0 0\n1 1 1\nRESIGN NO\n', None))
    cases.append(('recovery', '1+*2;\n314=>\n', None))
    mob = (ROOT / 'tests/inputs/man-or-boy.pop2').read_text()
    for k in (0, 1, 2, 3, 4, 10):
        cases.append((f'man-or-boy-{k}', mob.replace('A(10,', f'A({k},'), None))
    summary = []
    for name, source, expected in cases:
        directory = output / name
        directory.mkdir(exist_ok=True)
        (directory / 'input.pop2').write_text(source)
        session, deck = runtime_session(directory / 'monitor', library)
        trace = name == 'trivial'
        command = session.command(deck, trace=trace)
        command.insert(1, '-p')
        with (directory / 'monitor.out').open('w') as out, (directory / 'monitor.trace').open('w') as err:
            result = subprocess.run(command, input=source+'\n^\n', text=True,
                                    stdout=out, stderr=err, cwd=ROOT, env=session.env, timeout=90)
        if result.returncode:
            raise ValueError(f'{name}: Monitor execution failed')
        text = (directory / 'monitor.out').read_text(encoding='utf-8-sig')
        session.check_sources()
        if 'ВСЕГО ВАМ ДОБРОГО' not in text:
            raise ValueError(f'{name}: original farewell missing')
        value = normalize(text)
        (directory / 'monitor.normalized').write_text(value)
        reference = subprocess.run([str(ROOT / 'tools/run-dispak.sh'), '-p', '--bootstrap',
                                    str(ROOT / 'poplan.b6')], input=source+'\n^\n', text=True,
                                   capture_output=True, cwd=ROOT, timeout=90,
                                   env=dict(session.env, POPLAN_DISPAK_HOME=str(directory / 'reference-home')))
        (directory / 'reference.out').write_text(reference.stdout)
        (directory / 'reference.stderr').write_text(reference.stderr)
        reference_value = normalize(reference.stdout)
        context = None
        if name in ('man-or-boy-4', 'man-or-boy-10'):
            # DISPAK prints a supervisor fault-context instruction before POP's
            # diagnostic. Its raw word-zero contents differ between the live
            # Monitor resident and the bootstrap snapshot. Retain both in the
            # report; compare the complete POP diagnostic separately.
            pattern = r'(?m)^00000: [0-7]{2} [0-7]{2,3} [0-7]{4,5}\t[^\n]+\n'
            context = dict(monitor=re.findall(pattern, value),
                           bootstrap=re.findall(pattern, reference_value))
            if len(context['monitor']) != 1 or len(context['bootstrap']) != 1:
                raise ValueError(f'{name}: expected one supervisor context line')
            value = re.sub(pattern, '', value)
            reference_value = re.sub(pattern, '', reference_value)
            if 'ОШИБКА 13000' not in value:
                raise ValueError(f'{name}: original exhaustion diagnostic missing')
        if reference.returncode or value != reference_value:
            raise ValueError(f'{name}: BEMSH/Monitor differs from original bootstrap')
        if expected is not None and value != expected:
            raise ValueError(f'{name}: unexpected result {value!r}')
        row = dict(case=name, original_bootstrap_match=True)
        if context:
            row['supervisor_context'] = context
        if trace:
            row['load_audit'] = HOST['audit_load'](directory / 'monitor.trace', image(args.image), {},
                                                  monitor_bridge=False)
            folded = text.translate(LATIN)
            for module in json.loads((args.sources / 'modules.json').read_text())['modules']:
                if module['archive']:
                    continue
                matches = re.findall(r'\b'+module['name']+r'\s+([0-7]{5})', folded)
                if matches != [module['first']]:
                    raise ValueError(f'{module["name"]}: unexpected loaded position {matches}')
        summary.append(row)
        print(f'{name}: BEMSH/Monitor matches original bootstrap', flush=True)
    report = dict(build=json.loads((args.directory / 'verification.json').read_text()), cases=summary)
    (output / 'status.json').write_text(json.dumps(report, indent=2)+'\n')
    print(f'{len(summary)} historical comparisons passed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['recover', 'build', 'build-dubna', 'run', 'test'])
    parser.add_argument('input', type=Path, nargs='?')
    parser.add_argument('--image', type=Path, default=ROOT / 'build/poplan.bin')
    parser.add_argument('--listing', type=Path, default=ROOT / 'build/poplan.lst')
    parser.add_argument('--sources', type=Path)
    parser.add_argument('--directory', type=Path)
    parser.add_argument('--session-dir', type=Path)
    args = parser.parse_args()
    dubna = args.command == 'build-dubna'
    args.sources = args.sources or (SOURCE / 'dubna' if dubna else SOURCE)
    args.directory = args.directory or (ROOT / 'build/bemsh-dubna' if dubna else BUILD)
    try:
        return globals()[args.command.replace('-', '_')](args)
    except (ValueError, OSError, KeyError, subprocess.TimeoutExpired, RuntimeError) as error:
        print(f'bemsh-poplan: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
