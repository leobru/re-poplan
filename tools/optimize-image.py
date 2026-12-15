#!/usr/bin/env python3
"""Build an address-preserving, size-optimized copy of the original POPLAN image.

Share identical call-free exits, fuse stack instructions, and pack straight-line
tails without moving established entries or call return addresses. The output
keeps the flat image format; reclaimed whole words are listed in the map.
"""
import argparse
import collections
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import re

ORIGINAL_SHA256 = '98307635094cc68ed6e4a6e733de3fd5c32d363dfeb2b6ee179ed131f5d88ef9'
NOP = 0o2200000
LIMIT = 0o32535  # Exclude the known rewritten/generated suffix and heap.
FUSIONS = {'push+load -> счм', 'store+pop -> зпм', 'уи+pop -> уим',
           'push … load -> … счм/счим', 'store … pop -> зпм/уим …'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--listing', type=Path, default=Path('build/poplan.lst'))
    parser.add_argument('--symbols', type=Path, default=Path('poplan.sym'))
    args = parser.parse_args()
    if args.image.resolve() == args.output.resolve():
        parser.error('output must be a separate image')
    data = args.image.read_bytes()
    if hashlib.sha256(data).hexdigest() != ORIGINAL_SHA256:
        parser.error('input is not the reviewed original 2148 POPLAN image')
    spec = importlib.util.spec_from_file_location(
        'peephole', Path(__file__).with_name('peephole.py'))
    p = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(p)
    instructions = p.parse(args.listing)
    original = [int.from_bytes(data[i:i + 6], 'big') for i in range(0, len(data), 6)]
    words = original.copy()
    by_half = {(x.word, x.half): x for x in instructions if x is not None}
    # Reject stale listings before deriving any replacement from decoded fields.
    for x in by_half.values():
        value = ((x.reg << 20) | (x.op << 15) | x.addr if x.fmt2 else
                 (x.reg << 20) | ((x.op | (0o100 if x.addr >= 0o70000 else 0)) << 12)
                 | (x.addr & 0o7777))
        actual = (original[x.word] >> (0 if x.half else 24)) & 0xffffff
        if value != actual:
            parser.error(f'listing disagrees with image at {x.where()}')
    protected = set()
    for line in args.symbols.read_text().splitlines():
        if not line.strip():
            continue
        addr, kind, *_ = line.split()
        if kind in ('B', 'C'):
            protected.add(int(addr, 8))
    for x in by_half.values():
        if x.half == 0 and x.entry:
            protected.add(x.word)
        if x.fmt2 and x.op in (p.VTM, p.VJM, p.VZM, p.V1M, p.UJ, p.UZA, p.U1A):
            if x.reg == 0 or x.op in (p.VTM, p.VJM, p.VZM, p.V1M):
                protected.add(x.addr)
    data_words = set()
    pending = False
    for line in args.listing.read_text().splitlines():
        if 'next insn used as data' in line:
            pending = True
        match = re.match(r'^ *([0-7]+)[ :]', line)
        if pending and match:
            data_words.add(int(match[1], 8))
            pending = False

    def half(x, source=original):
        return (source[x.word] >> (0 if x.half else 24)) & 0xffffff

    def put(x, value):
        shift = 0 if x.half else 24
        words[x.word] = (words[x.word] & ~(0xffffff << shift)) | (value << shift)

    def encode_short(x, opcode):
        return ((x.reg << 20) | ((opcode | (0o100 if x.addr >= 0o70000 else 0)) << 12)
                | (x.addr & 0o7777))

    def decode_at(x):
        result = copy.copy(x)
        value = half(x, words)
        result.reg = value >> 20
        result.fmt2 = bool(value & (1 << 19))
        if result.fmt2:
            result.op, result.addr = (value >> 15) & 0o37, value & 0o77777
        else:
            result.op = (value >> 12) & 0o77
            result.addr = (value & 0o7777) + (0o70000 if value & (1 << 18) else 0)
        return result

    # Identical decoded suffixes can share code without changing caller state.
    suffixes = collections.defaultdict(list)
    for run in p.sequences(instructions):
        block = []
        for x in run:
            if x.word >= LIMIT:
                break
            if x.half == 0 and x.word in protected:
                block = []
            block.append(x)
            if not (x.is_transfer or x.is_extracode):
                continue
            if (x.fmt2 and x.op == p.UJ
                    and (x.half == 1 or original[x.word] & 0xffffff in (0, NOP))):
                for i, start in enumerate(block):
                    seq = block[i:]
                    if start.half or len(seq) < 3 or any(t.word in data_words for t in seq):
                        continue
                    previous = by_half.get((start.word - 1, 1))
                    if previous is not None and previous.is_modifier:
                        continue
                    key = tuple((t.reg, t.fmt2, t.op, t.addr) for t in seq)
                    suffixes[key].append(seq)
            block = []
    proposals = []
    for sequences in suffixes.values():
        sequences.sort(key=lambda s: s[0].word)
        target = sequences[0]
        for seq in sequences[1:]:
            proposals.append((seq[-1].word - seq[0].word, target, seq))
    proposals.sort(key=lambda item: (-item[0], -item[2][0].word))
    changed_tails, targets, shares, checks, free = set(), set(), [], [], set()
    for saved, target, seq in proposals:
        start, end = seq[0].word, seq[-1].word
        region = set(range(start, end + 1))
        dest = target[0].word
        if region & changed_tails or region & targets or dest in changed_tails:
            continue
        changed_tails.update(region)
        targets.add(dest)
        protected.add(dest)
        words[start] = (((0o30 << 15) | dest) << 24) | NOP
        for addr in range(start + 1, end + 1):
            words[addr] = 0
            free.add(addr)
        shares.append({'start': f'{start:05o}', 'end': f'{end:05o}',
                       'target': f'{dest:05o}', 'original_steps': len(seq), 'freed_words': saved})
        checks.append((start, 0, len(seq), start, end, 'shared-tail'))

    # Preserve both the symbol entries and explicit computed-continuation seeds.
    active = []
    for kind, candidates in p.scan(instructions).items():
        if kind not in FUSIONS:
            continue
        for seq, _ in candidates:
            if seq[-1].word >= LIMIT or any(t.word in data_words for t in seq):
                continue
            if any(t.half == 0 and t.word in protected for t in seq[1:]):
                continue
            if any(half(t, words) != half(t) for t in seq):
                continue
            a, z = seq[0], seq[-1]
            if kind.startswith('push'):
                put(a, encode_short(z, 0o03 if z.op == p.XTA else 0o43) if len(seq) == 2 else NOP)
                put(z, NOP if len(seq) == 2 else encode_short(z, 0o03 if z.op == p.XTA else 0o43))
            else:
                put(a, encode_short(a, 0o01 if a.op == p.ATX else 0o41))
                put(z, NOP)
            active.append(seq)

    # Pack call-free tails only. No call moves to a different return word.
    packed, packed_words = [], set()
    for fusion in active:
        start = fusion[0].word
        if start in packed_words or start in free:
            continue
        seq = []
        for position in range(start * 2, min(start * 2 + 80, LIMIT * 2)):
            old = by_half.get((position // 2, position % 2))
            if old is None or old.word in data_words or old.word in free:
                break
            if old.word != start and old.half == 0 and old.word in protected:
                break
            x = decode_at(old)
            seq.append(x)
            if not (x.is_transfer or x.is_extracode):
                continue
            if not (x.fmt2 and x.op == p.UJ):
                break
            end = x.word
            if x.half == 0 and words[end] & 0xffffff not in (0, NOP):
                break
            payload = [half(t, words) for t in seq if half(t, words) != NOP]
            count = (len(payload) + 1) // 2
            if count >= end - start + 1 or set(range(start, end + 1)) & packed_words:
                break
            # The raw comparison must include the old exit if an earlier
            # tail-sharing pass replaced that exit by a jump sooner.
            raw_seq = []
            for pos in range(start * 2, LIMIT * 2):
                t = by_half.get((pos // 2, pos % 2))
                if t is None:
                    break
                raw_seq.append(t)
                if t.is_transfer or t.is_extracode:
                    break
            if not raw_seq or not (raw_seq[-1].fmt2 and raw_seq[-1].op == p.UJ):
                break
            for addr in range(start, end + 1):
                offset = (addr - start) * 2
                words[addr] = ((payload[offset] << 24) | (payload[offset + 1] if offset + 1 < len(payload) else NOP)
                               if offset < len(payload) else 0)
                if addr >= start + count:
                    free.add(addr)
            packed_words.update(range(start, end + 1))
            raw_end = raw_seq[-1].word
            checks = [c for c in checks if not (start <= c[0] <= raw_end)]
            checks.append((start, 0, len(raw_seq), start, raw_end, 'packed-tail'))
            packed.append({'start': f'{start:05o}', 'end': f'{end:05o}',
                           'new_words': count, 'freed_words': end - start + 1 - count})
            break
    covered = {a for _, _, _, first, last, _ in checks for a in range(first, last + 1)}
    for seq in active:
        if not any(t.word in covered for t in seq):
            checks.append((seq[0].word, seq[0].half, len(seq), seq[0].word, seq[-1].word, 'fusion'))
    assert free and not free & protected
    assert all(words[a] == 0 and original[a] != 0 for a in free)
    blob = b''.join(w.to_bytes(6, 'big') for w in words)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(blob)
    report = {'input_sha256': ORIGINAL_SHA256, 'output_sha256': hashlib.sha256(blob).hexdigest(),
              'image_bytes': len(blob), 'freed_words': [f'{a:05o}' for a in sorted(free)],
              'freed_bytes': len(free) * 6, 'shared_tails': shares, 'packed_tails': packed,
              'fusions': [seq[0].where() for seq in active],
              'modified_words': [f'{a:05o}' for a in range(len(words)) if words[a] != original[a]]}
    args.output.with_suffix('.map.json').write_text(json.dumps(report, indent=2) + '\n')
    args.output.with_suffix('.checks').write_text(''.join(
        f'{a:o} {h} {n} {kind}\n' for a, h, n, _, _, kind in checks))
    print(f'{len(shares)} shared tails, {len(active)} fusions, {len(packed)} packed tails; '
          f'{len(free)} whole words / {len(free) * 6} bytes reclaimed')
    print(f'{args.output}: {len(blob)} bytes (fixed-address image format)')


if __name__ == '__main__':
    main()
