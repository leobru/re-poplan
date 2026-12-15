#!/usr/bin/env python3
"""Write a copy of a POPLAN image with individual instruction halves replaced.

Usage:
    tools/patch-image.py IN.bin OUT.bin ADDR{L|R}=M,OP,ADDR[/OLD] ...

Each replacement uses the listing's octal fields: `21253L=17,23,00000` puts
`мод (М17)` into the left half of word 21253. A two-digit OP is Format 2
(printed 20..37); a three-digit OP is Format 1 with the S bit folded in
(000..177). An optional `/M,OP,ADDR` names the instruction expected there
now; the patch is refused if the image differs. `NOP` stands for `00,22,00000`
(мода with U = 0).

The image is 036000 big-endian 48-bit words, as read by Machine::load_image.
Used to check peephole rewrites from tools/peephole.py: pad with NOP to keep
every address in place, then run POPLAN_INTERPRET_ONLY=1 build/cpp/poplan
--image OUT.bin and compare its output with the unpatched image.
"""

import sys


def encode(text):
    if text == 'NOP':
        text = '00,22,00000'
    reg, op, addr = text.split(',')
    reg, opv, addrv = int(reg, 8), int(op, 8), int(addr, 8)
    if len(op) == 2:
        if not 0o20 <= opv <= 0o37 or addrv > 0o77777:
            raise ValueError('bad Format-2 instruction: ' + text)
        return (reg << 20) | (opv << 15) | addrv
    if opv > 0o177 or addrv > 0o7777:
        raise ValueError('bad Format-1 instruction: ' + text)
    return (reg << 20) | (opv << 12) | addrv


def main(argv):
    if len(argv) < 3:
        sys.stderr.write(__doc__)
        return 2
    data = bytearray(open(argv[1], 'rb').read())
    for spec in argv[3:]:
        where, insn = spec.split('=')
        insn, _, old = insn.partition('/')
        word, half = int(where[:-1], 8), where[-1].upper()
        value = int.from_bytes(data[word * 6:word * 6 + 6], 'big')
        shift = 24 if half == 'L' else 0
        current = (value >> shift) & 0o77777777
        if old and current != encode(old):
            sys.stderr.write('%s holds %08o, not %s\n' % (where, current, old))
            return 1
        value = (value & ~(0o77777777 << shift)) | (encode(insn) << shift)
        data[word * 6:word * 6 + 6] = value.to_bytes(6, 'big')
    open(argv[2], 'wb').write(data)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
