# POPLAN on volumes 2148 and 2248

Compared on 2026-12-14. Volume numbers are decimal; zone numbers, word
offsets, memory addresses, and word values below are octal. Counts are decimal.

The logical payloads of POPLAN zones `01200–01224` differ in exactly **three
48-bit words (14 bytes)**, all in zone `01206`. The other 20 zones match
byte for byte.

| Zones | Contents | Result |
|---|---|---|
| `01200` | POPLAN loader | Identical |
| `01201–01205` | Interpreter image | Identical |
| `01206` | Interpreter image | Three words differ; see below |
| `01207–01217` | Interpreter image | Identical |
| `01220–01224` | POPLIB: FOURS, DEBUG, MEMOFNS, EXAMPL | Identical |

## Complete difference list

| Zone:offset | Image memory address | Volume 2148 | Volume 2248 |
|---|---|---|---|
| `01206:1751` | `13751` | `0000000000000000` | `0020000201104000` |
| `01206:1752` | `13752` | `0000000000000000` | `0040400201104000` |
| `01206:1753` | `13753` | `0000000000000000` | `0044000201104000` |

Memory addresses use the established image mapping:
`(zone - 01201) * 02000 + offset`.

The annotated listing classifies these addresses within the reserved block
starting at `D13736` (`пам 140`, where the listing's reservation count is
decimal). Thus the observed difference is three initial words inside a
reserved storage area. No difference occurs outside those three words in the
extracted interpreter image. This comparison does not establish the origin or
runtime effect of the nonzero initial contents; no execution-equivalence claim
is made. Treating the words as a confirmed interpreter code revision would
require additional evidence.

## Provenance

Read-only source images:

| Volume | Path | SHA-256 of disk image |
|---|---|---|
| 2148 | `/home/leob/.besm6/2148` | `75617c04fee7d90dfce12d7ea82fe8c5ae88897825508094313f970ace59b69b` |
| 2248 | `/home/leob/.besm6/2248` → `/usr/local/share/besm6/2248` | `7d73f890626117d37155fc41417f7b4f055462c2253ab5c00efeb6a1b903178e` |

Each extracted interpreter (`01201–01217`) is 92,160 bytes / 15,360 words:

| Volume | SHA-256 of interpreter payload |
|---|---|
| 2148 | `98307635094cc68ed6e4a6e733de3fd5c32d363dfeb2b6ee179ed131f5d88ef9` |
| 2248 | `93b5bcb19c8535249667ba79acf0bbdce65e2069cf1b79dec27caf82ba4151e4` |

This compares logical 6144-byte zone payloads exported by `besmtool`; disk
container metadata, service words and tags are outside the comparison.
Zones `01225–01227` belong to the adjacent КАДРЫ database editor and are outside
POPLAN scope.

## Reproduction and saved evidence

```sh
mkdir -p artifacts/volume-comparison
besmtool dump 2148 --start=01200 --length=025 --to-file=artifacts/volume-comparison/2148-poplan.bin
besmtool dump 2248 --start=01200 --length=025 --to-file=artifacts/volume-comparison/2248-poplan.bin
python3 artifacts/volume-comparison/compare.py > artifacts/volume-comparison/comparison.json
```

Saved JSON includes every zone's hashes and every differing word. An independent
check replaced exactly the three listed words in a copy of the 2148 interpreter
and verified that the result equals the complete 2248 interpreter byte for byte.
No emulator runs or source changes were needed for this disk-payload comparison.
