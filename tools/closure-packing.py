#!/usr/bin/env python3
"""Replay native binding traces through a proposed packed activation layout.

This is a storage/identity feasibility model, not a BESM patch or allocator
simulation. Counts exclude code, dictionary, argument/expression scratch,
other fragmentation, the active-owner display and collector workspace.
The exact-size arena tally retains high-water control buckets after return.
All allocated environments and closures are retained: no GC saving is assumed.
"""
import argparse
import json
from pathlib import Path
import random
import re


def pack_fields(values, width):
    """Fixed slots within each 48-bit word; fields never cross a word boundary."""
    per_word = 48 // width
    words = [0] * ((len(values) + per_word - 1) // per_word)
    for i, value in enumerate(values):
        assert 0 <= value < 1 << width
        words[i // per_word] |= value << ((i % per_word) * width)
    return words


def unpack_field(words, i, width):
    return (words[i // (48 // width)] >> ((i % (48 // width)) * width)) & ((1 << width) - 1)


def field_words(count, width):
    per_word = 48 // width
    return (count + per_word - 1) // per_word


def self_test():
    rng = random.Random(20261215)
    for width in (5, 15, 16, 24):
        for n in range(256):
            values = [rng.randrange(1 << width) for _ in range(n)]
            words = pack_fields(values, width)
            assert len(words) == field_words(n, width)
            assert all(0 <= word < 1 << 48 for word in words)
            assert [unpack_field(words, i, width) for i in range(n)] == values
    codec = Values()
    samples = ['UNDEF', 0, -1, -16384, 16383, -16385, 16384,
               -(1 << 39), (1 << 39) - 1, 'handle:123', 'handle:124']
    for value in samples:
        assert codec.unpack(codec.pack(value)) == value
    assert codec.pack('UNDEF') != codec.pack(0)
    assert codec.pack('handle:123') == codec.pack('handle:123')
    assert codec.pack('handle:123') != codec.pack('handle:124')
    return 4 * 256


class Values:
    def __init__(self):
        self.handles = {}
        self.values = [None]  # compressed zero denotes UNDEF

    def pack(self, value):
        if value == 'UNDEF':
            return 0
        if isinstance(value, int) and -(1 << 14) <= value < 1 << 14:
            return 0x8000 | (value & 0x7fff)
        if value not in self.handles:
            assert len(self.values) < 0x8000, '15-bit boxed-value address exhausted'
            self.handles[value] = len(self.values)
            self.values.append(value)
        return self.handles[value]

    def unpack(self, value):
        if value & 0x8000:
            n = value & 0x7fff
            return n - 0x8000 if n & 0x4000 else n
        return 'UNDEF' if value == 0 else self.values[value]


def replay(path):
    lines = path.read_text().splitlines()
    # Entry knows the binding lists before allocation. Recover their sizes
    # first, so a control block stays allocated through its entire return.
    incoming, nesting = {}, []
    for line in lines:
        if line.startswith('CALL '):
            activation = int(line.split()[1].split('=')[1])
            incoming[activation] = 0
            nesting.append(activation)
        elif line.startswith('BIND install '):
            incoming[nesting[-1]] += 1
        elif line.startswith('RETURN '):
            assert nesting.pop() == int(line.split('=')[1])
    assert not nesting
    values = Values()
    cells, records, frames, environments, active, globals_ = {}, {}, [], {}, {}, {}
    environment_roots = {}
    mirror = {}
    peak = {'legacy_call_words': 0, 'property_packed_call_words': 0,
            'packed_no_gc_words': 0, 'full_value_no_gc_words': 0,
            'packed_view_no_gc_words': 0, 'full_value_view_no_gc_words': 0,
            'packed_view_flags_no_gc_words': 0, 'full_value_view_flags_no_gc_words': 0,
            'packed_exact_size_arena_words': 0, 'full_value_exact_size_arena_words': 0,
            'active_calls': 0, 'active_own_records': 0}
    calls = closures = checks = 0
    minimum_k = 0
    maximum_k = 0
    all_record_cells = 0
    packed_record_words = full_record_words = 0
    packed_call_words = legacy_call_words = property_call_words = 0
    saved_class_words = 0
    k_writes = []
    checkpoint = {}
    view_checkpoint = {}
    full_view_checkpoint = {}
    flags_view_checkpoint = {}
    view_checks = 0
    flushes = 0
    controls_live, controls_reserved = {}, {}

    def view_owner(word):
        # A control record links its lexical environment and previous dynamic
        # view. An empty lexical environment preserves the caller's dynamic
        # bindings. The proposed BESM representation uses linked environments;
        # flat maps from the host are retained only as an independent check.
        for frame in reversed(frames):
            environment = frame['env_root']
            while environment is not None:
                if word in environment['owned']:
                    return environment['owned'][word]
                environment = environment['parent']
        return 0

    def verify(cell, word, value):
        actual = (values.unpack(cells[cell][0]['slots'][cells[cell][1]])
                  if cell else globals_.get(word, 'UNDEF'))
        assert actual == value, (path, cell, word, actual, value)

    def flush():
        # BESM generated stores write dictionary cells, not a host bind hook.
        # Synchronize their current contents only at call/return boundaries.
        nonlocal flushes
        for word, cell in active.items():
            assert view_owner(word) == cell, ('flush view', word, cell)
            if cell:
                record, slot = cells[cell]
                record['slots'][slot] = values.pack(mirror[word])
        flushes += 1

    def sample():
        # One boxed word per non-small value. Each new closure additionally
        # needs one metadata word (prototype address + environment address).
        boxed = len(values.values) - 1
        total = packed_record_words + packed_call_words + boxed + closures
        # Full-value slots already contain function descriptors; they do not
        # need the compressed layout's separate boxed-value cells.
        full_total = full_record_words + packed_call_words + closures
        view_total = packed_record_words + 2 * len(frames) + boxed + closures
        full_view_total = full_record_words + 2 * len(frames) + closures
        reserved = sum(size * count for size, count in controls_reserved.items())
        for key, count in (('legacy_call_words', legacy_call_words),
                           ('property_packed_call_words', property_call_words),
                           ('packed_no_gc_words', total),
                           ('full_value_no_gc_words', full_total),
                           ('packed_view_no_gc_words', view_total),
                           ('full_value_view_no_gc_words', full_view_total),
                           ('packed_view_flags_no_gc_words', view_total + saved_class_words),
                           ('full_value_view_flags_no_gc_words', full_view_total + saved_class_words),
                           ('packed_exact_size_arena_words', packed_record_words + reserved + boxed + closures),
                           ('full_value_exact_size_arena_words', full_record_words + reserved + closures)):
            peak[key] = max(peak[key], count)
        if len(frames) > peak['active_calls']:
            peak['active_calls'] = len(frames)
            peak['active_own_records'] = sum(bool(f['record']['slots']) for f in frames)
        if total > checkpoint.get('words', -1):
            checkpoint.update(words=total, records=len(records), closures=closures,
                              call_words=packed_call_words, record_words=packed_record_words,
                              boxed_words=boxed, active_calls=len(frames))
        if view_total > view_checkpoint.get('words', -1):
            view_checkpoint.update(words=view_total, records=len(records), closures=closures,
                                   call_words=2 * len(frames), record_words=packed_record_words,
                                   boxed_words=boxed, active_calls=len(frames))
        if full_view_total > full_view_checkpoint.get('words', -1):
            full_view_checkpoint.update(words=full_view_total, records=len(records), closures=closures,
                                        call_words=2 * len(frames), record_words=full_record_words,
                                        active_calls=len(frames))
        if full_view_total + saved_class_words > flags_view_checkpoint.get('words', -1):
            flags_view_checkpoint.update(words=full_view_total + saved_class_words,
                                         records=len(records), closures=closures,
                                         call_words=2 * len(frames), record_words=full_record_words,
                                         saved_class_words=saved_class_words, active_calls=len(frames))

    for line in lines:
        match = re.fullmatch(r'CALL activation=(\d+) function=(\d+) defining=(\d+)', line)
        if match:
            flush()
            activation, function, defining = map(int, match.groups())
            control_size = 2 + field_words(incoming[activation], 5)
            controls_live[control_size] = controls_live.get(control_size, 0) + 1
            controls_reserved[control_size] = max(controls_reserved.get(control_size, 0),
                                                  controls_live[control_size])
            root = environment_roots.get(function)
            record = {'slots': [], 'address': 0o33064 + activation,
                      'owned': {}, 'parent': root}
            assert record['address'] < 0o100000
            # Addresses here label owners, not an allocation placement proof.
            frames.append({'id': activation, 'saved': [], 'record': record, 'returning': False,
                           'env': dict(environments.get(function, {})), 'env_root': root,
                           'control_size': control_size})
            calls += 1
            legacy_call_words += 2
            property_call_words += 2
            packed_call_words += 2
        elif line.startswith('CLOSURE '):
            match = re.fullmatch(r'CLOSURE function=(\d+) prototype=(\d+) defining=(\d+)', line)
            assert match, line
            function, prototype, defining = map(int, match.groups())
            assert frames[-1]['id'] == defining
            environments[function] = dict(frames[-1]['env'])
            environment_roots[function] = frames[-1]['env_root']
            values.pack('handle:' + str(function))
            closures += 1
        elif line.startswith('RETURN '):
            activation = int(line.split('=')[1])
            if not frames[-1]['returning']:
                flush()
            f = frames.pop()
            controls_live[f['control_size']] -= 1
            assert f['id'] == activation and not f['saved']
            n = len(f['record']['slots'])
            legacy_call_words -= 2 + 2 * n
            property_call_words -= 2 + n + field_words(n, 5)
            packed_call_words -= 2
            for word, cell in active.items():
                assert view_owner(word) == cell, ('return view', word, cell)
                view_checks += 1
        elif line.startswith('BIND '):
            match = re.fullmatch(r'BIND (\w+) word=(\d+) name=(\S+) cell=(\d+) value=\s*(.*)', line)
            assert match, line
            event, word, name, cell, text = match.groups()
            word, cell = int(word), int(cell)
            value = text if text == 'UNDEF' or text.startswith('handle:') else int(text)
            if name == 'K' and isinstance(value, int):
                minimum_k, maximum_k = min(minimum_k, value), max(maximum_k, value)
            if event == 'install':
                f = frames[-1]
                count = len(f['saved'])
                packed_call_words -= field_words(count, 24) + field_words(count, 5)
                saved_class_words -= field_words(count, 5)
                old_cell = active.get(word, 0)
                if old_cell:
                    owner, slot = cells[old_cell]
                    reference = (owner['address'] << 9) | (slot + 1)
                else:
                    reference = word << 9  # slot zero denotes a global cell
                assert reference < 1 << 24
                f['saved'].append((word, old_cell, reference))
                count += 1
                packed_call_words += field_words(count, 24) + field_words(count, 5)
                saved_class_words += field_words(count, 5)
                if cell not in cells:
                    record = f['record']
                    n = len(record['slots'])
                    assert n < 255, 'proposed local-cell locator fast path is limited to 255 slots'
                    if n:
                        packed_record_words -= 1 + field_words(n, 16) + field_words(n, 5)
                        full_record_words -= 1 + n + field_words(n, 5)
                    record['slots'].append(values.pack(value))
                    cells[cell] = (record, n)
                    record['owned'][word] = cell
                    f['env_root'] = record
                    records[f['id']] = record
                    all_record_cells += 1
                    legacy_call_words += 2
                    property_call_words += 1 + field_words(n + 1, 5) - field_words(n, 5)
                    packed_record_words += 1 + field_words(n + 1, 16) + field_words(n + 1, 5)
                    full_record_words += 1 + n + 1 + field_words(n + 1, 5)
                else:
                    verify(cell, word, value)
                f['env'][word] = cell
                active[word] = cell
                mirror[word] = value
            elif event == 'restore':
                f = frames[-1]
                if not f['returning']:
                    flush()
                    f['returning'] = True
                count = len(f['saved'])
                packed_call_words -= field_words(count, 24) + field_words(count, 5)
                saved_class_words -= field_words(count, 5)
                saved_word, saved_cell, reference = f['saved'].pop()
                assert (saved_word, saved_cell) == (word, cell)
                encoded = pack_fields([reference], 24)
                assert unpack_field(encoded, 0, 24) == reference
                count -= 1
                packed_call_words += field_words(count, 24) + field_words(count, 5)
                saved_class_words += field_words(count, 5)
                active[word] = cell
                verify(cell, word, value)  # current value, never a saved snapshot
                mirror[word] = value
            elif event == 'write':
                assert active.get(word, 0) == cell
                assert view_owner(word) == cell, ('write view', word, cell)
                view_checks += 1
                mirror[word] = value
                if not cell:
                    globals_[word] = value
                if name == 'K':
                    k_writes.append(value)
            elif event == 'read':
                assert active.get(word, 0) == cell
                assert view_owner(word) == cell, ('read view', word, cell)
                view_checks += 1
                assert mirror.get(word, globals_.get(word, 'UNDEF')) == value
            else:
                raise AssertionError(event)
            if cell:
                record, slot = cells[cell]
                words = pack_fields(record['slots'], 16)
                assert values.unpack(unpack_field(words, slot, 16)) == values.unpack(record['slots'][slot])
            checks += 1
        else:
            raise AssertionError('unsupported trace record: ' + line)
        sample()
    assert not frames and legacy_call_words == property_call_words == packed_call_words == saved_class_words == 0
    return dict(calls=calls, closures=closures, binding_checks=checks,
                reconstructed_view_checks=view_checks,
                dictionary_flushes=flushes,
                reserved_control_blocks=controls_reserved,
                allocated_records=len(records), allocated_record_cells=all_record_cells,
                min_k=minimum_k, max_k=maximum_k, k_write_prefix=k_writes[:8],
                peak=peak, packed_peak_breakdown=checkpoint,
                reconstructed_view_peak_breakdown=view_checkpoint,
                full_value_view_peak_breakdown=full_view_checkpoint,
                full_value_flags_view_peak_breakdown=flags_view_checkpoint,
                assumptions='No environment/closure reclamation; excludes code, dictionary, '
                            'active-owner display, other allocation/fragmentation '
                            'and expression/argument scratch.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trace', type=Path)
    parser.add_argument('--json', type=Path)
    args = parser.parse_args()
    report = dict(packing_roundtrips=self_test(), **replay(args.trace))
    text = json.dumps(report, indent=2) + '\n'
    if args.json:
        args.json.write_text(text)
    print(text, end='')


if __name__ == '__main__':
    main()
