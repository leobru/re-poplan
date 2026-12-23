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
MACROS_SOURCE = SOURCE / 'macros.inc'
DATA_POOLS_SOURCE = SOURCE / 'data-pools.json'
DATA_INVENTORY = json.loads(DATA_POOLS_SOURCE.read_text())
CALL_PROCEDURES_SOURCE = SOURCE / 'call-procedures.json'
CALL_PROCEDURES = json.loads(CALL_PROCEDURES_SOURCE.read_text())
REVIEWED_DATA_POOLS = [(int(p['first'], 8), int(p['end'], 8))
                       for p in DATA_INVENTORY['pools']]
SHA = HOST['SOURCE_SHA256']
LATIN = HOST['LATIN']

# Interfaces used by the separately assembled Monitor bridge.
MONITOR_REFERENCES = {0o1002, 0o1513, 0o1563, 0o5230, 0o7473,
                      0o12553, 0o20377, 0o20666}
# Four-word dictionary records and the two-word compiler chain descriptor.
# Coalesce only demonstrated structures, never arbitrary adjacent addresses.
DATA_STRUCTURES = {0o1400: (0o2740-0o1400, 'array of 184 complete dictionary records'),
                   0o1564: (4, 'CUCHOU'), 0o2020: (4, 'MAPLIS'),
                   0o2024: (4, 'MEANIN'), 0o2334: (4, 'ELSEIF'),
                   0o4463: (2, 'IR chain head and append location'),
                   0o5504: (15, 'size-indexed free-list heads, sizes 2 through 16'),
                   0o17560: (3, 'three saved compiler/work-stack values')}
DATA_ADDRESS_OPS = {'СЧ', 'ЗП', 'СЧМ', 'ЗПМ', 'И', 'НТЖ', 'ИЛИ', 'СЛ',
                    'СЛЦ', 'ВЧ', 'ВЧОБ', 'ВЧАБ', 'ЗНАК', 'УМН', 'ДЕЛ',
                    'СБР', 'РЗБ', 'ЧЕД', 'НЕД', 'СЛП', 'ВЧП', 'СД', 'РЖ',
                    'МОД', 'МОДА', 'УИА'}
# Reviewed M16 diagnostic-number loads, not references to coincident addresses.
# Source halfwords are explicit: the same number can name executable code.
# See docs/reports/bemsh-runtime-interfaces.md and the paths to 03014.
DIAGNOSTIC_LOADS = {
    int(slot[:-1], 8)*2 + (slot[-1] == 'R'): int(code, 8)
    for slot, code in (pair.split(':') for pair in (
        '01047L:14650 04726L:15100 05421L:15000 '
        '06757R:14400 06761R:14410 06763R:14420 06765R:14430 '
        '06767R:14450 06771R:14460 06776L:14440 07026R:14470 '
        '07505R:14700 07524R:14700 10000L:14260 10104L:14230 '
        '10155L:14250 10521L:14500 12050L:14630 12051L:14730 '
        '12055L:14640 12056L:14740 12066L:14620 12075L:14600 '
        '12077R:14610').split())
}
# Reviewed procedure cuts; bounds retain the original operand-provenance scopes.
PROCEDURE_PARTITIONS = {
    'PCOD02': (0o5230, 0o6343, (0o5447,)),
    'PREAD': (0o6343, 0o6671, (0o6600,)),
    'READ02': (0o6671, 0o7107, (0o6712, 0o6757,)),
    'READ03': (0o7142, 0o7514, (0o7472,)),
    'RUN203': (0o10052, 0o12000, (0o10305, 0o10527, 0o10725, 0o10737, 0o11053, 0o11102,)),
    'FILE03': (0o12120, 0o12635, (0o12164, 0o12246, 0o12304,)),
    'PRUN4': (0o12635, 0o14000, (0o13362, 0o13454,)),
    'PRUN6': (0o15034, 0o17000, (0o15314, 0o15354, 0o15377, 0o15667, 0o15712, 0o15765, 0o16005,)),
    'WORK02': (0o17077, 0o17566, (0o17122, 0o17150,)),
    'WORK03': (0o17566, 0o17774, (0o17624,)),
    'PSUP': (0o17774, 0o20715, (0o20170, 0o20674,)),
    'SUPV02': (0o20715, 0o21251, (0o20724, 0o21075, 0o21141, 0o21202, 0o21216,)),
    'PCHAR': (0o21251, 0o23772, (0o21464, 0o21631, 0o22246, 0o22365, 0o22446, 0o23616, 0o23666,)),
    'PLIB': (0o23772, 0o25421, (0o25231, 0o25346,)),
    'PCMP3': (0o25421, 0o33064, (0o25427, 0o25556, 0o25641, 0o25730, 0o25755, 0o26054, 0o26125, 0o26220, 0o27027, 0o27713, 0o30361, 0o31041, 0o31057, 0o32535, 0o32553, 0o32570,)),
}
# These saved-data words used to decode as instructions. Keep their old
# mnemonics only in the legacy partition heuristic, never in emitted code.
PARTITION_ONLY_DATA = {0o6130*2: 'ЗП', 0o6130*2+1: 'ЗП',
                       0o6131*2: 'КОНК', 0o6131*2+1: 'РЕГ'}
PARTITION_ONLY_DATA.update({a*2+s: 'ЗП' for a in range(0o20057, 0o20073) for s in (0, 1)})
LINK_DELTA = (0o6734, 0o6735, 0o11)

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


def read_listing(path, data, *, apply_reviewed_data=True):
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
    # Resident descriptors, scratch cells and the 128-word reader workspace
    # are data even where their saved bits decode as instructions. These
    # terminal pools follow explicit returns; none is a callable entry.
    for first, end in [(0o1171, 0o1200), (0o3272, 0o3275),
                       (0o4364, 0o4365), (0o6143, 0o6343),
                       (0o7513, 0o7514), (0o12553, 0o12564),
                       (0o20536, 0o20554), (0o20714, 0o20715),
                       (0o25412, 0o25421), (0o6130, 0o6132),
                       (0o20057, 0o20073)]:
        for address in range(first, end):
            halves.pop(address*2, None)
            halves.pop(address*2+1, None)
    if apply_reviewed_data:
        for first, end in REVIEWED_DATA_POOLS:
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


def instruction(half, op, side, based=None, slot=None):
    long, reg, code, addr = fields(half)
    if slot in DIAGNOSTIC_LOADS:
        if (not long or reg != 0o16 or code != 0o24 or
                op != 'УИА' or addr != DIAGNOSTIC_LOADS[slot] or based):
            raise ValueError(f'{slot//2:05o}: reviewed diagnostic load changed')
        return f' УИА E{addr:05o}(М16)'
    if op == 'КОНК':
        return f" КОНК В'{half:08o}'"
    # Preserve left-half extracodes and unassigned/privileged encodings with
    # BEMSH's field constructor; ordinary extracode mnemonics align right.
    if op == 'КК' or (not long and (code in (2, 0o32, 0o33, 0o46, 0o47) or
                                   code >= 0o50 and side == 0)):
        packed_addr = half & 0o77777
        return f" ДК '{(half >> 15) & 0o37:o}',{literal(packed_addr)}" + (f'(М{reg:o})' if reg else '')
    operand = (('1' if addr == 1 else f'A{addr:05o}') if address_operand(half)
               else (literal(addr) if addr else ''))
    if not long and 0o40 <= code <= 0o45 and reg == 0 and addr < 0o20:
        operand = f'М{addr:o}'
    if not long and code == 0o36 and 0 <= addr < 128:
        operand = '64' + (f'+{addr-64}' if addr > 64 else f'-{64-addr}' if addr < 64 else '')
    if reg:
        operand += f'(М{reg:o})'
    if based:
        base, target = based
        coordinate = ('RBASE' if slot is not None and 0o16341 <= slot//2 < 0o17000
                      and base == 0o22261 else f'A{base:05o}')
        operand = f'A{target:05o}-{coordinate}(М{reg:o})'
    if (slot is not None and 0o16341 <= slot//2 < 0o17000 and
            long and code == 0o24 and reg == 1 and addr == 0o22261):
        operand = 'RBASE(М1)'
    # The shared ПВ macro emits at the current halfword and closes the word.
    # The listing's ПВЛ spelling describes a left-half call, not another opcode.
    return ' ' + ('ПВ' if op == 'ПВЛ' else op) + (' ' + operand if operand else '')


def comment(text):
    return ['* ' + line for line in textwrap.wrap(text, width=62, break_long_words=True)]


def based_branches(data, halves, units, partition=False):
    """Name fixed-base code/data operands while retaining encoded offsets."""
    owners = {a: name for name, _, first, end, _ in units
              if 0o1000 <= first < 0o33064 for a in range(first, end)}
    if not partition:
        # Source files may be smaller than the established analysis scope.
        # Preserve named operands across the new cuts instead of reverting
        # previously resolved memory references to unexplained displacements.
        for scope, (first, end, _) in PROCEDURE_PARTITIONS.items():
            for address in range(first, end):
                owners[address] = scope
        # Reunited code/data groups replace the old inference boundaries.
        for scope, first, end in [('PREAD', 0o6130, 0o6600),
                                  ('P17624', 0o17624, 0o20073),
                                  ('PSUP', 0o20073, 0o20170)]:
            for address in range(first, end):
                owners[address] = scope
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
    # 15403R indexes the local dispatch table with M11 loaded from the POP
    # input stream at 15401. It does not retain the unrelated 07361 base.
    if not partition:
        result.pop(0o15403*2+1, None)
        for slot in list(result):
            long, register, code, offset = fields(
                data[slot//2] >> 24 if slot % 2 == 0 else data[slot//2] & 0xffffff)
            # Zero displacement denotes an indirect access/continuation.
            # A-base minus A-base invents a fixed register value for walkers
            # and return links and adds spurious source dependencies.
            if offset == 0:
                result.pop(slot)
            elif (0o6623 <= slot//2 < 0o6650 and long and register == 0o13
                  and code in (0o26, 0o27, 0o30)):
                # 06650 sets M13=06600 before returning through M14.
                if offset not in {0o57, 0o60}:
                    raise ValueError('comparison continuation displacement changed')
                result[slot] = (0o6600, 0o6600+offset)
        for slot in (0o6725*2+1, 0o6726*2+1):
            long, register, code, offset = fields(data[slot//2] & 0xffffff)
            if (long, register, code, offset) != (True, 0o11, 0o30, 1):
                raise ValueError('arithmetic call-link continuation changed')
            result[slot] = LINK_DELTA[:2]
    return result


def linked_units(data, halves, legacy_halves=None):
    """Partition resident modules to fit BEMSH's 19 explicit-entry slots."""
    # Retain the established partition while adding the newly recovered
    # computed-dispatch bodies. merge_based_units below recomputes actual
    # interfaces with every decoded instruction, checking the 19-entry limit.
    legacy_halves = dict(halves if legacy_halves is None else legacy_halves)
    legacy_halves.update(PARTITION_ONLY_DATA)
    partition_halves = {slot: op for slot, op in legacy_halves.items()
                        if not (0o5347 <= slot//2 < 0o5353 or
                                0o15404 <= slot//2 < 0o15442 or
                                0o15444 <= slot//2 < 0o15475 or
                                0o15502 <= slot//2 < 0o15573 or
                                0o25231 <= slot//2 < 0o25321 or
                                slot//2 in {0o25345, 0o25366, 0o25367})}
    refs = defaultdict(set)
    for slot, op in partition_halves.items():
        address = slot//2
        if not 0o1000 <= address < 0o33064:
            continue
        half = (data[address] >> 24) if slot % 2 == 0 else data[address] & 0xffffff
        refs[address].update(int(s, 8) for s in
                             re.findall(r'A([0-7]{5})', instruction(half, op, slot % 2)))
    based = based_branches(data, partition_halves, UNITS, partition=True)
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
    """Keep verified base clusters and align callable groups with their bases."""
    adjusted = []
    for name, filename, first, end, purpose in units:
        if name == 'DICT04':
            if end != 0o2750:
                raise ValueError('DICT04 cut no longer ends at 02750')
            end = 0o2745
        elif name == 'PCALL':
            if first != 0o2750:
                raise ValueError('PCALL cut no longer starts at 02750')
            first = 0o2745
        elif name == 'PCODE':
            if first != 0o5007 or end != 0o6343:
                raise ValueError('PCODE cuts changed before procedure extraction')
            adjusted.extend([
                ('PCODE', 'codegen', first, 0o5213, purpose),
                ('PCONS', 'cons', 0o5213, 0o5230, 'Pair/list allocation and local tag constants'),
                ('PCOD02', 'codegen-02', 0o5230, end, purpose),
            ])
            continue
        elif name == 'READ02':
            if first != 0o6671 or end != 0o7514:
                raise ValueError('READ02 cuts changed before procedure extraction')
            adjusted.extend([
                ('READ02', 'reader-02', first, 0o7107, purpose),
                ('PSEL', 'selectors', 0o7107, 0o7142, 'Checked selectors/updaters and local constants'),
                ('READ03', 'reader-03', 0o7142, end, purpose),
            ])
            continue
        elif name == 'PFILE':
            if end != 0o12045:
                raise ValueError('PFILE cut no longer ends at 12045')
            end = 0o12036
        elif name == 'FILE02':
            if first != 0o12045:
                raise ValueError('FILE02 cut no longer starts at 12045')
            first = 0o12036
            adjusted.append((name, filename, first, 0o12120, purpose))
            adjusted.append(('FILE03', 'files-03', 0o12120, 0o12635, purpose))
            continue
        elif name == 'PRUN4':
            if first != 0o13000:
                raise ValueError('PRUN4 cut no longer starts at 13000')
            first = 0o12635
        elif name == 'RUN503':
            if end != 0o15000:
                raise ValueError('RUN503 cut no longer ends at 15000')
            adjusted.append((name, filename, first, 0o14723, purpose))
            adjusted.append(('RUN504', 'runtime5-04', 0o14723, 0o15034, purpose))
            continue
        elif name == 'PRUN6':
            if first != 0o15000:
                raise ValueError('PRUN6 cut no longer starts at 15000')
            first = 0o15034
        elif name == 'WORK03':
            if end != 0o17775:
                raise ValueError('WORK03 cut no longer ends at 17775')
            end = 0o17774
        elif name == 'PSUP':
            if first != 0o17775:
                raise ValueError('PSUP cut no longer starts at 17775')
            first = 0o17774
        elif name == 'SUPV02':
            if end != 0o21260:
                raise ValueError('SUPV02 cut no longer ends at 21260')
            end = 0o21251
        elif name == 'PCHAR':
            if first != 0o21260 or end != 0o24000:
                raise ValueError('PCHAR cuts changed')
            first, end = 0o21251, 0o23772
        elif name == 'PLIB':
            if first != 0o24000:
                raise ValueError('PLIB cut no longer starts at 24000')
            first = 0o23772
        adjusted.append((name, filename, first, end, purpose))
    units = adjusted
    ranges = [(0o1200, 0o2745), (0o3461, 0o5007),
              (0o7514, 0o10052), (0o25421, 0o33064)]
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
    partitioned = []
    for name, filename, first, end, purpose in merged:
        if name not in PROCEDURE_PARTITIONS:
            partitioned.append((name, filename, first, end, purpose))
            continue
        expected_first, expected_end, cuts = PROCEDURE_PARTITIONS[name]
        if (first, end) != (expected_first, expected_end):
            raise ValueError(f'{name}: reviewed procedure scope changed')
        starts = (first,)+cuts
        for index, (a, b) in enumerate(zip(starts, starts[1:]+(end,))):
            entry = name if index == 0 else f'P{a:05o}'
            source = filename if index == 0 else f'p{a:05o}'
            partitioned.append((entry, source, a, b,
                                f'Procedure group {a:05o}..{b-1:05o}; '+purpose))
            combined.add(entry)
    regrouped = []
    for name, filename, first, end, purpose in partitioned:
        if name == 'P05447':
            end = 0o6130
        elif name == 'PREAD':
            first = 0o6130
        elif name == 'P17624':
            end = 0o20073
        elif name == 'PSUP':
            first = 0o20073
        if name == 'P16005':
            regrouped.extend([(name, filename, first, 0o16341, purpose),
                              ('P16341', 'p16341', 0o16341, end,
                               'Record processing with local virtual base and pool')])
            combined.add('P16341')
        else:
            regrouped.append((name, filename, first, end, purpose))
    extracted = []
    for name, filename, first, end, purpose in regrouped:
        if name == 'P17150':
            end = 0o17571
        elif name == 'WORK03':
            first = 0o17571
        cuts = tuple(int(a, 8) for a in DATA_INVENTORY['procedure_cuts'].get(name, []))
        if any(not first < a < end for a in cuts):
            raise ValueError(f'{name}: reviewed data-pool cut outside its module')
        starts = (first,)+cuts
        for index, (a, b) in enumerate(zip(starts, starts[1:]+(end,))):
            entry = name if index == 0 else f'P{a:05o}'
            source = filename if index == 0 else f'p{a:05o}'
            extracted.append((entry, source, a, b, purpose))
            if cuts:
                combined.add(entry)
    call_procedures = []
    for name, filename, first, end, purpose in extracted:
        cuts = tuple(int(a, 8) for a in CALL_PROCEDURES['procedure_cuts'].get(name, []))
        if any(not first < a < end for a in cuts):
            raise ValueError(f'{name}: call-layout procedure cut outside its module')
        starts = (first,)+cuts
        for index, (a, b) in enumerate(zip(starts, starts[1:]+(end,))):
            entry = name if index == 0 else f'P{a:05o}'
            source = filename if index == 0 else f'p{a:05o}'
            call_procedures.append((entry, source, a, b, purpose))
            if cuts:
                combined.add(entry)
    merged = [(name, filename, first, end,
               re.sub(r'^Procedure group [0-7]{5}\.\.[0-7]{5}',
                      f'Procedure group {first:05o}..{end-1:05o}', purpose))
              for name, filename, first, end, purpose in call_procedures]
    combined.update({'P05447', 'PREAD', 'P17624', 'PSUP', 'P22246'})
    owners = {a: name for name, _, first, end, _ in merged
              if 0o1000 <= first < 0o33064 for a in range(first, end)}
    based = based_branches(data, halves, merged)
    required = defaultdict(set)
    for slot, op in halves.items():
        if slot//2 not in owners:
            continue
        raw = data[slot//2] >> 24 if slot % 2 == 0 else data[slot//2] & 0xffffff
        line = instruction(raw, op, slot % 2, based.get(slot), slot=slot)
        for symbol in re.findall(r'A([0-7]{5})', line):
            target = int(symbol, 8)
            if target in owners and owners[target] != owners[slot//2]:
                required[owners[target]].add(target)
    for address in MONITOR_REFERENCES:
        required[owners[address]].add(address)
    preserved = defaultdict(set)
    rebuilt_interfaces = combined | {'PFILE', 'FILE02', 'FILE03',
                                     'PCODE', 'PCONS', 'PCOD02', 'READ02', 'PSEL', 'READ03'}
    for names in entry_sets.values():
        for address in names:
            owner = owners.get(address)
            if owner is not None and owner not in rebuilt_interfaces:
                preserved[owner].add(address)
    exported = {}
    for name, _, first, _, _ in merged:
        names = required[name]
        # Keep interfaces outside the merged/repartitioned source groups.
        if name not in rebuilt_interfaces:
            retained = preserved[name]
            if name in {'RUN502', 'RUN503', 'RUN504', 'PRUN6'}:
                # Drop diagnostic-only exports, retaining unrelated interfaces
                # and any coincident address still used by a real client.
                retained = retained - set(DIAGNOSTIC_LOADS.values())
            names = names | retained
        exported[name] = {data_structure_address(a)[0] for a in names} - {first}
        if len(exported[name]) > 19:
            raise ValueError(f'{name}: merged layout needs {len(exported[name])} entries '
                             f'({len(required[name]-{first})} required by current clients)')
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
            # Column 64 is a continuation marker to the macro editor.
            if len(current+extra) > 63:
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
    module_names = {label for line in lines for label, op, _ in [parse(line)] if op == 'СТАРТ'}
    for line in lines:
        _, op, operand = parse(line)
        if op == 'ЭКВИВ':
            for alias, expression in re.findall(r'\((\w+),([^()]+)\)', operand):
                if set(re.findall(r'\b\w+\b', expression)) & (local | module_names):
                    local.add(alias)
    result, active = [], None

    def cancel():
        nonlocal active
        if active:
            result.append(f' ОТМЕН (М{active[1]})')
            active = None

    for line in lines:
        label, op, operand = parse(line)
        relative = re.fullmatch(r'(\w+)-(\w+)\(М([0-7]+)\)', operand)
        link_delta = relative and relative.groups() == (
            f'A{LINK_DELTA[1]:05o}', f'A{LINK_DELTA[0]:05o}', f'{LINK_DELTA[2]:o}')
        if (op in address_ops and relative and not link_delta and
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


def data_structure_address(address):
    for base, (size, _) in DATA_STRUCTURES.items():
        if base <= address < base+size:
            return base, address-base
    return address, 0


def external_structure_fields(line, op, first, end, owners):
    """Render external fields through their record, keeping local labels."""
    def field(match):
        address = int(match[1], 8)
        base, offset = data_structure_address(address)
        if not offset or first <= address < end or address not in owners:
            return match[0]
        if op not in DATA_ADDRESS_OPS or match.start() and line[match.start()-1] == '-':
            raise ValueError(f'{address:05o}: structure field used outside a data operand')
        if owners.get(base) != owners[address]:
            raise ValueError(f'{base:05o}: structure crosses a module boundary')
        return f'A{base:05o}+{offset}'
    return re.sub(r'\bA([0-7]{5})\b', field, line)


def dictionary_text_constant(address, word):
    """Render left-aligned names in BEMSH's Dubna character encoding."""
    if not (0o1400 <= address < 0o2740 and (address-0o1400) % 4 == 0):
        return None
    packed = word.to_bytes(6, 'big')
    name = packed.rstrip(b'\0')
    if not name or b'\0' in name or any(c < 32 or c > 126 for c in name) or b"'" in name:
        raise ValueError(f'{address:05o}: reviewed dictionary name encoding changed')
    if address == 0o2664:
        # Cyrillic СЛУЖ uses 43 6c 59 76 in the Dubna Д encoding.
        if name != bytes.fromhex('43 6c 59 76'):
            raise ValueError(f'{address:05o}: reviewed СЛУЖ encoding changed')
        return "М16Д'СЛУЖ'"
    if any(97 <= c <= 122 for c in name):
        raise ValueError(f'{address:05o}: unclassified dictionary name encoding')
    shift = (6-len(name))*8
    return (f'М{shift}' if shift else '') + "Д'" + name.decode('ascii') + "'"


def dictionary_scalar_constant(address, word):
    """Expose tags and payload fields without changing bootstrap addresses."""
    record_field = (address-0o1400) % 4
    if not (0o1400 <= address < 0o2740 and record_field in {1, 3} or
            0o2740 <= address < 0o2745):
        return None
    tag, payload = word >> 39, word & ((1 << 39)-1)
    if tag == 0:
        if payload > 0o111:
            raise ValueError(f'{address:05o}: unknown dictionary syntax code')
        return f"Ф'{payload}'"
    if tag not in {0o400, 0o640, 0o644, 0o650, 0o654, 0o660, 0o664, 0o720}:
        raise ValueError(f'{address:05o}: unknown dictionary value tag')
    metadata, entry = (payload >> 24) & 0o77777, payload & 0xffffff
    if entry > 0o77777:
        raise ValueError(f'{address:05o}: dictionary payload has reserved bits')
    if tag not in {0o660, 0o664} and metadata:
        raise ValueError(f'{address:05o}: unexpected dictionary metadata field')
    if tag in {0o400, 0o650, 0o654} and payload:
        raise ValueError(f'{address:05o}: unexpected payload of dictionary sentinel')
    result = f"М39В'{tag:03o}'"
    if metadata:
        result += f"М24В'{metadata:05o}'"
    if entry:
        result += f"Ф'{entry}'" if tag == 0o640 else f"В'{entry:05o}'"
    return result


def dictionary_address_constant(address, target):
    if target == 0:
        return ' КОНК А(0)'
    if not (0o1400 <= target < 0o2740 and target % 4 == 0):
        raise ValueError(f'{address:05o}: invalid dictionary bucket head or chain link')
    return f' КОНК А(A{target:05o})'


def dictionary_bucket_constants(address, word):
    """Two relocatable 24-bit address fields per dictionary bucket word."""
    if not 0o1200 <= address < 0o1400:
        return None
    return [dictionary_address_constant(address, target)
            for target in (word >> 24, word & 0xffffff)]


def dictionary_property_constants(address, word):
    """Preserve property flags in the upper half, relocate the chain link."""
    if not (0o1402 <= address < 0o2740 and (address-0o1402) % 4 == 0):
        return None
    flags = word >> 24
    if flags & 0o77777:
        raise ValueError(f'{address:05o}: unknown dictionary property bits')
    return [f" КОНК М15В'{flags >> 15:03o}'" if flags else " КОНК Ф'0'",
            dictionary_address_constant(address, word & 0xffffff)]


def recover(args):
    data = image(args.image)
    halves, notes, labels = read_listing(args.listing, data)
    # Keep the old coarse partition stable. New data classifications affect
    # emitted source and interfaces, not the historical partition heuristic.
    legacy_halves, _, _ = read_listing(args.listing, data, apply_reviewed_data=False)
    units, owners, exported = linked_units(data, halves, legacy_halves)
    exported = {name: {data_structure_address(address)[0] for address in addresses}
                for name, addresses in exported.items()}
    based = based_branches(data, halves, units)
    destinations = (set(labels) | MONITOR_REFERENCES |
                    {address for pair in based.values() for address in pair} |
                    set().union(*exported.values()))
    dictionary_destinations = {target for word in data[0o1200:0o1400]
                               for target in (word >> 24, word & 0xffffff) if target}
    dictionary_destinations.update(data[a] & 0xffffff for a in range(0o1402, 0o2740, 4)
                                   if data[a] & 0xffffff)
    destinations.update(dictionary_destinations)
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
        # The unified dictionary needs record targets and its exported array
        # entry only. Old listing labels on individual fields are redundant.
        unit_destinations = (dictionary_destinations | exported.get(name, set())
                             if name == 'PDICT' else destinations | {first})
        deps, registers, body = set(), set(), []
        body += [f"{name} СТАРТ '{origin:o}'"]
        for address in range(first, end):
            if (address in labels and
                    labels[address] not in {f'G{address:05o}', f'D{address:05o}'}):
                body += comment(f'{address:05o} {labels[address]}')
            word_lines = []
            if not archive and address*2 in halves:
                for side in (0, 1):
                    half = (data[address] >> 24) if side == 0 else (data[address] & 0xffffff)
                    op = halves.get(address*2+side, 'КОНК')
                    if (side == 1 and op == 'КОНК' and half == 0o2200000 and
                            (halves.get(address*2) == 'ПВЛ' or
                             address+1 < end and address+1 in destinations)):
                        # ПВ's ПАМ 0 or the next label supplies UTC 0 padding.
                        continue
                    if (side == 1 and op == 'КОНК' and half == 0o2200000 and
                            halves.get(address*2) == 'ПБ'):
                        # Close an unconditional-transfer word explicitly when
                        # the following word has no label to do so for us.
                        line = ' ПАМ 0'
                    else:
                        line = instruction(half, op, side, based.get(address*2+side),
                                           slot=address*2+side)
                    line = external_structure_fields(line, op, first, end, owners)
                    word_lines.append(line)
                    deps.update(int(s, 8) for s in re.findall(r'A([0-7]{5})', line))
                    registers.update(re.findall(r'М([0-7]+)', line))
            else:
                note = notes.get(address, '')
                text = dictionary_text_constant(address, data[address])
                scalar = dictionary_scalar_constant(address, data[address])
                buckets = dictionary_bucket_constants(address, data[address])
                properties = dictionary_property_constants(address, data[address])
                pointers = buckets if buckets is not None else properties
                if pointers is not None:
                    word_lines += pointers
                    deps.update(int(s, 8) for line in pointers for s in re.findall(r'A([0-7]{5})', line))
                elif text is not None:
                    word_lines += [f' КОНД {text}']
                elif scalar is not None:
                    word_lines += [f' КОНД {scalar}']
                elif "п'" in note or "д'" in note:
                    body += comment(note)
                if text is None and pointers is None and scalar is None:
                    if data[address] == 0 and any(a <= address < b for a, b in REVIEWED_DATA_POOLS):
                        word_lines += [" КОНД В'0'"]
                    else:
                        word_lines += [f" КОНД В'{data[address]:016o}'"]
            if address in unit_destinations:
                word_lines[0] = f'A{address:05o}' + word_lines[0]
            body += word_lines
        header = comment(f'POPLAN {first:05o}..{end-1:05o}: {purpose}')
        header += ['* Labels mark the original words; module placement is fixed.']
        if name == 'PDICT':
            header += comment('Record fields: packed Dubna name; MEANING (initially UNDEF); properties/link; VALOF.')
            header += comment('M39V (Cyrillic V) puts a 9-bit octal tag in bits 48..40. M24V supplies function metadata; the last V supplies its entry address.')
            header += comment('Tags: 640 integer, 644 word, 650 UNDEF, 660 function, 664 special function, 720 list. 654 is the initial TERMIN value.')
            header += comment('Property halfwords: M15V supplies nine property bits; A supplies the collision link. F literals are decimal integers or syntax codes.')
        definitions = [f"М{r} ЭКВ '{r}'" for r in sorted(registers, key=lambda x: int(x, 8))]
        if 0o16341 <= first < 0o17000:
            definitions.append(f'RBASE ЭКВ {name}+{0o22261-first}')
            header += comment(f'M1 coordinate is {name}+{0o22261-first} (decimal), not a dependency on code at 22261.')
        diagnostics = {int(n, 8) for line in body for n in re.findall(r'\bE([0-7]{5})\b', line)}
        definitions += [f"E{n:05o} ЭКВ '{n:o}'" for n in sorted(diagnostics)]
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
            first <= a < end for a in unit_destinations) + 1
        if name == 'PSTART':
            symbols += len(core)-1
        if 0o16341 <= first < 0o17000:
            symbols += 1  # local virtual-coordinate alias RBASE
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


def recover_dubna(args):
    """Derive Monitor source variants and imports from the resident manifest."""
    reference = json.loads((SOURCE / 'modules.json').read_text())
    modules = [m for m in reference['modules'] if not m['archive']]
    owners = {a: m for m in modules for a in range(int(m['first'], 8), int(m['end'], 8))}
    starts = {m['name']: int(m['first'], 8) for m in modules}
    bridge_lines = []
    for line in (SOURCE / 'dubna/bridge.be').read_text().splitlines():
        match = re.fullmatch(r'(\w+) ВНЕШ (.+)', line)
        if not match:
            if line not in {' М', ' Б'}:
                bridge_lines.append(line)
            continue
        owner, operands = match.groups()
        targets = [int(a, 8) for a in re.findall(r'\bA([0-7]{5})\b', operands)]
        if f'({owner},)' in operands:
            targets.append(starts[owner])
        if not targets:
            raise ValueError(f'unsupported bridge import: {line}')
        for target in targets:
            module = owners[target]
            entry = '' if target == int(module['first'], 8) else f'A{target:05o}'
            if entry and entry not in module['exports']:
                raise ValueError(f'bridge entry {entry} is not exported')
            bridge_lines.append(f'A{target:05o} ВНЕШН {module["name"]}.{entry}')
    bridge = '\n'.join(system_macros(bridge_lines))+'\n'
    args.sources.mkdir(parents=True, exist_ok=True)
    native = dict(source_sha256=reference['source_sha256'], variant='bemsh-dubna',
                  resident_end='33064',
                  entries=dict(PLSTART='33064', PLREAD='33065', PLXEXIT='33066'), modules=[])
    for module in modules:
        item = dict(module)
        if module['name'] in {'PSTART', 'SUPV02'}:
            source = (SOURCE / module['file']).read_text()
            if module['name'] == 'PSTART':
                queue_end = modules[-1]['name']+' ВНЕШ ('+modules[-1]['name']+',)'
                rows = source.splitlines()
                index = next(i for i, row in enumerate(rows) if row.startswith(queue_end))
                rows.insert(index+1, 'PBRIDG ВНЕШ (PBRIDG,),PLST')
                source = '\n'.join(rows)+'\n'
                old, new = 'A01000 ПБ A01001', 'A01000 ПБ PLST'
            else:
                source = source.replace(' Б\n', ' Б\nPBRIDG ВНЕШ PLXIT\n', 1)
                old = ' ПВ A20475(М15)\n МОДА\n Э74\n'
                new = ' ПВ A20475(М15)\n ПБ PLXIT\n МОДА\n'
            if source.count(old) != 1:
                raise ValueError(f'{module["name"]}: native source interface changed')
            (args.sources / module['file']).write_text(source.replace(old, new, 1))
        else:
            item['file'] = '../'+module['file']
        native['modules'].append(item)
    (args.sources / 'bridge.be').write_text(bridge)
    native['modules'].append(dict(name='PBRIDG', file='bridge.be', first='33064',
                                  exports=['PLST', 'PLREAD', 'PLXIT'],
                                  purpose='Monitor cards and TELE bridge'))
    (args.sources / 'modules.json').write_text(json.dumps(native, ensure_ascii=False, indent=2)+'\n')
    print(f'Recovered {len(native["modules"])} BEMSH/Dubna source modules')


def block(source):
    return ('*bemsh\nВВД$$$\n' + MACROS_SOURCE.read_text() + source +
            'КВЧ$$$\nТРН$$$\nЧТКОМП440070\n0-0\nКНЦ$$$\n')


def check_external_offsets(source, filename):
    """Require code entries; allow bounded fields of known data records."""
    external = set()
    structures = {}
    def record(alias, entry):
        match = re.fullmatch(r'A([0-7]{5})', entry)
        if match and int(match[1], 8) in DATA_STRUCTURES:
            structures[alias] = DATA_STRUCTURES[int(match[1], 8)][0]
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
            if op == 'ВНЕШН':
                record(label, operand.rsplit('.', 1)[-1])
        elif op == 'ВНЕШ':
            for item in re.findall(r'\([^)]*\)|[^,]+', operand):
                item = item.strip()
                alias, entry = item[1:-1].split(',') if item.startswith('(') else (item, item)
                external.add(alias)
                record(alias, entry)
        else:
            rows.append((number, op, operand))
    for name in external:
        if not name:
            continue
        pattern = (r'(?<![\w*])'+re.escape(name)+r'\s*[+-]|'
                   r'[+-]\s*'+re.escape(name)+r'(?![\w*])')
        for index, (number, op, operand) in enumerate(rows):
            expression = operand
            control_address = False
            if op == 'МОДА':
                for _, following, argument in rows[index+1:]:
                    if following in {'УПОТР', 'ОТМЕН'} or following == 'МОДА':
                        continue
                    if following == 'КОНК' and argument == "В'02200000'":
                        continue
                    control_address = following in {'ПБ', 'ПО', 'ПЕ', 'ПИО', 'ПИНО', 'ПВ', 'ПВЛ', 'ЦИКЛ'}
                    break
            address_field = re.fullmatch(r'А\((\w+(?:\+[0-9]+)?)\)', expression) if op == 'КОНК' else None
            if address_field:
                expression = address_field[1]
            if (op in DATA_ADDRESS_OPS or address_field) and not control_address:
                for alias, size in structures.items():
                    def checked_field(match):
                        if int(match[1]) >= size:
                            raise ValueError(f'{filename}:{number}: structure field outside record')
                        return alias
                    expression = re.sub(r'\b'+re.escape(alias)+r'\+([0-9]+)(?![\w])',
                                        checked_field, expression)
            expression = re.sub(r'\b[A-Za-zА-Яа-я_][\w]*-[A-Za-zА-Яа-я_][\w]*(?=\(М[0-7]+\))', '', expression)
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



def check_module_boundary(source, filename):
    """Reject instruction tails that rely on the next linked module."""
    directives = {'СТАРТ', 'М', 'Б', 'ЭКВ', 'ЭКВИВ', 'ВНЕШ', 'ВНЕШН',
                  'ВНЕШД', 'ВХОДН', 'УПОТР', 'ОТМЕН', 'ФИНИШ'}
    rows, nonreturning = [], set()
    for line in source.splitlines():
        if not line.strip() or line.startswith('*'):
            continue
        fields = line.split(None, 2)
        op = fields[0] if line[0].isspace() else fields[1]
        operand = ' '.join(fields[1:]) if line[0].isspace() else fields[2] if len(fields)>2 else ''
        if not line[0].isspace() and op == 'ВНЕШД' and operand == 'STOP*':
            nonreturning.add(fields[0])
        if op not in directives:
            rows.append((op, operand))
    if not rows:
        return 'empty'
    if rows[-1] == ('ПАМ', '0'):
        rows.pop()
    if not rows:
        return 'empty'
    op, operand = rows[-1]
    if op in {'КОНД', 'ПАМ'} or op == 'КОНК' and re.fullmatch(r'А\(.+\)', operand):
        code = [row for row in rows if row[0] not in {'КОНД', 'КОНК', 'ПАМ'}]
        stop = code and code[-1][0] in {'ПВ', 'ПВЛ'} and any(
            re.fullmatch(re.escape(name)+r'\(М[0-7]+\)', code[-1][1]) for name in nonreturning)
        if code and not stop and code[-1][0] in {'ПВ', 'ПВЛ', 'ПО', 'ПЕ', 'ПИО', 'ПИНО', 'ЦИКЛ'}:
            raise ValueError(f'{filename}: code before terminal data may fall through')
        return 'data'
    if op == 'КОНК' and operand == "В'02200000'":
        rows.pop()
    elif op == 'МОДА' and not operand:
        rows.pop()
    if rows and rows[-1][0] in {'ПБ', 'Э74', 'СТОП'}:
        return 'transfer'
    raise ValueError(f'{filename}: executable tail may fall through to the next module')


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
        check_module_boundary(source, module['file'])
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
                                 printer=True, timeout=240)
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
                  macros_sha256=HOST['sha'](MACROS_SOURCE),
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
                  macros_sha256=HOST['sha'](MACROS_SOURCE),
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
                                    stdout=out, stderr=err, cwd=ROOT, env=session.env,
                                    timeout=240 if trace else 90)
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
    parser.add_argument('command', choices=['recover', 'recover-dubna', 'build', 'build-dubna', 'run', 'test'])
    parser.add_argument('input', type=Path, nargs='?')
    parser.add_argument('--image', type=Path, default=ROOT / 'build/poplan.bin')
    parser.add_argument('--listing', type=Path, default=ROOT / 'build/poplan.lst')
    parser.add_argument('--sources', type=Path)
    parser.add_argument('--directory', type=Path)
    parser.add_argument('--session-dir', type=Path)
    args = parser.parse_args()
    dubna = args.command in {'build-dubna', 'recover-dubna'}
    args.sources = args.sources or (SOURCE / 'dubna' if dubna else SOURCE)
    args.directory = args.directory or (ROOT / 'build/bemsh-dubna' if dubna else BUILD)
    try:
        return globals()[args.command.replace('-', '_')](args)
    except (ValueError, OSError, KeyError, subprocess.TimeoutExpired, RuntimeError) as error:
        print(f'bemsh-poplan: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
