#!/usr/bin/env python3
"""Experimental dynamic-extent closures using the original POP binding frames.

One active binding family is supported. Escaped/retired activations, collection
and nonlocal reset fail explicitly. The original binding loops are retained.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

spec = importlib.util.spec_from_file_location('packed_builder', Path(__file__).with_name('packed-image.py'))
p = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = p
spec.loader.exec_module(p)

MASK, CLASS, CLOSURE = p.MASK, p.CLASS, p.CLOSURE
ALIVE = 1 << 45
ORIGIN = 0o33064
HEAP_LIMIT = 0o44000


class CompactRuntime(p.Runtime):
    """Use M14 as a private data base while a hook is active."""
    def __init__(self):
        super().__init__()
        self.relative = []

    def mem(self, opcode, location):
        if isinstance(location, str):
            self.relative.append((len(self.halves), opcode, location, False))
            self.halves.append(0)
        elif location < 0o10000 or location >= 0o70000:
            self.short(0, opcode, location)
        else:
            super().mem(opcode, location)

    def absolute(self, opcode, name):
        self.branch(0o220, self.v(name)); self.short(0, opcode, 0)

    def base(self):
        self.short(0, 0o42, 0o14); self.absolute(0, 'BASE_SAVE')
        self.branch(0o240, 'data_base', 0o14)

    def unbase(self):
        self.ld('BASE_SAVE'); self.short(0, 0o40, 0o14)

    def ptr(self, name, offset=0, store=False):
        self.relative.append((len(self.halves), 0o230, self.v(name), True))
        self.halves.append(0)
        self.short(0, 0o00 if store else 0o10, offset)

    def ret(self, name):
        self.relative.append((len(self.halves), 0o230, self.v(name + '_link'), True))
        self.halves.append(0); self.long(0, 0o300, 0)

    def finish_runtime(self):
        self.label('code_end'); self.label('data_base')
        for name, value in self.data.items():
            self.label(name); self.halves.extend([value >> 24, value & 0xffffff])
        for index, op, name, long in self.relative:
            offset = self.labels[name] - self.labels['data_base']
            self.halves[index] = (p.poplib.long_instruction(0o14, op, offset) if long else
                                  p.poplib.short_instruction(0o14, op, offset))
        return self.finish()


def assemble():
    a = CompactRuntime()
    # Follow the original two-word entry header with a tiny activation hook.
    a.label('entry_hook'); a.mem(0o00, 0o3274); a.base()
    a.mem(0o10, 0o3273); a.oc(0o11, 0o77777); a.st('M_META'); a.bz('entry_original')
    a.ld('M_META'); a.op(0o12, 'FAMILY'); a.bz('entry_track')
    a.ld('ACTIVE'); a.bz('entry_original')
    a.ptr('M_META', 3); a.oc(0o11, 0o77777); a.st('M_TABLE'); a.bz('entry_original')
    a.ptr('M_TABLE'); a.oc(0o11, 0o77777); a.oc(0o12, 1); a.bnz('scope_error'); a.jump('entry_original')
    a.label('entry_track'); a.getreg(0o15, 'ORIGINAL_LINK'); a.call('save')
    a.getreg(0o17, 'FRAME'); a.inc('FRAME', -2); a.call('new_record'); a.call('restore')
    a.label('enter_complete')
    a.label('entry_original'); a.unbase(); a.long(0o10, 0o240, 0o3206)
    a.long(0, 0o230, 0o3273); a.short(0, 0o10, 3); a.short(0, 0o40, 0o11); a.long(0, 0o300, 0o3212)

    a.label('leave_hook'); a.base(); a.short(0o17, 0o10, -1); a.sh(-15); a.oc(0o11, 0o77777); a.st('RECORD'); a.bz('leave_original')
    a.getreg(0o15, 'ORIGINAL_LINK'); a.call('save'); a.ptr('RECORD'); a.st('REC_HEADER')
    a.oc(0o11, 0o77777); a.st('ACTIVE')
    a.ld('REC_HEADER'); a.oc(0o11, MASK ^ ALIVE); a.ptr('RECORD', store=True)
    a.ld('ACTIVE'); a.bz('leave_restored'); a.st('RECORD'); a.zero('LOCATION'); a.call('set_location')
    a.label('leave_restored'); a.call('restore')
    a.label('leave_new'); a.label('leave_original')
    a.unbase()
    a.short(0o17, 0o10, 0); a.short(0, 0o41, 0o15); a.mem(0o00, 0o3274); a.long(0o15, 0o300, 0)

    # Only capture loads use 05107. Binding loads still call ordinary 03301.
    a.label('constructor'); a.base(); a.getreg(0o16, 'PROTO_CELL'); a.short(0o16, 0o10, 0); a.st('LITERAL')
    a.oc(0o11, 0o7740000000000000); a.oc(0o12, 0o6600000000000000); a.bnz('constructor_plain')
    a.mem(0o10, 0o3274); a.sh(-24); a.oc(0o11, 0o77777); a.st('M_META'); a.bz('constructor_plain')
    a.ptr('M_META', 3); a.oc(0o11, 0o77777); a.st('M_TABLE'); a.bz('constructor_plain')
    a.ptr('M_TABLE'); a.oc(0o11, 0o77777); a.add(-1); a.st('M_N'); a.bz('constructor_plain')
    a.getreg(0o15, 'ORIGINAL_LINK'); a.call('save')
    a.ld('ACTIVE'); a.bnz('constructor_family'); a.cp('M_META', 'FAMILY')
    a.label('constructor_family'); a.ld('M_META'); a.op(0o12, 'FAMILY'); a.bnz('scope_error')
    a.ld('M_N'); a.sh(1); a.add(2); a.oc(0o12, 0o77777); a.add(1)
    a.short(0, 0o40, 0o12); a.short(0o17, 0o45, 0o12); a.getreg(0o12, 'FRAME')
    a.ptr('FRAME', 1); a.sh(-15); a.oc(0o11, 0o77777); a.st('DEFINING'); a.bnz('constructor_record')
    a.call('new_record'); a.cp('ACTIVE', 'DEFINING')
    a.label('constructor_record')
    a.long(0o16, 0o240, 1); a.call(0o5430); a.getreg(0o16, 'C_HEADER')
    a.ld('FAMILY'); a.sh(30); a.st('TEMP'); a.ld('DEFINING'); a.sh(15); a.op(0o15, 'TEMP'); a.op(0o15, 'PROTO_CELL'); a.ptr('C_HEADER', store=True)
    a.ld('C_HEADER'); a.sh(24); a.st('TEMP'); a.ld('LITERAL'); a.oc(0o11, MASK ^ (0o77777 << 24)); a.op(0o15, 'TEMP'); a.oc(0o15, CLOSURE); a.st('LITERAL')
    a.label('make_complete'); a.call('restore')
    a.label('constructor_plain'); a.unbase(); a.absolute(0o10, 'LITERAL'); a.long(0, 0o300, 0o3275)

    a.label('dispatch'); a.absolute(0, 'FUNCTION'); a.base(); a.ld('FUNCTION')
    a.oc(0o11, 0o7700000000000000); a.oc(0o12, 0o6600000000000000); a.bnz('dispatch_original')
    a.ld('FUNCTION'); a.oc(0o11, CLOSURE); a.bnz('invoke')
    a.label('dispatch_original'); a.unbase(); a.absolute(0o10, 'FUNCTION'); a.long(0o10, 0o240, 0o2745); a.short(0o10, 0o00, 0o46); a.long(0, 0o300, 0o2751)
    a.label('invoke'); a.getreg(0o15, 'ORIGINAL_LINK'); a.call('save')
    a.ld('FUNCTION'); a.sh(-24); a.oc(0o11, 0o77777); a.st('C_HEADER'); a.ptr('C_HEADER'); a.st('C_FIELDS')
    a.sh(-15); a.oc(0o11, 0o77777); a.st('TARGET'); a.ptr('TARGET'); a.oc(0o11, ALIVE); a.bz('retired_error')
    a.ld('C_FIELDS'); a.sh(-30); a.op(0o12, 'FAMILY'); a.bnz('scope_error')
    a.ld('C_FIELDS'); a.oc(0o11, 0o77777); a.st('PROTO_CELL'); a.ptr('PROTO_CELL'); a.st('PROTOTYPE')
    a.ld('TARGET'); a.op(0o12, 'ACTIVE'); a.bz('invoke_same')
    a.ld('ACTIVE'); a.sh(15); a.op(0o15, 'ORIGINAL_LINK'); a.st('CONTEXT')
    a.call('switch'); a.call('restore'); a.ld('CONTEXT'); a.short(0o17, 0o00, 0)
    a.branch(0o240, 'after_closure', 0o15); a.ld('PROTOTYPE'); a.st('FUNCTION'); a.jump('dispatch_original')
    a.label('invoke_same'); a.call('restore'); a.ld('PROTOTYPE'); a.st('FUNCTION'); a.jump('dispatch_original')
    a.label('after_closure'); a.base(); a.getreg(0o15, 'ORIGINAL_LINK'); a.call('save')
    a.short(0o17, 0o10, 0); a.st('CONTEXT'); a.oc(0o11, 0o77777); a.st('ORIGINAL_LINK')
    a.ld('CONTEXT'); a.sh(-15); a.oc(0o11, 0o77777); a.st('TARGET'); a.call('switch'); a.call('restore')
    a.unbase(); a.mem(0o10, 0o3274); a.long(0o15, 0o300, 0)

    # A record names its previous active owner and current parked row.
    # Its pointer fits in the unused upper part of the original saved link.
    a.begin('new_record'); a.long(0o16, 0o240, 1); a.call(0o5430); a.getreg(0o16, 'NEW_RECORD')
    a.ld('ACTIVE'); a.oc(0o15, ALIVE); a.ptr('NEW_RECORD', store=True)
    a.ld('NEW_RECORD'); a.sh(15); a.st('TEMP'); a.ptr('FRAME', 1); a.oc(0o11, 0o77777); a.op(0o15, 'TEMP'); a.ptr('FRAME', 1, True)
    a.ld('ACTIVE'); a.bz('new_record_done'); a.st('RECORD'); a.ld('FRAME'); a.add(2); a.st('LOCATION'); a.call('set_location')
    a.label('new_record_done'); a.cp('NEW_RECORD', 'ACTIVE'); a.ret('new_record')
    a.begin('set_location'); a.ld('LOCATION'); a.sh(15); a.st('LOC_BITS')
    a.ptr('RECORD'); a.oc(0o11, MASK ^ (0o77777 << 15)); a.op(0o15, 'LOC_BITS'); a.ptr('RECORD', store=True); a.ret('set_location')

    # Swap an entire binding family with its parked original save row.
    a.begin('switch'); a.ptr('TARGET'); a.sh(-15); a.oc(0o11, 0o77777); a.st('PARKED'); a.bz('scope_error')
    a.ptr('FAMILY', 3); a.oc(0o11, 0o77777); a.st('S_TABLE'); a.ptr('S_TABLE'); a.oc(0o11, 0o77777); a.add(-1); a.st('S_N')
    a.sh(1); a.add(-2); a.op(0o13, 'PARKED'); a.st('ROW'); a.ld('S_TABLE'); a.add(1); a.st('S_ITEM')
    a.label('switch_loop'); a.ptr('S_ITEM'); a.oc(0o11, 0o77777); a.st('WORD')
    a.ptr('WORD'); a.st('VALUE'); a.ptr('ROW'); a.ptr('WORD', store=True); a.ld('VALUE'); a.ptr('ROW', store=True)
    a.ptr('WORD', -1); a.oc(0o11, CLASS); a.sh(-24); a.st('FLAGS')
    a.ptr('ROW', 1); a.sh(24); a.st('NEW_FLAGS'); a.ptr('WORD', -1); a.oc(0o11, MASK ^ CLASS); a.op(0o15, 'NEW_FLAGS'); a.ptr('WORD', -1, True)
    a.ld('FLAGS'); a.ptr('ROW', 1, True)
    a.inc('S_ITEM'); a.inc('ROW', -2); a.inc('S_N', -1); a.ld('S_N'); a.bnz('switch_loop')
    a.cp('ACTIVE', 'RECORD'); a.cp('PARKED', 'LOCATION'); a.call('set_location')
    a.cp('TARGET', 'RECORD'); a.zero('LOCATION'); a.call('set_location'); a.cp('TARGET', 'ACTIVE'); a.ret('switch')

    a.label('save')
    # M13 is unchanged by these helpers and the original 05430/05447 allocator.
    for r in [0o10, 0o11, 0o12, 0o16]: a.getreg(r, 'saved_' + str(r))
    a.long(0o15, 0o300, 0)
    a.label('restore'); a.getreg(0o15, 'restore_link')
    for r in [0o10, 0o11, 0o12, 0o16]: a.reg('saved_' + str(r), r)
    a.reg('ORIGINAL_LINK', 0o15); a.ret('restore')

    a.label('setpop_guard'); a.base(); a.ld('ACTIVE'); a.bnz('reset_error'); a.unbase()
    a.short(2, 0o10, 0o317); a.short(2, 0o00, 0o367); a.long(0, 0o300, 0o13371)
    a.label('attributes_guard'); a.absolute(0, 'ATTR'); a.base(); a.ld('ATTR'); a.oc(0o11, CLOSURE); a.bnz('attributes_error')
    a.unbase(); a.absolute(0o10, 'ATTR'); a.sh(-24); a.short(0, 0o40, 0o16); a.long(0, 0o300, 0o10667)
    # Share one explicit development stop; diagnostic variety costs image words.
    for name in ['scope_error', 'retired_error', 'reset_error', 'attributes_error', 'gc_error']:
        a.label(name)
    a.branch(0o240, 'error_text', 0o16); a.call(0o20674); a.short(0, 0o74, 0)
    a.label('error_text')
    chars = [0o17 if c == ' ' else p.poplib.LATIN_GOST[c]
             for c in 'STACK CLOSURE UNSUPPORTED'] + [0o172]
    while len(chars) % 6: chars.append(0)
    for i in range(0, len(chars), 6):
        word = int.from_bytes(bytes(chars[i:i + 6]), 'big'); a.halves += [word >> 24, word & 0xffffff]
    return a, a.finish_runtime()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.image.resolve() == args.output.resolve(): parser.error('separate output required')
    original = args.image.read_bytes()
    expected = '98307635094cc68ed6e4a6e733de3fd5c32d363dfeb2b6ee179ed131f5d88ef9'
    if hashlib.sha256(original).hexdigest() != expected: parser.error('wrong reference image')
    a, patch = assemble()
    floor = ORIGIN + len(patch)
    if floor > 0o34000: parser.error('patch exceeds the experimental code reservation')
    words = [int.from_bytes(original[i:i + 6], 'big') for i in range(0, len(original), 6)]
    words[ORIGIN:ORIGIN + len(patch)] = patch
    words[0o17] = (words[0o17] & ~0o77777) | floor
    # Give the original hardware stack room for the correct call tree. Retain
    # the original POP-stack base and supervisor read-watchpoint (070000/067000).
    words[0o17010] = HEAP_LIMIT
    words[0o5202] = 0
    hooks = {0o3210: 'entry_hook', 0o3257: 'leave_hook', 0o2750: 'dispatch',
             0o5523: 'gc_error', 0o13370: 'setpop_guard', 0o10666: 'attributes_guard'}
    for address, label in hooks.items():
        words[address] = (p.poplib.long_instruction(0, 0o300, a.labels[label]) << 24) | p.poplib.long_instruction(0, 0o220)
    words[0o5107] = (words[0o5107] & ~0xffffff) | p.poplib.long_instruction(0o15, 0o310, a.labels['constructor'])
    blob = b''.join(w.to_bytes(6, 'big') for w in words)
    args.output.parent.mkdir(parents=True, exist_ok=True); args.output.write_bytes(blob)
    info = dict(origin=f'{ORIGIN:05o}', heap_floor=f'{floor:05o}', heap_limit=f'{HEAP_LIMIT:05o}', patch_words=len(patch),
                code_words=a.labels['code_end']-ORIGIN, input_sha256=expected,
                output_sha256=hashlib.sha256(blob).hexdigest(),
                symbols={k:f'{v:05o}' for k,v in a.labels.items()})
    args.output.with_suffix('.map.json').write_text(json.dumps(info, indent=2)+'\n')
    args.output.with_suffix('.symbols').write_text(''.join(f'{v:05o} {k}\n' for k,v in a.labels.items()))
    print(f'{info["code_words"]} code/text words; {len(patch)} total')


if __name__ == '__main__': main()
