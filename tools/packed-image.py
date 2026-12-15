#!/usr/bin/env python3
"""Assemble an experimental packed-activation BESM runtime into a separate image.

All runtime decisions below lower to BESM instructions. No host execution hook
implements closures. Development limits: nine local slots/nine registered names;
GC and SETPOP during a packed call report explicit unsupported diagnostics.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

spec = importlib.util.spec_from_file_location('poplib_builder', Path(__file__).with_name('make-poplib.py'))
poplib = importlib.util.module_from_spec(spec)
import sys
sys.modules[spec.name] = poplib
spec.loader.exec_module(poplib)

MASK = (1 << 48) - 1
FLOOR = 0o35000
ORIGIN = 0o33064
CLOSURE = 1 << 23
CLASS = 0o7600000000000000


class Runtime(poplib.OverlayAssembler):
    def __init__(self):
        super().__init__(ORIGIN)
        self.data = {}
        self.constants = {}
        self.serial = 0

    def v(self, name, value=0):
        key = 'd_' + name
        if key not in self.data:
            self.data[key] = value
        return key

    def constant(self, value):
        value &= MASK
        if value not in self.constants:
            self.constants[value] = self.v('constant_' + str(len(self.constants)), value)
        return self.constants[value]

    def mem(self, opcode, location):
        if isinstance(location, str):
            self.branch(0o220, location)
        else:
            self.long(0, 0o220, location)
        self.short(0, opcode, 0)

    def ld(self, name): self.mem(0o10, self.v(name))
    def st(self, name): self.mem(0o00, self.v(name))
    def lc(self, value): self.mem(0o10, self.constant(value))
    def op(self, opcode, name): self.mem(opcode, self.v(name))
    def oc(self, opcode, value): self.mem(opcode, self.constant(value))
    def cp(self, source, dest): self.ld(source); self.st(dest)
    def zero(self, name): self.lc(0); self.st(name)
    def sh(self, bits): self.short(0, 0o36, 64 - bits)
    def add(self, value):
        if value >= 0:
            self.oc(0o13, value)
        else:
            # Index arithmetic has exact modulo-15-bit zero. ARX subtraction
            # instead produces one's-complement negative zero at equality.
            self.short(0, 0o40, 0o12)
            self.long(0o12, 0o250, value)
            self.short(0, 0o42, 0o12)
    def inc(self, name, value=1): self.ld(name); self.add(value); self.st(name)
    def reg(self, name, r): self.ld(name); self.short(0, 0o40, r)
    def getreg(self, r, name): self.short(0, 0o42, r); self.st(name)
    def ptr(self, name, offset=0, store=False):
        self.branch(0o220, self.v(name))
        self.long(0, 0o230, 0)
        self.short(0, 0o00 if store else 0o10, offset)

    def jump(self, name): self.branch(0o300, name)
    def bz(self, name): self.branch(0o260, name)
    def bnz(self, name): self.branch(0o270, name)
    def call(self, name):
        if isinstance(name, str): self.branch(0o310, name, 0o15)
        else: self.long(0o15, 0o310, name)
        if len(self.halves) % 2: self.long(0, 0o220, 0)

    def begin(self, name): self.label(name); self.getreg(0o15, name + '_link')
    def ret(self, name):
        self.branch(0o220, self.v(name + '_link')); self.long(0, 0o230, 0); self.long(0, 0o300, 0)

    def checked_count(self, name):
        good = f'count_ok_{self.serial}'; self.serial += 1
        self.ld(name); self.oc(0o11, MASK ^ 15); self.bnz('limit')
        self.ld(name); self.oc(0o11, 8); self.bz(good)
        self.ld(name); self.oc(0o11, 6); self.bnz('limit'); self.label(good)

    def user_test(self, source, yes, no):
        self.mem(0o10, source); self.oc(0o11, 0o40000); self.bnz(yes)
        self.mem(0o10, source); self.oc(0o11, 0o74000); self.oc(0o12, 0o34000); self.bnz(no)
        self.mem(0o10, source); self.oc(0o11, 0o3000); self.bnz(yes)
        self.jump(no)

    def index_property(self, index):
        self.ld(index); self.sh(2); self.op(0o13, index); self.st('P_SHIFT')

    def finish_runtime(self):
        self.label('code_end')
        for key, value in self.data.items():
            self.label(key)
            self.halves.extend([value >> 24, value & 0xffffff])
        return self.finish()


def assemble():
    a = Runtime()
    # Runtime hooks select heap-generated ordinary functions. Resident compiler
    # functions retain their original hardware-stack convention.
    a.label('enter')
    a.mem(0o10, 0o3272); a.oc(0o11, 0o77777); a.st('TEST_ENTRY')
    a.user_test(a.v('TEST_ENTRY'), 'enter_new', 'enter_original')
    a.label('enter_original'); a.long(0o10, 0o240, 0o3206); a.mem(0o10, 0o3274); a.jump('old_3207')
    a.labels['old_3207'] = 0o3207
    a.label('enter_new'); a.getreg(0o15, 'ORIGINAL_LINK'); a.call('save_regs')
    a.cp('ORIGINAL_LINK', 'RETURN_PC'); a.mem(0o10, 0o3272); a.st('FUN')
    a.mem(0o10, 0o3274); a.st('PREVIOUS_FUNCTION')
    a.call('resolve'); a.call('flush')
    a.zero('N'); a.zero('TABLE'); a.cp('CAPTURE', 'ENV')
    a.ld('META'); a.bz('entry_no_table'); a.ptr('META', 3); a.oc(0o11, 0o77777); a.st('TABLE'); a.bz('entry_no_table')
    a.ptr('TABLE'); a.oc(0o11, 0o77777); a.add(-1); a.st('N'); a.checked_count('N')
    a.label('entry_no_table'); a.ld('N'); a.bz('entry_bind_done')
    a.add(2); a.short(0, 0o40, 0o16); a.call(0o5430); a.getreg(0o16, 'ENV')
    a.inc('ENVIRONMENTS'); a.ld('N'); a.add(2); a.op(0o13, 'ENVIRONMENT_WORDS'); a.st('ENVIRONMENT_WORDS')
    a.ld('N'); a.sh(30); a.st('HEADER'); a.ld('CAPTURE'); a.sh(15); a.op(0o15, 'HEADER'); a.op(0o15, 'META'); a.ptr('ENV', store=True)
    a.ld('ENV'); a.op(0o13, 'N'); a.add(1); a.st('P_PTR'); a.lc(0); a.ptr('P_PTR', store=True)
    a.cp('N', 'INDEX')
    a.label('entry_bind_loop'); a.inc('INDEX', -1)
    a.ld('TABLE'); a.op(0o13, 'INDEX'); a.add(1); a.st('ITEM_PTR'); a.ptr('ITEM_PTR'); a.st('ITEM')
    a.oc(0o11, 0o77777); a.st('WORD'); a.call('ensure')
    a.ld('ENV'); a.op(0o13, 'N'); a.add(1); a.st('P_PTR'); a.index_property('INDEX')
    a.ld('ITEM'); a.sh(-43); a.oc(0o11, 31); a.st('P_VALUE'); a.call('set_field')
    a.ld('ENV'); a.op(0o13, 'INDEX'); a.add(1); a.st('DEST')
    a.ld('ITEM'); a.oc(0o11, 1 << 25); a.bz('entry_unbound')
    a.call(0o3277); a.jump('entry_store')
    a.label('entry_unbound'); a.lc(0o6500000000000000)
    a.label('entry_store'); a.ptr('DEST', store=True)
    a.ld('INDEX'); a.bnz('entry_bind_loop')
    a.label('entry_bind_done')
    a.long(0o16, 0o240, 3); a.call(0o5430); a.getreg(0o16, 'NEW_VIEW')
    a.ld('ENV'); a.sh(30); a.st('HEADER'); a.ld('CURRENT'); a.sh(15); a.op(0o15, 'HEADER'); a.op(0o15, 'RETURN_PC'); a.ptr('NEW_VIEW', store=True)
    a.ld('PREVIOUS_FUNCTION'); a.ptr('NEW_VIEW', 1, True)
    a.ld('NEW_VIEW'); a.add(2); a.st('S_FLAGS'); a.lc(0); a.ptr('S_FLAGS', store=True)
    a.call('snapshot')
    a.cp('NEW_VIEW', 'CURRENT'); a.ld('FUN'); a.mem(0o00, 0o3274)
    a.zero('I_FLAGS'); a.call('install'); a.inc('CALLS'); a.inc('DEPTH')
    a.label('enter_complete')
    a.call('restore_regs'); a.long(0o15, 0o240, 0o3235)
    a.branch(0o220, a.v('PROTOTYPE')); a.long(0, 0o230, 0); a.long(0, 0o300, 0)

    a.label('leave'); a.mem(0o10, 0o3274); a.oc(0o11, 0o77777); a.st('TEST_ENTRY')
    a.user_test(a.v('TEST_ENTRY'), 'leave_new', 'leave_original')
    a.label('leave_original'); a.long(0o10, 0o240, 0o3206); a.mem(0o10, 0o3274); a.long(0, 0o300, 0o3236)
    a.label('leave_new'); a.getreg(0o15, 'ORIGINAL_LINK'); a.call('save_regs')
    a.mem(0o10, 0o3274); a.st('FUN'); a.call('resolve'); a.zero('TABLE')
    a.ld('META'); a.bz('export_done'); a.ptr('META', 3); a.oc(0o11, 0o77777); a.st('TABLE'); a.bz('export_done')
    a.ptr('TABLE'); a.oc(0o11, 0o77777); a.add(-1); a.st('N'); a.zero('INDEX')
    a.label('export_loop'); a.ld('INDEX'); a.op(0o12, 'N'); a.bz('export_done')
    a.ld('TABLE'); a.op(0o13, 'INDEX'); a.add(1); a.st('ITEM_PTR'); a.ptr('ITEM_PTR'); a.st('ITEM')
    a.oc(0o11, 1 << 24); a.bz('export_next')
    a.ld('ITEM'); a.oc(0o11, 0o77777); a.st('DEST'); a.ptr('DEST'); a.call(0o3275)
    a.label('export_next'); a.inc('INDEX'); a.jump('export_loop')
    a.label('export_done'); a.call('flush'); a.cp('CURRENT', 'LAST_VIEW')
    a.ptr('LAST_VIEW'); a.st('HEADER'); a.oc(0o11, 0o77777); a.st('RETURN_PC')
    a.ld('HEADER'); a.sh(-15); a.oc(0o11, 0o77777); a.st('CURRENT')
    a.ptr('LAST_VIEW', 1); a.st('PREVIOUS_FUNCTION'); a.mem(0o00, 0o3274)
    a.ld('LAST_VIEW'); a.add(2); a.st('I_FLAGS'); a.call('install')
    a.inc('DEPTH', -1)
    a.reg('LAST_VIEW', 0o16); a.lc(3); a.call(0o3506)
    a.call('restore_regs'); a.reg('RETURN_PC', 0o15); a.ld('PREVIOUS_FUNCTION'); a.long(0o15, 0o300, 0)

    # Preserve the original literal emission, then append selector 021: a
    # direct VJM to MAKE_CLOSURE. Payload addresses occupy IR bits 38..24.
    a.label('emit_closure'); a.short(1, 0o03, 0o22); a.call(0o4447)
    a.branch(0o240, 'make_closure', 0o12); a.short(0, 0o42, 0o12)
    a.mem(0o03, a.constant(0o21 << 39))
    a.long(0o15, 0o240, 0o17161); a.long(0, 0o300, 0o4447)
    a.label('literal'); a.getreg(0o16, 'PROTO_CELL'); a.short(0o16, 0o10, 0); a.long(0, 0o300, 0o3275)
    a.label('make_closure'); a.getreg(0o15, 'ORIGINAL_LINK'); a.call('save_regs')
    a.getreg(0o06, 'LITERAL_TOP'); a.ptr('LITERAL_TOP'); a.st('LITERAL')
    a.ld('CURRENT'); a.bz('make_done')
    a.ptr('CURRENT'); a.sh(-30); a.oc(0o11, 0o77777); a.st('DEFINING'); a.bz('make_done')
    a.long(0o16, 0o240, 1); a.call(0o5430); a.getreg(0o16, 'CLOSURE_PTR')
    a.ld('DEFINING'); a.sh(15); a.op(0o15, 'PROTO_CELL'); a.ptr('CLOSURE_PTR', store=True)
    a.ld('CLOSURE_PTR'); a.sh(24); a.st('HEADER')
    a.ld('LITERAL'); a.oc(0o11, MASK ^ (0o77777 << 24)); a.op(0o15, 'HEADER'); a.oc(0o15, CLOSURE); a.ptr('LITERAL_TOP', store=True)
    a.inc('CLOSURES'); a.label('make_complete')
    a.label('make_done'); a.call('restore_regs'); a.ptr('LITERAL_TOP'); a.long(0o15, 0o300, 0)

    # Resolve a new instance to its original compiled prototype and capture.
    a.begin('resolve'); a.cp('FUN', 'PROTOTYPE'); a.zero('CAPTURE')
    a.ld('FUN'); a.oc(0o11, CLOSURE); a.bz('resolve_meta')
    a.ld('FUN'); a.sh(-24); a.oc(0o11, 0o77777); a.st('CLOSURE_PTR'); a.ptr('CLOSURE_PTR'); a.st('HEADER')
    a.sh(-15); a.oc(0o11, 0o77777); a.st('CAPTURE')
    a.ld('HEADER'); a.oc(0o11, 0o77777); a.st('PROTO_CELL'); a.ptr('PROTO_CELL'); a.st('PROTOTYPE')
    a.label('resolve_meta'); a.ld('PROTOTYPE'); a.sh(-24); a.oc(0o11, 0o77777); a.st('META'); a.ret('resolve')

    # Registry holds [dictionary address | class<<15, full global value].
    for i in range(18): a.v('registry_' + str(i))
    a.begin('ensure'); a.zero('E_I')
    a.label('ensure_loop'); a.ld('E_I'); a.op(0o12, 'COUNT'); a.bz('ensure_add')
    a.ld('E_I'); a.sh(1)
    # Add the address of the registry (relocated as an immediate via VTM/ITA).
    a.st('E_OFFSET'); a.branch(0o240, a.v('registry_0'), 0o12); a.getreg(0o12, 'R_BASE')
    a.ld('R_BASE'); a.op(0o13, 'E_OFFSET'); a.st('E_PTR'); a.ptr('E_PTR'); a.oc(0o11, 0o77777); a.op(0o12, 'WORD'); a.bz('ensure_done')
    a.inc('E_I'); a.jump('ensure_loop')
    a.label('ensure_add'); a.ld('COUNT'); a.oc(0o12, 9); a.bz('limit')
    a.ld('COUNT'); a.sh(1); a.st('E_OFFSET'); a.branch(0o240, a.v('registry_0'), 0o12); a.getreg(0o12, 'R_BASE')
    a.ld('R_BASE'); a.op(0o13, 'E_OFFSET'); a.st('E_PTR')
    a.ptr('WORD', -1); a.sh(-43); a.sh(15); a.op(0o15, 'WORD'); a.ptr('E_PTR', store=True)
    a.ptr('WORD'); a.ptr('E_PTR', 1, True); a.inc('COUNT')
    a.label('ensure_done'); a.ret('ensure')

    # lookup(CURRENT, R_WORD): full-value address, property address and shift.
    a.begin('lookup'); a.cp('CURRENT', 'L_VIEW')
    a.label('lookup_view'); a.ld('L_VIEW'); a.bz('lookup_global')
    a.ptr('L_VIEW'); a.sh(-30); a.oc(0o11, 0o77777); a.st('L_ENV')
    a.label('lookup_env'); a.ld('L_ENV'); a.bz('lookup_parent_view')
    a.ptr('L_ENV'); a.st('L_HEADER'); a.sh(-30); a.oc(0o11, 0o77777); a.st('L_N')
    a.ld('L_HEADER'); a.oc(0o11, 0o77777); a.st('L_META'); a.ptr('L_META', 3); a.oc(0o11, 0o77777); a.st('L_TABLE'); a.zero('L_I')
    a.label('lookup_slot'); a.ld('L_I'); a.op(0o12, 'L_N'); a.bz('lookup_parent_env')
    a.ld('L_TABLE'); a.op(0o13, 'L_I'); a.add(1); a.st('L_ITEM'); a.ptr('L_ITEM'); a.oc(0o11, 0o77777); a.op(0o12, 'R_WORD'); a.bz('lookup_found')
    a.inc('L_I'); a.jump('lookup_slot')
    a.label('lookup_found'); a.ld('L_ENV'); a.op(0o13, 'L_I'); a.add(1); a.st('CELL')
    a.ld('L_ENV'); a.op(0o13, 'L_N'); a.add(1); a.st('P_PTR'); a.index_property('L_I'); a.ret('lookup')
    a.label('lookup_parent_env'); a.ld('L_HEADER'); a.sh(-15); a.oc(0o11, 0o77777); a.st('L_ENV'); a.jump('lookup_env')
    a.label('lookup_parent_view'); a.ptr('L_VIEW'); a.sh(-15); a.oc(0o11, 0o77777); a.st('L_VIEW'); a.jump('lookup_view')
    a.label('lookup_global'); a.ld('R_PTR'); a.add(1); a.st('CELL'); a.cp('R_PTR', 'P_PTR'); a.lc(15); a.st('P_SHIFT'); a.ret('lookup')

    a.begin('set_field')
    a.ld('P_SHIFT'); a.oc(0o12, 0o77777); a.add(1); a.short(0, 0o40, 0o12)
    a.lc(31); a.short(0o12, 0o36, 64); a.oc(0o12, MASK); a.st('FIELD_MASK')
    a.ptr('P_PTR'); a.op(0o11, 'FIELD_MASK'); a.st('FIELD_BASE')
    a.ld('P_VALUE'); a.short(0o12, 0o36, 64); a.op(0o15, 'FIELD_BASE'); a.ptr('P_PTR', store=True); a.ret('set_field')

    # Shared iteration setup. Subroutines use distinct global scratch/link cells.
    def registry_start():
        a.zero('R_I'); a.branch(0o240, a.v('registry_0'), 0o12); a.getreg(0o12, 'R_BASE')
    def registry_item(end):
        a.ld('R_I'); a.op(0o12, 'COUNT'); a.bz(end)
        a.ld('R_I'); a.sh(1); a.op(0o13, 'R_BASE'); a.st('R_PTR'); a.ptr('R_PTR'); a.oc(0o11, 0o77777); a.st('R_WORD')

    a.begin('flush'); registry_start(); a.label('flush_loop'); registry_item('flush_done')
    a.call('lookup'); a.ptr('R_WORD'); a.ptr('CELL', store=True)
    a.ptr('R_WORD', -1); a.sh(-43); a.st('P_VALUE'); a.call('set_field')
    a.inc('R_I'); a.jump('flush_loop'); a.label('flush_done'); a.ret('flush')

    a.begin('snapshot'); registry_start(); a.label('snapshot_loop'); registry_item('snapshot_done')
    a.cp('S_FLAGS', 'P_PTR'); a.index_property('R_I')
    a.ptr('R_WORD', -1); a.sh(-43); a.st('P_VALUE'); a.call('set_field')
    a.inc('R_I'); a.jump('snapshot_loop'); a.label('snapshot_done'); a.ret('snapshot')

    a.begin('install'); registry_start(); a.label('install_loop'); registry_item('install_done')
    a.call('lookup'); a.ptr('CELL'); a.ptr('R_WORD', store=True)
    a.ld('I_FLAGS'); a.bz('install_owner_flags')
    a.cp('I_FLAGS', 'P_PTR'); a.index_property('R_I')
    a.label('install_owner_flags'); a.reg('P_SHIFT', 0o12); a.ptr('P_PTR'); a.short(0o12, 0o36, 64); a.oc(0o11, 31); a.sh(43); a.st('NEW_CLASS')
    a.ptr('R_WORD', -1); a.oc(0o11, MASK ^ CLASS); a.op(0o15, 'NEW_CLASS'); a.ptr('R_WORD', -1, True)
    a.inc('R_I'); a.jump('install_loop'); a.label('install_done'); a.ret('install')

    a.label('save_regs')
    for r in list(range(1, 6)) + list(range(7, 0o15)) + [0o16]: a.getreg(r, 'saved_r' + str(r))
    a.long(0o15, 0o300, 0)
    a.label('restore_regs'); a.getreg(0o15, 'RESTORE_LINK')
    for r in list(range(1, 6)) + list(range(7, 0o15)) + [0o16]: a.reg('saved_r' + str(r), r)
    a.reg('ORIGINAL_LINK', 0o15); a.branch(0o220, a.v('RESTORE_LINK')); a.long(0, 0o230, 0); a.long(0, 0o300, 0)

    a.label('setpop_guard'); a.ld('CURRENT'); a.bnz('setpop_unsupported')
    a.short(2, 0o10, 0o317); a.short(2, 0o00, 0o367); a.long(0, 0o300, 0o13371)
    a.label('attributes_guard'); a.st('ATTRIBUTE_VALUE'); a.oc(0o11, CLOSURE); a.bnz('attributes_unsupported')
    a.ld('ATTRIBUTE_VALUE'); a.sh(-24); a.short(0, 0o40, 0o16); a.long(0, 0o300, 0o10667)
    for name, message in [('gc', 'PACKED EXPERIMENT GC UNSUPPORTED'),
                          ('limit', 'PACKED EXPERIMENT NINE SLOT LIMIT'),
                          ('setpop_unsupported', 'PACKED EXPERIMENT SETPOP UNSUPPORTED'),
                          ('attributes_unsupported', 'PACKED EXPERIMENT ATTRIBUTES UNSUPPORTED')]:
        a.label(name); a.branch(0o240, 'text_' + name, 0o16); a.call(0o20674); a.short(0, 0o74, 0)
        a.label('text_' + name)
        chars = [0o17 if c == ' ' else poplib.LATIN_GOST[c] for c in message] + [0o172]
        while len(chars) % 6: chars.append(0)
        for pos in range(0, len(chars), 6):
            value = int.from_bytes(bytes(chars[pos:pos + 6]), 'big'); a.halves += [value >> 24, value & 0xffffff]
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
    if ORIGIN + len(patch) > FLOOR: parser.error(f'patch needs {len(patch)} words; only {FLOOR - ORIGIN} reserved')
    words = [int.from_bytes(original[i:i + 6], 'big') for i in range(0, len(original), 6)]
    words[ORIGIN:ORIGIN + len(patch)] = patch
    words[0o17] = (words[0o17] & ~0o77777) | FLOOR
    # The historical optimizer treats selector 021 as a known-call annotation.
    # Keep the experimental constructor call literal until that optimizer's
    # annotation protocol is extended as well.
    words[0o5202] = 0
    for entry, label in {0o3206: 'enter', 0o3235: 'leave', 0o3301: 'literal',
                         0o17160: 'emit_closure', 0o5523: 'gc', 0o13370: 'setpop_guard',
                         0o10666: 'attributes_guard'}.items():
        words[entry] = (poplib.long_instruction(0, 0o300, a.labels[label]) << 24) | poplib.long_instruction(0, 0o220)
    blob = b''.join(w.to_bytes(6, 'big') for w in words)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(blob)
    report = dict(origin=f'{ORIGIN:05o}', heap_floor=f'{FLOOR:05o}', patch_words=len(patch),
                  code_words=a.labels['code_end'] - ORIGIN,
                  input_sha256=expected, output_sha256=hashlib.sha256(blob).hexdigest(),
                  symbols={k: f'{v:05o}' for k, v in a.labels.items()})
    args.output.with_suffix('.map.json').write_text(json.dumps(report, indent=2) + '\n')
    args.output.with_suffix('.symbols').write_text(''.join(
        f'{address:05o} {name}\n' for name, address in a.labels.items()))
    print(f'Assembled {report["code_words"]} code words; {len(patch)} including data; heap starts {FLOOR:05o}')


if __name__ == '__main__': main()
