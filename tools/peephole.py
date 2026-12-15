#!/usr/bin/env python3
"""Find BESM-6 instruction sequences in the POPLAN listing that a shorter
sequence could replace (peephole candidates).

Usage:
    tools/peephole.py [build/poplan.lst] [--cov build/*.cov] [--all] [--md]

The scanner reads the instruction lines of the disbesm6 listing (never POP-2
sources). It decodes each instruction from its printed octal fields: the M
register, the opcode and the address. Labelled words and the word after a
call or extracode are treated as entry points. A pattern never spans an
entry point unless the pattern itself is about control flow. With --cov,
each candidate is marked with whether its halves were executed in any of the
given coverage maps. --md prints a Markdown report; otherwise the output is
one candidate per line.

The candidates are static evidence, not proofs. Some notes state a condition
(A dead, ω not tested, constant immutable) that the reader must still check
against the listing and traces.
"""

import argparse
import collections
import re
import sys

LINE = re.compile(
    r'^(?: *([0-7]+)([ :]))?\s*([0-7]{2}) ([0-7]{2,3}) ([0-7]{4,5}) '
    r'\t([^\t]*)\t([^\t]*)\t?(.*)$')

# Format-1 opcodes (S bit folded in by masking with 077).
ATX, STX, XTS, XTA, AEX, ATI, STI, ITA, ITS, MTJ, ASN, NTR = (
    0o00, 0o01, 0o03, 0o10, 0o12, 0o40, 0o41, 0o42, 0o43, 0o44, 0o36, 0o37)
# Format-2 opcodes.
UTC, WTC, VTM, UTM, UZA, U1A, UJ, VJM, STOP, VZM, V1M, VLM = (
    0o22, 0o23, 0o24, 0o25, 0o26, 0o27, 0o30, 0o31, 0o33, 0o34, 0o35, 0o37)

# Format-1 opcodes that only overwrite A from memory/registers (stack mode
# aside) without reading A.
PURE_LOADS = {XTA, ITA}
# Format-1 opcodes that read A (arithmetic/logical with memory, stores).
READS_A = set(range(0o00, 0o40)) - {XTA, ITA, 0o30, 0o31, NTR, 0o02, 0o32,
                                     0o33} | {ATI, STI, ITS, XTS}


class Insn:
    __slots__ = ('word', 'half', 'label', 'reg', 'fmt2', 'op', 'addr',
                 'mnem', 'text', 'lineno', 'entry', 'executed')

    def __init__(self, word, half, label, reg, fmt2, op, addr, mnem, text,
                 lineno):
        self.word, self.half, self.label = word, half, label
        self.reg, self.fmt2, self.op, self.addr = reg, fmt2, op, addr
        self.mnem, self.text, self.lineno = mnem, text, lineno
        self.entry = False
        self.executed = None

    # Effective-address pieces for Format 1: S bit adds 070000.
    @property
    def offset(self):
        return self.addr

    @property
    def is_extracode(self):
        return not self.fmt2 and (0o50 <= self.op <= 0o77 or
                                  self.op in (0o20, 0o21) and False)

    @property
    def is_transfer(self):
        return self.fmt2 and self.op in (UZA, U1A, UJ, VJM, VZM, V1M, VLM,
                                         0o36, 0o32, STOP)

    @property
    def is_modifier(self):
        return self.fmt2 and self.op in (UTC, WTC)

    def stack_mode(self, prev):
        """V == 0 with M == 017, assuming no C from a preceding UTC/WTC."""
        return (not self.fmt2 and self.reg == 0o17 and self.addr == 0
                and not (prev is not None and prev.is_modifier))

    def ea_key(self):
        return (self.fmt2, self.reg, self.addr)

    def where(self):
        return '%05o%s' % (self.word, 'L' if self.half == 0 else 'R')

    def show(self):
        return '%s %-5s %s' % (self.where(), self.mnem, self.text)


def parse(path):
    insns = []
    word = None
    pending_label = False
    for lineno, raw in enumerate(open(path, encoding='utf-8'), 1):
        line = raw.rstrip('\n')
        m = LINE.match(line)
        if not m:
            # A data word or reservation separates code: reset sequencing.
            if re.match(r'^ *[0-7]+[ :]', line):
                insns.append(None)
                word = None
            continue
        addr_field, sep, reg, opf, adf, label, mnem, text = m.groups()
        if addr_field is not None:
            word, half = int(addr_field, 8), 0
        else:
            if word is None:
                continue
            half = 1
        fmt2 = len(opf) == 2
        op = int(opf, 8)
        if not fmt2:
            s = op & 0o100
            op &= 0o77
            offset = int(adf, 8) + (0o70000 if s else 0)
        else:
            offset = int(adf, 8)
        ins = Insn(word, half, bool(label.strip()) or sep == ':', int(reg, 8),
                   fmt2, op, offset, mnem, text.strip(), lineno)
        if reg == '00' and int(opf, 8) == 0 and int(adf, 8) == 0:
            # An all-zero half is filler or data, not an instruction.
            insns.append(None)
            word = word if half == 0 else None
            continue
        insns.append(ins)
    # Entry points: labels, and the left half after a call/extracode.
    prev = None
    for ins in insns:
        if ins is None:
            prev = None
            continue
        if ins.half == 0 and (ins.label or prev is None or
                              prev.is_extracode or
                              (prev.fmt2 and prev.op == VJM)):
            ins.entry = True
        prev = ins
    return insns


def load_coverage(paths):
    cov = collections.defaultdict(set)
    for p in paths:
        for line in open(p):
            m = re.match(r'([0-7]+): (.)(.)', line)
            if not m:
                continue
            w = int(m.group(1), 8)
            if m.group(2) == 'L':
                cov[w].add(0)
            if m.group(3) == 'R':
                cov[w].add(1)
    return cov


def sequences(insns):
    """Yield runs of instructions with no data words in between."""
    run = []
    for ins in insns:
        if ins is None:
            if run:
                yield run
            run = []
        else:
            run.append(ins)
    if run:
        yield run


def a_dead_after(run, i, limit=8):
    """True if A is overwritten without being read after run[i], before any
    transfer or entry point. Conservative: unknown means live."""
    prev = run[i]
    for j in range(i + 1, min(len(run), i + 1 + limit)):
        ins = run[j]
        if ins.entry:
            return False
        if ins.fmt2:
            if ins.op in (UZA, U1A, UJ, VJM, VZM, V1M, VLM, 0o36, 0o32,
                          STOP):
                return False  # conditional tests and callees may read A
            prev = ins
            continue
        if ins.is_extracode:
            return False
        if ins.op in PURE_LOADS:
            # A stack-mode XTA pops, which overwrites A without reading it.
            return True
        if ins.op in READS_A or ins.op in (0o30, 0o31):
            return False
        prev = ins
    return False


def scan(insns):
    found = collections.defaultdict(list)

    def add(kind, seq, note=''):
        found[kind].append((seq, note))

    by_word = {}
    for ins in insns:
        if ins is not None and ins.half == 0:
            by_word[ins.word] = ins

    for run in sequences(insns):
        for i, a in enumerate(run):
            before = run[i - 1] if i else None
            b = run[i + 1] if i + 1 < len(run) else None
            # A pair whose second instruction is an entry cannot be fused.
            pair = b is not None and not b.entry and not a.is_transfer \
                and not a.is_extracode
            if pair:
                a_push = (not a.fmt2 and a.op == ATX and a.stack_mode(before))
                b_pop = (not b.fmt2 and b.op == XTA and b.stack_mode(a))
                # Push then load -> XTS / ITS.
                if a_push and not b.fmt2 and b.op == XTA and not b_pop \
                        and b.reg != 0o17:
                    add('push+load -> счм', (a, b))
                if a_push and not b.fmt2 and b.op == ITA:
                    add('push+счи -> счим', (a, b))
                # Store then pop -> STX / STI.
                if not a.fmt2 and a.op == ATX and not a_push and b_pop \
                        and a.reg != 0o17:
                    add('store+pop -> зпм', (a, b))
                if not a.fmt2 and a.op == ATI and b_pop and \
                        (a.addr & 0o17) != 0o17 and a.reg == 0:
                    add('уи+pop -> уим', (a, b))
                # Push immediately popped.
                if a_push and b_pop:
                    add('push+pop (no-op)', (a, b),
                        'net effect: ω=logical, stale slot above stack')
                b_utm17 = b.fmt2 and b.op == UTM and b.reg == 0o17
                a_utm17 = a.fmt2 and a.op == UTM and a.reg == 0o17
                # Pop, then re-reserve the slot -> load from below the top.
                if not a.fmt2 and a.op == XTA and a.stack_mode(before) and \
                        b_utm17 and b.addr == 1:
                    add('pop+слиа 1(М17) -> сч -1(М17)', (a, b))
                # Drop the top, then push -> overwrite the top slot.
                if a_utm17 and a.addr == 0o77777 and not b.fmt2 and \
                        b.op == ATX and b.stack_mode(a):
                    add('слиа -1(М17)+push -> зп -1(М17)', (a, b))
                # Load from below the top, then drop -> pop.
                if not a.fmt2 and a.op == XTA and a.reg == 0o17 and \
                        a.addr == 0o77777 and b_utm17 and \
                        b.addr == 0o77777 and \
                        not (before and before.is_modifier):
                    add('сч -1(М17)+слиа -1(М17) -> pop', (a, b))
                # Save an index and restore it into another: MTJ.
                if not a.fmt2 and not b.fmt2 and a.op == ITS and \
                        b.op == STI and a.reg == 0 and b.reg == 0 and \
                        not (before and before.is_modifier):
                    src, dst = a.addr & 0o17, b.addr & 0o17
                    if dst == 0o17:
                        pass
                    elif src == dst:
                        add('счим i; уим i (no-op)', (a, b),
                            'net effect: ω=logical')
                    else:
                        add('счим i; уим j -> уии j(i)', (a, b),
                            'уии keeps ω; счим/уим leave ω=logical')
                # Store-and-pop, then push back the stored value.
                if not a.fmt2 and not b.fmt2 and a.op == STX and \
                        b.op == XTS and a.ea_key() == b.ea_key() and \
                        a.reg != 0o17 and \
                        not (before and before.is_modifier):
                    add('зпм X; счм X -> зп X', (a, b),
                        'зп keeps ω; the pair leaves ω=logical')
                # The same fusions across index-only instructions, which
                # neither change A nor touch М17 or memory.
                def index_only(x):
                    if x.entry or x.is_transfer or x.is_extracode:
                        return False
                    if x.fmt2:
                        return x.op in (VTM, UTM) and x.reg != 0o17
                    if x.op == ATI:
                        # уи reads A: allowed only when A stays put.
                        return a_push and x.reg == 0 and \
                            (x.addr & 0o17) != 0o17
                    if x.op in (MTJ, 0o45):
                        return x.reg != 0o17 and (x.addr & 0o17) != 0o17
                    return False
                if a_push or (not a.fmt2 and a.op in (ATX, ATI) and
                              not a_push and a.reg != 0o17 and
                              (a.op == ATX or (a.addr & 0o17) != 0o17)):
                    j = i + 1
                    while j < len(run) and j - i <= 6 and \
                            index_only(run[j]):
                        j += 1
                    if j > i + 1 and j < len(run) and not run[j].entry:
                        z = run[j]
                        mid = tuple(run[i + 1:j])
                        if a_push and not z.fmt2 and z.op in (XTA, ITA) \
                                and z.reg != 0o17 and \
                                not z.stack_mode(run[j - 1]):
                            add('push … load -> … счм/счим', (a,) + mid +
                                (z,), 'move the push into the load')
                        if not a_push and not z.fmt2 and z.op == XTA \
                                and z.stack_mode(run[j - 1]):
                            add('store … pop -> зпм/уим …', (a,) + mid +
                                (z,), 'fold the pop into the store')
                # Restore a register from the slot under A, then drop it:
                # WTC in stack mode pops the slot straight into C.
                c = run[i + 2] if i + 2 < len(run) else None
                if not a.fmt2 and a.op == XTS and a.reg == 0o17 and \
                        a.addr == 0o77776 and not b.fmt2 and \
                        b.op == STI and b.reg == 0 and \
                        (b.addr & 0o17) != 0o17 and c is not None and \
                        not c.entry and c.fmt2 and c.op == UTM and \
                        c.reg == 0o17 and c.addr == 0o77777 and \
                        not (before and before.is_modifier):
                    add('счм -2(М17); уим i; слиа -1(М17) -> '
                        'мод (М17); уиа (Mi)', (a, b, c),
                        'A kept; ω no longer forced logical; slot above '
                        'the stack not rewritten')
                # Pop the link and return through it.
                if not a.fmt2 and a.op == XTA and a.stack_mode(before) and \
                        not b.fmt2 and b.op == ATI and b.reg == 0 and \
                        (b.addr & 0o17) == 0o15 and c is not None and \
                        not c.entry and c.fmt2 and c.op == UJ and \
                        c.reg == 0o15 and c.addr == 0:
                    add('сч (М17); уи М15; пб (М15) -> мод (М17); пб',
                        (a, b, c), 'only if callers ignore M15 and A '
                        '(= link) after the return')
                # Push A, load X, combine with the popped A -> one op on X.
                c = run[i + 2] if i + 2 < len(run) else None
                reverse = {0o04: 'сл', 0o05: 'вчоб', 0o06: 'вч', 0o11: 'и',
                           0o13: 'слц', 0o15: 'или', 0o17: 'умн',
                           0o12: 'нтж'}
                if a_push and not b.fmt2 and b.op == XTA and not b_pop \
                        and b.reg != 0o17 and c is not None and \
                        not c.entry and not c.fmt2 and c.op in reverse \
                        and c.stack_mode(b):
                    note = 'Y differs (нтж saves old A)' if c.op == 0o12 \
                        else ''
                    add('push; сч X; op (М17) -> op\' X', (a, b, c), note)
                if not a.fmt2 and a.op == XTS and a.reg != 0o17 and \
                        not b.fmt2 and b.op in reverse and \
                        b.stack_mode(a) and \
                        not (before and before.is_modifier):
                    note = 'Y differs (нтж saves old A)' if b.op == 0o12 \
                        else ''
                    add('счм X; op (М17) -> op\' X', (a, b),
                        ('as %s X' % reverse[b.op]) +
                        ('; ' + note if note else ''))
                # Pop then push -> peek.
                a_pop = (not a.fmt2 and a.op == XTA and a.stack_mode(before))
                b_push = (not b.fmt2 and b.op == ATX and b.stack_mode(a))
                if a_pop and b_push:
                    add('pop+push -> сч -1(М17)', (a, b))
                # Store then reload the same cell.
                if not a.fmt2 and not b.fmt2 and a.op == ATX and \
                        b.op == XTA and a.ea_key() == b.ea_key() and \
                        not a_push and not b_pop and \
                        not (before and before.is_modifier):
                    add('store+reload same cell', (a, b),
                        'drop the load if ω=logical is not needed')
                # Index from A then A unused -> MTJ.
                if not a.fmt2 and not b.fmt2 and a.op == ITA and \
                        b.op == ATI and a.reg == 0 and b.reg == 0 and \
                        not (before and before.is_modifier) and \
                        a_dead_after(run, i + 1):
                    add('счи+уи -> уии (A dead)', (a, b))
                # Load then overwrite A.
                if not a.fmt2 and not b.fmt2 and a.op in PURE_LOADS and \
                        b.op in PURE_LOADS and not a.stack_mode(before) \
                        and not (before and before.is_modifier):
                    add('dead load', (a, b))
                # Index register arithmetic.
                if a.fmt2 and b.fmt2 and a.op in (VTM, UTM) and \
                        b.op == UTM and a.reg == b.reg and a.reg != 0 and \
                        not (before and before.is_modifier):
                    add('уиа/слиа + слиа same reg -> one', (a, b))
                if a.fmt2 and b.fmt2 and a.op in (VTM, UTM) and \
                        b.op == VTM and a.reg == b.reg and a.reg != 0 and \
                        not (before and before.is_modifier):
                    add('dead index set', (a, b))
                # Consecutive mode settings.
                if not a.fmt2 and not b.fmt2 and a.op == NTR and \
                        b.op == NTR:
                    add('dead ржа', (a, b))
            # Branch over unconditional jump -> inverted condition.
            if a.fmt2 and a.op in (UZA, U1A) and b is not None and \
                    b.fmt2 and b.op == UJ and not b.entry:
                fall = b.word + 1
                if a.reg == 0 and a.addr == fall:
                    add('по/пе over пб -> inverted branch', (a, b),
                        'replace with %s %s' % (
                            'пе' if a.op == UZA else 'по', b.text))
            # Conditional pair to the same target -> unconditional jump.
            if a.fmt2 and b is not None and b.fmt2 and \
                    {a.op, b.op} == {UZA, U1A} and a.reg == b.reg and \
                    a.addr == b.addr and not b.entry:
                add('по+пе same target -> пб', (a, b))
            # Jump to the next word from a right half.
            if a.fmt2 and a.op == UJ and a.reg == 0 and a.half == 1 and \
                    a.addr == a.word + 1:
                add('jump to next word', (a,))
            # NOP modifier (мода with U = 0) before a right-half transfer.
            if a.fmt2 and a.op == UTC and a.reg == 0 and a.addr == 0 and \
                    a.half == 0 and b is not None and b.half == 1:
                kind = ('NOP left of call/jump' if b.is_transfer or
                        b.is_extracode else 'NOP left of instruction')
                add(kind, (a, b), 'same words; one executed step less')
            # Jump/branch whose target is an unconditional jump.
            if a.is_transfer and a.op in (UZA, U1A, UJ, VZM, V1M) and \
                    (a.reg == 0 or a.op in (VZM, V1M)):
                t = by_word.get(a.addr)
                if t is not None and t.fmt2 and t.op == UJ and \
                        t.reg == 0 and t.addr != a.addr:
                    add('jump to jump (threading)', (a, t),
                        'retarget to %05o' % t.addr)
            # Explicit link then jump -> call.
            if pair is not None and b is not None and not b.entry and \
                    a.fmt2 and a.op == VTM and a.reg != 0 and \
                    b.fmt2 and b.op == UJ and b.reg == 0 and \
                    a.addr == b.word + 1 and \
                    not (before and before.is_modifier):
                add('уиа next(Mr); пб F -> пв F(Mr)', (a, b))
            # Call, then restore the link and return: a tail call candidate.
            if a.fmt2 and a.op == VJM and a.reg == 0o15 and b is not None \
                    and not b.fmt2 and b.op == STI and \
                    (b.addr & 0o17) == 0o15 and b.reg == 0:
                c = run[i + 2] if i + 2 < len(run) else None
                if c is not None and c.fmt2 and c.op == UJ and \
                        c.reg == 0o15 and c.addr == 0:
                    add('call; уим 15; пб (15) -> tail call', (a, b, c),
                        'needs callee not to address the popped slot; '
                        'saves one push/pop pair and one instruction')
            # Constant index load: сч K; уи Mj where K is an immutable small
            # constant (checked by the caller against the image).
            if pair and not a.fmt2 and a.op == XTA and not b.fmt2 and \
                    b.op == ATI and b.reg == 0 and a.reg == 0 and \
                    not a.stack_mode(before) and \
                    not (before and before.is_modifier) and \
                    a_dead_after(run, i + 1):
                add('сч const; уи -> уиа (A dead)', (a, b),
                    'valid only if the loaded cell is an immutable '
                    '15-bit constant')
    return found


def trace_entries(paths):
    """Map each executed left half to the set of halves that preceded it
    in CPU traces (lines like '01000L acc=...')."""
    preds = collections.defaultdict(set)
    for p in paths:
        prev = None
        for line in open(p, errors='replace'):
            m = re.match(r'([0-7]{5})([LR]) ', line)
            if not m:
                continue
            cur = (int(m.group(1), 8), 0 if m.group(2) == 'L' else 1)
            if cur[1] == 0 and prev is not None:
                preds[cur[0]].add(prev)
            prev = cur
    return preds


def check_entries(found, preds):
    """Annotate fused sequences entered from outside in a trace."""
    bad = {}
    for kind, items in found.items():
        for seq, _ in items:
            halves = {(x.word, x.half) for x in seq}
            for x in seq[1:]:
                if x.half == 0 and x.word in preds and \
                        preds[x.word] - halves:
                    bad[id(seq)] = sorted(preds[x.word] - halves)
    return bad


def mark(found, cov):
    for items in found.values():
        for seq, _ in items:
            for ins in seq:
                ins.executed = ins.half in cov.get(ins.word, ())


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('listing', nargs='?', default='build/poplan.lst')
    ap.add_argument('--cov', nargs='*', default=[])
    ap.add_argument('--md', action='store_true')
    ap.add_argument('--trace', nargs='*', default=[],
                    help='CPU traces (POPLAN_CPU_TRACE) used to flag '
                    'sequences whose later words are entered from elsewhere')
    args = ap.parse_args()
    insns = parse(args.listing)
    found = scan(insns)
    cov = load_coverage(args.cov) if args.cov else None
    if cov is not None:
        mark(found, cov)
    bad = check_entries(found, trace_entries(args.trace)) if args.trace \
        else {}
    out = sys.stdout
    if args.md:
        out.write('| Pattern | Candidate sites | Executed |\n')
        out.write('|---|---:|---:|\n')
    for kind in sorted(found, key=lambda k: -len(found[k])):
        items = found[kind]
        ex = sum(1 for seq, _ in items if seq[0].executed)
        if args.md:
            out.write('| %s | %d | %s |\n' % (
                kind, len(items), ex if cov is not None else '-'))
            continue
        out.write('== %s: %d sites%s\n' % (
            kind, len(items),
            ' (%d executed)' % ex if cov is not None else ''))
        for seq, note in items:
            flag = ''
            if cov is not None:
                flag = '*' if seq[0].executed else ' '
            if id(seq) in bad:
                flag += '!'
                note = (note + '; ' if note else '') + 'ENTERED FROM ' + \
                    ' '.join('%05o%s' % (w, 'LR'[h]) for w, h in bad[id(seq)])
            out.write('%s %s%s\n' % (
                flag, ' ; '.join(x.show() for x in seq),
                ('    -- ' + note) if note else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main())
