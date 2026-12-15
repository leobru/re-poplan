# Stack-instruction peephole candidates in the POPLAN image

The [2026-12-14 review](peephole-review.md) adds fresh profiles, full-state
checks, code/data exclusions and a concrete counterexample for the conditional
return rewrite. The measurements below are retained as the earlier experiment.
Its absence of immediate arithmetic patterns must not be generalized to an
absence of hardware-stack arithmetic in POPLAN.

Source: `build/poplan.lst`, scanned with:

```sh
tools/peephole.py --cov build/*.cov --trace TRACE...
```

Each trace is an instruction-only CPU trace
(`POPLAN_INTERPRET_ONLY=1 POPLAN_CPU_TRACE=1 build/cpp/poplan`) of `quine`,
`zone1222`, `zone1223` or `zone1224`. The traces reject sequences that are
entered in the middle. Execution counts below come from those four traces.
The scanner output is saved in `artifacts/peephole-stack/candidates.txt`.

"Fewer instructions" means fewer in a hypothetical reassembly of the original
code. The address-preserving C++ port must keep the original instructions, so
nothing here changes `src/`.

## Exact fusions

The fused instruction does the same thing in the same order. Neither form
touches Y, and both leave ω logical. The scanner rejects operands relative to
М17, so EA timing around the push or pop doesn't matter.

| Pattern | Replacement | Sites | Executed sites | Hottest (executions) |
|---|---|---:|---:|---|
| `зп (М17); сч X` | `счм X` | 22 | 11 | `06532L` 1880, `21256R` 1537, `04325R` 1017, `04451L` 843 |
| `зп X; сч (М17)` | `зпм X` | 12 | 4 | `06542L` 1871, `11741R` 1107 |
| `зп (М17); <index ops>; сч/счи X` | `<index ops>; счм/счим X` | 10 | 3 | `25430L` 45 |
| `зп X; <index ops>; сч (М17)` | `зпм X; <index ops>` | 2 | 1 | `20471R` 4 |
| `уи Mi; сч (М17)` | `уим Mi` | 1 | 0 | `12104L` |

"Index ops" means `уиа`, `слиа`, `уии` and `сли` not involving М17, plus `уи`
when A is unchanged across the move.

Rejected: `01004R..01006L`. The trace shows `01006L` is entered from `03530L`
although the listing has no label there.

Verification status of unexecuted sites:
- Sites inside one word (left then right half) are safe, because a branch
  never enters a right half.
- Unexecuted sites that continue into the next word's left half are
  **entry-unverified**. Skip-returns such as `пб 6(М14)` and `пб 28(М15)` land
  on unlabelled left halves.
- The entry-unverified sites are `07271R`, `10542R`, `11267R`, `12426R`,
  `12433R`, `21720R`, `21735R` (`счм`), `06441R`, `10437R`, `14542R`, `16213R`
  (`зпм`), and most windowed sites.

No candidate word carries disbesm6's `next insn used as data` marker. None is
referenced as an offset from another symbol. Only the routine entries
themselves are referenced.

## Link idioms

| Site | Original | Replacement | Executions | Condition |
|---|---|---|---:|---|
| `21253` (`CHAR_EXTRACT`) | `счм -2(М17); уим М15; слиа -1(М17)` | `мод (М17); уиа (М15)` | 5202 | ω is no longer forced to logical. A is the same. The slot above the stack is not rewritten. |
| `21261` (`CHAR_RETURN`), `04341`, `04354`, `32546` (generated region); unexecuted `01030`, `10670`, `10677` | `сч (М17); уи М15; пб (М15)` | `мод (М17); пб` | 1537 + 546 + 471 | Valid only if callers ignore M15 and A (A holds the link) after the return. |

The stack-mode `мод (М17)` pops the saved link straight into C. The original
image already uses `мод X; уиа (М15)` to load a link (`06536`).

## Searched for, not present

No sites exist for:
- `счим i; уим j` (→ `уии`)
- `счим i; уим i`
- `зпм X; счм X` (→ `зп X`)
- push+pop or pop+push pairs
- `слиа ±1(М17)` combined with a push or pop
- push; load; stack-mode arithmetic (→ reversed operation on X)

The code never uses the stack as a scratch register for arithmetic.

## Dynamic check

The oracle is the C++ instruction interpreter, not dispak. Two patched images
were built with NOP padding so that every address stays in place:

```sh
# Set 1: six exact fusions plus 21253
tools/patch-image.py build/poplan.bin patched.bin \
 06532L=07,003,0717/17,000,0000 06532R=NOP/07,010,0717 \
 06542L=15,001,0000/15,000,0000 06542R=NOP/17,010,0000 \
 21256R=10,003,0012/17,000,0000 21257L=NOP/10,010,0012 \
 04325R=14,003,0103/17,000,0000 04326L=NOP/14,010,0103 \
 11741R=13,001,0000/13,000,0000 11742L=NOP/17,010,0000 \
 04451L=13,003,0060/17,000,0000 04451R=NOP/13,010,0060 \
 21253L=17,23,00000/17,103,7776 21253R=15,24,00000/00,041,0015 \
 21254L=NOP/17,25,77777
# Set 2: the three executed return rewrites
tools/patch-image.py build/poplan.bin ret.bin \
 21261L=17,23,00000/17,010,0000 21261R=00,30,00000/00,040,0015 \
 04354R=17,23,00000/17,010,0000 04355L=00,30,00000/00,040,0015 \
 04341L=17,23,00000/17,010,0000 04341R=00,30,00000/00,040,0015
```

`POPLAN_INTERPRET_ONLY=1 build/cpp/poplan --image …` produced output identical
to the original image, with the greeting's `ВРЕМЯ` masked, for:
- `quine`
- `zone1222`, `zone1223`, `zone1224`
- `language-coverage`
- `primitives`
- `man-or-boy`
- `standard-functions-coverage` (seed fixed)

The outputs are in `artifacts/peephole-stack/` (`*.orig`, `*.patched`, `*.ret`).
This is evidence for the conditional return rewrite, not a proof.

## Out of scope

There are 351 `мода` NOPs in a left half followed by a right-half call or
jump. Moving the call to the left half saves one executed instruction per
call but no words.
