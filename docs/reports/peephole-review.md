# POPLAN instruction shortening: checked candidates

The subsequent [size-optimized build](size-optimized.md) shares identical exits
and packs three tails, reclaiming 33 whole words. Its tests execute the changed
instructions in C++ and on a separate DISPAK disk copy. The earlier measurements
below remain unchanged.

Reviewed 2026-12-14 against the original 2148 image, SHA-256
`98307635094cc68ed6e4a6e733de3fd5c32d363dfeb2b6ee179ed131f5d88ef9`.
Addresses and instruction operands are octal; counts are decimal. This extends
[the earlier scan](peephole-stack.md) and does not change execution code or the
reference image. Experimental copies are kept under `artifacts/peephole-review/`.

## Stack-instruction fusions

There are **47 candidate sites** after rejecting the independently entered
`01004R..01006L` window. Each replacement removes one instruction half in a
repacked version, subject to entry and instruction-as-data checks.

| Original | Replacement | Sites | Observed sites | Observed executions |
|---|---|---:|---:|---:|
| `зп (М17); сч X` | `счм X` | 22 | 11 | 5,893 |
| `зп X; сч (М17)` | `зпм X` | 12 | 4 | 2,989 |
| `уи Mi; сч (М17)` | `уим Mi` | 1 | 0 | 0 |
| `зп (М17); index operations; сч/счи X` | `index operations; счм/счим X` | 10 | 3 | 48 |
| `зп X; index operations; сч (М17)` | `зпм X; index operations` | 2 | 1 | 4 |

Here X includes an operand's modifier register. The scan excludes operands
whose effective-address timing depends on М17. The intervening index operations
must preserve ACC, memory and М17; a move which reads ACC is allowed only in the
push/load direction, before the load changes ACC. No pending modifier may change
the intended stack-mode interpretation.

The hottest examples in the four fresh profiles are:

| Start | Existing instructions | Fused instruction | Executions |
|---|---|---|---:|
| `06532L` | `зп (М17); сч 717(М7)` | `счм 717(М7)` | 1,880 |
| `06542L` | `зп (М15); сч (М17)` | `зпм (М15)` | 1,871 |
| `21256R` | `зп (М17); сч 12(М10)` | `счм 12(М10)` | 1,537 |
| `11741R` | `зп (М13); сч (М17)` | `зпм (М13)` | 1,107 |
| `04325R` | `зп (М17); сч 103(М14)` | `счм 103(М14)` | 1,017 |
| `04451L` | `зп (М17); сч 60(М13)` | `счм 60(М13)` | 843 |

The full candidate list and replacement encodings are in `analysis.json` and
`fusions.tsv` under the evidence directory. Of the 47 sites, 15 fit within one
word and 32 span words. The latter require an entry audit: the traces reject
one observed external entry, but cannot prove there are no other computed
entries in unexercised programs. None of the retained fusion words carries the
listing's "next insn used as data" annotation; that is useful screening, not
proof that no instruction word can ever be read as data.

### Machine-state checks

The raw instruction interpreter compared the original and fused windows for
all 64 incoming ALU modes and four seeded state variants per site: **12,032
cases, zero failures**. Inputs varied ACC, RMR, all registers and stack cells,
including operand-register aliases to the pushed or popped cell.

Checks covered ACC, RMR, the full ALU mode, all index registers, PC/half, and
every core word except the deliberately replaced instruction halves. Tests
start at the first instruction with no pending modifier. They do not prove
safety when a code word being changed is itself used as operand data.

The experimental `fusions.bin` replaces the removed halves with NOPs to preserve
all addresses. That validates fusion semantics and integration; it deliberately
retains the removed instruction slots and therefore measures **no storage or
step saving** in that padded form.

### Storage implications

The aggregate opportunity is 47 instruction halves, or 141 bytes of instruction
payload before alignment. It is not a demonstrated contiguous 23-word code area.
Real word reclamation requires packing within routines, using an existing empty
half, or changing layout with a corresponding branch/link/descriptor audit.
Independent routine and continuation entries must remain valid.

## Move calls and jumps ahead of left-half padding

A separate transformation preserves all word addresses:

```text
before                     after
мода                       пв TARGET(М15)
пв TARGET(М15)             мода
```

Both calls install the next word as their return link. On return, the new
right-half padding is skipped. For an unconditional jump, control similarly
leaves from the left half. Extracodes also return to the next word, though their
device side effects require separate validation. This transformation saves one
executed instruction per reached site and **zero words**.

The scan found 347 matching words below `32535`. `07717` is excluded because
the listing marks that executable word as used as data; its references need an
additional audit before changing its encoding. The remaining **346 candidates**
consist of 312 call/jump words and 34 extracode words. Of these, 153 occur in the
fresh four-workload profiles.

For the 312 call/jump words, direct prefix tests covered all 64 incoming ALU
modes: **19,968 cases, zero failures**. Original two-instruction execution and
replacement one-instruction execution agreed on ACC, RMR, ALU mode, all
registers, destination PC/half, and memory outside the changed word. The tests
stop before entering the destination, so they do not execute arbitrary callees.
This is separate from the ten complete workload comparisons below. Extracodes
were not included in this isolated-prefix test.

| Workload | Original raw steps | Padding steps removable | Fraction |
|---|---:|---:|---:|
| Quine | 136,047 | 1,694 | 1.245% |
| Zone 1222 | 549,318 | 7,799 | 1.420% |
| Zone 1223 | 1,010,152 | 14,737 | 1.459% |
| Zone 1224 | 2,040,816 | 16,521 | 0.810% |
| Total | 3,736,333 | 40,751 | 1.091% |

These are savings projected from the original traces' execution counts, not
wall-clock speedups or measured counts for a relocated binary. All counts are
for fresh instruction-only C++ runs with the current host services; they do
not replace earlier historical DISPAK measurements. Moving an instruction ahead
of padding still needs instruction-as-data and self-modification audits before
being accepted as a general binary patch.

## Return shortening is conditional, not state-equivalent

The earlier proposal

```text
сч (М17); уи М15; пб (М15)    ->    мод (М17); пб
```

reaches the same address and pops the same stack cell, but **does not preserve
the full calling state**. A direct raw check at `21261` gives:

| State at return destination | Original | Rewrite |
|---|---|---|
| PC | `70100` | `70100` |
| М17 | `66177` | `66177` |
| ACC | `0000000000070100` | `6400000000000007` |
| М15 | `70100` | `12345` |
| ALU mode | `004` | `020` |

The original loads the saved link into ACC and М15 and selects logical mode.
The rewrite leaves the previous ACC, М15 and mode. Thus it is only a candidate
where all callers tolerate those differences. Output equality on a few programs
does not establish that contract. At left-aligned return sequences such as
`21261..21262`, successful proof could release a whole word, but this review
does not count it as available patch space.

The related `21253` stack-link restoration rewrite also changes ALU-mode and
stale-stack effects. It remains outside the state-equivalent fusion set.

## Rejected or narrower findings

- `01004R..01006L`: `01006L` is reached independently from `03530L`. Moving the
  push into that continuation would introduce an extra push on that entry.
- `17563L/R`: the apparent repeated `уиа ... (М2)` pair is packed text.
  `17514..17515` passes its address and a 15-character count to `16313`.
  `TEXT_17563` now marks the data in the symbol file. It is not a dead register
  initialization to remove.
- `20660` reads the arena-boundary word `00017`. Its "load constant; set index"
  candidate is not an unconditional constant-load optimization: changing the
  configured heap boundary must still work.
- The absence of an immediate `счм X; op (М17)` pair in the scanner does not
  mean POPLAN never uses hardware-stack arithmetic. The generated `X+1` example
  in [the implementation guide](../original-implementation.md) does exactly
  that across checked arithmetic calls; other routines have intervening masks,
  shifts or register operations which make folding more complicated.

## Complete workload checks and reproduction

Two separate experimental images were compared with the original using
`POPLAN_INTERPRET_ONLY=1` throughout:

- All 47 fusions, with NOP padding to preserve addresses.
- All 346 retained transfer-padding moves.

Both matched normalized output on ten inputs: quine, zones 1222/1223/1224,
language coverage, primitive coverage, Man-or-Boy, standard-function coverage,
nested-function coverage, and the structural-review probe. This is **20 passing
output comparisons**. No machine fallback shortcut or semantic dispatch was used
for the replaced instructions. Normalization removes the volatile greeting and
session framing. These tests preserve the historical closure failure.

Evidence under `artifacts/peephole-review/` includes original traces,
`analysis.json`, `summary.txt`, state-check logs, `return-counterexample.log`,
comparison outputs and scripts, and the three temporary observation harnesses
saved as `*-state-source.txt`. The harnesses were compiled outside project
implementation sources. Reproduction starts with:

```sh
python3 tools/peephole.py --cov build/quine.cov build/zone1222.cov \
    build/zone1223.cov build/zone1224.cov
python3 artifacts/peephole-review/analyze.py
python3 artifacts/peephole-review/compare.py
```

The analysis script reads the saved CPU traces; comparison uses the separately
saved experimental images. No reference disk or default image was patched.

Baseline verification also passed: all 23 CTests (88.23 seconds), `make test`,
`make cpp-quine`, `make cpp-zone1224`, regenerated listing/dictionary, report
links, and whitespace checks. The original image hash remains unchanged. These
checks supplement the experimental-image tests; they do not turn unobserved
entry points or conditional return rewrites into proved-safe transformations.
